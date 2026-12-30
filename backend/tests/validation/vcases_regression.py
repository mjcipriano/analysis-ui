"""Correlation, regression and curve fitting.

Analyses the app runs in Python are compared with R; analyses it runs in R are
compared with statsmodels / lifelines."""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf
from scipy import optimize, stats

from vharness import R, app, case, rdata


@case("correlation", "Pearson, Spearman and Kendall correlation", "independent", "R cor.test; R data set mtcars")
def cor(c):
    d = rdata("mtcars")
    x, y = d["wt"], d["mpg"]
    x2, y2 = [1.2, 3.4, 2.2, 5.1, 4.0, 6.3, 7.7, 5.9], [2.0, 2.9, 3.5, 4.1, 6.2, 5.5, 8.0, 7.1]
    ref = R("""p <- cor.test(inp$x, inp$y); out$r <- unname(p$estimate); out$p <- p$p.value; out$ci <- as.numeric(p$conf.int)
s <- suppressWarnings(cor.test(inp$x2, inp$y2, method = 'spearman')); out$rho <- unname(s$estimate); out$sp <- s$p.value
k <- cor.test(inp$x2, inp$y2, method = 'kendall'); out$tau <- unname(k$estimate); out$kp <- k$p.value
m <- suppressWarnings(cor.test(inp$x, inp$y, method = 'spearman', exact = FALSE)); out$mrho <- unname(m$estimate)
out$mp <- m$p.value""", x=x, y=y, x2=x2, y2=y2)
    row = app("correlation", {"wt": x, "mpg": y}, variables=["wt", "mpg"]).rows("Pearson")[0]
    c.check("Pearson r", ref["r"], row["r"], 12)
    c.check("Pearson P", ref["p"], row["p"], 9)
    c.check("Pearson CI lower", ref["ci"][0], row["lo"], 9)
    c.check("Pearson CI upper", ref["ci"][1], row["hi"], 9)
    row = app("correlation", {"a": x2, "b": y2}, variables=["a", "b"], method="spearman").rows("Spearman")[0]
    c.check("Spearman ρ (small n)", ref["rho"], row["r"], 12)
    c.check("Spearman exact P", ref["sp"], row["p"], 9)
    row = app("correlation", {"a": x2, "b": y2}, variables=["a", "b"], method="kendall").rows("Kendall")[0]
    c.check("Kendall τ", ref["tau"], row["r"], 12)
    c.check("Kendall exact P", ref["kp"], row["p"], 9)
    row = app("correlation", {"wt": x, "mpg": y}, variables=["wt", "mpg"], method="spearman").rows("Spearman")[0]
    c.check("Spearman ρ (ties)", ref["mrho"], row["r"], 12)
    c.check("Spearman P (ties)", ref["mp"], row["p"], 9)


@case("linear_regression", "Simple linear regression and comparison of lines", "independent",
      "R lm, predict and anova; R data sets ToothGrowth and iris")
def tooth(c):
    d = rdata("ToothGrowth")
    ref = R("""d <- datasets::ToothGrowth; m <- lm(len ~ dose, d); s <- summary(m)
out$coef <- unname(coef(m)); out$se <- unname(s$coefficients[, 2]); ci <- confint(m); out$lo <- unname(ci[, 1])
out$hi <- unname(ci[, 2]); out$r2 <- s$r.squared; out$syx <- s$sigma
p <- predict(m, data.frame(dose = 1.5), interval = 'confidence'); q <- predict(m, data.frame(dose = 1.5), interval = 'prediction')
out$y <- c(p, q[2:3])
i <- droplevels(datasets::iris[datasets::iris$Species != 'setosa', ]); out$x <- i$Sepal.Length; out$y2 <- i$Sepal.Width
out$g <- as.character(i$Species)
full <- lm(Sepal.Width ~ Sepal.Length * Species, i); par <- lm(Sepal.Width ~ Sepal.Length + Species, i)
one <- lm(Sepal.Width ~ Sepal.Length, i)
a <- anova(par, full); out$fs <- a$F[2]; out$ps <- a[2, 'Pr(>F)']
b <- anova(one, par); out$fe <- b$F[2]; out$pe <- b[2, 'Pr(>F)']""")
    out = app("linear_regression", {"dose": d["dose"], "len": d["len"]}, x="dose", y="len", interp_x="1.5")
    best, se = out.rows("Best-fit values")[0], out.rows("Standard errors")[0]
    c.check("Intercept", ref["coef"][0], best["inter"], 11)
    c.check("Slope", ref["coef"][1], best["slope"], 11)
    c.check("SE of intercept", ref["se"][0], se["se_inter"], 11)
    c.check("SE of slope", ref["se"][1], se["se_slope"], 11)
    c.check("Intercept CI lower", ref["lo"][0], se["inter_lo"], 10)
    c.check("Slope CI upper", ref["hi"][1], se["slope_hi"], 10)
    c.check("R²", ref["r2"], out.rows("Goodness of fit")[0]["r2"], 11)
    c.check("Sy.x", ref["syx"], out.rows("Goodness of fit")[0]["syx"], 11)
    row = out.rows("Interpolated values")[0]
    for i, key in enumerate(("y", "lo", "hi", "plo", "phi")):
        c.check(f"At dose 1.5: {key}", ref["y"][i], row[key], 10)
    out = app("linear_regression", {"x": ref["x"], "y": ref["y2"], "species": ref["g"]}, x="x", y="y",
              group="species")
    q = out.rows("Are the lines different?")
    c.check("Equal slopes: F", ref["fs"], q[0]["f"], 9)
    c.check("Equal slopes: P", ref["ps"], q[0]["p"], 8)
    c.check("Equal intercepts: F", ref["fe"], q[1]["f"], 9)
    c.check("Equal intercepts: P", ref["pe"], q[1]["p"], 8)


@case("deming", "Deming regression", "independent",
      "orthogonal distance regression (SciPy ODR) and R prcomp, jackknife by refitting; R data set women")
def deming(c):
    d = rdata("cars")
    x, y = np.array(d["speed"], float), np.array(d["dist"], float) / 4
    ref = R("""p <- prcomp(cbind(inp$x, inp$y)); v <- p$rotation[, 1]; out$slope <- unname(v[2]/v[1])
out$inter <- mean(inp$y) - out$slope*mean(inp$x)""", x=x, y=y)
    out = app("deming", {"x": x.tolist(), "y": y.tolist()}, x="x", y="y", ratio=1)
    slope, inter = out.rows("Deming regression")[:2]
    c.check("Slope (equal variances)", ref["slope"], slope["est"], 9)
    c.check("Intercept (equal variances)", ref["inter"], inter["est"], 9)
    n = len(x)
    jk = []
    for i in range(n):
        p = prc_slope(np.delete(x, i), np.delete(y, i))
        jk.append(p)
    jk = np.array(jk)
    pseudo = n * np.array([slope["est"], inter["est"]]) - (n - 1) * jk
    se = pseudo.std(axis=0, ddof=1) / math.sqrt(n)
    c.check("Jackknife SE of slope", se[0], slope["se"], 8)
    c.check("Jackknife SE of intercept", se[1], inter["se"], 8)
    try:
        from scipy import odr
    except ImportError:                                                     # removed from SciPy 1.19
        c.remark("SciPy ODR not available: unequal variance ratio not compared.")
        return
    fit = odr.ODR(odr.RealData(x, y, sx=1.0, sy=2.0), odr.unilinear, beta0=[1.0, 0.0],
                  sstol=1e-14, partol=1e-14).run()
    out = app("deming", {"x": x.tolist(), "y": y.tolist()}, x="x", y="y", ratio=4)
    slope, inter = out.rows("Deming regression")[:2]
    c.check("Slope (variance ratio 4)", fit.beta[0], slope["est"], 6)
    c.check("Intercept (variance ratio 4)", fit.beta[1], inter["est"], 5)


def prc_slope(x, y):
    w, v = np.linalg.eigh(np.cov(x, y))
    b = v[1, -1] / v[0, -1]
    return [b, y.mean() - b * x.mean()]


# ------------------------------------------------------------------ curve fitting
# R with analytic derivatives (deriv), so that its convergence test can be tight
_LOGISTIC = """fpl <- deriv(~ B + (T - B)/(1 + exp(H*(log(E) - log(x)))), c('B', 'T', 'E', 'H'), function(B, T, E, H, x) NULL)
"""
_ELISA_R = _LOGISTIC + """d <- datasets::DNase; d <- d[d$Run == 1, ]; x <- d$conc; y <- d$density
f <- nls(y ~ fpl(B, T, E, H, x), start = list(B = 0, T = 2.4, E = 4, H = 1),
         control = nls.control(tol = 1e-6, maxiter = 500))
s <- summary(f)$coefficients; out$coef <- unname(s[, 1]); out$se <- unname(s[, 2]); out$rss <- deviance(f)
"""


def _dnase():
    d = rdata("DNase")
    keep = [i for i, r in enumerate(d["Run"]) if str(r) == "1"]
    return [d["conc"][i] for i in keep], [d["density"][i] for i in keep]


@case("nonlinear_regression", "4-parameter logistic on ELISA data, with profile-likelihood intervals",
      "independent", "R nls and confint (profile likelihood); R data set DNase, run 1")
def dnase_4pl(c):
    x, y = _dnase()
    ref = R(_ELISA_R + """ci <- suppressMessages(confint(f)); out$lo <- unname(ci[, 1]); out$hi <- unname(ci[, 2])
g <- lm(y ~ factor(x)); a <- anova(g); pe <- a['Residuals', 'Sum Sq']; dpe <- a['Residuals', 'Df']
F <- ((deviance(f) - pe)/(df.residual(f) - dpe))/(pe/dpe); out$lof <- F
out$lofp <- pf(F, df.residual(f) - dpe, dpe, lower.tail = FALSE)
n <- length(y); K <- 5; out$aicc <- n*log(deviance(f)/n) + 2*K + 2*K*(K+1)/(n-K-1)""")
    out = app("nonlinear_regression", {"conc": x, "density": y}, x="conc", y=["density"], model="4pl")
    rows = out.rows("Best-fit values")
    c.each("Parameter (Bottom, Top, EC50, Hill)", ref["coef"], [r["value"] for r in rows], 5)
    c.each("Standard error", ref["se"], [r["se"] for r in rows], 6)
    c.each("Profile 95% CI lower", ref["lo"], [r["lo"] for r in rows], 3)
    c.each("Profile 95% CI upper", ref["hi"], [r["hi"] for r in rows], 3)
    c.remark("R interpolates its profile with a spline, so about three digits is the agreement to expect for the "
             "profile limits.")
    gof = out.rows("Goodness of fit")[0]
    c.check("Sum of squares", ref["rss"], gof["ss"], 9)
    c.check("AICc", ref["aicc"], gof["aicc"], 8)
    lof = out.rows("Replicates test")[0]
    c.check("Replicates (lack of fit) F", ref["lof"], lof["F"], 6)
    c.check("Replicates test P", ref["lofp"], lof["p"], 6)


@case("nonlinear_regression", "Michaelis–Menten kinetics, two data sets and the shared-curve F test",
      "independent", "R nls and anova; R data set Puromycin")
def puromycin(c):
    d = rdata("Puromycin")
    conc = sorted(set(d["conc"]))
    state = {s: [r for v, r, st in zip(d["conc"], d["rate"], d["state"]) if st == s] for s in ("treated", "untreated")}
    x = [v for v, st in zip(d["conc"], d["state"]) if st == "treated"]
    ref = R("""d <- datasets::Puromycin; ctl <- nls.control(tol = 1e-6, maxiter = 500)
mm <- deriv(~ V*conc/(K + conc), c('V', 'K'), function(V, K, conc) NULL)
f <- function(s) nls(rate ~ mm(V, K, conc), d[d$state == s, ], start = list(V = 200, K = 0.05), control = ctl)
a <- f('treated'); b <- f('untreated'); all <- nls(rate ~ mm(V, K, conc), d, start = list(V = 200, K = 0.05), control = ctl)
for (n in c('a', 'b')) { m <- summary(get(n))$coefficients; out[[n]] <- c(m[, 1], m[, 2]) }
ss <- deviance(a) + deviance(b); df <- df.residual(a) + df.residual(b); d1 <- df.residual(all) - df
F <- ((deviance(all) - ss)/d1)/(ss/df); out$F <- F; out$p <- pf(F, d1, df, lower.tail = FALSE)""")
    xs = [v for v, st in zip(d["conc"], d["state"])]
    data = {"conc": xs, "rate": d["rate"], "state": d["state"]}
    out = app("nonlinear_regression", data, x="conc", y=["rate"], group="state", model="michaelis_menten",
              compare="shared", ci_method="asymptotic")
    for name, key in (("treated", "a"), ("untreated", "b")):
        rows = [r for r in out.rows("Best-fit values") if r["dataset"] == name]
        c.check(f"{name}: Vmax", ref[key][0], rows[0]["value"], 5, note="R stops at a relative offset of 1e-6")
        c.check(f"{name}: Km", ref[key][1], rows[1]["value"], 5)
        c.check(f"{name}: SE of Vmax", ref[key][2], rows[0]["se"], 6)
        c.check(f"{name}: SE of Km", ref[key][3], rows[1]["se"], 6)
    cmp_ = [r for r in out.rows("Do the data sets share one curve?") if r.get("F") is not None][0]
    c.check("Shared curve: F", ref["F"], cmp_["F"], 7)
    c.check("Shared curve: P", ref["p"], cmp_["p"], 6)


_DOSE = [0.03, 0.03, 0.1, 0.1, 0.3, 0.3, 1, 1, 3, 3, 10, 10, 30, 30, 100, 100]
_RESPONSE = [6.1, 4.8, 8.9, 9.6, 17.2, 19.0, 36.8, 33.1, 63.0, 66.4, 82.5, 86.9, 95.8, 91.2, 98.9, 102.3]


@case("nonlinear_regression", "Weighted fits: 1/Y² (observed) and 1/Y² (fitted, reweighted)", "independent",
      "R nls with weights; reweighting iterated in R; a fixed 16-point dose–response set")
def weighted(c):
    # tol 1e-7 (still far finer than the 6 digits compared): the reweighted refits start at the answer, where a
    # relative offset of 1e-9 is below rounding noise and nls gives up with "step factor reduced below minFactor"
    # on some machines
    ref = R(_LOGISTIC + """x <- inp$x; y <- inp$y; ctl <- nls.control(tol = 1e-7, maxiter = 500)
fit <- function(w, start) nls(y ~ fpl(B, T, E, H, x), start = start, weights = w, control = ctl)
st <- list(B = 5, T = 100, E = 2, H = 1.2)
a <- fit(1/y^2, st); out$obs <- unname(coef(a)); out$obs_se <- unname(summary(a)$coefficients[, 2])
w <- 1/y^2
for (i in 1:100) { f <- fit(w, st); new <- 1/predict(f)^2; st <- as.list(coef(f)); if (max(abs(new/w - 1)) < 1e-11) break; w <- new }
out$irls <- unname(coef(f))""", x=_DOSE, y=_RESPONSE)
    data = {"dose": _DOSE, "response": _RESPONSE}
    for weighting, key in (("1/y2_obs", "obs"), ("1/y2", "irls")):
        rows = app("nonlinear_regression", data, x="dose", y=["response"], model="4pl", weighting=weighting,
                   ci_method="asymptotic").rows("Best-fit values")
        c.each(f"{weighting} parameter", ref[key], [r["value"] for r in rows], 6)
        if key == "obs":
            c.each(f"{weighting} SE", ref["obs_se"], [r["se"] for r in rows], 5)


@case("nonlinear_regression", "The same 4-parameter fit with concentrations in mol/L", "independent",
      "R nls on the same data in µmol/L; EC50 and its standard error must scale exactly")
def molar(c):
    ref = R(_LOGISTIC + """x <- inp$x; y <- inp$y
f <- nls(y ~ fpl(B, T, E, H, x), start = list(B = 5, T = 100, E = 2, H = 1.2),
         control = nls.control(tol = 1e-7, maxiter = 500))      # 1e-9 is below rounding noise on some machines
s <- summary(f)$coefficients; out$coef <- unname(s[, 1]); out$se <- unname(s[, 2])""", x=_DOSE, y=_RESPONSE)
    for unit, factor in (("mol/L (×1e-6)", 1e-6), ("×1e-12", 1e-12), ("×1e6", 1e6)):
        rows = app("nonlinear_regression", {"dose": [v * factor for v in _DOSE], "response": _RESPONSE}, x="dose",
                   y=["response"], model="4pl", ci_method="asymptotic").rows("Best-fit values")
        ec50 = rows[2]
        c.check(f"X {unit}: EC50", ref["coef"][2] * factor, ec50["value"], 7)
        c.check(f"X {unit}: SE of EC50", ref["se"][2] * factor, ec50["se"], 6)
        c.check(f"X {unit}: Hill slope", ref["coef"][3], rows[3]["value"], 7)


@case("interpolate_standard_curve", "Reading unknowns off a 4PL ELISA standard curve", "independent",
      "R nls, inverted algebraically; R data set DNase, run 1")
def interpolation(c):
    x, y = _dnase()
    signals = [0.1, 0.5, 1.0, 1.5]
    ref = R(_ELISA_R + """B <- out$coef[1]; T <- out$coef[2]; E <- out$coef[3]; H <- out$coef[4]
out$x <- E / ((T - B)/(inp$s - B) - 1)^(1/H)""", s=signals)
    for unit, factor in (("", 1.0), (" (concentrations ×1e-9)", 1e-9)):
        out = app("interpolate_standard_curve", {"conc": [v * factor for v in x], "density": y}, x="conc",
                  y="density", unknown_values=", ".join(map(str, signals)), show_ci=False)
        c.each(f"Interpolated concentration{unit}", [v * factor for v in ref["x"]],
               [r["x"] for r in out.rows("Interpolated values")], 7)


@case("auc", "Area under the curve (trapezoid rule)", "independent", "scikit-learn metrics.auc; R data set Indometh")
def auc(c):
    from sklearn.metrics import auc as sk_auc
    d = rdata("Indometh")
    subjects = sorted(set(d["Subject"]))
    times = [t for t, s in zip(d["time"], d["Subject"]) if s == subjects[0]]
    cols = {f"subject{s}": [v for v, ss in zip(d["conc"], d["Subject"]) if ss == s] for s in subjects[:3]}
    out = app("auc", {"time": times, **cols}, x="time", y=list(cols))
    rows = out.rows("Area under the curve")
    c.each("Area", [sk_auc(times, v) for v in cols.values()], [r["total"] for r in rows], 12)


# ------------------------------------------------------------------ R-engine models
@case("multiple_regression", "Multiple regression with a categorical predictor and interaction", "independent",
      "statsmodels OLS and variance_inflation_factor; GVIF from determinants; R data set mtcars")
def mtcars(c):
    from statsmodels.stats.outliers_influence import variance_inflation_factor
    d = pd.DataFrame(rdata("mtcars"))[["mpg", "wt", "hp", "cyl"]].astype({"cyl": int})
    d["cyl"] = "c" + d["cyl"].astype(str)
    data = {k: d[k].tolist() for k in d}
    fit = smf.ols("mpg ~ wt + hp + C(cyl, Treatment('c6'))", d).fit()      # reference: first level in the data
    out = app("multiple_regression", data, dep="mpg", covariates=["wt", "hp"], factors=["cyl"])
    rows = out.rows("Coefficients")
    order = [n for n in fit.params.index if not n.startswith("C(")] + [f"C(cyl, Treatment('c6'))[T.{v}]"
                                                                       for v in ("c4", "c8")]
    got = {r["Term"]: r for r in rows}
    keys = ["Intercept", "wt", "hp", "cyl [c4]", "cyl [c8]"]
    order = ["Intercept", "wt", "hp"] + order[-2:]
    c.each("Coefficient", [fit.params[t] for t in order], [got[k]["est"] for k in keys], 11)
    c.each("Standard error", [fit.bse[t] for t in order], [got[k]["se"] for k in keys], 11)
    c.each("P", [fit.pvalues[t] for t in order], [got[k]["p"] for k in keys], 8)
    X = pd.DataFrame(fit.model.exog, columns=fit.model.exog_names).drop(columns="Intercept")
    corr = X.corr()
    for term, cols in (("wt", ["wt"]), ("hp", ["hp"]), ("cyl", [n for n in X if n.startswith("C(")])):
        rest = [n for n in X if n not in cols]
        gvif = (np.linalg.det(corr.loc[cols, cols]) * np.linalg.det(corr.loc[rest, rest]) / np.linalg.det(corr))
        c.check(f"Generalized VIF of {term}", gvif, out.row("Collinearity", Term=term)["gvif"], 9)
    out = app("multiple_regression", data, dep="mpg", covariates=["wt", "hp"], interactions="twoway")
    fit = smf.ols("mpg ~ wt * hp", d).fit()
    rows = out.rows("Coefficients")
    c.each("Interaction model coefficient", fit.params.tolist(), [r["est"] for r in rows], 10)
    exog = fit.model.exog
    c.check("VIF of wt (model with interaction)", variance_inflation_factor(exog, 1), rows[1]["vif"], 9)


def _infert():
    d = pd.DataFrame(rdata("infert"))[["case", "age", "parity", "spontaneous", "induced"]]
    return d.astype(float)


@case("logistic_regression", "Logistic regression with profile-likelihood intervals and ROC area", "independent",
      "statsmodels GLM; profile limits recomputed from its deviance; scikit-learn roc_auc_score; R data set infert")
def infert(c):
    from sklearn.metrics import roc_auc_score
    d = _infert()
    preds = ["spontaneous", "induced"]
    X = sm.add_constant(d[preds])
    fit = sm.GLM(d["case"], X, family=sm.families.Binomial()).fit(tol=1e-12)
    out = app("logistic_regression", {k: d[k].tolist() for k in ["case"] + preds}, dep="case", positive="1",
              covariates=preds)
    rows = out.rows("Coefficients")
    c.each("Coefficient", fit.params.tolist(), [r["est"] for r in rows], 7)
    c.each("Standard error", fit.bse.tolist(), [r["se"] for r in rows], 6)
    c.each("P", fit.pvalues.tolist(), [r["p"] for r in rows], 5)
    crit = fit.deviance + stats.chi2.ppf(0.95, 1)
    for j, name in enumerate(preds, start=1):
        def excess(b, name=name):
            rest = X.drop(columns=[name])
            return sm.GLM(d["case"], rest, family=sm.families.Binomial(), offset=b * d[name]).fit(tol=1e-12).deviance - crit
        est, se = fit.params[name], fit.bse[name]
        lo = optimize.brentq(excess, est - 5 * se, est, xtol=1e-10)
        hi = optimize.brentq(excess, est, est + 5 * se, xtol=1e-10)
        c.check(f"Profile CI lower, {name}", lo, rows[j]["lower"], 3)
        c.check(f"Profile CI upper, {name}", hi, rows[j]["upper"], 3)
        odds = out.row("Odds ratios", Term=name)
        c.check(f"Odds ratio, {name}", math.exp(est), odds["ratio"], 7)
    c.check("Area under ROC curve", roc_auc_score(d["case"], fit.fittedvalues), out.rows("ROC curve")[0]["auc"], 9)
    c.check("Log-likelihood", fit.llf, out.row("Model summary", Measure="Log-likelihood")["value"], 9)


@case("poisson_regression", "Poisson and negative-binomial regression of counts", "independent",
      "statsmodels GLM (Poisson) and NegativeBinomial; R data set warpbreaks")
def counts(c):
    d = pd.DataFrame(rdata("warpbreaks"))
    data = {k: d[k].tolist() for k in d}
    fit = smf.glm("breaks ~ C(wool) + C(tension, Treatment('L'))", d, family=sm.families.Poisson()).fit(tol=1e-12)
    out = app("poisson_regression", data, dep="breaks", factors=["wool", "tension"], ci_method="wald")
    got = out.rows("Coefficients")

    def by_term(values, names):
        return {("Intercept" if n == "Intercept" else n.split("[T.")[1].rstrip("]")): v for n, v in zip(names, values)}

    def app_key(term):
        return "Intercept" if term == "Intercept" else term.split("[")[-1].strip(" ]")

    est, se = by_term(fit.params, fit.params.index), by_term(fit.bse, fit.bse.index)
    for r in got:
        k = app_key(r["Term"])
        c.check(f"Poisson coefficient {r['Term']}", est[k], r["est"], 7)
        c.check(f"Poisson SE {r['Term']}", se[k], r["se"], 5,
                note="the app's (R glm's) standard errors use the weights of the last but one iteration")
    c.check("Residual deviance", fit.deviance, out.row("Model summary", Measure="Residual deviance")["value"], 8)
    c.check("Pearson chi-square", fit.pearson_chi2, out.row("Model summary", Measure="Pearson")["value"], 8)
    nb = smf.negativebinomial("breaks ~ C(wool) + C(tension, Treatment('L'))", d).fit(method="newton", disp=0,
                                                                                      tol=1e-12, maxiter=200)
    out = app("poisson_regression", data, dep="breaks", factors=["wool", "tension"], family="negbin",
              ci_method="wald")
    est = by_term(nb.params[:-1], nb.params.index[:-1])
    for r in out.rows("Coefficients"):
        c.check(f"Negative-binomial coefficient {r['Term']}", est[app_key(r["Term"])], r["est"], 4,
                note="two iterative optimisers")


def _lung():
    d = pd.DataFrame(rdata("lung", "survival"))[["time", "status", "age", "sex", "ph.ecog"]].dropna()
    d = d.rename(columns={"ph.ecog": "ecog"})
    d["status"] = (d["status"] == 2).astype(float)
    return d.astype(float)


@case("cox_regression", "Cox proportional hazards (Efron and Breslow ties)", "independent",
      "statsmodels PHReg and lifelines CoxPHFitter; survival data set lung")
def cox(c):
    from lifelines import CoxPHFitter
    from statsmodels.duration.hazard_regression import PHReg
    d = _lung()
    preds = ["age", "sex", "ecog"]
    data = {k: d[k].tolist() for k in d}
    for ties in ("efron", "breslow"):
        ref = PHReg(d["time"], d[preds], status=d["status"], ties=ties).fit()
        out = app("cox_regression", data, time="time", event="status", covariates=preds, ties=ties, forest=False,
                  curves=False)
        rows = out.rows("Hazard ratios")
        c.each(f"{ties}: coefficient", ref.params.tolist(), [r["coef"] for r in rows], 6)
        c.each(f"{ties}: standard error", ref.bse.tolist(), [r["se"] for r in rows], 6)
        c.each(f"{ties}: hazard ratio", np.exp(ref.params).tolist(), [r["hr"] for r in rows], 6)
    lf = CoxPHFitter().fit(d, "time", "status")
    out = app("cox_regression", data, time="time", event="status", covariates=preds, forest=False, curves=False)
    c.check("Concordance", lf.concordance_index_, out.row("Model summary", Measure="Concordance")["value"], 3)
    c.check("Likelihood-ratio χ²", lf.log_likelihood_ratio_test().test_statistic,
            out.row("Model summary", Measure="Likelihood-ratio")["value"], 6)


# the built-in models no certified problem maps onto: (R formula, parameters, true values, X)
_OTHER_MODELS = {
    "linear": ("a + b*x", ("a", "b"), (2.0, 0.7), "line"),
    "cubic": ("a + b*x + c*x^2 + d*x^3", ("a", "b", "c", "d"), (1.0, 2.0, -0.3, 0.02), "line"),
    "3pl": ("B + (T - B)/(1 + E/x)", ("B", "T", "E"), (5.0, 95.0, 2.0), "dose"),
    "hill": ("M*x^h/(K^h + x^h)", ("M", "h", "K"), (100.0, 1.5, 5.0), "line"),
    "one_site_total": ("M*x/(K + x) + N*x + G", ("M", "K", "N", "G"), (100.0, 5.0, 0.5, 3.0), "line"),
    "exp_decay": ("(Y0 - P)*exp(-K*x) + P", ("Y0", "P", "K"), (100.0, 10.0, 0.3), "line"),
    "exp_growth": ("Y0*exp(k*x)", ("Y0", "k"), (2.0, 0.2), "line"),
    "log_line": ("a + b*log(x)", ("a", "b"), (3.0, 2.0), "line"),
    "gompertz": ("M*(Y0/M)^exp(-K*x)", ("M", "Y0", "K"), (100.0, 5.0, 0.4), "line"),
}


def _other_model(model: str):
    def func(c):
        formula, names, true, kind = _OTHER_MODELS[model]
        x = np.repeat(_DOSE[::2] if kind == "dose" else np.linspace(0.5, 15, 10), 2).astype(float)
        env = dict(zip(names, true), x=x, exp=np.exp, log=np.log)
        y = eval(formula.replace("^", "**"), {}, env)                       # noqa: S307 (fixed text above)
        y = np.round(y + np.random.default_rng(11).normal(0, 0.02 * np.ptp(y), len(x)), 4)
        args = ", ".join(names)
        quoted = ", ".join(f"'{n}'" for n in names)
        start = ", ".join(f"{n} = {v}" for n, v in zip(names, true))
        ref = R(f"""x <- inp$x; y <- inp$y; m <- deriv(~ {formula}, c({quoted}), function({args}, x) NULL)
f <- nls(y ~ m({args}, x), start = list({start}), control = nls.control(tol = 1e-6, maxiter = 500))
s <- summary(f)$coefficients; out$coef <- unname(s[, 1]); out$se <- unname(s[, 2]); out$rss <- deviance(f)""",
                x=x, y=y)
        out = app("nonlinear_regression", {"x": x.tolist(), "y": y.tolist()}, x="x", y=["y"], model=model,
                  ci_method="asymptotic")
        rows = out.rows("Best-fit values")
        c.each("Parameter", ref["coef"], [r["value"] for r in rows], 5)
        c.each("Standard error", ref["se"], [r["se"] for r in rows], 4)
        c.check("Sum of squares", ref["rss"], out.rows("Goodness of fit")[0]["ss"], 8)

    func.__name__ = f"model_{model}"
    case("nonlinear_regression", f"Built-in model “{model}”", "independent",
         "R nls with analytic derivatives; a fixed synthetic data set")(func)


for _model in _OTHER_MODELS:
    _other_model(_model)


@case("interpolate_standard_curve", "95% intervals of interpolated concentrations", "independent",
      "R: where the delta-method confidence and prediction bands of the nls fit cross the signal; R data set DNase")
def interpolation_interval(c):
    x, y = _dnase()
    signals = [0.1, 0.5, 1.0, 1.5]
    ref = R(_ELISA_R + """co <- out$coef; V <- vcov(f); s2 <- deviance(f)/df.residual(f); t <- qt(.975, df.residual(f))
at <- function(v, extra) { g <- attr(fpl(co[1], co[2], co[3], co[4], v), 'gradient'); m <- as.numeric(fpl(co[1], co[2], co[3], co[4], v))
  c(m, sqrt(drop(g %*% V %*% t(g)) + extra)) }
for (extra in c(0, s2)) { r <- NULL
for (sig in inp$s) { x0 <- co[3] / ((co[2] - co[1])/(sig - co[1]) - 1)^(1/co[4])
  up <- function(v) { a <- at(v, extra); a[1] + t*a[2] - sig }; lo <- function(v) { a <- at(v, extra); a[1] - t*a[2] - sig }
  r <- c(r, uniroot(up, c(x0/5, x0), extendInt = 'yes', tol = 1e-12)$root, uniroot(lo, c(x0, x0*5), extendInt = 'yes', tol = 1e-12)$root) }
out[[if (extra == 0) 'curve' else 'pred']] <- r }""", s=signals)
    for kind, key in (("curve", "curve"), ("prediction", "pred")):
        out = app("interpolate_standard_curve", {"conc": x, "density": y}, x="conc", y="density",
                  unknown_values=", ".join(map(str, signals)), ci_kind=kind)
        got = [v for r in out.rows("Interpolated values") for v in (r["lo"], r["hi"])]
        c.each(f"Interval limits ({'curve only' if kind == 'curve' else 'curve + one measurement'})", ref[key], got, 4)
