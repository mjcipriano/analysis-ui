"""Tests for analyses/modern.py: estimation statistics, qPCR ΔΔCt, P value
adjustment, overlap enrichment, trend tests, t-SNE / UMAP and meta-analysis.

Every number is checked against an independent calculation: scipy,
statsmodels, scikit-learn, a brute-force formula written out here, or a value
produced with R (the R call is quoted next to it).
"""
from __future__ import annotations

import itertools
import math
import re
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy import optimize, stats

from analysis_ui.core import registry, run_analysis

registry.discover()

SAMPLES = Path(registry.__file__).resolve().parents[1] / "sample_data"
MODERN = ["estimation_stats", "qpcr_ddct", "p_adjust", "enrichment", "trend_test", "tsne", "meta_analysis"]


# ------------------------------------------------------------------ helpers

def wire(df: pd.DataFrame) -> dict:
    cols = []
    for c in df.columns:
        s = df[c]
        if pd.api.types.is_numeric_dtype(s):
            cols.append({"name": str(c), "type": "continuous",
                         "values": [None if pd.isna(v) else float(v) for v in s]})
        else:
            cols.append({"name": str(c), "type": "nominal",
                         "values": [None if pd.isna(v) else str(v) for v in s]})
    return {"columns": cols}


def col(name, values, kind="continuous"):
    return {"name": name, "type": kind, "values": list(values)}


def data(*cols):
    return {"columns": list(cols)}


def to_long(named: dict) -> dict:
    vals, grp = [], []
    for k, v in named.items():
        vals += list(v)
        grp += [k] * len(v)
    return data(col("value", vals), col("grp", grp, "nominal"))


def wide(named: dict) -> dict:
    n = max(len(v) for v in named.values())
    return data(*[col(k, list(v) + [None] * (n - len(v))) for k, v in named.items()])


def run_ok(aid, d, options):
    res = run_analysis(aid, d, options)
    assert res["status"] == "ok", res.get("message")
    return res["results"]


def run_err(aid, d, options):
    res = run_analysis(aid, d, options)
    assert res["status"] == "error", "expected an error"
    msg = res["message"]
    assert not re.match(r"^[A-Za-z]+(Error|Exception|Warning):", msg), msg   # friendly, not an exception dump
    assert "Traceback" not in msg
    return msg


def tables(results):
    return [e for e in results["elements"] if e["type"] == "table"]


def table(results, title):
    for t in tables(results):
        if title.lower() in t["title"].lower():
            return t
    raise AssertionError(f"no table titled like {title!r}; have {[t['title'] for t in tables(results)]}")


def rows(results, title):
    return table(results, title)["rows"]


def kv(results, title, item):
    for r in rows(results, title):
        if r["item"].lower().startswith(item.lower()):
            return r["value"]
    raise AssertionError(f"no row {item!r} in {title!r}")


def summary(results):
    s = [e["content"] for e in results["elements"] if e["type"] == "text" and e["kind"] == "summary"]
    assert len(s) == 1 and s[0].strip()
    return s[0]


def warnings_of(results):
    return " ".join(e["content"] for e in results["elements"] if e["type"] == "text" and e["kind"] == "warning")


def plots(results):
    return [e for e in results["elements"] if e["type"] == "plot"]


def sample(name):
    return pd.read_csv(SAMPLES / name)


def test_modern_analyses_are_registered_and_lead_with_a_conclusion():
    for aid in MODERN:
        d = registry.ANALYSES[aid]
        assert d.engine == "python" and d.keywords and d.description
    assert "chisq_gof" not in registry.ANALYSES        # goodness of fit lives in `binomial`


def test_existing_binomial_analysis_covers_goodness_of_fit_with_ratios():
    """Why no chisq_gof was added: `binomial` already tests 9:3:3:1-type ratios."""
    res = run_ok("binomial", None, {"data_form": "counts", "observed": "315, 108, 101, 32", "expected": "9, 3, 3, 1"})
    chi2, p = stats.chisquare([315, 108, 101, 32], np.array([9, 3, 3, 1]) / 16 * 556)
    flat = [v for t in tables(res) for r in t["rows"] for v in r.values() if isinstance(v, float)]
    assert any(abs(v - chi2) < 1e-9 for v in flat) and any(abs(v - p) < 1e-9 for v in flat)


# =================================================================== 1. estimation

RNG = np.random.default_rng(7)
EST = {"Control": RNG.normal(10, 2, 14).round(3), "Low": RNG.normal(11, 2, 12).round(3),
       "High": RNG.gamma(4, 1, 15).round(3) + 9}


def bca_by_hand(a, b, fn, conf, n_resamples, seed):
    """Textbook BCa interval (Efron 1987) for a two-sample statistic."""
    rng = np.random.default_rng(seed)
    est = fn(a, b)
    boot = np.array([fn(rng.choice(a, len(a)), rng.choice(b, len(b))) for _ in range(n_resamples)])
    z0 = stats.norm.ppf(((boot < est).sum() + 0.5 * (boot == est).sum()) / n_resamples)
    jack = np.array([fn(np.delete(a, i), b) for i in range(len(a))] + [fn(a, np.delete(b, i)) for i in range(len(b))])
    # multi-sample acceleration: sum over the samples of the jackknife moments (as in scipy)
    num = den = 0.0
    for part in (jack[:len(a)], jack[len(a):]):
        d = part.mean() - part
        n = len(part)
        num += (d ** 3).sum() / n ** 3
        den += (d ** 2).sum() / n ** 2
    acc = num / (6 * den ** 1.5)
    zs = stats.norm.ppf([(1 - conf) / 2, 1 - (1 - conf) / 2])
    q = stats.norm.cdf(z0 + (z0 + zs) / (1 - acc * (z0 + zs)))
    return np.quantile(boot, q)


def test_estimation_mean_difference_matches_a_hand_made_bca_bootstrap():
    res = run_ok("estimation_stats", wide(EST), {"columns": list(EST), "resamples": 20000, "seed": 3})
    t = rows(res, "Effect sizes")
    assert [r["comp"] for r in t] == ["Low − Control", "High − Control"]
    a, b = EST["Control"], EST["High"]
    r = t[1]
    assert r["est"] == pytest.approx(b.mean() - a.mean(), abs=1e-12)
    assert r["ci"] == "BCa bootstrap" and r["lo"] < r["est"] < r["hi"]
    lo, hi = bca_by_hand(a, b, lambda x, y: y.mean() - x.mean(), 0.95, 20000, seed=99)
    width = hi - lo
    assert r["lo"] == pytest.approx(lo, abs=0.04 * width) and r["hi"] == pytest.approx(hi, abs=0.04 * width)
    # for near-Gaussian data the interval is close to Welch's
    ci = stats.ttest_ind(b, a, equal_var=False).confidence_interval()
    assert r["lo"] == pytest.approx(ci.low, abs=0.25 * width) and r["hi"] == pytest.approx(ci.high, abs=0.25 * width)
    assert "Ho et al. 2019" in " ".join(table(res, "Effect sizes")["footnotes"])
    assert "permutation" in " ".join(table(res, "Effect sizes")["footnotes"]).lower()
    assert len(plots(res)) == 1 and "High" in summary(res) or "Low" in summary(res)


def test_estimation_is_deterministic_and_layout_independent():
    o = {"columns": list(EST), "seed": 11}
    r1 = rows(run_ok("estimation_stats", wide(EST), o), "Effect sizes")
    r2 = rows(run_ok("estimation_stats", wide(EST), o), "Effect sizes")
    r3 = rows(run_ok("estimation_stats", to_long(EST), {"layout": "long", "dep": "value", "group": "grp", "seed": 11}),
              "Effect sizes")
    r4 = rows(run_ok("estimation_stats", wide(EST), {**o, "seed": 12}), "Effect sizes")
    assert r1 == r2 == r3
    assert r4[0]["est"] == r1[0]["est"] and r4[0]["lo"] != r1[0]["lo"]


@pytest.mark.parametrize("effect", ["median_diff", "cohens_d", "hedges_g"])
def test_estimation_effect_sizes(effect):
    res = run_ok("estimation_stats", wide(EST), {"columns": list(EST), "effect": effect, "comparison": "pairs",
                                                  "control": "", "resamples": 2000})
    t = rows(res, "Effect sizes")
    assert [r["comp"] for r in t] == ["Low − Control", "High − Control", "High − Low"]
    a, b = EST["Low"], EST["High"]
    sp = math.sqrt(((len(a) - 1) * a.var(ddof=1) + (len(b) - 1) * b.var(ddof=1)) / (len(a) + len(b) - 2))
    d = (b.mean() - a.mean()) / sp
    want = {"median_diff": np.median(b) - np.median(a), "cohens_d": d,
            "hedges_g": d * (1 - 3 / (4 * (len(a) + len(b) - 2) - 1))}[effect]
    assert t[2]["est"] == pytest.approx(want, rel=1e-12)
    assert t[2]["lo"] < t[2]["est"] < t[2]["hi"]
    if effect == "cohens_d":                     # same d as the unpaired t test reports
        tt = run_ok("ttest_unpaired", wide({"Low": a, "High": b}), {"columns": ["Low", "High"]})
        assert rows(tt, "How big")[0]["d"] == pytest.approx(want, rel=1e-9)


def test_estimation_permutation_p_is_exact_for_small_samples():
    a, b = [1.0, 2.0, 3.0, 4.5], [5.0, 6.0, 7.0, 8.5, 2.5]
    res = run_ok("estimation_stats", wide({"A": a, "B": b}), {"columns": ["A", "B"]})
    pooled = np.array(a + b)
    obs = np.mean(b) - np.mean(a)
    ge = le = total = 0
    for idx in itertools.combinations(range(9), 4):
        mask = np.zeros(9, bool)
        mask[list(idx)] = True
        diff = pooled[~mask].mean() - pooled[mask].mean()
        ge += diff >= obs - 1e-12
        le += diff <= obs + 1e-12
        total += 1
    r = rows(res, "Effect sizes")[0]
    # two-sided P = twice the smaller tail of the exact permutation distribution
    assert total == 126 and r["p"] == pytest.approx(min(1, 2 * min(ge, le) / total), abs=1e-12)
    assert "exact" in " ".join(table(res, "Effect sizes")["footnotes"])
    assert "fewer than 5" in warnings_of(res)


def test_estimation_paired():
    bp = sample("paired_bp.csv")
    before, after = bp["Before"].to_numpy(float), bp["After"].to_numpy(float)
    res = run_ok("estimation_stats", wire(bp), {"columns": ["Before", "After"], "comparison": "paired"})
    r = rows(res, "Effect sizes")[0]
    d = after - before
    assert r["comp"] == "After − Before" and r["n"] == "15"
    assert r["est"] == pytest.approx(d.mean(), abs=1e-12)
    ci = stats.ttest_rel(after, before).confidence_interval()
    assert r["lo"] == pytest.approx(ci.low, abs=2.0) and r["hi"] == pytest.approx(ci.high, abs=2.0)
    assert r["hi"] < 0
    # the paired interval is much narrower than the unpaired one for the same data
    un = rows(run_ok("estimation_stats", wire(bp), {"columns": ["Before", "After"]}), "Effect sizes")[0]
    assert (r["hi"] - r["lo"]) < 0.6 * (un["hi"] - un["lo"])
    # tidy layout with a shuffled subject column gives the same answer
    long = pd.DataFrame({"bp": np.r_[before, after], "time": ["Before"] * 15 + ["After"] * 15,
                         "id": list(bp["Patient"].astype(str)) * 2}).sample(frac=1, random_state=1)
    res2 = run_ok("estimation_stats", wire(long), {"layout": "long", "dep": "bp", "group": "time", "subject": "id",
                                                    "comparison": "paired", "control": "Before"})
    assert rows(res2, "Effect sizes")[0] == r
    # exact sign-flip permutation: 5 pairs, all differences positive -> P = 2 / 2^5
    res3 = run_ok("estimation_stats", wide({"pre": [1, 2, 3, 4, 5], "post": [2.5, 3.1, 4.9, 5.2, 7.7]}),
                  {"columns": ["pre", "post"], "comparison": "paired"})
    assert rows(res3, "Effect sizes")[0]["p"] == pytest.approx(2 / 32)
    md = run_ok("estimation_stats", wire(bp), {"columns": ["Before", "After"], "comparison": "paired",
                                               "effect": "median_diff"})
    assert rows(md, "Effect sizes")[0]["est"] == pytest.approx(np.median(d))


def test_estimation_falls_back_to_percentile_and_reports_errors():
    res = run_ok("estimation_stats", wide({"A": [1, 1, 1, 1], "B": [2, 2, 2, 2]}), {"columns": ["A", "B"]})
    r = rows(res, "Effect sizes")[0]
    assert r["est"] == 1 and r["ci"] == "percentile bootstrap" and r["lo"] == r["hi"] == 1
    assert "percentile" in warnings_of(res)
    assert "two groups" in run_err("estimation_stats", wide({"A": [1, 2, 3]}), {"columns": ["A"]})
    assert "at least 2" in run_err("estimation_stats", wide({"A": [1, 2, 3], "B": [4]}), {"columns": ["A", "B"]})
    assert "at least 3" in run_err("estimation_stats", wide({"A": [1, 2, 3], "B": [4, 5]}),
                                   {"columns": ["A", "B"], "effect": "hedges_g"})
    assert "not found" in run_err("estimation_stats", wide(EST), {"columns": list(EST), "control": "Nope"})
    # constant data with a standardized effect: no crash, no interval
    res = run_ok("estimation_stats", wide({"A": [1, 1, 1], "B": [1, 1, 1]}), {"columns": ["A", "B"],
                                                                           "effect": "cohens_d"})
    assert rows(res, "Effect sizes")[0]["ci"] == "not available"


# =================================================================== 2. qPCR

QPCR_OPTS = {"ct": "Ct", "gene": "Gene", "sample": "Sample", "group": "Group"}


def ddct_by_hand(df, refs, control, eff=None):
    """Independent ΔΔCt: per-sample mean Ct → ΔCt → group statistics."""
    eff = eff or {}
    m = df.groupby(["Sample", "Gene"])["Ct"].mean().unstack()
    for g in m.columns:
        m[g] = m[g] * math.log2(eff.get(g, 2.0))
    grp = df.drop_duplicates("Sample").set_index("Sample")["Group"]
    ref = m[refs].mean(axis=1)
    out = {}
    for gene in [g for g in m.columns if g not in refs]:
        dct = m[gene] - ref
        out[gene] = {g: dct[grp[grp == g].index].to_numpy() for g in grp.unique()}
    return out


def test_qpcr_sample_matches_hand_calculation():
    df = sample("qpcr.csv")
    assert df.groupby(["Sample", "Gene"]).size().eq(3).all() and df["Sample"].nunique() == 6
    res = run_ok("qpcr_ddct", wire(df), {**QPCR_OPTS, "ref_genes": "GAPDH, ACTB", "control": "Control"})
    hand = ddct_by_hand(df, ["GAPDH", "ACTB"], "Control")
    t = rows(res, "Relative expression")
    assert [r["gene"] for r in t] == ["IL6", "IL6", "TNF", "TNF", "MYC", "MYC"]
    for gene in ("IL6", "TNF", "MYC"):
        c, x = hand[gene]["Control"], hand[gene]["LPS"]
        ctrl = next(r for r in t if r["gene"] == gene and r["group"].startswith("Control"))
        trt = next(r for r in t if r["gene"] == gene and r["group"] == "LPS")
        assert ctrl["n"] == trt["n"] == 3                                  # biological samples, not 9 wells
        assert ctrl["dct"] == pytest.approx(c.mean()) and ctrl["fc"] == 1 and ctrl["ddct"] == 0
        ddct = x.mean() - c.mean()
        assert trt["ddct"] == pytest.approx(ddct) and trt["fc"] == pytest.approx(2 ** -ddct)
        assert trt["log2fc"] == pytest.approx(-ddct) and trt["sd"] == pytest.approx(x.std(ddof=1))
        w = stats.ttest_ind(x, c, equal_var=False)
        ci = w.confidence_interval(0.95)
        assert trt["p"] == pytest.approx(w.pvalue)
        assert trt["lo"] == pytest.approx(2 ** -ci.high) and trt["hi"] == pytest.approx(2 ** -ci.low)
        assert trt["lo"] < trt["fc"] < trt["hi"]
        half = stats.t.ppf(0.975, 2) * c.std(ddof=1) / math.sqrt(3)
        assert ctrl["lo"] == pytest.approx(2 ** -half) and ctrl["hi"] == pytest.approx(2 ** half)
    il6 = next(r for r in t if r["gene"] == "IL6" and r["group"] == "LPS")
    myc = next(r for r in t if r["gene"] == "MYC" and r["group"] == "LPS")
    assert il6["fc"] > 4 and il6["p"] < 0.05 and myc["p"] > 0.05           # the sample tells a clear story
    per = rows(res, "Every sample")
    assert len(per) == 18
    one = next(r for r in per if r["sample"] == "L2" and r["gene"] == "TNF")
    s = df[df["Sample"] == "L2"].groupby("Gene")["Ct"].mean()
    assert one["ct"] == pytest.approx(s["TNF"]) and one["ref"] == pytest.approx((s["GAPDH"] + s["ACTB"]) / 2)
    assert one["dct"] == pytest.approx(s["TNF"] - (s["GAPDH"] + s["ACTB"]) / 2)
    assert one["fc"] == pytest.approx(2 ** -(one["dct"] - hand["TNF"]["Control"].mean()))
    notes = " ".join(table(res, "Relative expression")["footnotes"])
    assert "Livak" in notes and "Schmittgen & Livak 2008" in notes and "Welch" in notes and "ΔCt" in notes
    assert "IL6" in summary(res) and "GAPDH" in summary(res) and len(plots(res)) == 1


def test_qpcr_reference_choice_control_group_and_auto_detection():
    df = sample("qpcr.csv")
    one = run_ok("qpcr_ddct", wire(df), {**QPCR_OPTS, "ref_genes": "gapdh"})        # case-insensitive, one reference
    t = rows(one, "Relative expression")
    assert {r["gene"] for r in t} == {"ACTB", "IL6", "TNF", "MYC"}                    # ACTB is now a target
    hand = ddct_by_hand(df, ["GAPDH"], "Control")
    il6 = next(r for r in t if r["gene"] == "IL6" and r["group"] == "LPS")
    assert il6["ddct"] == pytest.approx(hand["IL6"]["LPS"].mean() - hand["IL6"]["Control"].mean())
    flipped = run_ok("qpcr_ddct", wire(df), {**QPCR_OPTS, "ref_genes": "GAPDH", "control": "LPS"})
    back = next(r for r in rows(flipped, "Relative expression") if r["gene"] == "IL6" and r["group"] == "Control")
    assert back["fc"] == pytest.approx(1 / il6["fc"]) and back["p"] == pytest.approx(il6["p"])
    auto = run_ok("qpcr_ddct", wire(df), QPCR_OPTS)
    assert "GAPDH, ACTB" in warnings_of(auto)
    both = run_ok("qpcr_ddct", wire(df), {**QPCR_OPTS, "ref_genes": "GAPDH, ACTB"})
    assert rows(auto, "Relative expression") == rows(both, "Relative expression")
    none = run_ok("qpcr_ddct", wire(df), {**QPCR_OPTS, "ref_genes": "GAPDH, ACTB", "test": "none"})
    r0 = rows(none, "Relative expression")[1]
    assert "p" not in r0 and r0["lo"] == pytest.approx(rows(both, "Relative expression")[1]["lo"])


def test_qpcr_efficiency_correction_is_pfaffl():
    df = sample("qpcr.csv")
    df = df[df["Gene"].isin(["GAPDH", "IL6"])]
    base = rows(run_ok("qpcr_ddct", wire(df), {**QPCR_OPTS, "ref_genes": "GAPDH"}), "Relative expression")[1]
    same = run_ok("qpcr_ddct", wire(df), {**QPCR_OPTS, "ref_genes": "GAPDH", "efficiency": 1.9})
    r = rows(same, "Relative expression")[1]
    assert r["fc"] == pytest.approx(1.9 ** -base["ddct"]) and r["p"] == pytest.approx(base["p"])
    assert "Pfaffl" in " ".join(table(same, "Relative expression")["footnotes"])
    res = run_ok("qpcr_ddct", wire(df), {**QPCR_OPTS, "ref_genes": "GAPDH",
                                         "gene_efficiencies": "IL6=1.85, GAPDH=97%"})
    m = df.groupby(["Group", "Sample", "Gene"])["Ct"].mean().unstack().groupby("Group").mean()
    pfaffl = (1.85 ** (m.loc["Control", "IL6"] - m.loc["LPS", "IL6"])
              / 1.97 ** (m.loc["Control", "GAPDH"] - m.loc["LPS", "GAPDH"]))        # Pfaffl (2001), eq. 1
    assert rows(res, "Relative expression")[1]["fc"] == pytest.approx(pfaffl, rel=1e-10)
    assert "not in the gene column" in run_err("qpcr_ddct", wire(df), {**QPCR_OPTS, "ref_genes": "GAPDH",
                                                                       "gene_efficiencies": "XYZ=1.9"})
    assert "plausible" in run_err("qpcr_ddct", wire(df), {**QPCR_OPTS, "ref_genes": "GAPDH",
                                                          "gene_efficiencies": "IL6=3.5"})


def three_group_qpcr():
    rng = np.random.default_rng(5)
    recs = []
    for g, shift in (("Vehicle", 0.0), ("Low", -0.8), ("High", -2.2)):
        for i in range(4):
            load = rng.normal(0, 0.3)
            for gene, base, sh in (("Rpl19", 18.0, 0), ("Fos", 26.0, shift)):
                mu = base + load + sh + rng.normal(0, 0.3)
                for _ in range(2):
                    recs.append((f"{g}-{i + 1}", g, gene, round(mu + rng.normal(0, 0.05), 3)))
    return pd.DataFrame(recs, columns=["Sample", "Group", "Gene", "Ct"])


def test_qpcr_three_groups_use_anova_and_dunnett():
    df = three_group_qpcr()
    res = run_ok("qpcr_ddct", wire(df), {**QPCR_OPTS, "ref_genes": "Rpl19"})        # auto → ANOVA + Dunnett
    hand = ddct_by_hand(df, ["Rpl19"], "Vehicle")["Fos"]
    dn = stats.dunnett(hand["Low"], hand["High"], control=hand["Vehicle"], random_state=np.random.default_rng(1))
    ci = dn.confidence_interval(0.95)
    t = rows(res, "Relative expression")
    assert [r["group"] for r in t] == ["Vehicle (control)", "Low", "High"]
    for j, r in enumerate(t[1:]):
        assert r["p"] == pytest.approx(dn.pvalue[j], abs=2e-3)
        assert r["lo"] == pytest.approx(2 ** -ci.high[j], rel=2e-2) and r["hi"] == pytest.approx(2 ** -ci.low[j], rel=2e-2)
    f, p = stats.f_oneway(hand["Vehicle"], hand["Low"], hand["High"])
    a = rows(res, "One-way ANOVA")[0]
    assert a["f"] == pytest.approx(f) and a["p"] == pytest.approx(p) and (a["dfn"], a["dfd"]) == (2, 9)
    assert "Dunnett" in " ".join(table(res, "Relative expression")["footnotes"])
    assert tables(res) == tables(run_ok("qpcr_ddct", wire(df), {**QPCR_OPTS, "ref_genes": "Rpl19"}))  # deterministic
    welch = rows(run_ok("qpcr_ddct", wire(df), {**QPCR_OPTS, "ref_genes": "Rpl19", "test": "welch"}),
                 "Relative expression")
    assert welch[2]["p"] == pytest.approx(stats.ttest_ind(hand["High"], hand["Vehicle"], equal_var=False).pvalue)
    med = run_ok("qpcr_ddct", wire(df), {**QPCR_OPTS, "ref_genes": "Rpl19", "replicates": "median"})
    assert rows(med, "Relative expression")[1]["dct"] == pytest.approx(t[1]["dct"])     # duplicates: median = mean


def test_qpcr_error_paths_and_tiny_data():
    df = sample("qpcr.csv")
    assert "Reference gene not found" in run_err("qpcr_ddct", wire(df), {**QPCR_OPTS, "ref_genes": "HPRT"})
    msg = run_err("qpcr_ddct", wire(df), {"ct": "Ct", "gene": "Gene"})
    assert "one row per well" in msg                                              # explains the layout
    assert "no gene of interest" in run_err("qpcr_ddct", wire(df), {**QPCR_OPTS,
                                                                    "ref_genes": "GAPDH, ACTB, IL6, TNF, MYC"})
    bad = df.copy()
    bad.loc[bad["Sample"] == "C1", "Group"] = np.where(np.arange((bad["Sample"] == "C1").sum()) % 2, "LPS", "Control")
    assert "one group" in run_err("qpcr_ddct", wire(bad), {**QPCR_OPTS, "ref_genes": "GAPDH"})
    nohk = df[df["Gene"].isin(["IL6", "TNF"])]
    assert "Type the name" in run_err("qpcr_ddct", wire(nohk), QPCR_OPTS)
    assert "only one gene" in run_err("qpcr_ddct", wire(df[df["Gene"] == "IL6"]), {**QPCR_OPTS, "ref_genes": "IL6"})
    odd = df.copy()
    odd["Ct"] = odd["Ct"] * 100
    assert "between 0 and 60" in run_err("qpcr_ddct", wire(odd), {**QPCR_OPTS, "ref_genes": "GAPDH"})
    # one biological sample per group: fold change but no interval, and no crash
    tiny = df[df["Sample"].isin(["C1", "L1"])]
    res = run_ok("qpcr_ddct", wire(tiny), {**QPCR_OPTS, "ref_genes": "GAPDH"})
    r = rows(res, "Relative expression")[1]
    assert r["n"] == 1 and r["fc"] > 0 and (r["lo"] is None or not np.isfinite(r["lo"]))
    assert "fewer than two biological samples" in warnings_of(res)
    # a sample lacking the reference gene is dropped with a warning; missing Ct rows are ignored
    part = df[~((df["Sample"] == "L3") & (df["Gene"] == "GAPDH"))].copy()
    part.loc[part.index[0], "Ct"] = np.nan
    res = run_ok("qpcr_ddct", wire(part), {**QPCR_OPTS, "ref_genes": "GAPDH"})
    assert "L3" in warnings_of(res) and "missing Ct" in warnings_of(res)
    assert rows(res, "Relative expression")[1]["n"] == 2


# =================================================================== 3. P value adjustment

PV = [0.001, 0.008, 0.039, 0.041, 0.042, 0.06, 0.074, 0.205, 0.212, 0.216, 0.222, 0.251, 0.269, 0.275, 0.34,
      0.341, 0.384, 0.569, 0.594, 0.696, 0.762, 0.94, 0.942, 0.975, 0.986]          # Benjamini & Hochberg-style list
# R: round(p.adjust(p, m)[1:6], 6) for m in bonferroni, holm, hochberg, BH, BY
R_ADJ = {"bonferroni": [0.025, 0.200, 0.975, 1, 1, 1], "holm": [0.025, 0.192, 0.897, 0.902, 0.902, 1],
         "hochberg": [0.025, 0.192, 0.882, 0.882, 0.882, 0.986], "fdr_bh": [0.025, 0.100, 0.210, 0.210, 0.210, 0.250],
         "fdr_by": [0.095399, 0.381596, 0.801351, 0.801351, 0.801351, 0.953990]}
SM_NAME = {"bonferroni": "bonferroni", "holm": "holm", "hochberg": "simes-hochberg", "fdr_bh": "fdr_bh",
           "fdr_by": "fdr_by"}


@pytest.mark.parametrize("method", list(R_ADJ))
def test_p_adjust_matches_r_and_statsmodels(method):
    from statsmodels.stats.multitest import multipletests
    labels = [f"g{i}" for i in range(len(PV))]
    res = run_ok("p_adjust", data(col("P", PV), col("gene", labels, "nominal")),
                 {"p": "P", "label": "gene", "method": method, "sort": False})
    t = rows(res, "Adjusted P values")
    assert [r["label"] for r in t] == labels and [r["rank"] for r in t] == list(range(1, 26))
    assert [r["adj"] for r in t[:6]] == pytest.approx(R_ADJ[method], abs=5e-7)
    # shuffled order and a larger random list against statsmodels
    rng = np.random.default_rng(3)
    p = np.r_[rng.uniform(0, 1, 300), rng.beta(0.3, 8, 100)]
    rng.shuffle(p)
    res = run_ok("p_adjust", data(col("P", p)), {"p": "P", "method": method, "sort": False, "alpha": 0.1})
    rej, adj, _, _ = multipletests(p, alpha=0.1, method=SM_NAME[method])
    got = rows(res, "Adjusted P values")
    assert [r["adj"] for r in got] == pytest.approx(list(adj), abs=1e-12)
    assert [r["sig"] == "Yes" for r in got] == list(rej)
    assert [r["rank"] for r in got] == list(stats.rankdata(p, method="ordinal").astype(int))
    k = int(rej.sum())
    assert summary(res).startswith(f"{k} of 400 tests")
    assert kv(res, "Summary", "Discoveries" if method.startswith("fdr") else "Significant") == str(k)
    assert kv(res, "Summary", "Raw P values below") == str(int((p < 0.1).sum()))


def qvalue_reference(p):
    """Straight transcription of qvalue::qvalue(p, pi0.method = "bootstrap") (Storey lab, Bioconductor)."""
    p = np.asarray(p, float)
    m = len(p)
    lam = [round(0.05 * i, 2) for i in range(1, 20)]
    pi0s = [float(np.mean(p >= l) / (1 - l)) for l in lam]
    minpi0 = float(np.quantile(pi0s, 0.1))
    best, pi0 = math.inf, 1.0
    for l, est in zip(lam, pi0s):
        w = int(np.sum(p >= l))
        mse = (w / (m ** 2 * (1 - l) ** 2)) * (1 - w / m) + (est - minpi0) ** 2
        if mse < best - 1e-15:
            best, pi0 = mse, min(est, 1.0)
    q = np.empty(m)
    prev = 1.0
    for rank, i in zip(range(m, 0, -1), np.argsort(p)[::-1]):
        prev = min(prev, p[i] * m / rank)
        q[i] = pi0 * min(1.0, prev)
    return q, pi0


def test_storey_qvalues():
    rng = np.random.default_rng(11)
    p = np.r_[rng.uniform(0, 1, 1600), rng.beta(0.2, 12, 400)]            # 80% true nulls
    rng.shuffle(p)
    res = run_ok("p_adjust", data(col("P", p)), {"p": "P", "method": "qvalue", "sort": False})
    q, pi0 = qvalue_reference(p)
    got = rows(res, "Adjusted P values")
    assert [r["adj"] for r in got] == pytest.approx(list(q), abs=1e-12)
    assert float(kv(res, "Summary", "Estimated proportion of true nulls")) == pytest.approx(pi0, abs=1e-4)
    assert 0.72 < pi0 < 0.88                                                 # recovers the simulated 0.8
    bh = rows(run_ok("p_adjust", data(col("P", p)), {"p": "P", "method": "fdr_bh", "sort": False}),
              "Adjusted P values")
    assert all(a["adj"] <= b["adj"] + 1e-15 for a, b in zip(got, bh))        # q ≤ BH-adjusted P
    assert sum(r["sig"] == "Yes" for r in got) >= sum(r["sig"] == "Yes" for r in bh)
    assert "q-value" in table(res, "Adjusted P values")["columns"][3]["label"]
    # no large P values → π₀ cannot be estimated → falls back to Benjamini–Hochberg, with a warning
    small = [0.001, 0.002, 0.01, 0.02, 0.03, 0.2, 0.4]
    res = run_ok("p_adjust", data(col("P", small)), {"p": "P", "method": "qvalue", "sort": False})
    bh = run_ok("p_adjust", data(col("P", small)), {"p": "P", "method": "fdr_bh", "sort": False})
    assert [r["adj"] for r in rows(res, "Adjusted")] == [r["adj"] for r in rows(bh, "Adjusted")]
    assert "π₀ = 1" in warnings_of(res) and "unreliable" in warnings_of(res)


def test_p_adjust_table_sorting_missing_values_and_errors():
    v = sample("volcano.csv")
    res = run_ok("p_adjust", wire(v), {"p": "P value", "label": "Gene"})
    t = rows(res, "Adjusted P values")
    assert [r["p"] for r in t] == sorted(v["P value"]) and t[0]["rank"] == 1 and t[0]["label"].startswith("GENE")
    from statsmodels.stats.multitest import multipletests
    k = int(multipletests(v["P value"], alpha=0.05, method="fdr_bh")[0].sum())
    assert f"{k} of {len(v)} tests are discoveries at a false discovery rate of 5%" in summary(res)
    assert len(plots(res)) == 1
    res = run_ok("p_adjust", data(col("P", [0.01, None, 0.04, 0.03])), {"p": "P", "method": "bonferroni"})
    assert [r["adj"] for r in rows(res, "Adjusted")] == pytest.approx([0.03, 0.09, 0.12])
    assert [r["label"] for r in rows(res, "Adjusted")] == ["Row 1", "Row 4", "Row 3"]
    assert "ignored" in warnings_of(res) and summary(res).startswith("1 of 3 tests is significant")
    one = run_ok("p_adjust", data(col("P", [0.2])), {"p": "P", "method": "holm"})
    assert rows(one, "Adjusted")[0]["adj"] == 0.2 and summary(one).startswith("0 of 1")
    msg = run_err("p_adjust", data(col("P", [0.01, 1.3, 0.5])), {"p": "P"})
    assert "between 0 and 1" in msg and "row 2" in msg
    assert "between 0 and 1" in run_err("p_adjust", data(col("P", [-0.01, 0.3])), {"p": "P"})
    assert "no numbers" in run_err("p_adjust", data(col("P", [None, None])), {"p": "P"})


# =================================================================== 4. enrichment

def test_enrichment_from_four_numbers():
    N, a, b, k = 20000, 300, 500, 25
    res = run_ok("enrichment", None, {"population": N, "size_a": a, "size_b": b, "overlap": k})
    get = lambda item: kv(res, "Overlap", item)                             # noqa: E731
    assert get("Overlap expected") == pytest.approx(a * b / N) and get("Fold enrichment") == pytest.approx(k / 7.5)
    assert get("Jaccard") == pytest.approx(k / (a + b - k))
    t = rows(res, "Tests")
    tab = [[k, a - k], [b - k, N - a - b + k]]
    assert t[0]["p"] == pytest.approx(stats.hypergeom.sf(k - 1, N, a, b), rel=1e-10)
    assert t[0]["p"] == pytest.approx(stats.fisher_exact(tab, alternative="greater")[1], rel=1e-8)
    assert t[0]["p"] == pytest.approx(1.643292995e-07, rel=1e-8)            # R: fisher.test(m, alternative="greater")
    brute = sum(math.comb(a, x) * math.comb(N - a, b - x) for x in range(k, a + 1)) / math.comb(N, b)
    assert t[0]["p"] == pytest.approx(brute, rel=1e-9)
    assert t[1]["p"] == pytest.approx(stats.hypergeom.cdf(k, N, a, b)) and t[1]["p"] > 0.999
    assert t[2]["p"] == pytest.approx(stats.fisher_exact(tab)[1], rel=1e-8)
    o = rows(res, "Odds ratio")[0]
    # R: fisher.test(matrix(c(25,475,275,19225),2)) → 3.679317 (2.316199, 5.614315)
    assert o["or_"] == pytest.approx(3.679317, rel=1e-3)
    assert o["lo"] == pytest.approx(2.316199, rel=1e-3) and o["hi"] == pytest.approx(5.614315, rel=1e-3)
    assert rows(res, "2 × 2")[1] == {"row": "Not in list A", "in_b": 475, "out_b": 19225}
    assert "more items than expected" in summary(res) and len(plots(res)) == 1


def test_enrichment_depletion_and_no_overlap():
    res = run_ok("enrichment", None, {"population": 1000, "size_a": 300, "size_b": 400, "overlap": 90})
    t = rows(res, "Tests")
    assert t[1]["p"] == pytest.approx(stats.hypergeom.cdf(90, 1000, 300, 400)) and t[1]["p"] < 0.001
    assert t[0]["p"] + t[1]["p"] == pytest.approx(1 + stats.hypergeom.pmf(90, 1000, 300, 400))
    assert "fewer items than expected" in summary(res)
    res = run_ok("enrichment", None, {"population": 50, "size_a": 5, "size_b": 6, "overlap": 0})
    assert rows(res, "Tests")[0]["p"] == pytest.approx(1.0) and rows(res, "Odds ratio")[0]["or_"] == 0
    res = run_ok("enrichment", None, {"population": 10, "size_a": 4, "size_b": 4, "overlap": 4})     # complete overlap
    assert rows(res, "Tests")[0]["p"] == pytest.approx(1 / math.comb(10, 4))


def test_enrichment_from_two_columns():
    a = [f"G{i}" for i in range(1, 41)]                                    # 40 ids
    b = [f"G{i}" for i in range(31, 61)] + ["G31", " G32 "]                # 30 ids, 10 shared, 2 repeats
    d = data(col("Up", a, "nominal"), col("Pathway", b + [None] * (len(a) - len(b)), "nominal"))
    res = run_ok("enrichment", d, {"input": "columns", "set_a": "Up", "set_b": "Pathway", "population": 500})
    assert kv(res, "Overlap", "Size of Up") == 40 and kv(res, "Overlap", "Size of Pathway") == 30
    assert kv(res, "Overlap", "Observed overlap") == 10
    assert rows(res, "Tests")[0]["p"] == pytest.approx(stats.hypergeom.sf(9, 500, 40, 30))
    assert [r["id"] for r in rows(res, "Shared identifiers")] == sorted(f"G{i}" for i in range(31, 41))
    assert "repeated" in warnings_of(res)
    # default background = union, with a loud warning that it is the wrong background
    res = run_ok("enrichment", d, {"input": "columns", "set_a": "Up", "set_b": "Pathway"})
    assert kv(res, "Overlap", "Population") == 60 and "background" in warnings_of(res)
    assert rows(res, "Tests")[0]["p"] == pytest.approx(1.0)
    assert "smaller than" in run_err("enrichment", d, {"input": "columns", "set_a": "Up", "set_b": "Pathway",
                                                       "population": 50})
    assert "different columns" in run_err("enrichment", d, {"input": "columns", "set_a": "Up", "set_b": "Up"})


def test_enrichment_rejects_impossible_numbers():
    o = {"population": 100, "size_a": 20, "size_b": 30, "overlap": 5}
    assert "population size" in run_err("enrichment", None, {**o, "population": None})
    assert "overlap" in run_err("enrichment", None, {**o, "overlap": None})
    assert "cannot be larger than the smaller list" in run_err("enrichment", None, {**o, "overlap": 25})
    assert "larger than the population" in run_err("enrichment", None, {**o, "size_a": 200, "overlap": 5})
    assert "more than the population" in run_err("enrichment", None, {"population": 40, "size_a": 30, "size_b": 30,
                                                                      "overlap": 5})
    assert "at least one item" in run_err("enrichment", None, {**o, "size_a": 0, "overlap": 0})


# =================================================================== 5. trend tests

JT = {"0 mg": [40, 35, 38, 43, 44, 41], "1 mg": [38, 40, 47, 44, 40, 42],
      "5 mg": [48, 40, 45, 43, 46, 44], "25 mg": [50, 48, 47, 52, 49, 51]}


def test_jonckheere_terpstra_against_kendall_and_brute_force():
    res = run_ok("trend_test", wide(JT), {"columns": list(JT), "p_method": "normal"})
    r = rows(res, "Jonckheere")[0]
    g = list(JT.values())
    j = sum((y > x) + 0.5 * (y == x) for a, b in itertools.combinations(range(4), 2) for x in g[a] for y in g[b])
    assert r["j"] == pytest.approx(j) and r["mean"] == pytest.approx((24 ** 2 - 4 * 36) / 4)
    vals = np.concatenate(g)
    idx = np.repeat(np.arange(4), 6)
    kt = stats.kendalltau(idx, vals, method="asymptotic")
    # R: cor.test(v, as.integer(g), method="kendall", exact=FALSE) → z = 3.9781, p = 6.947e-05
    assert r["z"] == pytest.approx(3.9781, abs=5e-5) and r["p_norm"] == pytest.approx(6.947e-05, rel=1e-3)
    assert r["p_norm"] == pytest.approx(kt.pvalue, rel=1e-9) and r["tau"] == pytest.approx(kt.statistic)
    assert r["tau"] == pytest.approx(0.6461241, abs=1e-6)
    assert r["prob"] == pytest.approx(j / (6 * 36))
    assert "increase significantly" in summary(res) and "normal approximation" in summary(res)
    assert "0 mg → 1 mg → 5 mg → 25 mg" in " ".join(table(res, "Jonckheere")["footnotes"])
    # one-tailed, and the reversed order
    inc = rows(run_ok("trend_test", wide(JT), {"columns": list(JT), "p_method": "normal", "tails": "increasing"}),
               "Jonckheere")[0]
    dec = rows(run_ok("trend_test", wide(JT), {"columns": list(JT), "p_method": "normal", "tails": "decreasing"}),
               "Jonckheere")[0]
    assert inc["p_norm"] == pytest.approx(r["p_norm"] / 2) and dec["p_norm"] == pytest.approx(1 - r["p_norm"] / 2)
    rev = rows(run_ok("trend_test", wide(JT), {"columns": list(JT)[::-1], "p_method": "normal"}), "Jonckheere")[0]
    assert rev["z"] == pytest.approx(-r["z"]) and rev["p_norm"] == pytest.approx(r["p_norm"])


def test_jonckheere_permutation_is_reproducible_and_layout_independent():
    o = {"columns": list(JT), "seed": 4}
    res = run_ok("trend_test", wide(JT), o)                                 # N = 24 → automatic = permutation
    r = rows(res, "Jonckheere")[0]
    assert "permutation" in summary(res) and "seed 4" in " ".join(table(res, "Jonckheere")["footnotes"])
    # R: coin::independence_test(v ~ ordered g, ytrafo = rank_trafo) gives 2.1e-4 (linear-by-linear, asymptotic)
    assert 1 / 10001 <= r["p_perm"] < 1e-3
    assert rows(run_ok("trend_test", wide(JT), o), "Jonckheere")[0] == r
    long = to_long(JT)
    assert rows(run_ok("trend_test", long, {"layout": "long", "dep": "value", "group": "grp", "seed": 4}),
                "Jonckheere")[0] == r
    # under the null the permutation and normal P values agree
    rng = np.random.default_rng(2)
    null = {f"g{i}": rng.normal(0, 1, 9).round(2) for i in range(4)}
    n = rows(run_ok("trend_test", wide(null), {"columns": list(null), "p_method": "permutation",
                                               "resamples": 20000}), "Jonckheere")[0]
    assert n["p_perm"] == pytest.approx(n["p_norm"], abs=0.02)
    big = {f"g{i}": rng.normal(i * 0.1, 1, 30) for i in range(3)}             # N = 90 → automatic = normal
    res = run_ok("trend_test", wide(big), {"columns": list(big)})
    assert "p_perm" not in rows(res, "Jonckheere")[0] and "normal approximation" in summary(res)


def test_jonckheere_error_paths():
    assert "three ordered groups" in run_err("trend_test", wide({"a": [1, 2, 3], "b": [2, 3, 4]}),
                                             {"columns": ["a", "b"]})
    same = {"a": [1, 1], "b": [1, 1], "c": [1, 1]}
    assert "identical" in run_err("trend_test", wide(same), {"columns": list(same)})
    tiny = {"a": [1], "b": [2], "c": [3]}                                    # one value per group: still runs
    r = rows(run_ok("trend_test", wide(tiny), {"columns": list(tiny)}), "Jonckheere")[0]
    assert r["j"] == 3 and r["prob"] == 1


def test_cochran_armitage_against_r_and_hand_formula():
    ev, n = [2, 5, 9, 14], [20, 20, 20, 20]
    res = run_ok("trend_test", None, {"test": "ca", "ca_form": "counts", "events": "2, 5, 9, 14",
                                      "totals": "20, 20, 20, 20", "names": "0, 1, 5, 25"})
    r = rows(res, "Cochran")[0]
    # R: prop.trend.test(c(2,5,9,14), rep(20,4)) → X-squared = 17.06666667, p = 3.609023237e-05
    assert r["chi2"] == pytest.approx(17.06666667, rel=1e-9) and r["p"] == pytest.approx(3.609023237e-05, rel=1e-8)
    assert r["z"] > 0 and r["slope"] == pytest.approx(0.2)
    score = np.repeat([1, 2, 3, 4], n)
    y = np.concatenate([[1] * e + [0] * (m - e) for e, m in zip(ev, n)])
    assert r["chi2"] == pytest.approx(len(y) * np.corrcoef(score, y)[0, 1] ** 2)       # χ² = N·r²
    part = rows(res, "Partition")
    chi_total = stats.chi2_contingency(np.array([ev, np.subtract(n, ev)]), correction=False)[0]
    assert part[2]["chi2"] == pytest.approx(chi_total) and part[2]["df"] == 3
    assert part[1]["chi2"] == pytest.approx(chi_total - r["chi2"]) and part[1]["df"] == 2
    assert part[1]["p"] == pytest.approx(stats.chi2.sf(chi_total - r["chi2"], 2))
    g = rows(res, "Groups in the tested order")
    assert [x["group"] for x in g] == ["0", "1", "5", "25"] and g[3]["prop"] == pytest.approx(0.7)
    assert "increases significantly" in summary(res)
    # unequal groups and dose scores. R: prop.trend.test(c(3,4,9,11), c(25,20,22,18), score=c(0,1,5,25))
    res = run_ok("trend_test", None, {"test": "ca", "ca_form": "counts", "events": "3,4,9,11",
                                      "totals": "25,20,22,18", "scores": "0, 1, 5, 25", "tails": "increasing"})
    r = rows(res, "Cochran")[0]
    assert r["chi2"] == pytest.approx(11.46274386, rel=1e-9) and r["p"] == pytest.approx(7.100538224e-04 / 2, rel=1e-8)
    assert "0 = 0" not in " ".join(table(res, "Cochran")["footnotes"]) and "Group 4 = 25" in " ".join(
        table(res, "Cochran")["footnotes"])


def test_cochran_armitage_from_raw_rows_and_errors():
    ev, n, names = [3, 4, 9, 11], [25, 20, 22, 18], ["none", "low", "mid", "high"]
    dose, out = [], []
    for e, m, nm in zip(ev, n, names):
        dose += [nm] * m
        out += ["tumor"] * e + ["clear"] * (m - e)
    d = {"columns": [{"name": "dose", "type": "ordinal", "values": dose, "levels": names},
                     {"name": "result", "type": "nominal", "values": out, "levels": ["clear", "tumor"]}]}
    raw = run_ok("trend_test", d, {"test": "ca", "dose": "dose", "outcome": "result", "event": "tumor"})
    typed = run_ok("trend_test", None, {"test": "ca", "ca_form": "counts", "events": "3,4,9,11",
                                        "totals": "25,20,22,18"})
    assert rows(raw, "Cochran")[0] == rows(typed, "Cochran")[0]
    assert [g["group"] for g in rows(raw, "Groups")] == names and [g["events"] for g in rows(raw, "Groups")] == ev
    other = run_ok("trend_test", d, {"test": "ca", "dose": "dose", "outcome": "result", "event": "clear"})
    assert rows(other, "Cochran")[0]["z"] == pytest.approx(-rows(raw, "Cochran")[0]["z"])
    assert rows(other, "Cochran")[0]["p"] == pytest.approx(rows(raw, "Cochran")[0]["p"])
    base = {"test": "ca", "ca_form": "counts"}
    assert "three ordered groups" in run_err("trend_test", None, {**base, "events": "1,2", "totals": "9,9"})
    assert "more events than subjects" in run_err("trend_test", None, {**base, "events": "1,2,30", "totals": "9,9,9"})
    assert "3 event counts but 2" in run_err("trend_test", None, {**base, "events": "1,2,3", "totals": "9,9"})
    assert "Type the number" in run_err("trend_test", None, base)
    assert "No subject had the event" in run_err("trend_test", None, {**base, "events": "0,0,0", "totals": "9,9,9"})
    assert "one score per group" in run_err("trend_test", None, {**base, "events": "1,2,3", "totals": "9,9,9",
                                                                 "scores": "1,2"})
    three = dict(d)
    three["columns"] = [d["columns"][0], {"name": "result", "type": "nominal",
                                          "values": ["a", "b", "c"] * 28 + ["a"]}]
    assert "exactly two categories" in run_err("trend_test", three, {"test": "ca", "dose": "dose",
                                                                     "outcome": "result"})
    small = run_ok("trend_test", None, {**base, "events": "0,1,3", "totals": "5,5,5"})
    assert "expected counts are small" in warnings_of(small)


# =================================================================== 6. t-SNE / UMAP

PANEL = ["IL-6", "TNF-α", "CRP", "IL-10", "IFN-γ", "VEGF"]


def test_tsne_matches_scikit_learn_and_is_reproducible():
    from sklearn.manifold import TSNE
    df = sample("biomarker_panel.csv")
    o = {"variables": PANEL, "color": "Subtype", "perplexity": 20, "seed": 5}
    res = run_ok("tsne", wire(df), o)
    t = rows(res, "coordinates")
    assert len(t) == len(df) and t[0]["grp"] == df["Subtype"][0] and t[0]["row"] == "1"
    x = df[PANEL].to_numpy(float)
    z = (x - x.mean(0)) / x.std(0, ddof=1)
    emb = TSNE(n_components=2, perplexity=20, init="pca", learning_rate="auto", random_state=5).fit_transform(z)
    got = np.array([[r["x"], r["y"]] for r in t])
    assert got == pytest.approx(emb, abs=1e-3)
    assert rows(run_ok("tsne", wire(df), o), "coordinates") == t                      # same seed, same map
    # a PCA start does not depend on the seed; a random start does, and is reproducible for a given seed
    other = np.array([[r["x"], r["y"]] for r in rows(run_ok("tsne", wire(df), {**o, "seed": 6}), "coordinates")])
    assert np.allclose(other, got, atol=1e-3)
    rnd = [np.array([[r["x"], r["y"]] for r in rows(run_ok("tsne", wire(df), {**o, "init": "random", "seed": sd}),
                                                    "coordinates")]) for sd in (6, 6, 7)]
    assert np.allclose(rnd[0], rnd[1]) and not np.allclose(rnd[0], rnd[2], atol=1e-3)
    assert not np.allclose(rnd[0], got, atol=1e-3)
    # well separated groups stay together: the nearest neighbour in the map belongs to the same cluster
    from sklearn.neighbors import NearestNeighbors
    rng = np.random.default_rng(0)
    centers = rng.normal(0, 6, (3, 8))
    sim = pd.DataFrame(np.vstack([c + rng.normal(0, 1, (30, 8)) for c in centers]), columns=[f"v{i}" for i in range(8)])
    sim["cluster"] = np.repeat(["a", "b", "c"], 30)
    m = rows(run_ok("tsne", wire(sim), {"variables": [f"v{i}" for i in range(8)], "color": "cluster",
                                        "perplexity": 10}), "coordinates")
    xy = np.array([[r["x"], r["y"]] for r in m])
    nn = NearestNeighbors(n_neighbors=2).fit(xy).kneighbors(xy, return_distance=False)[:, 1]
    lab = sim["cluster"].to_numpy()
    assert (lab[nn] == lab).mean() > 0.95 and [r["grp"] for r in m] == list(lab)
    assert len(plots(res)) == 1 and "t-SNE" in summary(res)
    assert "distances between separate clusters" in warnings_of(res)
    assert kv(res, "settings", "Method") == "t-SNE (perplexity 20, PCA start)"


def test_tsne_options_small_tables_and_errors():
    df = sample("biomarker_panel.csv")
    small = df.iloc[:12]
    res = run_ok("tsne", wire(small), {"variables": PANEL, "label": "Subtype", "standardize": False,
                                       "show_plot": False})
    assert "perplexity was reduced from 30 to 3.67" in warnings_of(res) and not plots(res)
    assert len(rows(res, "coordinates")) == 12 and kv(res, "settings", "Scaling") == "centered only"
    res = run_ok("tsne", wire(df), {"variables": PANEL, "pca_dims": 3, "show_coords": False})
    assert "reduced to 3 principal components" in " ".join(table(res, "settings")["footnotes"])
    assert len(tables(res)) == 1
    gaps = df.copy()
    gaps.loc[[0, 5], "CRP"] = np.nan
    res = run_ok("tsne", wire(gaps), {"variables": PANEL})
    assert len(rows(res, "coordinates")) == len(df) - 2 and "2 row(s)" in warnings_of(res)
    assert rows(res, "coordinates")[0]["row"] == "2"
    assert "at least 5" in run_err("tsne", wire(df.iloc[:4]), {"variables": PANEL})
    assert "at least 2" in run_err("tsne", wire(df), {"variables": ["CRP"]})
    const = df.copy()
    const[PANEL] = 1.0
    assert "do not vary" in run_err("tsne", wire(const), {"variables": PANEL, "standardize": False})


def test_umap_embedding_or_friendly_message():
    from analysis_ui.analyses.modern import umap_available
    df = sample("biomarker_panel.csv")
    o = {"variables": PANEL, "color": "Subtype", "method": "umap", "n_neighbors": 10, "seed": 2}
    if not umap_available():
        assert "umap-learn" in run_err("tsne", wire(df), o)
        return
    res = run_ok("tsne", wire(df), o)
    t = rows(res, "UMAP coordinates")
    got = np.array([[r["x"], r["y"]] for r in t])
    assert got.shape == (len(df), 2) and np.isfinite(got).all()
    assert rows(run_ok("tsne", wire(df), o), "UMAP coordinates") == t                 # reproducible with a seed
    assert kv(res, "settings", "Method") == "UMAP (10 neighbours, minimum distance 0.1)"
    assert "at least 10" in run_err("tsne", wire(df.iloc[:8]), o)
    few = run_ok("tsne", wire(df.iloc[:12]), {**o, "n_neighbors": 30})
    assert "reduced to 11" in warnings_of(few)


# =================================================================== 7. meta-analysis

# BCG vaccine trials (Colditz et al. 1994): tpos, tneg, cpos, cneg — the dat.bcg data set of metafor
BCG = [(4, 119, 11, 128), (6, 300, 29, 274), (3, 228, 11, 209), (62, 13536, 248, 12619), (33, 5036, 47, 5761),
       (180, 1361, 372, 1079), (8, 2537, 10, 619), (505, 87886, 499, 87892), (29, 7470, 45, 7232),
       (17, 1699, 65, 1600), (186, 50448, 141, 27197), (5, 2493, 3, 2338), (27, 16886, 29, 17825)]
BCG_Y = np.array([math.log((a / (a + b)) / (c / (c + d))) for a, b, c, d in BCG])
BCG_V = np.array([1 / a - 1 / (a + b) + 1 / c - 1 / (c + d) for a, b, c, d in BCG])


def bcg_data():
    return data(col("trial", [f"Trial {i + 1}" for i in range(13)], "nominal"), col("yi", BCG_Y),
                col("sei", np.sqrt(BCG_V)))


def reml_by_optimisation(y, v):
    def nll(t2):
        w = 1 / (v + t2)
        mu = (w * y).sum() / w.sum()
        return 0.5 * (np.log(v + t2).sum() + math.log(w.sum()) + (w * (y - mu) ** 2).sum())
    return optimize.minimize_scalar(nll, bounds=(0, 10), method="bounded", options={"xatol": 1e-12}).x


def test_meta_analysis_reml_matches_metafor_and_direct_optimisation():
    res = run_ok("meta_analysis", bcg_data(), {"study": "trial", "effect": "yi", "se": "sei"})
    p = rows(res, "Pooled estimate")
    h = rows(res, "Heterogeneity")[0]
    re, fe = p[0], p[1]
    # metafor: rma(yi, vi, data = dat.bcg) → tau^2 = 0.3132, I^2 = 92.22%, H^2 = 12.86, Q(12) = 152.2330,
    #          estimate −0.7145, se 0.1798, z = −3.9744, CI −1.0669 to −0.3622
    assert h["tau2"] == pytest.approx(0.3132, abs=5e-5) and h["i2"] == pytest.approx(0.9222, abs=5e-5)
    assert h["h2"] == pytest.approx(12.86, abs=5e-3) and h["q"] == pytest.approx(152.2330, abs=5e-5)
    assert h["df"] == 12 and h["p"] == pytest.approx(stats.chi2.sf(h["q"], 12))
    assert re["est"] == pytest.approx(-0.7145, abs=5e-5) and re["stat"] == pytest.approx(-3.9744, abs=5e-5)
    assert re["lo"] == pytest.approx(-1.0669, abs=5e-5) and re["hi"] == pytest.approx(-0.3622, abs=5e-5)
    tau2 = reml_by_optimisation(BCG_Y, BCG_V)
    assert h["tau2"] == pytest.approx(tau2, rel=1e-6)
    w = 1 / (BCG_V + tau2)
    mu, se = (w * BCG_Y).sum() / w.sum(), math.sqrt(1 / w.sum())
    assert re["est"] == pytest.approx(mu, rel=1e-7) and re["p"] == pytest.approx(2 * stats.norm.sf(abs(mu / se)), rel=1e-5)
    half = stats.t.ppf(0.975, 11) * math.sqrt(tau2 + se ** 2)                       # Higgins et al. 2009
    assert re["pi_lo"] == pytest.approx(mu - half, rel=1e-6) and re["pi_hi"] == pytest.approx(mu + half, rel=1e-6)
    # common-effect model by hand
    wf = 1 / BCG_V
    muf = (wf * BCG_Y).sum() / wf.sum()
    assert fe["model"].startswith("Common") and fe["est"] == pytest.approx(muf)
    assert fe["lo"] == pytest.approx(muf - 1.959964 / math.sqrt(wf.sum()), rel=1e-6) and fe["pi_lo"] is None
    st = rows(res, "Studies")
    assert [s["w"] for s in st] == pytest.approx(list(w / w.sum()), rel=1e-6)
    assert [s["wf"] for s in st] == pytest.approx(list(wf / wf.sum()))
    assert sum(s["w"] for s in st) == pytest.approx(1) and st[0]["study"] == "Trial 1"
    assert st[3]["lo"] == pytest.approx(BCG_Y[3] - 1.959964 * math.sqrt(BCG_V[3]), rel=1e-6)
    assert "considerable" in summary(res) and "prediction interval" in summary(res)
    assert len(plots(res)) == 1 and "Forest plot" in plots(res)[0]["title"]


def test_meta_analysis_dersimonian_laird_and_fixed_match_statsmodels():
    from statsmodels.stats.meta_analysis import combine_effects
    sm = combine_effects(BCG_Y, BCG_V, method_re="dl")
    res = run_ok("meta_analysis", bcg_data(), {"effect": "yi", "se": "sei", "model": "dl"})
    re, fe = rows(res, "Pooled estimate")
    h = rows(res, "Heterogeneity")[0]
    assert h["tau2"] == pytest.approx(sm.tau2) and h["q"] == pytest.approx(sm.q) and h["i2"] == pytest.approx(sm.i2)
    assert h["i2"] == pytest.approx((sm.q - 12) / sm.q) and h["tau"] == pytest.approx(math.sqrt(sm.tau2))
    assert re["est"] == pytest.approx(sm.mean_effect_re) and fe["est"] == pytest.approx(sm.mean_effect_fe)
    assert re["lo"] == pytest.approx(sm.mean_effect_re - 1.959964 * sm.sd_eff_w_re, rel=1e-6)
    assert fe["hi"] == pytest.approx(sm.mean_effect_fe + 1.959964 * sm.sd_eff_w_fe, rel=1e-6)
    assert rows(res, "Studies")[0]["study"] == "Study 1"
    fixed = run_ok("meta_analysis", bcg_data(), {"effect": "yi", "se": "sei", "model": "fixed", "conf_level": 90})
    f = rows(fixed, "Pooled estimate")
    assert len(f) == 1 and f[0]["est"] == pytest.approx(sm.mean_effect_fe)
    assert f[0]["lo"] == pytest.approx(sm.mean_effect_fe - stats.norm.ppf(0.95) * sm.sd_eff_w_fe)
    assert rows(fixed, "Heterogeneity")[0]["tau2"] == pytest.approx(sm.tau2)          # DL value shown for reference
    assert "random-effects model is usually more appropriate" in summary(fixed)


def test_meta_analysis_hartung_knapp():
    res = run_ok("meta_analysis", bcg_data(), {"effect": "yi", "se": "sei", "hartung_knapp": True})
    re = rows(res, "Pooled estimate")[0]
    tau2 = reml_by_optimisation(BCG_Y, BCG_V)
    w = 1 / (BCG_V + tau2)
    mu = (w * BCG_Y).sum() / w.sum()
    se = math.sqrt((w * (BCG_Y - mu) ** 2).sum() / (12 * w.sum()))
    tc = stats.t.ppf(0.975, 12)
    assert "Hartung–Knapp" in re["model"] and re["est"] == pytest.approx(mu, rel=1e-7)
    assert re["stat"] == pytest.approx(mu / se, rel=1e-6) and re["p"] == pytest.approx(2 * stats.t.sf(abs(mu / se), 12), rel=1e-5)
    assert re["lo"] == pytest.approx(mu - tc * se, rel=1e-6) and re["hi"] == pytest.approx(mu + tc * se, rel=1e-6)
    # metafor: rma(yi, vi, data = dat.bcg, test = "knha") → se = 0.1808, t = −3.9520
    assert se == pytest.approx(0.1808, abs=5e-5) and re["stat"] == pytest.approx(-3.9520, abs=5e-4)
    assert "t distribution with 12 df" in " ".join(table(res, "Pooled estimate")["footnotes"])


def test_meta_analysis_ratios_with_confidence_limits():
    df = sample("meta_analysis.csv")
    assert len(df) == 13
    o = {"study": "Study", "effect": "Risk ratio", "precision": "ci", "lower": "Lower 95% CI",
         "upper": "Upper 95% CI", "scale": "log", "show_funnel": True}
    res = run_ok("meta_analysis", wire(df), o)
    re = rows(res, "Pooled estimate")[0]
    # the sample holds the BCG trials as rounded risk ratios: same answer as the exact log risk ratios
    assert re["est"] == pytest.approx(math.exp(-0.7145), rel=2e-3) and re["lo"] == pytest.approx(math.exp(-1.0669), rel=5e-3)
    assert re["lo"] < re["est"] < re["hi"] < 1 and re["pi_hi"] > 1
    y = np.log(df["Risk ratio"].to_numpy())
    se = (np.log(df["Upper 95% CI"]) - np.log(df["Lower 95% CI"])).to_numpy() / (2 * stats.norm.ppf(0.975))
    st = rows(res, "Studies")
    assert [s["se"] for s in st] == pytest.approx(list(se)) and [s["est"] for s in st] == pytest.approx(list(np.exp(y)))
    assert st[0]["study"] == "Aronson 1948"
    tau2 = reml_by_optimisation(y, se ** 2)
    assert rows(res, "Heterogeneity")[0]["tau2"] == pytest.approx(tau2, rel=1e-5)
    # the same numbers entered as log ratios with standard errors give the same pooled ratio
    logd = data(col("y", y), col("se", se))
    asis = rows(run_ok("meta_analysis", logd, {"effect": "y", "se": "se"}), "Pooled estimate")[0]
    assert math.exp(asis["est"]) == pytest.approx(re["est"]) and asis["p"] == pytest.approx(re["p"])
    assert "back-transformed" in " ".join(table(res, "Pooled estimate")["footnotes"])
    assert "ratio" in summary(res) and "excludes 1" in summary(res)
    assert len(plots(res)) == 2
    # ratios analysed without the log scale: warned, because the limits are asymmetric
    wrong = run_ok("meta_analysis", wire(df), {**o, "scale": "asis"})
    assert "not in the middle" in warnings_of(wrong) and "log scale" in warnings_of(wrong)
    # 90% limits are converted with the right z
    nine = df.copy()
    nine["Lower 95% CI"] = np.exp(y - stats.norm.ppf(0.95) * se)
    nine["Upper 95% CI"] = np.exp(y + stats.norm.ppf(0.95) * se)
    r90 = rows(run_ok("meta_analysis", wire(nine), {**o, "input_level": 90}), "Pooled estimate")[0]
    assert r90["est"] == pytest.approx(re["est"], rel=1e-9) and r90["lo"] == pytest.approx(re["lo"], rel=1e-9)


def test_meta_analysis_homogeneous_studies_and_error_paths():
    d = data(col("y", [0.50, 0.52, 0.48, 0.51]), col("se", [0.2, 0.25, 0.3, 0.22]))
    res = run_ok("meta_analysis", d, {"effect": "y", "se": "se"})
    h = rows(res, "Heterogeneity")[0]
    re, fe = rows(res, "Pooled estimate")
    assert h["tau2"] == 0 and h["i2"] == 0 and re["est"] == pytest.approx(fe["est"]) and re["lo"] == pytest.approx(fe["lo"])
    assert "low" in summary(res) and "only 4 studies" in warnings_of(res)
    two = run_ok("meta_analysis", data(col("y", [0.2, 0.9]), col("se", [0.1, 0.1])), {"effect": "y", "se": "se"})
    assert rows(two, "Pooled estimate")[0]["pi_lo"] is None                    # needs three studies
    gaps = run_ok("meta_analysis", data(col("y", [0.2, 0.9, 0.4]), col("se", [0.1, None, 0.1])),
                  {"effect": "y", "se": "se"})
    assert len(rows(gaps, "Studies")) == 2 and "1 study with a missing" in warnings_of(gaps)
    assert [s["study"] for s in rows(gaps, "Studies")] == ["Study 1", "Study 3"]
    assert "at least two studies" in run_err("meta_analysis", data(col("y", [0.2]), col("se", [0.1])),
                                             {"effect": "y", "se": "se"})
    assert "greater than zero" in run_err("meta_analysis", data(col("y", [0.2, 0.3]), col("se", [0.1, 0])),
                                          {"effect": "y", "se": "se"})
    assert "must be positive" in run_err("meta_analysis", data(col("y", [0.2, -0.3]), col("se", [0.1, 0.1])),
                                         {"effect": "y", "se": "se", "scale": "log"})
    ci = data(col("y", [1.2, 0.8]), col("lo", [0.9, 1.1]), col("hi", [1.6, 0.6]))
    assert "not below the upper" in run_err("meta_analysis", ci, {"effect": "y", "precision": "ci", "lower": "lo",
                                                                  "upper": "hi"})
    assert "choose a variable" in run_err("meta_analysis", d, {"effect": "y"}).lower()


# =================================================================== bundled samples and guides

@pytest.mark.parametrize("aid", MODERN)
def test_guide_sample_exists_and_summary_comes_first_in_guide(aid):
    from analysis_ui import help as H
    g = H.analysis_guide(aid)
    assert g and g["references"] and g["report"] and len(g["pitfalls"]) >= 4
    ids = {s["id"] for s in __import__("json").loads((SAMPLES / "index.json").read_text(encoding="utf-8"))}
    assert {"qpcr", "meta_analysis"} <= ids
    if g.get("sample"):
        assert (SAMPLES / f"{g['sample']}.csv").exists()
