"""Global fits, the kinetics / competition / inhibition models and typed
equations, against R's ``nls`` (and ``confint``, ``anova``) on the same data."""
from __future__ import annotations

import math

import numpy as np

from vharness import R, app, case, rdata

_NLS = "R nls, confint and anova"


def _rows(out):
    return {(r["dataset"], r["param"]): r for r in out.rows("Best-fit values")}


def _compare(c, ref, rows, keys, digits=5):
    """``keys``: app (data set, parameter) in the order of R's coefficients."""
    for key, value, se in zip(keys, ref["coef"], ref["se"]):
        row = rows[key]
        name = key[1] if key[0].startswith("All") else f"{key[1]} [{key[0]}]"
        c.check(name, value, row["value"], digits)
        c.check(f"SE of {name}", se, row["se"], digits - 1)


_FIT_OUT = """
out$coef <- unname(coef(m)); out$se <- unname(summary(m)$coefficients[, 2]); out$ss <- sum(resid(m)^2)
out$df <- df.residual(m)
"""


@case("global_curve_fit", "Global Michaelis–Menten fit with a shared Km, and the test of each parameter",
      "independent", f"{_NLS}; R data set Puromycin")
def puromycin(c):
    d = rdata("Puromycin")
    treated = [r for r, s in zip(d["rate"], d["state"]) if s == "treated"]
    conc = list(d["conc"])
    state = list(d["state"])
    ref = R("""d <- datasets::Puromycin; d$g <- as.integer(d$state)
ctl <- nls.control(tol = 1e-8, minFactor = 1e-8, maxiter = 200, warnOnly = TRUE)
m <- nls(rate ~ V[g] * conc / (K + conc), d, start = list(V = c(200, 160), K = 0.06), control = ctl)
""" + _FIT_OUT + """
ci <- suppressMessages(confint(m)); out$lo <- unname(ci[, 1]); out$hi <- unname(ci[, 2])
sepK <- nls(rate ~ V[g] * conc / (K[g] + conc), d, start = list(V = c(200, 160), K = c(0.06, 0.05)), control = ctl)
a <- anova(m, sepK); out$F <- a[2, "F value"]; out$p <- a[2, "Pr(>F)"]
oneV <- nls(rate ~ V * conc / (K + conc), d, start = list(V = 180, K = 0.06), control = ctl)
a <- anova(oneV, m); out$FV <- a[2, "F value"]; out$pV <- a[2, "Pr(>F)"]
out$levels <- levels(d$state)""")
    y = {lev: [r if s == lev else None for r, s in zip(d["rate"], state)] for lev in ref["levels"]}
    assert treated
    out = app("global_curve_fit", {"conc": conc, **y}, x="conc", y=ref["levels"], model="michaelis_menten",
              sharing="choose", shared="Km", test="chosen", test_params="Km, Vmax")
    rows = _rows(out)
    keys = [(ref["levels"][0], "Vmax"), (ref["levels"][1], "Vmax"), ("All (shared)", "Km")]
    _compare(c, ref, rows, keys, 6)
    gof = out.rows("Goodness of fit")[0]
    c.check("Residual sum of squares", ref["ss"], gof["ss"], 8)
    c.check("Degrees of freedom", ref["df"], gof["df"], 15)
    for key, lo, hi in zip(keys, ref["lo"], ref["hi"]):
        c.check(f"Profile CI lower, {key[1]} [{key[0]}]", lo, rows[key]["lo"], 3)
        c.check(f"Profile CI upper, {key[1]} [{key[0]}]", hi, rows[key]["hi"], 3)
    tests = {r["param"]: r for r in out.rows("Do parameters differ")}
    c.check("Km differs? F", ref["F"], tests["Km"]["F"], 6)
    c.check("Km differs? P", ref["p"], tests["Km"]["p"], 5)
    c.check("Vmax differs? F", ref["FV"], tests["Vmax"]["F"], 6)
    c.check("Vmax differs? P", ref["pV"], tests["Vmax"]["p"], 5)


def _kinetics_data():
    rng = np.random.default_rng(11)
    t = np.linspace(0, 30, 16)
    ligands = (1.0, 3.0, 10.0, 30.0)
    cols = {}
    for L in ligands:
        kobs = 0.012 * L + 0.06
        cols[f"{L:g} nM"] = 120 * 0.012 * L / kobs * (1 - np.exp(-kobs * t)) + rng.normal(0, 1.2, len(t))
    return t, ligands, cols


@case("global_curve_fit", "Global association kinetics: kon, koff and Kd over four ligand concentrations",
      "independent", _NLS)
def association(c):
    t, ligands, cols = _kinetics_data()
    ref = R("""d <- data.frame(t = rep(inp$t, length(inp$L)), L = rep(inp$L, each = length(inp$t)), y = inp$y)
m <- nls(y ~ B * kon * L / (kon * L + koff) * (1 - exp(-(kon * L + koff) * t)), d,
         start = list(kon = 0.02, koff = 0.1, B = 100), control = nls.control(tol = 1e-8, minFactor = 1e-8, maxiter = 200, warnOnly = TRUE))
""" + _FIT_OUT + """
k <- coef(m); g <- c(-1 / k[["kon"]], 1 / k[["koff"]], 0); out$se_logkd <- sqrt(drop(t(g) %*% vcov(m) %*% g))
out$q <- qt(0.975, df.residual(m))""", t=t, L=list(ligands), y=np.concatenate(list(cols.values())))
    out = app("global_curve_fit", {"t": t, **cols}, x="t", y=list(cols), model="assoc_kinetics",
              ci_method="asymptotic", test="none")
    rows = _rows(out)
    keys = [("All (shared)", "kon"), ("All (shared)", "koff"), ("All (shared)", "Bmax")]
    _compare(c, ref, rows, keys, 6)
    c.check("Residual sum of squares", ref["ss"], out.rows("Goodness of fit")[0]["ss"], 8)
    kd = out.row("Derived values", param="Kd")
    value = ref["coef"][1] / ref["coef"][0]
    c.check("Kd = koff/kon", value, kd["value"], 6)
    c.check("Kd CI lower (delta method on log Kd)", value * math.exp(-ref["q"] * ref["se_logkd"]), kd["lo"], 4)
    half = out.row("Derived values", param="Dissociation half-life")
    c.check("Dissociation half-life", math.log(2) / ref["coef"][1], half["value"], 6)


@case("global_curve_fit", "Association then dissociation, two concentrations fitted together", "independent", _NLS)
def assoc_dissoc(c):
    rng = np.random.default_rng(3)
    t, t0 = np.arange(0, 41, 2.0), 20.0
    cols = {}
    for L in (5.0, 20.0):
        kobs = 0.01 * L + 0.08
        cols[f"{L:g}"] = (90 * 0.01 * L / kobs * (1 - np.exp(-kobs * np.minimum(t, t0)))
                          * np.exp(-0.08 * np.maximum(t - t0, 0)) + rng.normal(0, 0.8, len(t)))
    ref = R("""d <- data.frame(t = rep(inp$t, 2), L = rep(c(5, 20), each = length(inp$t)), y = inp$y)
m <- nls(y ~ B * kon * L / (kon * L + koff) * (1 - exp(-(kon * L + koff) * pmin(t, 20))) * exp(-koff * pmax(t - 20, 0)),
         d, start = list(kon = 0.02, koff = 0.1, B = 80), control = nls.control(tol = 1e-8, minFactor = 1e-8, maxiter = 200, warnOnly = TRUE))
""" + _FIT_OUT, t=t, y=np.concatenate(list(cols.values())))
    out = app("global_curve_fit", {"t": t, **cols}, x="t", y=list(cols), model="assoc_dissoc", values="L = 5, 20; T0 = 20",
              test="none", ci_method="asymptotic")
    _compare(c, ref, _rows(out), [("All (shared)", p) for p in ("kon", "koff", "Bmax")], 6)


@case("global_curve_fit", "Enzyme inhibition: competitive and mixed, four inhibitor concentrations", "independent",
      f"{_NLS}; AICc differences from the residual sums of squares")
def inhibition(c):
    rng = np.random.default_rng(5)
    s = np.repeat([1, 2, 5, 10, 20, 50, 100.0], 2)
    conc = (0.0, 2.0, 5.0, 15.0)
    cols = {f"{i:g}": 150 * s / (12 * (1 + i / 4) + s * (1 + i / 20)) + rng.normal(0, 2, len(s)) for i in conc}
    ref = R("""d <- data.frame(s = rep(inp$s, 4), i = rep(c(0, 2, 5, 15), each = length(inp$s)), y = inp$y)
ctl <- nls.control(tol = 1e-8, minFactor = 1e-8, maxiter = 200, warnOnly = TRUE)
m <- nls(y ~ V * s / (K * (1 + i / Ki) + s * (1 + i / (a * Ki))), d, start = list(V = 140, K = 10, Ki = 3, a = 3),
         control = ctl)
""" + _FIT_OUT + """
m2 <- nls(y ~ V * s / (K * (1 + i / Ki) + s), d, start = list(V = 140, K = 10, Ki = 3), control = ctl)
out$ss2 <- sum(resid(m2)^2); out$coef2 <- unname(coef(m2)); out$se2 <- unname(summary(m2)$coefficients[, 2])""",
            s=s, y=np.concatenate(list(cols.values())))
    out = app("global_curve_fit", {"s": s, **cols}, x="s", y=list(cols), model="inhib_mixed", compare="inhibition",
              test="none", ci_method="asymptotic")
    _compare(c, ref, _rows(out), [("All (shared)", p) for p in ("Vmax", "Km", "Ki", "Alpha")], 5)
    comp = {r["model"]: r for r in out.rows("Comparison of models")}
    mixed, competitive = comp["Enzyme inhibition: mixed"], comp["Enzyme inhibition: competitive"]
    c.check("SS, competitive model", ref["ss2"], competitive["ss"], 7)

    def aicc(ss, k, n=len(s) * 4):
        return n * math.log(ss / n) + 2 * (k + 1) + 2 * (k + 1) * (k + 2) / (n - k - 2)

    c.check("AICc competitive − mixed", aicc(ref["ss2"], 3) - aicc(ref["ss"], 4), competitive["aicc"] - mixed["aicc"], 5)
    out = app("global_curve_fit", {"s": s, **cols}, x="s", y=list(cols), model="inhib_competitive", test="none",
              ci_method="asymptotic")
    rows = _rows(out)
    for p, v, se in zip(("Vmax", "Km", "Ki"), ref["coef2"], ref["se2"]):
        c.check(f"Competitive {p}", v, rows[("All (shared)", p)]["value"], 5)
        c.check(f"Competitive SE of {p}", se, rows[("All (shared)", p)]["se"], 4)


@case("global_curve_fit", "Parallel dose–response curves weighted by 1/Y²: shared plateaus, F test of the EC50s",
      "independent", _NLS)
def parallel(c):
    rng = np.random.default_rng(8)
    x = np.repeat([0.03, 0.1, 0.3, 1, 3, 10, 30, 100.0], 2)
    a = (6 + 90 / (1 + (1.5 / x) ** 1.1)) * (1 + rng.normal(0, 0.05, len(x)))
    b = (6 + 90 / (1 + (7.0 / x) ** 1.1)) * (1 + rng.normal(0, 0.05, len(x)))
    ref = R("""d <- data.frame(x = rep(inp$x, 2), g = rep(1:2, each = length(inp$x)), y = c(inp$a, inp$b))
ctl <- nls.control(tol = 1e-8, minFactor = 1e-8, maxiter = 200, warnOnly = TRUE); w <- 1 / d$y^2
m <- nls(y ~ B + (T - B) / (1 + (E[g] / x)^H[g]), d, weights = w, control = ctl,
         start = list(B = 5, T = 95, E = c(1, 5), H = c(1, 1)))
out$coef <- unname(coef(m)); out$se <- unname(summary(m)$coefficients[, 2]); out$ss <- deviance(m)
one <- nls(y ~ B + (T - B) / (1 + (E / x)^H[g]), d, weights = w, control = ctl,
           start = list(B = 5, T = 95, E = 3, H = c(1, 1)))
a <- anova(one, m); out$F <- a[2, "F value"]; out$p <- a[2, "Pr(>F)"]""", x=x, a=a, b=b)
    out = app("global_curve_fit", {"x": x, "A": a, "B": b}, x="x", y=["A", "B"], model="4pl", weighting="1/y2_obs",
              test="chosen", test_params="EC50", ci_method="asymptotic")
    keys = [("All (shared)", "Bottom"), ("All (shared)", "Top"), ("A", "EC50"), ("B", "EC50"), ("A", "HillSlope"),
            ("B", "HillSlope")]
    _compare(c, ref, _rows(out), keys, 5)
    c.check("Weighted sum of squares", ref["ss"], out.rows("Goodness of fit")[0]["ss"], 7)
    row = out.row("Do parameters differ", param="EC50")
    c.check("EC50 differs? F", ref["F"], row["F"], 5)
    c.check("EC50 differs? P", ref["p"], row["p"], 4)


@case("nonlinear_regression", "Competitive binding and enzyme IC50: Ki by Cheng–Prusoff", "independent",
      f"{_NLS}; the Cheng–Prusoff relation applied to R's IC50")
def cheng_prusoff(c):
    rng = np.random.default_rng(2)
    x = np.array([0, 0.1, 0.3, 1, 3, 10, 30, 100, 300, 1000, 3000.0])
    y = 80 + 920 / (1 + x / 45) + rng.normal(0, 8, len(x))
    ref = R("""m <- nls(y ~ B + (T - B) / (1 + x / IC50), data.frame(x = inp$x, y = inp$y),
         start = list(B = 50, T = 900, IC50 = 30), control = nls.control(tol = 1e-8, minFactor = 1e-8, maxiter = 200, warnOnly = TRUE))""" + _FIT_OUT, x=x, y=y)
    for model, settings, factor in (("competitive_ki", "L=2.5, KdL=1.2", 1 + 2.5 / 1.2),
                                    ("ki_enzyme", "S=40, Km=15", 1 + 40 / 15)):
        out = app("nonlinear_regression", {"x": x, "y": y}, x="x", y=["y"], model=model, constraints=settings,
                  ci_method="asymptotic")
        ki = out.row("Best-fit values", param="Ki")
        c.check(f"{model}: Ki = IC50 / factor", ref["coef"][2] / factor, ki["value"], 6)
        c.check(f"{model}: SE of Ki", ref["se"][2] / factor, ki["se"], 5)
        c.check(f"{model}: IC50", ref["coef"][2], out.row("Derived values", param="IC50")["value"], 6)


@case("nonlinear_regression", "Tight-binding inhibitor (Morrison equation)", "independent", _NLS)
def morrison(c):
    rng = np.random.default_rng(4)
    i = np.array([0, 0.5, 1, 2, 3, 4, 5, 6, 8, 10, 15, 25, 50.0])
    kapp = 0.4 * (1 + 10 / 20)
    y = 100 * (1 - ((5 + i + kapp) - np.sqrt((5 + i + kapp) ** 2 - 4 * 5 * i)) / 10) + rng.normal(0, 1.5, len(i))
    ref = R("""m <- nls(y ~ V * (1 - ((5 + i + K * 1.5) - sqrt((5 + i + K * 1.5)^2 - 4 * 5 * i)) / (2 * 5)),
         data.frame(i = inp$i, y = inp$y), start = list(V = 90, K = 1), control = nls.control(tol = 1e-8, minFactor = 1e-8, maxiter = 200, warnOnly = TRUE))
""" + _FIT_OUT + """
ci <- suppressMessages(confint(m)); out$lo <- unname(ci[, 1]); out$hi <- unname(ci[, 2])""", i=i, y=y)
    out = app("nonlinear_regression", {"i": i, "y": y}, x="i", y=["y"], model="morrison",
              constraints="E=5, S=10, Km=20")
    v0, ki = out.row("Best-fit values", param="V0"), out.row("Best-fit values", param="Ki")
    c.check("V0", ref["coef"][0], v0["value"], 6)
    c.check("Ki", ref["coef"][1], ki["value"], 6)
    c.check("SE of Ki", ref["se"][1], ki["se"], 5)
    c.check("Profile CI of Ki, lower", ref["lo"][1], ki["lo"], 3)
    c.check("Profile CI of Ki, upper", ref["hi"][1], ki["hi"], 3)


@case("nonlinear_regression", "Typed equations with abs, max and floor (where complex-step derivatives fail)",
      "independent", "R lm with the break point found by optimize; standard errors from the written-out derivatives")
def kinked(c):
    rng = np.random.default_rng(6)
    x = np.linspace(0, 20, 41)
    y = 4 + 1.8 * np.abs(x - 7.3) + rng.normal(0, 0.4, len(x))
    h = 2 + 0.7 * np.maximum(x - 8.75, 0) + rng.normal(0, 0.3, len(x))
    s = 1 + 2.5 * np.floor(x / 4) + rng.normal(0, 0.3, len(x))
    # given the break point c, both kinked curves are straight-line regressions: R's optimize finds c, lm the rest
    ref = R("""kink <- function(y, z, slope) {
  fit <- function(c) lm(y ~ z(inp$x, c))
  c0 <- optimize(function(c) deviance(fit(c)), c(7, 10), tol = 1e-12)$minimum
  co <- unname(coef(fit(c0)))
  J <- cbind(1, z(inp$x, c0), co[2] * slope(inp$x, c0))
  se <- sqrt(diag(solve(crossprod(J))) * deviance(fit(c0)) / (length(y) - 3))
  list(coef = c(co, c0), se = unname(se))
}
a <- kink(inp$y, function(x, c) abs(x - c), function(x, c) -sign(x - c)); out$abs <- a$coef; out$abs_se <- a$se
b <- kink(inp$h, function(x, c) pmax(x - c, 0), function(x, c) -as.numeric(x > c)); out$max <- b$coef; out$max_se <- b$se
m <- lm(inp$s ~ floor(inp$x / 4)); out$floor <- unname(coef(m)); out$floor_se <- unname(summary(m)$coefficients[, 2])""",
            x=x, y=y, h=h, s=s)
    for key, values, equation, start in (("abs", y, "y = a + b*abs(x - c)", "c=8"),
                                         ("max", h, "y = a + b*max(x - c, 0)", "c=8"),
                                         ("floor", s, "y = a + b*floor(x/4)", "")):
        out = app("nonlinear_regression", {"x": x, "y": values}, x="x", y=["y"], model="custom", equation=equation,
                  start=start, ci_method="asymptotic")
        for name, v, se in zip(("a", "b", "c"), ref[key], ref[key + "_se"]):
            row = out.row("Best-fit values", param=name)
            c.check(f"{key}: {name}", v, row["value"], 5)
            c.check(f"{key}: SE of {name}", se, row["se"], 4)
