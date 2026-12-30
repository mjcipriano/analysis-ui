"""Non-compartmental analysis (NCA) of one concentration–time profile after a
single dose.

Definitions
    Cmax, Tmax      the largest observed concentration and the first time it occurs
    Clast, Tlast    the last concentration above zero and its time
    AUC (0–Tlast)   trapezoids between successive samples: linear everywhere, or
                    "linear up / log down" (logarithmic where the concentration
                    falls), which follows an exponential decline exactly
    AUMC            the same for the curve t·C(t)
    λz              minus the slope of ln C against t over the terminal points:
                    the last n ≥ 3 points (after Tmax; for an infusion after its
                    end; a bolus may include the first sample) with the best
                    adjusted R²; a fit with up to 0.0001 less wins if it uses
                    more points
    t½              ln 2 / λz
    AUC (0–∞)       AUC (0–Tlast) + Clast / λz   ("observed"; "predicted" uses
                    the Clast on the fitted line)
    AUMC (0–∞)      AUMC (0–Tlast) + Tlast·Clast/λz + Clast/λz²
    MRT             AUMC / AUC, minus half the infusion time for an infusion
    CL (CL/F)       dose / AUC (0–∞)
    Vz (Vz/F)       dose / (λz · AUC (0–∞))
    Vss             CL · MRT (intravenous doses)
"""
from __future__ import annotations

import math

import numpy as np

from .errors import AnalysisError

ROUTES = ("extravascular", "iv_bolus", "iv_infusion")
AUC_METHODS = ("linlog", "linear")
ADJ_R2_TOLERANCE = 1e-4


def _segments(t, c, method):
    """(AUC, AUMC) of every interval between successive samples."""
    out = []
    for i in range(len(t) - 1):
        t1, t2, c1, c2 = t[i], t[i + 1], c[i], c[i + 1]
        dt = t2 - t1
        if method == "linlog" and c2 < c1 and c2 > 0:
            log = math.log(c1 / c2)
            area = (c1 - c2) * dt / log
            moment = dt * (t1 * c1 - t2 * c2) / log + dt * dt * (c1 - c2) / (log * log)
        else:
            area = 0.5 * (c1 + c2) * dt
            moment = 0.5 * (t1 * c1 + t2 * c2) * dt
        out.append((area, moment))
    return out


def _regress(x, y):
    xm, ym = x.mean(), y.mean()
    sxx = float(((x - xm) ** 2).sum())
    slope = float(((x - xm) * (y - ym)).sum()) / sxx
    icept = float(ym - slope * xm)
    ss_res = float(((y - icept - slope * x) ** 2).sum())
    ss_tot = float(((y - ym) ** 2).sum())
    r2 = 1 - ss_res / ss_tot if ss_tot > 0 else 1.0
    n = len(x)
    adj = 1 - (1 - r2) * (n - 1) / (n - 2) if n > 2 else float("nan")
    return slope, icept, r2, adj


def terminal_fit(t, c, eligible, manual: tuple[float | None, float | None] | None = None) -> dict | None:
    """The terminal log-linear regression. ``eligible``: mask of points that may
    be used automatically; ``manual`` = (from time, to time) instead."""
    positive = c > 0
    if manual is not None:
        lo = -math.inf if manual[0] is None else manual[0]
        hi = math.inf if manual[1] is None else manual[1]
        idx = np.flatnonzero(positive & (t >= lo) & (t <= hi))
        if len(idx) < 2:
            return None
        sets = [idx]
    else:
        idx = np.flatnonzero(positive & eligible)
        sets = [idx[-n:] for n in range(3, len(idx) + 1)]
    best = None
    for use in sets:
        if len(np.unique(t[use])) < 2:
            continue
        slope, icept, r2, adj = _regress(t[use], np.log(c[use]))
        if not slope < 0:
            continue
        fit = {"lz": -slope, "intercept": icept, "r2": r2, "adj_r2": adj, "n": len(use),
               "start": float(t[use][0]), "end": float(t[use][-1]), "times": t[use].tolist()}
        if best is None or manual is not None or adj > best["adj_r2"] + ADJ_R2_TOLERANCE \
                or (adj >= best["adj_r2"] - ADJ_R2_TOLERANCE and len(use) > best["n"]):
            best = fit
    return best


def prepare_profile(time, conc, below=None, *, after: str = "exclude") -> tuple[np.ndarray, np.ndarray, dict]:
    """Sorted times and concentrations ready for NCA.

    ``below`` marks samples below the limit of quantification: before the first
    quantifiable sample they count as 0, later they are left out (``after`` =
    "exclude") or counted as 0 ("zero"). Samples without a value are left out."""
    t = np.asarray(time, dtype=float)
    c = np.asarray(conc, dtype=float)
    blq = np.zeros(len(t), dtype=bool) if below is None else np.asarray(below, dtype=bool)
    keep = np.isfinite(t) & (np.isfinite(c) | blq)
    t, c, blq = t[keep], c[keep].copy(), blq[keep]
    order = np.argsort(t, kind="stable")
    t, c, blq = t[order], c[order], blq[order]
    if len(np.unique(t)) < len(t):
        raise AnalysisError("A profile has two samples at the same time. Give each subject its own name, or "
                            "average the duplicate samples.")
    if (c[~blq] < 0).any():
        raise AnalysisError("Concentrations cannot be negative.")
    quantified = np.flatnonzero(~blq & (c > 0))
    first = quantified[0] if len(quantified) else len(t)
    c[blq & (np.arange(len(t)) < first)] = 0.0
    late = blq & (np.arange(len(t)) > first)
    if after == "zero":
        c[late] = 0.0
    info = {"blq": int(blq.sum()), "excluded": 0 if after == "zero" else int(late.sum())}
    if after != "zero":
        t, c = t[~late], c[~late]
    return t, c, info


def nca(t, c, *, route: str = "extravascular", method: str = "linlog", dose: float | None = None,
        tinf: float | None = None, manual: tuple | None = None) -> dict:
    """All parameters of one prepared profile (times ascending, concentrations
    ≥ 0). ``dose`` is in concentration units × volume, so that CL = dose / AUC."""
    if route not in ROUTES:
        raise AnalysisError("The route is extravascular, IV bolus or IV infusion.")
    if method not in AUC_METHODS:
        raise AnalysisError("The AUC method is linear or linear up / log down.")
    t = np.asarray(t, dtype=float)
    c = np.asarray(c, dtype=float)
    if len(t) and t[0] < 0:
        keep = t >= 0
        t, c = t[keep], c[keep]
    if len(t) < 2 or not (c > 0).any():
        raise AnalysisError("A profile needs at least two samples, one of them above zero.")
    if route == "iv_infusion" and not (tinf and tinf > 0):
        raise AnalysisError("Enter the infusion time (in the same unit as the sampling times).")
    out: dict = {"n": int(len(t)), "c0": None, "notes": []}
    imax = int(np.argmax(c))
    out.update(cmax=float(c[imax]), tmax=float(t[imax]))
    ilast = int(np.flatnonzero(c > 0)[-1])
    out.update(clast=float(c[ilast]), tlast=float(t[ilast]))

    # ---- the value at the time of dosing
    full_t, full_c = t, c
    if route == "iv_bolus":
        if t[0] > 0 or c[0] == 0:
            later = np.flatnonzero((t > 0) & (c > 0))
            if len(later) >= 2 and c[later[0]] > c[later[1]]:
                i, j = later[0], later[1]
                slope = (math.log(c[j]) - math.log(c[i])) / (t[j] - t[i])
                c0 = math.exp(math.log(c[i]) - slope * t[i])
            elif len(later):
                c0 = float(c[later[0]])
                out["notes"].append("C0 could not be back-extrapolated; the first concentration was used.")
            else:
                c0 = 0.0
            keep = t > 0
            full_t, full_c = np.r_[0.0, t[keep]], np.r_[c0, c[keep]]
        out["c0"] = float(full_c[0])
    elif t[0] > 0:
        full_t, full_c = np.r_[0.0, t], np.r_[0.0, c]

    last = int(np.flatnonzero(full_c > 0)[-1])
    segments = _segments(full_t[:last + 1], full_c[:last + 1], method)
    auc_last = sum(a for a, _ in segments)
    aumc_last = sum(m for _, m in segments)
    out.update(auc_last=auc_last, aumc_last=aumc_last,
               curve_t=full_t.tolist(), curve_c=full_c.tolist())

    if route == "iv_bolus":
        eligible = np.ones(len(t), dtype=bool)
    elif route == "iv_infusion":
        eligible = t > tinf * (1 + 1e-9)
    else:
        eligible = t > out["tmax"]
    eligible &= t > 0
    fit = terminal_fit(t, c, eligible, manual)
    keys = ("lz", "half_life", "r2", "adj_r2", "lz_n", "lz_start", "lz_end", "span", "auc_inf", "auc_inf_pred",
            "pct_extrap", "aumc_inf", "mrt", "cl", "vz", "vss")
    out.update({k: None for k in keys})
    out["fit"] = fit
    if fit is None:
        out["notes"].append("No terminal slope: at least three falling points are needed after the peak.")
        return out
    lz = fit["lz"]
    clast, tlast = out["clast"], out["tlast"]
    auc_inf = auc_last + clast / lz
    out.update(lz=lz, half_life=math.log(2) / lz, r2=fit["r2"],
               adj_r2=fit["adj_r2"] if math.isfinite(fit["adj_r2"]) else None,
               lz_n=fit["n"], lz_start=fit["start"], lz_end=fit["end"],
               span=(fit["end"] - fit["start"]) / (math.log(2) / lz),
               auc_inf=auc_inf, auc_inf_pred=auc_last + math.exp(fit["intercept"] - lz * tlast) / lz,
               pct_extrap=100 * (auc_inf - auc_last) / auc_inf,
               aumc_inf=aumc_last + tlast * clast / lz + clast / lz ** 2)
    mrt = out["aumc_inf"] / auc_inf
    if route == "iv_infusion":
        mrt -= tinf / 2
    out["mrt"] = mrt
    if dose is not None and dose > 0:
        out["cl"] = dose / auc_inf
        out["vz"] = dose / (lz * auc_inf)
        if route != "extravascular":
            out["vss"] = out["cl"] * mrt
    if out["pct_extrap"] > 20:
        out["notes"].append(f"{out['pct_extrap']:.0f} % of AUC(0–∞) is extrapolated (more than 20 %).")
    if out["adj_r2"] is not None and out["adj_r2"] < 0.8:
        out["notes"].append("The terminal points are not well described by a straight line (adjusted R² < 0.8).")
    if out["span"] < 2:
        out["notes"].append(f"The terminal fit spans only {out['span']:.1f} half-lives.")
    return out


def summary_stats(values) -> dict:
    """n, mean, SD, CV %, geometric mean, geometric CV %, median, range."""
    v = np.asarray([x for x in values if x is not None and math.isfinite(x)], dtype=float)
    out = {"n": len(v), "mean": None, "sd": None, "cv": None, "gmean": None, "gcv": None, "median": None,
           "min": None, "max": None}
    if not len(v):
        return out
    out.update(mean=float(v.mean()), median=float(np.median(v)), min=float(v.min()), max=float(v.max()))
    if len(v) > 1:
        out["sd"] = float(v.std(ddof=1))
        if v.mean() != 0:
            out["cv"] = 100 * out["sd"] / abs(out["mean"])
    if (v > 0).all():
        logs = np.log(v)
        out["gmean"] = float(np.exp(logs.mean()))
        if len(v) > 1:
            out["gcv"] = 100 * math.sqrt(math.expm1(float(logs.var(ddof=1))))
    return out
