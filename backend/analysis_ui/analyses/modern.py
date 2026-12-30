"""Analyses that current biology papers report and classic packages lack:

* ``estimation_stats`` – effect sizes with bootstrap confidence intervals (Ho et al. 2019)
* ``qpcr_ddct``        – qPCR relative expression by the ΔΔCt method (Livak & Schmittgen 2001)
* ``p_adjust``         – adjust a list of P values for multiple testing (FWER / FDR / q-values)
* ``enrichment``       – overlap of two sets: hypergeometric test, fold enrichment, Jaccard index
* ``trend_test``       – Jonckheere–Terpstra and Cochran–Armitage tests for trend
* ``tsne``             – t-SNE / UMAP embedding of a multivariate table
* ``meta_analysis``    – fixed (common) and random-effects meta-analysis with a forest plot

Convention, as elsewhere in the app: differences are *other group − control*.
"""
from __future__ import annotations

import math
import re
import warnings

import numpy as np
import pandas as pd
from scipy import special, stats

from ..core import analysis, opt, Context, Results, AnalysisError, new_figure, COLORS, stars, p_text
from .descriptive import conf_opt, conf_level, pct, fnum, layout_options, parse_numbers, strip_axis, value_label
from .two_groups import descriptives_table
from .categorical import ci_wilson
from .multivariate import _matrix, _scale, _row_labels, _dropped_warning, _color_groups, GREY

DARK = "#222222"


def _plural(n: int, word: str, plural: str | None = None) -> str:
    return f"{n} {word if n == 1 else plural or word + 's'}"


def _text_labels(s: pd.Series) -> np.ndarray:
    """A column as text labels (whole numbers without a decimal point); missing → None."""
    out = []
    for v in s.astype(object).tolist():
        if v is None or (isinstance(v, float) and math.isnan(v)) or v is pd.NA:
            out.append(None)
        elif isinstance(v, (float, np.floating)) and float(v).is_integer():
            out.append(str(int(v)))
        else:
            out.append(str(v).strip() or None)
    return np.array(out, dtype=object)


def _level_order(s: pd.Series, labels: np.ndarray) -> list[str]:
    """Display order of the labels: the level order of a categorical column,
    ascending for a numeric one."""
    present = {l for l in labels if l is not None}
    if isinstance(s.dtype, pd.CategoricalDtype):
        return [str(c) for c in s.cat.categories if str(c) in present]
    return sorted(present, key=float)


# ===========================================================================
# 1. Estimation statistics
# ===========================================================================

EFFECTS = [("mean_diff", "Mean difference"), ("median_diff", "Median difference"),
           ("cohens_d", "Cohen's d (standardized mean difference)"),
           ("hedges_g", "Hedges' g (d corrected for small samples)")]
EFFECT_NAME = {"mean_diff": "Mean difference", "median_diff": "Median difference",
               "cohens_d": "Cohen's d", "hedges_g": "Hedges' g"}


def hedges_j(df: float) -> float:
    """Small-sample correction factor of Hedges' g (the usual approximation)."""
    return 1 - 3 / (4 * df - 1) if df > 1 else math.nan


def effect_statistic(effect: str, paired: bool):
    """``f(control, test, axis)`` → effect size *test − control*, vectorized over ``axis``."""

    def mean_diff(a, b, axis=-1):
        return np.mean(b, axis=axis) - np.mean(a, axis=axis)

    def median_diff(a, b, axis=-1):
        if paired:
            return np.median(b - a, axis=axis)
        return np.median(b, axis=axis) - np.median(a, axis=axis)

    def cohens_d(a, b, axis=-1):
        na, nb = a.shape[axis], b.shape[axis]
        va, vb = np.var(a, axis=axis, ddof=1), np.var(b, axis=axis, ddof=1)
        sd = np.sqrt((va + vb) / 2) if paired else np.sqrt(((na - 1) * va + (nb - 1) * vb) / (na + nb - 2))
        with np.errstate(divide="ignore", invalid="ignore"):
            return (np.mean(b, axis=axis) - np.mean(a, axis=axis)) / sd

    def hedges_g(a, b, axis=-1):
        return cohens_d(a, b, axis=axis) * hedges_j(a.shape[axis] + b.shape[axis] - 2)

    return {"mean_diff": mean_diff, "median_diff": median_diff, "cohens_d": cohens_d, "hedges_g": hedges_g}[effect]


def estimate_effect(a: np.ndarray, b: np.ndarray, effect: str, paired: bool, conf: float,
                    n_resamples: int, seed: int) -> dict:
    """Effect size *b − a* with a bootstrap CI (BCa, falling back to percentile)
    and a two-sided permutation P value. Deterministic for a given seed."""
    fn = effect_statistic(effect, paired)
    a, b = np.asarray(a, float), np.asarray(b, float)
    if paired:                      # a canonical order makes the random draws independent of the row order
        order = np.lexsort((b, a))
        a, b = a[order], b[order]
    else:
        a, b = np.sort(a), np.sort(b)
    with np.errstate(divide="ignore", invalid="ignore"):
        est = float(fn(a, b))
    out = {"est": est, "lo": math.nan, "hi": math.nan, "ci_method": "not available", "p": math.nan,
           "p_method": "not available", "dist": np.array([])}
    if not np.isfinite(est):
        return out
    with warnings.catch_warnings(), np.errstate(divide="ignore", invalid="ignore"):
        warnings.simplefilter("ignore")
        dist, lo, hi = np.array([]), math.nan, math.nan
        kw = dict(statistic=fn, n_resamples=n_resamples, vectorized=True, paired=paired,
                  confidence_level=conf)
        try:
            res = stats.bootstrap((a, b), method="BCa", random_state=np.random.default_rng(seed), **kw)
            dist = np.asarray(res.bootstrap_distribution, float)
            lo, hi = float(res.confidence_interval.low), float(res.confidence_interval.high)
            method = "BCa"
        except Exception:
            method = ""
        if not (np.isfinite(lo) and np.isfinite(hi)):
            if not len(dist):
                try:
                    res = stats.bootstrap((a, b), method="percentile",
                                          random_state=np.random.default_rng(seed), **kw)
                    dist = np.asarray(res.bootstrap_distribution, float)
                except Exception:
                    dist = np.array([])
            ok = dist[np.isfinite(dist)]
            if len(ok) >= max(20, 0.5 * len(dist)):
                lo, hi = (float(v) for v in np.percentile(ok, [50 * (1 - conf), 100 - 50 * (1 - conf)]))
                method = "percentile"
            else:
                lo = hi = math.nan
                method = "not available"
        out.update(lo=lo, hi=hi, ci_method=method, dist=dist[np.isfinite(dist)])
        try:
            n_perm = 2.0 ** len(a) if paired else float(special.comb(len(a) + len(b), len(a)))
            res = stats.permutation_test((a, b), fn, permutation_type="samples" if paired else "independent",
                                         vectorized=True, n_resamples=n_resamples, alternative="two-sided",
                                         random_state=np.random.default_rng(seed + 1))
            p = float(res.pvalue)
            if np.isfinite(p):
                out.update(p=min(1.0, p), p_method="exact" if n_perm <= n_resamples else "Monte Carlo")
        except Exception:
            pass
    return out


@analysis(
    id="estimation_stats", name="Estimation statistics (effect size with bootstrap CI)",
    category="Compare two groups",
    description="How big is the difference? Effect sizes with bootstrap confidence intervals and an estimation "
                "plot, instead of only a P value.",
    keywords="estimation statistics effect size bootstrap confidence interval dabest gardner altman cumming plot "
             "mean difference median difference cohen d hedges g permutation test bca",
    options=[
        *opt.group_layout(paired=True),
        opt.choice("comparison", "Compare", [("control", "Every group with a control group"),
                                             ("pairs", "All pairs of groups"),
                                             ("paired", "Paired: every condition with a control condition")],
                   default="control"),
        opt.level("control", "Control group", sources=["group", "columns"],
                  visible={"comparison": ["control", "paired"]}, help="Leave empty to use the first group."),
        opt.choice("effect", "Effect size", EFFECTS, default="mean_diff"),
        conf_opt(section="Options"),
        opt.integer("resamples", "Bootstrap resamples", 5000, min=500, max=50000, section="Options"),
        opt.integer("seed", "Random seed", 12345, min=0, max=10 ** 9, section="Options"),
        opt.boolean("show_descriptives", "Descriptive statistics", True, section="Output"),
        opt.boolean("show_plot", "Estimation plot", True, section="Output"),
    ])
def estimation_stats(ctx: Context) -> Results:
    comparison = ctx.opt("comparison", "control")
    effect = ctx.opt("effect", "mean_diff")
    paired = comparison == "paired"
    conf = conf_level(ctx)
    cl = pct(conf)
    n_res = int(ctx.opt("resamples", 5000))
    seed = int(ctx.opt("seed", 12345))
    need = 3 if effect in ("cohens_d", "hedges_g") else 2

    if paired:
        full = ctx.paired(complete=False)
        names = list(full.columns)
        groups = {n: full[n].dropna().to_numpy(float) for n in names}
    else:
        groups = ctx.groups(min_groups=1)
        names = list(groups)
    if len(names) < 2:
        raise AnalysisError(f"At least two groups with data are needed, but {len(names)} "
                            f"{'was' if len(names) == 1 else 'were'} found. Select two or more columns, or a "
                            "grouping variable with two or more levels.")
    control = str(ctx.opt("control", "") or "")
    if comparison != "pairs":
        if control and control not in names:
            raise AnalysisError(f"The control group “{control}” was not found. Available groups: "
                                + ", ".join(names) + ".")
        control = control or names[0]
        todo = [(control, n) for n in names if n != control]
    else:
        todo = [(names[i], names[j]) for i in range(len(names)) for j in range(i + 1, len(names))]
    if len(todo) > 45:
        raise AnalysisError(f"That would be {len(todo)} comparisons. Compare every group with a control instead, "
                            "or select fewer groups.")

    r = Results()
    rows_out, dropped_pairs = [], 0
    for k, (na, nb) in enumerate(todo):
        if paired:
            both = full[[na, nb]].dropna()
            dropped_pairs += int(full[[na, nb]].notna().any(axis=1).sum() - len(both))
            a, b = both[na].to_numpy(float), both[nb].to_numpy(float)
            if len(a) < need:
                raise AnalysisError(f"Only {_plural(len(a), 'complete pair')} found for {nb} vs {na}; at least "
                                    f"{need} are needed. Each subject needs a value in both conditions.")
        else:
            a, b = groups[na], groups[nb]
            for nm, x in ((na, a), (nb, b)):
                if len(x) < need:
                    raise AnalysisError(f"Group “{nm}” has only {_plural(len(x), 'value')}; at least {need} "
                                        "are needed for a bootstrap confidence interval.")
        res = estimate_effect(a, b, effect, paired, conf, n_res, seed + 2 * k)
        res.update(control=na, test=nb, n_a=len(a), n_b=len(b))
        rows_out.append(res)

    ename = EFFECT_NAME[effect]
    if paired and effect == "mean_diff":
        ename = "Mean of paired differences"
    elif paired and effect == "median_diff":
        ename = "Median of paired differences"
    t = r.table(f"Effect sizes ({ename})",
                [("comp", "Comparison", "text"), ("n", "n", "text"), ("est", ename, "num"),
                 ("lo", f"{cl} CI lower", "num"), ("hi", f"{cl} CI upper", "num"), ("ci", "CI method", "text"),
                 ("p", "Permutation P value", "p"), ("stars", "P value summary", "text")])
    for res in rows_out:
        t.add_row(comp=f"{res['test']} − {res['control']}",
                  n=str(res["n_a"]) if paired else f"{res['n_b']} vs {res['n_a']}",
                  est=res["est"], lo=res["lo"], hi=res["hi"],
                  ci={"BCa": "BCa bootstrap", "percentile": "percentile bootstrap"}.get(res["ci_method"],
                                                                                         res["ci_method"]),
                  p=res["p"], stars=stars(res["p"]) if np.isfinite(res["p"]) else "")
    t.note(f"Estimation statistics (Ho et al. 2019, Nature Methods 16:565). Confidence intervals: bias-corrected "
           f"and accelerated (BCa) bootstrap, {n_res:,} resamples"
           + (" of whole pairs" if paired else " drawn within each group") + f", seed {seed}.")
    if effect == "cohens_d":
        t.note("Cohen's d = difference between means / " + ("average SD of the two conditions, √((s₁² + s₂²)/2)."
                                                             if paired else "pooled SD."))
    elif effect == "hedges_g":
        t.note("Hedges' g = Cohen's d × (1 − 3/(4·df − 1)), df = n₁ + n₂ − 2; d uses the "
               + ("average SD of the two conditions." if paired else "pooled SD."))
    elif effect == "median_diff":
        t.note("Median difference = " + ("median of the within-pair differences." if paired else
                                         "median of the group − median of the control."))
    exact = {res["p_method"] for res in rows_out}
    t.note("P value: two-sided permutation test of the same effect size ("
           + ("the two values of each pair are swapped at random" if paired else
              "group labels are shuffled")
           + "; " + (f"all possible permutations (exact)" if exact == {"exact"} else
                     f"{n_res:,} random permutations, or all of them when fewer exist")
           + "); two-sided P = twice the smaller tail. It is not a t test.")
    if len(rows_out) > 1:
        t.note("Intervals and P values are not adjusted for the number of comparisons.")
    if any(res["ci_method"] == "percentile" for res in rows_out):
        r.warn("For at least one comparison the BCa interval could not be computed (too little variation "
               "between resamples), so the simpler percentile bootstrap interval is shown instead.")
    if any(res["ci_method"] == "not available" for res in rows_out):
        r.warn("For at least one comparison no bootstrap interval could be computed: the values do not vary enough.")
    if dropped_pairs:
        r.warn(f"{_plural(dropped_pairs, 'subject')} with a missing value in one of the two conditions "
               f"{'was' if dropped_pairs == 1 else 'were'} left out of that comparison.")
    if min(min(res["n_a"], res["n_b"]) for res in rows_out) < 5:
        r.warn("With fewer than 5 values in a group, bootstrap intervals are unreliable (they tend to be too "
               "narrow). Treat them as a rough guide.")
    if ctx.opt("show_descriptives", True):
        descriptives_table(r, groups, conf)

    main = max(rows_out, key=lambda q: abs(q["est"])) if comparison == "pairs" else rows_out[0]
    unit = {"cohens_d": " pooled SDs", "hedges_g": " pooled SDs"}.get(effect, "")
    if paired and unit:
        unit = " SDs"
    if np.isfinite(main["lo"]):
        excl = main["lo"] > 0 or main["hi"] < 0
        lead = (f"{ename} of {main['test']} minus {main['control']}: {fnum(main['est'])}{unit} "
                f"({cl} CI {fnum(main['lo'])} to {fnum(main['hi'])}; {main['ci_method']} bootstrap). ")
        lead += ("The interval excludes zero, so the data are not compatible with “no difference”"
                 if excl else "The interval includes zero, so the data are compatible with no difference as well "
                              "as with differences of the sizes inside the interval")
        lead += f" (permutation {p_text(main['p'])})." if np.isfinite(main["p"]) else "."
        if np.isfinite(main["p"]) and excl != (main["p"] < 0.05):
            lead += (" The interval and the permutation test do not point the same way, which happens with small "
                     "or irregular samples; treat the evidence as inconclusive.")
    else:
        lead = f"{ename} of {main['test']} minus {main['control']}: {fnum(main['est'])}{unit}; no interval available."
    if len(rows_out) > 1:
        lead += (f" {len(rows_out)} comparisons were made; the table lists every one"
                 + (" (the largest is described here)." if comparison == "pairs" else "."))
    r.summary(lead)

    if ctx.opt("show_plot", True):
        m = len(rows_out)
        fig, axes = new_figure(max(4.6, 1.15 * max(len(groups), m) + 2.2), 5.6, 2, 1,
                               gridspec_kw={"height_ratios": [1.25, 1]})
        ax = axes[0]
        strip_axis(ax, groups)
        for i, x in enumerate(groups.values()):
            c = float(np.median(x)) if effect == "median_diff" else float(np.mean(x))
            ax.hlines(c, i - 0.25, i + 0.25, color=DARK, lw=1.6, zorder=4)
        ax.set_ylabel(value_label(ctx))
        ax.set_title("Data and " + ("medians" if effect == "median_diff" else "means"))
        ax2 = axes[1]
        for i, res in enumerate(rows_out):
            color = COLORS[names.index(res["test"]) % len(COLORS)]
            d = res["dist"]
            if len(d) > 20 and np.ptp(d) > 0:
                try:
                    kde = stats.gaussian_kde(d)
                    lo_q, hi_q = np.percentile(d, [0.5, 99.5])
                    ys = np.linspace(lo_q, hi_q, 120)
                    dens = kde(ys)
                    ax2.fill_betweenx(ys, i, i + 0.38 * dens / dens.max(), color=color, alpha=0.35, lw=0, zorder=2)
                except Exception:
                    pass
            if np.isfinite(res["lo"]):
                ax2.vlines(i, res["lo"], res["hi"], color=DARK, lw=2, zorder=3)
            ax2.plot([i], [res["est"]], "o", color=DARK, ms=6, zorder=4)
        ax2.axhline(0, color="#888888", ls="--", lw=1)
        ax2.set_xticks(range(m))
        ax2.set_xticklabels([f"{q['test']}\n− {q['control']}" for q in rows_out],
                            rotation=0 if m <= 4 else 30, ha="center" if m <= 4 else "right")
        ax2.set_xlim(-0.6, m - 0.4 + 0.2)
        ax2.set_ylabel(ename)
        ax2.set_title(f"Effect size with {cl} CI and bootstrap distribution")
        r.plot("Estimation plot", fig)
    if not paired:
        r.graph("Create a column graph of these data", "column_scatter", layout_options(ctx))
    return r


# ===========================================================================
# 2. qPCR ΔΔCt
# ===========================================================================

HOUSEKEEPING = {"gapdh", "actb", "b-actin", "beta-actin", "β-actin", "bactin", "18s", "18s rrna", "rn18s", "b2m",
                "hprt", "hprt1", "rplp0", "36b4", "tbp", "ppia", "ubc", "hmbs", "ywhaz", "rpl13a", "pgk1", "tubb",
                "gusb", "sdha", "rpl19", "rps18", "ef1a", "eef1a1", "act1", "ubq10", "rp49", "rpl32"}

QPCR_LAYOUT = ("This analysis needs one row per well: a column with the Ct (Cq) value, a column naming the gene, "
               "a column naming the biological sample, and a column naming the group of that sample "
               "(for example Ct | Gene | Sample | Group).")


def _parse_names(text: str) -> list[str]:
    return [t.strip() for t in re.split(r"[,;\n\t]+", str(text or "")) if t.strip()]


def _parse_efficiencies(text: str, genes: list[str], default: float) -> dict[str, float]:
    eff = {g: default for g in genes}
    lower = {g.lower(): g for g in genes}
    for tok in _parse_names(text):
        m = re.match(r"^(.*?)\s*[=:]\s*([0-9.]+)\s*(%?)$", tok)
        if not m:
            raise AnalysisError(f"Could not read “{tok}” in the per-gene efficiencies. Write them as "
                                "GENE=1.95, separated by commas.")
        g, v = m.group(1).strip(), float(m.group(2))
        if m.group(3) or v > 10:            # a percentage: 100% = doubling
            v = 1 + v / 100
        if g.lower() not in lower:
            raise AnalysisError(f"The efficiency list names the gene “{g}”, which is not in the gene column. "
                                "Genes found: " + ", ".join(genes) + ".")
        if not 1.2 <= v <= 2.3:
            raise AnalysisError(f"The efficiency of {g} ({v:g}) is outside the plausible range. Give the "
                                "amplification factor per cycle: 2 means perfect doubling (100%), 1.9 means 90%.")
        eff[lower[g.lower()]] = v
    return eff


@analysis(
    id="qpcr_ddct", name="qPCR relative expression (ΔΔCt)", category="Compare two groups",
    description="Relative gene expression from Ct values by the ΔΔCt (Livak) method: normalize to reference "
                "genes, compare with a control group, report fold changes with confidence intervals.",
    keywords="qpcr rt-qpcr real-time pcr ct cq delta delta ct ddct livak pfaffl fold change relative expression "
             "housekeeping reference gene normalization 2^-ddct",
    options=[
        opt.variable("ct", "Ct (Cq) values", opt.CONTINUOUS, section="Data"),
        opt.variable("gene", "Gene", opt.ANY, section="Data"),
        opt.variable("sample", "Biological sample", opt.ANY, section="Data"),
        opt.variable("group", "Group", opt.ANY, section="Data"),
        opt.text("ref_genes", "Reference gene(s)", "", placeholder="e.g. GAPDH, ACTB"),
        opt.level("control", "Control (calibrator) group", sources=["group"]),
        opt.choice("test", "Statistical test on ΔCt",
                   [("auto", "Automatic (Welch t test for 2 groups, ANOVA + Dunnett for 3 or more)"),
                    ("welch", "Welch t test of each group against the control"),
                    ("anova", "One-way ANOVA with Dunnett's comparisons against the control"),
                    ("none", "No test")], default="auto"),
        opt.choice("replicates", "Technical replicates", [("mean", "Average the Ct values (mean)"),
                                                          ("median", "Median of the Ct values")],
                   default="mean", section="Options"),
        opt.number("efficiency", "Amplification efficiency (factor per cycle)", 2, min=1.2, max=2.3, step=0.01,
                   section="Options"),
        opt.text("gene_efficiencies", "Efficiency of individual genes (optional)", "",
                 placeholder="e.g. GAPDH=1.95, IL6=1.88", section="Options"),
        conf_opt(section="Options"),
        opt.alpha(section="Options"),
        opt.boolean("show_samples", "Table of every sample", True, section="Output"),
        opt.boolean("show_plot", "Fold-change plot", True, section="Output"),
    ])
def qpcr_ddct(ctx: Context) -> Results:
    try:
        ct_col, gene_col = ctx.var("ct"), ctx.var("gene")
        sample_col, group_col = ctx.var("sample"), ctx.var("group")
    except AnalysisError as exc:
        raise AnalysisError(f"{exc} {QPCR_LAYOUT}") from None
    if len({ct_col, gene_col, sample_col, group_col}) < 4:
        raise AnalysisError("Choose four different columns. " + QPCR_LAYOUT)
    conf, alpha = conf_level(ctx), float(ctx.opt("alpha", 0.05))
    cl = pct(conf)
    d = pd.DataFrame({"ct": ctx.numeric(ct_col).to_numpy(), "gene": _text_labels(ctx.column(gene_col)),
                      "sample": _text_labels(ctx.column(sample_col)),
                      "group": _text_labels(ctx.column(group_col))})
    gene_order = _level_order(ctx.column(gene_col), d["gene"].to_numpy()) \
        if isinstance(ctx.column(gene_col).dtype, pd.CategoricalDtype) else None
    group_levels = _level_order(ctx.column(group_col), d["group"].to_numpy())
    n_all = len(d)
    d = d.dropna().reset_index(drop=True)
    r = Results()
    if len(d) == 0:
        raise AnalysisError("No complete rows were found. " + QPCR_LAYOUT)
    if n_all - len(d):
        r.warn(f"{_plural(n_all - len(d), 'row')} with a missing Ct value, gene, sample or group "
               f"{'was' if n_all - len(d) == 1 else 'were'} ignored. Wells without amplification "
               "(“undetermined”) cannot be used by the ΔΔCt method.")
    if (d["ct"] <= 0).any() or (d["ct"] > 60).any():
        raise AnalysisError("Some Ct values are not between 0 and 60. Choose the column of raw Ct (Cq) values, "
                            "not quantities or fold changes.")
    genes = gene_order or list(dict.fromkeys(d["gene"]))
    genes = [g for g in genes if (d["gene"] == g).any()]
    if len(genes) < 2:
        raise AnalysisError("The gene column contains only one gene. At least one reference gene and one gene "
                            "of interest are needed. " + QPCR_LAYOUT)
    if len(genes) > 200:
        raise AnalysisError(f"The gene column has {len(genes)} different values. Did you pick the right column? "
                            + QPCR_LAYOUT)

    # ---- reference genes
    lower = {g.lower(): g for g in genes}
    wanted = _parse_names(ctx.opt("ref_genes", ""))
    if wanted:
        missing = [w for w in wanted if w.lower() not in lower]
        if missing:
            raise AnalysisError("Reference gene not found in the gene column: " + ", ".join(f"“{m}”" for m in missing)
                                + ". Genes found: " + ", ".join(genes) + ".")
        refs = list(dict.fromkeys(lower[w.lower()] for w in wanted))
    else:
        refs = [g for g in genes if g.lower() in HOUSEKEEPING]
        if not refs:
            raise AnalysisError("Type the name of the reference (housekeeping) gene under “Reference gene(s)”. "
                                "Genes found: " + ", ".join(genes) + ".")
        r.warn("No reference gene was named, so the common housekeeping gene"
               + (f" {refs[0]} was" if len(refs) == 1 else "s " + ", ".join(refs) + " were")
               + " used. Type the reference gene(s) to change this.")
    targets = [g for g in genes if g not in refs]
    if not targets:
        raise AnalysisError("Every gene is listed as a reference gene, so there is no gene of interest left.")

    # ---- one group per sample
    per_sample = d.groupby("sample")["group"].nunique()
    if (per_sample > 1).any():
        bad = list(per_sample[per_sample > 1].index[:3])
        raise AnalysisError("A biological sample must belong to one group, but "
                            + ", ".join(f"“{b}”" for b in bad) + (" appear" if len(bad) > 1 else " appears")
                            + " in several groups. If the same animal or culture was measured under several "
                              "conditions, give each condition its own sample name (for example “M1 treated”).")
    sample_group = d.drop_duplicates("sample").set_index("sample")["group"]
    groups = [g for g in group_levels if (sample_group == g).any()]
    control = str(ctx.opt("control", "") or "")
    if control and control not in groups:
        raise AnalysisError(f"The control group “{control}” was not found. Groups found: " + ", ".join(groups) + ".")
    control = control or groups[0]

    # ---- efficiency-corrected Ct, technical replicates averaged per sample × gene
    e_default = float(ctx.opt("efficiency", 2))
    eff = _parse_efficiencies(ctx.opt("gene_efficiencies", ""), genes, e_default)
    pfaffl = any(abs(v - 2) > 1e-9 for v in eff.values())
    how = ctx.opt("replicates", "mean")
    cell = d.groupby(["sample", "gene"], sort=False)["ct"]
    avg = (cell.median() if how == "median" else cell.mean()).unstack("gene")
    n_tech = cell.size()
    sd_tech = cell.std(ddof=1)
    noisy = int((sd_tech > 0.5).sum())
    if noisy:
        r.warn(f"In {_plural(noisy, 'sample–gene combination')} the technical replicates differ by more than "
               "0.5 cycles (SD). Check those wells for pipetting errors before trusting the result.")
    adj = avg.copy()
    for g in adj.columns:
        adj[g] = avg[g] * math.log2(eff[g])
    samples = [s for s in dict.fromkeys(d["sample"]) if s in adj.index]
    no_ref = [s for s in samples if adj.loc[s, refs].isna().any()]
    if no_ref:
        r.warn(f"{_plural(len(no_ref), 'sample')} without a Ct value for "
               + ("the reference gene" if len(refs) == 1 else "every reference gene")
               + f" {'was' if len(no_ref) == 1 else 'were'} left out: " + ", ".join(no_ref[:8])
               + ("…" if len(no_ref) > 8 else "") + ".")
        samples = [s for s in samples if s not in no_ref]
    if not samples:
        raise AnalysisError("No sample has Ct values for the reference gene(s) " + ", ".join(refs) + ".")
    ref_ct = adj.loc[samples, refs].mean(axis=1)
    raw_ref = avg.loc[samples, refs].mean(axis=1)
    dct = adj.loc[samples, targets].sub(ref_ct, axis=0)             # ΔCt = target − reference
    grp = sample_group.loc[samples]
    if not (grp == control).any():
        raise AnalysisError(f"The control group “{control}” has no usable sample.")
    groups = [g for g in groups if (grp == g).any()]

    test = ctx.opt("test", "auto")
    if test == "auto":
        test = "welch" if len(groups) <= 2 else "anova"
    others = [g for g in groups if g != control]

    st = r.table("Relative expression by group (ΔΔCt method)",
                 [("gene", "Gene", "text"), ("group", "Group", "text"), ("n", "n (samples)", "int"),
                  ("dct", "Mean ΔCt", "num"), ("sd", "SD of ΔCt", "num"), ("ddct", "ΔΔCt", "num"),
                  ("fc", "Fold change", "num"), ("lo", f"{cl} CI lower", "num"), ("hi", f"{cl} CI upper", "num"),
                  ("log2fc", "log₂ fold change", "num")]
                 + ([("p", "P value", "p"), ("stars", "P value summary", "text")] if test != "none" else []))
    at = None
    if test == "anova" and len(groups) > 2:
        at = r.table("One-way ANOVA of ΔCt", [("gene", "Gene", "text"), ("f", "F", "num"), ("dfn", "DFn", "int"),
                                               ("dfd", "DFd", "int"), ("p", "P value", "p"),
                                               ("stars", "P value summary", "text")])
    summary_bits, plot_data, untested = [], {}, False
    for gi, gene in enumerate(targets):
        x = {g: dct.loc[grp.index[grp == g], gene].dropna().to_numpy(float) for g in groups}
        xc = x[control]
        if len(xc) == 0:
            st.add_row(gene=gene, group=control, n=0)
            untested = True
            continue
        mc = float(xc.mean())
        plot_data[gene] = {g: 2.0 ** -(v - mc) for g, v in x.items()}
        sdc = float(xc.std(ddof=1)) if len(xc) > 1 else math.nan
        half = stats.t.ppf(0.5 + conf / 2, len(xc) - 1) * sdc / math.sqrt(len(xc)) if len(xc) > 1 else math.nan
        st.add_row(gene=gene, group=f"{control} (control)", n=len(xc), dct=mc, sd=sdc, ddct=0.0, fc=1.0,
                   lo=2.0 ** -half, hi=2.0 ** half, log2fc=0.0)
        dunnett = None
        usable = [g for g in others if len(x[g]) >= 1]
        if test == "anova":
            ok = [g for g in groups if len(x[g]) >= 1]
            n_tot = sum(len(x[g]) for g in ok)
            if len(xc) >= 2 and usable and n_tot - len(ok) >= 1 and \
                    sum(float(((x[g] - x[g].mean()) ** 2).sum()) for g in ok) > 0:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    try:
                        dunnett = stats.dunnett(*[x[g] for g in usable], control=xc,
                                                random_state=np.random.default_rng(20010 + gi))
                        dci = dunnett.confidence_interval(confidence_level=conf)
                    except Exception:
                        dunnett = None
                    if at is not None and len(ok) > 2:
                        f, pf = stats.f_oneway(*[x[g] for g in ok])
                        at.add_row(gene=gene, f=float(f), dfn=len(ok) - 1, dfd=n_tot - len(ok), p=float(pf),
                                   stars=stars(float(pf)))
        for g in others:
            xg = x[g]
            if len(xg) == 0:
                continue
            ddct = float(xg.mean() - mc)
            row = dict(gene=gene, group=g, n=len(xg), dct=float(xg.mean()),
                       sd=float(xg.std(ddof=1)) if len(xg) > 1 else math.nan, ddct=ddct, fc=2.0 ** -ddct,
                       log2fc=-ddct)
            lo = hi = p = math.nan
            if dunnett is not None:
                j = usable.index(g)
                p = float(np.atleast_1d(dunnett.pvalue)[j])
                lo, hi = float(np.atleast_1d(dci.low)[j]), float(np.atleast_1d(dci.high)[j])
            elif test != "anova" and len(xg) >= 2 and len(xc) >= 2 and (xg.std() > 0 or xc.std() > 0):
                res = stats.ttest_ind(xg, xc, equal_var=False)
                ci = res.confidence_interval(conf)
                lo, hi, p = float(ci.low), float(ci.high), float(res.pvalue)
            else:
                untested = True
            row.update(lo=2.0 ** -hi, hi=2.0 ** -lo)
            if test != "none":
                row.update(p=p, stars=stars(p) if np.isfinite(p) else "")
            st.add_row(**row)
            summary_bits.append((gene, g, 2.0 ** -ddct, 2.0 ** -hi, 2.0 ** -lo, p))

    ref_txt = refs[0] if len(refs) == 1 else "the mean Ct of " + ", ".join(refs)
    st.note(f"ΔCt = Ct(gene) − Ct(reference), with {ref_txt} as reference; ΔΔCt = mean ΔCt of the group − mean "
            f"ΔCt of {control}; fold change = "
            + ("2^(−ΔΔCt) (Livak & Schmittgen 2001), assuming 100% amplification efficiency."
               if not pfaffl else
               "2^(−ΔΔCt) after multiplying every Ct by log₂(efficiency of its gene), which is the "
               "efficiency-corrected model of Pfaffl (2001)."))
    st.note("n counts biological samples; "
            + ("technical replicates" if int(n_tech.max()) > 1 else "wells")
            + f" were combined first ({how} Ct per sample and gene).")
    st.note(f"All statistics are computed on ΔCt, which is a log₂ scale (Schmittgen & Livak 2008); the {cl} CI is "
            "the interval of ΔΔCt back-transformed to a fold change, so it is asymmetric around the estimate. "
            f"For the control group the interval shows the uncertainty of its own mean (t interval).")
    if test == "welch":
        st.note("P value and CI: Welch's unequal-variances t test on ΔCt, each group against the control"
                + ("; not adjusted for the number of groups or genes." if len(others) > 1 or len(targets) > 1
                   else "."))
    elif test == "anova":
        st.note("P value and CI: Dunnett's many-to-one comparisons against the control after one-way ANOVA on "
                "ΔCt (pooled within-group variance; adjusted for the number of groups, not for the number of genes).")
    else:
        st.note("No test requested; the CI is that of Welch's unequal-variances comparison with the control on ΔCt.")
    if untested:
        r.warn("Some comparisons have fewer than two biological samples in a group (or no variation), so no "
               "confidence interval or P value can be given for them. Technical replicates do not count as samples.")
    n_per = [int((grp == g).sum()) for g in groups]
    if min(n_per) < 3:
        r.warn("At least one group has fewer than 3 biological samples. Fold changes are shown, but tests and "
               "intervals based on so few samples are fragile.")

    if ctx.opt("show_samples", True):
        t = r.table("Every sample", [("sample", "Sample", "text"), ("group", "Group", "text"),
                                     ("gene", "Gene", "text"), ("ct", "Ct (gene)", "num"),
                                     ("ref", "Ct (reference)", "num"), ("dct", "ΔCt", "num"),
                                     ("ddct", "ΔΔCt", "num"), ("fc", "Fold change", "num")])
        for gene in targets:
            mc = dct.loc[grp.index[grp == control], gene].mean()
            for g in groups:
                for s in grp.index[grp == g]:
                    v = dct.loc[s, gene]
                    if np.isfinite(v):
                        t.add_row(sample=s, group=g, gene=gene, ct=float(avg.loc[s, gene]), ref=float(raw_ref[s]),
                                  dct=float(v), ddct=float(v - mc),
                                  fc=float(2.0 ** -(v - mc)) if np.isfinite(mc) else math.nan)
        t.note(f"Ct values are the {how} of the technical replicates. ΔΔCt and fold change of a sample are "
               f"relative to the mean ΔCt of the {control} group.")
        if pfaffl:
            t.note("ΔCt is computed from efficiency-corrected Ct values (Ct × log₂ efficiency).")

    if summary_bits:
        parts = []
        for gene, g, fc, lo, hi, p in summary_bits[:6]:
            txt = f"{gene} in {g}: {fnum(fc, 3)}-fold"
            if np.isfinite(lo):
                txt += f" ({cl} CI {fnum(lo, 3)} to {fnum(hi, 3)}"
                txt += f"; {p_text(p)})" if test != "none" and np.isfinite(p) else ")"
            parts.append(txt)
        sig = [b for b in summary_bits if np.isfinite(b[5]) and b[5] < alpha]
        lead = f"Expression relative to {control}, normalized to {' and '.join(refs)}: " + "; ".join(parts)
        if len(summary_bits) > 6:
            lead += f"; and {len(summary_bits) - 6} more in the table"
        lead += ". A fold change above 1 means higher expression than in the control, below 1 lower."
        if test != "none":
            lead += (f" {len(sig)} of {len(summary_bits)} comparisons "
                     f"{'is' if len(sig) == 1 else 'are'} statistically significant at α = {alpha:g}.")
        r.summary(lead)
    else:
        r.summary(f"Only the control group {control} has data, so no fold change could be computed.")

    if ctx.opt("show_plot", True) and plot_data:
        show = list(plot_data)[:12]
        ncol = min(4, len(show))
        nrow = math.ceil(len(show) / ncol)
        fig, axes = new_figure(max(3.4, 2.6 * ncol), 3.3 * nrow, nrow, ncol, squeeze=False)
        for ax in axes.ravel()[len(show):]:
            ax.set_visible(False)
        for ax, gene in zip(axes.ravel(), show):
            fc = {g: v for g, v in plot_data[gene].items() if len(v)}
            strip_axis(ax, {g: np.log2(v) for g, v in fc.items()})
            for i, v in enumerate(fc.values()):
                ax.hlines(np.log2(v).mean(), i - 0.25, i + 0.25, color=DARK, lw=1.6, zorder=4)
            ax.axhline(0, color="#888888", ls="--", lw=1)
            lo_t, hi_t = ax.get_ylim()
            ticks = np.arange(math.floor(min(lo_t, -1)), math.ceil(max(hi_t, 1)) + 1)
            if len(ticks) > 9:
                ticks = ticks[::int(math.ceil(len(ticks) / 8))]
            ax.set_yticks(ticks)
            ax.set_yticklabels([f"{2.0 ** k:g}" for k in ticks])
            ax.set_title(gene)
            ax.set_ylabel("Fold change (log₂ scale)")
        r.plot("Fold change of every sample (line = geometric mean)", fig)
    return r


# ===========================================================================
# 3. Adjust P values
# ===========================================================================

P_METHODS = [("fdr_bh", "Benjamini–Hochberg (false discovery rate)"),
             ("fdr_by", "Benjamini–Yekutieli (FDR under any dependence)"),
             ("qvalue", "Storey q-value (FDR with estimated π₀)"),
             ("holm", "Holm (family-wise error rate)"),
             ("hochberg", "Hochberg (family-wise error rate)"),
             ("bonferroni", "Bonferroni (family-wise error rate)")]
P_LABEL = {"fdr_bh": "Benjamini–Hochberg", "fdr_by": "Benjamini–Yekutieli", "qvalue": "Storey q-value",
           "holm": "Holm", "hochberg": "Hochberg", "bonferroni": "Bonferroni"}


def storey_pi0(p: np.ndarray) -> float:
    """Proportion of true null hypotheses, Storey's estimator with λ chosen by
    the bootstrap criterion of Storey, Taylor & Siegmund (2004) — the
    ``pi0.method = "bootstrap"`` of the Bioconductor *qvalue* package."""
    p = np.asarray(p, float)
    m = len(p)
    lam = np.round(np.arange(0.05, 0.951, 0.05), 2)
    if m == 0 or p.max() < lam.max():
        return math.nan
    w = np.array([(p >= l).sum() for l in lam], float)
    pi0s = w / (m * (1 - lam))
    min_pi0 = np.quantile(pi0s, 0.1)
    mse = w / (m ** 2 * (1 - lam) ** 2) * (1 - w / m) + (pi0s - min_pi0) ** 2
    pi0 = float(min(pi0s[np.isclose(mse, mse.min(), rtol=1e-12, atol=0)].min(), 1.0))
    return pi0 if pi0 > 0 else math.nan


def adjust_pvalues(p: np.ndarray, method: str) -> tuple[np.ndarray, float]:
    """Adjusted P values (or q-values) in the original order, and π₀ (NaN unless ``qvalue``)."""
    p = np.asarray(p, float)
    m = len(p)
    order = np.argsort(p, kind="stable")
    ps = p[order]
    i = np.arange(1, m + 1)
    pi0 = math.nan
    if method == "bonferroni":
        adj = np.minimum(1.0, ps * m)
    elif method == "holm":
        adj = np.minimum(1.0, np.maximum.accumulate((m - i + 1) * ps))
    elif method == "hochberg":
        adj = np.minimum(1.0, np.minimum.accumulate(((m - i + 1) * ps)[::-1])[::-1])
    elif method in ("fdr_bh", "fdr_by", "qvalue"):
        c = float(np.sum(1.0 / i)) if method == "fdr_by" else 1.0
        adj = np.minimum(1.0, np.minimum.accumulate((c * m * ps / i)[::-1])[::-1])
        if method == "qvalue":
            pi0 = storey_pi0(p)
            adj = adj * (pi0 if np.isfinite(pi0) else 1.0)
    else:
        raise AnalysisError(f"Unknown adjustment method “{method}”.")
    out = np.empty(m)
    out[order] = adj
    return out, pi0


@analysis(
    id="p_adjust", name="Adjust P values (multiple testing)", category="Describe & explore",
    description="Correct a list of P values for multiple comparisons: Bonferroni, Holm, Hochberg, "
                "Benjamini–Hochberg FDR, Benjamini–Yekutieli, or Storey q-values.",
    keywords="multiple testing multiple comparisons correction fdr false discovery rate benjamini hochberg "
             "bonferroni holm hochberg yekutieli q-value qvalue storey adjusted p padj",
    options=[
        opt.variable("p", "P values", opt.CONTINUOUS),
        opt.variable("label", "Labels (optional)", opt.ANY, required=False),
        opt.choice("method", "Method", P_METHODS, default="fdr_bh"),
        opt.number("alpha", "FDR / significance level", 0.05, min=0.0001, max=0.5, step=0.01),
        opt.boolean("sort", "Sort the table by P value", True, section="Output"),
        opt.boolean("show_plot", "Histogram of the P values", True, section="Output"),
    ])
def p_adjust(ctx: Context) -> Results:
    col = ctx.var("p")
    raw = ctx.numeric(col).to_numpy(float)
    keep = np.isfinite(raw)
    if not keep.any():
        raise AnalysisError(f"The column “{col}” contains no numbers.")
    bad = np.where(keep & ((raw < 0) | (raw > 1)))[0]
    if len(bad):
        raise AnalysisError(f"P values must lie between 0 and 1, but row {bad[0] + 1} of “{col}” contains "
                            f"{raw[bad[0]]:g}" + (f" (and {len(bad) - 1} more rows are out of range)" if len(bad) > 1
                                                  else "")
                            + ". Did you choose the right column, or are these −log₁₀ P values or percentages?")
    rows = np.where(keep)[0]
    p = raw[rows]
    m = len(p)
    method = ctx.opt("method", "fdr_bh")
    alpha = float(ctx.opt("alpha", 0.05))
    adj, pi0 = adjust_pvalues(p, method)
    r = Results()
    if (~keep).sum():
        r.warn(f"{_plural(int((~keep).sum()), 'empty row')} in “{col}” "
               f"{'was' if (~keep).sum() == 1 else 'were'} ignored; the correction is for {m} P values. "
               "If tests are missing because they were filtered out after looking at the results, the "
               "correction is too lenient.")
    if method == "qvalue" and not np.isfinite(pi0):
        r.warn("The proportion of true null hypotheses (π₀) could not be estimated from these P values "
               "(none of them is large enough), so π₀ = 1 was used: the q-values equal Benjamini–Hochberg "
               "adjusted P values.")
        pi0_used = 1.0
    else:
        pi0_used = pi0
    if method == "qvalue" and m < 100:
        r.warn(f"q-values estimate the fraction of true nulls from the shape of the P value distribution, which "
               f"needs many tests; with only {m} the estimate is unreliable. Benjamini–Hochberg is safer here.")
    sig = adj <= alpha
    k = int(sig.sum())
    is_fdr = method in ("fdr_bh", "fdr_by", "qvalue")
    adj_label = "q-value" if method == "qvalue" else "Adjusted P value"
    label_col = ctx.var("label", required=False)
    labels = _row_labels(ctx, "label", rows) if label_col else [f"Row {i + 1}" for i in rows]
    ranks = stats.rankdata(p, method="ordinal").astype(int)

    s = r.table("Summary", [("item", "", "text"), ("value", "Value", "text")])
    s.add_row(item="Number of P values (tests)", value=str(m))
    s.add_row(item="Method", value=P_LABEL[method])
    s.add_row(item="False discovery rate (Q)" if is_fdr else "Family-wise significance level (α)",
              value=f"{alpha:g}")
    s.add_row(item="Discoveries" if is_fdr else "Significant after correction", value=str(k))
    s.add_row(item=f"Raw P values below {alpha:g} (no correction)", value=str(int((p < alpha).sum())))
    if k:
        s.add_row(item="Largest raw P value still called " + ("a discovery" if is_fdr else "significant"),
                  value=f"{p[sig].max():.4g}")
    if method == "qvalue":
        s.add_row(item="Estimated proportion of true nulls (π₀)", value=f"{pi0_used:.4g}")
    s.note({
        "bonferroni": "Bonferroni: adjusted P = min(1, m·P). Controls the family-wise error rate (the chance of "
                      "even one false positive) under any dependence between the tests.",
        "holm": "Holm (1979) step-down procedure. Controls the family-wise error rate under any dependence and "
                "is never less powerful than Bonferroni.",
        "hochberg": "Hochberg (1988) step-up procedure. Controls the family-wise error rate when the tests are "
                    "independent or positively dependent; slightly more powerful than Holm.",
        "fdr_bh": "Benjamini & Hochberg (1995) step-up procedure. Controls the false discovery rate (the expected "
                  "fraction of false positives among the discoveries) for independent or positively dependent tests.",
        "fdr_by": "Benjamini & Yekutieli (2001). Controls the false discovery rate under any kind of dependence; "
                  "more conservative than Benjamini–Hochberg.",
        "qvalue": "Storey q-values: Benjamini–Hochberg adjusted P values multiplied by π₀, the estimated "
                  "proportion of true null hypotheses (Storey 2002; λ chosen by the bootstrap criterion of "
                  "Storey, Taylor & Siegmund 2004, as pi0.method = \"bootstrap\" in the R package qvalue).",
    }[method])
    s.note(f"A test is called {'a discovery' if is_fdr else 'significant'} when its "
           f"{'q-value' if method == 'qvalue' else 'adjusted P value'} is ≤ {alpha:g}.")

    order = np.argsort(p, kind="stable") if ctx.opt("sort", True) else np.arange(m)
    limit = 5000
    t = r.table("Adjusted P values", [("label", "Label" if label_col else "Row", "text"), ("rank", "Rank", "int"),
                                      ("p", "P value", "p"), ("adj", adj_label, "p"),
                                      ("sig", "Discovery?" if is_fdr else "Significant?", "text")])
    for i in order[:limit]:
        t.add_row(label=labels[i], rank=int(ranks[i]), p=float(p[i]), adj=float(adj[i]),
                  sig="Yes" if sig[i] else "No")
    t.note("Rank 1 is the smallest P value. "
           + ("Storey q-values" if method == "qvalue" else f"{P_LABEL[method]} adjusted P values")
           + f" for a family of {m} tests.")
    if m > limit:
        t.note(f"Only the first {limit:,} of {m:,} rows are shown"
               + (" (those with the smallest P values)." if ctx.opt("sort", True) else "."))

    kind = (f"at a false discovery rate of {100 * alpha:g}%" if is_fdr
            else f"at a family-wise significance level of {alpha:g}")
    lead = (f"{k} of {m} tests {'is a discovery' if k == 1 and is_fdr else 'are discoveries' if is_fdr else 'is significant' if k == 1 else 'are significant'} "
            f"{kind} ({P_LABEL[method]}).")
    if is_fdr and k:
        lead += (f" About {100 * alpha:g}% of these discoveries (roughly {fnum(alpha * k, 2)}) are expected to be "
                 "false positives.")
    elif not is_fdr and k:
        lead += f" The chance that even one of them is a false positive is at most {100 * alpha:g}%."
    lead += f" Without correction, {int((p < alpha).sum())} raw P values are below {alpha:g}."
    r.summary(lead)

    if ctx.opt("show_plot", True) and m >= 10:
        fig, ax = new_figure(5.2, 3.4)
        ax.hist(p, bins=np.linspace(0, 1, 21), color=COLORS[0], alpha=0.85, edgecolor="white")
        base = m / 20 * (pi0_used if method == "qvalue" else 1.0)
        ax.axhline(base, color="#888888", ls="--", lw=1,
                   label="expected if " + ("a fraction π₀ of nulls is true" if method == "qvalue"
                                           else "every null hypothesis is true"))
        ax.set_xlabel("P value")
        ax.set_ylabel("Number of tests")
        ax.set_xlim(0, 1)
        ax.legend(fontsize=8.5)
        r.plot("Distribution of the P values", fig)
    return r


# ===========================================================================
# 4. Overlap / enrichment
# ===========================================================================

def _id_set(ctx: Context, name: str) -> set[str]:
    return {v for v in _text_labels(ctx.column(name)) if v is not None}


@analysis(
    id="enrichment", name="Overlap / enrichment test (hypergeometric)", category="Categorical data",
    description="Is the overlap between two lists (for example two gene sets) larger than expected by chance? "
                "Hypergeometric test, fold enrichment, odds ratio and Jaccard index.",
    keywords="hypergeometric enrichment overlap venn gene set gene list over-representation ora fisher exact "
             "jaccard intersection depletion representation factor",
    options=[
        opt.choice("input", "Data are", [("numbers", "Four numbers typed here"),
                                         ("columns", "Two columns of identifiers")], default="numbers",
                   section="Data"),
        opt.variable("set_a", "List A", opt.ANY, section="Data", visible={"input": "columns"}),
        opt.variable("set_b", "List B", opt.ANY, section="Data", visible={"input": "columns"}),
        opt.integer("size_a", "Size of list A", None, min=0, section="Data", visible={"input": "numbers"}),
        opt.integer("size_b", "Size of list B", None, min=0, section="Data", visible={"input": "numbers"}),
        opt.integer("overlap", "Overlap (in both lists)", None, min=0, section="Data",
                    visible={"input": "numbers"}),
        opt.integer("population", "Population (background) size", None, min=1, section="Data",
                    placeholder="required for typed numbers"),
        conf_opt(section="Options"),
        opt.alpha(section="Options"),
        opt.boolean("show_members", "List the shared identifiers", True, section="Output",
                    visible={"input": "columns"}),
        opt.boolean("show_plot", "Plot of the overlap expected by chance", True, section="Output"),
    ])
def enrichment(ctx: Context) -> Results:
    r = Results()
    conf, alpha = conf_level(ctx), float(ctx.opt("alpha", 0.05))
    cl = pct(conf)
    mode = ctx.opt("input", "numbers")
    pop = ctx.options.get("population")
    shared: list[str] = []
    name_a, name_b = "list A", "list B"
    if mode == "columns":
        ca, cb = ctx.var("set_a"), ctx.var("set_b")
        if ca == cb:
            raise AnalysisError("Choose two different columns for list A and list B.")
        sa, sb = _id_set(ctx, ca), _id_set(ctx, cb)
        if not sa or not sb:
            raise AnalysisError(f"The column “{ca if not sa else cb}” is empty.")
        name_a, name_b = ca, cb
        a, b = len(sa), len(sb)
        shared = sorted(sa & sb)
        k = len(shared)
        union = len(sa | sb)
        for nm, col, n_set in ((ca, ca, a), (cb, cb, b)):
            n_rows = int(pd.notna(ctx.column(col)).sum())
            if n_rows > n_set:
                r.warn(f"“{nm}” contains {n_rows - n_set} repeated identifier(s); each identifier is counted once.")
        if pop is None:
            N = union
            r.warn(f"No population size was given, so the {N} identifiers that occur in either list were used as "
                   "the background. That is almost never the right background and makes the overlap look small: "
                   "enter the number of items that could have ended up in the lists (for example all genes "
                   "detected in the experiment).")
        else:
            N = int(pop)
            if N < union:
                raise AnalysisError(f"The population size ({N}) is smaller than the number of different "
                                    f"identifiers in the two lists together ({union}). The population must "
                                    "contain every item of both lists.")
    else:
        vals = {n: ctx.options.get(n) for n in ("size_a", "size_b", "overlap")}
        missing = [lab for n, lab in (("size_a", "size of list A"), ("size_b", "size of list B"),
                                      ("overlap", "overlap")) if vals[n] is None]
        if pop is None:
            missing.append("population size")
        if missing:
            raise AnalysisError("Please enter the " + ", ".join(missing) + ". Four numbers are needed: the "
                                "population (background) size, the sizes of the two lists, and how many items "
                                "are in both.")
        a, b, k, N = int(vals["size_a"]), int(vals["size_b"]), int(vals["overlap"]), int(pop)
        if k > min(a, b):
            raise AnalysisError(f"The overlap ({k}) cannot be larger than the smaller list ({min(a, b)}).")
        if a > N or b > N:
            raise AnalysisError(f"A list cannot be larger than the population ({N}).")
        if a + b - k > N:
            raise AnalysisError(f"The two lists together contain {a + b - k} different items, more than the "
                                f"population size ({N}). Check the four numbers.")
    if a == 0 or b == 0:
        raise AnalysisError("Both lists must contain at least one item.")

    table = np.array([[k, a - k], [b - k, N - a - b + k]], dtype=int)
    expected = a * b / N
    fold = k / expected if expected > 0 else math.nan
    p_enr = float(stats.hypergeom.sf(k - 1, N, a, b))
    p_dep = float(stats.hypergeom.cdf(k, N, a, b))
    p_two = float(stats.fisher_exact(table, alternative="two-sided")[1])
    or_hat = or_lo = or_hi = math.nan
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            o = stats.contingency.odds_ratio(table, kind="conditional")
            ci = o.confidence_interval(confidence_level=conf)
            or_hat, or_lo, or_hi = float(o.statistic), float(ci.low), float(ci.high)
    except Exception:
        pass
    union_n = a + b - k
    jaccard = k / union_n if union_n else math.nan

    t = r.table("Overlap", [("item", "", "text"), ("value", "Value", "num")])
    t.add_row(item="Population (background) size", value=N)
    t.add_row(item=f"Size of {name_a}", value=a)
    t.add_row(item=f"Size of {name_b}", value=b)
    t.add_row(item="Observed overlap", value=k)
    t.add_row(item="Overlap expected by chance", value=expected)
    t.add_row(item="Fold enrichment (observed / expected)", value=fold)
    t.add_row(item="Jaccard index (overlap / union)", value=jaccard)
    t.add_row(item="Overlap as a fraction of the smaller list", value=k / min(a, b))
    t.note("Expected overlap = size A × size B / population. Fold enrichment is also called the "
           "representation factor.")

    tt = r.table("Tests", [("test", "Test", "text"), ("p", "P value", "p"), ("stars", "P value summary", "text"),
                           ("sig", f"Significant (α = {alpha:g})?", "text")])
    for name, p in (("Enrichment: overlap this large or larger (one-sided hypergeometric)", p_enr),
                    ("Depletion: overlap this small or smaller (one-sided hypergeometric)", p_dep),
                    ("Either direction (two-sided Fisher's exact test)", p_two)):
        tt.add_row(test=name, p=p, stars=stars(p), sig="Yes" if p < alpha else "No")
    tt.note(f"Hypergeometric distribution: drawing {b} items without replacement from a population of {N} of "
            f"which {a} are in list A. Enrichment P = P(X ≥ {k}); depletion P = P(X ≤ {k}). The one-sided "
            "enrichment test is identical to a one-sided Fisher's exact test.")
    tt.note("The P values assume that every item of the population was equally likely to be in each list. "
            "They depend directly on the population size.")

    ot = r.table("Odds ratio", [("or_", "Odds ratio", "num"), ("lo", f"{cl} CI lower", "num"),
                                ("hi", f"{cl} CI upper", "num")])
    ot.add_row(or_=or_hat, lo=or_lo, hi=or_hi)
    ot.note("Conditional maximum-likelihood estimate with an exact interval (the estimate reported with Fisher's "
            "exact test, as fisher.test in R). An empty cell means infinite. Sample odds ratio (cross-product): "
            + (fnum(table[0, 0] * table[1, 1] / (table[0, 1] * table[1, 0])) if table[0, 1] * table[1, 0] > 0
               else "infinite or undefined") + ".")
    ct = r.table("2 × 2 table", [("row", "", "text"), ("in_b", f"In {name_b}", "int"),
                                 ("out_b", f"Not in {name_b}", "int")])
    ct.add_row(row=f"In {name_a}", in_b=int(table[0, 0]), out_b=int(table[0, 1]))
    ct.add_row(row=f"Not in {name_a}", in_b=int(table[1, 0]), out_b=int(table[1, 1]))
    if mode == "columns" and ctx.opt("show_members", True) and shared:
        mt = r.table("Shared identifiers", [("id", "Identifier", "text")])
        for s_ in shared[:500]:
            mt.add_row(id=s_)
        if len(shared) > 500:
            mt.note(f"The first 500 of {len(shared)} are shown.")
        mt.note("Identifiers are compared as exact text after removing surrounding spaces; “Tp53” and “TP53” "
                "are different.")

    if p_enr < alpha:
        lead = (f"The overlap of {k} is {fnum(fold, 3)} times the {fnum(expected, 3)} expected by chance: the two "
                f"lists share significantly more items than expected ({p_text(p_enr)}; one-sided hypergeometric test, "
                f"population of {N:,}).")
    elif p_dep < alpha:
        lead = (f"The overlap of {k} is smaller than the {fnum(expected, 3)} expected by chance "
                f"({fnum(fold, 3)}-fold): the two lists share significantly fewer items than expected "
                f"({p_text(p_dep)}; one-sided hypergeometric test, population of {N:,}).")
    else:
        lead = (f"The overlap of {k} is close to the {fnum(expected, 3)} expected by chance ({fnum(fold, 3)}-fold; "
                f"enrichment {p_text(p_enr)}, one-sided hypergeometric test, population of {N:,}); the data give "
                "no convincing evidence that the lists are related.")
    r.summary(lead + f" Jaccard index {fnum(jaccard, 3)}.")

    if ctx.opt("show_plot", True):
        sd = float(stats.hypergeom.std(N, a, b))
        lo_x = max(0, a + b - N, int(min(k, expected - 5 * sd) - 1))
        hi_x = min(a, b, int(max(k, expected + 5 * sd) + 2))
        xs = np.arange(lo_x, hi_x + 1)
        if len(xs) > 4000:
            xs = np.unique(np.linspace(lo_x, hi_x, 4000).astype(int))
        fig, ax = new_figure(5.4, 3.4)
        pm = stats.hypergeom.pmf(xs, N, a, b)
        if len(xs) <= 60:
            ax.bar(xs, pm, color=COLORS[0], alpha=0.8, width=0.85)
        else:
            ax.fill_between(xs, pm, color=COLORS[0], alpha=0.6, lw=0)
        ax.axvline(k, color=COLORS[1], lw=2, label=f"observed overlap = {k}")
        ax.set_xlabel("Overlap expected by chance")
        ax.set_ylabel("Probability")
        ax.legend(fontsize=8.5)
        r.plot("Observed overlap against the chance distribution", fig)
    return r


# ===========================================================================
# 5. Trend tests
# ===========================================================================

def jt_statistic(groups: list[np.ndarray]) -> float:
    """Jonckheere–Terpstra J: over all pairs of groups i < j, the number of
    (x in i, y in j) pairs with x < y, ties counting ½."""
    j = 0.0
    for a in range(len(groups) - 1):
        for b in range(a + 1, len(groups)):
            d = groups[b][None, :] - groups[a][:, None]
            j += float((d > 0).sum() + 0.5 * (d == 0).sum())
    return j


def jt_moments(groups: list[np.ndarray]) -> tuple[float, float]:
    """Null mean and tie-corrected variance of J (Hollander & Wolfe)."""
    n = np.array([len(g) for g in groups], float)
    N = n.sum()
    _, t = np.unique(np.concatenate(groups), return_counts=True)
    t = t.astype(float)
    mean = (N ** 2 - (n ** 2).sum()) / 4
    var = (N * (N - 1) * (2 * N + 5) - (n * (n - 1) * (2 * n + 5)).sum() - (t * (t - 1) * (2 * t + 5)).sum()) / 72
    if N > 2:
        var += (n * (n - 1) * (n - 2)).sum() * (t * (t - 1) * (t - 2)).sum() / (36 * N * (N - 1) * (N - 2))
    var += (n * (n - 1)).sum() * (t * (t - 1)).sum() / (8 * N * (N - 1))
    return float(mean), float(var)


def jt_permutation(groups: list[np.ndarray], n_resamples: int, seed: int) -> np.ndarray:
    """J for ``n_resamples`` random reassignments of the values to the groups."""
    v = np.concatenate(groups)
    g = np.repeat(np.arange(len(groups)), [len(x) for x in groups])
    less = (v[:, None] < v[None, :]) + 0.5 * (v[:, None] == v[None, :])
    mask = g[:, None] < g[None, :]
    rng = np.random.default_rng(seed)
    out = np.empty(n_resamples)
    for i in range(n_resamples):
        perm = rng.permutation(len(v))
        out[i] = less[np.ix_(perm, perm)][mask].sum()
    return out


def cochran_armitage(events: np.ndarray, totals: np.ndarray, scores: np.ndarray) -> dict:
    """Cochran–Armitage test for a linear trend in proportions (as prop.trend.test in R)."""
    r_, n, s = np.asarray(events, float), np.asarray(totals, float), np.asarray(scores, float)
    N, R = n.sum(), r_.sum()
    pbar = R / N
    sbar = (n * s).sum() / N
    sxx = (n * (s - sbar) ** 2).sum()
    t_stat = (s * (r_ - n * pbar)).sum()
    var = pbar * (1 - pbar) * sxx
    z = t_stat / math.sqrt(var) if var > 0 else math.nan
    slope = t_stat / sxx if sxx > 0 else math.nan
    chi_total = float((((r_ - n * pbar) ** 2) / (n * pbar * (1 - pbar))).sum()) if 0 < pbar < 1 else math.nan
    return {"z": z, "chi2": z * z, "slope": slope, "chi_total": chi_total, "pbar": pbar,
            "chi_dev": chi_total - z * z, "df_dev": len(n) - 2}


def _one_sided(z: float, alt: str) -> float:
    if not np.isfinite(z):
        return math.nan
    if alt == "increasing":
        return float(stats.norm.sf(z))
    if alt == "decreasing":
        return float(stats.norm.cdf(z))
    return float(min(1.0, 2 * stats.norm.sf(abs(z))))


def _jt_only(options: list[dict]) -> list[dict]:
    out = []
    for o in options:
        o = dict(o)
        o["visible"] = {**o.get("visible", {}), "test": "jt"}
        out.append(o)
    return out


TREND_ALT = [("two-sided", "Two-tailed (trend in either direction)"),
             ("increasing", "One-tailed (values increase along the groups)"),
             ("decreasing", "One-tailed (values decrease along the groups)")]


@analysis(
    id="trend_test", name="Test for trend across ordered groups", category="Compare three or more groups",
    description="Does the outcome rise or fall steadily across ordered groups (doses, stages, time points)? "
                "Jonckheere–Terpstra test for measurements, Cochran–Armitage test for proportions.",
    keywords="trend jonckheere terpstra cochran armitage dose response ordered groups ordinal monotonic "
             "linear trend proportions chi-square for trend",
    options=[
        opt.choice("test", "Outcome", [("jt", "A measurement (Jonckheere–Terpstra test)"),
                                       ("ca", "A yes/no event (Cochran–Armitage test)")], default="jt"),
        *_jt_only(opt.group_layout(min_groups=3)),
        opt.choice("ca_form", "Data are", [("raw", "One row per subject"), ("counts", "Counts typed here")],
                   default="raw", section="Data", visible={"test": "ca"}),
        opt.variable("dose", "Ordered groups (dose, stage …)", opt.ANY, section="Data",
                     visible={"test": "ca", "ca_form": "raw"}),
        opt.variable("outcome", "Outcome (two categories)", opt.ANY, section="Data",
                     visible={"test": "ca", "ca_form": "raw"}),
        opt.level("event", "Category counted as the event", sources=["outcome"], section="Data",
                  visible={"test": "ca", "ca_form": "raw"}),
        opt.text("events", "Events in each group", "", placeholder="e.g. 2, 5, 9, 14", section="Data",
                 visible={"test": "ca", "ca_form": "counts"}),
        opt.text("totals", "Subjects in each group", "", placeholder="e.g. 20, 20, 20, 20", section="Data",
                 visible={"test": "ca", "ca_form": "counts"}),
        opt.text("names", "Group names (optional)", "", placeholder="e.g. 0, 1, 5, 25 mg", section="Data",
                 visible={"test": "ca", "ca_form": "counts"}),
        opt.text("scores", "Group scores (optional)", "", placeholder="1, 2, 3 … (equally spaced)",
                 visible={"test": "ca"}),
        opt.choice("tails", "P value", TREND_ALT, default="two-sided", section="Options"),
        opt.choice("p_method", "P value computed by", [("auto", "Automatic"),
                                                       ("permutation", "Permutation (Monte Carlo)"),
                                                       ("normal", "Normal approximation")],
                   default="auto", section="Options", visible={"test": "jt"}),
        opt.integer("resamples", "Permutations", 10000, min=1000, max=100000, section="Options",
                    visible={"test": "jt"}),
        opt.integer("seed", "Random seed", 12345, min=0, max=10 ** 9, section="Options", visible={"test": "jt"}),
        conf_opt(section="Options"),
        opt.alpha(section="Options"),
        opt.boolean("show_plot", "Plot", True, section="Output"),
    ])
def trend_test(ctx: Context) -> Results:
    alpha = float(ctx.opt("alpha", 0.05))
    alt = ctx.opt("tails", "two-sided")
    tail_txt = {"two-sided": "Two-tailed P value.",
                "increasing": "One-tailed P value (alternative: increasing along the groups).",
                "decreasing": "One-tailed P value (alternative: decreasing along the groups)."}[alt]
    r = Results()
    if ctx.opt("test", "jt") == "jt":
        groups = ctx.groups(min_groups=1)
        if len(groups) < 3:
            raise AnalysisError(f"A trend test needs at least three ordered groups, but {len(groups)} "
                                f"{'was' if len(groups) == 1 else 'were'} found with data. For two groups use the "
                                "Mann–Whitney test.")
        names, arrays = list(groups), list(groups.values())
        N = sum(len(x) for x in arrays)
        if len(np.unique(np.concatenate(arrays))) < 2:
            raise AnalysisError("All values are identical, so there is no trend to test.")
        j = jt_statistic(arrays)
        mean, var = jt_moments(arrays)
        z = (j - mean) / math.sqrt(var) if var > 0 else math.nan
        p_norm = _one_sided(z, alt)
        method = ctx.opt("p_method", "auto")
        if method == "auto":
            method = "permutation" if N <= 50 else "normal"
        p_perm = math.nan
        n_res, seed = int(ctx.opt("resamples", 10000)), int(ctx.opt("seed", 12345))
        if method == "permutation":
            if N > 400:
                raise AnalysisError(f"The permutation test is too slow for {N} values; choose the normal "
                                    "approximation, which is accurate at this sample size.")
            dist = jt_permutation(arrays, n_res, seed)
            eps = 1e-9
            if alt == "increasing":
                cnt = (dist >= j - eps).sum()
            elif alt == "decreasing":
                cnt = (dist <= j + eps).sum()
            else:
                cnt = (np.abs(dist - mean) >= abs(j - mean) - eps).sum()
            p_perm = float((cnt + 1) / (n_res + 1))
        p = p_perm if method == "permutation" else p_norm
        idx = np.repeat(np.arange(len(arrays)), [len(x) for x in arrays])
        tau = float(stats.kendalltau(idx, np.concatenate(arrays)).statistic)
        max_j = sum(len(arrays[a]) * len(arrays[b]) for a in range(len(arrays)) for b in range(a + 1, len(arrays)))
        t = r.table("Jonckheere–Terpstra test for trend",
                    [("j", "J", "num"), ("mean", "Expected J (no trend)", "num"), ("z", "z", "num"),
                     ("p_norm", "P value (normal approx.)", "p")]
                    + ([("p_perm", "P value (permutation)", "p")] if method == "permutation" else [])
                    + [("stars", "P value summary", "text"), ("sig", f"Significant (α = {alpha:g})?", "text"),
                       ("tau", "Kendall's τ-b (group order vs value)", "num"),
                       ("prob", "P(later group > earlier group)", "num")])
        row = dict(j=j, mean=mean, z=z, p_norm=p_norm, stars=stars(p), sig="Yes" if p < alpha else "No", tau=tau,
                   prob=j / max_j)
        if method == "permutation":
            row["p_perm"] = p_perm
        t.add_row(**row)
        t.note("Group order tested: " + " → ".join(names) + ". Change the order of the columns (or of the levels "
               "of the grouping variable) if this is not the intended order.")
        t.note("J = number of pairs (one value from an earlier group, one from a later group) in which the later "
               "value is larger; ties count ½. z uses the normal approximation with the variance corrected for "
               "ties (Hollander & Wolfe), without continuity correction.")
        if method == "permutation":
            t.note(f"The reported P value is the permutation P value: {n_res:,} random reassignments of the "
                   f"values to the groups (Monte Carlo, seed {seed}); P = (count + 1)/(permutations + 1). "
                   + tail_txt)
        else:
            t.note("The reported P value is from the normal approximation. " + tail_txt)
        t.note("P(later > earlier) = J / number of pairs: 0.5 means no trend, 1 a perfectly increasing order.")
        dt = r.table("Groups in the tested order", [("group", "Group", "text"), ("n", "n", "int"),
                                                     ("median", "Median", "num"), ("mean", "Mean", "num"),
                                                     ("min", "Minimum", "num"), ("max", "Maximum", "num")])
        for nm, x in groups.items():
            dt.add_row(group=nm, n=len(x), median=float(np.median(x)), mean=float(x.mean()),
                       min=float(x.min()), max=float(x.max()))
        direction = "increase" if j > mean else "decrease"
        how = "permutation" if method == "permutation" else "normal approximation"
        if p < alpha:
            lead = (f"The values {direction} significantly across the ordered groups {names[0]} → {names[-1]} "
                    f"({p_text(p)}; Jonckheere–Terpstra test, {how}).")
        else:
            lead = (f"There is no significant monotonic trend across the ordered groups {names[0]} → {names[-1]} "
                    f"({p_text(p)}; Jonckheere–Terpstra test, {how}).")
        r.summary(lead + f" A value from a later group is larger than one from an earlier group in "
                         f"{fnum(100 * j / max_j, 3)}% of pairs (50% = no trend).")
        if ctx.opt("show_plot", True):
            fig, ax = new_figure(max(4.4, 1.0 * len(groups) + 1.6), 3.6)
            strip_axis(ax, groups)
            med = [float(np.median(x)) for x in arrays]
            ax.plot(range(len(med)), med, "-", color=DARK, lw=1.2, zorder=4)
            for i, m_ in enumerate(med):
                ax.hlines(m_, i - 0.25, i + 0.25, color=DARK, lw=1.6, zorder=4)
            ax.set_ylabel(value_label(ctx))
            ax.set_title("Data and medians in the tested order")
            r.plot("Trend plot", fig)
        r.graph("Create a column graph of these data", "column_scatter", layout_options(ctx))
        return r

    # ---------------------------------------------------- Cochran–Armitage
    conf = conf_level(ctx)
    cl = pct(conf)
    event_name = "event"
    if ctx.opt("ca_form", "raw") == "raw":
        gcol, ocol = ctx.var("dose"), ctx.var("outcome")
        if gcol == ocol:
            raise AnalysisError("Choose two different columns for the groups and the outcome.")
        g_lab, o_lab = _text_labels(ctx.column(gcol)), _text_labels(ctx.column(ocol))
        keep = np.array([a is not None and b is not None for a, b in zip(g_lab, o_lab)])
        if not keep.any():
            raise AnalysisError("No rows have both a group and an outcome.")
        names = _level_order(ctx.column(gcol), g_lab[keep])
        o_levels = _level_order(ctx.column(ocol), o_lab[keep])
        if len(o_levels) != 2:
            raise AnalysisError(f"The outcome must have exactly two categories (event / no event), but “{ocol}” "
                                f"has {len(o_levels)}"
                                + (": " + ", ".join(o_levels[:6]) if len(o_levels) <= 6 else "") + ".")
        event_name = str(ctx.opt("event", "") or "") or o_levels[-1]
        if event_name not in o_levels:
            raise AnalysisError(f"The event category “{event_name}” was not found in “{ocol}”.")
        events = np.array([int(((g_lab == nm) & (o_lab == event_name) & keep).sum()) for nm in names])
        totals = np.array([int(((g_lab == nm) & keep).sum()) for nm in names])
    else:
        ev = parse_numbers(ctx.opt("events", ""), "events")
        to = parse_numbers(ctx.opt("totals", ""), "group sizes")
        if not ev or not to:
            raise AnalysisError("Type the number of events and the number of subjects for every group, in order "
                                "(for example events 2, 5, 9 and subjects 20, 20, 20).")
        if len(ev) != len(to):
            raise AnalysisError(f"You typed {len(ev)} event counts but {len(to)} group sizes.")
        if any(v < 0 or v != int(v) for v in ev + to):
            raise AnalysisError("Counts must be whole numbers of zero or more.")
        events, totals = np.array(ev, int), np.array(to, int)
        names = _parse_names(ctx.opt("names", "")) or [f"Group {i + 1}" for i in range(len(ev))]
        if len(names) != len(ev):
            raise AnalysisError(f"You typed {len(ev)} groups but {len(names)} group names.")
    if len(names) < 3:
        raise AnalysisError(f"A trend test needs at least three ordered groups, but {len(names)} "
                            f"{'was' if len(names) == 1 else 'were'} found. For two groups use a contingency "
                            "table (Fisher's exact test).")
    if (totals <= 0).any():
        raise AnalysisError("Every group needs at least one subject.")
    if (events > totals).any():
        raise AnalysisError("A group cannot have more events than subjects.")
    sc = parse_numbers(ctx.opt("scores", ""), "group scores")
    if sc and len(sc) != len(names):
        raise AnalysisError(f"You typed {len(sc)} scores for {len(names)} groups. Give one score per group, in order.")
    scores = np.array(sc, float) if sc else np.arange(1, len(names) + 1, dtype=float)
    if len(np.unique(scores)) < 2:
        raise AnalysisError("The group scores must not all be equal.")
    if events.sum() == 0 or events.sum() == totals.sum():
        raise AnalysisError(f"{'No' if events.sum() == 0 else 'Every'} subject had the event, so the proportions "
                            "cannot differ between groups.")
    res = cochran_armitage(events, totals, scores)
    p = _one_sided(res["z"], alt)
    t = r.table("Cochran–Armitage test for trend",
                [("z", "z", "num"), ("chi2", "Chi-square (trend)", "num"), ("df", "df", "int"), ("p", "P value", "p"),
                 ("stars", "P value summary", "text"), ("sig", f"Significant (α = {alpha:g})?", "text"),
                 ("slope", "Slope (change in proportion per score unit)", "num")])
    t.add_row(z=res["z"], chi2=res["chi2"], df=1, p=p, stars=stars(p), sig="Yes" if p < alpha else "No",
              slope=res["slope"])
    t.note("Cochran–Armitage test for a linear trend in proportions (Cochran 1954; Armitage 1955), normal "
           "approximation without continuity correction; chi-square = z², identical to prop.trend.test in R. "
           + tail_txt)
    t.note("Group scores: " + ", ".join(f"{nm} = {s:g}" for nm, s in zip(names, scores))
           + (". Equally spaced scores were used; type the actual doses to test a trend on the dose scale."
              if not sc else "."))
    p_dev = float(stats.chi2.sf(res["chi_dev"], res["df_dev"])) if res["df_dev"] >= 1 else math.nan
    p_tot = float(stats.chi2.sf(res["chi_total"], len(names) - 1))
    dv = r.table("Partition of the chi-square", [("part", "Component", "text"), ("chi2", "Chi-square", "num"),
                                                  ("df", "df", "int"), ("p", "P value", "p")])
    dv.add_row(part="Linear trend", chi2=res["chi2"], df=1, p=float(stats.chi2.sf(res["chi2"], 1)))
    dv.add_row(part="Departure from a linear trend", chi2=res["chi_dev"], df=res["df_dev"], p=p_dev)
    dv.add_row(part="Total (any difference between groups)", chi2=res["chi_total"], df=len(names) - 1, p=p_tot)
    dv.note("Total = Pearson chi-square of the groups × outcome table. A significant departure means the "
            "proportions do not follow a straight line against the scores (for example a plateau or a peak).")
    gt = r.table("Groups in the tested order", [("group", "Group", "text"), ("score", "Score", "num"),
                                                 ("events", f"{event_name} (events)", "int"), ("n", "n", "int"),
                                                 ("prop", "Proportion", "pct"), ("lo", f"{cl} CI lower", "pct"),
                                                 ("hi", f"{cl} CI upper", "pct")])
    cis = []
    for nm, s, e, n_ in zip(names, scores, events, totals):
        lo, hi = ci_wilson(int(e), int(n_), conf)
        cis.append((e / n_, lo, hi))
        gt.add_row(group=nm, score=float(s), events=int(e), n=int(n_), prop=e / n_, lo=lo, hi=hi)
    gt.note("Confidence intervals of the proportions: Wilson score method.")
    expected_min = float(min((totals * res["pbar"]).min(), (totals * (1 - res["pbar"])).min()))
    if expected_min < 5:
        r.warn(f"Some expected counts are small (smallest {fnum(expected_min, 3)}); the normal approximation of "
               "the Cochran–Armitage test may be inaccurate. Interpret a borderline P value with caution.")
    direction = "increases" if res["z"] > 0 else "decreases"
    props = f"from {fnum(100 * events[0] / totals[0], 3)}% in {names[0]} to {fnum(100 * events[-1] / totals[-1], 3)}% in {names[-1]}"
    if p < alpha:
        lead = (f"The proportion of “{event_name}” {direction} significantly across the ordered groups ({props}; "
                f"{p_text(p)}; Cochran–Armitage test for trend).")
    else:
        lead = (f"There is no significant linear trend in the proportion of “{event_name}” across the ordered "
                f"groups ({props}; {p_text(p)}; Cochran–Armitage test for trend).")
    if np.isfinite(p_dev) and p_dev < alpha:
        lead += " The proportions also deviate significantly from a straight line, so a simple trend does not describe them fully."
    r.summary(lead)
    if ctx.opt("show_plot", True):
        fig, ax = new_figure(max(4.4, 0.9 * len(names) + 1.8), 3.5)
        xs = np.arange(len(names), dtype=float)
        pr = np.array([c[0] for c in cis])
        ax.errorbar(xs, 100 * pr, yerr=[100 * (pr - [c[1] for c in cis]), 100 * (np.array([c[2] for c in cis]) - pr)],
                    fmt="o", color=COLORS[0], capsize=4, lw=1.4, ms=6, zorder=3)
        if np.isfinite(res["slope"]):
            sbar = float((totals * scores).sum() / totals.sum())
            line = res["pbar"] + res["slope"] * (scores - sbar)
            ax.plot(xs, 100 * line, "--", color="#888888", lw=1.2, zorder=2,
                    label="fitted linear trend" + (" (linear in the scores)" if sc else ""))
            ax.legend(fontsize=8.5)
        ax.set_xticks(xs)
        ax.set_xticklabels([f"{nm}\n(score {v:g})" for nm, v in zip(names, scores)] if sc else names,
                           rotation=0 if len(names) <= 5 else 30, ha="center" if len(names) <= 5 else "right")
        ax.set_xlim(-0.5, len(names) - 0.5)
        ax.set_ylabel(f"{event_name} (%)")
        ax.set_title(f"Proportion with {cl} CI")
        r.plot("Trend in proportions", fig)
    return r


# ===========================================================================
# 6. t-SNE / UMAP
# ===========================================================================

def umap_available() -> bool:
    import importlib.util
    return importlib.util.find_spec("umap") is not None


@analysis(
    id="tsne", name="t-SNE / UMAP embedding", category="Multivariate",
    description="Draw a two-dimensional map of samples measured on many variables, placing similar samples "
                "close together (t-SNE or UMAP).",
    keywords="tsne t-sne umap embedding dimension reduction manifold single cell clusters map nonlinear "
             "visualization high-dimensional",
    options=[
        opt.variables("variables", "Variables", opt.CONTINUOUS, min=2),
        opt.variable("color", "Colour points by", opt.ANY, required=False),
        opt.variable("label", "Row labels (optional)", opt.ANY, required=False),
        opt.choice("method", "Method", [("tsne", "t-SNE"), ("umap", "UMAP (needs the umap-learn package)")],
                   default="tsne"),
        opt.boolean("standardize", "Standardize the variables first", True),
        opt.number("perplexity", "Perplexity", 30, min=2, max=500, section="t-SNE", visible={"method": "tsne"}),
        opt.choice("init", "Starting positions", [("pca", "From a PCA (reproducible)"),
                                                  ("random", "Random (depends on the seed)")],
                   default="pca", section="t-SNE", visible={"method": "tsne"}),
        opt.integer("n_neighbors", "Number of neighbours", 15, min=2, max=500, section="UMAP",
                    visible={"method": "umap"}),
        opt.number("min_dist", "Minimum distance", 0.1, min=0, max=0.99, step=0.05, section="UMAP",
                   visible={"method": "umap"}),
        opt.integer("pca_dims", "Reduce with PCA first to (dimensions)", None, min=2, max=200, section="Options",
                    placeholder="automatic"),
        opt.integer("seed", "Random seed", 1, min=0, max=10 ** 9, section="Options"),
        opt.boolean("show_coords", "Table of coordinates", True, section="Output"),
        opt.boolean("show_plot", "Map", True, section="Output"),
    ])
def tsne(ctx: Context) -> Results:
    d, names, dropped, rows = _matrix(ctx, min_vars=2, min_rows=5)
    standardize = bool(ctx.opt("standardize", True))
    x = _scale(d, standardize, need_variation=False)
    n, p = x.shape
    if np.allclose(x, 0):
        raise AnalysisError("The variables do not vary, so there is nothing to map.")
    method = ctx.opt("method", "tsne")
    seed = int(ctx.opt("seed", 1))
    if n > 20000:
        raise AnalysisError(f"This table has {n:,} complete rows; embeddings of more than 20,000 rows are too slow "
                            "here. Use a random subset of the rows.")
    r = Results()
    _dropped_warning(r, dropped)

    pca_dims = ctx.options.get("pca_dims")
    max_rank = min(n - 1, p)
    if pca_dims is None:
        pca_dims = 50 if p > 50 else None
    pca_note = "No PCA pre-reduction."
    if pca_dims is not None and int(pca_dims) < p and int(pca_dims) <= max_rank:
        from sklearn.decomposition import PCA
        pca_dims = int(pca_dims)
        pc = PCA(n_components=pca_dims, svd_solver="full")
        x_in = pc.fit_transform(x)
        pca_note = (f"The {p} variables were first reduced to {pca_dims} principal components "
                    f"({100 * pc.explained_variance_ratio_.sum():.1f}% of the variance).")
    else:
        x_in = x

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        if method == "umap":
            if not umap_available():
                raise AnalysisError("UMAP needs the Python package “umap-learn”, which is not installed. Install "
                                    "it with  pip install \"analysis-ui[embed]\"  (or  pip install umap-learn) "
                                    "and restart, or choose t-SNE.")
            if n < 10:
                raise AnalysisError(f"UMAP needs at least 10 complete rows; only {n} are available.")
            import umap  # noqa: PLC0415 – optional, slow to import
            nn = int(min(int(ctx.opt("n_neighbors", 15)), n - 1))
            min_dist = float(ctx.opt("min_dist", 0.1))
            try:
                emb = umap.UMAP(n_components=2, n_neighbors=nn, min_dist=min_dist, random_state=seed,
                                init="spectral" if n > 25 else "random").fit_transform(x_in)
            except Exception as exc:
                raise AnalysisError(f"UMAP could not embed these data ({type(exc).__name__}). Try fewer "
                                    "neighbours, or t-SNE.") from None
            label, axes_names = "UMAP", ("UMAP 1", "UMAP 2")
            settings = f"{nn} neighbours, minimum distance {min_dist:g}"
            capped = nn < int(ctx.opt("n_neighbors", 15))
            if capped:
                r.warn(f"The number of neighbours was reduced to {nn} because there are only {n} rows.")
        else:
            from sklearn.manifold import TSNE
            asked = float(ctx.opt("perplexity", 30))
            perp = float(min(asked, max(1.0, (n - 1) / 3)))
            if perp < 0.9 * asked:
                r.warn(f"The perplexity was reduced from {asked:g} to {perp:.3g} because there are only {n} rows "
                       "(it must be well below the number of rows; at most (n − 1)/3 is used).")
            try:
                init = "random" if ctx.opt("init", "pca") == "random" else "pca"
                emb = TSNE(n_components=2, perplexity=perp, init=init, learning_rate="auto",
                           random_state=seed).fit_transform(x_in)
            except Exception as exc:
                raise AnalysisError(f"t-SNE could not embed these data ({type(exc).__name__}: {exc}).") from None
            label, axes_names = "t-SNE", ("t-SNE 1", "t-SNE 2")
            settings = f"perplexity {perp:.3g}, {'random' if init == 'random' else 'PCA'} start"
    emb = np.asarray(emb, float)
    if not np.isfinite(emb).all():
        raise AnalysisError(f"{label} did not produce a usable map for these data. Try different settings.")

    cname, levels, codes = _color_groups(ctx, rows)
    if ctx.var("color", required=False) and cname is None:
        r.warn("The colour variable has more than 12 groups, so the points are not coloured.")
    labels = _row_labels(ctx, "label", rows)
    s = r.table(f"{label} settings", [("item", "", "text"), ("value", "Value", "text")])
    s.add_row(item="Rows mapped", value=str(n))
    s.add_row(item="Variables", value=str(p))
    s.add_row(item="Method", value=f"{label} ({settings})")
    s.add_row(item="Scaling", value="standardized (mean 0, SD 1)" if standardize else "centered only")
    s.add_row(item="Random seed", value=str(seed))
    s.note(pca_note)
    s.note("t-SNE: van der Maaten & Hinton (2008), Barnes–Hut implementation of scikit-learn, "
           + ("random" if ctx.opt("init", "pca") == "random" else "PCA") + " initialization, "
           "automatic learning rate, Euclidean distances." if method == "tsne" else
           "UMAP: McInnes, Healy & Melville (2018), umap-learn, Euclidean distances.")
    s.note("The map is not unique: another " + ("perplexity or starting position" if method == "tsne" else
                                                 "seed or number of neighbours")
           + " gives a different picture. Report these settings with the figure."
           + (" With a PCA start the seed has no influence on the result." if method == "tsne"
              and ctx.opt("init", "pca") != "random" else ""))
    if ctx.opt("show_coords", True):
        limit = 5000
        cols = [("row", "Row", "text")] + ([("grp", cname, "text")] if cname else []) + \
               [("x", axes_names[0], "num"), ("y", axes_names[1], "num")]
        t = r.table(f"{label} coordinates", cols)
        for i in range(min(n, limit)):
            row = {"row": labels[i], "x": float(emb[i, 0]), "y": float(emb[i, 1])}
            if cname:
                row["grp"] = levels[codes[i]] if codes[i] >= 0 else ""
            t.add_row(**row)
        t.note("The axes have no units and no meaning of their own; only which points are neighbours matters.")
        if n > limit:
            t.note(f"The first {limit:,} of {n:,} rows are shown.")
    r.warn(f"Read a {label} map with care: points that sit close together are similar, but the distances "
           "between separate clusters, the sizes of the clusters and their density do not mean anything. Apparent "
           "clusters can appear in random data. Do not run statistical tests on the coordinates.")
    seeded = method == "umap" or ctx.opt("init", "pca") == "random"
    r.summary(f"{label} map of {n} rows from {p} variables ({settings}{f', seed {seed}' if seeded else ''}). "
              "Points drawn close together "
              "have similar profiles across the variables; use the map to look for groups, then confirm them "
              "with an analysis of the original variables.")
    if ctx.opt("show_plot", True):
        fig, ax = new_figure(5.6, 4.4)
        size = 26 if n <= 300 else 12 if n <= 3000 else 5
        if cname:
            for gi, lev in enumerate(levels):
                msk = codes == gi
                if msk.any():
                    ax.scatter(emb[msk, 0], emb[msk, 1], s=size, color=COLORS[gi % len(COLORS)], alpha=0.85,
                               label=lev, linewidths=0, zorder=3)
            if (codes < 0).any():
                ax.scatter(emb[codes < 0, 0], emb[codes < 0, 1], s=size, color=GREY, alpha=0.85, label="(missing)",
                           linewidths=0, zorder=3)
            ax.legend(title=cname, fontsize=8.5)
        else:
            ax.scatter(emb[:, 0], emb[:, 1], s=size, color=COLORS[0], alpha=0.85, linewidths=0, zorder=3)
        if ctx.var("label", required=False) and n <= 40:
            for i in range(n):
                ax.annotate(labels[i], (emb[i, 0], emb[i, 1]), xytext=(3, 3), textcoords="offset points",
                            fontsize=7.5)
        ax.set_xlabel(axes_names[0])
        ax.set_ylabel(axes_names[1])
        ax.set_xticks([])
        ax.set_yticks([])
        r.plot(f"{label} map", fig)
    return r


# ===========================================================================
# 7. Meta-analysis
# ===========================================================================

def _reml_tau2(y: np.ndarray, v: np.ndarray, start: float) -> tuple[float, bool]:
    """REML estimate of the between-study variance by Fisher scoring."""
    tau2 = max(0.0, start)
    unit = float(np.median(v))             # tolerances in the unit of the effects, squared
    for _ in range(500):
        w = 1 / (v + tau2)
        mu = (w * y).sum() / w.sum()
        num = (w ** 2 * (y - mu) ** 2).sum() - (w.sum() - (w ** 2).sum() / w.sum())
        den = (w ** 2).sum() - 2 * (w ** 3).sum() / w.sum() + ((w ** 2).sum() / w.sum()) ** 2
        step = num / den
        new = tau2 + step
        while new < 0 and abs(step) > 1e-14 * unit:        # step-halving keeps the estimate non-negative
            step /= 2
            new = tau2 + step
        new = max(0.0, new)
        if abs(new - tau2) <= 1e-12 * max(unit, tau2):
            return new, True
        tau2 = new
    return tau2, False


def meta_fit(y: np.ndarray, v: np.ndarray, method: str = "reml", hk: bool = False, conf: float = 0.95) -> dict:
    """Inverse-variance meta-analysis. ``method``: fixed | dl | reml."""
    y, v = np.asarray(y, float), np.asarray(v, float)
    k = len(y)
    w = 1 / v
    mu_f = float((w * y).sum() / w.sum())
    se_f = float(math.sqrt(1 / w.sum()))
    q = float((w * (y - mu_f) ** 2).sum())
    df = k - 1
    c = float(w.sum() - (w ** 2).sum() / w.sum())
    tau2_dl = max(0.0, (q - df) / c) if c > 0 else 0.0
    converged = True
    if method == "reml":
        tau2, converged = _reml_tau2(y, v, tau2_dl)
    elif method == "dl":
        tau2 = tau2_dl
    else:
        tau2 = 0.0
    zc = float(stats.norm.ppf(0.5 + conf / 2))
    out = {"k": k, "q": q, "df": df, "p_q": float(stats.chi2.sf(q, df)) if df > 0 else math.nan,
           "tau2": tau2, "tau2_dl": tau2_dl, "converged": converged,
           "fixed": {"est": mu_f, "se": se_f, "lo": mu_f - zc * se_f, "hi": mu_f + zc * se_f,
                     "stat": mu_f / se_f, "p": float(2 * stats.norm.sf(abs(mu_f / se_f))), "dist": "z",
                     "weights": w / w.sum()}}
    s2 = df * w.sum() / (w.sum() ** 2 - (w ** 2).sum()) if k > 1 else math.nan    # typical within-study variance
    t2 = tau2 if method != "fixed" else tau2_dl
    out["i2"] = float(t2 / (t2 + s2)) if k > 1 else math.nan
    out["h2"] = float((t2 + s2) / s2) if k > 1 else math.nan
    if method != "fixed":
        ws = 1 / (v + tau2)
        mu = float((ws * y).sum() / ws.sum())
        se = float(math.sqrt(1 / ws.sum()))
        if hk and k > 1:
            se = float(math.sqrt((ws * (y - mu) ** 2).sum() / (df * ws.sum())))
            crit, dist = float(stats.t.ppf(0.5 + conf / 2, df)), "t"
            p = float(2 * stats.t.sf(abs(mu / se), df)) if se > 0 else math.nan
        else:
            crit, dist = zc, "z"
            p = float(2 * stats.norm.sf(abs(mu / se)))
        out["random"] = {"est": mu, "se": se, "lo": mu - crit * se, "hi": mu + crit * se,
                         "stat": mu / se if se > 0 else math.nan, "p": p, "dist": dist, "weights": ws / ws.sum()}
        if k >= 3:
            tc = float(stats.t.ppf(0.5 + conf / 2, k - 2))
            half = tc * math.sqrt(tau2 + se ** 2)
            out["pi"] = (mu - half, mu + half)
        else:
            out["pi"] = (math.nan, math.nan)
    return out


META_MODELS = [("reml", "Random effects (REML)"), ("dl", "Random effects (DerSimonian–Laird)"),
               ("fixed", "Common (fixed) effect")]


@analysis(
    id="meta_analysis", name="Meta-analysis (fixed and random effects)", category="Correlation & regression",
    description="Pool effect sizes from several studies or independent experiments: common-effect and "
                "random-effects estimates, heterogeneity (Q, I², τ²), prediction interval and forest plot.",
    keywords="meta-analysis meta analysis pooled estimate forest plot random effects fixed effect common effect "
             "heterogeneity i2 tau2 dersimonian laird reml hartung knapp prediction interval odds ratio hazard ratio "
             "inverse variance",
    options=[
        opt.variable("study", "Study labels", opt.ANY, required=False, section="Data"),
        opt.variable("effect", "Effect size", opt.CONTINUOUS, section="Data"),
        opt.choice("precision", "Precision given as", [("se", "Standard error"),
                                                       ("ci", "Confidence limits (lower, upper)")],
                   default="se", section="Data"),
        opt.variable("se", "Standard error", opt.CONTINUOUS, section="Data", visible={"precision": "se"}),
        opt.variable("lower", "Lower confidence limit", opt.CONTINUOUS, section="Data", visible={"precision": "ci"}),
        opt.variable("upper", "Upper confidence limit", opt.CONTINUOUS, section="Data", visible={"precision": "ci"}),
        opt.number("input_level", "Confidence level of those limits (%)", 95, min=50, max=99.99, section="Data",
                   visible={"precision": "ci"}),
        opt.choice("scale", "Effect sizes are", [("asis", "Differences or already on the analysis scale"),
                                                 ("log", "Ratios (OR, RR, HR, fold change): analyse on the log scale")],
                   default="asis"),
        opt.choice("model", "Model", META_MODELS, default="reml"),
        opt.boolean("hartung_knapp", "Hartung–Knapp adjustment", False, visible={"model": ["reml", "dl"]}),
        conf_opt(section="Options"),
        opt.alpha(section="Options"),
        opt.boolean("show_studies", "Table of studies and weights", True, section="Output"),
        opt.boolean("show_forest", "Forest plot", True, section="Output"),
        opt.boolean("show_funnel", "Funnel plot", False, section="Output"),
    ])
def meta_analysis(ctx: Context) -> Results:
    conf, alpha = conf_level(ctx), float(ctx.opt("alpha", 0.05))
    cl = pct(conf)
    ecol = ctx.var("effect")
    log = ctx.opt("scale", "asis") == "log"
    by_ci = ctx.opt("precision", "se") == "ci"
    cols = {"effect": ctx.numeric(ecol).to_numpy(float)}
    if by_ci:
        lcol, ucol = ctx.var("lower"), ctx.var("upper")
        cols["lower"], cols["upper"] = ctx.numeric(lcol).to_numpy(float), ctx.numeric(ucol).to_numpy(float)
    else:
        scol = ctx.var("se")
        cols["se"] = ctx.numeric(scol).to_numpy(float)
    d = pd.DataFrame(cols)
    study_col = ctx.var("study", required=False)
    any_data = d.notna().any(axis=1).to_numpy()
    keep = d.notna().all(axis=1).to_numpy()
    rows = np.where(keep)[0]
    r = Results()
    if (any_data & ~keep).sum():
        r.warn(f"{_plural(int((any_data & ~keep).sum()), 'study', 'studies')} with a missing effect size or "
               "precision could not be used and "
               f"{'was' if (any_data & ~keep).sum() == 1 else 'were'} left out.")
    d = d[keep].reset_index(drop=True)
    k = len(d)
    if k < 2:
        raise AnalysisError(f"A meta-analysis needs at least two studies with an effect size and its precision; "
                            f"{k} {'was' if k == 1 else 'were'} found.")
    labels = _row_labels(ctx, "study", rows) if study_col else [f"Study {i + 1}" for i in rows]
    y = d["effect"].to_numpy(float)
    if log and (y <= 0).any():
        raise AnalysisError("Ratios must be positive to be analysed on the log scale, but “" + ecol + "” contains "
                            "zero or negative values. If these are differences or already log ratios, choose "
                            "“Differences or already on the analysis scale”.")
    if by_ci:
        lo, hi = d["lower"].to_numpy(float), d["upper"].to_numpy(float)
        if (lo >= hi).any():
            i = int(np.where(lo >= hi)[0][0])
            raise AnalysisError(f"For {labels[i]} the lower confidence limit ({lo[i]:g}) is not below the upper "
                                f"limit ({hi[i]:g}). Check which column is which.")
        if log and (lo <= 0).any():
            raise AnalysisError("Confidence limits of ratios must be positive to be analysed on the log scale.")
        zin = float(stats.norm.ppf(0.5 + float(ctx.opt("input_level", 95)) / 200))
        if log:
            y, lo, hi = np.log(y), np.log(lo), np.log(hi)
        se = (hi - lo) / (2 * zin)
        asym = np.abs((hi - y) - (y - lo)) > 0.2 * (hi - lo) + 1e-12
        if asym.any():
            r.warn(f"For {_plural(int(asym.sum()), 'study', 'studies')} the effect size is not in the middle "
                   "of its confidence limits"
                   + (" on the log scale" if log else "")
                   + (". " if log else ". If the effects are ratios (odds ratios, hazard ratios …), choose the "
                                       "log scale. ")
                   + "The standard error was taken from the width of the interval.")
    else:
        se = d["se"].to_numpy(float)
        if log:
            y = np.log(y)
    if (se <= 0).any() or not np.isfinite(se).all():
        raise AnalysisError("Every standard error must be greater than zero.")
    v = se ** 2
    model = ctx.opt("model", "reml")
    hk = bool(ctx.opt("hartung_knapp", False)) and model != "fixed"
    fit = meta_fit(y, v, model, hk, conf)
    if not fit["converged"]:
        r.warn("The REML estimate of τ² did not converge; treat the random-effects result with caution or use "
               "DerSimonian–Laird.")
    back = (lambda q: float(np.exp(q))) if log else (lambda q: float(q))
    est_label = "Pooled ratio" if log else "Pooled effect"
    main = fit["random"] if model != "fixed" else fit["fixed"]
    model_name = dict(META_MODELS)[model]
    model_short = {"reml": "random-effects model, REML", "dl": "random-effects model, DerSimonian–Laird",
                   "fixed": "common-effect model"}[model]

    t = r.table("Pooled estimate", [("model", "Model", "text"), ("est", est_label, "num"),
                                    ("lo", f"{cl} CI lower", "num"), ("hi", f"{cl} CI upper", "num"),
                                    ("stat", "z or t", "num"), ("p", "P value", "p"),
                                    ("stars", "P value summary", "text"),
                                    ("pi_lo", f"{cl} prediction interval lower", "num"),
                                    ("pi_hi", f"{cl} prediction interval upper", "num")])
    fx = fit["fixed"]
    order = [("Common (fixed) effect", fx, None)]
    if model != "fixed":
        order.insert(0, (model_name + (", Hartung–Knapp" if hk else ""), fit["random"], fit["pi"]))
    for name, m_, pi in order:
        t.add_row(model=name, est=back(m_["est"]), lo=back(m_["lo"]), hi=back(m_["hi"]), stat=m_["stat"], p=m_["p"],
                  stars=stars(m_["p"]), pi_lo=back(pi[0]) if pi and np.isfinite(pi[0]) else None,
                  pi_hi=back(pi[1]) if pi and np.isfinite(pi[1]) else None)
    t.note("Inverse-variance weighting. " + ("The analysis was done on the natural-log scale and the results were "
                                             "back-transformed, so the null value is 1." if log else
                                             "The null value is 0."))
    if model == "fixed":
        t.note("Common-effect model: assumes every study estimates the same true effect; weights = 1/SE².")
    else:
        t.note(f"Random-effects model: weights = 1/(SE² + τ²), with τ² estimated by "
               + ("restricted maximum likelihood (REML)." if model == "reml" else
                  "the DerSimonian–Laird method of moments.")
               + (" Hartung–Knapp (Sidik–Jonkman) adjustment: standard error rescaled and a t distribution with "
                  f"{fit['df']} df used for the CI and test." if hk else " Wald-type (normal) CI and z test.")
               + " The common-effect result is shown for comparison.")
        t.note(f"Prediction interval: range expected for the true effect of a new, similar study "
               f"(Higgins et al. 2009; t distribution with k − 2 = {k - 2} df)."
               + ("" if k >= 3 else " It needs at least three studies."))
    h = r.table("Heterogeneity", [("q", "Q", "num"), ("df", "df", "int"), ("p", "P value", "p"),
                                  ("i2", "I²", "pct"), ("tau2", "τ²", "num"), ("tau", "τ", "num"),
                                  ("h2", "H²", "num")])
    tau2_show = fit["tau2"] if model != "fixed" else fit["tau2_dl"]
    h.add_row(q=fit["q"], df=fit["df"], p=fit["p_q"], i2=fit["i2"], tau2=tau2_show, tau=math.sqrt(tau2_show),
              h2=fit["h2"])
    h.note("Q: Cochran's test of homogeneity (chi-square with k − 1 df); it has low power with few studies. "
           "I²: share of the total variation that is due to real differences between studies rather than "
           "sampling error, I² = τ²/(τ² + typical within-study variance) (Higgins & Thompson 2002). "
           "τ²: variance of the true effects between studies"
           + (" on the log scale" if log else "")
           + (", REML estimate." if model == "reml" else ", DerSimonian–Laird estimate."))
    w_main = main["weights"]
    if ctx.opt("show_studies", True):
        st = r.table("Studies", [("study", "Study", "text"), ("est", "Ratio" if log else "Effect", "num"),
                                 ("lo", f"{cl} CI lower", "num"), ("hi", f"{cl} CI upper", "num"),
                                 ("se", "SE" + (" (log scale)" if log else ""), "num"),
                                 ("w", "Weight", "pct")]
                     + ([("wf", "Weight (common effect)", "pct")] if model != "fixed" else []))
        zc = float(stats.norm.ppf(0.5 + conf / 2))
        for i in range(k):
            st.add_row(study=labels[i], est=back(y[i]), lo=back(y[i] - zc * se[i]), hi=back(y[i] + zc * se[i]),
                       se=float(se[i]), w=float(w_main[i]), wf=float(fx["weights"][i]))
        st.note(f"Study intervals are recomputed from the standard errors at the {cl} level (normal approximation). "
                f"Weights are those of the {model_short}.")
    if k < 5 and model != "fixed":
        r.warn(f"With only {k} studies the between-study variance τ² is estimated very imprecisely, and the "
               "ordinary random-effects interval tends to be too narrow. Consider the Hartung–Knapp adjustment.")
    null = 1.0 if log else 0.0
    sig = main["p"] < alpha
    what = "ratio" if log else "effect"
    lead = (f"Pooled {what} across {k} studies: {fnum(back(main['est']))} ({cl} CI {fnum(back(main['lo']))} to "
            f"{fnum(back(main['hi']))}; {p_text(main['p'])}; {model_short}"
            + (", Hartung–Knapp" if hk else "") + "). ")
    lead += (f"The interval excludes {null:g}, so the combined evidence indicates a real effect. " if sig else
             f"The interval includes {null:g}, so the combined evidence is compatible with no effect. ")
    i2 = fit["i2"]
    level = "low" if i2 < 0.25 else "moderate" if i2 < 0.5 else "substantial" if i2 < 0.75 else "considerable"
    lead += f"Heterogeneity between studies is {level} (I² = {fnum(100 * i2, 3)}%, τ² = {fnum(tau2_show)})"
    if model != "fixed" and k >= 3:
        lead += (f"; a new comparable study would be expected to find a true {what} between "
                 f"{fnum(back(fit['pi'][0]))} and {fnum(back(fit['pi'][1]))} ({cl} prediction interval).")
    else:
        lead += "."
    if model == "fixed" and i2 >= 0.5:
        lead += " With this much heterogeneity a random-effects model is usually more appropriate."
    r.summary(lead)

    if ctx.opt("show_forest", True):
        zc = float(stats.norm.ppf(0.5 + conf / 2))
        models = [(model_name, main)] if model == "fixed" else [(model_name, main), ("Common effect", fx)]
        n_rows = k + len(models) + 1
        fig, ax = new_figure(6.6, max(2.6, 0.3 * n_rows + 1.2))
        ys = np.arange(k, 0, -1) + len(models) + 0.5
        ax.hlines(ys, y - zc * se, y + zc * se, color=DARK, lw=1.2, zorder=2)
        ax.scatter(y, ys, s=30 + 900 * w_main, marker="s", color=COLORS[0], zorder=3, linewidths=0)
        ticks, ticklabels = list(ys), list(labels)
        for mi, (nm, m_) in enumerate(models):
            yy = len(models) - mi
            col = COLORS[1] if mi == 0 else GREY
            ax.fill([m_["lo"], m_["est"], m_["hi"], m_["est"]], [yy, yy + 0.32, yy, yy - 0.32], color=col, zorder=3)
            if mi == 0 and model != "fixed" and np.isfinite(fit["pi"][0]):
                ax.hlines(yy - 0.45, fit["pi"][0], fit["pi"][1], color=col, lw=2.2, zorder=2)
            ticks.append(yy)
            ticklabels.append(nm)
        ax.axvline(0, color="#888888", ls="--", lw=1, zorder=1)
        ax.axvline(main["est"], color=COLORS[1], ls=":", lw=1, zorder=1)
        ax.set_yticks(ticks)
        ax.set_yticklabels([lab if len(lab) <= 34 else lab[:33] + "…" for lab in ticklabels])
        ax.set_ylim(0.2, k + len(models) + 1.2)
        if log:
            lo_x, hi_x = ax.get_xlim()
            cand = [0.001, 0.002, 0.005, 0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 50, 100, 200, 500, 1000]
            tk = [c_ for c_ in cand if lo_x <= math.log(c_) <= hi_x]
            if len(tk) >= 2:
                ax.set_xticks([math.log(c_) for c_ in tk])
                ax.set_xticklabels([f"{c_:g}" for c_ in tk])
            else:
                ax.set_xticklabels([f"{math.exp(v_):.3g}" for v_ in ax.get_xticks()])
            ax.set_xlabel(f"{ecol} (log scale) with {cl} CI")
        else:
            ax.set_xlabel(f"{ecol} with {cl} CI")
        ax.grid(False)
        title = "Forest plot (square area = weight; diamond = pooled estimate"
        title += "; bar below = prediction interval)" if model != "fixed" and np.isfinite(fit["pi"][0]) else ")"
        r.plot(title, fig)
    if ctx.opt("show_funnel", False):
        fig, ax = new_figure(4.8, 3.8)
        ax.scatter(y, se, s=26, color=COLORS[0], zorder=3)
        top = float(se.max()) * 1.08
        zc = float(stats.norm.ppf(0.5 + conf / 2))
        c0 = fx["est"]
        ax.plot([c0, c0 - zc * top], [0, top], color="#888888", ls="--", lw=1)
        ax.plot([c0, c0 + zc * top], [0, top], color="#888888", ls="--", lw=1)
        ax.axvline(c0, color="#888888", lw=1)
        ax.set_ylim(top, 0)
        ax.set_xlabel(("log " if log else "") + ecol)
        ax.set_ylabel("Standard error")
        r.plot(f"Funnel plot (lines: common-effect estimate ± {cl} pseudo-confidence limits)", fig)
        if k < 10:
            r.warn(f"A funnel plot of {k} studies cannot show publication bias reliably; at least about 10 "
                   "studies are needed.")
    return r
