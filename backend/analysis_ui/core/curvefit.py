"""Nonlinear (and polynomial) curve fitting shared by the curve-fit analyses
and by the fitted-curve overlay of XY graphs.

    fit = fit_model("4pl", x, y)
    fit.params      -> {"Bottom": ..., "Top": ..., "EC50": ..., "HillSlope": ...}
    fit.se, fit.ci  -> standard errors / 95 % CIs per parameter
    fit.r2, fit.aicc, fit.sy_x, fit.dof
    fit.predict(xnew)            -> fitted values
    fit.band(xnew, kind="confidence" | "prediction") -> (lower, upper)

``custom_model("Y = …")`` builds a model from a typed equation
(:mod:`.equation`); ``globalfit`` fits several data sets at once.
"""
from __future__ import annotations

import re
import warnings
from dataclasses import dataclass, field, replace
from typing import Callable, Sequence

import numpy as np
from scipy import optimize, stats

from .equation import parse_equation
from .errors import AnalysisError


@dataclass
class Model:
    id: str
    name: str
    equation: str                       # human readable
    params: list[str]
    func: Callable[..., np.ndarray]     # f(x, *params)
    guess: Callable[[np.ndarray, np.ndarray], Sequence[float]]
    group: str = "Other"
    positive_x: bool = False            # needs x > 0
    lower: Sequence[float] | None = None
    upper: Sequence[float] | None = None
    description: str = ""
    fixed: dict = field(default_factory=dict)   # parameters held constant (see constrain_model)
    more_starts: Callable[[np.ndarray, np.ndarray], list] | None = None   # further starting points, always tried
    constants: tuple = ()               # arguments that are known experimental values, never fitted
    constant_help: dict = field(default_factory=dict)
    linear: tuple = ()                  # parameters the curve is jointly linear in (used to find starting values)
    hints: Callable | None = None       # (x, fixed) -> {parameter: typical size}
    auto: bool = False                  # starting values found by searching (see auto_search); exact-derivative solver
    default_shared: tuple = ()          # parameters a global fit shares unless told otherwise
    nonneg_x: bool = False              # X is a concentration or time: negative values are not used
    conc_x: bool = False                # X is a concentration (best shown on a log axis)
    jumpy: tuple = ()                   # parameters that only move the curve in steps (cannot be fitted)
    switching: tuple = ()               # parameters inside a condition or step function
    user_starts: dict = field(default_factory=dict)
    user_bounded: bool = False

    @property
    def log_dose(self) -> bool:
        """A dose-response model whose X is a concentration (best shown on a log axis)."""
        return (self.group == "Dose–response" and self.positive_x) or self.conc_x


def _span(y):
    s = float(np.nanmax(y) - np.nanmin(y))
    return s if s > 0 else 1.0


def _xmid(x, y):
    """x where y crosses the half-way point (rough EC50 / half-time guess)."""
    order = np.argsort(x)
    xs, ys = x[order], y[order]
    half = (np.nanmax(ys) + np.nanmin(ys)) / 2
    idx = int(np.argmin(np.abs(ys - half)))
    return float(xs[idx])


def _pos_mid(x, y):
    """``_xmid`` as a positive start for a concentration-like parameter (EC50,
    Kd, Km), whatever unit X is in: 10 nM entered in mol/L is 1e-8."""
    mid = _xmid(x, y)
    if mid > 0:
        return mid
    pos = x[x > 0]
    return float(np.min(pos)) if len(pos) else 1.0


def _rate(x):
    r = float(np.nanmax(x) - np.nanmin(x))
    return 1.0 / (r / 3 if r > 0 else 1.0)


def _lin_guess(x, y):
    b, a = np.polyfit(x, y, 1)
    return [a, b]


def _trend(x, y):
    order = np.argsort(x)
    k = max(1, len(x) // 4)
    return float(np.mean(y[order][-k:]) - np.mean(y[order][:k]))


def _g_4pl(x, y):
    hill = 1.0 if _trend(x, y) >= 0 else -1.0
    return [float(np.min(y)), float(np.max(y)), _pos_mid(x, y), hill]


def _g_4pl_log(x, y):
    hill = 1.0 if _trend(x, y) >= 0 else -1.0
    return [float(np.min(y)), float(np.max(y)), _xmid(x, y), hill]


def _g_decay(x, y):
    order = np.argsort(x)
    y0, plateau = float(y[order][0]), float(y[order][-1])
    return [y0, plateau, _rate(x)]


def _g_exp2_grid(x, y):
    """Starting point for two exponential phases: try pairs of rate constants
    from a wide grid, solving the plateau and both spans by linear least
    squares for each pair (they enter the model linearly), and keep the best."""
    x0, y0 = np.unique(x), np.asarray(y, dtype=float)
    width = float(x0[-1] - x0[0])
    if len(x0) < 5 or not width > 0:
        return []
    fastest = min(max(5.0 / float(np.min(np.diff(x0))), 50.0 / width), 1000.0 / width)
    rates = np.geomspace(0.2 / width, fastest, 40)
    with np.errstate(all="ignore"):
        E = np.exp(-np.outer(x, rates))
    usable = np.isfinite(E).all(axis=0) & (np.abs(E).max(axis=0) > 0)
    limit = 20 * _span(y0)                # larger phases would only cancel each other out
    best = None
    for i in range(len(rates)):
        for j in range(i + 1, len(rates)):
            if not (usable[i] and usable[j]) or rates[j] < 1.3 * rates[i]:
                continue
            A = np.column_stack([np.ones(len(x)), E[:, j], E[:, i]])
            scale = np.abs(A).max(axis=0)
            coef = np.linalg.lstsq(A / scale, y0, rcond=None)[0] / scale
            if not np.all(np.isfinite(coef)) or np.max(np.abs(coef[1:] * scale[1:])) > limit:
                continue
            ss = float(np.sum((y0 - A @ coef) ** 2))
            if best is None or ss < best[0]:
                best = (ss, [coef[0], coef[1], rates[j], coef[2], rates[i]])
    return [] if best is None else [[float(v) for v in best[1]]]


def _g_gauss(x, y):
    i = int(np.argmax(y))
    sd = float(np.std(x)) or 1.0
    return [float(y[i]), float(x[i]), sd / 2]


def _g_power(x, y):
    m = (x > 0) & (y > 0)
    if m.sum() >= 2:
        b, la = np.polyfit(np.log(x[m]), np.log(y[m]), 1)
        return [float(np.exp(la)), float(b)]
    return [1.0, 1.0]


def _g_expgrowth(x, y):
    m = y > 0
    if m.sum() >= 2:
        k, ly0 = np.polyfit(x[m], np.log(y[m]), 1)
        return [float(np.exp(ly0)), float(k)]
    return [float(y[np.argmin(x)]) or 1.0, _rate(x)]


def _g_logistic(x, y):
    y0 = max(float(np.min(y)), 1e-6 * min(1.0, float(np.max(np.abs(y))) or 1.0))   # in tiny units too
    return [float(np.max(y)) * 1.05, y0, _rate(x) * 3]


def _safe_pow(a, b):
    with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
        return np.power(a, b)


MODELS: dict[str, Model] = {}


def _add(m: Model):
    MODELS[m.id] = m


_add(Model("linear", "Straight line", "Y = Intercept + Slope·X", ["Intercept", "Slope"],
           lambda x, a, b: a + b * x, _lin_guess, group="Lines & polynomials"))
_add(Model("quadratic", "Second-order polynomial (quadratic)", "Y = B0 + B1·X + B2·X²",
           ["B0", "B1", "B2"], lambda x, a, b, c: a + b * x + c * x ** 2,
           lambda x, y: list(np.polyfit(x, y, 2)[::-1]), group="Lines & polynomials"))
_add(Model("cubic", "Third-order polynomial (cubic)", "Y = B0 + B1·X + B2·X² + B3·X³",
           ["B0", "B1", "B2", "B3"], lambda x, a, b, c, d: a + b * x + c * x ** 2 + d * x ** 3,
           lambda x, y: list(np.polyfit(x, y, 3)[::-1]), group="Lines & polynomials"))
_add(Model("4pl", "Dose–response: 4-parameter logistic (X = concentration)",
           "Y = Bottom + (Top − Bottom) / (1 + (EC50 / X)^HillSlope)",
           ["Bottom", "Top", "EC50", "HillSlope"],
           lambda x, bottom, top, ec50, hill: bottom + (top - bottom) / (1 + _safe_pow(ec50 / x, hill)),
           _g_4pl, group="Dose–response", positive_x=True,
           lower=[-np.inf, -np.inf, 1e-300, -np.inf],
           description="Sigmoidal dose–response with variable slope. X is the concentration (not its log)."))
_add(Model("3pl", "Dose–response: 3-parameter (Hill slope = 1, X = concentration)",
           "Y = Bottom + (Top − Bottom) / (1 + EC50 / X)", ["Bottom", "Top", "EC50"],
           lambda x, bottom, top, ec50: bottom + (top - bottom) / (1 + ec50 / x),
           lambda x, y: _g_4pl(x, y)[:3], group="Dose–response", positive_x=True,
           lower=[-np.inf, -np.inf, 1e-300]))
_add(Model("5pl", "Dose–response: 5-parameter asymmetric (X = concentration)",
           "Y = Bottom + (Top − Bottom) / (1 + (EC50 / X)^HillSlope)^S",
           ["Bottom", "Top", "EC50", "HillSlope", "S"],
           lambda x, bottom, top, ec50, hill, s: bottom + (top - bottom) / _safe_pow(1 + _safe_pow(ec50 / x, hill), s),
           lambda x, y: _g_4pl(x, y) + [1.0], group="Dose–response", positive_x=True,
           lower=[-np.inf, -np.inf, 1e-300, -np.inf, 1e-3]))
_add(Model("4pl_log", "Dose–response: 4-parameter logistic (X = log10 concentration)",
           "Y = Bottom + (Top − Bottom) / (1 + 10^((LogEC50 − X)·HillSlope))",
           ["Bottom", "Top", "LogEC50", "HillSlope"],
           lambda x, bottom, top, logec50, hill: bottom + (top - bottom) / (1 + _safe_pow(10.0, (logec50 - x) * hill)),
           _g_4pl_log, group="Dose–response"))
_add(Model("michaelis_menten", "Michaelis–Menten", "Y = Vmax·X / (Km + X)", ["Vmax", "Km"],
           lambda x, vmax, km: vmax * x / (km + x),
           lambda x, y: [float(np.max(y)) * 1.1, _pos_mid(x, y)],
           group="Enzyme kinetics & binding"))
_add(Model("hill", "Specific binding with Hill slope", "Y = Bmax·X^h / (Kd^h + X^h)",
           ["Bmax", "h", "Kd"],
           lambda x, bmax, h, kd: bmax * _safe_pow(x, h) / (_safe_pow(kd, h) + _safe_pow(x, h)),
           lambda x, y: [float(np.max(y)) * 1.1, 1.0, _pos_mid(x, y)],
           group="Enzyme kinetics & binding", positive_x=True, lower=[-np.inf, 1e-3, 1e-300]))
_add(Model("one_site_total", "One site: total binding", "Y = Bmax·X / (Kd + X) + NS·X + Background",
           ["Bmax", "Kd", "NS", "Background"],
           lambda x, bmax, kd, ns, bg: bmax * x / (kd + x) + ns * x + bg,
           lambda x, y: [_span(y), _pos_mid(x, y), 0.0, float(np.min(y))],
           group="Enzyme kinetics & binding"))
_add(Model("exp_decay", "One-phase exponential decay", "Y = (Y0 − Plateau)·exp(−K·X) + Plateau",
           ["Y0", "Plateau", "K"],
           lambda x, y0, plateau, k: (y0 - plateau) * np.exp(-k * x) + plateau,
           _g_decay, group="Exponential"))
_add(Model("exp_decay2", "Two-phase exponential decay",
           "Y = Plateau + SpanFast·exp(−KFast·X) + SpanSlow·exp(−KSlow·X)",
           ["Plateau", "SpanFast", "KFast", "SpanSlow", "KSlow"],
           lambda x, plateau, sf, kf, ss, ks: plateau + sf * np.exp(-kf * x) + ss * np.exp(-ks * x),
           lambda x, y: [_g_decay(x, y)[1], (_g_decay(x, y)[0] - _g_decay(x, y)[1]) * 0.6, _rate(x) * 3,
                         (_g_decay(x, y)[0] - _g_decay(x, y)[1]) * 0.4, _rate(x) / 3],
           group="Exponential", more_starts=_g_exp2_grid))
_add(Model("exp_assoc", "One-phase association", "Y = Y0 + (Plateau − Y0)·(1 − exp(−K·X))",
           ["Y0", "Plateau", "K"],
           lambda x, y0, plateau, k: y0 + (plateau - y0) * (1 - np.exp(-k * x)),
           _g_decay, group="Exponential"))
_add(Model("exp_growth", "Exponential growth", "Y = Y0·exp(k·X)", ["Y0", "k"],
           lambda x, y0, k: y0 * np.exp(k * x), _g_expgrowth, group="Exponential"))
_add(Model("logistic_growth", "Logistic growth", "Y = YM·Y0 / ((YM − Y0)·exp(−k·X) + Y0)",
           ["YM", "Y0", "k"],
           lambda x, ym, y0, k: ym * y0 / ((ym - y0) * np.exp(-k * x) + y0),
           _g_logistic, group="Growth"))
_add(Model("gompertz", "Gompertz growth", "Y = YM·(Y0 / YM)^exp(−K·X)", ["YM", "Y0", "K"],
           lambda x, ym, y0, k: ym * _safe_pow(y0 / ym, np.exp(-k * x)),
           _g_logistic, group="Growth", lower=[1e-300, 1e-300, -np.inf]))
_add(Model("gaussian", "Gaussian", "Y = Amplitude·exp(−0.5·((X − Mean) / SD)²)",
           ["Amplitude", "Mean", "SD"],
           lambda x, amp, mean, sd: amp * np.exp(-0.5 * ((x - mean) / sd) ** 2),
           _g_gauss, group="Other"))
_add(Model("power", "Power series", "Y = A·X^B", ["A", "B"],
           lambda x, a, b: a * _safe_pow(x, b), _g_power, group="Other", positive_x=True))
_add(Model("log_line", "Semi-log line (Y vs ln X)", "Y = A + B·ln(X)", ["A", "B"],
           lambda x, a, b: a + b * np.log(x),
           lambda x, y: list(np.polyfit(np.log(x), y, 1)[::-1]), group="Other", positive_x=True))


# ------------------------------------------------------------ binding kinetics, competition, inhibition
def _typical(values) -> float:
    """A typical size of positive values (1 when there are none)."""
    v = np.abs(np.asarray(values, dtype=float))
    v = v[np.isfinite(v) & (v > 0)]
    return float(np.median(v)) if len(v) else 1.0


def _assoc_kinetics(x, kon, koff, bmax, ligand):
    kobs = kon * ligand + koff
    return bmax * kon * ligand / kobs * -np.expm1(-kobs * x)


def _assoc_dissoc(x, kon, koff, bmax, ligand, t0):
    kobs = kon * ligand + koff
    late = np.real(x) > np.real(t0)          # choose the phase by value, but carry t0 itself into the formula:
    bound = bmax * kon * ligand / kobs * -np.expm1(-kobs * np.where(late, t0, x))    # its derivative needs it
    return bound * np.exp(-koff * np.where(late, x - t0, 0.0))


def _competition(x, bottom, top, ki, conc, k):
    return bottom + (top - bottom) / (1 + x / (ki * (1 + conc / k)))


def _morrison(x, v0, ki, enzyme, s, km):
    kapp = ki * (1 + s / km)
    total = enzyme + x + kapp
    # fraction of enzyme with inhibitor bound, written so that nothing cancels when x or enzyme is tiny
    return v0 * (1 - 2 * x / (total + np.sqrt(total * total - 4 * enzyme * x)))


def _h_kinetics(x, fixed):
    t = float(np.ptp(x)) or 1.0
    ligand = _typical([fixed.get("L", 1.0)])
    return {"koff": 3 / t, "kon": 3 / (t * ligand)}


def _h_competition(a, b):
    def hints(x, fixed):
        shift = 1 + fixed.get(a, 0.0) / (fixed.get(b) or 1.0)
        return {"Ki": _typical(x) / shift}
    return hints


def _h_inhibition(x, fixed):
    ki = _typical([fixed["I"]]) if fixed.get("I") else _typical(x)
    return {"Km": _typical(x), "Ki": ki, "Alpha": 1.0}


def _h_morrison(x, fixed):
    shift = 1 + fixed.get("S", 0.0) / (fixed.get("Km") or 1.0)
    return {"Ki": max(_typical(x), _typical([fixed.get("E", 1.0)])) / (10 * shift)}


def _set_auto(m: Model) -> None:
    """Give a model starting values found by :func:`auto_search` (computed once per data set)."""
    cache: dict = {}

    def search(x, y):
        key = (np.asarray(x).tobytes(), np.asarray(y).tobytes())
        if key not in cache:
            cache[key] = auto_search(m, np.asarray(x, dtype=float), np.asarray(y, dtype=float))
        return cache[key]

    m.guess = lambda x, y: search(x, y)[0]
    m.more_starts = lambda x, y: search(x, y)[1:]


_TINY = 1e-300
_LIGAND_HELP = "concentration of the labelled ligand in this experiment"


def _add_auto(model: Model):
    model.auto = True
    _set_auto(model)
    _add(model)


_KIN = "Binding kinetics"
_add_auto(Model("assoc_kinetics", "Binding kinetics: association (X = time; needs ligand concentration L)",
                "Y = Bmax·kon·L / (kon·L + koff) · (1 − exp(−(kon·L + koff)·X))", ["kon", "koff", "Bmax", "L"],
                _assoc_kinetics, None, group=_KIN, constants=("L",), constant_help={"L": _LIGAND_HELP},
                linear=("Bmax",), hints=_h_kinetics, default_shared=("kon", "koff", "Bmax"), nonneg_x=True,
                lower=[_TINY, _TINY, -np.inf, 0.0],
                description="Specific binding over time after adding a ligand at concentration L. kon and koff can only "
                            "be separated by fitting several concentrations together (global fit). Subtract the "
                            "baseline first. kon is per concentration unit of L per time unit of X."))
_add_auto(Model("dissoc_kinetics", "Binding kinetics: dissociation (X = time since dissociation began)",
                "Y = NS + (Y0 − NS)·exp(−koff·X)", ["Y0", "koff", "NS"],
                lambda x, y0, koff, ns: ns + (y0 - ns) * np.exp(-koff * x), None, group=_KIN, linear=("Y0", "NS"),
                hints=lambda x, fixed: {"koff": 3 / (float(np.ptp(x)) or 1.0)}, default_shared=("koff", "NS"),
                nonneg_x=True, lower=[-np.inf, _TINY, -np.inf],
                description="Binding that decays after rebinding is prevented (dilution or excess unlabelled ligand). "
                            "NS is the signal that remains at long times; fix NS=0 for baseline-corrected data."))
_add_auto(Model("assoc_dissoc", "Binding kinetics: association then dissociation (needs L and start time T0)",
                "Y = association (X ≤ T0), then Y(T0)·exp(−koff·(X − T0))", ["kon", "koff", "Bmax", "L", "T0"],
                _assoc_dissoc, None, group=_KIN, constants=("L", "T0"),
                constant_help={"L": _LIGAND_HELP, "T0": "time at which dissociation was started"},
                linear=("Bmax",), hints=_h_kinetics, default_shared=("kon", "koff", "Bmax"), nonneg_x=True,
                lower=[_TINY, _TINY, -np.inf, 0.0, 0.0],
                description="One trace with both phases: the ligand is bound from time 0 to T0, then dissociates. "
                            "Subtract the baseline first."))
_add_auto(Model("competitive_ki", "Competitive binding: Ki (needs ligand concentration and its Kd)",
                "Y = Bottom + (Top − Bottom) / (1 + X / (Ki·(1 + L/KdL)))", ["Bottom", "Top", "Ki", "L", "KdL"],
                _competition, None, group="Competitive binding", constants=("L", "KdL"),
                constant_help={"L": _LIGAND_HELP, "KdL": "Kd of the labelled ligand (same unit as L)"},
                linear=("Bottom", "Top"), hints=_h_competition("L", "KdL"), default_shared=("Bottom", "Top"),
                nonneg_x=True, conc_x=True, lower=[-np.inf, -np.inf, _TINY, 0.0, _TINY],
                description="X is the concentration of the unlabelled competitor (0 allowed). Assumes one site, "
                            "equilibrium, and free concentrations equal to those added. Cheng–Prusoff: "
                            "IC50 = Ki·(1 + L/KdL)."))
_add_auto(Model("ki_enzyme", "Enzyme IC50 → Ki, competitive inhibitor (needs substrate S and Km)",
                "Y = Bottom + (Top − Bottom) / (1 + X / (Ki·(1 + S/Km)))", ["Bottom", "Top", "Ki", "S", "Km"],
                _competition, None, group="Enzyme inhibition", constants=("S", "Km"),
                constant_help={"S": "substrate concentration in the assay",
                               "Km": "Km of that substrate (same unit as S)"},
                linear=("Bottom", "Top"), hints=_h_competition("S", "Km"), default_shared=("Bottom", "Top"),
                nonneg_x=True, conc_x=True, lower=[-np.inf, -np.inf, _TINY, 0.0, _TINY],
                description="X is the inhibitor concentration. Valid for a competitive inhibitor with Hill slope 1: "
                            "IC50 = Ki·(1 + S/Km) (Cheng–Prusoff)."))


def _inhibition(mid, name, equation, params, func, extra=""):
    _add_auto(Model(mid, name, equation, params, func, None, group="Enzyme inhibition", constants=("I",),
                    constant_help={"I": "inhibitor concentration of this data set"}, linear=("Vmax",),
                    hints=_h_inhibition, default_shared=tuple(params[:-1]), nonneg_x=True,
                    lower=[-np.inf] + [_TINY] * (len(params) - 2) + [0.0],
                    description="Velocity (Y) against substrate concentration (X), one data set per inhibitor "
                                "concentration I, fitted together (global fit)." + extra))


_inhibition("inhib_competitive", "Enzyme inhibition: competitive (X = substrate; needs I)",
            "Y = Vmax·X / (Km·(1 + I/Ki) + X)", ["Vmax", "Km", "Ki", "I"],
            lambda x, vmax, km, ki, i: vmax * x / (km * (1 + i / ki) + x))
_inhibition("inhib_uncompetitive", "Enzyme inhibition: uncompetitive (X = substrate; needs I)",
            "Y = Vmax·X / (Km + X·(1 + I/Ki))", ["Vmax", "Km", "Ki", "I"],
            lambda x, vmax, km, ki, i: vmax * x / (km + x * (1 + i / ki)))
_inhibition("inhib_noncompetitive", "Enzyme inhibition: non-competitive (X = substrate; needs I)",
            "Y = Vmax·X / ((Km + X)·(1 + I/Ki))", ["Vmax", "Km", "Ki", "I"],
            lambda x, vmax, km, ki, i: vmax * x / ((km + x) * (1 + i / ki)))
_inhibition("inhib_mixed", "Enzyme inhibition: mixed (X = substrate; needs I)",
            "Y = Vmax·X / (Km·(1 + I/Ki) + X·(1 + I/(Alpha·Ki)))", ["Vmax", "Km", "Ki", "Alpha", "I"],
            lambda x, vmax, km, ki, alpha, i: vmax * x / (km * (1 + i / ki) + x * (1 + i / (alpha * ki))),
            " Alpha near 1 means non-competitive, Alpha much greater than 1 competitive, much less than 1 "
            "uncompetitive.")
_add_auto(Model("morrison", "Tight-binding inhibitor (Morrison): Ki (needs E, S and Km)",
                "Y = V0·(1 − ((E + X + Kapp) − √((E + X + Kapp)² − 4·E·X)) / (2·E)),  Kapp = Ki·(1 + S/Km)",
                ["V0", "Ki", "E", "S", "Km"], _morrison, None, group="Enzyme inhibition", constants=("E", "S", "Km"),
                constant_help={"E": "active enzyme concentration (same unit as X)",
                               "S": "substrate concentration (0 if not relevant; then Ki is the apparent Ki)",
                               "Km": "Km of the substrate (any positive number if S = 0)"},
                linear=("V0",), hints=_h_morrison, default_shared=("V0",), nonneg_x=True,
                lower=[-np.inf, _TINY, _TINY, 0.0, _TINY],
                description="For inhibitors so potent that binding to the enzyme lowers the free inhibitor "
                            "concentration (Ki not far above E). X is the total inhibitor concentration."))

#: the four inhibition mechanisms, for comparing them with each other
INHIBITION_MODELS = ("inhib_competitive", "inhib_uncompetitive", "inhib_noncompetitive", "inhib_mixed")
for _mid, _shared in (("4pl", ("Bottom", "Top")), ("3pl", ("Bottom", "Top")), ("5pl", ("Bottom", "Top")),
                      ("4pl_log", ("Bottom", "Top"))):
    MODELS[_mid].default_shared = _shared


# ------------------------------------------------------------ user-defined equations
class _EquationFunc:
    """``f(x, *params)`` of a typed equation, with its exact derivatives."""

    def __init__(self, equation):
        self.equation, self.names = equation, list(equation.params)

    def __call__(self, x, *p):
        return self.equation.value(x, dict(zip(self.names, p)))

    def jacobian(self, x, p):
        return self.equation.value_and_jacobian(x, dict(zip(self.names, p)), self.names)[1]


def custom_model(text: str) -> Model:
    """The model ``Y = f(x; parameters)`` typed by the user."""
    eq = parse_equation(text)
    m = Model(id="custom", name="Your own equation", equation=eq.text, params=list(eq.params), func=_EquationFunc(eq),
              guess=None, group="Custom", auto=True, linear=tuple(eq.linear), jumpy=tuple(eq.jumpy),
              switching=tuple(eq.switching))
    _set_auto(m)
    return m


# ------------------------------------------------------------ automatic starting values
def _guess_kind(name: str, x: np.ndarray, y: np.ndarray) -> tuple:
    """What size a parameter of a typed equation probably is, from its name."""
    n = name.lower().replace("_", "")
    width = float(np.ptp(x)) or 1.0
    top = float(np.max(np.abs(y))) or 1.0
    if re.match(r"(log|p(ic|ec|k))", n):
        return ("range", float(np.min(x)) - 0.2 * width, float(np.max(x)) + 0.2 * width)
    if re.match(r"(ec|ic|ac|dc|gi|cc|c|s)\d\d|k[dmis]|khalf|half|thalf|tau", n):
        return ("scale", _typical(x))
    if re.match(r"(x0|t0|mean|mid|mu|cent|peak|shift|xc)", n):
        return ("range", float(np.min(x)), float(np.max(x)))
    if re.match(r"(sd|sigma|width|w\d*$)", n):
        return ("scale", width / 4)
    if re.match(r"(hill|slopefactor|n\d*$|h\d*$|s$)", n):
        return ("hill",)
    if re.match(r"(kon|koff|kobs|kel|kin|kout|rate|lambda|k\d*$|kfast|kslow)", n):
        return ("rate", 3 / width, _typical(x))
    if re.match(r"(top|bottom|vmax|bmax|emax|amp|plat|base|y0|span|ns|background|ymax|ymin|height|resp)", n):
        return ("signed", top)
    return ("any", _typical(x), top, width)


def _draw(kind: tuple, rng, n: int) -> np.ndarray:
    spread = lambda centre, decades: centre * 10 ** rng.uniform(-decades, decades, n)   # noqa: E731
    sign = lambda p: np.where(rng.random(n) < p, -1.0, 1.0)                              # noqa: E731
    what = kind[0]
    if what == "range":
        return rng.uniform(kind[1], kind[2], n)
    if what == "scale":
        return spread(kind[1], 2.5)
    if what == "hill":
        return sign(0.2) * 10 ** rng.uniform(-0.5, 0.7, n)
    if what == "rate":
        return np.where(rng.random(n) < 0.75, spread(kind[1], 2.0), spread(1 / kind[2], 2.0))
    if what == "signed":
        return sign(0.15) * spread(kind[1], 1.0)
    x_typ, top, width = kind[1:]
    pool = np.array([1.0, x_typ, 1 / x_typ, 3 / width, top, width])
    return sign(0.2) * pool[rng.integers(0, len(pool), n)] * 10 ** rng.uniform(-2.5, 2.5, n)


def _oddness(names: list, kinds: list, q: np.ndarray) -> int:
    """How many parameters have an unexpected sign or order for their name."""
    odd = sum(1 for kind, v in zip(kinds, q) if kind[0] in ("hill", "rate", "scale") and v < 0)
    low = {n.lower(): v for n, v in zip(names, q)}
    return odd + int("top" in low and "bottom" in low and low["top"] < low["bottom"])


def auto_search(m: Model, x: np.ndarray, y: np.ndarray, sigma: np.ndarray | None = None, kinds: list | None = None,
                linear: Sequence[int] | None = None, keep: int = 6, seed: int = 0) -> list[list[float]]:
    """Starting values for a model about which nothing else is known, best first.

    Many parameter vectors are drawn over wide ranges suited to the data;
    parameters that enter linearly are solved exactly for each draw by linear
    least squares; the best draws are then refined."""
    names = m.params
    k = len(names)
    lo = np.full(k, -np.inf) if m.lower is None else np.asarray(m.lower, dtype=float)
    hi = np.full(k, np.inf) if m.upper is None else np.asarray(m.upper, dtype=float)
    lin = [i for i, p in enumerate(names) if p in m.linear] if linear is None else list(linear)
    non = [i for i in range(k) if i not in lin]
    w = np.ones(len(x)) if sigma is None else 1 / sigma
    rng = np.random.default_rng(seed)
    n_draws = 1 if not non else min(3000, 250 * 2 ** len(non), max(400, 300_000 // len(x)))
    draws = np.zeros((n_draws, k))
    if kinds is None:
        hints = m.hints(x, m.fixed) if m.hints else {}
        kinds = [("scale", hints[p]) if p in hints else _guess_kind(p, x, y) for p in names]
    for i in non:
        v = _draw(kinds[i], rng, n_draws)
        if np.isfinite(lo[i]) or np.isfinite(hi[i]):
            if np.isfinite(lo[i]) and np.isfinite(hi[i]):
                alt = rng.uniform(lo[i], hi[i], n_draws)
                v = np.where((v >= lo[i]) & (v <= hi[i]) & (rng.random(n_draws) < 0.5), v, alt)
            v = np.clip(v, lo[i], hi[i])
        draws[:, i] = v
    seen = np.zeros(len(x), dtype=bool)
    found = []
    with np.errstate(all="ignore"), warnings.catch_warnings():
        warnings.simplefilter("ignore")
        for q in draws:
            f0 = np.asarray(m.func(x, *q), dtype=float)
            seen |= np.isfinite(f0)
            if lin:
                A = np.empty((len(x), len(lin)))
                for c, i in enumerate(lin):
                    r = q.copy()
                    r[i] = 1.0
                    A[:, c] = m.func(x, *r) - f0
                A *= w[:, None]
                b = (y - f0) * w
                if not (np.all(np.isfinite(A)) and np.all(np.isfinite(b))):
                    continue
                scale = np.abs(A).max(axis=0)
                scale[scale == 0] = 1.0
                q[lin] = np.clip(np.linalg.lstsq(A / scale, b, rcond=None)[0] / scale, lo[lin], hi[lin])
                f0 = np.asarray(m.func(x, *q), dtype=float)
            ss = float(np.sum(((y - f0) * w) ** 2))
            if np.isfinite(ss):
                found.append((ss, len(found), q.copy()))
        if not found:
            if not seen.all():
                bad = ", ".join(f"{v:g}" for v in np.unique(x[~seen])[:5])
                raise AnalysisError(f"The equation gives no finite value at X = {bad} (for example the log of zero, "
                                    "or a division by zero). Change the equation or leave those rows out.")
            raise AnalysisError("The equation gives no finite values for these data. Check it, or give starting "
                                "values and bounds for the parameters.")
        found.sort(key=lambda t: t[0])
        chosen: list[np.ndarray] = []
        for ss, _, q in found:
            if all(np.any(np.abs(q - c) > 0.25 * (np.abs(q) + np.abs(c))) for c in chosen):
                chosen.append(q)
            if len(chosen) >= (2 * keep if len(non) < 4 else 6 * keep):
                break
        polished = []

        def polish(q):
            try:
                q2, _ = _lsq_exact(m, x, y, sigma, q, maxfev=80, partial=True)
                ss = float(np.sum(((y - m.func(x, *q2)) * w) ** 2))
            except (RuntimeError, ValueError, np.linalg.LinAlgError):
                return
            if np.isfinite(ss):
                polished.append((ss, len(polished), q2))

        for q in chosen:
            polish(q)
        # with several non-linear parameters a random draw rarely gets all of them right at once: redraw a few
        # of them at a time in the best solutions so far and refine again
        if len(non) >= 4 and polished:
            stale = 0
            for _ in range(40 * len(non)):
                polished.sort(key=lambda t: t[0])
                del polished[3 * keep:]
                best_so_far = polished[0][0]
                q = polished[int(rng.integers(0, min(3, len(polished))))][2].copy()
                for i in rng.choice(non, size=int(rng.integers(1, 3)), replace=False):
                    q[i] = draws[int(rng.integers(0, n_draws)), i]
                polish(q)
                stale = 0 if polished and min(t[0] for t in polished) < best_so_far * (1 - 1e-3) else stale + 1
                if stale >= 15 * len(non):
                    break
    # several labellings can describe one curve (a negative Hill slope with Top and Bottom swapped): among
    # equally good ones, take the natural labelling first
    least = min((ss for ss, _, _ in polished), default=0.0)
    polished.sort(key=lambda t: (t[0] > least * (1 + 1e-6), _oddness(names, kinds, t[2]), t[0]))
    best = [q for _, _, q in polished[:keep]] or [found[0][2]]
    return [[float(v) for v in q] for q in best]


def _inside(p0, lo, hi) -> list[float]:
    """``p0`` moved within the bounds (just inside a lower bound of a positive quantity)."""
    inside = [l * (1 + 1e-9) if l > 0 else l + 1e-12 if np.isfinite(l) else l for l in lo]
    return [min(max(v, l), h) for v, l, h in zip(p0, inside, hi)]


def _lsq_exact(m: Model, x, y, sigma, p0, maxfev: int = 20000, tight: bool = False, partial: bool = False):
    """:func:`_lsq` for typed equations, the kinetics / inhibition models and
    global fits: exact derivatives, parameters scaled by their effect (they may
    differ by many powers of ten), and points where a trial curve cannot be
    computed rejected instead of ending the fit."""
    k = len(p0)
    bounds = _bounds(m)
    lo, hi = bounds if bounds is not None else ([-np.inf] * k, [np.inf] * k)
    bounded = bool(np.any(np.isfinite(lo)) or np.any(np.isfinite(hi)))
    p0 = np.asarray(_inside(p0, lo, hi) if bounded else p0, dtype=float)
    w = np.ones(len(x)) if sigma is None else 1 / sigma
    exact = getattr(m.func, "jacobian", None)
    bad = 1e10 * (float(np.max(np.abs(y * w))) or 1.0)

    def residuals(p):
        r = (y - m.func(x, *p)) * w
        return np.where(np.isfinite(r), r, bad)

    def derivatives(p):
        if exact is not None:
            J = np.array(exact(x, p), dtype=float)
        else:
            J = np.empty((len(x), k))
            for i in range(k):
                h = max(1e-20 * abs(p[i]), 1e-200) if p[i] != 0 else 1e-20
                q = p.astype(complex)
                q[i] += 1j * h
                J[:, i] = np.imag(m.func(x, *q)) / h
        J = -J * w[:, None]
        J[~np.isfinite(J)] = 0.0
        return J

    with np.errstate(all="ignore"), warnings.catch_warnings():
        warnings.simplefilter("ignore")
        if np.all(residuals(p0) == bad):
            raise ValueError("the curve cannot be computed at the starting values")
        tol = 1e-15 if tight else 1e-13
        sol = optimize.least_squares(
            residuals, p0, jac=derivatives, bounds=(lo, hi), method="trf" if bounded or len(x) < k else "lm",
            x_scale="jac", ftol=tol, xtol=tol, gtol=tol, max_nfev=int(min(maxfev, max(3000, 500 * k))))
        if sol.status <= 0 and not partial:
            raise RuntimeError("the search for the best parameters did not finish")
        if np.any(np.abs(sol.fun) >= bad):
            raise RuntimeError("the curve cannot be computed at some points")
        J = derivatives(sol.x)
        cov = np.full((k, k), np.inf)
        norm = np.linalg.norm(J, axis=0)
        if len(x) > k and np.all(np.isfinite(norm)) and np.all(norm > 0):
            _, sv, vt = np.linalg.svd(J / norm, full_matrices=False)
            if sv[-1] > np.finfo(float).eps * max(J.shape) * sv[0]:
                cov = (vt.T / sv ** 2) @ vt / np.outer(norm, norm) * (float(np.sum(sol.fun ** 2)) / (len(x) - k))
    return np.asarray(sol.x, dtype=float), cov


# ------------------------------------------------------------ user settings
def parse_bounds(text: str, model: Model) -> dict[str, tuple[float, float]]:
    """``"k > 0, 0 <= Fraction <= 1"`` → ``{"k": (0, inf), "Fraction": (0, 1)}``."""
    out: dict[str, tuple[float, float]] = {}
    example = f"“{model.params[0]}>0” or “0<={model.params[0]}<=100”"
    for chunk in (c.strip() for c in (text or "").replace(";", ",").replace("\n", ",").split(",")):
        if not chunk:
            continue
        parts = [p.strip() for p in re.split(r"(<=|>=|<|>|≤|≥)", chunk)]
        fail = AnalysisError(f"Could not read the bound “{chunk}”. Write bounds like {example}.")
        if len(parts) not in (3, 5):
            raise fail
        ops = ["<" if o in ("<", "<=", "≤") else ">" for o in parts[1::2]]
        items = parts[0::2]
        at = next((i for i, v in enumerate(items) if _number(v) is None), None)
        if at is None or (len(items) == 3 and (at != 1 or ops[0] != ops[1])):
            raise fail
        name = _param_name(items[at], model)
        lo, hi = out.get(name, (-np.inf, np.inf))
        for i, v in enumerate(items):
            if i == at:
                continue
            value = _number(v)
            if value is None:
                raise fail
            below = (i < at) == (ops[min(i, at)] == "<")      # is ``value`` the lower limit?
            if below:
                lo = max(lo, value)
            else:
                hi = min(hi, value)
        if not lo < hi:
            raise AnalysisError(f"The bounds on {name} leave no room: the lower limit must be below the upper one "
                                "(to hold a parameter at one value, fix it instead).")
        out[name] = (lo, hi)
    return out


def _number(text: str) -> float | None:
    try:
        v = float(text.strip().replace("−", "-"))
    except ValueError:
        return None
    return v if np.isfinite(v) else None


def _param_name(name: str, model: Model) -> str:
    name = name.strip()
    if name in model.params:
        return name
    key = next((p for p in model.params if p.lower() == name.lower()), None)
    if key is None:
        raise AnalysisError(f"“{name}” is not a parameter of “{model.name}”. "
                            f"Its parameters are: {', '.join(model.params)}.")
    return key


def with_settings(model: Model, bounds: dict | None = None, starts: dict | None = None) -> Model:
    """A copy of ``model`` with the user's bounds and starting values."""
    if not bounds and not starts:
        return model
    m = replace(model, user_starts=dict(starts or {}))
    if bounds:
        lo = list(model.lower) if model.lower is not None else [-np.inf] * len(model.params)
        hi = list(model.upper) if model.upper is not None else [np.inf] * len(model.params)
        for name, (a, b) in bounds.items():
            i = model.params.index(name)
            lo[i], hi[i] = max(lo[i], a), min(hi[i], b)
            if not lo[i] < hi[i]:
                raise AnalysisError(f"The bounds on {name} are outside the values “{model.name}” allows for it.")
        m.lower, m.upper, m.user_bounded = lo, hi, True
    if m.auto:
        _set_auto(m)
    return m


def at_bounds(fit: "Fit") -> list[str]:
    """Parameters that ended up against one of the user's bounds."""
    if not fit.model.user_bounded:
        return []
    out = []
    for i, (name, v) in enumerate(zip(fit.model.params, fit.popt)):
        for bound in (fit.model.lower[i], fit.model.upper[i]):
            if np.isfinite(bound) and abs(v - bound) <= 1e-6 * max(abs(bound), abs(v), 1e-300):
                out.append(name)
                break
    return out


def model_choices() -> list[tuple[str, str]]:
    return [(m.id, m.name) for m in MODELS.values()]


def parse_constraints(text: str, model: Model, what: str = "constraint") -> dict[str, float]:
    """Parse ``"Bottom=0, Top=100"`` into ``{"Bottom": 0.0, "Top": 100.0}``.

    Names are matched case-insensitively against the model's parameters."""
    out: dict[str, float] = {}
    lookup = {p.lower(): p for p in model.params}
    for chunk in (c.strip() for c in (text or "").replace(";", ",").replace("\n", ",").split(",")):
        if not chunk:
            continue
        if "=" not in chunk:
            raise AnalysisError(
                f"Could not read the {what} “{chunk}”. Write {what}s as Name=value, "
                f"for example “{model.params[0]}=0”.")
        name, _, value = chunk.partition("=")
        key = name.strip() if name.strip() in model.params else lookup.get(name.strip().lower())
        if key is None:
            raise AnalysisError(
                f"“{name.strip()}” is not a parameter of “{model.name}”. "
                f"Its parameters are: {', '.join(model.params)}.")
        try:
            val = float(value.strip().replace("−", "-"))
        except ValueError:
            raise AnalysisError(f"The {what} “{chunk}” needs a number after the equals sign.") from None
        if not np.isfinite(val):
            raise AnalysisError(f"The {what} “{chunk}” needs a finite number.")
        out[key] = val
    return out


def constrain_model(model: Model, fixed: dict[str, float] | None) -> Model:
    """A copy of ``model`` in which the parameters in ``fixed`` are constants."""
    if not fixed:
        return model
    unknown = [k for k in fixed if k not in model.params]
    if unknown:
        raise AnalysisError(f"Unknown parameter(s) for “{model.name}”: {', '.join(unknown)}.")
    free_idx = [i for i, p in enumerate(model.params) if p not in fixed]
    if not free_idx:
        raise AnalysisError("Every parameter is fixed, so there is nothing left to fit.")
    template = [fixed.get(p, np.nan) for p in model.params]
    for i, p in enumerate(model.params):
        if p in fixed:
            lo = model.lower[i] if model.lower is not None else -np.inf
            hi = model.upper[i] if model.upper is not None else np.inf
            if not (lo <= fixed[p] <= hi):
                raise AnalysisError(f"{p} cannot be fixed to {fixed[p]:g} in “{model.name}” (outside its allowed range).")

    def func(x, *free):
        full = list(template)
        for i, v in zip(free_idx, free):
            full[i] = v
        return model.func(x, *full)

    if hasattr(model.func, "jacobian"):
        def derivatives(x, p):
            full = list(template)
            for i, v in zip(free_idx, p):
                full[i] = v
            return model.func.jacobian(x, full)[:, free_idx]
        func.jacobian = derivatives

    def guess(x, y):
        g = list(model.guess(x, y))
        return [g[i] for i in free_idx]

    more = None
    if model.more_starts is not None and not model.auto:
        def more(x, y):
            return [[g[i] for i in free_idx] for g in model.more_starts(x, y)]

    eq = model.equation + "   [fixed: " + ", ".join(f"{k} = {v:g}" for k, v in fixed.items()) + "]"
    kept = [model.params[i] for i in free_idx]
    out = replace(model, equation=eq, params=kept, func=func, guess=guess,
                  lower=None if model.lower is None else [model.lower[i] for i in free_idx],
                  upper=None if model.upper is None else [model.upper[i] for i in free_idx],
                  fixed={**model.fixed, **fixed}, more_starts=more,
                  constants=tuple(c for c in model.constants if c in kept),
                  linear=tuple(p for p in model.linear if p in kept),
                  user_starts={k: v for k, v in model.user_starts.items() if k in kept})
    if model.auto:
        _set_auto(out)       # search with the fixed values in place
    return out


def jacobian(func: Callable, x, p) -> np.ndarray | None:
    """Derivatives of ``func(x, *p)`` with respect to every parameter, by the
    complex-step method: exact to rounding error whatever the size of the
    parameter (finite differences fail for an EC50 of 1e-9 mol/L, or for a
    plateau near zero). ``None`` when the function cannot be differentiated so."""
    x = np.asarray(x, dtype=float)
    p = np.asarray(p, dtype=float)
    exact = getattr(func, "jacobian", None)
    if exact is not None:        # typed equations and global fits bring their own exact derivatives
        with np.errstate(all="ignore"):
            value = np.broadcast_to(np.asarray(func(x, *p), dtype=float), x.shape)
            J = np.array(exact(x, p), dtype=float)
        J[~np.isfinite(J) & np.isfinite(value)[:, None]] = 0.0
        return J if np.all(np.isfinite(J)) else None
    J = np.empty((len(x), len(p)))
    try:
        with np.errstate(all="ignore"):
            value = np.broadcast_to(np.asarray(func(x, *p), dtype=float), x.shape)
            for i in range(len(p)):
                h = max(1e-20 * abs(p[i]), 1e-200) if p[i] != 0 else 1e-20
                q = p.astype(complex)
                q[i] += 1j * h
                J[:, i] = np.imag(func(x, *q)) / h
    except (TypeError, ValueError):
        return None
    # overflow in complex arithmetic (a curve far on its plateau): the slope there is zero
    J[~np.isfinite(J) & np.isfinite(value)[:, None]] = 0.0
    return J if np.all(np.isfinite(J)) else None


def _covariance(m: "Model", x, y, sigma, popt) -> np.ndarray | None:
    """Asymptotic covariance of the parameters, (JᵀWJ)⁻¹·SS/df, computed with
    exact derivatives and column scaling so that parameters of very different
    size do not lose precision. Infinite when the data do not determine every
    parameter; ``None`` when it cannot be computed here."""
    J = jacobian(m.func, x, popt)
    n, p = len(x), len(popt)
    if J is None or n <= p:
        return None
    with np.errstate(all="ignore"):
        res = y - m.func(x, *popt)
        if sigma is not None:
            J, res = J / sigma[:, None], res / sigma
        ss = float(np.sum(res ** 2))
        norm = np.linalg.norm(J, axis=0)
        if not np.isfinite(ss) or not np.all(np.isfinite(norm)):
            return None
        if np.any(norm == 0):
            return np.full((p, p), np.inf)
        _, sv, vt = np.linalg.svd(J / norm, full_matrices=False)
        if sv[-1] <= np.finfo(float).eps * max(n, p) * sv[0]:
            return np.full((p, p), np.inf)
        return (vt.T / sv ** 2) @ vt / np.outer(norm, norm) * (ss / (n - p))


def _refine(m: "Model", x, y, sigma, popt) -> np.ndarray:
    """Gauss–Newton steps with exact derivatives from a least-squares solution.
    The solvers stop when the sum of squares no longer changes much, which
    leaves the parameters with only about five correct digits on hard problems.
    A step is kept only if it does not increase the sum of squares, and none is
    taken where the parameters are barely determined."""
    w = np.ones(len(x)) if sigma is None else 1 / sigma
    bounds = _bounds(m)
    p = np.asarray(popt, dtype=float)

    def residuals(q):
        with np.errstate(all="ignore"):
            return (y - m.func(x, *q)) * w

    def newton(q, res):
        """The Gauss–Newton step at ``q`` and its size (the change it predicts in
        the residuals), or ``None`` where the parameters are barely determined."""
        J = jacobian(m.func, x, q)
        if J is None:
            return None
        J = J * w[:, None]
        norm = np.linalg.norm(J, axis=0)
        if not np.all(np.isfinite(norm)) or np.any(norm == 0):
            return None
        u, sv, vt = np.linalg.svd(J / norm, full_matrices=False)
        if sv[-1] <= 1e-8 * sv[0]:
            return None
        along = u.T @ res
        step = vt.T @ (along / sv) / norm
        return step, float(np.linalg.norm(along))

    res = residuals(p)
    with np.errstate(over="ignore"):
        ss = float(np.sum(res ** 2))
    here = newton(p, res) if np.isfinite(ss) else None
    for _ in range(40):
        if here is None or np.all(np.abs(here[0]) <= 1e-12 * np.abs(p)):
            break
        for fraction in (1.0, 0.5, 0.25, 0.125):
            new = p + fraction * here[0]
            if bounds is not None and (np.any(new < bounds[0]) or np.any(new > bounds[1])):
                continue
            new_res = residuals(new)
            with np.errstate(over="ignore"):
                new_ss = float(np.sum(new_res ** 2))
            if not new_ss <= ss * (1 + 1e-10):
                continue
            there = newton(new, new_res)
            if there is not None and there[1] < here[1]:     # only while the steps shrink
                p, res, ss, here = new, new_res, min(ss, new_ss), there
                break
        else:
            break
    return p


def _solve_linear(m: "Model", x, y, sigma, popt) -> np.ndarray:
    """The parameters that enter linearly, solved exactly given the others (the
    iterative solver can stop short of this next to a kink of a typed equation).
    Kept only if the sum of squares does not rise."""
    lin = [i for i, p in enumerate(m.params) if p in m.linear]
    if not lin:
        return popt
    w = np.ones(len(x)) if sigma is None else 1 / sigma
    lo, hi = _bounds(m) or ([-np.inf] * len(popt), [np.inf] * len(popt))
    p = np.asarray(popt, dtype=float)
    with np.errstate(all="ignore"):
        J = jacobian(m.func, x, p)
        if J is None:
            return p
        r = (y - m.func(x, *p)) * w
        A = J[:, lin] * w[:, None]
        scale = np.linalg.norm(A, axis=0)
        if not np.all(np.isfinite(scale)) or np.any(scale == 0):
            return p
        new = p.copy()
        new[lin] += np.linalg.lstsq(A / scale, r, rcond=1e-12)[0] / scale
        if np.any(new < lo) or np.any(new > hi):
            return p
        if float(np.sum(((y - m.func(x, *new)) * w) ** 2)) <= float(np.sum(r ** 2)):
            return new
    return p


@dataclass
class Fit:
    model: Model
    x: np.ndarray
    y: np.ndarray
    popt: np.ndarray
    pcov: np.ndarray
    weights: np.ndarray | None = None
    converged: bool = True
    weighting: str = "none"
    params: dict = field(default_factory=dict)
    se: dict = field(default_factory=dict)
    ci: dict = field(default_factory=dict)

    def __post_init__(self):
        n, p = len(self.x), len(self.popt)
        self.n, self.k = n, p
        self.dof = n - p
        self.fitted = self.model.func(self.x, *self.popt)
        self.residuals = self.y - self.fitted
        w = self.weights if self.weights is not None else np.ones(n)
        self.ss_res = float(np.sum(w * self.residuals ** 2))
        ybar = np.average(self.y, weights=w)
        self.ss_tot = float(np.sum(w * (self.y - ybar) ** 2))
        self.r2 = 1 - self.ss_res / self.ss_tot if self.ss_tot > 0 else float("nan")
        self.adj_r2 = (1 - (1 - self.r2) * (n - 1) / self.dof) if self.dof > 0 else float("nan")
        self.sy_x = float(np.sqrt(self.ss_res / self.dof)) if self.dof > 0 else float("nan")
        if self.ss_res > 0 and n > 0:
            kk = p + 1
            self.aic = n * np.log(self.ss_res / n) + 2 * kk
            self.aicc = self.aic + (2 * kk * (kk + 1)) / (n - kk - 1) if n - kk - 1 > 0 else float("nan")
        else:
            self.aic = self.aicc = float("nan")
        with np.errstate(invalid="ignore"):
            se = np.sqrt(np.diag(self.pcov))
        tcrit = stats.t.ppf(0.975, self.dof) if self.dof > 0 else float("nan")
        for name, val, s in zip(self.model.params, self.popt, se):
            self.params[name] = float(val)
            self.se[name] = float(s)
            self.ci[name] = (float(val - tcrit * s), float(val + tcrit * s))

    def predict(self, x) -> np.ndarray:
        return self.model.func(np.asarray(x, dtype=float), *self.popt)

    def _jac(self, x: np.ndarray) -> np.ndarray:
        p = self.popt
        exact = jacobian(self.model.func, x, p)
        if exact is not None:
            return exact
        J = np.empty((len(x), len(p)))
        for i in range(len(p)):
            h = 1e-6 * (abs(p[i]) or 1e-6)
            up, dn = p.copy(), p.copy()
            up[i] += h
            dn[i] -= h
            J[:, i] = (self.model.func(x, *up) - self.model.func(x, *dn)) / (2 * h)
        return J

    def band(self, x, kind: str = "confidence", level: float = 0.95):
        """Delta-method confidence (or prediction) band at ``x``."""
        x = np.asarray(x, dtype=float)
        yhat = self.predict(x)
        if self.dof <= 0 or not np.all(np.isfinite(self.pcov)):
            nan = np.full_like(yhat, np.nan)
            return nan, nan
        J = self._jac(x)
        var = np.einsum("ij,jk,ik->i", J, self.pcov, J)
        if kind == "prediction":
            # scatter of one new observation; with weighting its variance is Sy.x² / weight
            if self.weighting in ("1/y", "1/y_obs"):
                scale = np.abs(yhat)
            elif self.weighting in ("1/y2", "1/y2_obs"):
                scale = yhat ** 2
            elif self.weights is not None:
                scale = float(np.mean(1 / self.weights))
            else:
                scale = 1.0
            var = var + self.sy_x ** 2 * scale
        half = stats.t.ppf(0.5 + level / 2, self.dof) * np.sqrt(np.maximum(var, 0))
        return yhat - half, yhat + half

    # ------------------------------------------------ profile likelihood
    def _profile_ss(self, index: int, value: float, start: np.ndarray,
                    thorough: bool = False) -> tuple[float, np.ndarray]:
        """Weighted SS with parameter ``index`` held at ``value`` and all
        other parameters re-optimised (starting from ``start``; with
        ``thorough`` also from the model's own guess and perturbed starts, to
        escape a local minimum)."""
        names = self.model.params
        sigma = None if self.weights is None else 1 / np.sqrt(self.weights)
        w = self.weights if self.weights is not None else 1.0
        if len(names) == 1:
            pred = self.model.func(self.x, value)
            return float(np.sum(w * (self.y - pred) ** 2)), np.empty(0)
        cm = constrain_model(self.model, {names[index]: float(value)})
        starts = [np.asarray(start, dtype=float)]
        maxfev = 300 * len(names)
        if thorough:
            try:
                if cm.auto:      # a fresh search each time would be slow: start again from the best fit
                    starts.append(np.delete(self.popt, index))
                else:
                    starts.append(np.asarray([float(v) for v in cm.guess(self.x, self.y)]))
            except Exception:
                pass
            rng = np.random.default_rng(1)
            starts += [starts[0] * rng.uniform(0.5, 2.0, len(starts[0])) for _ in range(2)]
        best: tuple[float, np.ndarray] | None = None
        for s0 in starts:
            self._profile_budget -= 1
            if self._profile_budget < 0:
                raise RuntimeError("profile search budget exhausted")
            try:
                others, _ = _lsq(cm, self.x, self.y, sigma, s0, maxfev)
                ss = float(np.sum(w * (self.y - cm.func(self.x, *others)) ** 2))
            except Exception:
                continue
            if np.isfinite(ss) and (best is None or ss < best[0]):
                best = (ss, others)
        if best is None:
            raise RuntimeError("profile refit failed")
        return best

    def profile_ci(self, level: float = 0.95) -> dict:
        """Asymmetric profile-likelihood confidence intervals, as Prism
        reports by default (and R's ``confint(nls)``).

        For each parameter the limit is the value at which the sum of squares,
        re-minimised over all *other* parameters, has risen to
        ``SS_min · (1 + F(level; 1, dof) / dof)``. A limit that cannot be
        found (the SS never rises that far, the parameter runs into a bound of
        the model, the refit fails, or the search uses up its budget of
        refits) is NaN — "very wide" in Prism's terms.
        With weighting, the weights of the best fit are kept fixed."""
        cache = self.__dict__.setdefault("_profile_cache", {})
        if level in cache:
            return cache[level]
        names = self.model.params
        out = {n: (float("nan"), float("nan")) for n in names}
        if self.dof > 0 and self.ss_res > 0 and np.all(np.isfinite(self.popt)):
            target = self.ss_res * (1 + stats.f.ppf(level, 1, self.dof) / self.dof)
            bounds = _bounds(self.model)
            for i, name in enumerate(names):
                lims = []
                for sign in (-1.0, 1.0):
                    self._profile_budget = 70     # refits allowed per limit; beyond that the limit is "very wide"
                    bound = None if bounds is None else bounds[0 if sign < 0 else 1][i]
                    try:
                        with np.errstate(all="ignore"):
                            lims.append(self._profile_limit(i, sign, target, bound))
                    except Exception:
                        lims.append(float("nan"))
                out[name] = (lims[0], lims[1])
        cache[level] = out
        return out

    def _profile_limit(self, i: int, sign: float, target: float, bound: float | None) -> float:
        best = float(self.popt[i])
        se = self.se[self.model.params[i]]
        step = se if np.isfinite(se) and se > 0 else max(abs(best) * 0.1, 1e-3)
        prev_v, prev_p = best, np.delete(self.popt, i)
        delta = step * 0.5
        for _ in range(40):
            v = prev_v + sign * delta
            at_bound = False
            if bound is not None and np.isfinite(bound) and (v - bound) * sign >= 0:
                v, at_bound = float(bound), True
            ss, p = self._profile_ss(i, v, prev_p)
            if ss >= target:        # make sure this is not a stuck refit before trusting it
                ss, p = self._profile_ss(i, v, prev_p, thorough=True)
            if ss >= target:
                state = {"p": prev_p}

                def g(val):
                    s_, p_ = self._profile_ss(i, val, state["p"])
                    return s_ - target
                root = float(optimize.brentq(g, prev_v, v, xtol=1e-7 * max(abs(best), step), rtol=1e-9, maxiter=60))
                ss_r, p_r = self._profile_ss(i, root, prev_p, thorough=True)
                if ss_r >= target * (1 - 1e-4):
                    return root
                prev_v, prev_p = root, p_r      # the crossing was an artefact of a local minimum: keep going
                continue
            if at_bound or abs(v - best) > 1e6 * step:
                return float("nan")
            prev_v, prev_p = v, p
            delta *= 2.0
        return float("nan")

    def equation_text(self, digits: int = 4) -> str:
        """The fitted equation with numbers, e.g. for graph legends."""
        parts = [f"{k} = {v:.{digits}g}" for k, v in self.params.items()]
        return ", ".join(parts)

    def solve_x(self, y_target: float) -> float:
        """Interpolate: the x within (slightly beyond) the data range where the
        curve equals ``y_target``; NaN when there is no crossing."""
        lo, hi = float(np.min(self.x)), float(np.max(self.x))
        pad = (hi - lo) * 0.5
        lo2 = lo - pad if not self.model.positive_x else max(lo / 10, 1e-300)
        hi2 = hi + pad if not self.model.positive_x else hi * 10
        if self.model.positive_x:
            grid = np.geomspace(lo2, hi2, 2000)
        else:
            grid = np.linspace(lo2, hi2, 2000)
        if (self.model.auto and lo >= 0 and hi > 0) or self.model.nonneg_x:
            # X may be a concentration over several powers of ten, and cannot be negative
            positive = self.x[self.x > 0]
            low = float(np.min(positive)) / 10 if len(positive) else hi / 1000
            grid = np.union1d(np.linspace(max(lo2, 0.0), hi * 10, 2000), np.geomspace(low, hi * 10, 2000))
        with np.errstate(all="ignore"):
            f = self.predict(grid) - y_target
        ok = np.isfinite(f)
        grid, f = grid[ok], f[ok]
        sign = np.where(np.diff(np.sign(f)) != 0)[0]
        if len(sign) == 0:
            return float("nan")
        # prefer a crossing inside the observed x range
        best = min(sign, key=lambda i: 0 if lo <= grid[i] <= hi else 1)
        try:
            # tolerance relative to the bracket: X may be 1e-12 mol/L
            return float(optimize.brentq(lambda v: float(self.predict([v])[0]) - y_target,
                                         grid[best], grid[best + 1],
                                         xtol=max(abs(grid[best + 1] - grid[best]) * 1e-10, 1e-300)))
        except ValueError:
            return float("nan")


def fit_model(model_id: str | Model, x, y, weighting: str = "none", maxfev: int = 20000,
              fixed: dict[str, float] | None = None, sigma0: np.ndarray | None = None) -> Fit:
    """Least-squares fit of a built-in model.

    ``weighting`` (see ``WEIGHTINGS``): "none"; "1/y" (Poisson) and "1/y2"
    (relative) weight by the *fitted* Y through iteratively reweighted least
    squares, as Prism does; "1/y_obs" / "1/y2_obs" use the observed Y (as
    ``nls(weights = 1/y^2)`` in R); "1/sd2" uses the SD of the replicates at
    each X.
    ``fixed``: parameters to hold constant, e.g. ``{"Bottom": 0, "Top": 100}``.
    ``model_id`` may also be a :class:`Model` instance.
    ``sigma0``: the SD scale of each point, worked out by the caller (global fits
    weight within each data set); it replaces the one computed from ``x``.
    """
    if isinstance(model_id, Model):
        m = model_id
    elif model_id not in MODELS:
        raise AnalysisError(f"Unknown model: {model_id}")
    else:
        m = MODELS[model_id]
    m = constrain_model(m, fixed)
    if m.constants:
        what = "; ".join(f"{c} = the {m.constant_help.get(c, 'known value')}" for c in m.constants)
        raise AnalysisError(
            f"“{m.name}” needs values that are known from the experiment and are not fitted: {what}. Enter them as "
            f"{', '.join(c + '=…' for c in m.constants)} (in “Fix parameters”, or as known values for each data set "
            "in a global fit).")
    stuck = [p for p in m.jumpy if p in m.params]
    if stuck:
        raise AnalysisError(
            f"{', '.join(stuck)} only changes the curve in steps (it sits inside a condition, floor, ceil or round), "
            "so least squares cannot estimate it. Fix it to a value.")
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    keep = np.isfinite(x) & np.isfinite(y)
    if m.positive_x:
        keep &= x > 0
    if m.nonneg_x:
        keep &= x >= 0
    x, y = x[keep], y[keep]
    if sigma0 is not None:
        sigma0 = np.asarray(sigma0, dtype=float)[keep]
    if len(x) < len(m.params) + 1:
        need = len(m.params) + 1
        extra = " with X > 0" if m.positive_x else ""
        raise AnalysisError(
            f"“{m.name}” has {len(m.params)} parameters and needs at least {need} points{extra}; "
            f"only {len(x)} are available.")
    if np.ptp(x) == 0:
        raise AnalysisError("All X values are identical, so a curve cannot be fitted.")
    sigma = _initial_sigma(weighting, x, y) if sigma0 is None else sigma0
    try:
        p0 = [float(v) for v in m.guess(x, y)]
    except Exception:
        p0 = [1.0] * len(m.params)
    p0 = [v if np.isfinite(v) else 1.0 for v in p0]
    starts = [p0]
    if m.more_starts is not None:
        try:
            starts += [s for s in m.more_starts(x, y) if np.all(np.isfinite(s))]
        except (ValueError, FloatingPointError, np.linalg.LinAlgError):
            pass
    n_user = 0
    if m.user_starts:
        # the user's values go first, completed by (and then competing with) the automatic ones
        overlaid = [[m.user_starts.get(p, v) for p, v in zip(m.params, s)] for s in starts]
        starts = overlaid + starts
        n_user = len(overlaid)
    informed = len(starts)
    rng = np.random.default_rng(0)
    for _ in range(6):
        starts.append([v * float(rng.uniform(0.3, 3.0)) if v != 0 else float(rng.normal(0, 1)) for v in p0])
    best = None
    user_ss = None
    last_err: Exception | None = None
    for i_start, s in enumerate(starts):
        try:
            popt, pcov = _lsq(m, x, y, sigma, s, maxfev)
            res = y - m.func(x, *popt)
            ss = float(np.sum((res / (sigma if sigma is not None else 1.0)) ** 2))
            if not np.isfinite(ss):
                continue
            if i_start < n_user:
                user_ss = ss if user_ss is None else min(ss, user_ss)
            margin = 1e-6 if n_user and i_start >= n_user else 1e-9   # ties go to the user's solution
            # (and a difference at the level of rounding, in a near-perfect fit, is a tie too)
            floor = 1e-20 * float(np.sum((y / (sigma if sigma is not None else 1.0)) ** 2)) if n_user else 0.0
            if best is None or ss < best[0] * (1 - margin) - floor:
                best = (ss, popt, pcov)
        except Exception as exc:  # RuntimeError (no convergence) / ValueError
            last_err = exc
        if i_start >= informed - 1 and best is not None and np.all(np.isfinite(best[2])):
            break   # the informed starts converged cleanly; good enough
    if best is None:
        raise AnalysisError(
            f"The fit of “{m.name}” did not converge. The model may not describe these data; "
            f"try a different model. ({last_err})")
    _, popt, pcov = best
    if weighting in ("1/y", "1/y2"):
        # Iteratively reweighted least squares: weights from the *fitted* Y,
        # recomputed after every fit until the parameters stop changing.
        converged = False
        for _ in range(100):
            sigma = _sigma_from(weighting, m.func(x, *popt), y)
            try:
                new, pcov = _lsq(m, x, y, sigma, popt, maxfev, tight=True)
                new = _refine(m, x, y, sigma, new)
            except Exception as exc:
                raise AnalysisError(
                    f"The weighted fit of “{m.name}” did not converge ({exc}). "
                    "Try no weighting or a different model.") from None
            moved = np.abs(new - popt)
            change = np.max(moved / (np.abs(popt) + 1e-12))
            popt = new
            if change < 1e-9:
                converged = True
                break
        if not converged:
            # rounding can keep an ill-conditioned fit moving in the last digits:
            # settled all the same if that is negligible next to the uncertainty
            with np.errstate(invalid="ignore"):
                converged = bool(np.all(moved <= 1e-4 * np.sqrt(np.diag(pcov))))
        if not converged or not np.all(np.isfinite(popt)):
            raise AnalysisError(
                f"The weighted fit of “{m.name}” did not settle on stable weights. "
                "Try no weighting or a different model.")
        sigma = _sigma_from(weighting, m.func(x, *popt), y)
    else:
        popt = _refine(m, x, y, sigma, popt)
    if m.auto:
        popt = _solve_linear(m, x, y, sigma, popt)
    cov = _covariance(m, x, y, sigma, popt)
    if cov is not None:
        pcov = cov
    popt, pcov = _fast_phase_first(m, np.asarray(popt, dtype=float), np.asarray(pcov, dtype=float))
    weights = None if sigma is None else 1 / sigma ** 2
    out = Fit(model=m, x=x, y=y, popt=np.asarray(popt, dtype=float),
              pcov=np.asarray(pcov, dtype=float), weights=weights, weighting=weighting)
    out.start_beaten = user_ss is not None and best[0] < user_ss * (1 - 1e-4)
    return out


def _fast_phase_first(m: Model, popt: np.ndarray, pcov: np.ndarray):
    """The two phases of a two-phase decay are interchangeable: report the one
    with the larger rate constant as the fast one."""
    if m.id == "exp_decay2" and not m.fixed and not m.user_bounded and not m.user_starts and popt[2] < popt[4]:
        order = [0, 3, 4, 1, 2]
        return popt[order], pcov[np.ix_(order, order)]
    return popt, pcov


WEIGHTINGS = {
    "none": "No weighting",
    "1/y": "1/Y (Poisson; weights from the fitted Y)",
    "1/y2": "1/Y² (relative; weights from the fitted Y)",
    "1/y_obs": "1/Y (weights from the observed Y)",
    "1/y2_obs": "1/Y² (weights from the observed Y)",
    "1/sd2": "1/SD² of the replicates at each X",
}


def _sigma_from(weighting: str, basis: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Standard-deviation scale per point for 1/Y or 1/Y² weighting, given
    the Y values (observed or fitted) the weights are based on."""
    a = np.abs(np.asarray(basis, dtype=float))
    scale = float(np.max(np.abs(y))) if len(y) else 1.0
    floor = max(scale * 1e-6, 1e-300)
    a = np.where(np.isfinite(a) & (a > floor), a, floor)
    return np.sqrt(a) if weighting.startswith("1/y") and "2" not in weighting else a


def _initial_sigma(weighting: str, x: np.ndarray, y: np.ndarray) -> np.ndarray | None:
    if weighting in (None, "", "none"):
        return None
    if weighting in ("1/y", "1/y2", "1/y_obs", "1/y2_obs"):
        ay = np.abs(y)
        ay = np.where(ay == 0, np.min(ay[ay > 0]) if np.any(ay > 0) else 1.0, ay)
        return _sigma_from(weighting, ay, y)
    if weighting == "1/sd2":
        sd = np.empty(len(x))
        for ux in np.unique(x):
            sel = x == ux
            if sel.sum() < 2:
                raise AnalysisError(
                    "Weighting by 1/SD² needs at least two replicate Y values at every X, "
                    f"but X = {ux:g} has only one.")
            sd[sel] = np.std(y[sel], ddof=1)
        if np.any(sd <= 0):
            raise AnalysisError(
                "Weighting by 1/SD² is impossible because the replicates at some X values are identical (SD = 0).")
        return sd
    raise AnalysisError(f"Unknown weighting: {weighting}")


def _bounds(m: Model):
    if m.lower is None and m.upper is None:
        return None
    lo = list(m.lower) if m.lower is not None else [-np.inf] * len(m.params)
    hi = list(m.upper) if m.upper is not None else [np.inf] * len(m.params)
    return lo, hi


def _unit_sensitive(p0, y) -> bool:
    """Are the numbers so small or large that the bounded solver's absolute
    step and tolerances (which assume values near 1) would go wrong?"""
    sizes = [abs(v) for v in p0 if v != 0]
    top = float(np.max(np.abs(y))) if len(y) else 1.0
    return bool((sizes and (min(sizes) < 1e-5 or max(sizes) > 1e6)) or not 1e-4 <= top <= 1e6)


def _lsq(m: Model, x, y, sigma, p0, maxfev: int = 20000, tight: bool = False):
    """One (weighted) least-squares fit from ``p0``; raises when it fails."""
    if m.auto or hasattr(m.func, "jacobian"):
        return _lsq_exact(m, x, y, sigma, p0, maxfev, tight)
    bounds = _bounds(m)
    kw = dict(p0=list(p0), sigma=sigma, absolute_sigma=False, maxfev=maxfev)
    if tight:
        kw.update(ftol=1e-13, xtol=1e-13)
    if bounds is not None:
        # a start below a lower bound moves just inside it (an EC50 bound of
        # 1e-300 must not lift a start of 1e-9 mol/L to something larger)
        inside = [l * (1 + 1e-9) if l > 0 else l + 1e-12 if np.isfinite(l) else l for l in bounds[0]]
        kw["p0"] = [min(max(v, l), h) for v, l, h in zip(p0, inside, bounds[1])]
        kw["bounds"] = bounds
    def solve(**extra):
        with np.errstate(all="ignore"), warnings.catch_warnings():
            warnings.simplefilter("ignore")
            return optimize.curve_fit(m.func, x, y, **{**kw, **extra})

    # The bounded solver's own finite differences use a step of at least 1.5e-8,
    # which is meaningless for an EC50 or Kd of 1e-9. For such values give it exact
    # derivatives, scale each parameter by its effect, and drop the absolute
    # gradient test. (With no finite bound, curve_fit uses the unbounded solver.)
    if (bounds is not None and np.any(np.isfinite(bounds)) and _unit_sensitive(kw["p0"], y)
            and jacobian(m.func, x, kw["p0"]) is not None):
        def derivatives(xx, *p):
            J = jacobian(m.func, xx, p)
            if J is None:
                raise RuntimeError("the model cannot be differentiated here")
            return J
        scaled = dict(jac=derivatives, x_scale="jac", gtol=None)
        try:
            popt, pcov = solve(**scaled)
        except (RuntimeError, ValueError):
            popt, pcov = solve()
    else:
        popt, pcov = solve()
    return np.asarray(popt, dtype=float), np.asarray(pcov, dtype=float)


def compare_fits(simple: Fit, complex_: Fit) -> dict:
    """Extra-sum-of-squares F test between two nested fits of the same data."""
    df1 = simple.dof - complex_.dof
    if df1 <= 0 or complex_.dof <= 0:
        return {"F": float("nan"), "df1": df1, "df2": complex_.dof, "p": float("nan")}
    F = ((simple.ss_res - complex_.ss_res) / df1) / (complex_.ss_res / complex_.dof)
    p = float(stats.f.sf(F, df1, complex_.dof)) if F > 0 else 1.0
    return {"F": float(F), "df1": int(df1), "df2": int(complex_.dof), "p": p}
