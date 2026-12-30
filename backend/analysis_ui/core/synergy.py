"""Drug-combination synergy from a dose matrix: the reference models.

All effects are **percent inhibition**: 0 % = no effect (untreated), 100 % =
complete effect.  ``E[i, j]`` is the mean observed effect at dose ``a[i]`` of
drug A and ``b[j]`` of drug B; row 0 is drug B alone (``a = 0``) and column 0
is drug A alone (``b = 0``).

Every model gives an *expected* effect for "no interaction"; the **excess** is
observed − expected in percentage points (positive: more effect than
expected).

HSA (highest single agent)
    ``max(E_A, E_B)``.
Bliss independence
    ``E_A + E_B − E_A·E_B / 100`` — the two drugs act as independent events.
Loewe additivity
    the effect ``y`` that solves ``a / D_A(y) + b / D_B(y) = 1``, where
    ``D(y) = EC50·(y / (Emax − y))^(1/h)`` is the dose of one drug that alone
    gives ``y``.  A drug cannot reach ``y ≥ Emax`` at any dose, so its term is
    0 there (the continuous limit), which keeps the solution unique.
ZIP (zero interaction potency; Yadav, Wennerberg, Aittokallio & Tang 2015)
    expected ``y_A + y_B − y_A·y_B`` from the fitted single-drug curves.  The
    combination's response is read from curves fitted to each row and column of
    the matrix, whose baseline is the single effect of the fixed drug; the two
    are averaged, and δ = fitted combination − expected.

The single-drug curves are log-logistic with no effect at dose 0:
``E(d) = Emax · d^h / (d^h + EC50^h)``.

Combination index (Chou & Talalay): the median-effect line
``log(fa / (1 − fa)) = m·log D − m·log Dm`` is fitted to each drug alone, and
``CI = a / Dx_A + b / Dx_B`` with ``Dx = Dm·(fa / (1 − fa))^(1/m)``, the dose
of that drug alone giving the effect ``fa`` of the combination (mutually
exclusive form).  CI < 1 synergy, = 1 additivity, > 1 antagonism.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from scipy import optimize

from .errors import AnalysisError

MODELS = ("hsa", "bliss", "loewe", "zip")
MODEL_NAMES = {"hsa": "HSA (highest single agent)", "bliss": "Bliss independence",
               "loewe": "Loewe additivity", "zip": "ZIP (zero interaction potency)"}
MODEL_SHORT = {"hsa": "HSA", "bliss": "Bliss", "loewe": "Loewe", "zip": "ZIP"}
MAX_DOSES = 24
FIXED_FA = (0.5, 0.75, 0.9)


# ================================================================ the matrix
@dataclass
class Matrix:
    a: np.ndarray                       # doses of drug A, ascending, a[0] == 0
    b: np.ndarray                       # doses of drug B, ascending, b[0] == 0
    reps: list[np.ndarray]              # one (len(a), len(b)) matrix of % inhibition per replicate
    n: np.ndarray                       # number of wells behind every cell of the mean matrix
    rep_names: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def mean(self) -> np.ndarray:
        stack = np.stack(self.reps)
        count = np.isfinite(stack).sum(axis=0)
        total = np.nansum(stack, axis=0)
        return np.where(count > 0, total / np.maximum(count, 1), np.nan)


def parse_dose_header(name: str) -> float | None:
    """The dose in a column header: ``"0.3"``, ``"0.3 µM"``, ``"B = 1e-2 – replicate 2"``."""
    text = re.sub(r"\b(replicate|rep\.?)\s*\d+\s*$", "", str(name), flags=re.I)
    found = re.findall(r"(?<![A-Za-z\d.])[-+]?(?:\d+(?:[.,]\d*)?|[.,]\d+)(?:[eE][-+]?\d+)?", text)
    if not found:
        return None
    return float(found[-1].replace(",", "."))


def build_matrix(dose_a, dose_b, response, replicate=None, response_type: str = "inhibition") -> Matrix:
    """A dose matrix from long-format data (one row per well)."""
    frame = pd.DataFrame({"a": np.asarray(dose_a, dtype=float), "b": np.asarray(dose_b, dtype=float),
                          "y": np.asarray(response, dtype=float)})
    frame["rep"] = "" if replicate is None else [None if pd.isna(v) else str(v) for v in replicate]
    frame = frame.dropna(subset=["a", "b", "y", "rep"])
    if not len(frame):
        raise AnalysisError("There are no rows with both doses and a response.")
    if (frame[["a", "b"]] < 0).any().any():
        raise AnalysisError("Doses cannot be negative. Enter the untreated drug as dose 0.")
    if response_type == "viability":
        frame["y"] = 100.0 - frame["y"]
    elif response_type != "inhibition":
        raise AnalysisError("The response is either percent inhibition or percent viability.")
    a = np.unique(frame["a"].to_numpy())
    b = np.unique(frame["b"].to_numpy())
    for doses, name in ((a, "A"), (b, "B")):
        if doses[0] != 0:
            raise AnalysisError(f"Drug {name} has no dose 0. Every model compares the combination with each drug "
                                "alone, so the matrix needs the wells where one drug is absent (dose 0).")
        if len(doses) < 2:
            raise AnalysisError(f"Drug {name} needs at least one dose above 0.")
        if len(doses) > MAX_DOSES:
            raise AnalysisError(f"Drug {name} has {len(doses)} different doses (at most {MAX_DOSES}). "
                                "Check that the dose columns are the right ones.")
    ai = np.searchsorted(a, frame["a"].to_numpy())
    bi = np.searchsorted(b, frame["b"].to_numpy())
    frame["i"], frame["j"] = ai, bi
    warnings: list[str] = []
    names = list(dict.fromkeys(frame["rep"]))

    def matrix_of(sub):
        m = np.full((len(a), len(b)), np.nan)
        for (i, j), v in sub.groupby(["i", "j"])["y"].mean().items():
            m[i, j] = v
        return m
    n = np.zeros((len(a), len(b)), dtype=int)
    for (i, j), v in frame.groupby(["i", "j"]).size().items():
        n[i, j] = v
    pooled = matrix_of(frame)

    reps = [matrix_of(frame[frame["rep"] == r]) for r in names] if replicate is not None else [pooled]
    if len(reps) > 1:
        complete = [bool(np.array_equal(np.isfinite(m), np.isfinite(pooled))) for m in reps]
        if not all(complete):
            warnings.append("Not every replicate covers the same wells, so the scores are computed on the matrix "
                            "of mean responses and no interval can be given.")
            reps, names = [pooled], [""]
    for i, x in enumerate(a):
        if not np.isfinite(pooled[i, 0]):
            raise AnalysisError(f"There is no well with {x:g} of drug A alone (drug B at 0).")
    for j, x in enumerate(b):
        if not np.isfinite(pooled[0, j]):
            raise AnalysisError(f"There is no well with {x:g} of drug B alone (drug A at 0).")
    missing = int((~np.isfinite(pooled)).sum())
    if missing:
        warnings.append(f"{missing} dose combination(s) of the matrix have no measurement; they are left empty.")
    values = frame["y"].to_numpy()
    if np.nanmax(np.abs(values)) <= 1.5:
        warnings.append("All responses lie between −1.5 and 1.5: they look like fractions. Enter percentages "
                        "(multiply by 100).")
    if np.nanmax(values) > 125 or np.nanmin(values) < -50:
        warnings.append("Some responses are far outside 0–100 % inhibition. Check the normalisation and whether "
                        "the response is inhibition or viability.")
    if abs(pooled[0, 0]) > 10 and np.isfinite(pooled[0, 0]):
        warnings.append(f"The wells without either drug show {pooled[0, 0]:.1f} % inhibition; they should be near "
                        "0 %. Check the normalisation.")
    return Matrix(a=a, b=b, reps=reps, n=n, rep_names=[str(x) for x in names], warnings=warnings)


# ======================================================== single-drug curves
def hill_curve(d, emax, ec50, h):
    """``emax · d^h / (d^h + ec50^h)``, 0 at dose 0."""
    d = np.asarray(d, dtype=float)
    with np.errstate(divide="ignore", over="ignore", under="ignore", invalid="ignore"):
        z = h * (math.log(ec50) - np.log(np.where(d > 0, d, np.nan)))
        out = emax / (1.0 + np.exp(np.clip(z, -700, 700)))
    return np.where(d > 0, out, 0.0)


@dataclass
class Curve:
    emax: float
    ec50: float
    h: float
    r2: float
    ok: bool = True

    def __call__(self, d):
        return hill_curve(d, self.emax, self.ec50, self.h)

    def dose_for(self, y: float) -> float:
        """The dose giving effect ``y`` (inf when the drug never reaches it)."""
        if y <= 0:
            return 0.0
        if y >= self.emax:
            return math.inf
        z = math.log(y / (self.emax - y)) / self.h
        return self.ec50 * math.exp(min(z, 700.0))


def _least_squares(residual, starts, lo, hi):
    best = None
    for start in starts:
        try:
            res = optimize.least_squares(residual, np.clip(start, lo, hi), bounds=(lo, hi), method="trf",
                                         ftol=1e-12, xtol=1e-12, gtol=1e-12, max_nfev=2000)
        except ValueError:
            continue
        if best is None or res.cost < best.cost:
            best = res
    return best


def fit_hill(doses, effects, baseline: float = 0.0, emax: float | None = None) -> Curve | None:
    """Least-squares fit of ``y = (baseline + Emax·z) / (1 + z)``, ``z = (d/EC50)^h``,
    to the points with dose > 0.  ``baseline`` 0 and a free ``emax`` is the
    single-drug curve; ``emax`` fixes the upper asymptote."""
    d = np.asarray(doses, dtype=float)
    y = np.asarray(effects, dtype=float)
    keep = (d > 0) & np.isfinite(y)
    d, y = d[keep], y[keep]
    if len(d) < 3:
        return None
    logd = np.log10(d)
    lo = [logd.min() - 2.0, math.log10(0.1)]
    hi = [logd.max() + 2.0, math.log10(10.0)]
    free = emax is None
    if free:
        lo.append(0.0)
        hi.append(125.0)

    def model(p, logx):
        top = p[2] if free else emax
        z = np.exp(np.clip(10 ** p[1] * math.log(10) * (logx - p[0]), -700, 700))
        return baseline + (top - baseline) * (z / (1.0 + z))
    top0 = float(np.clip(np.max(y), 5.0, 120.0))
    starts = [[m, lh] + ([top] if free else []) for m in np.quantile(logd, [0.1, 0.35, 0.65, 0.9])
              for lh in (0.0, 0.35) for top in ((top0, 100.0) if free else (None,))]
    res = _least_squares(lambda p: model(p, logd) - y, starts, lo, hi)
    if res is None:
        return None
    p = res.x
    ss_res = float(np.sum((model(p, logd) - y) ** 2))
    ss_tot = float(np.sum((y - y.mean()) ** 2))
    return Curve(emax=float(p[2]) if free else float(emax), ec50=float(10 ** p[0]), h=float(10 ** p[1]),
                 r2=1 - ss_res / ss_tot if ss_tot > 0 else float("nan"))


def single_curves(a, b, E, emax: float | None = None) -> tuple[Curve | None, Curve | None]:
    return fit_hill(a, E[:, 0], emax=emax), fit_hill(b, E[0, :], emax=emax)


# ==================================================================== models
def loewe_effect(a: float, b: float, ca: Curve, cb: Curve) -> float:
    """The additive effect at (a, b); see the module docstring."""
    if a <= 0:
        return float(cb(b))
    if b <= 0:
        return float(ca(a))
    top = max(ca.emax, cb.emax)
    if top <= 1e-9:
        return 0.0

    def f(y):
        total = -1.0
        for dose, curve in ((a, ca), (b, cb)):
            need = curve.dose_for(y)
            if need == 0.0:
                return math.inf
            if math.isfinite(need):
                total += dose / need
        return total
    lo = top * 1e-12
    if f(lo) <= 0:
        return 0.0
    hi = top
    for _ in range(200):                       # bisection: f is decreasing and may jump from +inf
        mid = 0.5 * (lo + hi)
        if f(mid) > 0:
            lo = mid
        else:
            hi = mid
        if hi - lo <= 1e-10 * top:
            break
    return 0.5 * (lo + hi)


@dataclass
class Result:
    expected: np.ndarray
    observed: np.ndarray              # observed (HSA, Bliss, Loewe) or curve-fitted (ZIP) combination effect
    excess: np.ndarray                # NaN outside the combination wells


def _combination_only(x: np.ndarray) -> np.ndarray:
    out = np.array(x, dtype=float)
    out[0, :] = np.nan
    out[:, 0] = np.nan
    return out


def _model(model: str, a, b, E, *, reference: str, zip_efficacy: str, curves: dict) -> Result | None:
    na, nb = E.shape
    if model in ("hsa", "bliss"):
        ea, eb = E[:, 0].copy(), E[0, :].copy()
        if reference == "fitted":
            ca, cb = curves["free"]
            if ca is None or cb is None:
                return None
            ea, eb = ca(a), cb(b)
        A, B = np.meshgrid(ea, eb, indexing="ij")
        exp = np.maximum(A, B) if model == "hsa" else A + B - A * B / 100.0
        return Result(exp, E, _combination_only(E - exp))
    if model == "loewe":
        ca, cb = curves["free"]
        if ca is None or cb is None:
            return None
        exp = np.array([[loewe_effect(x, y, ca, cb) for y in b] for x in a])
        return Result(exp, E, _combination_only(E - exp))
    # ZIP
    fixed = 100.0 if zip_efficacy == "full" else None
    ca, cb = curves["full"] if zip_efficacy == "full" else curves["free"]
    if ca is None or cb is None:
        return None
    ya, yb = ca(a), cb(b)
    A, B = np.meshgrid(ya, yb, indexing="ij")
    exp = A + B - A * B / 100.0
    by_a = np.full((na, nb), np.nan)             # drug A's curve at every fixed dose of B
    by_b = np.full((na, nb), np.nan)             # drug B's curve at every fixed dose of A
    for j in range(1, nb):
        c = fit_hill(a, E[:, j], baseline=float(yb[j]), emax=fixed)
        if c is not None:
            by_a[1:, j] = _with_baseline(c, a[1:], float(yb[j]))
    for i in range(1, na):
        c = fit_hill(b, E[i, :], baseline=float(ya[i]), emax=fixed)
        if c is not None:
            by_b[i, 1:] = _with_baseline(c, b[1:], float(ya[i]))
    stack = np.stack([by_a, by_b])
    count = np.isfinite(stack).sum(axis=0)
    fitted = np.where(count > 0, np.nansum(stack, axis=0) / np.maximum(count, 1), np.nan)
    fitted[~np.isfinite(E)] = np.nan
    return Result(exp, fitted, _combination_only(fitted - exp))


def _with_baseline(c: Curve, d, baseline: float):
    z = hill_curve(d, 1.0, c.ec50, c.h)
    return baseline + (c.emax - baseline) * z


@dataclass
class Synergy:
    matrix: Matrix
    models: dict[str, Result]                     # mean over replicates
    replicate_scores: dict[str, list[float]]      # score of every replicate, per model
    curves: tuple[Curve | None, Curve | None]
    warnings: list[str]

    def score(self, model: str) -> dict:
        x = self.models[model].excess
        good = np.isfinite(x)
        out = {"score": float(np.mean(x[good])) if good.any() else float("nan"), "n": int(good.sum())}
        if good.any():
            filled = np.where(good, x, -np.inf)
            i, j = np.unravel_index(int(np.argmax(filled)), x.shape)
            out.update(max=float(x[i, j]), max_at=(float(self.matrix.a[i]), float(self.matrix.b[j])))
            filled = np.where(good, x, np.inf)
            i, j = np.unravel_index(int(np.argmin(filled)), x.shape)
            out.update(min=float(x[i, j]), min_at=(float(self.matrix.a[i]), float(self.matrix.b[j])))
        return out


def synergy(matrix: Matrix, models=MODELS, reference: str = "observed", zip_efficacy: str = "fitted") -> Synergy:
    """Run the reference models. With replicates each one is analysed on its
    own matrix (curves included) and the matrices are averaged."""
    warnings = list(matrix.warnings)
    a, b = matrix.a, matrix.b
    per_rep: dict[str, list[Result]] = {m: [] for m in models}
    for E in matrix.reps:
        curves = {"free": (None, None), "full": (None, None)}
        if "loewe" in models or reference == "fitted" or ("zip" in models and zip_efficacy == "fitted"):
            curves["free"] = single_curves(a, b, E)
        if "zip" in models and zip_efficacy == "full":
            curves["full"] = single_curves(a, b, E, emax=100.0)
        for m in models:
            r = _model(m, a, b, E, reference=reference, zip_efficacy=zip_efficacy, curves=curves)
            if r is not None:
                per_rep[m].append(r)
    mean = matrix.mean
    out, scores = {}, {}
    for m in models:
        got = per_rep[m]
        if len(got) != len(matrix.reps):
            warnings.append(f"{MODEL_SHORT[m]} needs a fitted curve for each drug alone, which takes at least "
                            "three doses above 0 per drug; it was not computed.")
            continue

        def avg(pick):
            stack = np.stack([pick(r) for r in got])
            count = np.isfinite(stack).sum(axis=0)
            return np.where(count > 0, np.nansum(stack, axis=0) / np.maximum(count, 1), np.nan)
        out[m] = Result(avg(lambda r: r.expected), avg(lambda r: r.observed), avg(lambda r: r.excess))
        scores[m] = [float(np.nanmean(r.excess)) if np.isfinite(r.excess).any() else float("nan") for r in got]
    curves = single_curves(a, b, mean)
    for curve, name, doses in ((curves[0], "A", a), (curves[1], "B", b)):
        if curve is None:
            continue
        if curve.emax < 20:
            warnings.append(f"Drug {name} alone reaches less than 20 % inhibition: Loewe and ZIP expectations rest "
                            "on a curve with almost no effect.")
        elif curve.ec50 > doses.max() * 1.001 or curve.ec50 < doses[doses > 0].min() / 1.001:
            warnings.append(f"The EC50 of drug {name} alone lies outside the doses tested; its curve is "
                            "extrapolated.")
        elif math.isfinite(curve.r2) and curve.r2 < 0.8:
            warnings.append(f"The curve of drug {name} alone fits poorly (R² = {curve.r2:.2f}).")
    return Synergy(matrix, out, scores, curves, warnings)


# ========================================================= combination index
@dataclass
class MedianEffect:
    m: float
    dm: float
    r: float
    n: int

    def dose(self, fa):
        fa = np.asarray(fa, dtype=float)
        return self.dm * (fa / (1 - fa)) ** (1 / self.m)


def median_effect(doses, effects) -> MedianEffect | None:
    """Fit ``log10(fa/(1−fa))`` on ``log10(dose)``; effects in percent. Points
    with no effect or complete effect cannot be transformed and are left out."""
    d = np.asarray(doses, dtype=float)
    fa = np.asarray(effects, dtype=float) / 100.0
    keep = (d > 0) & (fa > 0) & (fa < 1)
    d, fa = d[keep], fa[keep]
    if len(d) < 2 or len(np.unique(d)) < 2:
        return None
    x, y = np.log10(d), np.log10(fa / (1 - fa))
    slope, icept = np.polyfit(x, y, 1)
    if not slope > 0:
        return None
    r = float(np.corrcoef(x, y)[0, 1]) if np.std(y) > 0 else float("nan")
    return MedianEffect(m=float(slope), dm=float(10 ** (-icept / slope)), r=r, n=len(d))


@dataclass
class CombinationIndex:
    a: MedianEffect
    b: MedianEffect
    points: list[dict]              # a, b, fa, ci, dri_a, dri_b
    ratios: list[dict]              # constant-ratio designs: ratio, n, m, dm, r, ci at FIXED_FA
    warnings: list[str]


def combination_index(a, b, E) -> CombinationIndex | None:
    """Chou–Talalay combination index from a mean dose matrix (percent effect)."""
    da, db = median_effect(a, E[:, 0]), median_effect(b, E[0, :])
    if da is None or db is None:
        return None
    warnings = []
    for fit, name in ((da, "A"), (db, "B")):
        if fit.r < 0.95:
            warnings.append(f"The median-effect line of drug {name} fits poorly (r = {fit.r:.3f}; r ≥ 0.95 is "
                            "usually asked for), so the combination index is unreliable.")
        if fit.n < 3:
            warnings.append(f"The median-effect line of drug {name} rests on only {fit.n} doses.")
    points, groups = [], {}
    for i in range(1, len(a)):
        for j in range(1, len(b)):
            fa = E[i, j] / 100.0
            row = {"a": float(a[i]), "b": float(b[j]), "fa": float(fa) if np.isfinite(fa) else None,
                   "ci": None, "dri_a": None, "dri_b": None}
            if np.isfinite(fa) and 0 < fa < 1:
                xa, xb = float(da.dose(fa)), float(db.dose(fa))
                row.update(ci=a[i] / xa + b[j] / xb, dri_a=xa / a[i], dri_b=xb / b[j])
                groups.setdefault(float(f"{a[i] / b[j]:.6g}"), []).append((i, j))
            points.append(row)
    ratios = []
    for ratio, cells in sorted(groups.items()):
        if len(cells) < 3:
            continue
        total = [a[i] + b[j] for i, j in cells]
        fit = median_effect(total, [E[i, j] for i, j in cells])
        if fit is None:
            continue
        ci = {}
        for fa in FIXED_FA:
            d = float(fit.dose(fa))
            part_a = d * ratio / (1 + ratio)
            ci[fa] = part_a / float(da.dose(fa)) + (d - part_a) / float(db.dose(fa))
        ratios.append({"ratio": ratio, "n": len(cells), "m": fit.m, "dm": fit.dm, "r": fit.r, "ci": ci})
    if any(p["fa"] is not None and not 0.05 <= p["fa"] <= 0.95 for p in points):
        warnings.append("Combination indices at effects below 5 % or above 95 % are very sensitive to noise; "
                        "read them with caution.")
    return CombinationIndex(da, db, points, ratios, warnings)
