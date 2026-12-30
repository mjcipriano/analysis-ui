"""Global (simultaneous) fitting of one model to several data sets.

Some parameters are *shared* (one value for all data sets), the others are
fitted separately for each, and each data set may have its own known constants
(ligand or inhibitor concentration).

The data sets are stacked into one composite model whose X is the row number,
so everything a single curve fit offers (standard errors from the joint
covariance, profile-likelihood intervals, weighting, AICc) applies to the
global fit without a second implementation.

    g = fit_global(model, [DataSet("1 nM", x, y, {"L": 1.0}), …], shared=["kon", "koff", "Bmax"])
    g.fit            the composite Fit (parameters "kon", "Y0 [1 nM]", …)
    g.views["1 nM"]  an ordinary Fit of that data set, for predictions and bands
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Sequence

import numpy as np

from . import curvefit
from .curvefit import Fit, Model, constrain_model, fit_model
from .errors import AnalysisError

MAX_SETS = 100
MAX_PARAMS = 200


@dataclass
class DataSet:
    name: str
    x: np.ndarray
    y: np.ndarray
    constants: dict = field(default_factory=dict)


@dataclass
class GlobalFit:
    model: Model                    # the model as chosen (nothing fixed yet)
    fit: Fit                        # composite fit over all points
    sets: list[DataSet]             # only the points that were used
    free: list[str]                 # fitted parameters of the model
    shared: list[str]
    index: list[np.ndarray]         # per data set: position of each free parameter in the composite
    views: dict                     # name -> Fit of one data set
    fixed: dict

    def ci(self, method: str) -> dict:
        """95 % intervals of the composite parameters."""
        return self.fit.profile_ci() if method == "profile" else self.fit.ci

    def view_ci(self, name: str, method: str) -> dict:
        """95 % intervals of the parameters of one data set."""
        i = [d.name for d in self.sets].index(name)
        ci = self.ci(method)
        return {p: ci[self.fit.model.params[j]] for p, j in zip(self.free, self.index[i])}

    def values(self, name: str) -> dict:
        return dict(self.views[name].params)


def _usable(model: Model, x, y) -> tuple[np.ndarray, np.ndarray]:
    x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
    keep = np.isfinite(x) & np.isfinite(y)
    if model.positive_x:
        keep &= x > 0
    if model.nonneg_x:
        keep &= x >= 0
    return x[keep], y[keep]


def _raw_jacobian(m: Model, x, p) -> np.ndarray:
    exact = getattr(m.func, "jacobian", None)
    if exact is not None:
        return np.array(exact(x, p), dtype=float)
    p = np.asarray(p, dtype=float)
    J = np.empty((len(x), len(p)))
    for i in range(len(p)):
        h = max(1e-20 * abs(p[i]), 1e-200) if p[i] != 0 else 1e-20
        q = p.astype(complex)
        q[i] += 1j * h
        J[:, i] = np.imag(m.func(x, *q)) / h
    return J


class _Composite:
    def __init__(self, bound: list[Model], xs: list[np.ndarray], index: list[np.ndarray], n_params: int):
        self.bound, self.index, self.n_params = bound, index, n_params
        self.x = np.concatenate(xs)
        self.of = np.concatenate([np.full(len(x), d) for d, x in enumerate(xs)])

    def _rows(self, i):
        i = np.real(np.asarray(i)).astype(int)
        return self.x[i], self.of[i]

    def __call__(self, i, *theta):
        x, of = self._rows(i)
        out = np.empty(len(x), dtype=np.result_type(float, *theta))
        for d, m in enumerate(self.bound):
            mask = of == d
            if mask.any():
                out[mask] = m.func(x[mask], *[theta[j] for j in self.index[d]])
        return out

    def jacobian(self, i, theta):
        x, of = self._rows(i)
        J = np.zeros((len(x), self.n_params))
        for d, m in enumerate(self.bound):
            rows = np.where(of == d)[0]
            if len(rows):
                with np.errstate(all="ignore"):
                    Jd = _raw_jacobian(m, x[rows], [theta[j] for j in self.index[d]])
                J[np.ix_(rows, self.index[d])] = Jd
        return J


def _starts(comp: Model, bound: list[Model], sets: list[DataSet], index: list[np.ndarray],
            sigma: np.ndarray | None, warm: list | None) -> list[list[float]]:
    """Starting points of a global fit: from each data set fitted on its own,
    and from a search over the joint parameters."""
    n = len(comp.params)
    out: list[list[float]] = [list(w) for w in (warm or [])]
    own = []
    for m, d in zip(bound, sets):
        values = None
        try:
            values = fit_model(m, d.x, d.y, maxfev=600).popt
        except (AnalysisError, ValueError, RuntimeError, np.linalg.LinAlgError):
            pass
        if values is None or not np.all(np.isfinite(values)):
            try:
                values = np.asarray(m.guess(d.x, d.y), dtype=float)
            except (AnalysisError, ValueError, RuntimeError, np.linalg.LinAlgError):
                values = np.ones(len(m.params))
        own.append(np.where(np.isfinite(values), values, 1.0))
    collected: list[list[float]] = [[] for _ in range(n)]
    for values, idx in zip(own, index):
        for v, j in zip(values, idx):
            collected[j].append(float(v))
    median = [float(np.median(c)) if c else 1.0 for c in collected]
    out.append(median)
    # search: parameter sizes come from the data sets each parameter belongs to
    kinds: list = [None] * n
    for m, d, idx in zip(bound, sets, index):
        hints = m.hints(d.x, m.fixed) if m.hints else {}
        for p, j in zip(m.params, idx):
            if p in hints:
                if kinds[j] is None:
                    kinds[j] = ("scale", [])
                kinds[j][1].append(hints[p])
            elif kinds[j] is None:
                kinds[j] = curvefit._guess_kind(p, d.x, d.y)
    kinds = [("scale", float(np.exp(np.mean(np.log(k[1]))))) if k[0] == "scale" and isinstance(k[1], list) else k
             for k in kinds]
    idx_x = np.arange(len(comp.func.x), dtype=float)
    y = np.concatenate([d.y for d in sets])
    try:
        out += curvefit.auto_search(comp, idx_x, y, sigma, kinds=kinds, keep=4)
    except AnalysisError:
        if not own:
            raise
    return out


def fit_global(model: Model, sets: Sequence[DataSet], shared: Sequence[str] = (), fixed: dict | None = None,
               weighting: str = "none", maxfev: int = 20000, sigma: np.ndarray | None = None,
               warm: list | None = None) -> GlobalFit:
    """Fit ``model`` to all ``sets`` at once.

    ``shared``: parameters with one value for all data sets. ``fixed``: held
    constant in all of them; per-data-set constants are in ``DataSet.constants``.
    ``sigma``: SD scale of every point (all sets, in order), else from
    ``weighting`` within each data set. ``warm``: further starting points."""
    fixed = dict(fixed or {})
    if not sets:
        raise AnalysisError("There is no data set to fit.")
    if len(sets) > MAX_SETS:
        raise AnalysisError(f"A global fit is limited to {MAX_SETS} data sets (there are {len(sets)}).")
    used, bound = [], []
    for d in sets:
        x, y = _usable(model, d.x, d.y)
        if not len(x):
            raise AnalysisError(f"Data set “{d.name}” has no usable points for this model (negative or zero X?).")
        used.append(DataSet(d.name, x, y, dict(d.constants)))
        m = constrain_model(model, {**fixed, **d.constants})
        missing = [c for c in m.constants]
        if missing:
            raise AnalysisError(f"Data set “{d.name}” lacks the known value of {', '.join(missing)}.")
        bound.append(m)
    free = list(bound[0].params)
    if any(list(m.params) != free for m in bound):
        raise AnalysisError("Each known value must be given for every data set.")
    stuck = [p for p in bound[0].jumpy if p in free]
    if stuck:
        raise AnalysisError(f"{', '.join(stuck)} only changes the curve in steps (it sits inside a condition, floor, "
                            "ceil or round), so least squares cannot estimate it. Fix it to a value.")
    shared = [p for p in free if p in set(shared)]
    names = list(shared)
    index = []
    for d in used:
        idx = []
        for p in free:
            if p in shared:
                idx.append(names.index(p))
            else:
                idx.append(len(names))
                names.append(f"{p} [{d.name}]" if len(used) > 1 else p)
        index.append(np.array(idx, dtype=int))
    if len(names) > MAX_PARAMS:
        raise AnalysisError(f"This global fit would have {len(names)} parameters; the limit is {MAX_PARAMS}. "
                            "Share more of them.")
    if len(set(names)) != len(names):
        raise AnalysisError("The data sets need different names.")
    n_points = sum(len(d.x) for d in used)
    if n_points <= len(names):
        raise AnalysisError(f"This global fit has {len(names)} parameters and needs more points than that; only "
                            f"{n_points} are available. Share more parameters or add data.")
    lower = np.full(len(names), -np.inf)
    upper = np.full(len(names), np.inf)
    base = [""] * len(names)
    for m, idx in zip(bound, index):
        for i, j in enumerate(idx):
            base[j] = m.params[i]
            if m.lower is not None:
                lower[j] = m.lower[i]
            if m.upper is not None:
                upper[j] = m.upper[i]
    func = _Composite(bound, [d.x for d in used], index, len(names))
    if sigma is None and weighting not in (None, "", "none"):
        sigma = np.concatenate([curvefit._initial_sigma(weighting, d.x, d.y) for d in used])
    has_bounds = bool(np.any(np.isfinite(lower)) or np.any(np.isfinite(upper)))
    comp = Model(id="global", name=model.name, equation=constrain_model(model, fixed).equation, params=names, func=func, guess=None,
                 group=model.group, auto=True, linear=tuple(n for n, b in zip(names, base) if b in model.linear),
                 lower=list(lower) if has_bounds else None, upper=list(upper) if has_bounds else None,
                 user_bounded=model.user_bounded,
                 user_starts={n: model.user_starts[b] for n, b in zip(names, base) if b in model.user_starts})
    cache: list = []

    def starts():
        if not cache:
            cache.extend(_starts(comp, bound, used, index, sigma, warm))
        return cache

    comp.guess = lambda x, y: starts()[0]
    comp.more_starts = lambda x, y: starts()[1:]
    idx_x = np.arange(n_points, dtype=float)
    y = np.concatenate([d.y for d in used])
    fit = fit_model(comp, idx_x, y, weighting=weighting, maxfev=maxfev, sigma0=sigma)
    fit = _order_phases(model, fit, free, shared, index)

    views = {}
    at = 0
    for d, m, idx in zip(used, bound, index):
        n = len(d.x)
        view = Fit(model=m, x=d.x, y=d.y, popt=fit.popt[idx], pcov=fit.pcov[np.ix_(idx, idx)],
                   weights=None if fit.weights is None else fit.weights[at:at + n], weighting=weighting)
        at += n
        view.dof, view.sy_x = fit.dof, fit.sy_x            # the uncertainty comes from the joint fit
        view.ci = {p: fit.ci[names[j]] for p, j in zip(free, idx)}
        view.profile_ci = (lambda level=0.95, idx=idx, fit=fit:
                           {p: fit.profile_ci(level)[names[j]] for p, j in zip(free, idx)})
        views[d.name] = view
    return GlobalFit(model=model, fit=fit, sets=used, free=free, shared=shared, index=index, views=views, fixed=fixed)


def _order_phases(model: Model, fit: Fit, free: list, shared: list, index: list) -> Fit:
    """The two phases of a two-phase decay are interchangeable: call the one
    with the larger rate constant the fast one in every data set."""
    phases = ("SpanFast", "KFast", "SpanSlow", "KSlow")
    if model.id != "exp_decay2" or not all(p in free for p in phases) or model.user_starts or model.user_bounded \
            or len({p in shared for p in phases}) != 1:
        return fit
    at = [free.index(p) for p in phases]
    order = np.arange(len(fit.popt))
    for idx in index:
        sf, kf, ss, ks = (idx[i] for i in at)
        if fit.popt[kf] < fit.popt[ks] and order[kf] == kf:
            order[[sf, kf, ss, ks]] = [ss, ks, sf, kf]
    if np.all(order == np.arange(len(order))):
        return fit
    return Fit(model=fit.model, x=fit.x, y=fit.y, popt=fit.popt[order], pcov=fit.pcov[np.ix_(order, order)],
               weights=fit.weights, weighting=fit.weighting)


def compare_parameter(main: GlobalFit, parameter: str) -> tuple[GlobalFit, GlobalFit]:
    """``(one value for all data sets, one value per data set)`` fits that
    differ only in ``parameter``, with the same weights, for an extra
    sum-of-squares F test."""
    sigma = None if main.fit.weights is None else 1 / np.sqrt(main.fit.weights)
    values = [main.views[d.name].popt for d in main.sets]

    def refit(shared):
        # start from the main solution: shared parameters averaged over the data sets
        names_shared = [p for p in main.free if p in shared]
        theta = [float(np.mean([v[main.free.index(p)] for v in values])) for p in names_shared]
        for v in values:
            theta += [float(v[i]) for i, p in enumerate(main.free) if p not in shared]
        return fit_global(main.model, main.sets, shared, main.fixed, sigma=sigma, warm=[theta])

    together = refit(set(main.shared) | {parameter})
    apart = refit(set(main.shared) - {parameter})
    return together, apart


# ------------------------------------------------------------ settings typed by the user
def parse_value_lists(text: str, model: Model) -> dict[str, list[float]]:
    """``"I = 0, 1, 3; S = 10"`` → ``{"I": [0, 1, 3], "S": [10]}``."""
    out: dict[str, list[float]] = {}
    name = None
    for token in re.split(r"[,;\s]+", re.sub(r"\s*=\s*", "=", (text or "").replace("−", "-")).strip()):
        if not token:
            continue
        if "=" in token:
            key, _, token = token.partition("=")
            name = curvefit._param_name(key, model)
            if name in out:
                raise AnalysisError(f"The known values of {name} are given twice.")
            out[name] = []
        if name is None:
            raise AnalysisError("Write known values as Name=value, value, … — one value for all data sets, or one "
                                "per data set in order, for example “I = 0, 1, 3, 10”.")
        if token:
            v = curvefit._number(token)
            if v is None:
                raise AnalysisError(f"“{token}” in the known values of {name} is not a number.")
            out[name].append(v)
    return out


_UNIT = r"(pM|nM|µM|μM|uM|mM|M|pmol/L|nmol/L|µmol/L|μmol/L|umol/L|mmol/L|mol/L)?"
_NUMBER = r"([-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?)"


def values_from_names(names: Sequence[str], constant: str) -> list[float] | None:
    """Concentrations written as column names ("0", "10 nM", "[I] = 3 µM"), or None."""
    c = re.escape(constant)
    pattern = re.compile(rf"^\s*(?:(?:\[\s*{c}\s*\]|{c})\s*=?\s*)?{_NUMBER}\s*{_UNIT}\s*$")
    found = [pattern.match(str(n)) for n in names]
    if not all(found):
        return None
    units = {m.group(2).replace("μ", "µ").replace("u", "µ").replace("mol/L", "M")
             for m in found if m.group(2) and float(m.group(1)) != 0}
    if len(units) > 1:
        return None
    return [float(m.group(1)) for m in found]


def resolve_constants(model: Model, text: str, names: Sequence[str], fixed: dict) -> tuple[list[dict], str]:
    """The known values of every data set, and a note saying where any taken
    from the column names came from."""
    given = parse_value_lists(text, model)
    per_set: list[dict] = [{} for _ in names]
    for c, values in given.items():
        if c in fixed:
            raise AnalysisError(f"{c} is given both as a fixed value and as a known value per data set.")
        if len(values) == 1:
            values = values * len(names)
        if len(values) != len(names):
            raise AnalysisError(f"{c} has {len(values)} values for {len(names)} data sets: give one value for all, "
                                f"or one for each data set in this order: {', '.join(names)}.")
        for d, v in zip(per_set, values):
            d[c] = v
    missing = [c for c in model.constants if c not in fixed and c not in given]
    note = ""
    if len(missing) == 1:
        read = values_from_names(names, missing[0])
        if read is not None:
            for d, v in zip(per_set, read):
                d[missing[0]] = v
            note = (f"{missing[0]} was read from the data set names: "
                    + ", ".join(f"{n} → {v:g}" for n, v in zip(names, read)) + ".")
            missing = []
    if missing:
        what = "; ".join(f"{c} = the {model.constant_help.get(c, 'known value')}" for c in missing)
        raise AnalysisError(
            f"This model needs known values that are not fitted: {what}. Type them under “Known values”, for example "
            f"“{missing[0]} = " + ", ".join(str(10 ** i) for i in range(min(len(names), 3)))
            + "” (one per data set, in order, or a single value for all).")
    return per_set, note


def sharing(model: Model, mode: str, text: str, free: Sequence[str], constants_used: bool) -> list[str]:
    """Which parameters are shared, from the user's choice."""
    if mode == "all":
        return list(free)
    if mode == "none":
        return []
    if mode == "choose":
        out = []
        for token in re.split(r"[,;\n]+", text or ""):
            token = token.strip()
            if not token:
                continue
            name = curvefit._param_name(token, model)
            if name not in free:
                raise AnalysisError(f"{name} is fixed or a known value, so it cannot also be a shared fitted parameter.")
            out.append(name)
        return [p for p in free if p in out]
    if model.id == "custom":
        return list(free) if constants_used else []
    return [p for p in free if p in model.default_shared]
