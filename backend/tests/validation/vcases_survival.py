"""Survival analysis: the app (Python) against R's survival package, lifelines,
and worked examples shipped with SciPy."""
from __future__ import annotations

import math

import numpy as np

from vharness import R, app, case, rdata

_KM = """suppressPackageStartupMessages(library(survival))
d <- data.frame(time = inp$time, status = inp$status, g = factor(inp$g, levels = unique(inp$g)))
f <- survfit(Surv(time, status) ~ g, d, conf.type = 'log-log')
tab <- summary(f)$table; out$median <- unname(tab[, 'median']); out$lcl <- unname(tab[, '0.95LCL'])
out$ucl <- unname(tab[, '0.95UCL']); out$events <- unname(tab[, 'events']); out$n <- unname(tab[, 'records'])
s <- summary(f, times = inp$at, extend = FALSE)
out$surv <- s$surv; out$se <- s$std.err; out$lo <- s$lower; out$hi <- s$upper; out$risk <- s$n.risk
tau <- min(tapply(d$time, d$g, max))
rm <- summary(f, rmean = tau)$table; out$rmean <- unname(rm[, 'rmean']); out$rmse <- unname(rm[, 'se(rmean)'])
x <- survdiff(Surv(time, status) ~ g, d); out$chi <- x$chisq; out$df <- length(x$n) - 1
out$p <- pchisq(x$chisq, out$df, lower.tail = FALSE); out$obs <- unname(x$obs); out$exp <- unname(x$exp)
out$v11 <- x$var[1, 1]
"""


def _km(c, time, status, group, at, tarone=False):
    data = {"time": [float(t) for t in time], "status": [float(s) for s in status], "g": [str(g) for g in group]}
    ref = R(_KM, at=at, **{"time": data["time"], "status": data["status"], "g": data["g"]})
    out = app("kaplan_meier", data, time="time", event="status", group="g", times=", ".join(map(str, at)),
              show_rmst=True, tarone_ware=True, trend=True)
    names = list(dict.fromkeys(data["g"]))
    summary = {r["group"]: r for r in out.rows("Summary of survival")}
    assert list(summary) == names or sorted(summary) == sorted(names)
    for i, name in enumerate(names):
        row = summary[name]
        c.check(f"{name}: events", ref["events"][i], row["events"], 15)
        for key, ref_key, label in (("median", "median", "median"), ("lo", "lcl", "median CI lower"),
                                    ("hi", "ucl", "median CI upper")):
            value = ref[ref_key][i]
            c.check(f"{name}: {label}", math.nan if value in (None, "NA") else value, row[key], 12)
        c.check(f"{name}: restricted mean", ref["rmean"][i], row["rmst"], 10)
        c.check(f"{name}: SE of restricted mean", ref["rmse"][i], row["rmst_se"], 9)
    rows = out.rows("Survival proportions at chosen times")
    order = [r for name in names for r in rows if r["group"] == name and r.get("surv") is not None]
    c.each("S(t)", ref["surv"], [r["surv"] for r in order], 11)
    c.each("Greenwood SE", ref["se"], [r["se"] for r in order], 10)
    c.each("95% CI (log-log) lower", ref["lo"], [r["lo"] for r in order], 9)
    c.each("95% CI (log-log) upper", ref["hi"], [r["hi"] for r in order], 9)
    c.each("Number at risk", ref["risk"], [r["at_risk"] for r in order], 15)
    test = out.row("Comparison of survival curves", test="Log-rank (Mantel–Cox)")
    c.check("Log-rank χ²", ref["chi"], test["chi2"], 10)
    c.check("Log-rank P", ref["p"], test["p"], 8)
    observed = {r["group"]: r for r in out.rows("Observed and expected")}
    c.each("Expected events", ref["exp"], [observed[n]["e"] for n in names], 10)
    return ref, out, data, names


@case("kaplan_meier", "Kaplan–Meier and log-rank test, two groups", "independent",
      "R survival (survfit, survdiff) and lifelines; survival data set aml")
def aml(c):
    from lifelines.statistics import logrank_test
    d = rdata("aml", "survival")
    ref, out, data, names = _km(c, d["time"], d["status"], d["x"], [10, 20, 30])
    hr = out.row("Hazard ratio", method="Mantel")
    c.check("Mantel–Haenszel hazard ratio", math.exp((ref["obs"][0] - ref["exp"][0]) / ref["v11"]), hr["ratio"], 9)
    g = np.array(data["g"])
    t, e = np.array(data["time"]), np.array(data["status"])
    a, b = g == names[0], g == names[1]
    for weightings, label in (("wilcoxon", "Gehan–Breslow–Wilcoxon"), ("tarone-ware", "Tarone–Ware")):
        res = logrank_test(t[a], t[b], e[a], e[b], weightings=weightings)
        row = out.row("Comparison of survival curves", test=label)
        c.check(f"{label} χ²", res.test_statistic, row["chi2"], 10)
        c.check(f"{label} P", res.p_value, row["p"], 8)


@case("kaplan_meier", "Kaplan–Meier, four groups and the trend test", "independent",
      "R survival; trend statistic written out in R from the log-rank scores; survival data set veteran")
def veteran(c):
    d = rdata("veteran", "survival")
    ref, out, data, names = _km(c, d["time"], d["status"], d["celltype"], [30, 90, 180])
    trend = R("""suppressPackageStartupMessages(library(survival))
x <- survdiff(Surv(time, status) ~ factor(g, levels = unique(g)), data.frame(time = inp$time, status = inp$status, g = inp$g))
s <- seq_along(x$obs); u <- x$obs - x$exp; out$chi <- sum(s*u)^2/as.numeric(t(s) %*% x$var %*% s)""",
              time=data["time"], status=data["status"], g=data["g"])
    c.check("Log-rank test for trend χ²", trend["chi"],
            out.row("Comparison of survival curves", test="Log-rank test for trend")["chi2"], 10)


@case("kaplan_meier", "Worked examples with published results", "published",
      "Examples and expected values shipped with SciPy's survival tests (scipy/stats/tests/test_survival.py), "
      "which cite the sources: Boston University BS704 (Kaplan–Meier) and Bland & Altman, BMJ 2004 (log-rank)")
def published(c):
    from scipy.stats.tests.test_survival import TestLogRank, TestSurvival
    s = TestSurvival
    for label, times, died, ref in (("Example 2", s.t2, s.d2, s.r2), ("Example 3", s.t3, s.d3, s.r3),
                                    ("Example 4", s.t4, s.d4, s.r4)):
        data = {"t": [float(v) for v in times], "e": [float(v) for v in died]}
        out = app("kaplan_meier", data, time="t", event="e", full_table=True)
        surv = [r["surv"] for r in out.rows("Survival proportions at each event time")]
        assert len(surv) >= 1
        distinct = sorted(set(data["t"]))
        value = dict(zip(distinct, surv))
        # SciPy lists the survival at each distinct time
        for t, expected in zip(distinct, ref):
            c.check(f"{label}: S({t:g})", expected, value[t], abs_tol=1e-3,
                    note="published to three decimals")
    params = next(m for m in TestLogRank.test_log_rank.pytestmark if m.name == "parametrize").args[1]
    for i, (x, y, statistic, pvalue) in enumerate(params, start=1):
        time, event, group = [], [], []
        for name, (uncensored, right) in (("x", x), ("y", y)):
            time += list(map(float, uncensored)) + list(map(float, right))
            event += [1.0] * len(uncensored) + [0.0] * len(right)
            group += [name] * (len(uncensored) + len(right))
        out = app("kaplan_meier", {"t": time, "e": event, "g": group}, time="t", event="e", group="g")
        row = out.row("Comparison of survival curves", test="Log-rank (Mantel–Cox)")
        # the test file gives the chi-square and the two-sided P first
        c.check(f"Log-rank example {i}: χ²", statistic, row["chi2"], 9)
        c.check(f"Log-rank example {i}: P", pvalue[0], row["p"], 7)
