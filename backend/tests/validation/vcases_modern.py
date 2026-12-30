"""qPCR, estimation statistics, meta-analysis, circular statistics."""
from __future__ import annotations

import itertools
import math

import numpy as np
from scipy import stats

from vharness import R, app, case, rdata


def _qpcr():
    """A small two-gene, three-group experiment with duplicate wells."""
    ct = {"ctl": [(18.1, 25.2), (18.4, 25.9), (17.9, 24.8), (18.2, 25.5)],
          "lo": [(18.0, 24.1), (18.3, 24.6), (18.1, 23.9), (17.8, 24.0)],
          "hi": [(18.2, 22.8), (18.0, 22.1), (18.5, 23.4), (18.1, 22.6)]}
    data = {"ct": [], "gene": [], "sample": [], "group": []}
    for group, samples in ct.items():
        for i, (ref, target) in enumerate(samples):
            for gene, value in (("GAPDH", ref), ("IL6", target)):
                for offset in (-0.06, 0.06):
                    data["ct"].append(round(value + offset, 3))
                    data["gene"].append(gene)
                    data["sample"].append(f"{group}{i}")
                    data["group"].append(group)
    dct = {g: [t - r for r, t in s] for g, s in ct.items()}
    return data, dct


@case("qpcr_ddct", "ΔΔCt fold changes with Welch t tests and with Dunnett comparisons", "independent",
      "the Livak & Schmittgen (2001) calculation written out in R; R t.test and multcomp::glht")
def qpcr(c):
    data, dct = _qpcr()
    ref = R("""ctl <- inp$ctl; for (g in c('lo', 'hi')) { x <- inp[[g]]
t <- t.test(x, ctl); d <- mean(x) - mean(ctl); out[[g]] <- c(d, 2^-d, t$p.value, 2^-t$conf.int[2], 2^-t$conf.int[1]) }
y <- c(ctl, inp$lo, inp$hi); f <- factor(rep(c('ctl', 'lo', 'hi'), each = 4), levels = c('ctl', 'lo', 'hi'))
set.seed(1); m <- multcomp::glht(aov(y ~ f), linfct = multcomp::mcp(f = 'Dunnett'))
out$dp <- as.numeric(summary(m)$test$pvalues)""", **dct)
    out = app("qpcr_ddct", data, ct="ct", gene="gene", sample="sample", group="group", ref_genes="GAPDH",
              control="ctl", test="welch")
    for g in ("lo", "hi"):
        row = out.row("Relative expression", group=g)
        for i, (key, label) in enumerate((("ddct", "ΔΔCt"), ("fc", "fold change"), ("p", "Welch P"),
                                          ("lo", "CI lower"), ("hi", "CI upper"))):
            c.check(f"{g}: {label}", ref[g][i], row[key], 9)
    out = app("qpcr_ddct", data, ct="ct", gene="gene", sample="sample", group="group", ref_genes="GAPDH",
              control="ctl", test="anova")
    for i, g in enumerate(("lo", "hi")):
        c.check(f"{g}: Dunnett P", ref["dp"][i], out.row("Relative expression", group=g)["p"], abs_tol=1e-3,
                note="both integrate numerically")


@case("estimation_stats", "Effect sizes, permutation P value and bootstrap interval", "independent",
      "NumPy formulas and complete enumeration of the permutations; boot::boot.ci (BCa) for the interval")
def estimation(c):
    a = [4.1, 5.2, 3.9, 4.8, 5.0, 4.4, 4.6]
    b = [5.3, 6.1, 4.9, 5.8, 6.4, 5.1, 5.7]
    data = {"a": a, "b": b}
    diff = np.mean(b) - np.mean(a)
    sp = math.sqrt((np.var(a, ddof=1) + np.var(b, ddof=1)) / 2)
    pooled = np.array(a + b)
    n = len(a)
    perm = [pooled[list(set(range(2 * n)) - set(i))].mean() - pooled[list(i)].mean()
            for i in itertools.combinations(range(2 * n), n)]
    p = np.mean(np.abs(perm) >= abs(diff) - 1e-12)
    out = app("estimation_stats", data, columns=["a", "b"], resamples=20000)
    row = out.rows("Effect sizes")[0]
    c.check("Mean difference", diff, row["est"], 12)
    c.check("Exact permutation P", p, row["p"], 10)
    ref = R("""library(boot); d <- data.frame(y = c(inp$a, inp$b), g = factor(rep(1:2, each = length(inp$a))))
set.seed(1); o <- boot(d, function(d, i) { x <- d[i, ]; mean(x$y[x$g == 2]) - mean(x$y[x$g == 1]) }, R = 200000,
                       strata = d$g)
out$ci <- boot.ci(o, type = 'bca')$bca[4:5]""", a=a, b=b)
    width = ref["ci"][1] - ref["ci"][0]
    c.check("BCa bootstrap CI lower", ref["ci"][0], row["lo"], abs_tol=0.05 * width,
            note="random resampling: agreement within 5% of the interval width")
    c.check("BCa bootstrap CI upper", ref["ci"][1], row["hi"], abs_tol=0.05 * width, note="random resampling")
    g = app("estimation_stats", data, columns=["a", "b"], effect="hedges_g", resamples=2000).rows("Effect sizes")[0]
    c.check("Hedges' g (approximate correction)", diff / sp * (1 - 3 / (4 * (2 * n - 2) - 1)), g["est"], 12)


@case("meta_analysis", "Fixed-effect, random-effects and Hartung–Knapp results of metafor", "published",
      "Input data and output of the R package metafor shipped with statsmodels "
      "(statsmodels/stats/tests/results/results_meta.py)")
def metafor(c):
    from statsmodels.stats.tests.results import results_meta
    data = {"y": np.asarray(results_meta.exk1_metafor.yi, float).tolist(),
            "se": np.sqrt(np.asarray(results_meta.exk1_metafor.vi, float)).tolist()}
    for model, hk, label, r in (("dl", False, "DerSimonian–Laird", results_meta.exk1_dl),
                                ("dl", True, "Hartung–Knapp", results_meta.exk1_dl_hksj),
                                ("fixed", False, "Common effect", results_meta.exk1_fe)):
        out = app("meta_analysis", data, effect="y", se="se", model=model, hartung_knapp=hk)
        row = out.rows("Pooled estimate")[0]
        c.check(f"{label}: estimate", float(r.b), row["est"], 11)
        c.check(f"{label}: CI lower", float(r.ci_lb), row["lo"], 11)
        c.check(f"{label}: CI upper", float(r.ci_ub), row["hi"], 11)
        c.check(f"{label}: z or t", float(r.zval), row["stat"], 11)
    out = app("meta_analysis", data, effect="y", se="se", model="dl")
    het, r = out.rows("Heterogeneity")[0], results_meta.exk1_dl
    c.check("Cochran's Q", float(r.QE), het["q"], 11)
    c.check("τ²", float(r.tau2), het["tau2"], 11)
    c.check("I²", float(r.I2) / 100, het["i2"], 11)
    c.check("H²", float(r.H2), het["h2"], 11)


@case("meta_analysis", "REML and DerSimonian–Laird estimates", "independent",
      "statsmodels combine_effects; the REML log-likelihood maximised in R; R data set of eight schools (Rubin 1981)")
def eight_schools(c):
    from statsmodels.stats.meta_analysis import combine_effects
    y = [28.0, 8.0, -3.0, 7.0, -1.0, 1.0, 18.0, 12.0]
    se = [15.0, 10.0, 16.0, 11.0, 9.0, 11.0, 10.0, 18.0]
    y = [v * 2 for v in y]                                  # doubled so that τ² is clearly above zero
    v = [s * s for s in se]
    ref = combine_effects(np.array(y), np.array(v), method_re="chi2", use_t=False)
    reml = R("""y <- inp$y; v <- inp$v
ll <- function(t2) { w <- 1/(v+t2); m <- sum(w*y)/sum(w); -0.5*(sum(log(v+t2)) + log(sum(w)) + sum(w*(y-m)^2)) }
t2 <- optimize(ll, c(0, 5000), maximum = TRUE, tol = 1e-10)$maximum; w <- 1/(v+t2)
out$t2 <- t2; out$est <- sum(w*y)/sum(w); out$se <- sqrt(1/sum(w))""", y=y, v=v)
    data = {"y": y, "se": se}
    out = app("meta_analysis", data, effect="y", se="se", model="dl")
    c.check("DL estimate", ref.mean_effect_re, out.rows("Pooled estimate")[0]["est"], 10)
    c.check("DL τ²", ref.tau2, out.rows("Heterogeneity")[0]["tau2"], 10)
    out = app("meta_analysis", data, effect="y", se="se", model="reml")
    c.check("REML τ²", reml["t2"], out.rows("Heterogeneity")[0]["tau2"], 5)
    c.check("REML estimate", reml["est"], out.rows("Pooled estimate")[0]["est"], 7)


@case("circular_stats", "Mean direction, resultant length, Rayleigh and Watson–Williams tests", "independent",
      "SciPy circmean and circstd; test formulas of Zar (2010) written out in NumPy")
def circular(c):
    a = [10, 20, 35, 50, 355, 15, 40, 28]
    b = [80, 95, 100, 120, 70, 88, 110, 92]
    out = app("circular_stats", {"a": [float(v) for v in a], "b": [float(v) for v in b]}, columns=["a", "b"])
    rows = out.rows("Circular descriptive")
    ray = out.rows("Rayleigh")
    Rs = []
    for i, x in enumerate((a, b)):
        rad = np.radians(x)
        z = np.exp(1j * rad).sum()
        n, Rn = len(x), abs(z)
        Rs.append(Rn)
        c.check(f"Mean direction, group {i + 1}", stats.circmean(x, high=360, low=0), rows[i]["mean"], 11)
        c.check(f"Resultant length R, group {i + 1}", Rn / n, rows[i]["R"], 11)
        c.check(f"Circular SD, group {i + 1}", stats.circstd(x, high=360, low=0), rows[i]["sd"], 10)
        c.check(f"Rayleigh z, group {i + 1}", Rn ** 2 / n, ray[i]["z"], 11)
        c.check(f"Rayleigh P, group {i + 1}",
                math.exp(math.sqrt(1 + 4 * n + 4 * (n * n - Rn * Rn)) - (1 + 2 * n)), ray[i]["p"], 9)
    N = len(a) + len(b)
    total = abs(np.exp(1j * np.radians(a + b)).sum())
    rw = sum(Rs) / N
    # concentration from r_w: solve I1(k)/I0(k) = r_w
    from scipy import optimize, special
    kappa = optimize.brentq(lambda k: special.ive(1, k) / special.ive(0, k) - rw, 1e-6, 1e4, xtol=1e-12)
    F = (1 + 3 / (8 * kappa)) * (N - 2) * (sum(Rs) - total) / (N - sum(Rs))
    ww = out.rows("Watson–Williams")[0]
    c.check("Watson–Williams F", F, ww["F"], 9)
    c.check("Watson–Williams P", stats.f.sf(F, 1, N - 2), ww["p"], 8)
