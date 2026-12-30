"""Sample size and power: the app (SciPy) against R's power functions and the pwr package."""
from __future__ import annotations

from vharness import R, app, case


def _value(out, start):
    rows = [r for t in out.elements if t["type"] == "table" for r in t["rows"]
            if str(r.get("item", "")).startswith(start)]
    assert rows, f"no item {start}"
    return rows[0]


def _exact_n(out, start="Required sample size"):
    """The unrounded sample size the app prints next to the rounded one."""
    return float(_value(out, start)["text"].split()[-1])


@case("power_ttest", "Sample size and power of t tests", "independent", "R power.t.test and pwr::pwr.t2n.test")
def ttest(c):
    ref = R("""p <- function(...) power.t.test(..., strict = TRUE, tol = 1e-12)
out$n <- p(delta = 5, sd = 10, power = .8)$n; out$power <- p(n = 25, delta = 5, sd = 10)$power
out$paired <- p(delta = 4, sd = 9, power = .9, type = 'paired')$n
out$one <- p(delta = 4, sd = 9, power = .9, type = 'one.sample', alternative = 'one.sided', sig.level = .01)$n
out$unequal <- pwr::pwr.t2n.test(n1 = 30, n2 = 60, d = .6)$power""")
    c.check("n per group, two-sample (exact solution, 2 decimals)", round(ref["n"], 2),
            _exact_n(app("power_ttest", {}), "Required sample size (group 1)"), 15)
    c.check("Power with n = 25", ref["power"], _value(app("power_ttest", {}, solve_for="power", n=25), "Power")["value"], 9)
    c.check("Pairs needed (paired)", round(ref["paired"], 2),
            _exact_n(app("power_ttest", {}, design="paired", diff=4, sd=9, power=0.9)), 15)
    c.check("n, one-sample, one-tailed α = 0.01", round(ref["one"], 2),
            _exact_n(app("power_ttest", {}, design="one", diff=4, sd=9, power=0.9, tails="one", alpha=0.01)), 15)
    out = app("power_ttest", {}, solve_for="power", effect_mode="d", d=0.6, n=30, ratio=2)
    c.check("Power with unequal groups (30 and 60)", ref["unequal"], _value(out, "Power")["value"], 6)


@case("power_anova", "Sample size and power of one-way ANOVA", "independent",
      "R power.anova.test and pwr::pwr.anova.test")
def anova(c):
    ref = R("""out$n <- pwr::pwr.anova.test(k = 3, f = .25, power = .8)$n
out$power <- pwr::pwr.anova.test(k = 4, f = .3, n = 20)$power
m <- c(10, 12, 15); out$means <- power.anova.test(groups = 3, between.var = var(m), within.var = 25, power = .8)$n""")
    c.check("n per group (exact solution, 2 decimals)", round(ref["n"], 2), _exact_n(app("power_anova", {})), 15)
    c.check("Power, k = 4, f = 0.3, n = 20", ref["power"],
            _value(app("power_anova", {}, solve_for="power", k=4, f=0.3, n=20), "Power")["value"], 9)
    c.check("n from group means", round(ref["means"], 2),
            _exact_n(app("power_anova", {}, effect_mode="means", means="10, 12, 15", sd=5)), 15)


@case("power_proportions", "Sample size for two proportions", "independent", "R power.prop.test and pwr::pwr.2p.test")
def proportions(c):
    ref = R("""n <- power.prop.test(p1 = .3, p2 = .5, power = .8, tol = 1e-12)$n; out$n <- n
out$h <- pwr::pwr.2p.test(h = pwr::ES.h(.3, .5), power = .8)$n
out$cc <- n/4*(1 + sqrt(1 + 4/(n*0.2)))^2
out$power <- power.prop.test(p1 = .3, p2 = .5, n = 80)$power""")
    rows = {r["key"]: r for r in app("power_proportions", {}).rows("Required sample size")}
    c.check("n, pooled normal approximation", ref["n"], rows["pooled"]["exact"], 9)
    c.check("n, with continuity correction", ref["cc"], rows["cc"]["exact"], 9)
    c.check("n, arcsine transformation", ref["h"], rows["arcsine"]["exact"], 7)
    out = app("power_proportions", {}, solve_for="power", n=80)
    row = next(r for t in out.elements if t["type"] == "table" for r in t["rows"]
               if r.get("key") == "pooled" or str(r.get("item", "")).startswith("Power"))
    c.check("Power with n = 80", ref["power"], row.get("power", row.get("value")), 9)


@case("power_survival", "Events needed for a log-rank test", "independent",
      "Schoenfeld (1981) and Freedman (1982) formulas written out in R")
def survival(c):
    ref = R("""za <- qnorm(.975); zb <- qnorm(.8); hr <- .6
out$s <- (za+zb)^2/(0.25*log(hr)^2); out$f <- (za+zb)^2*(1+hr)^2/(1-hr)^2""")
    out = app("power_survival", {})
    c.check("Events, Schoenfeld (2 decimals)", round(ref["s"], 2),
            _exact_n(out, "Required number of events (Schoenfeld)"), 15)
    c.check("Events, Freedman (2 decimals)", round(ref["f"], 2),
            _exact_n(out, "Required number of events (Freedman)"), 15)


@case("power_correlation", "Sample size and power for a correlation", "independent", "pwr::pwr.r.test")
def correlation(c):
    ref = R("""out$n <- pwr::pwr.r.test(r = .3, power = .8)$n; out$power <- pwr::pwr.r.test(r = .4, n = 40)$power""")
    c.check("n for r = 0.3 (2 decimals)", round(ref["n"], 2), _exact_n(app("power_correlation", {})), 15)
    c.check("Power, r = 0.4, n = 40", ref["power"],
            _value(app("power_correlation", {}, solve_for="power", r=0.4, n=40), "Power")["value"], 6)
