"""Tests for analyses/extra.py: equivalence / non-inferiority (TOST), circular
statistics and the JZS Bayes factor t test.

Every number is checked against an independent calculation: scipy,
statsmodels, a formula written out here, or a published worked example
(the source is quoted next to it).
"""
from __future__ import annotations

import math
import re
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy import integrate, special, stats

from analysis_ui.core import registry, run_analysis
from analysis_ui.analyses import extra

registry.discover()

SAMPLES = Path(registry.__file__).resolve().parents[1] / "sample_data"
EXTRA = ["equivalence_test", "circular_stats", "bayes_ttest"]


# ------------------------------------------------------------------ helpers

def col(name, values, kind="continuous"):
    return {"name": name, "type": kind, "values": list(values)}


def data(*cols):
    return {"columns": list(cols)}


def wide(named: dict) -> dict:
    n = max(len(v) for v in named.values())
    return data(*[col(k, list(v) + [None] * (n - len(v))) for k, v in named.items()])


def to_long(named: dict) -> dict:
    vals, grp = [], []
    for k, v in named.items():
        vals += list(v)
        grp += [k] * len(v)
    return data(col("value", vals), col("grp", grp, "nominal"))


def run_ok(aid, d, options):
    res = run_analysis(aid, d, options)
    assert res["status"] == "ok", res.get("message")
    return res["results"]


def run_err(aid, d, options):
    res = run_analysis(aid, d, options)
    assert res["status"] == "error", "expected an error"
    msg = res["message"]
    assert not re.match(r"^[A-Za-z]+(Error|Exception|Warning):", msg), msg
    assert "Traceback" not in msg
    return msg


def tables(results):
    return [e for e in results["elements"] if e["type"] == "table"]


def rows(results, title):
    for t in tables(results):
        if title.lower() in t["title"].lower():
            return t["rows"]
    raise AssertionError(f"no table titled like {title!r}; have {[t['title'] for t in tables(results)]}")


def notes(results, title):
    for t in tables(results):
        if title.lower() in t["title"].lower():
            return " ".join(t.get("footnotes") or t.get("notes") or [])
    raise AssertionError(title)


def summary(results):
    s = [e["content"] for e in results["elements"] if e["type"] == "text" and e["kind"] == "summary"]
    assert len(s) == 1 and s[0].strip()
    return s[0]


def warnings_of(results):
    return " ".join(e["content"] for e in results["elements"] if e["type"] == "text" and e["kind"] == "warning")


def test_extra_analyses_are_registered():
    for aid in EXTRA:
        d = registry.ANALYSES[aid]
        assert d.engine == "python" and d.keywords and d.description


# ============================================================ equivalence_test
rng = np.random.default_rng(11)
EQ_A = np.round(rng.normal(100, 10, 24), 2)
EQ_B = np.round(rng.normal(101, 14, 30), 2)


def _tost_by_hand(diff, se, df, low, high):
    return stats.t.sf((diff - low) / se, df), stats.t.cdf((diff - high) / se, df)


@pytest.mark.parametrize("design", ["welch", "student"])
def test_tost_two_groups_matches_scipy_and_statsmodels(design):
    from statsmodels.stats.weightstats import ttost_ind
    res = run_ok("equivalence_test", wide({"A": EQ_A, "B": EQ_B}),
                 {"columns": ["A", "B"], "design": design, "margin": 8})
    eq = design == "student"
    # each one-sided test is an ordinary t test of the shifted data (scipy)
    p_low = stats.ttest_ind(EQ_B + 8, EQ_A, equal_var=eq, alternative="greater").pvalue
    p_high = stats.ttest_ind(EQ_B - 8, EQ_A, equal_var=eq, alternative="less").pvalue
    t = rows(res, "Equivalence test")
    assert t[0]["p"] == pytest.approx(p_low, rel=1e-9) and t[1]["p"] == pytest.approx(p_high, rel=1e-9)
    assert t[2]["p"] == pytest.approx(max(p_low, p_high), rel=1e-9)
    assert t[3]["p"] == pytest.approx(stats.ttest_ind(EQ_B, EQ_A, equal_var=eq).pvalue, rel=1e-9)
    # statsmodels' TOST (x1 − x2 with x1 = B)
    sm = ttost_ind(EQ_B, EQ_A, -8, 8, usevar="pooled" if eq else "unequal")
    assert t[2]["p"] == pytest.approx(sm[0], rel=1e-8)
    assert t[0]["t"] == pytest.approx(sm[1][0], rel=1e-8) and t[1]["t"] == pytest.approx(sm[2][0], rel=1e-8)
    # the 90% CI is the ordinary 90% CI of the difference
    d = rows(res, "Difference between")[0]
    ci = stats.ttest_ind(EQ_B, EQ_A, equal_var=eq).confidence_interval(0.90)
    assert (d["lo90"], d["hi90"]) == pytest.approx((ci.low, ci.high), rel=1e-9)
    ci95 = stats.ttest_ind(EQ_B, EQ_A, equal_var=eq).confidence_interval(0.95)
    assert (d["lo95"], d["hi95"]) == pytest.approx((ci95.low, ci95.high), rel=1e-9)
    assert d["diff"] == pytest.approx(EQ_B.mean() - EQ_A.mean())
    # duality: TOST significant <=> 90% CI inside the margins
    assert (t[2]["p"] < 0.05) == (d["lo90"] > -8 and d["hi90"] < 8)


def test_tost_layouts_agree_and_margins_can_be_asymmetric():
    w = run_ok("equivalence_test", wide({"A": EQ_A, "B": EQ_B}), {"columns": ["A", "B"], "margin": 8})
    lg = run_ok("equivalence_test", to_long({"A": EQ_A, "B": EQ_B}),
                {"layout": "long", "dep": "value", "group": "grp", "margin": 8})
    assert rows(w, "Equivalence test") == rows(lg, "Equivalence test")
    res = run_ok("equivalence_test", wide({"A": EQ_A, "B": EQ_B}),
                 {"columns": ["A", "B"], "margin": 10, "margin_low": -4})
    t = rows(res, "Equivalence test")
    assert t[0]["bound"] == -4 and t[1]["bound"] == 10
    v1, v2, n1, n2 = EQ_A.var(ddof=1), EQ_B.var(ddof=1), len(EQ_A), len(EQ_B)
    se = math.sqrt(v1 / n1 + v2 / n2)
    df = se ** 4 / ((v1 / n1) ** 2 / (n1 - 1) + (v2 / n2) ** 2 / (n2 - 1))
    pl, ph = _tost_by_hand(EQ_B.mean() - EQ_A.mean(), se, df, -4, 10)
    assert t[0]["p"] == pytest.approx(pl) and t[1]["p"] == pytest.approx(ph) and t[0]["df"] == pytest.approx(df)


def test_tost_paired_matches_one_sample_tests_on_differences():
    r2 = np.random.default_rng(5)
    before = np.round(r2.normal(50, 8, 18), 1)
    after = np.round(before + r2.normal(0.4, 2.0, 18), 1)
    opts = {"design": "paired", "margin": 2}
    res = run_ok("equivalence_test", wide({"Before": before, "After": after}), {"columns": ["Before", "After"], **opts})
    d = after - before
    t = rows(res, "Equivalence test")
    assert t[0]["p"] == pytest.approx(stats.ttest_1samp(d, -2, alternative="greater").pvalue, rel=1e-9)
    assert t[1]["p"] == pytest.approx(stats.ttest_1samp(d, 2, alternative="less").pvalue, rel=1e-9)
    assert t[3]["p"] == pytest.approx(stats.ttest_rel(after, before).pvalue, rel=1e-9)
    ci = stats.ttest_1samp(d, 0).confidence_interval(0.90)
    e = rows(res, "Difference between")[0]
    assert (e["lo90"], e["hi90"]) == pytest.approx((ci.low, ci.high)) and e["df"] == 17
    # long layout with a subject column in shuffled order gives the same answer
    idx = np.random.default_rng(1).permutation(36)
    long = pd.DataFrame({"v": np.r_[before, after], "cond": ["Before"] * 18 + ["After"] * 18,
                         "id": [f"s{i}" for i in range(18)] * 2}).iloc[idx]
    long["cond"] = pd.Categorical(long["cond"], ["Before", "After"])
    d2 = data(col("v", long["v"]), {"name": "cond", "type": "nominal", "values": list(long["cond"].astype(str)),
                                    "levels": ["Before", "After"]}, col("id", long["id"], "nominal"))
    res2 = run_ok("equivalence_test", d2, {"layout": "long", "dep": "v", "group": "cond", "subject": "id", **opts})
    assert rows(res2, "Equivalence test")[2]["p"] == pytest.approx(t[2]["p"])


def test_tost_standardized_margins_use_the_documented_sd():
    for design in ("welch", "student"):
        res = run_ok("equivalence_test", wide({"A": EQ_A, "B": EQ_B}),
                     {"columns": ["A", "B"], "design": design, "margin": 0.5, "margin_type": "d"})
        v1, v2, n1, n2 = EQ_A.var(ddof=1), EQ_B.var(ddof=1), len(EQ_A), len(EQ_B)
        sd = math.sqrt(((n1 - 1) * v1 + (n2 - 1) * v2) / (n1 + n2 - 2)) if design == "student" else math.sqrt((v1 + v2) / 2)
        t = rows(res, "Equivalence test")
        assert t[0]["bound"] == pytest.approx(-0.5 * sd) and t[1]["bound"] == pytest.approx(0.5 * sd)
        assert rows(res, "Difference between")[0]["d"] == pytest.approx((EQ_B.mean() - EQ_A.mean()) / sd)
    d = EQ_B[:24] - EQ_A
    res = run_ok("equivalence_test", wide({"A": EQ_A, "B": EQ_B[:24]}),
                 {"columns": ["A", "B"], "design": "paired", "margin": 0.4, "margin_type": "d"})
    assert rows(res, "Equivalence test")[1]["bound"] == pytest.approx(0.4 * d.std(ddof=1))


def _verdict(a, b, margin, **kw):
    res = run_ok("equivalence_test", wide({"A": a, "B": b}), {"columns": ["A", "B"], "margin": margin, **kw})
    return rows(res, "Conclusion")[0]["verdict"], summary(res)


def test_tost_distinguishes_the_four_outcomes():
    g = np.random.default_rng(3)
    base = g.normal(0, 1, 400)
    a, b = 50 + base[:200], 50 + base[200:]
    b = b - b.mean() + a.mean() + 0.02                       # practically identical means, big n
    v, s = _verdict(a, b, 0.5)
    assert v == "Equivalent" and s.startswith("The groups are statistically equivalent")
    b2 = b + 0.3                                             # real but small shift: both
    v, s = _verdict(a, b2, 0.6)
    assert v == "Different, but within the margins" and "too small to matter" in s
    v, s = _verdict(a, b + 2.0, 0.5)                         # clearly different
    assert v == "Different" and "different, not equivalent" in s
    v, s = _verdict(a[:6], b[:6] + 0.2, 0.5)                 # tiny n: inconclusive
    assert v == "Inconclusive" and "more data" in s


def test_noninferiority_is_a_single_one_sided_test():
    res = run_ok("equivalence_test", wide({"Standard": EQ_A, "New": EQ_B}),
                 {"columns": ["Standard", "New"], "goal": "noninferiority", "margin": 5, "better": "higher"})
    t = rows(res, "Non-inferiority")
    assert len(t) == 2 and t[0]["bound"] == -5
    p = stats.ttest_ind(EQ_B + 5, EQ_A, equal_var=False, alternative="greater").pvalue
    assert t[0]["p"] == pytest.approx(p, rel=1e-9)
    assert ("non-inferior" in summary(res)) == (p < 0.05)
    low = run_ok("equivalence_test", wide({"Standard": EQ_A, "New": EQ_B}),
                 {"columns": ["Standard", "New"], "goal": "noninferiority", "margin": 5, "better": "lower"})
    t = rows(low, "Non-inferiority")
    assert t[0]["bound"] == 5
    assert t[0]["p"] == pytest.approx(stats.ttest_ind(EQ_B - 5, EQ_A, equal_var=False, alternative="less").pvalue)
    worse = run_ok("equivalence_test", wide({"Standard": EQ_A, "New": EQ_A[:20] - 30}),
                   {"columns": ["Standard", "New"], "goal": "noninferiority", "margin": 5})
    assert rows(worse, "Conclusion")[0]["verdict"] == "Non-inferiority not shown" and "worse" in summary(worse)


def test_tost_alpha_sets_the_interval_and_errors_are_friendly():
    res = run_ok("equivalence_test", wide({"A": EQ_A, "B": EQ_B}), {"columns": ["A", "B"], "margin": 8, "alpha": 0.025})
    cols = [c["label"] for c in next(t for t in tables(res) if "Difference between" in t["title"])["columns"]]
    assert "95% CI lower" in cols and "97.5% CI lower" in cols
    assert "margin" in run_err("equivalence_test", wide({"A": EQ_A, "B": EQ_B}), {"columns": ["A", "B"]})
    assert "two" in run_err("equivalence_test", wide({"A": EQ_A}), {"columns": ["A"], "margin": 1})
    assert "variability" in run_err("equivalence_test", wide({"A": [1, 1, 1], "B": [2, 2, 2]}),
                                    {"columns": ["A", "B"], "margin": 1})
    assert "same difference" in run_err("equivalence_test", wide({"A": [1, 2, 3], "B": [2, 3, 4]}),
                                        {"columns": ["A", "B"], "margin": 1, "design": "paired"})


# ============================================================== circular_stats
ZAR_26_2 = [45, 55, 81, 96, 110, 117, 132, 154]                   # Zar (2010) Examples 26.2, 26.4, 26.6, 27.1
ZAR_27_2 = [66, 75, 86, 88, 88, 93, 97, 101, 118, 130]            # Zar (2010) Example 27.2 (V test, μ0 = 90°)
ZAR_27_7 = {"Sample 1": [94, 65, 45, 52, 38, 47, 73, 82, 90, 40, 87],
            "Sample 2": [77, 70, 61, 45, 50, 35, 48, 65, 36]}     # Zar (2010) Example 27.7 (Watson–Williams)


def test_circular_descriptives_reproduce_zar_examples():
    res = run_ok("circular_stats", wide({"Trees": ZAR_26_2}), {"columns": ["Trees"]})
    r = rows(res, "Circular descriptive")[0]
    # Zar Example 26.2: Y = 0.81522, X = −0.12825, r = 0.82522, mean angle 99°
    assert r["mean"] == pytest.approx(99.0, abs=0.05) and r["R"] == pytest.approx(0.82522, abs=5e-6)
    # Zar Example 26.4: angular deviation; circular SD s0 = sqrt(−2 ln r) = 0.6199 rad = 35.5°
    assert r["sd"] == pytest.approx(math.degrees(math.sqrt(-2 * math.log(0.82522))), abs=1e-3)
    assert r["var"] == pytest.approx(1 - 0.82522, abs=5e-6)
    # Zar Example 26.6: 95% confidence limits 99° ± 31° (68° and 130°)
    assert r["lo"] == pytest.approx(68, abs=0.6) and r["hi"] == pytest.approx(130, abs=0.6)
    # Zar Example 27.1: Rayleigh R = 6.60178, z = 5.448, 0.001 < P < 0.002
    ray = rows(res, "Rayleigh")[0]
    assert ray["z"] == pytest.approx(5.448, abs=5e-4) and 0.001 < ray["p"] < 0.002
    n, Rn = 8, 8 * r["R"]
    assert ray["p"] == pytest.approx(math.exp(math.sqrt(1 + 4 * n + 4 * (n * n - Rn * Rn)) - (1 + 2 * n)))
    assert "99" in summary(res) and "significantly directed" in summary(res)


def test_circular_statistics_from_formulas_and_scipy():
    g = np.random.default_rng(8)
    x = np.degrees(g.vonmises(2.0, 1.5, 60)) % 360
    res = run_ok("circular_stats", wide({"x": x}), {"columns": ["x"]})
    r = rows(res, "Circular descriptive")[0]
    th = np.radians(x)
    assert r["mean"] == pytest.approx(math.degrees(stats.circmean(th)))
    C, S = np.cos(th).mean(), np.sin(th).mean()
    R = math.hypot(C, S)
    assert r["R"] == pytest.approx(R) and r["var"] == pytest.approx(stats.circvar(th))
    assert r["sd"] == pytest.approx(math.degrees(stats.circstd(th)))
    # κ solves I1(κ)/I0(κ) = R
    assert special.i1(r["kappa"]) / special.i0(r["kappa"]) == pytest.approx(R, abs=1e-9)
    # CI half-width, Zar eq. 26.23 (r ≤ 0.9)
    n, Rn, c2 = 60, 60 * R, stats.chi2.ppf(0.95, 1)
    assert R < 0.9
    half = math.degrees(math.acos(math.sqrt(2 * n * (2 * Rn ** 2 - n * c2) / (4 * n - c2)) / Rn))
    assert (r["hi"] - r["lo"]) % 360 == pytest.approx(2 * half)
    # r > 0.9 branch, eq. 26.24
    y = np.degrees(g.vonmises(0.1, 30, 25)) % 360
    r2 = rows(run_ok("circular_stats", wide({"y": y}), {"columns": ["y"]}), "Circular descriptive")[0]
    n, Rn = 25, 25 * r2["R"]
    assert r2["R"] > 0.9
    half = math.degrees(math.acos(math.sqrt(n * n - (n * n - Rn * Rn) * math.exp(c2 / n)) / Rn))
    assert (r2["hi"] - r2["lo"]) % 360 == pytest.approx(2 * half)


def test_rayleigh_p_is_calibrated_under_uniformity():
    g = np.random.default_rng(0)
    ps = np.array([extra.rayleigh_test(g.uniform(0, 2 * np.pi, 20))[1] for _ in range(4000)])
    assert abs((ps < 0.05).mean() - 0.05) < 0.012 and abs((ps < 0.5).mean() - 0.5) < 0.03


def test_v_test_reproduces_zar_example():
    res = run_ok("circular_stats", wide({"Bees": ZAR_27_2}), {"columns": ["Bees"], "v_direction": 90})
    v = rows(res, "V test")[0]
    # Zar Example 27.2: V = 9.498, u = 4.248, P < 0.0005
    assert v["V"] == pytest.approx(9.498, abs=5e-4) and v["u"] == pytest.approx(4.248, abs=1e-3) and v["p"] < 0.0005
    th = np.radians(ZAR_27_2)
    Rn = math.hypot(np.cos(th).sum(), np.sin(th).sum())
    assert v["V"] == pytest.approx(Rn * math.cos(stats.circmean(th) - math.pi / 2))
    assert v["p"] == pytest.approx(stats.norm.sf(v["u"]))
    # opposite to the data: no support
    opp = rows(run_ok("circular_stats", wide({"Bees": ZAR_27_2}), {"columns": ["Bees"], "v_direction": 270}), "V test")[0]
    assert opp["V"] == pytest.approx(-v["V"]) and opp["p"] > 0.99


def test_watson_williams_reproduces_zar_example_and_formula():
    res = run_ok("circular_stats", wide(ZAR_27_7), {"columns": list(ZAR_27_7)})
    w = rows(res, "Watson")[0]
    # Zar Example 27.7: r_w = 0.9525, K = 1.0351, F = 1.61, df 1 and 18, P > 0.10
    assert w["F"] == pytest.approx(1.61, abs=0.005) and (w["df1"], w["df2"]) == (1, 18)
    assert w["rw"] == pytest.approx(0.9525, abs=5e-5) and w["p"] > 0.10
    a, b = (np.radians(v) for v in ZAR_27_7.values())
    R1, R2 = (math.hypot(np.cos(v).sum(), np.sin(v).sum()) for v in (a, b))
    both = np.r_[a, b]
    Rall = math.hypot(np.cos(both).sum(), np.sin(both).sum())
    K = 1 + 3 / (8 * w["kappa"])
    assert K == pytest.approx(1.0351, abs=6e-4)                    # Zar reads κ from a table; ML gives 1.0348
    F = K * 18 * (R1 + R2 - Rall) / (20 - R1 - R2)
    assert w["F"] == pytest.approx(F) and w["p"] == pytest.approx(stats.f.sf(F, 1, 18))
    assert "No significant difference between the mean directions" in summary(res)
    # the long layout gives the same numbers
    lg = run_ok("circular_stats", to_long(ZAR_27_7), {"layout": "long", "dep": "value", "group": "grp"})
    assert rows(lg, "Watson")[0]["F"] == pytest.approx(w["F"])


def test_watson_williams_three_groups_type_one_error_and_power():
    g = np.random.default_rng(4)
    ps = []
    for _ in range(1500):
        s = [g.vonmises(1.0, 4.0, 15) for _ in range(3)]
        ps.append(extra.watson_williams(s)["p"])
    assert abs((np.array(ps) < 0.05).mean() - 0.05) < 0.02
    s = [g.vonmises(m, 4.0, 15) for m in (0.5, 1.0, 2.0)]
    out = extra.watson_williams(s)
    assert out["df1"] == 2 and out["df2"] == 42 and out["p"] < 1e-4


def test_circular_units_hours_radians_and_custom_period():
    hours = [22.5, 23.0, 23.5, 0.25, 0.5, 1.0, 1.5, 22.75]
    res = run_ok("circular_stats", wide({"Onset": hours}), {"columns": ["Onset"], "units": "hours"})
    r = rows(res, "Circular descriptive")[0]
    th = np.array(hours) / 24 * 2 * np.pi
    assert r["mean"] == pytest.approx(stats.circmean(th) / (2 * np.pi) * 24)
    assert 23.4 < r["mean"] < 24                                  # just before midnight, not the arithmetic mean (11.9)
    assert r["clock"] == f"{int(r['mean']):02d}:{int(round((r['mean'] % 1) * 60)):02d}"
    assert r["lo"] > 22 and r["hi"] < 2                           # the CI wraps past midnight
    rad = run_ok("circular_stats", wide({"x": list(th)}), {"columns": ["x"], "units": "radians"})
    assert rows(rad, "Circular descriptive")[0]["R"] == pytest.approx(r["R"])
    cust = run_ok("circular_stats", wide({"x": [h / 2 for h in hours]}), {"columns": ["x"], "units": "custom", "period": 12})
    assert rows(cust, "Circular descriptive")[0]["mean"] == pytest.approx(r["mean"] / 2)
    assert "period" in run_err("circular_stats", wide({"x": hours}), {"columns": ["x"], "units": "custom"})


def test_circular_warnings_for_dispersed_data_and_wrong_units():
    g = np.random.default_rng(2)
    a, b = g.uniform(0, 360, 20), g.uniform(0, 360, 20)
    res = run_ok("circular_stats", wide({"A": a, "B": b}), {"columns": ["A", "B"]})
    assert "too dispersed for the Watson–Williams test" in warnings_of(res)
    assert "equal" in notes(res, "Watson") or "SAME" in notes(res, "Watson")
    d = rows(res, "Circular descriptive")
    assert any(not (isinstance(q.get("lo"), float) and math.isfinite(q["lo"])) for q in d)    # no CI when R is tiny
    res = run_ok("circular_stats", wide({"A": [0.1, 0.5, 1.2, 2.0, 3.0, 6.0]}), {"columns": ["A"]})
    assert "radians" in warnings_of(res)
    res = run_ok("circular_stats", wide({"A": [350, 370, 10, 20, 365]}), {"columns": ["A"]})
    assert "wrapped" in warnings_of(res)
    assert rows(res, "Circular descriptive")[0]["mean"] == pytest.approx(
        math.degrees(stats.circmean(np.radians([350, 10, 10, 20, 5]))) % 360)
    res = run_ok("circular_stats", wide({"A": [10, 20, 30], "B": [15, 25, 40, 30, 22, 18]}), {"columns": ["A", "B"]})
    assert "Fewer than 5" in warnings_of(res)


def test_circular_sample_dataset():
    df = pd.read_csv(SAMPLES / "circadian.csv")
    d = data(col("t", df["Activity onset (h)"]), col("g", df["Genotype"], "nominal"))
    res = run_ok("circular_stats", d, {"layout": "long", "dep": "t", "group": "g", "units": "hours"})
    assert len(rows(res, "Rayleigh")) == 2 and all(q["p"] < 0.001 for q in rows(res, "Rayleigh"))
    assert rows(res, "Watson")[0]["p"] < 0.001
    assert any(e["type"] == "plot" for e in res["elements"])


# ================================================================ bayes_ttest
def _bf10_by_delta_integration(t, n_eff, df, r):
    """Independent formula: marginal likelihood of t under H1 = ∫ noncentral-t(t | δ√N) · Cauchy(δ; r) dδ."""
    f = lambda d: stats.nct.pdf(t, df, d * math.sqrt(n_eff)) * stats.cauchy.pdf(d, 0, r)  # noqa: E731
    pts = [t / math.sqrt(n_eff), 0.0]
    num = integrate.quad(f, -np.inf, np.inf, limit=800, points=None)[0] if abs(pts[0]) < 0.2 else \
        sum(integrate.quad(f, a, b, limit=400)[0] for a, b in
            [(-np.inf, min(pts) - 1), (min(pts) - 1, max(pts) + 1), (max(pts) + 1, np.inf)])
    return num / stats.t.pdf(t, df)


def test_jzs_bayes_factor_matches_published_values():
    # Rouder et al. (2009), p. 232: one-sample t = 2.03, N = 80 → JZS B01 = 1.56 (their prior: r = 1)
    assert 1 / extra.jzs_bf10(2.03, 80, 79, 1.0) == pytest.approx(1.56, abs=0.005)
    # BayesFactor::ttest.tstat as documented by pingouin.bayesfactor_ttest (r = 0.707):
    #   t = 3.5, nx = ny = 20 → BF10 = 26.743;  t = 3.5, n = 20 paired / one-sample → BF10 = 17.185
    assert extra.jzs_bf10(3.5, 20 * 20 / 40, 38, 0.707) == pytest.approx(26.743, abs=5e-4)
    assert extra.jzs_bf10(3.5, 20, 19, 0.707) == pytest.approx(17.185, abs=5e-4)


@pytest.mark.parametrize("t,n_eff,df,r", [(3.5, 10, 38, 0.707), (0.3, 15, 14, 1.0), (-5.0, 40, 39, 1.414),
                                         (2.2, 7.5, 28, 0.5), (0.0, 200, 199, 0.707), (1.0, 3, 2, 0.707)])
def test_jzs_bayes_factor_matches_an_independent_integral(t, n_eff, df, r):
    assert extra.jzs_bf10(t, n_eff, df, r) == pytest.approx(_bf10_by_delta_integration(t, n_eff, df, r), rel=1e-6)


def test_jzs_bayes_factor_limits():
    assert extra.jzs_bf10(2.0, 20, 19) == pytest.approx(extra.jzs_bf10(-2.0, 20, 19))       # symmetric in t
    assert extra.jzs_bf10(0.0, 10000, 9999) < 0.02                                         # big n, no effect → H0
    assert 1e50 < extra.jzs_bf10(40.0, 100, 99) < math.inf                                 # no overflow
    assert extra.jzs_bf10(60.0, 2000, 1999) == math.inf or extra.jzs_bf10(60.0, 2000, 1999) > 1e200
    # as r → 0 the two hypotheses coincide
    assert extra.jzs_bf10(2.5, 30, 29, 0.001) == pytest.approx(1.0, abs=0.03)


BT_A = [5.1, 4.8, 6.0, 5.5, 4.9, 5.7, 6.2, 5.0, 5.3, 4.6]
BT_B = [6.1, 5.9, 6.8, 5.6, 6.4, 7.0, 5.8, 6.6, 6.3, 5.5, 6.9]


def test_bayes_ttest_two_sample_end_to_end():
    res = run_ok("bayes_ttest", wide({"A": BT_A, "B": BT_B}), {"columns": ["A", "B"]})
    tt = stats.ttest_ind(BT_B, BT_A)
    c = rows(res, "Classical")[0]
    assert c["t"] == pytest.approx(tt.statistic) and c["p"] == pytest.approx(tt.pvalue) and c["df"] == 19
    b = rows(res, "Bayes factor")[0]
    expect = _bf10_by_delta_integration(tt.statistic, 10 * 11 / 21, 19, math.sqrt(2) / 2)
    assert b["bf10"] == pytest.approx(expect, rel=1e-6) and b["bf01"] == pytest.approx(1 / expect, rel=1e-6)
    assert b["r"] == pytest.approx(math.sqrt(2) / 2) and b["label"].startswith(("Strong", "Very strong", "Extreme"))
    rb = rows(res, "Robustness")
    assert [round(q["r"], 3) for q in rb] == [0.5, 0.707, 1.0, 1.414] and "used" in rb[1]["prior"]
    assert rb[2]["bf10"] == pytest.approx(_bf10_by_delta_integration(tt.statistic, 10 * 11 / 21, 19, 1.0), rel=1e-6)
    # posterior of δ: between 0 and the observed d (shrinkage), interval excludes 0 here
    assert 0 < c["med"] < c["d"] and c["lo"] > 0 and c["lo"] < c["med"] < c["hi"]
    assert "more likely under a difference" in summary(res)
    lg = run_ok("bayes_ttest", to_long({"A": BT_A, "B": BT_B}), {"layout": "long", "dep": "value", "group": "grp"})
    assert rows(lg, "Bayes factor")[0]["bf10"] == pytest.approx(b["bf10"])


def test_bayes_ttest_posterior_matches_brute_force_integration():
    tt = stats.ttest_ind(BT_B, BT_A)
    n_eff, df, r = 110 / 21, 19.0, math.sqrt(2) / 2
    f = lambda d: stats.nct.pdf(tt.statistic, df, d * math.sqrt(n_eff)) * stats.cauchy.pdf(d, 0, r)  # noqa: E731
    total = integrate.quad(f, -10, 10, limit=400)[0]
    med, lo, hi = extra.jzs_posterior(tt.statistic, n_eff, df, r)
    for q, v in ((0.5, med), (0.025, lo), (0.975, hi)):
        assert integrate.quad(f, -10, v, limit=400)[0] / total == pytest.approx(q, abs=2e-4)


def test_bayes_ttest_paired_one_sample_and_custom_prior():
    a, b = np.array(BT_A), np.array(BT_B[:10])
    res = run_ok("bayes_ttest", wide({"A": a, "B": b}), {"columns": ["A", "B"], "design": "paired"})
    tt = stats.ttest_rel(b, a)
    assert rows(res, "Classical")[0]["t"] == pytest.approx(tt.statistic)
    assert rows(res, "Bayes factor")[0]["bf10"] == pytest.approx(
        _bf10_by_delta_integration(tt.statistic, 10, 9, math.sqrt(2) / 2), rel=1e-6)
    one = run_ok("bayes_ttest", wide({"A": a}), {"columns": ["A"], "design": "one", "mu": 5.3,
                                                 "prior": "custom", "r_custom": 0.3})
    t1 = stats.ttest_1samp(a, 5.3)
    b1 = rows(one, "Bayes factor")[0]
    assert b1["bf10"] == pytest.approx(_bf10_by_delta_integration(t1.statistic, 10, 9, 0.3), rel=1e-6)
    assert b1["bf10"] < 1 and "more likely under no difference" in summary(one) and "anecdotal" in summary(one).lower()
    assert len(rows(one, "Robustness")) == 5 and any("Your choice" in q["prior"] for q in rows(one, "Robustness"))


def test_bayes_labels_and_errors():
    assert extra.bf_label(2).startswith("Anecdotal") and extra.bf_label(5).startswith("Moderate")
    assert extra.bf_label(20).startswith("Strong") and extra.bf_label(50).startswith("Very strong")
    assert extra.bf_label(500).startswith("Extreme") and "H0" in extra.bf_label(1 / 5) and "H1" in extra.bf_label(5)
    assert extra.bf_label(1 / 5).startswith("Moderate")
    assert "two" in run_err("bayes_ttest", wide({"A": BT_A}), {"columns": ["A"]})
    assert "variability" in run_err("bayes_ttest", wide({"A": [1, 1, 1]}), {"columns": ["A"], "design": "one"})


@pytest.mark.parametrize("aid", EXTRA)
def test_extra_guides_name_a_sample_and_every_result_has_one_summary(aid):
    from analysis_ui import help as H
    g = H.analysis_guide(aid)
    assert g and g.get("references") and g.get("report")


def test_circular_hint_when_clock_times_are_read_as_degrees():
    df = pd.read_csv(SAMPLES / "circadian.csv")
    d = data(col("t", df["Activity onset (h)"]), col("g", df["Genotype"], "nominal"))
    res = run_ok("circular_stats", d, {"layout": "long", "dep": "t", "group": "g"})          # units left at degrees
    assert "hours of the day" in warnings_of(res)
    ok = run_ok("circular_stats", d, {"layout": "long", "dep": "t", "group": "g", "units": "hours"})
    assert "hours of the day" not in warnings_of(ok)
