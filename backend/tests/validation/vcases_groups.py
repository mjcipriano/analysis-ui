"""Describing data and comparing two groups: the app (Python) against R."""
from __future__ import annotations

import math

import numpy as np

from vharness import R, app, case, rdata

_R = "R (stats)"


def _sleep():
    d = rdata("sleep")
    a = [e for e, g in zip(d["extra"], d["group"]) if g == "1"]
    b = [e for e, g in zip(d["extra"], d["group"]) if g == "2"]
    return a, b


def _mtcars_mpg():
    d = rdata("mtcars")
    auto = [m for m, a in zip(d["mpg"], d["am"]) if a == 0]
    manual = [m for m, a in zip(d["mpg"], d["am"]) if a == 1]
    return auto, manual


@case("descriptives", "Percentiles, confidence interval, shape and geometric statistics", "independent",
      "R quantile(type = 6), t.test and the standard formulas; R data set airquality (Ozone)")
def airquality(c):
    y = [v for v in rdata("airquality")["Ozone"] if v is not None]
    ref = R("""y <- inp$y; n <- length(y); tt <- t.test(y); m <- mean(y); s <- sd(y); z <- (y - m)
g1 <- (sum(z^3)/n) / (sum(z^2)/n)^1.5; g2 <- (sum(z^4)/n) / (sum(z^2)/n)^2 - 3
out$q <- unname(quantile(y, c(.25, .5, .75), type = 6)); out$ci <- as.numeric(tt$conf.int)
out$sd <- s; out$sem <- s/sqrt(n); out$mean <- m; out$cv <- 100*s/m; out$sum <- sum(y)
out$skew <- g1 * sqrt(n*(n-1))/(n-2); out$kurt <- ((n+1)*g2 + 6) * (n-1)/((n-2)*(n-3))
out$gm <- exp(mean(log(y))); out$gsd <- exp(sd(log(y))); out$gci <- exp(as.numeric(t.test(log(y))$conf.int))""", y=y)
    out = app("descriptives", {"y": y}, columns=["y"], show_cv=True, show_geo=True, show_shape=True, show_sum=True)

    def get(stat):
        return out.row("Descriptive statistics", stat=stat)["g0"]

    c.check("25% percentile", ref["q"][0], get("25% percentile"), 12)
    c.check("Median", ref["q"][1], get("Median"), 12)
    c.check("75% percentile", ref["q"][2], get("75% percentile"), 12)
    for key, stat in (("mean", "Mean"), ("sd", "Std. deviation"), ("sem", "Std. error"), ("cv", "Coefficient"),
                      ("sum", "Sum"), ("skew", "Skewness"), ("kurt", "Excess kurtosis"), ("gm", "Geometric mean"),
                      ("gsd", "Geometric SD")):
        c.check(stat, ref[key], get(stat), 10)
    c.check("95% CI of mean, lower", ref["ci"][0], get("Lower 95% CI of mean"), 10)
    c.check("95% CI of mean, upper", ref["ci"][1], get("Upper 95% CI of mean"), 10)
    c.check("95% CI of geometric mean, lower", ref["gci"][0], get("Lower 95% CI of geo"), 10)
    c.check("95% CI of geometric mean, upper", ref["gci"][1], get("Upper 95% CI of geo"), 10)


_NORMALITY = """y <- inp$y; n <- length(y)
s <- shapiro.test(y); out$sw <- unname(s$statistic); out$swp <- s$p.value
a <- nortest::ad.test(y); out$ad <- unname(a$statistic) * (1 + 0.75/n + 2.25/n^2); out$adp <- a$p.value
out$ks <- unname(nortest::lillie.test(y)$statistic); out$ksp <- nortest::lillie.test(y)$p.value
# D'Agostino, Belanger & D'Agostino (1990), written out
z <- y - mean(y); b1 <- (sum(z^3)/n)/(sum(z^2)/n)^1.5; b2 <- (sum(z^4)/n)/(sum(z^2)/n)^2
Y <- b1*sqrt((n+1)*(n+3)/(6*(n-2))); beta <- 3*(n^2+27*n-70)*(n+1)*(n+3)/((n-2)*(n+5)*(n+7)*(n+9))
W2 <- -1+sqrt(2*(beta-1)); delta <- 1/sqrt(log(sqrt(W2))); al <- sqrt(2/(W2-1))
Z1 <- delta*log(Y/al+sqrt((Y/al)^2+1))
Eb <- 3*(n-1)/(n+1); Vb <- 24*n*(n-2)*(n-3)/((n+1)^2*(n+3)*(n+5)); x <- (b2-Eb)/sqrt(Vb)
sb <- 6*(n^2-5*n+2)/((n+7)*(n+9))*sqrt(6*(n+3)*(n+5)/(n*(n-2)*(n-3)))
A <- 6+8/sb*(2/sb+sqrt(1+4/sb^2))
Z2 <- ((1-2/(9*A))-((1-2/A)/(1+x*sqrt(2/(A-4))))^(1/3))/sqrt(2/(9*A))
out$k2 <- Z1^2+Z2^2; out$k2p <- pchisq(Z1^2+Z2^2, 2, lower.tail = FALSE)"""


def _normality(c, y):
    ref = R(_NORMALITY, y=y)
    out = app("normality", {"y": y}, columns=["y"])

    def row(test):
        return out.row("Normality tests", test=test)

    c.check("Shapiro–Wilk W", ref["sw"], row("Shapiro")["stat"], 7)
    c.check("Shapiro–Wilk P", ref["swp"], row("Shapiro")["p"], 5)
    c.check("Anderson–Darling A²*", ref["ad"], row("Anderson")["stat"], 9)
    c.check("Anderson–Darling P", ref["adp"], row("Anderson")["p"], 9)
    c.check("D'Agostino–Pearson K²", ref["k2"], row("D'Agostino")["stat"], 9)
    c.check("D'Agostino–Pearson P", ref["k2p"], row("D'Agostino")["p"], 9)
    c.check("Lilliefors D", ref["ks"], row("Kolmogorov")["stat"], 10)
    c.check("Lilliefors P (approximation)", ref["ksp"], row("Kolmogorov")["p"], abs_tol=0.01,
            note="both are approximations from different tables")


@case("normality", "Normality tests, skewed data", "independent",
      "R shapiro.test, nortest::ad.test and lillie.test, D'Agostino–Pearson formulas; R data set airquality")
def ozone(c):
    _normality(c, [v for v in rdata("airquality")["Ozone"] if v is not None])


@case("normality", "Normality tests, near-Gaussian data", "independent",
      "as above; R data set trees (Height)")
def trees(c):
    _normality(c, rdata("trees")["Height"])


@case("outliers", "Grubbs' test, Tukey fences and robust Z score", "independent",
      "written out in R from the published formulas; R data set rivers")
def rivers(c):
    y = [float(v) for v in R("out$y <- datasets::rivers")["y"]]
    ref = R("""y <- inp$y; n <- length(y); G <- max(abs(y-mean(y)))/sd(y); t2 <- n*(n-2)*G^2/((n-1)^2-n*G^2)
out$G <- G; out$p <- min(1, 2*n*pt(sqrt(t2), n-2, lower.tail = FALSE))
tc <- qt(0.05/(2*n), n-2, lower.tail = FALSE); out$crit <- (n-1)/sqrt(n)*sqrt(tc^2/(n-2+tc^2))
q <- quantile(y, c(.25,.75), type = 6); k <- 1.5*diff(q)
out$tukey <- sum(y < q[1]-k | y > q[2]+k)
out$mad <- sum(abs(0.6745*(y-median(y))/mad(y, constant = 1)) > 3.5)""", y=y)
    out = app("outliers", {"y": y}, columns=["y"], method="grubbs")
    row = out.rows("Outliers found")[0]
    c.check("Grubbs G", ref["G"], row["stat"], 12)
    c.check("Grubbs critical value (α = 0.05)", ref["crit"], row["crit"], 10)
    c.check("Grubbs P", ref["p"], row["p"], 9)
    c.check("Number beyond Tukey fences", ref["tukey"],
            app("outliers", {"y": y}, columns=["y"], method="tukey").rows("Outlier summary")[0]["n_out"], 15)
    c.check("Number with |modified Z| > 3.5", ref["mad"],
            app("outliers", {"y": y}, columns=["y"], method="mad").rows("Outlier summary")[0]["n_out"], 15)


@case("outliers", "Generalized ESD test", "independent",
      "scikit-posthocs outliers_gesd (independent implementation); R data set rivers")
def gesd(c):
    import scikit_posthocs as ph
    y = np.array(R("out$y <- datasets::rivers")["y"], float)
    out = app("outliers", {"y": y.tolist()}, columns=["y"], method="gesd", max_outliers=10)
    mask = ph.outliers_gesd(y, outliers=10, hypo=True, alpha=0.05)
    got = sorted(r["value"] for r in out.rows("Outliers found"))
    want = sorted(y[mask].tolist())
    c.check("Number of outliers", len(want), len(got), 15)
    c.check("The outlying values", ",".join(f"{v:g}" for v in want), ",".join(f"{v:g}" for v in got))


@case("frequency", "Histogram counts", "independent", "R cut() and table(); R data set faithful (eruptions)")
def faithful(c):
    y = rdata("faithful")["eruptions"]
    ref = R("""b <- seq(1.5, 5.5, 0.5); out$n <- as.numeric(table(cut(inp$y, b, right = FALSE, include.lowest = TRUE)))
out$cum <- cumsum(out$n)/length(inp$y)""", y=y)
    out = app("frequency", {"y": y}, columns=["y"], bin_width=0.5, bin_start=1.5)
    c.each("Count in bin", ref["n"], [r["g0"] for r in out.rows("Frequency")], 15)
    out = app("frequency", {"y": y}, columns=["y"], bin_width=0.5, bin_start=1.5, tabulate="fraction",
              cumulative=True)
    c.each("Cumulative fraction", ref["cum"], [r["g0"] for r in out.rows("Cumulative")], 12)


@case("one_sample", "One-sample t test and Wilcoxon signed-rank test", "independent",
      "R t.test and wilcox.test; R data set women (height) and a sample without ties")
def one_sample(c):
    y = rdata("trees")["Volume"]
    y = [v + i * 1e-4 for i, v in enumerate(y)]          # remove ties so that both use the exact distribution
    ref = R("""t <- t.test(inp$y, mu = 25); w <- wilcox.test(inp$y, mu = 25, exact = TRUE, conf.int = TRUE)
out$t <- unname(t$statistic); out$df <- unname(t$parameter); out$p <- t$p.value; out$ci <- as.numeric(t$conf.int) - 25
out$V <- unname(w$statistic); out$wp <- w$p.value; out$hl <- unname(w$estimate); out$wci <- as.numeric(w$conf.int)""",
            y=y)
    out = app("one_sample", {"y": y}, columns=["y"], mu=25)
    t = out.rows("One-sample t test")[0]
    c.check("t", ref["t"], t["t"], 11)
    c.check("df", ref["df"], t["df"], 15)
    c.check("P", ref["p"], t["p"], 9)
    c.check("CI of difference, lower", ref["ci"][0], t["lo"], 9)
    c.check("CI of difference, upper", ref["ci"][1], t["hi"], 9)
    w = out.rows("Wilcoxon")[0]
    c.check("Sum of positive ranks (V)", ref["V"], w["t_pos"], 15)
    c.check("Exact P", ref["wp"], w["p"], 12)
    c.check("Pseudo-median", ref["hl"], w["hl"], 7, note="R finds it by root search")
    c.check("CI of pseudo-median, lower", ref["wci"][0], w["lo"], 7)
    c.check("CI of pseudo-median, upper", ref["wci"][1], w["hi"], 7)


_T2 = """t <- t.test(inp$b, inp$a, var.equal = inp$eq)
out$t <- unname(t$statistic); out$df <- unname(t$parameter); out$p <- t$p.value
out$ci <- as.numeric(t$conf.int); out$diff <- mean(inp$b) - mean(inp$a)
f <- var.test(inp$a, inp$b); out$F <- max(f$statistic, 1/f$statistic); out$Fp <- f$p.value
sp <- sqrt(((length(inp$a)-1)*var(inp$a) + (length(inp$b)-1)*var(inp$b))/(length(inp$a)+length(inp$b)-2))
out$d <- out$diff/sp"""


def _unpaired(c, a, b, welch: bool, out):
    ref = R(_T2, a=a, b=b, eq=not welch)
    t, e = out.rows("Unpaired t test")[0], out.rows("How big")[0]
    c.check("t", ref["t"], t["t"], 11)
    c.check("df", ref["df"], t["df"], 11)
    c.check("P", ref["p"], t["p"], 9)
    c.check("Difference of means", ref["diff"], e["diff"], 11)
    c.check("95% CI lower", ref["ci"][0], e["lo"], 9)
    c.check("95% CI upper", ref["ci"][1], e["hi"], 9)
    c.check("Cohen's d", ref["d"], e["d"], 11)
    ft = out.rows("F test")[0]
    c.check("F test: F", ref["F"], ft["f"], 11)
    c.check("F test: P", ref["Fp"], ft["p"], 9)


@case("ttest_unpaired", "Welch's t test", "independent", "R t.test and var.test; R data set mtcars (mpg by am)")
def welch(c):
    a, b = _mtcars_mpg()
    _unpaired(c, a, b, True, app("ttest_unpaired", {"a": a, "b": b}, columns=["a", "b"], test="welch"))


@case("ttest_unpaired", "Student's t test", "independent", "R t.test(var.equal = TRUE); R data set sleep")
def student(c):
    a, b = _sleep()
    _unpaired(c, a, b, False, app("ttest_unpaired", {"a": a, "b": b}, columns=["a", "b"], test="student"))


@case("ttest_unpaired", "Welch's t test from mean, SD and N", "independent",
      "R t.test on the raw values; R data set mtcars")
def from_summary(c):
    a, b = _mtcars_mpg()
    data = {"g": ["auto", "manual"], "mean": [float(np.mean(a)), float(np.mean(b))],
            "sd": [float(np.std(a, ddof=1)), float(np.std(b, ddof=1))], "n": [len(a), len(b)]}
    out = app("ttest_unpaired", data, layout="summary", group="g", mean="mean", error="sd", n="n")
    _unpaired(c, a, b, True, out)


@case("mann_whitney", "Mann–Whitney test (exact)", "independent",
      "R wilcox.test(exact = TRUE, conf.int = TRUE); Hollander & Wolfe permeability data as printed in ?wilcox.test")
def permeability(c):
    a = [1.15, 0.88, 0.90, 0.74, 1.21]                       # x, y of the ?wilcox.test example
    b = [0.80, 0.83, 1.89, 1.04, 1.45, 1.38, 1.91, 1.64, 0.73, 1.46]
    ref = R("""w <- wilcox.test(inp$b, inp$a, exact = TRUE, conf.int = TRUE)
W <- unname(w$statistic); out$U <- min(W, length(inp$a)*length(inp$b) - W)
out$p <- w$p.value; out$hl <- unname(w$estimate); out$ci <- as.numeric(w$conf.int)""", a=a, b=b)
    out = app("mann_whitney", {"a": a, "b": b}, columns=["a", "b"])
    u, hl = out.rows("Mann–Whitney test")[0], out.rows("Difference between medians")[0]
    c.check("U", ref["U"], u["u"], 15)
    c.check("Exact P", ref["p"], u["p"], 12)
    c.check("Hodges–Lehmann shift", ref["hl"], hl["hl"], 12)
    c.check("CI lower", ref["ci"][0], hl["lo"], 12)
    c.check("CI upper", ref["ci"][1], hl["hi"], 12)


@case("mann_whitney", "Mann–Whitney test with ties (normal approximation)", "independent",
      "R wilcox.test(exact = FALSE, correct = TRUE); R data set mtcars")
def ties(c):
    a, b = _mtcars_mpg()
    ref = R("""w <- wilcox.test(inp$b, inp$a, exact = FALSE, correct = TRUE); out$p <- w$p.value""", a=a, b=b)
    out = app("mann_whitney", {"a": a, "b": b}, columns=["a", "b"])
    c.check("P", ref["p"], out.rows("Mann–Whitney test")[0]["p"], 11)


@case("ttest_paired", "Paired t test and ratio paired t test", "independent", "R t.test(paired = TRUE); R data set sleep")
def sleep_paired(c):
    a, b = _sleep()
    ref = R("""t <- t.test(inp$b, inp$a, paired = TRUE); out$t <- unname(t$statistic); out$p <- t$p.value
out$ci <- as.numeric(t$conf.int); out$m <- unname(t$estimate)
r <- t.test(log10(inp$y), log10(inp$x), paired = TRUE); out$rt <- unname(r$statistic); out$rp <- r$p.value
out$gm <- 10^unname(r$estimate); out$rci <- 10^as.numeric(r$conf.int); out$r <- cor(inp$a, inp$b)""",
            a=a, b=b, x=[v + 5 for v in a], y=[v + 5 for v in b])
    out = app("ttest_paired", {"a": a, "b": b}, columns=["a", "b"])
    t, e = out.rows("Paired t test")[0], out.rows("How big")[0]
    c.check("t", ref["t"], t["t"], 11)
    c.check("P", ref["p"], t["p"], 9)
    c.check("Mean of differences", ref["m"], e["mean"], 11)
    c.check("95% CI lower", ref["ci"][0], e["lo"], 9)
    c.check("95% CI upper", ref["ci"][1], e["hi"], 9)
    c.check("Pairing: r", ref["r"], out.rows("How effective")[0]["r"], 11)
    out = app("ttest_paired", {"a": [v + 5 for v in a], "b": [v + 5 for v in b]}, columns=["a", "b"], test="ratio")
    t, e = out.rows("Ratio")[0] if out.tables("Ratio") else out.tables("")[0]["rows"][0], out.rows("How big")[0]
    c.check("Ratio test: t", ref["rt"], t["t"], 11)
    c.check("Ratio test: P", ref["rp"], t["p"], 9)
    c.check("Geometric mean ratio", ref["gm"], e["gm"], 11)
    c.check("Ratio 95% CI lower", ref["rci"][0], e["gm_lo"], 9)
    c.check("Ratio 95% CI upper", ref["rci"][1], e["gm_hi"], 9)


@case("wilcoxon_paired", "Wilcoxon matched-pairs signed-rank test (exact)", "independent",
      "R wilcox.test(paired = TRUE); Hamilton depression scores as printed in ?wilcox.test")
def depression(c):
    x = [1.83, 0.50, 1.62, 2.48, 1.68, 1.88, 1.55, 3.06, 1.30]
    y = [0.878, 0.647, 0.598, 2.05, 1.06, 1.29, 1.06, 3.14, 1.29]
    ref = R("""w <- wilcox.test(inp$y, inp$x, paired = TRUE, exact = TRUE, conf.int = TRUE)
out$V <- unname(w$statistic); out$p <- w$p.value; out$hl <- unname(w$estimate); out$ci <- as.numeric(w$conf.int)""",
            x=x, y=y)
    out = app("wilcoxon_paired", {"before": x, "after": y}, columns=["before", "after"])
    t, e = out.rows("Wilcoxon")[0], out.rows("Median of differences")[0]
    c.check("Sum of positive ranks (V)", ref["V"], t["t_pos"], 15)
    c.check("Exact P", ref["p"], t["p"], 12)
    c.check("Hodges–Lehmann estimate", ref["hl"], e["hl"], 12)
    c.check("CI lower", ref["ci"][0], e["hl_lo"], 12)
    c.check("CI upper", ref["ci"][1], e["hl_hi"], 12)


@case("ks_two_sample", "Two-sample Kolmogorov–Smirnov test", "independent", "R ks.test(exact = TRUE); R data set sleep")
def ks(c):
    d = rdata("trees")
    a, b = [v + 0.001 * i for i, v in enumerate(d["Height"][:15])], [v + 0.0005 * i for i, v in enumerate(d["Height"][15:])]
    ref = R("k <- ks.test(inp$a, inp$b, exact = TRUE); out$d <- unname(k$statistic); out$p <- k$p.value", a=a, b=b)
    row = app("ks_two_sample", {"a": a, "b": b}, columns=["a", "b"]).rows("Kolmogorov")[0]
    c.check("D", ref["d"], row["d"], 12)
    c.check("Exact P", ref["p"], row["p"], 10)


@case("multiple_ttests", "Multiple t tests with correction", "independent",
      "R t.test per variable, p.adjust; R data set iris (versicolor vs virginica)")
def iris(c):
    d = rdata("iris")
    keep = [i for i, s in enumerate(d["Species"]) if s != "setosa"]
    vars_ = ["Sepal.Length", "Sepal.Width", "Petal.Length", "Petal.Width"]
    data = {v: [d[v][i] for i in keep] for v in vars_}
    data["Species"] = [d["Species"][i] for i in keep]
    ref = R("""d <- datasets::iris; d <- d[d$Species != 'setosa', ]; d$Species <- droplevels(d$Species)
p <- sapply(names(d)[1:4], function(v) t.test(d[[v]] ~ d$Species)$p.value)
s <- sapply(names(d)[1:4], function(v) t.test(d[[v]] ~ d$Species, var.equal = TRUE)$p.value)
out$p <- unname(p); out$s <- unname(s); out$bh <- unname(p.adjust(p, 'BH')); out$by <- unname(p.adjust(p, 'BY'))
out$bonf <- unname(p.adjust(p, 'bonferroni')); o <- order(p); m <- length(p)
hs <- pmin(1, cummax(1 - (1 - p[o])^(m - seq_len(m) + 1))); hs[o] <- hs; out$hs <- unname(hs)""")
    for method, key, label in (("fdr_bh", "bh", "Benjamini–Hochberg q"), ("fdr_by", "by", "Benjamini–Yekutieli q"),
                               ("bonferroni", "bonf", "Bonferroni P"), ("holm-sidak", "hs", "Holm–Šidák P")):
        rows = app("multiple_ttests", data, variables=vars_, group="Species", correction=method).rows("Multiple")
        c.each(label, ref[key], [r["adj"] for r in rows], 9)
    c.each("Welch P", ref["p"], [r["p"] for r in rows], 9)
    rows = app("multiple_ttests", data, variables=vars_, group="Species", test="student").rows("Multiple")
    c.each("Student P", ref["s"], [r["p"] for r in rows], 9)


@case("equivalence_test", "Two one-sided tests (Welch and paired)", "independent",
      "R t.test against each margin; R data sets mtcars and sleep")
def tost(c):
    a, b = _mtcars_mpg()
    sa, sb = _sleep()
    ref = R("""out$lo <- t.test(inp$b, inp$a, mu = -10, alternative = 'greater')$p.value
out$hi <- t.test(inp$b, inp$a, mu = 10, alternative = 'less')$p.value
out$ci90 <- as.numeric(t.test(inp$b, inp$a, conf.level = 0.90)$conf.int)
out$plo <- t.test(inp$sb, inp$sa, paired = TRUE, mu = -2, alternative = 'greater')$p.value
out$phi <- t.test(inp$sb, inp$sa, paired = TRUE, mu = 2, alternative = 'less')$p.value""",
            a=a, b=b, sa=sa, sb=sb)
    out = app("equivalence_test", {"a": a, "b": b}, columns=["a", "b"], margin=10)
    e = out.rows("Difference between")[0]
    c.check("90% CI lower", ref["ci90"][0], e["lo90"], 10)
    c.check("90% CI upper", ref["ci90"][1], e["hi90"], 10)
    c.check("P against lower margin", ref["lo"], out.row("Equivalence test", test="Difference is above")["p"], 9)
    c.check("P against upper margin", ref["hi"], out.row("Equivalence test", test="Difference is below")["p"], 9)
    out = app("equivalence_test", {"a": sa, "b": sb}, columns=["a", "b"], design="paired", margin=2)
    c.check("Paired: P against lower margin", ref["plo"],
            out.row("Equivalence test", test="Difference is above")["p"], 9)
    c.check("Paired: P against upper margin", ref["phi"],
            out.row("Equivalence test", test="Difference is below")["p"], 9)


@case("bayes_ttest", "JZS Bayes factor", "independent",
      "Rouder et al. (2009) eq. 1 integrated in R with integrate(); R data set sleep")
def jzs(c):
    a, b = _sleep()
    ref = R("""jzs <- function(t, n, df, r) {
  f <- function(g) (1 + n*g*r^2)^(-0.5) * (1 + t^2/((1 + n*g*r^2)*df))^(-(df+1)/2) *
                   (2*pi)^(-0.5) * g^(-1.5) * exp(-1/(2*g))
  integrate(f, 0, Inf, rel.tol = 1e-12)$value / (1 + t^2/df)^(-(df+1)/2) }
two <- t.test(inp$b, inp$a, var.equal = TRUE); n <- length(inp$a)*length(inp$b)/(length(inp$a)+length(inp$b))
pair <- t.test(inp$b, inp$a, paired = TRUE); m <- length(inp$a)
for (r in c(0.5, sqrt(2)/2, 1, sqrt(2))) out$two <- c(out$two, jzs(unname(two$statistic), n, unname(two$parameter), r))
out$paired <- jzs(unname(pair$statistic), m, m - 1, sqrt(2)/2)""", a=a, b=b)
    out = app("bayes_ttest", {"a": a, "b": b}, columns=["a", "b"])
    c.each("BF10 for r = 0.5, 0.707, 1, 1.41", ref["two"], [r["bf10"] for r in out.rows("Robustness")], 7)
    out = app("bayes_ttest", {"a": a, "b": b}, columns=["a", "b"], design="paired")
    c.check("BF10, paired", ref["paired"], out.rows("Bayes factor")[0]["bf10"], 7)
