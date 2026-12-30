"""Statistics computed once in Python for graphs, so that the matplotlib and
ggplot2 engines draw exactly the same numbers."""
from __future__ import annotations

import itertools
import math
import re

import numpy as np
import pandas as pd
from scipy import stats

from ..core import curvefit, globalfit
from ..core.curvefit import MODELS, fit_model
from ..core.errors import AnalysisError
from ..core.results import stars


# ---------------------------------------------------------------- summaries
def summarize(values, center: str = "mean", error: str = "sd") -> dict:
    """``{"n", "center", "lo", "hi"}`` — lo/hi are the error-bar ends
    (None when ``error == "none"`` or not computable)."""
    v = np.asarray(values, dtype=float)
    v = v[np.isfinite(v)]
    n = len(v)
    if n == 0:
        return {"n": 0, "center": None, "lo": None, "hi": None}
    if center == "median":
        c = float(np.median(v))
    elif center == "geomean":
        pos = v[v > 0]
        c = float(np.exp(np.mean(np.log(pos)))) if len(pos) else float("nan")
    else:
        c = float(np.mean(v))
    lo = hi = None
    if error == "range":
        lo, hi = float(np.min(v)), float(np.max(v))
    elif error == "iqr":
        lo, hi = (float(q) for q in np.percentile(v, [25, 75]))
    elif error in ("sd", "sem", "ci95") and n > 1:
        if center == "geomean":
            pos = v[v > 0]
            if len(pos) > 1:
                ls = float(np.std(np.log(pos), ddof=1))
                if error == "sem":
                    ls /= math.sqrt(len(pos))
                elif error == "ci95":
                    ls = ls / math.sqrt(len(pos)) * stats.t.ppf(0.975, len(pos) - 1)
                lo, hi = c / math.exp(ls), c * math.exp(ls)
        elif center == "median" and error == "ci95":
            # distribution-free CI of the median from order statistics
            k = int(stats.binom.ppf(0.025, n, 0.5))
            s = np.sort(v)
            lo, hi = float(s[max(k - 1, 0)]), float(s[min(n - k, n - 1)])
        else:
            sd = float(np.std(v, ddof=1))
            half = sd
            if error == "sem":
                half = sd / math.sqrt(n)
            elif error == "ci95":
                half = sd / math.sqrt(n) * stats.t.ppf(0.975, n - 1)
            lo, hi = c - half, c + half
    return {"n": n, "center": c, "lo": lo, "hi": hi}


def summarize_stats(mean: float, sd: float, n: int, error: str = "sd") -> dict:
    """:func:`summarize` for a pre-computed mean, SD and N (``sd`` NaN = unknown)."""
    lo = hi = None
    if error in ("sd", "sem", "ci95") and n > 1 and math.isfinite(sd):
        half = sd
        if error == "sem":
            half = sd / math.sqrt(n)
        elif error == "ci95":
            half = sd / math.sqrt(n) * stats.t.ppf(0.975, n - 1)
        lo, hi = mean - half, mean + half
    return {"n": int(n), "center": float(mean), "lo": lo, "hi": hi}


def effective_error(center: str, error: str) -> tuple[str, str | None]:
    """A median with SD or SEM bars is not a meaningful summary (SD and SEM
    are defined around the mean), so those combinations are drawn with the
    interquartile range. Returns ``(error to use, note for the user or None)``."""
    if center == "median" and error in ("sd", "sem"):
        return "iqr", ("SD and SEM describe scatter around the mean, so with the median the error bars show the "
                       "interquartile range instead. Choose IQR, range or 95% CI to make this explicit.")
    return error, None


ERROR_LABEL = {"sd": "SD", "sem": "SEM", "ci95": "95% CI", "iqr": "IQR", "range": "range", "none": ""}
CENTER_LABEL = {"mean": "Mean", "median": "Median", "geomean": "Geometric mean"}


# ---------------------------------------------------------------- brackets
def _adjust(pvals: list[float], method: str) -> list[float]:
    if method in (None, "", "none") or len(pvals) <= 1:
        return list(pvals)
    from statsmodels.stats.multitest import multipletests
    name = {"holm": "holm", "bonferroni": "bonferroni", "sidak": "sidak", "holm_sidak": "holm-sidak",
            "fdr_bh": "fdr_bh"}.get(method, "holm")
    return list(multipletests(pvals, method=name)[1])


def _test(a: np.ndarray, b: np.ndarray, test: str) -> float:
    try:
        if test == "t":
            return float(stats.ttest_ind(a, b, equal_var=True).pvalue)
        if test == "welch":
            return float(stats.ttest_ind(a, b, equal_var=False).pvalue)
        if test == "mannwhitney":
            return float(stats.mannwhitneyu(a, b, alternative="two-sided").pvalue)
        if test == "paired_t":
            return float(stats.ttest_rel(a, b).pvalue)
        if test == "wilcoxon":
            return float(stats.wilcoxon(a, b).pvalue)
    except ValueError:
        return float("nan")
    raise AnalysisError(f"Unknown test: {test}")


#: tests that analyse all groups together and carry their own multiplicity control
FAMILY_TESTS = ("tukey", "dunnett", "games_howell", "dunn", "anova_t")


def _family_pvalues(groups: dict[str, np.ndarray], test: str, pairs: list[tuple[str, str]]) -> list[float]:
    """P values for ``pairs`` from a procedure that uses all groups at once —
    the same procedures the one-way ANOVA and Kruskal–Wallis analyses report."""
    names = list(groups)
    usable = {n: v for n, v in groups.items() if len(v) >= 2}
    nan = float("nan")
    if len(usable) < 2:
        return [nan] * len(pairs)
    keys = list(usable)
    arrays = [usable[k] for k in keys]
    idx = {k: i for i, k in enumerate(keys)}
    try:
        if test == "tukey":                       # Tukey–Kramer after ordinary one-way ANOVA
            pm = stats.tukey_hsd(*arrays).pvalue
            return [float(pm[idx[a], idx[b]]) if a in idx and b in idx else nan for a, b in pairs]
        if test == "dunnett":                     # many-to-one comparisons with a control
            ctrl = pairs[0][0] if pairs else names[0]
            if ctrl not in idx:
                return [nan] * len(pairs)
            others = [k for k in keys if k != ctrl]
            res = stats.dunnett(*[usable[k] for k in others], control=usable[ctrl])
            pv = dict(zip(others, np.atleast_1d(res.pvalue)))
            return [float(pv[b]) if b in pv else nan for _, b in pairs]
        if test == "games_howell":                # unequal variances: Welch t with the studentized range
            k = len(keys)
            out = []
            for a, b in pairs:
                if a not in idx or b not in idx:
                    out.append(nan)
                    continue
                x, y = usable[a], usable[b]
                va, vb = np.var(x, ddof=1) / len(x), np.var(y, ddof=1) / len(y)
                se = math.sqrt(va + vb)
                if se == 0:
                    out.append(nan)
                    continue
                df = (va + vb) ** 2 / (va ** 2 / (len(x) - 1) + vb ** 2 / (len(y) - 1))
                q = abs(np.mean(x) - np.mean(y)) / se * math.sqrt(2)
                out.append(float(stats.studentized_range.sf(q, k, df)))
            return out
        if test == "anova_t":                     # t tests with the ANOVA's pooled SD and error df (uncorrected here)
            n_tot = sum(len(v) for v in arrays)
            df = n_tot - len(arrays)
            if df < 1:
                return [nan] * len(pairs)
            mse = sum(float(np.sum((v - np.mean(v)) ** 2)) for v in arrays) / df
            out = []
            for a, b in pairs:
                if a not in idx or b not in idx or mse <= 0:
                    out.append(nan)
                    continue
                x, y = usable[a], usable[b]
                t = (np.mean(x) - np.mean(y)) / math.sqrt(mse * (1 / len(x) + 1 / len(y)))
                out.append(float(2 * stats.t.sf(abs(t), df)))
            return out
        if test == "dunn":                        # Dunn's rank-sum z tests after Kruskal–Wallis (uncorrected here)
            import scikit_posthocs as sp
            pm = sp.posthoc_dunn(arrays, p_adjust=None).to_numpy()
            return [float(pm[idx[a], idx[b]]) if a in idx and b in idx else nan for a, b in pairs]
    except ValueError:
        return [nan] * len(pairs)
    raise AnalysisError(f"Unknown test: {test}")


def p_label(p: float, style: str) -> str:
    if p is None or p != p:
        return "n/a"
    if style == "p":
        return "p < 0.0001" if p < 0.0001 else f"p = {p:.3f}" if p >= 0.001 else f"p = {p:.4f}"
    return stars(p)


def _parse_custom(text: str, names: list[str]) -> list[tuple[str, str]]:
    pairs = []
    lookup = {n.lower(): n for n in names}
    for chunk in re.split(r"[;\n]+", text or ""):
        parts = re.split(r"\s+vs\.?\s+|\s*[-–—]\s*|\s*,\s*", chunk.strip(), maxsplit=1)
        if len(parts) == 2:
            a, b = (lookup.get(p.strip().lower()) for p in parts)
            if a and b and a != b:
                pairs.append((a, b))
    return pairs


def pairwise_brackets(groups: dict[str, np.ndarray], test: str, comparisons: str = "all",
                      control: str = "", custom: str = "", adjust: str = "holm",
                      label: str = "stars", hide_ns: bool = False,
                      paired: pd.DataFrame | None = None) -> list[dict]:
    """Significance brackets ``[{"g1", "g2", "p", "label"}]`` between groups."""
    names = list(groups)
    if test in (None, "", "none") or len(names) < 2:
        return []
    if comparisons == "control":
        ctrl = control if control in names else names[0]
        pairs = [(ctrl, n) for n in names if n != ctrl]
    elif comparisons == "adjacent":
        pairs = list(zip(names[:-1], names[1:]))
    elif comparisons == "custom":
        pairs = _parse_custom(custom, names)
    else:
        pairs = list(itertools.combinations(names, 2))
    if test == "dunnett":          # Dunnett's test is by definition "each group against the control"
        ctrl = control if control in names else names[0]
        pairs = [(ctrl, n) for n in names if n != ctrl]
    if len(pairs) > 45:
        raise AnalysisError("Too many comparisons to draw (more than 45). "
                            "Compare against a control or list custom pairs instead.")
    if test in FAMILY_TESTS:
        ps = _family_pvalues(groups, test, pairs)
        if test in ("dunn", "anova_t"):   # corrected over the comparisons shown, as in the analysis
            finite = [i for i, p in enumerate(ps) if p == p]
            for i, p in zip(finite, _adjust([ps[i] for i in finite], adjust)):
                ps[i] = float(p)
        out = []
        for (a, b), p in zip(pairs, ps):
            if hide_ns and not (p == p and p < 0.05):
                continue
            out.append({"g1": a, "g2": b, "p": None if p != p else p, "label": p_label(p, label)})
        return out
    ps = []
    for a, b in pairs:
        if test in ("paired_t", "wilcoxon"):
            if paired is None:
                raise AnalysisError("Paired tests need paired data.")
            sub = paired[[a, b]].dropna()
            ps.append(_test(sub[a].to_numpy(), sub[b].to_numpy(), test) if len(sub) > 1 else float("nan"))
        else:
            ps.append(_test(groups[a], groups[b], test) if min(len(groups[a]), len(groups[b])) > 1 else float("nan"))
    finite = [i for i, p in enumerate(ps) if p == p]
    adj = _adjust([ps[i] for i in finite], adjust)
    for i, p in zip(finite, adj):
        ps[i] = float(p)
    out = []
    for (a, b), p in zip(pairs, ps):
        if hide_ns and not (p == p and p < 0.05):
            continue
        out.append({"g1": a, "g2": b, "p": None if p != p else p, "label": p_label(p, label)})
    return out


# -------------------------------------------------------------------- fits
FIT_CHOICES = [("none", "None")] + [(m.id, m.name) for m in MODELS.values()] + [
    ("custom", "Your own equation (type it below)"),
    ("loess", "LOWESS smoother"), ("spline", "Smoothing spline"), ("connect_means", "Point-to-point through means")]
CURVE_MODEL_IDS = [*MODELS, "custom"]     # the choices of FIT_CHOICES that are fitted models
NEEDS_VALUES = [m.id for m in MODELS.values() if m.constants]


def keeps_zero_x(model_id: str) -> bool:
    """Models whose points at X ≤ 0 are used for the fit even when a log axis cannot show them."""
    return model_id == "custom" or (model_id in MODELS and MODELS[model_id].nonneg_x)


def curve_model(model_id: str, settings: dict) -> tuple["curvefit.Model", dict]:
    """``(model, fixed values)`` from a graph's curve-fit options."""
    if model_id == "custom":
        model = curvefit.custom_model(settings.get("equation", ""))
    elif model_id in MODELS:
        model = MODELS[model_id]
    else:
        raise AnalysisError(f"Unknown model: {model_id}")
    model = curvefit.with_settings(model, curvefit.parse_bounds(settings.get("bounds", ""), model),
                                   curvefit.parse_constraints(settings.get("start", ""), model, "starting value"))
    return model, curvefit.parse_constraints(settings.get("constraints", ""), model)


def _curve_label(fit, model_id: str) -> str:
    p = fit.params
    if model_id == "linear":
        return f"Y = {p['Slope']:.4g}·X {'+' if p['Intercept'] >= 0 else '−'} {abs(p['Intercept']):.4g}"
    if "EC50" in p:
        return f"EC50 = {p['EC50']:.4g}"
    if "LogEC50" in p:
        return f"LogEC50 = {p['LogEC50']:.4g}"
    if "Km" in p and "Vmax" in p and len(p) == 2:
        return f"Vmax = {p['Vmax']:.4g}, Km = {p['Km']:.4g}"
    if "K" in p and model_id.startswith("exp"):
        return f"K = {p['K']:.4g}"
    if model_id == "custom" or (model_id in MODELS and MODELS[model_id].auto):
        first = [k for k in ("kon", "koff", "Ki") if k in p] or list(p)[:3]
        return ", ".join(f"{k} = {p[k]:.4g}" for k in first)
    return fit.model.name.split(":")[0]


def _curve(fit, grid, band: bool, label: str) -> dict:
    with np.errstate(all="ignore"):
        yg = fit.predict(grid)
        lo, hi = fit.band(grid) if band else (None, None)
    if fit.r2 == fit.r2:
        label += f" (R² = {fit.r2:.3f})"
    return {"x": grid, "y": yg, "lo": lo, "hi": hi, "label": label, "r2": fit.r2, "params": fit.params}


def _curve_grid(x: np.ndarray, log_x: bool, n: int) -> np.ndarray:
    lo, hi = float(np.min(x)), float(np.max(x))
    if log_x and lo <= 0 and np.any(x > 0):
        lo = float(np.min(x[x > 0]))
    return np.geomspace(lo, hi, n) if (log_x and lo > 0) else np.linspace(lo, hi, n)


def fit_global_series(data: dict, model_id: str, settings: dict, log_x: bool = False, n_grid: int = 200,
                      band: bool = True) -> dict:
    """:func:`fit_series` for all series at once (a global fit): ``data[name] = (x, y)``."""
    model, fixed = curve_model(model_id, settings)
    names = list(data)
    values, _ = globalfit.resolve_constants(model, settings.get("values", ""), names, fixed)
    sets = [globalfit.DataSet(n, data[n][0], data[n][1], v) for n, v in zip(names, values)]
    free = [p for p in model.params if p not in fixed and not any(p in v for v in values)]
    shared = globalfit.sharing(model, settings.get("sharing", "choose"), settings.get("shared", ""), free,
                               any(values))
    g = globalfit.fit_global(model, sets, shared, fixed, weighting=settings.get("weighting", "none"), maxfev=2000)
    out = {}
    for d, per_set in zip(g.sets, values):
        view = g.views[d.name]
        own = [p for p in g.free if p not in g.shared]
        if own:
            label = ", ".join(f"{p} = {view.params[p]:.4g}" for p in own[:2])
        elif per_set:
            label = ", ".join(f"{k} = {v:g}" for k, v in per_set.items())
        else:
            label = _curve_label(view, model_id)
        x = d.x[d.x > 0] if log_x and not keeps_zero_x(model_id) else d.x
        if not len(x) or np.ptp(x) == 0:
            continue
        out[d.name] = _curve(view, _curve_grid(x, log_x, n_grid), band, label)
    return out


def fit_series(x, y, model: str, log_x: bool = False, span: float = 0.75,
               n_grid: int = 200, band: bool = True, settings: dict | None = None) -> dict | None:
    """Fitted curve for one series: ``{"x", "y", "lo", "hi", "label", "r2", "params"}``."""
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    ok = np.isfinite(x) & np.isfinite(y)
    if log_x and not keeps_zero_x(model):
        ok &= x > 0
    x, y = x[ok], y[ok]
    if model in (None, "", "none") or len(x) < 2:
        return None
    lo_x, hi_x = float(np.min(x)), float(np.max(x))
    if lo_x == hi_x:
        return None
    grid = np.geomspace(lo_x, hi_x, n_grid) if (log_x and lo_x > 0) else np.linspace(lo_x, hi_x, n_grid)
    if model == "loess":
        from statsmodels.nonparametric.smoothers_lowess import lowess
        xs = np.log10(x) if log_x else x
        sm = lowess(y, xs, frac=min(max(span, 0.15), 1.0), return_sorted=True)
        ux, idx = np.unique(sm[:, 0], return_index=True)
        gx = np.log10(grid) if log_x else grid
        return {"x": grid, "y": np.interp(gx, ux, sm[idx, 1]), "lo": None, "hi": None,
                "label": "LOWESS", "r2": None, "params": {}}
    if model == "spline":
        from scipy.interpolate import UnivariateSpline
        xs = np.log10(x) if log_x else x
        d = pd.DataFrame({"x": xs, "y": y}).groupby("x", as_index=False).mean().sort_values("x")
        if len(d) < 4:
            return None
        spl = UnivariateSpline(d["x"], d["y"], k=3, s=len(d) * float(np.var(d["y"])) * 0.05)
        gx = np.log10(grid) if log_x else grid
        return {"x": grid, "y": spl(gx), "lo": None, "hi": None, "label": "Spline", "r2": None, "params": {}}
    if model == "connect_means":
        d = pd.DataFrame({"x": x, "y": y}).groupby("x", as_index=False).mean().sort_values("x")
        return {"x": d["x"].to_numpy(), "y": d["y"].to_numpy(), "lo": None, "hi": None,
                "label": "Means", "r2": None, "params": {}}
    settings = settings or {}
    chosen, fixed = curve_model(model, settings)
    # a curve on a graph: give up quickly on data that have no such curve
    fit = fit_model(chosen, x, y, maxfev=600, fixed=fixed, weighting=settings.get("weighting", "none"))
    if keeps_zero_x(model):
        grid = _curve_grid(x, log_x, n_grid)
    return _curve(fit, grid, band, _curve_label(fit, model))


# ---------------------------------------------------------------- survival
def km_curve(time, event) -> dict:
    """Kaplan–Meier estimate with log-log 95 % CI. Arrays start at t = 0."""
    t = np.asarray(time, dtype=float)
    e = np.asarray(event, dtype=bool)
    order = np.argsort(t, kind="stable")
    t, e = t[order], e[order]
    n = len(t)
    times, surv, lo, hi, at_risk_list = [0.0], [1.0], [1.0], [1.0], [n]
    s, var_sum = 1.0, 0.0
    cens_t, cens_s = [], []
    for ut in np.unique(t):
        at_risk = int(np.sum(t >= ut))
        d = int(np.sum((t == ut) & e))
        c = int(np.sum((t == ut) & ~e))
        if d > 0:
            s *= 1 - d / at_risk
            if at_risk > d:
                var_sum += d / (at_risk * (at_risk - d))
            times.append(float(ut))
            surv.append(s)
            at_risk_list.append(at_risk)
            if 0 < s < 1 and var_sum > 0:
                se = math.sqrt(var_sum) / abs(math.log(s))
                lo.append(s ** math.exp(1.96 * se))
                hi.append(s ** math.exp(-1.96 * se))
            else:
                lo.append(s)
                hi.append(s)
        if c > 0:
            cens_t.append(float(ut))
            cens_s.append(s)
    last = float(np.max(t)) if n else 0.0
    if times[-1] < last:      # extend the step to the last follow-up time
        times.append(last); surv.append(s); lo.append(lo[-1]); hi.append(hi[-1])
    below = [tt for tt, ss in zip(times, surv) if ss <= 0.5]
    return {"time": times, "surv": surv, "lo": lo, "hi": hi,
            "censor_time": cens_t, "censor_surv": cens_s,
            "n": n, "events": int(e.sum()), "median": below[0] if below else None}


def at_risk(time, ticks) -> list[int]:
    t = np.asarray(time, dtype=float)
    return [int(np.sum(t >= k)) for k in ticks]


def logrank_p(time, event, group) -> float | None:
    from lifelines.statistics import multivariate_logrank_test
    try:
        return float(multivariate_logrank_test(time, group, event).p_value)
    except Exception:
        return None


# --------------------------------------------------------------------- ROC
def roc_curve(y_true, score) -> dict:
    """ROC for a binary outcome (True = positive). Higher score = positive;
    the direction is flipped automatically when AUC < 0.5."""
    from sklearn.metrics import roc_auc_score, roc_curve as _roc
    y = np.asarray(y_true, dtype=bool)
    s = np.asarray(score, dtype=float)
    auc = float(roc_auc_score(y, s))
    flipped = auc < 0.5
    if flipped:
        s = -s
        auc = 1 - auc
    fpr, tpr, thr = _roc(y, s)
    n1, n0 = int(y.sum()), int((~y).sum())
    q1, q2 = auc / (2 - auc), 2 * auc ** 2 / (1 + auc)
    se = math.sqrt(max((auc * (1 - auc) + (n1 - 1) * (q1 - auc ** 2) + (n0 - 1) * (q2 - auc ** 2)) / (n1 * n0), 0))
    return {"fpr": fpr, "tpr": tpr, "threshold": np.where(np.isfinite(thr), -thr if flipped else thr, np.nan),
            "auc": auc, "se": se, "lo": max(auc - 1.96 * se, 0.0), "hi": min(auc + 1.96 * se, 1.0),
            "n_pos": n1, "n_neg": n0, "flipped": flipped}


# ------------------------------------------------------------------ matrix
def cluster_order(m: np.ndarray) -> list[int]:
    """Leaf order of an average-linkage hierarchical clustering of rows."""
    from scipy.cluster.hierarchy import leaves_list, linkage
    if m.shape[0] < 3:
        return list(range(m.shape[0]))
    filled = np.where(np.isfinite(m), m, np.nanmean(m))
    try:
        return [int(i) for i in leaves_list(linkage(filled, method="average", optimal_ordering=True))]
    except Exception:
        return list(range(m.shape[0]))


def cluster_tree(m: np.ndarray, method: str = "average", metric: str = "euclidean") -> tuple[list[int], list[list[float]]]:
    """Hierarchical clustering of the rows of ``m`` for a heat map with a dendrogram.

    Returns ``(order, segments)``: the leaf order (row indices) and the tree as
    straight segments ``[pos0, h0, pos1, h1]`` — ``pos`` in units of the
    display position (0 = first leaf of ``order``), ``h`` the merge height
    scaled to 0–1 (1 = root). Fewer than two rows give an empty tree.
    Missing cells are replaced by the overall mean before distances are taken;
    ``metric="correlation"`` uses 1 − Pearson r (rows without spread count as r = 0).
    """
    from scipy.cluster.hierarchy import dendrogram, linkage
    from scipy.spatial.distance import pdist
    n = m.shape[0]
    if n < 2:
        return list(range(n)), []
    fill = np.nanmean(m) if np.isfinite(m).any() else 0.0
    filled = np.where(np.isfinite(m), m, fill)
    if method not in ("average", "complete", "single", "ward"):
        method = "average"
    try:
        if metric == "correlation" and method != "ward":
            with np.errstate(all="ignore"):
                d = pdist(filled, metric="correlation")
            d = np.where(np.isfinite(d), d, 1.0)
        else:
            d = pdist(filled, metric="euclidean")
        z = linkage(d, method=method, optimal_ordering=n <= 300)
        tree = dendrogram(z, no_plot=True)
    except Exception:
        return list(range(n)), []
    top = max((max(row) for row in tree["dcoord"]), default=0.0) or 1.0
    segs = []
    for xs, hs in zip(tree["icoord"], tree["dcoord"]):
        pos = [(x - 5.0) / 10.0 for x in xs]
        h = [float(v) / top for v in hs]
        for k in range(3):
            segs.append([pos[k], h[k], pos[k + 1], h[k + 1]])
    return [int(i) for i in tree["leaves"]], segs


# -------------------------------------------------------- estimation statistics
EFFECT_LABEL = {"mean_diff": "Mean difference", "median_diff": "Median difference", "hedges_g": "Hedges' g"}


def _hedges_correction(df: float) -> float:
    """Exact small-sample correction factor J (Hedges 1981) for ``df`` degrees of freedom."""
    from scipy.special import gammaln
    if df < 2:
        return 1.0
    return float(math.exp(gammaln(df / 2) - math.log(math.sqrt(df / 2)) - gammaln((df - 1) / 2)))


def effect_statistic(a, b, effect: str = "mean_diff", paired: bool = False, axis: int = -1):
    """Effect of ``b`` (test) relative to ``a`` (control) along ``axis``.

    mean_diff    mean(b) − mean(a)                 (paired: mean of the differences — the same number)
    median_diff  median(b) − median(a)             (paired: median of the differences)
    hedges_g     (mean(b) − mean(a)) / SD × J      SD pooled over both groups (paired: the average
                 SD, sqrt((sd_a² + sd_b²) / 2)); J = Hedges' small-sample correction for n_a + n_b − 2 df
    """
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    if effect == "median_diff":
        if paired:
            return np.median(b - a, axis=axis)
        return np.median(b, axis=axis) - np.median(a, axis=axis)
    diff = np.mean(b, axis=axis) - np.mean(a, axis=axis)
    if effect != "hedges_g":
        return diff
    na, nb = a.shape[axis], b.shape[axis]
    va, vb = np.var(a, axis=axis, ddof=1), np.var(b, axis=axis, ddof=1)
    if paired:
        sd = np.sqrt((va + vb) / 2)
    else:
        sd = np.sqrt(((na - 1) * va + (nb - 1) * vb) / (na + nb - 2))
    with np.errstate(all="ignore"):
        return diff / sd * _hedges_correction(na + nb - 2)


def bootstrap_effect(a, b, effect: str = "mean_diff", paired: bool = False, level: float = 0.95,
                     n_boot: int = 5000, seed: int = 12345) -> dict:
    """Effect size of ``b`` versus ``a`` with a bias-corrected and accelerated
    (BCa) bootstrap confidence interval (Efron 1987; as in Ho et al. 2019 and
    ``scipy.stats.bootstrap(method="BCa")``).

    Unpaired: both groups are resampled independently with replacement.
    Paired: the pairs (rows) are resampled. The acceleration comes from the
    jackknife (over both groups when unpaired). Deterministic for a given
    ``seed``. Returns ``{"effect", "lo", "hi", "dist" (sorted bootstrap
    statistics), "n_boot", "method" ("bca" | "percentile")}``; ``lo`` / ``hi``
    are None when no interval can be computed (too few values, no spread).
    """
    from scipy.special import ndtr, ndtri
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    a, b = a[np.isfinite(a)] if not paired else a, b[np.isfinite(b)] if not paired else b
    if paired:
        ok = np.isfinite(a) & np.isfinite(b)
        a, b = a[ok], b[ok]
    na, nb = len(a), len(b)
    none = {"effect": None, "lo": None, "hi": None, "dist": np.array([]), "n_boot": 0, "method": "none"}
    if na < 2 or nb < 2:
        if na and nb and effect != "hedges_g":
            none["effect"] = float(effect_statistic(a, b, effect, paired))
        return none
    with np.errstate(all="ignore"):
        theta = float(effect_statistic(a, b, effect, paired))
    if not math.isfinite(theta):
        return none
    n_boot = int(min(max(n_boot, 100), 50000))
    rng = np.random.default_rng(int(seed) % (2 ** 63))
    chunk = max(1, int(4_000_000 // max(na + nb, 1)))
    parts = []
    done = 0
    with np.errstate(all="ignore"):
        while done < n_boot:
            k = min(chunk, n_boot - done)
            if paired:
                idx = rng.integers(0, na, size=(k, na))
                parts.append(effect_statistic(a[idx], b[idx], effect, True))
            else:
                ia = rng.integers(0, na, size=(k, na))
                ib = rng.integers(0, nb, size=(k, nb))
                parts.append(effect_statistic(a[ia], b[ib], effect, False))
            done += k
    dist = np.concatenate(parts)
    dist = np.sort(dist[np.isfinite(dist)])
    out = {"effect": theta, "lo": None, "hi": None, "dist": dist, "n_boot": int(len(dist)), "method": "none"}
    if len(dist) < 50 or dist[0] == dist[-1]:
        return out
    alpha = (1 - level) / 2
    # bias correction: where the observed effect sits in the bootstrap distribution
    pct = (np.sum(dist < theta) + np.sum(dist <= theta)) / (2 * len(dist))
    z0 = float(ndtri(pct))
    # acceleration from the jackknife
    with np.errstate(all="ignore"):
        if paired:
            keep = ~np.eye(na, dtype=bool)
            jk = [effect_statistic(a[np.where(keep)[1].reshape(na, na - 1)],
                                   b[np.where(keep)[1].reshape(na, na - 1)], effect, True)]
        else:
            ka, kb = ~np.eye(na, dtype=bool), ~np.eye(nb, dtype=bool)
            ja = a[np.where(ka)[1].reshape(na, na - 1)]
            jb = b[np.where(kb)[1].reshape(nb, nb - 1)]
            jk = [effect_statistic(ja, np.broadcast_to(b, (na, nb)), effect, False),
                  effect_statistic(np.broadcast_to(a, (nb, na)), jb, effect, False)]
    num = den = 0.0
    for t in jk:
        t = np.asarray(t, dtype=float)
        n = len(t)
        u = (n - 1) * (np.mean(t) - t)
        num += float(np.sum(u ** 3)) / n ** 3
        den += float(np.sum(u ** 2)) / n ** 2
    acc = num / (6 * den ** 1.5) if den > 0 and math.isfinite(num) else float("nan")
    method = "bca"
    if not (math.isfinite(z0) and math.isfinite(acc)):
        q = [alpha, 1 - alpha]                      # degenerate: fall back to the percentile interval
        method = "percentile"
    else:
        zl, zu = float(ndtri(alpha)), float(ndtri(1 - alpha))
        q = [float(ndtr(z0 + (z0 + zl) / (1 - acc * (z0 + zl)))), float(ndtr(z0 + (z0 + zu) / (1 - acc * (z0 + zu))))]
        if not all(math.isfinite(v) for v in q):
            q, method = [alpha, 1 - alpha], "percentile"
    lo, hi = (float(v) for v in np.percentile(dist, [100 * q[0], 100 * q[1]]))
    out.update(lo=lo, hi=hi, method=method)
    return out


# ----------------------------------------------------------------------- sets
def set_regions(sets: dict[str, set]) -> list[dict]:
    """Exclusive intersections of named sets: for every combination of sets
    that has members, ``{"sets": [names], "members": set, "count": int}`` —
    the elements that belong to exactly those sets and to no other."""
    names = list(sets)
    combos: dict[tuple, set] = {}
    for el in set().union(*sets.values()) if sets else set():
        key = tuple(n for n in names if el in sets[n])
        combos.setdefault(key, set()).add(el)
    return [{"sets": list(k), "members": v, "count": len(v)} for k, v in combos.items()]


def _lens_area(r1: float, r2: float, d: float) -> float:
    """Area of the intersection of two circles with radii r1, r2 and centre distance d."""
    if d >= r1 + r2:
        return 0.0
    if d <= abs(r1 - r2):
        return math.pi * min(r1, r2) ** 2
    a1 = r1 * r1 * math.acos((d * d + r1 * r1 - r2 * r2) / (2 * d * r1))
    a2 = r2 * r2 * math.acos((d * d + r2 * r2 - r1 * r1) / (2 * d * r2))
    k = 0.5 * math.sqrt(max((-d + r1 + r2) * (d + r1 - r2) * (d - r1 + r2) * (d + r1 + r2), 0.0))
    return a1 + a2 - k


def venn2_geometry(n1: int, n2: int, n12: int) -> tuple[float, float, float]:
    """Radii and centre distance ``(r1, r2, d)`` of two circles whose areas and
    overlap are proportional to the set sizes ``n1``, ``n2`` and the size of
    the intersection ``n12`` (the larger radius is 1). Disjoint sets get a
    small gap; a set inside the other sits inside its circle."""
    big = max(n1, n2, 1)
    r1, r2 = math.sqrt(n1 / big), math.sqrt(n2 / big)
    if n12 <= 0:
        return r1, r2, (r1 + r2) * 1.08
    target = n12 / big * math.pi
    if n12 >= min(n1, n2):
        return r1, r2, abs(r1 - r2) * 0.5
    lo, hi = abs(r1 - r2), r1 + r2
    for _ in range(80):
        mid = (lo + hi) / 2
        if _lens_area(r1, r2, mid) > target:
            lo = mid
        else:
            hi = mid
    return r1, r2, (lo + hi) / 2
