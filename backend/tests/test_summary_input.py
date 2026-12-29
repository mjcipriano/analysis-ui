"""Analyses and graphs fed with pre-computed summaries (mean, SD or SEM, N).

The reference for every number is the same analysis / graph run on the raw
values the summaries were calculated from.
"""
from __future__ import annotations

import json
import math

import numpy as np
import pandas as pd
import pytest
from scipy import stats

from analysis_ui.analyses import summary_data as sd_
from analysis_ui.core import registry, run_analysis
from analysis_ui.core.errors import AnalysisError
from analysis_ui.core.rbridge import r_info
from analysis_ui.graphs import GRAPHS, graph_figure, render_graph
from analysis_ui.graphs.registry import build_payload

registry.discover()
needs_r = pytest.mark.skipif(not r_info()["available"], reason="R is not available")

ERROR_TYPES = ("sd", "sem")


# ---------------------------------------------------------------------------
# data
# ---------------------------------------------------------------------------

def col(name, values, kind="continuous", levels=None):
    c = {"name": name, "type": kind, "values": list(values)}
    if levels:
        c["levels"] = list(levels)
    return c


def table_data(*cols):
    return {"columns": list(cols)}


def groups(seed: int, sizes, means, sds) -> dict[str, np.ndarray]:
    rng = np.random.default_rng(seed)
    names = ["Control", "Low", "Mid", "High", "Max"][:len(sizes)]
    return {g: rng.normal(m, s, n) for g, n, m, s in zip(names, sizes, means, sds)}


DATASETS = {
    "balanced": groups(1, (8, 8, 8), (10, 12, 15), (2, 2, 2)),
    "unequal_n": groups(2, (4, 13, 7, 25), (50, 58, 49, 71), (6, 11, 4, 15)),
    "tiny_n": groups(3, (2, 3, 2), (1.0, 1.5, 3.0), (0.2, 0.9, 0.1)),
    "large_values": groups(4, (6, 11, 9), (12000.5, 12003.0, 12010.0), (1.5, 4.0, 2.5)),
    "small_values": groups(5, (10, 5, 16), (2e-4, 3e-4, 2.5e-4), (4e-5, 6e-5, 3e-5)),
}


def raw_long(g: dict) -> dict:
    values = [float(v) for x in g.values() for v in x]
    labels = [k for k, x in g.items() for _ in x]
    return table_data(col("Value", values), col("Group", labels, "nominal", list(g)))


def stats_of(x: np.ndarray, error_type: str) -> tuple[float, float, int]:
    n = len(x)
    sd = float(np.std(x, ddof=1)) if n > 1 else None
    if sd is not None and error_type == "sem":
        sd = sd / math.sqrt(n)
    return float(np.mean(x)), sd, n


def summary(g: dict, error_type: str = "sd") -> dict:
    rows = [stats_of(x, error_type) for x in g.values()]
    return table_data(col("Group", list(g), "nominal", list(g)), col("Mean", [r[0] for r in rows]),
                      col(error_type.upper(), [r[1] for r in rows]), col("N", [r[2] for r in rows]))


RAW = {"layout": "long", "dep": "Value", "group": "Group"}


def opts(error_type: str = "sd", **kw) -> dict:
    return {"layout": "summary", "group": "Group", "mean": "Mean", "error": error_type.upper(),
            "error_type": error_type, "n": "N", **kw}


def graph_opts(error_type: str = "sd", **kw) -> dict:
    o = opts(error_type)
    o["error_col"] = o.pop("error")
    return {**o, **kw}                       # on a graph "error" is the kind of error bar


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def ok(aid, data, options):
    out = run_analysis(aid, data, options)
    assert out["status"] == "ok", out.get("message")
    return out["results"]


def err(aid, data, options) -> str:
    out = run_analysis(aid, data, options)
    assert out["status"] == "error", out
    msg = out["message"]
    assert len(msg) > 25
    for bad in ("Error in", "object '", "subscript", "Traceback", "KeyError", "TypeError", "ValueError"):
        assert bad not in msg, msg
    return msg


def tables(res) -> dict[str, dict]:
    return {e["title"]: e for e in res["elements"] if e["type"] == "table"}


def texts(res) -> str:
    return " ".join(e["content"] for e in res["elements"] if e["type"] == "text")


def same(a, b, rel=1e-7, abs_=1e-9, where=""):
    if isinstance(a, float) or isinstance(b, float):
        assert a is not None and b is not None, (where, a, b)
        assert b == pytest.approx(a, rel=rel, abs=abs_), (where, a, b)
    else:
        assert a == b, (where, a, b)


def assert_same_tables(raw, summ, *, key_of=None, require: tuple = ()) -> int:
    """Every number of every table of the summary result equals the one of the
    raw-data result. Returns how many cells were compared."""
    r, s = tables(raw), tables(summ)
    for title in require:
        assert title in s, (title, list(s))
    checked = 0
    for title, table in s.items():
        assert title in r, f"table {title!r} only exists for summary data"
        rows = r[title]["rows"]
        key = (key_of or {}).get(title)
        if key:
            by = {row[key]: row for row in rows}
            pairs = [(by[row[key]], row) for row in table["rows"]]
        else:
            assert len(rows) == len(table["rows"]), title
            pairs = list(zip(rows, table["rows"]))
        for a, b in pairs:
            for k, v in b.items():
                same(a[k], v, where=(title, k))
                checked += 1
    return checked


# ---------------------------------------------------------------------------
# pseudo values
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("n,mean,sd", [(1, 3.0, float("nan")), (2, -4.0, 0.5), (7, 1e6, 0.01), (1000, 2e-6, 3e-7),
                                       (5, 3.0, 0.0)])
def test_pseudo_values_have_exactly_the_given_statistics(n, mean, sd):
    v = sd_.pseudo_values(n, mean, sd)
    assert len(v) == n
    assert np.mean(v) == pytest.approx(mean, rel=1e-12)
    if n > 1:
        assert np.std(v, ddof=1) == pytest.approx(sd, rel=1e-6, abs=1e-12)


# ---------------------------------------------------------------------------
# unpaired t test
# ---------------------------------------------------------------------------

TWO = {"balanced": groups(11, (9, 9), (10, 13), (2, 2.5)), "unequal_n": groups(12, (4, 21), (100, 112), (15, 6)),
       "tiny_n": groups(13, (2, 2), (1, 4), (0.5, 0.7)), "no_effect": groups(14, (30, 12), (5, 5), (1, 3))}


@pytest.mark.parametrize("name", TWO)
@pytest.mark.parametrize("error_type", ERROR_TYPES)
@pytest.mark.parametrize("test,tails", [("welch", "two-sided"), ("student", "two-sided"), ("student", "greater"),
                                        ("welch", "less")])
def test_unpaired_t_equals_raw(name, error_type, test, tails):
    g = TWO[name]
    extra = {"test": test, "tails": tails, "conf_level": 90}
    raw = ok("ttest_unpaired", raw_long(g), {**RAW, **extra})
    res = ok("ttest_unpaired", summary(g, error_type), opts(error_type, **extra))
    n = assert_same_tables(raw, res, require=("How big is the difference?", "F test to compare variances",
                                             "Descriptive statistics"))
    assert n > 30
    assert "summary data" in texts(res) and "normality" in texts(res)


def test_unpaired_t_matches_scipy_from_stats():
    g = TWO["unequal_n"]
    res = ok("ttest_unpaired", summary(g), opts())
    a, b = g.values()
    ref = stats.ttest_ind_from_stats(b.mean(), b.std(ddof=1), len(b), a.mean(), a.std(ddof=1), len(a), equal_var=False)
    row = tables(res)["Unpaired t test (Welch)"]["rows"][0]
    assert row["t"] == pytest.approx(ref.statistic, rel=1e-12)
    assert row["p"] == pytest.approx(ref.pvalue, rel=1e-10)


def test_unpaired_t_offers_a_graph_with_the_same_columns():
    res = ok("ttest_unpaired", summary(TWO["balanced"]), opts(normality=True))
    assert "individual values" in texts(res)
    g = next(e["graph"] for e in res["elements"] if e["type"] == "graph")
    payload = build_payload({"type": g["type"], "options": g["options"]}, summary(TWO["balanced"]))[0]
    assert len(payload["frames"]["summary"]) == 2 and len(payload["computed"]["brackets"]) == 1


def test_wrong_error_type_is_questioned():
    res = ok("ttest_unpaired", summary(TWO["balanced"], "sem"), {**opts("sem"), "error_type": "sd"})
    assert any("looks like a standard error" in w["content"] for w in res["elements"]
               if w["type"] == "text" and w["kind"] == "warning")


# ---------------------------------------------------------------------------
# one-way ANOVA
# ---------------------------------------------------------------------------

ONEWAY_POSTHOC = ["tukey", "bonferroni", "sidak", "holm_sidak", "lsd", "games_howell", "fdr"]


@needs_r
@pytest.mark.parametrize("name", DATASETS)
@pytest.mark.parametrize("error_type", ERROR_TYPES)
def test_oneway_equals_raw_with_tukey_and_trend(name, error_type):
    g = DATASETS[name]
    extra = {"trend": True, "control": ""}
    raw = ok("anova_oneway", raw_long(g), {**RAW, **extra})
    res = ok("anova_oneway", summary(g, error_type), opts(error_type, **extra))
    n = assert_same_tables(raw, res, key_of={"Equal variances": "Test"},
                           require=("One-way ANOVA", "Effect size", "Multiple comparisons: all pairs",
                                    "Test for linear trend", "Equal variances"))
    assert n > 60
    assert [r["Test"] for r in tables(res)["Equal variances"]["rows"]] == ["Bartlett"]
    assert "Normality of residuals" not in tables(res) and "summary data" in texts(res)


@needs_r
@pytest.mark.parametrize("variant", ["ordinary", "welch", "brown_forsythe"])
@pytest.mark.parametrize("posthoc", ONEWAY_POSTHOC)
def test_oneway_every_follow_up_equals_raw(variant, posthoc):
    g = DATASETS["unequal_n"]
    extra = {"variant": variant, "posthoc": posthoc, "trend": True}
    raw = ok("anova_oneway", raw_long(g), {**RAW, **extra})
    res = ok("anova_oneway", summary(g), opts(**extra))
    assert_same_tables(raw, res, key_of={"Equal variances": "Test"}, require=("Multiple comparisons: all pairs",))


@needs_r
@pytest.mark.parametrize("variant", ["ordinary", "welch"])
@pytest.mark.parametrize("error_type", ERROR_TYPES)
def test_oneway_dunnett_equals_raw(variant, error_type):
    g = DATASETS["unequal_n"]
    extra = {"variant": variant, "posthoc": "dunnett", "compare": "control", "control": "Low"}
    raw = ok("anova_oneway", raw_long(g), {**RAW, **extra})
    res = ok("anova_oneway", summary(g, error_type), opts(error_type, **extra))
    title = "Multiple comparisons: each group vs Low"
    assert_same_tables(raw, res, key_of={"Equal variances": "Test"}, require=(title,))


@needs_r
def test_oneway_singleton_group_and_graph_link():
    g = dict(DATASETS["balanced"], Lone=np.array([11.0]))
    res = ok("anova_oneway", summary(g), opts(qq_plot=True))
    ref = ok("anova_oneway", raw_long(g), {**RAW})
    same(tables(ref)["One-way ANOVA"]["rows"][0]["F"], tables(res)["One-way ANOVA"]["rows"][0]["F"])
    titles = [e["title"] for e in res["elements"] if e["type"] == "plot"]
    assert titles == ["Group means with 95% confidence intervals"]
    graphs = [e["graph"] for e in res["elements"] if e["type"] == "graph"]
    assert [x["type"] for x in graphs] == ["column_bar"]
    build_payload(graphs[0], summary(g))


# ---------------------------------------------------------------------------
# two-way ANOVA
# ---------------------------------------------------------------------------

def two_way(seed: int, sizes: list[list[int]], spread: float = 2.0):
    """raw long data and {(a, b): values} for a two-factor design."""
    rng = np.random.default_rng(seed)
    a_levels = ["Veh", "Drug", "Combo"][:len(sizes)]
    b_levels = ["WT", "KO", "Het"][:len(sizes[0])]
    cells = {}
    for i, a in enumerate(a_levels):
        for j, b in enumerate(b_levels):
            cells[(a, b)] = rng.normal(10 + 3 * i - 2 * j + 1.5 * i * j, spread * (1 + 0.2 * i), sizes[i][j])
    rows = [(a, b, float(v)) for (a, b), x in cells.items() for v in x]
    raw = table_data(col("Treatment", [r[0] for r in rows], "nominal", a_levels),
                     col("Genotype", [r[1] for r in rows], "nominal", b_levels), col("Value", [r[2] for r in rows]))
    return raw, cells, a_levels, b_levels


def two_way_summary(cells, a_levels, b_levels, error_type="sd"):
    keys = list(cells)[::-1]                        # the row order of the table must not matter
    rows = [stats_of(cells[k], error_type) for k in keys]
    return table_data(col("Treatment", [k[0] for k in keys], "nominal", a_levels),
                      col("Genotype", [k[1] for k in keys], "nominal", b_levels), col("Mean", [r[0] for r in rows]),
                      col(error_type.upper(), [r[1] for r in rows]), col("N", [r[2] for r in rows]))


DESIGNS = {"balanced_2x2": [[5, 5], [5, 5]], "unbalanced_2x2": [[3, 9], [7, 4]],
           "unbalanced_3x2": [[4, 6], [8, 3], [5, 11]], "unbalanced_3x3": [[2, 5, 3], [6, 2, 4], [3, 3, 7]]}

FACT_RAW = {"dep": "Value", "factors": ["Treatment", "Genotype"]}


def fact_opts(error_type="sd", **kw):
    return {**opts(error_type, **kw), "factors": ["Treatment", "Genotype"]}


@needs_r
@pytest.mark.parametrize("design", DESIGNS)
@pytest.mark.parametrize("error_type", ERROR_TYPES)
@pytest.mark.parametrize("model,ss_type", [("full", "3"), ("full", "2"), ("main", "3")])
def test_two_way_equals_raw(design, error_type, model, ss_type):
    raw_data, cells, a, b = two_way(21, DESIGNS[design])
    extra = {"model": model, "ss_type": ss_type, "posthoc": "both", "posthoc_method": "tukey"}
    raw = ok("anova_factorial", raw_data, {**FACT_RAW, **extra})
    res = ok("anova_factorial", two_way_summary(cells, a, b, error_type), fact_opts(error_type, **extra))
    n = assert_same_tables(raw, res, require=(
        "ANOVA table", "Descriptive statistics", "Estimated marginal means: Treatment",
        "Main effect comparisons: Treatment", "Main effect comparisons: Genotype",
        "Simple effects: Treatment within each level of Genotype"))
    assert n > 100
    assert "Equal variances" not in tables(res) and "summary data" in texts(res)


@needs_r
@pytest.mark.parametrize("method", ["bonferroni", "holm", "sidak", "dunnett", "none"])
def test_two_way_comparisons_with_a_control(method):
    raw_data, cells, a, b = two_way(22, DESIGNS["unbalanced_3x2"])
    extra = {"posthoc": "both", "posthoc_method": method, "compare": "control", "control": "Veh",
             "simple_factor": "Genotype", "simple_by": "Treatment"}
    raw = ok("anova_factorial", raw_data, {**FACT_RAW, **extra})
    res = ok("anova_factorial", two_way_summary(cells, a, b), fact_opts(**extra))
    assert_same_tables(raw, res, require=("Simple effects: Genotype within each level of Treatment",))


@needs_r
def test_two_way_type_iii_is_the_weighted_squares_of_means_analysis():
    """Independent check of the unbalanced Type III main effect: contrasts of
    unweighted marginal means of the cell means, with variance MSwithin × Σ c²/n."""
    _, cells, a, b = two_way(23, DESIGNS["unbalanced_2x2"])
    res = ok("anova_factorial", two_way_summary(cells, a, b), fact_opts())
    means = np.array([[cells[(x, y)].mean() for y in b] for x in a])
    n = np.array([[len(cells[(x, y)]) for y in b] for x in a])
    ss_within = sum(((v - v.mean()) ** 2).sum() for v in cells.values())
    rows = {r["Source"]: r for r in tables(res)["ANOVA table"]["rows"]}
    c = np.array([[1, 1], [-1, -1]]) / 2
    for source, contrast in (("Treatment", c), ("Genotype", c.T), ("Treatment × Genotype", c * np.array([1, -1]) * 2)):
        ss = (contrast * means).sum() ** 2 / (contrast ** 2 / n).sum()
        assert rows[source]["SS"] == pytest.approx(ss, rel=1e-10), source
        assert rows[source]["F"] == pytest.approx(ss / (ss_within / (n.sum() - 4)), rel=1e-10), source


@needs_r
def test_two_way_friendly_errors_and_graph_link():
    _, cells, a, b = two_way(24, DESIGNS["balanced_2x2"])
    data = two_way_summary(cells, a, b)
    assert "exactly two factors" in err("anova_factorial", data, {**fact_opts(), "factors": ["Treatment"]})
    lone = {k: v[:1] for k, v in cells.items()}
    assert "one observation" in err("anova_factorial", two_way_summary(lone, a, b), fact_opts())
    res = ok("anova_factorial", data, fact_opts(resid_plots=True))
    assert [e["title"] for e in res["elements"] if e["type"] == "plot"][0].startswith("Interaction plot")
    g = next(e["graph"] for e in res["elements"] if e["type"] == "graph")
    assert g["type"] == "grouped_bar" and g["options"]["x"] == "Treatment" and g["options"]["group"] == "Genotype"
    assert len(build_payload(g, data)[0]["frames"]["summary"]) == 4


# ---------------------------------------------------------------------------
# multiple t tests
# ---------------------------------------------------------------------------

def screen(seed: int, n1: int = 6, n2: int = 9):
    rng = np.random.default_rng(seed)
    times = ["0 h", "2 h", "6 h", "24 h", "48 h"]
    values = {(t, g): rng.normal(10 + (i if g == "Drug" else 0), 1 + 0.3 * i, n1 if g == "Ctrl" else n2)
              for i, t in enumerate(times) for g in ("Ctrl", "Drug")}
    wide = table_data(col("Arm", ["Ctrl"] * n1 + ["Drug"] * n2, "nominal", ["Ctrl", "Drug"]),
                      *[col(t, list(values[(t, "Ctrl")]) + list(values[(t, "Drug")])) for t in times])
    rows = [(t, g, float(v)) for (t, g), x in values.items() for v in x]
    long = table_data(col("Time", [r[0] for r in rows], "nominal", times),
                      col("Arm", [r[1] for r in rows], "nominal", ["Ctrl", "Drug"]), col("Y", [r[2] for r in rows]))

    def summ(error_type):
        st = [stats_of(values[k], error_type) for k in values]
        return table_data(col("Time", [k[0] for k in values], "nominal", times),
                          col("Arm", [k[1] for k in values], "nominal", ["Ctrl", "Drug"]),
                          col("Mean", [s[0] for s in st]), col(error_type.upper(), [s[1] for s in st]),
                          col("N", [s[2] for s in st]))
    return times, wide, long, summ


@pytest.mark.parametrize("test", ["welch", "student"])
@pytest.mark.parametrize("correction", ["fdr_bh", "holm-sidak", "bonferroni", "none"])
def test_multiple_t_tests_wide_long_and_summary_agree(test, correction):
    times, wide, long, summ = screen(31)
    extra = {"test": test, "correction": correction, "reference": "Drug"}
    ref = ok("multiple_ttests", wide, {"variables": times, "group": "Arm", **extra})
    title = next(iter(tables(ref)))
    expect = tables(ref)[title]["rows"]
    for data, o in ((long, {"layout": "long", "dep": "Y", "by": "Time", "group": "Arm"}),
                    (long, {"layout": "stacked", "dep": "Y", "by": "Time", "group": "Arm"}),
                    (summ("sd"), {**opts("sd"), "by": "Time", "group": "Arm"}),
                    (summ("sem"), {**opts("sem"), "by": "Time", "group": "Arm"})):
        res = ok("multiple_ttests", data, {**o, **extra})
        t = tables(res)[title]
        assert t["columns"][0]["label"] == "Time" and len(t["rows"]) == len(expect)
        for a, b in zip(expect, t["rows"]):
            for k, v in a.items():
                same(v, b[k], where=(o["layout"], k))


def test_multiple_t_tests_friendly_errors():
    _, _, long, summ = screen(32)
    o = {**opts(), "by": "Time", "group": "Arm"}
    assert "ranks" in err("multiple_ttests", summ("sd"), {**o, "test": "mann_whitney"})
    assert "One test for each level" in err("multiple_ttests", summ("sd"), {**o, "by": ""})
    ok("multiple_ttests", long, {"layout": "long", "dep": "Y", "by": "Time", "group": "Arm", "test": "mann_whitney"})
    assert "exactly 2 levels" in err("multiple_ttests", long,
                                     {"layout": "long", "dep": "Y", "by": "Arm", "group": "Time"})


def test_multiple_t_tests_with_a_missing_cell():
    _, _, _, summ = screen(33)
    data = summ("sd")
    for c in data["columns"]:
        c["values"] = c["values"][:-1]                 # "48 h" has no Drug row
    res = ok("multiple_ttests", data, {**opts(), "by": "Time", "group": "Arm"})
    last = next(iter(tables(res).values()))["rows"][-1]
    assert last["n2"] == 0 and last["p"] is None and "fewer than 2" in last["note"]


# ---------------------------------------------------------------------------
# descriptive statistics
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("name", DATASETS)
@pytest.mark.parametrize("error_type", ERROR_TYPES)
def test_descriptives_equal_raw(name, error_type):
    g = DATASETS[name]
    extra = {"show_cv": True, "show_sum": True, "conf_level": 99}
    raw = ok("descriptives", raw_long(g), {**RAW, **extra})
    res = ok("descriptives", summary(g, error_type), opts(error_type, **extra))
    assert_same_tables(raw, res, key_of={"Descriptive statistics": "stat"})
    stat_names = [r["stat"] for r in tables(res)["Descriptive statistics"]["rows"]]
    assert "Median" not in stat_names and "Std. error of mean" in stat_names
    assert "median" in texts(res) and "summary data" in texts(res)


def test_descriptives_of_a_two_factor_summary_table():
    _, cells, a, b = two_way(25, DESIGNS["unbalanced_3x2"])
    res = ok("descriptives", two_way_summary(cells, a, b), {**opts(), "group": "Genotype", "x": "Treatment"})
    table = tables(res)["Descriptive statistics"]
    assert len(table["columns"]) == 7
    mean_row = next(r for r in table["rows"] if r["stat"] == "Mean")
    label = {c["label"]: c["key"] for c in table["columns"]}
    assert mean_row[label["Drug · KO"]] == pytest.approx(cells[("Drug", "KO")].mean(), rel=1e-12)
    g = next(e["graph"] for e in res["elements"] if e["type"] == "graph")
    assert g["type"] == "grouped_bar"
    assert len(build_payload(g, two_way_summary(cells, a, b))[0]["frames"]["summary"]) == 6


# ---------------------------------------------------------------------------
# what cannot be done, and bad tables
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("aid", ["ttest_paired", "wilcoxon_paired", "mann_whitney", "ks_two_sample",
                                 "kruskal_wallis", "friedman", "anova_rm_oneway", "anova_mixed", "normality",
                                 "one_sample", "linear_regression"])
def test_raw_only_analyses_explain_themselves(aid):
    msg = err(aid, summary(TWO["balanced"]), opts())
    assert "raw values" in msg


@pytest.mark.parametrize("column,values,expect", [
    ("N", [8, None, 8], "N is missing"), ("N", [8, 2.5, 8], "whole number"), ("N", [8, 0, 8], "whole number"),
    ("SD", [1.0, -1.0, 1.0], "negative"), ("SD", [1.0, None, 1.0], "SD is missing"),
    ("Group", ["Control", "Control", "Mid"], "more than one row"),
    ("Mean", [None, None, None], "no rows with a mean")])
def test_bad_summary_tables(column, values, expect):
    data = summary(DATASETS["balanced"])
    next(c for c in data["columns"] if c["name"] == column)["values"] = values
    assert expect in err("descriptives", data, opts())


def test_blank_and_incomplete_rows():
    data = summary(DATASETS["balanced"])
    for c in data["columns"]:
        c["values"] += [None]
    next(c for c in data["columns"] if c["name"] == "Mean")["values"][0] = None
    res = ok("descriptives", data, opts())
    assert "Left out because the mean is missing: “Control”" in texts(res)
    assert len(tables(res)["Descriptive statistics"]["columns"]) == 3


def test_n_of_one_needs_no_sd():
    data = summary({"A": np.array([4.0]), "B": np.array([1.0, 2.0, 3.0])})
    res = ok("descriptives", data, opts())
    assert tables(res)["Descriptive statistics"]["rows"][2]["g0"] is None
    assert "at least 2" in err("ttest_unpaired", data, opts())


def test_choosing_one_column_twice_and_missing_options():
    data = summary(DATASETS["balanced"])
    assert "more than one role" in err("descriptives", data, {**opts(), "n": "Mean"})
    assert "Means" in err("descriptives", data, {**opts(), "mean": None})


# ---------------------------------------------------------------------------
# graphs: column
# ---------------------------------------------------------------------------

def payload(gid, data, options):
    return build_payload({"type": gid, "options": options}, data)


def same_frames(a: pd.DataFrame, b: pd.DataFrame, rel=1e-9, abs_=1e-9):
    assert len(a) == len(b), (len(a), len(b))
    for c in a.columns:
        if a[c].dtype.kind == "f":
            np.testing.assert_allclose(b[c].to_numpy(float), a[c].to_numpy(float), rtol=rel, atol=abs_, err_msg=c)
        else:
            assert list(map(str, a[c])) == list(map(str, b[c])), c


def same_brackets(a, b, abs_=1e-8):
    assert len(a) == len(b)
    for x, y in zip(a, b):
        assert (x["g1"], x["g2"], x.get("x")) == (y["g1"], y["g2"], y.get("x"))
        assert y["p"] == pytest.approx(x["p"], rel=1e-6, abs=abs_)


@pytest.mark.parametrize("gid", ["column_bar", "column_scatter"])
@pytest.mark.parametrize("error", ["sd", "sem", "ci95"])
@pytest.mark.parametrize("error_type", ERROR_TYPES)
def test_column_graph_summaries_equal_raw(gid, error, error_type):
    g = DATASETS["unequal_n"]
    raw = payload(gid, raw_long(g), {**RAW, "error": error, "sort_groups": "desc"})[0]
    res, meta = payload(gid, summary(g, error_type), graph_opts(error_type, error=error, sort_groups="desc"))
    same_frames(raw["frames"]["summary"], res["frames"]["summary"])
    assert res["computed"]["groups"] == raw["computed"]["groups"] and res["computed"]["summary_only"]
    assert len(res["frames"]["main"]) == 0 and not meta["warnings"]


@pytest.mark.parametrize("test,extra,tol", [
    ("welch", {}, 1e-10), ("t", {"stat_adjust": "bonferroni"}, 1e-10), ("tukey", {}, 1e-8),
    ("games_howell", {}, 1e-8), ("anova_t", {"stat_adjust": "holm_sidak"}, 1e-10),
    ("dunnett", {"stat_comparisons": "control", "stat_control": "Low"}, 3e-3)])   # Dunnett: quasi-Monte-Carlo
def test_column_graph_brackets_equal_raw(test, extra, tol):
    g = DATASETS["unequal_n"]
    o = {"stat_test": test, **extra}
    raw = payload("column_bar", raw_long(g), {**RAW, **o})[0]["computed"]["brackets"]
    res = payload("column_bar", summary(g), graph_opts(**o))[0]["computed"]["brackets"]
    assert raw
    same_brackets(raw, res, abs_=tol)


@pytest.mark.parametrize("test", ["mannwhitney", "dunn"])
def test_rank_brackets_are_left_out_with_a_note(test):
    res, meta = payload("column_bar", summary(DATASETS["balanced"]), graph_opts(stat_test=test))
    assert res["computed"]["brackets"] == [] and any("individual values" in w for w in meta["warnings"])


def test_options_that_need_raw_points_are_noted():
    o = graph_opts(center="median", error="iqr", show_points=True, show_excluded=True)
    res, meta = payload("column_bar", summary(DATASETS["balanced"]), o)
    assert res["options"]["show_points"] is False and res["computed"]["error"] == "sd"
    assert len(meta["warnings"]) == 2
    res = payload("column_scatter", summary(DATASETS["balanced"]), graph_opts(show_summary=False))[0]
    assert res["options"]["show_summary"] is True


def test_the_analysis_name_for_the_sd_column_also_works_on_graphs():
    g = DATASETS["balanced"]
    a = payload("column_bar", summary(g), graph_opts())[0]["frames"]["summary"]
    b = payload("column_bar", summary(g), opts())[0]["frames"]["summary"]       # error="SD"
    same_frames(a, b)


def test_graph_friendly_errors():
    data = summary(DATASETS["balanced"])
    for gid in ("box", "violin", "raincloud", "before_after", "histogram", "grouped_box", "pie", "superplot"):
        with pytest.raises(AnalysisError, match="individual values"):
            payload(gid, data, graph_opts())
    with pytest.raises(AnalysisError, match="SD or SEM"):
        payload("column_bar", data, {**graph_opts(), "error_col": None})
    res = payload("column_bar", data, {**graph_opts(error="none"), "error_col": None})[0]
    assert res["frames"]["summary"]["lo"].isna().all()


def test_column_graph_facets():
    parts = [DATASETS["balanced"], DATASETS["large_values"]]
    data = summary(parts[0])
    for c, extra in zip(data["columns"], summary(parts[1])["columns"]):
        c["values"] += extra["values"]
    data["columns"].append(col("Sex", ["F"] * 3 + ["M"] * 3, "nominal"))
    res = payload("column_bar", data, graph_opts(facet="Sex", stat_test="welch"))[0]
    assert res["computed"]["facets"] == ["F", "M"] and len(res["frames"]["summary"]) == 6
    assert len(res["computed"]["brackets"]) == 6


# ---------------------------------------------------------------------------
# graphs: grouped
# ---------------------------------------------------------------------------

GROUPED_RAW = {"layout": "long", "dep": "Value", "x": "Treatment", "group": "Genotype"}


def grouped_opts(**kw):
    return {**graph_opts(**kw), "x": "Treatment", "group": "Genotype"}


@pytest.mark.parametrize("gid", ["grouped_bar", "grouped_points", "interaction_line"])
@pytest.mark.parametrize("error", ["sd", "sem", "ci95"])
def test_grouped_graph_summaries_equal_raw(gid, error):
    raw_data, cells, a, b = two_way(41, DESIGNS["unbalanced_3x2"])
    raw = payload(gid, raw_data, {**GROUPED_RAW, "error": error})[0]
    res = payload(gid, two_way_summary(cells, a, b, "sem"), {**grouped_opts(error=error), "error_type": "sem",
                                                             "error_col": "SEM"})[0]
    same_frames(raw["frames"]["summary"], res["frames"]["summary"])
    assert (res["computed"]["x_levels"], res["computed"]["groups"]) == (raw["computed"]["x_levels"],
                                                                        raw["computed"]["groups"])


@pytest.mark.parametrize("test", ["welch", "t"])
def test_grouped_brackets_equal_raw(test):
    raw_data, cells, a, b = two_way(42, DESIGNS["unbalanced_3x2"])
    o = {"stat_test": test, "stat_adjust": "holm"}
    raw = payload("grouped_bar", raw_data, {**GROUPED_RAW, **o})[0]["computed"]["brackets"]
    res = payload("grouped_bar", two_way_summary(cells, a, b), grouped_opts(**o))[0]["computed"]["brackets"]
    assert len(raw) == 3
    same_brackets(raw, res)


def test_grouped_graph_without_subgroups():
    res = payload("grouped_bar", summary(DATASETS["balanced"]), {**graph_opts(), "x": "Group", "group": None})[0]
    assert res["computed"]["groups"] == ["Mean"] and len(res["frames"]["summary"]) == 3


# ---------------------------------------------------------------------------
# graphs: XY
# ---------------------------------------------------------------------------

DOSES = [0.03, 0.1, 0.3, 1.0, 3.0, 10.0, 30.0, 100.0]


def xy_data(seed: int):
    rng = np.random.default_rng(seed)
    cells = {(s, x): rng.normal(10 + 80 / (1 + (ec50 / x) ** 1.1), 4, int(rng.integers(2, 6)))
             for s, ec50 in (("A", 1.0), ("B", 8.0)) for x in DOSES}
    rows = [(s, x, float(v)) for (s, x), vals in cells.items() for v in vals]
    raw = table_data(col("Compound", [r[0] for r in rows], "nominal", ["A", "B"]),
                     col("Dose", [r[1] for r in rows]), col("Response", [r[2] for r in rows]))

    def summ(error_type):
        st = [stats_of(v, error_type) for v in cells.values()]
        return table_data(col("Compound", [k[0] for k in cells], "nominal", ["A", "B"]),
                          col("Dose", [k[1] for k in cells]), col("Mean", [s[0] for s in st]),
                          col(error_type.upper(), [s[1] for s in st]), col("N", [s[2] for s in st]))
    return raw, summ


def xy_opts(error_type="sd", **kw):
    return {**graph_opts(error_type, **kw), "x": "Dose", "group": "Compound"}


@pytest.mark.parametrize("gid,fit,x_scale", [
    ("xy", "none", "linear"), ("xy_line", "none", "linear"), ("xy_regression", "linear", "linear"),
    ("dose_response", "4pl", "log10"), ("xy", "quadratic", "linear"), ("xy", "connect_means", "linear")])
@pytest.mark.parametrize("error_type", ERROR_TYPES)
def test_xy_points_and_fits_equal_raw(gid, fit, x_scale, error_type):
    raw_data, summ = xy_data(51)
    common = {"fit": fit, "x_scale": x_scale, "error": "ci95", "fit_band": True}
    raw = payload(gid, raw_data, {"x": "Dose", "y": ["Response"], "group": "Compound", "xy_mode": "summary",
                                  **common})[0]
    res, meta = payload(gid, summ(error_type), xy_opts(error_type, **common))
    assert not meta["warnings"], meta["warnings"]
    cols = ["x", "group", "n", "center", "lo", "hi"]
    same_frames(raw["frames"]["summary"][cols], res["frames"]["summary"][cols])
    assert res["computed"]["mode"] == "summary"
    np.testing.assert_allclose(res["frames"]["main"]["y"], res["frames"]["summary"]["center"])
    assert ("fit" in res["frames"]) == (fit != "none")
    if fit != "none":
        a, b = raw["frames"]["fit"], res["frames"]["fit"]
        tol = 1e-4 if fit == "4pl" else 1e-8                    # iterative fit
        same_frames(a[["group", "x", "y"]], b[["group", "x", "y"]], rel=tol, abs_=tol)
        if fit != "connect_means":
            same_frames(a[["lo", "hi"]], b[["lo", "hi"]], rel=10 * tol, abs_=10 * tol)
        if fit != "4pl":
            assert [f["label"] for f in raw["computed"]["fits"]] == [f["label"] for f in res["computed"]["fits"]]


def test_xy_without_sd_has_no_band_or_r_squared():
    _, summ = xy_data(52)
    data = summ("sd")
    o = {**xy_opts(error="none", fit="linear"), "error_col": None}
    res = payload("xy", data, o)[0]
    assert res["frames"]["fit"]["lo"].isna().all()
    assert all("R²" not in f["label"] for f in res["computed"]["fits"])


def test_xy_one_row_per_series_and_x():
    _, summ = xy_data(53)
    with pytest.raises(AnalysisError, match="more than one row"):
        payload("xy", summ("sd"), {**xy_opts(), "group": None})


def test_xy_series_from_one_table_without_group():
    data = table_data(col("Time", [0, 1, 2]), col("Mean", [1.0, 2.0, 4.0]), col("SD", [0.1, 0.2, 0.3]),
                      col("N", [3, 3, 3]))
    res = payload("xy_line", data, {**graph_opts(), "x": "Time", "group": None})[0]
    assert res["computed"]["series"] == ["Mean"] and len(res["frames"]["summary"]) == 3


# ---------------------------------------------------------------------------
# every engine draws them
# ---------------------------------------------------------------------------

def graph_case(gid):
    if gid.startswith("column"):
        return summary(DATASETS["unequal_n"]), graph_opts(stat_test="tukey")
    if gid in ("grouped_bar", "grouped_points", "interaction_line"):
        _, cells, a, b = two_way(61, DESIGNS["unbalanced_3x2"])
        return two_way_summary(cells, a, b), grouped_opts(stat_test="welch")
    return xy_data(62)[1]("sd"), xy_opts()


DRAWN = ["column_bar", "column_scatter", "grouped_bar", "grouped_points", "interaction_line", "xy", "xy_line",
         "xy_regression", "dose_response", "bubble"]


def test_the_graph_types_that_take_summaries():
    accept = {gid for gid, g in GRAPHS.items()
              if any(o["name"] == "layout" and any(c["value"] == "summary" for c in o["choices"]) for o in g.options)}
    assert accept == set(DRAWN)


@pytest.mark.parametrize("gid", DRAWN)
@pytest.mark.parametrize("engine", ["matplotlib", "ggplot2", "plotly"])
def test_every_engine_renders(gid, engine):
    data, o = graph_case(gid)
    o.update(width=4, height=3, title="Summary data")
    if engine == "plotly":
        pytest.importorskip("plotly")
        fig, meta = graph_figure({"type": gid, "options": o}, data)
        json.dumps(fig, allow_nan=False)
        assert len(fig["data"]) >= 2
    else:
        if engine == "ggplot2" and not r_info()["available"]:
            pytest.skip("R is not available")
        svg, meta = render_graph({"type": gid, "engine": engine, "options": o}, data)
        assert svg.lstrip().startswith(b"<") and len(svg) > 2000
    assert not meta["warnings"], meta["warnings"]


@pytest.mark.parametrize("gid", ["column_bar", "column_scatter", "grouped_points", "xy_line"])
@pytest.mark.parametrize("engine", ["matplotlib", "ggplot2", "plotly"])
def test_flipped_faceted_and_dark(gid, engine):
    data, o = graph_case(gid)
    data["columns"].append(col("Panel", ["one"] * len(data["columns"][0]["values"]), "nominal"))
    o.update(width=5, height=4, facet="Panel", flip=True, theme="dark", legend_position="right")
    if engine == "plotly":
        pytest.importorskip("plotly")
        assert graph_figure({"type": gid, "options": o}, data)[0]["data"]
    else:
        if engine == "ggplot2" and not r_info()["available"]:
            pytest.skip("R is not available")
        assert len(render_graph({"type": gid, "engine": engine, "options": o}, data)[0]) > 2000
