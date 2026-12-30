"""ANOVA, rank tests and mixed models: the app (R) against Python libraries
(SciPy, statsmodels, scikit-posthocs) and formulas written out in NumPy."""
from __future__ import annotations

import itertools

import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf
from scipy import stats

from vharness import R, app, case, rdata

_EFFECT = {"ctrl": "ctrl", "trt1": "trt1", "trt2": "trt2"}


def _plant():
    d = rdata("PlantGrowth")
    names = ["ctrl", "trt1", "trt2"]
    return names, {g: [w for w, gg in zip(d["weight"], d["group"]) if gg == g] for g in names}


def _pairs(rows):
    """Comparison rows keyed by the pair of names, difference as first − second."""
    out = {}
    for r in rows:
        a, b = [s.strip() for s in r["Comparison"].split("−")]
        out[a, b] = r
    return out


def _comparison(c, label, rows, a, b, diff, p, lower=None, upper=None, digits=8):
    table = _pairs(rows)
    if (a, b) in table:
        r, sign = table[a, b], 1
    else:
        r, sign = table[b, a], -1
    c.check(f"{label} {a} − {b}: difference", diff, sign * r["diff"], digits)
    if p is not None:
        c.check(f"{label} {a} − {b}: P", p, r["p"], digits)
    if lower is not None:
        lo, hi = (r["lower"], r["upper"]) if sign == 1 else (-r["upper"], -r["lower"])
        c.check(f"{label} {a} − {b}: CI lower", lower, lo, digits)
        c.check(f"{label} {a} − {b}: CI upper", upper, hi, digits)


@case("anova_oneway", "Tukey comparisons, Brown–Forsythe and Bartlett tests", "independent",
      "statsmodels pairwise_tukeyhsd, SciPy levene and bartlett; R data set PlantGrowth")
def plant(c):
    from statsmodels.stats.multicomp import pairwise_tukeyhsd
    names, g = _plant()
    values = [v for n in names for v in g[n]]
    groups = [n for n in names for _ in g[n]]
    out = app("anova_oneway", g, columns=names)
    f = stats.f_oneway(*g.values())
    row = out.row("One-way ANOVA", Source="Between")
    c.check("F", f.statistic, row["F"], 10)
    c.check("P", f.pvalue, row["p"], 9)
    tk = pairwise_tukeyhsd(values, groups)
    rows = out.rows("Multiple comparisons")
    for k, (a, b) in enumerate(itertools.combinations(tk.groupsunique, 2)):
        # statsmodels reports second − first
        _comparison(c, "Tukey", rows, a, b, -tk.meandiffs[k], tk.pvalues[k], -tk.confint[k][1], -tk.confint[k][0],
                    digits=5)
    lv = stats.levene(*g.values(), center="median")
    bt = stats.bartlett(*g.values())
    c.check("Brown–Forsythe F", lv.statistic, out.row("Equal variances", Test="Brown")["statistic"], 10)
    c.check("Brown–Forsythe P", lv.pvalue, out.row("Equal variances", Test="Brown")["p"], 9)
    c.check("Bartlett K²", bt.statistic, out.row("Equal variances", Test="Bartlett")["statistic"], 10)
    c.check("Bartlett P", bt.pvalue, out.row("Equal variances", Test="Bartlett")["p"], 9)


@case("anova_oneway", "Dunnett and Šidák comparisons with a control", "independent",
      "SciPy dunnett and t distribution; R data set PlantGrowth")
def dunnett(c):
    names, g = _plant()
    out = app("anova_oneway", g, columns=names, compare="control", control="ctrl", posthoc="dunnett")
    ref = stats.dunnett(g["trt1"], g["trt2"], control=g["ctrl"], random_state=np.random.default_rng(1))
    rows = out.rows("Multiple comparisons")
    for k, name in enumerate(["trt1", "trt2"]):
        row = _pairs(rows)[name, "ctrl"]
        c.check(f"Dunnett {name} − ctrl: difference", np.mean(g[name]) - np.mean(g["ctrl"]), row["diff"], 11)
        c.check(f"Dunnett {name} − ctrl: P", ref.pvalue[k], row["p"], abs_tol=2e-3,
                note="both integrate numerically")
    out = app("anova_oneway", g, columns=names, compare="control", control="ctrl", posthoc="sidak")
    n = {k: len(v) for k, v in g.items()}
    df = sum(n.values()) - 3
    mse = sum(np.var(v, ddof=1) * (len(v) - 1) for v in g.values()) / df
    for name in ["trt1", "trt2"]:
        t = (np.mean(g[name]) - np.mean(g["ctrl"])) / np.sqrt(mse * (1 / n[name] + 1 / n["ctrl"]))
        p = 1 - (1 - 2 * stats.t.sf(abs(t), df)) ** 2
        c.check(f"Šidák {name} − ctrl: P", p, _pairs(out.rows("Multiple comparisons"))[name, "ctrl"]["p"], 9)


@case("anova_oneway", "Welch and Brown–Forsythe ANOVA, Games–Howell comparisons", "independent",
      "statsmodels anova_oneway and pairwise_tukeyhsd(use_var='unequal'); R data set chickwts")
def welch(c):
    from statsmodels.stats.multicomp import pairwise_tukeyhsd
    from statsmodels.stats.oneway import anova_oneway
    d = rdata("chickwts")
    names = sorted(set(d["feed"]))
    g = {n: [w for w, f in zip(d["weight"], d["feed"]) if f == n] for n in names}
    for variant, use_var, label in (("welch", "unequal", "Welch"), ("brown_forsythe", "bf", "Brown–Forsythe")):
        ref = anova_oneway(list(g.values()), use_var=use_var, welch_correction=True)
        out = app("anova_oneway", g, columns=names, variant=variant, posthoc="games_howell")
        row = out.tables("Welch's ANOVA" if variant == "welch" else "Brown")[0]["rows"][0]
        c.check(f"{label} F", ref.statistic, row["F"], 10)
        # statsmodels labels the mean-square df differently for Brown-Forsythe: compare the denominator df
        c.check(f"{label} denominator df", ref.df_denom, row["df2"], 10)
        c.check(f"{label} P", ref.pvalue2 if use_var == "bf" and hasattr(ref, "pvalue2") else ref.pvalue,
                row["p"], 8)
    tk = pairwise_tukeyhsd([v for n in names for v in g[n]], [n for n in names for _ in g[n]], use_var="unequal")
    rows = app("anova_oneway", g, columns=names, variant="welch", posthoc="games_howell").rows("Multiple comparisons")
    for k, (a, b) in enumerate(itertools.combinations(tk.groupsunique, 2)):
        if k % 3 == 0:
            _comparison(c, "Games–Howell", rows, a, b, -tk.meandiffs[k], tk.pvalues[k], digits=4)


@case("anova_oneway", "One-way ANOVA from mean, SD and N", "independent",
      "SciPy f_oneway on the raw values; R data set PlantGrowth")
def from_summary(c):
    names, g = _plant()
    data = {"g": names, "mean": [float(np.mean(v)) for v in g.values()],
            "sd": [float(np.std(v, ddof=1)) for v in g.values()], "n": [len(v) for v in g.values()]}
    out = app("anova_oneway", data, layout="summary", group="g", mean="mean", error="sd", n="n")
    f = stats.f_oneway(*g.values())
    row = out.row("One-way ANOVA", Source="Between")
    c.check("F", f.statistic, row["F"], 10)
    c.check("P", f.pvalue, row["p"], 9)


@case("kruskal_wallis", "Kruskal–Wallis test and Dunn's comparisons (with ties)", "independent",
      "SciPy kruskal, scikit-posthocs posthoc_dunn; R data set airquality (Ozone by month)")
def kruskal(c):
    import scikit_posthocs as ph
    d = rdata("airquality")
    names = [str(m) for m in (5, 6, 7, 8, 9)]
    g = {n: [o for o, m in zip(d["Ozone"], d["Month"]) if str(m) == n and o is not None] for n in names}
    values = [v for n in names for v in g[n]]
    groups = [n for n in names for _ in g[n]]
    out = app("kruskal_wallis", {"y": values, "month": ["m" + s for s in groups]}, layout="long", dep="y",
              group="month")
    ref = stats.kruskal(*g.values())
    row = out.rows("Kruskal–Wallis test")[0]
    c.check("H", ref.statistic, row["H"], 11)
    c.check("P", ref.pvalue, row["p"], 9)
    frame = pd.DataFrame({"y": values, "g": ["m" + s for s in groups]})
    dunn = ph.posthoc_dunn(frame, val_col="y", group_col="g", p_adjust="bonferroni")
    for (a, b), r in _pairs(out.rows("Dunn")).items():
        c.check(f"Dunn {a} vs {b}: adjusted P", dunn.loc[a, b], r["p"], 9)


@case("friedman", "Friedman test", "independent", "SciPy friedmanchisquare; R data set warpbreaks arranged in blocks")
def friedman(c):
    d = rdata("stack.loss")
    a = rdata("attitude")
    cols = {k: a[k] for k in ("rating", "complaints", "privileges", "learning")}
    out = app("friedman", cols, columns=list(cols))
    ref = stats.friedmanchisquare(*cols.values())
    row = out.rows("Friedman test")[0]
    c.check("Chi-square", ref.statistic, row["chi2"], 11)
    c.check("P", ref.pvalue, row["p"], 9)
    c.check("Kendall's W", ref.statistic / (len(cols["rating"]) * (len(cols) - 1)), row["W"], 11)
    ranks = stats.rankdata(np.column_stack(list(cols.values())), axis=1)
    n, k = ranks.shape
    z = (ranks[:, 0].sum() - ranks[:, 1].sum()) / np.sqrt(n * k * (k + 1) / 6)
    p = min(1.0, 6 * 2 * stats.norm.sf(abs(z)))
    r = _pairs(out.rows("Dunn"))["rating", "complaints"]
    c.check("Dunn rating vs complaints: z", z, r["z"], 11)
    c.check("Dunn rating vs complaints: adjusted P", p, r["p"], 9)


@case("anova_rm_oneway", "Repeated-measures one-way ANOVA with Greenhouse–Geisser correction", "independent",
      "statsmodels AnovaRM; sphericity epsilons written out in NumPy; R data set attitude")
def rm_oneway(c):
    from statsmodels.stats.anova import AnovaRM
    a = rdata("attitude")
    cols = {k: a[k] for k in ("complaints", "learning", "raises", "advance")}
    Y = np.column_stack(list(cols.values())).astype(float)
    n, k = Y.shape
    long = pd.DataFrame({"y": Y.ravel(), "s": np.repeat(np.arange(n), k), "c": np.tile(np.arange(k), n)})
    ref = AnovaRM(long, "y", "s", within=["c"]).fit().anova_table
    S = np.cov(Y, rowvar=False)
    P = np.eye(k) - 1 / k
    D = P @ S @ P
    gg = np.trace(D) ** 2 / ((k - 1) * np.trace(D @ D))
    hf = min(1.0, (n * (k - 1) * gg - 2) / ((k - 1) * (n - 1 - (k - 1) * gg)))
    out = app("anova_rm_oneway", cols, columns=list(cols), sphericity="gg")
    row = out.row("Repeated-measures", Source="Treatment")
    F = float(ref["F Value"].iloc[0])
    c.check("F", F, row["F"], 10)
    c.check("Greenhouse–Geisser ε", gg, out.rows("Sphericity")[0]["gg"], 9)
    c.check("Huynh–Feldt ε", hf, out.rows("Sphericity")[0]["hf"], 6)
    c.check("P (Greenhouse–Geisser)", stats.f.sf(F, gg * (k - 1), gg * (k - 1) * (n - 1)), row["p"], 8)
    out = app("anova_rm_oneway", cols, columns=list(cols), sphericity="assume")
    c.check("P (sphericity assumed)", ref["Pr > F"].iloc[0], out.row("Repeated-measures", Source="Treatment")["p"], 8)


def _sm_anova(data: pd.DataFrame, formula: str, typ: int):
    fit = smf.ols(formula, data=data).fit()
    return sm.stats.anova_lm(fit, typ=typ), fit


def _factorial(c, frame: pd.DataFrame, dep: str, factors: list[str], label: str, ss_type: str, model: str = "full"):
    terms = [f"C({f}, Sum)" for f in factors]
    formula = f"{dep} ~ " + (" * " if model == "full" else " + ").join(terms)
    ref, fit = _sm_anova(frame, formula, int(ss_type))
    out = app("anova_factorial", {k: frame[k].tolist() for k in frame}, dep=dep, factors=factors, ss_type=ss_type,
              model=model, posthoc="none")
    rows = {r["Source"]: r for r in out.rows("ANOVA table")}
    names = {f"C({f}, Sum)": f for f in factors}
    for term, ref_row in ref.iterrows():
        if term == "Intercept":
            continue
        key = "Residual" if term == "Residual" else " × ".join(names[t] for t in term.split(":"))
        c.check(f"{label}: SS {key}", ref_row["sum_sq"], rows[key]["SS"], 9)
        if term != "Residual":
            c.check(f"{label}: F {key}", ref_row["F"], rows[key]["F"], 9)
            c.check(f"{label}: P {key}", ref_row["PR(>F)"], rows[key]["p"], 7)


@case("anova_factorial", "Two-way ANOVA, balanced", "independent", "statsmodels anova_lm; R data set warpbreaks")
def warpbreaks(c):
    d = pd.DataFrame(rdata("warpbreaks"))
    _factorial(c, d, "breaks", ["wool", "tension"], "type III", "3")


@case("anova_factorial", "Two-way ANOVA, unbalanced, type III and type II sums of squares", "independent",
      "statsmodels anova_lm; R data set warpbreaks with rows removed")
def unbalanced(c):
    d = pd.DataFrame(rdata("warpbreaks")).drop(index=[0, 1, 2, 10, 20, 30, 31]).reset_index(drop=True)
    _factorial(c, d, "breaks", ["wool", "tension"], "type III", "3")
    _factorial(c, d, "breaks", ["wool", "tension"], "type II", "2")


@case("anova_factorial", "Three-way ANOVA", "independent", "statsmodels anova_lm; R data set npk")
def npk(c):
    d = pd.DataFrame(rdata("npk"))[["yield", "N", "P", "K"]].rename(columns={"yield": "crop"})
    d[["N", "P", "K"]] = "l" + d[["N", "P", "K"]].astype(str)
    _factorial(c, d, "crop", ["N", "P", "K"], "type III", "3")


@case("anova_factorial", "Two-way ANOVA from mean, SD and N", "independent",
      "statsmodels anova_lm on the raw values; R data set warpbreaks")
def factorial_summary(c):
    d = pd.DataFrame(rdata("warpbreaks"))
    g = d.groupby(["wool", "tension"])["breaks"]
    s = g.agg(["mean", "std", "count"]).reset_index()
    out = app("anova_factorial", {"wool": s["wool"].tolist(), "tension": s["tension"].tolist(),
                                  "mean": s["mean"].tolist(), "sd": s["std"].tolist(), "n": s["count"].tolist()},
              layout="summary", factors=["wool", "tension"], mean="mean", error="sd", n="n", posthoc="none")
    ref, _ = _sm_anova(d, "breaks ~ C(wool, Sum) * C(tension, Sum)", 3)
    rows = {r["Source"]: r for r in out.rows("ANOVA table")}
    for term, key in (("C(wool, Sum)", "wool"), ("C(tension, Sum)", "tension"),
                      ("C(wool, Sum):C(tension, Sum)", "wool × tension")):
        c.check(f"F {key}", ref.loc[term, "F"], rows[key]["F"], 9)


@case("anova_mixed", "Two-way repeated-measures ANOVA (both factors within subjects)", "independent",
      "statsmodels AnovaRM; R data set CO2-style complete design generated from attitude")
def rm_two_way(c):
    from statsmodels.stats.anova import AnovaRM
    a = rdata("attitude")
    cols = ["rating", "complaints", "privileges", "learning", "raises", "critical"]
    rows = []
    for i in range(len(a["rating"])):
        for k, col in enumerate(cols):
            rows.append((f"s{i}", f"t{k // 3}", f"d{k % 3}", float(a[col][i])))
    d = pd.DataFrame(rows, columns=["subject", "time", "dose", "y"])
    ref = AnovaRM(d, "y", "subject", within=["time", "dose"]).fit().anova_table
    out = app("anova_mixed", {k: d[k].tolist() for k in d}, dep="y", subject="subject", within=["time", "dose"],
              sphericity="none", posthoc="none")
    got = {r["Source"]: r for r in out.rows("Repeated-measures ANOVA")}
    for term, key in (("time", "time"), ("dose", "dose"), ("time:dose", "time × dose")):
        c.check(f"F {key}", ref.loc[term, "F Value"], got[key]["F"], 9)
        c.check(f"P {key}", ref.loc[term, "Pr > F"], got[key]["p"], 7)
        c.check(f"error df {key}", ref.loc[term, "Den DF"], got[key]["dfe"], 9)


@case("anova_mixed", "Mixed design: one between-subjects and one within-subjects factor", "independent",
      "R aov() with an Error stratum (a different code path from the app's); R data set ChickWeight (balanced part)")
def split_plot(c):
    d = pd.DataFrame(rdata("ChickWeight"))
    d = d[d["Time"].isin([0, 10, 20])]
    complete = d.groupby("Chick")["Time"].count()
    d = d[d["Chick"].isin(complete[complete == 3].index)]
    keep = d[["Chick", "Diet"]].drop_duplicates().groupby("Diet").head(9)["Chick"]   # balanced
    d = d[d["Chick"].isin(keep)]
    data = {"y": [float(v) for v in d["weight"]], "chick": [f"c{v}" for v in d["Chick"]],
            "time": [f"t{int(v):02d}" for v in d["Time"]], "diet": [f"d{v}" for v in d["Diet"]]}
    ref = R("""d <- data.frame(y = inp$y, chick = factor(inp$chick), time = factor(inp$time), diet = factor(inp$diet))
s <- summary(aov(y ~ diet * time + Error(chick), data = d))
a <- s[['Error: chick']][[1]]; b <- s[['Error: Within']][[1]]
out$between <- c(a[1, 'F value'], a[1, 'Pr(>F)'], a[2, 'Df'])
out$time <- c(b[1, 'F value'], b[1, 'Pr(>F)'], b[3, 'Df']); out$inter <- c(b[2, 'F value'], b[2, 'Pr(>F)'], b[3, 'Df'])""",
            **data)
    out = app("anova_mixed", data, dep="y", subject="chick", within=["time"], between=["diet"], sphericity="none",
              posthoc="none")
    got = {r["Source"]: r for r in out.rows("Repeated-measures ANOVA")}
    for key, term in (("between", "diet"), ("time", "time"), ("inter", "diet × time")):
        c.check(f"F {term}", ref[key][0], got[term]["F"], 9)
        c.check(f"P {term}", ref[key][1], got[term]["p"], 7)
        c.check(f"error df {term}", ref[key][2], got[term]["dfe"], 12)


def _sleepstudy():
    return pd.DataFrame(rdata("sleepstudy", "lme4"))


@case("mixed_model", "Random-intercept model (sleep deprivation study)", "independent",
      "statsmodels MixedLM (REML); lme4 data set sleepstudy")
def intercept_only(c):
    d = _sleepstudy()
    data = {"Reaction": d["Reaction"].tolist(), "Days": [float(v) for v in d["Days"]],
            "Subject": [f"s{v}" for v in d["Subject"]]}
    ref = smf.mixedlm("Reaction ~ Days", pd.DataFrame(data), groups="Subject").fit(reml=True, method=["lbfgs"])
    out = app("mixed_model", data, dep="Reaction", covariates=["Days"], random=["Subject"])
    rows = {r["Term"]: r for r in out.rows("Fixed-effect coefficients")}
    for term, key in (("Intercept", "Intercept"), ("Days", "Days")):
        c.check(f"Estimate {term}", ref.fe_params[key], rows[term]["est"], 6)
        c.check(f"SE {term}", ref.bse[key], rows[term]["se"], 4, note="two iterative optimisers")
    var = {r["Group"]: r for r in out.rows("Random effects")}
    c.check("Between-subject variance", float(ref.cov_re.iloc[0, 0]), var["Subject"]["Variance"], 3,
            note="two iterative optimisers")
    c.check("Residual variance", ref.scale, var["Residual"]["Variance"], 3)


@case("mixed_model", "Random intercept and slope (sleep deprivation study)", "independent",
      "R nlme::lme (a different fitting engine from the app's lme4); lme4 data set sleepstudy")
def slope(c):
    d = _sleepstudy()
    data = {"Reaction": d["Reaction"].tolist(), "Days": [float(v) for v in d["Days"]],
            "Subject": [f"s{v}" for v in d["Subject"]]}
    ref = R("""d <- data.frame(Reaction = inp$Reaction, Days = inp$Days, Subject = factor(inp$Subject))
m <- nlme::lme(Reaction ~ Days, random = ~ Days | Subject, data = d,
               control = nlme::lmeControl(msTol = 1e-10, tolerance = 1e-10))
t <- summary(m)$tTable; out$est <- unname(t[, 'Value']); out$se <- unname(t[, 'Std.Error'])
V <- nlme::getVarCov(m); out$v <- c(V[1,1], V[2,2]); out$cor <- V[1,2]/sqrt(V[1,1]*V[2,2]); out$res <- m$sigma^2
out$ll <- as.numeric(logLik(m))""", **data)
    out = app("mixed_model", data, dep="Reaction", covariates=["Days"], random=["Subject"], slope="Days")
    rows = out.rows("Fixed-effect coefficients")
    c.each("Fixed estimate", ref["est"], [r["est"] for r in rows], 7)
    c.each("Fixed SE", ref["se"], [r["se"] for r in rows], 4)
    var = out.rows("Random effects")
    c.check("Intercept variance", ref["v"][0], var[0]["Variance"], 3, note="two iterative optimisers")
    c.check("Slope variance", ref["v"][1], var[1]["Variance"], 3)
    c.check("Correlation", ref["cor"], out.row("Random effects", Effect="Correlation")["Correlation"], 3)
    c.check("Residual variance", ref["res"], var[-1]["Variance"], 4)
    c.check("REML log-likelihood", ref["ll"], out.row("Model fit", Measure="Log-likelihood")["value"], 8)


@case("nested_anova", "Nested t test and nested one-way ANOVA (balanced)", "independent",
      "SciPy t test and F test on the subgroup means; R data set PlantGrowth split into subgroups")
def nested(c):
    names, g = _plant()
    y, group, sub = [], [], []
    for n in names:
        for i, v in enumerate(g[n][:9]):
            y.append(v), group.append(n), sub.append(f"{n}-{i // 3}")
    means = {n: [float(np.mean(g[n][i * 3:i * 3 + 3])) for i in range(3)] for n in names}
    out = app("nested_anova", {"y": y, "g": group, "s": sub}, dep="y", group="g", nested="s")
    f = stats.f_oneway(*means.values())
    row = out.tables("Nested one-way ANOVA")[0]["rows"][0]
    c.check("F", f.statistic, row["F"], 8)
    c.check("P", f.pvalue, row["p"], 6)
    two = [i for i, n in enumerate(group) if n != "trt2"]
    out = app("nested_anova", {"y": [y[i] for i in two], "g": [group[i] for i in two], "s": [sub[i] for i in two]},
              dep="y", group="g", nested="s")
    t = stats.ttest_ind(means["ctrl"], means["trt1"])
    row = out.rows("Nested t test")[0]
    c.check("t", t.statistic, row["t"], 7)
    c.check("P", t.pvalue, row["p"], 5)


@case("anova_factorial", "Two-way ANOVA follow-up comparisons (Tukey on main effects, simple effects)",
      "independent", "written out in NumPy with SciPy's studentized range distribution; R data set warpbreaks")
def posthoc(c):
    d = pd.DataFrame(rdata("warpbreaks"))
    cells = d.groupby(["wool", "tension"])["breaks"]
    mean, var, n = cells.mean(), cells.var(ddof=1), 9
    df = len(d) - 6
    mse = float(var.mean())
    data = {k: d[k].tolist() for k in d}
    out = app("anova_factorial", data, dep="breaks", factors=["wool", "tension"], posthoc="both",
              posthoc_method="tukey", simple_factor="tension", simple_by="wool")
    rows = out.rows("Main effect comparisons: tension")
    marginal = d.groupby("tension")["breaks"].mean()
    for row in rows:
        a, b = [s.strip() for s in row["Comparison"].split("−")]
        diff = marginal[a] - marginal[b]
        se = np.sqrt(mse * 2 / (2 * n))
        c.check(f"tension {a} − {b}: difference", diff, row["diff"], 11)
        c.check(f"tension {a} − {b}: SE", se, row["se"], 10)
        c.check(f"tension {a} − {b}: Tukey P", stats.studentized_range.sf(abs(diff) / se * np.sqrt(2), 3, df),
                row["p"], 4)
    for row in out.rows("Simple effects"):
        a, b = [s.strip() for s in row["Comparison"].split("−")]
        wool = row["wool"]
        diff = mean[wool, a] - mean[wool, b]
        se = np.sqrt(mse * 2 / n)
        c.check(f"wool {wool}, {a} − {b}: difference", diff, row["diff"], 11)
        c.check(f"wool {wool}, {a} − {b}: Tukey P", stats.studentized_range.sf(abs(diff) / se * np.sqrt(2), 3, df),
                row["p"], 4)
    for row in out.rows("Estimated marginal means: wool × tension"):
        c.check(f"Cell mean {row['wool']} {row['tension']}", mean[row["wool"], row["tension"]], row["emmean"], 11)
        c.check(f"Cell SE {row['wool']} {row['tension']}", np.sqrt(mse / n), row["SE"], 10)


@case("anova_factorial", "Analysis of covariance (one factor and one covariate)", "independent",
      "statsmodels anova_lm, type III; R data set ToothGrowth")
def ancova(c):
    d = pd.DataFrame(rdata("ToothGrowth"))
    ref, _ = _sm_anova(d, "len ~ C(supp, Sum) + dose", 3)
    out = app("anova_factorial", {k: d[k].tolist() for k in d}, dep="len", factors=["supp"], covariates=["dose"],
              posthoc="none")
    rows = {r["Source"]: r for r in out.rows("ANCOVA table")}
    for term, key in (("C(supp, Sum)", "supp"), ("dose", "dose"), ("Residual", "Residual")):
        c.check(f"SS {key}", ref.loc[term, "sum_sq"], rows[key]["SS"], 10)
        if term != "Residual":
            c.check(f"F {key}", ref.loc[term, "F"], rows[key]["F"], 10)
            c.check(f"P {key}", ref.loc[term, "PR(>F)"], rows[key]["p"], 8)
