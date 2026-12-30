"""SuperPlot, estimation plot, Venn, UpSet, dot-plot matrix and clustered heat
map: numeric checks of the data preparation (the numbers every engine draws)
plus edge-case rendering in the three engines."""
from __future__ import annotations

import importlib.util
import itertools
import json
import math
import warnings
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy import stats

from analysis_ui.core.errors import AnalysisError
from analysis_ui.graphs import GRAPHS, compute, render_graph
from analysis_ui.graphs.registry import build_payload

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("render_gallery", ROOT / "scripts" / "render_gallery.py")
gallery = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gallery)

NEW_TYPES = ["superplot", "estimation_plot", "venn", "upset", "dot_matrix"]
SUPER = {"dep": "Cell speed (µm/h)", "group": "Treatment", "replicate": "Replicate"}
SETS4 = ["Hypoxia up", "Drug up", "Knockout up", "Published signature"]
DOTS = {"x": "Cluster", "y": "Gene", "size": "Percent expressing", "color": "Mean expression (scaled)"}
PANEL = ["IL-6", "TNF-α", "CRP", "IL-10", "IFN-γ", "VEGF"]


@lru_cache(maxsize=None)
def sample(name: str) -> dict:
    return gallery.sample(name)


@lru_cache(maxsize=None)
def frame(name: str) -> pd.DataFrame:
    return pd.read_csv(ROOT / "backend" / "analysis_ui" / "sample_data" / f"{name}.csv")


def payload(gid, data, options) -> tuple[dict, dict]:
    return build_payload({"type": gid, "options": options}, data)


def table(columns: dict) -> dict:
    out = []
    for k, v in columns.items():
        numeric = all(isinstance(x, (int, float)) or x is None for x in v)
        out.append({"name": k, "type": "continuous" if numeric else "nominal", "values": list(v)})
    return {"columns": out}


def mpl_svg(gid, data, options) -> bytes:
    from analysis_ui.core.plotstyle import MPL_LOCK
    from analysis_ui.graphs import mpl
    p, _ = payload(gid, data, options)
    p.update(format="svg", dpi=100, editable_text=False)
    with MPL_LOCK, warnings.catch_warnings():
        warnings.simplefilter("error")
        return mpl.render(p)


def plotly_fig(gid, data, options) -> dict:
    from analysis_ui.graphs import plotly_engine as pe
    p, _ = payload(gid, data, options)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        fig = pe.figure(p)
    json.dumps(fig, allow_nan=False)
    return fig


def draw_everywhere(gid, data, options, ggplot: bool = True):
    """The graph must draw in all three engines (matplotlib and Plotly without warnings)."""
    options = {**options, "width": 3.6, "height": 3.0}
    svg = mpl_svg(gid, data, options)
    assert svg.lstrip().startswith(b"<?xml") and len(svg) > 1500
    fig = plotly_fig(gid, data, options)
    assert fig["data"] and fig["layout"]["width"] == round(3.6 * 96)
    if ggplot:
        img, _ = render_graph({"type": gid, "engine": "ggplot2", "options": options}, data, fmt="svg")
        assert img.rstrip().endswith(b"</svg>") and len(img) > 1500


# ---------------------------------------------------------------- registry
def test_new_types_are_registered_with_guides_and_gallery_cases():
    cases = {c[0] for c in gallery.CASES}
    for gid in NEW_TYPES + ["clustered_heatmap"]:
        assert gid in GRAPHS and gid in cases
        pub = GRAPHS[gid].public()
        assert pub["guide"]["summary"] and pub["guide"].get("references")
        assert (ROOT / "frontend" / "public" / "thumbs" / f"{gid}.png").exists()
    assert GRAPHS["clustered_heatmap"].render_type == "heatmap"          # an option preset, not a new renderer
    ids = {s["id"] for s in json.loads((ROOT / "backend" / "analysis_ui" / "sample_data" / "index.json").read_text(encoding="utf-8"))}
    assert {"superplot_cells", "gene_sets", "marker_genes"} <= ids


def test_every_engine_has_a_drawer_for_the_new_types():
    from analysis_ui.graphs import mpl, plotly_engine
    for gid in NEW_TYPES:
        assert gid in mpl.DRAWERS and gid in plotly_engine.DRAWERS
    r = (ROOT / "backend" / "analysis_ui" / "r" / "graphs" / "80_modern.R").read_text(encoding="utf-8")
    for gid in NEW_TYPES:
        assert f'register("{gid}"' in r


# =============================================================== superplot
def test_superplot_sample_has_the_documented_design():
    df = frame("superplot_cells")
    assert df["Treatment"].nunique() == 3 and df["Replicate"].nunique() == 3
    n = df.groupby(["Treatment", "Replicate"]).size()
    assert len(n) == 9 and n.min() >= 30 and n.max() <= 50
    rep = df.groupby("Replicate")["Cell speed (µm/h)"].mean()
    assert rep.max() - rep.min() > 5                                      # replicate-to-replicate shifts


def test_superplot_replicate_means_and_summary():
    df = frame("superplot_cells")
    p, meta = payload("superplot", sample("superplot_cells"), SUPER)
    means, summ = p["frames"]["means"], p["frames"]["summary"]
    ref = df.groupby(["Treatment", "Replicate"])["Cell speed (µm/h)"].agg(["mean", "size"])
    assert len(means) == 9
    for r in means.itertuples():
        assert r.value == pytest.approx(ref.loc[(str(r.group), str(r.replicate)), "mean"], rel=1e-12)
        assert r.n == ref.loc[(str(r.group), str(r.replicate)), "size"]
    for r in summ.itertuples():
        m = ref.loc[str(r.group), "mean"].to_numpy()
        assert r.n == 3                                                    # replicates, not cells
        assert r.center == pytest.approx(m.mean(), rel=1e-12)
        sem = m.std(ddof=1) / math.sqrt(3)
        assert (r.lo, r.hi) == pytest.approx((m.mean() - sem, m.mean() + sem), rel=1e-12)
    assert len(p["frames"]["main"]) == len(df)
    assert p["computed"]["replicates"] == ["Rep 1", "Rep 2", "Rep 3"]
    assert [g["name"] for g in meta["groups"]] == ["Rep 1", "Rep 2", "Rep 3"]          # colours = replicates
    note = " ".join(meta["warnings"])
    assert "n = 3 biological replicates" in note and "replicate means" in note
    assert p["computed"]["brackets"] == []


@pytest.mark.parametrize("error,fn", [
    ("sd", lambda m: m.std(ddof=1)),
    ("ci95", lambda m: m.std(ddof=1) / math.sqrt(len(m)) * stats.t.ppf(0.975, len(m) - 1)),
])
def test_superplot_error_bars_come_from_the_replicate_means(error, fn):
    df = frame("superplot_cells")
    p, _ = payload("superplot", sample("superplot_cells"), {**SUPER, "error": error})
    for r in p["frames"]["summary"].itertuples():
        m = df[df["Treatment"] == str(r.group)].groupby("Replicate")["Cell speed (µm/h)"].mean().to_numpy()
        assert r.hi - r.center == pytest.approx(fn(m), rel=1e-10)


def _rep_means(df):
    return {g: sub.groupby("Replicate")["Cell speed (µm/h)"].mean() for g, sub in df.groupby("Treatment", sort=False)}


def test_superplot_tests_use_replicate_means_not_cells():
    df = frame("superplot_cells")
    m = _rep_means(df)
    p, _ = payload("superplot", sample("superplot_cells"), {**SUPER, "stat_test": "welch", "stat_adjust": "none"})
    got = {(b["g1"], b["g2"]): b["p"] for b in p["computed"]["brackets"]}
    assert len(got) == 3
    for (a, b), pv in got.items():
        assert pv == pytest.approx(stats.ttest_ind(m[a], m[b], equal_var=False).pvalue, rel=1e-10)
        pooled = stats.ttest_ind(df.loc[df["Treatment"] == a, "Cell speed (µm/h)"],
                                 df.loc[df["Treatment"] == b, "Cell speed (µm/h)"], equal_var=False).pvalue
        assert pv > pooled * 100                                           # pooling cells would inflate significance
    # Holm correction over the three comparisons
    p, _ = payload("superplot", sample("superplot_cells"), {**SUPER, "stat_test": "welch"})
    from statsmodels.stats.multitest import multipletests
    raw = [got[(b["g1"], b["g2"])] for b in p["computed"]["brackets"]]
    assert [b["p"] for b in p["computed"]["brackets"]] == pytest.approx(list(multipletests(raw, method="holm")[1]))


def test_superplot_paired_test_when_replicates_are_connected():
    df = frame("superplot_cells")
    m = _rep_means(df)
    opts = {**SUPER, "stat_test": "auto", "stat_adjust": "none"}
    unpaired, _ = payload("superplot", sample("superplot_cells"), opts)
    paired, _ = payload("superplot", sample("superplot_cells"), {**opts, "connect": True})
    assert unpaired["computed"]["test"] == "welch" and paired["computed"]["test"] == "paired_t"
    assert paired["computed"]["connect"] is True
    for b in paired["computed"]["brackets"]:
        assert b["p"] == pytest.approx(stats.ttest_rel(m[b["g1"]], m[b["g2"]]).pvalue, rel=1e-10)
    for b in unpaired["computed"]["brackets"]:
        assert b["p"] == pytest.approx(stats.ttest_ind(m[b["g1"]], m[b["g2"]], equal_var=False).pvalue, rel=1e-10)
    # the day-to-day shifts cancel in the paired analysis
    for bp, bu in zip(paired["computed"]["brackets"], unpaired["computed"]["brackets"]):
        assert (bp["g1"], bp["g2"]) == (bu["g1"], bu["g2"]) and bp["p"] < bu["p"]


def test_superplot_anova_family_tests_on_replicate_means():
    df = frame("superplot_cells")
    m = _rep_means(df)
    names = list(m)
    p, _ = payload("superplot", sample("superplot_cells"), {**SUPER, "stat_test": "tukey"})
    ref = stats.tukey_hsd(*[m[g] for g in names]).pvalue
    for b in p["computed"]["brackets"]:
        assert b["p"] == pytest.approx(ref[names.index(b["g1"]), names.index(b["g2"])], rel=1e-9)
    p, _ = payload("superplot", sample("superplot_cells"), {**SUPER, "stat_test": "dunnett", "stat_control": "Control"})
    ref = stats.dunnett(m["Drug A"], m["Drug B"], control=m["Control"]).pvalue
    assert [b["g2"] for b in p["computed"]["brackets"]] == ["Drug A", "Drug B"]
    assert [b["p"] for b in p["computed"]["brackets"]] == pytest.approx(list(ref), abs=2e-3)   # dunnett integrates numerically


def test_superplot_median_of_replicates_and_edge_cases():
    df = frame("superplot_cells")
    p, _ = payload("superplot", sample("superplot_cells"), {**SUPER, "replicate_stat": "median"})
    ref = df.groupby(["Treatment", "Replicate"])["Cell speed (µm/h)"].median()
    for r in p["frames"]["means"].itertuples():
        assert r.value == pytest.approx(ref.loc[(str(r.group), str(r.replicate))])
    # one replicate only: a mean but no error bar, and a paired test is refused politely
    one = table({"y": [1.0, 2.0, 3.0, 4.0, 5.0, 7.0], "g": ["A"] * 3 + ["B"] * 3, "r": ["x"] * 6})
    p, meta = payload("superplot", one, {"dep": "y", "group": "g", "replicate": "r", "stat_test": "paired_t"})
    assert p["frames"]["summary"]["n"].tolist() == [1, 1] and p["frames"]["summary"]["lo"].isna().all()
    assert p["computed"]["brackets"][0]["p"] is None
    assert any("same replicates" in w for w in meta["warnings"])
    draw_everywhere("superplot", one, {"dep": "y", "group": "g", "replicate": "r", "stat_test": "welch"})
    # unbalanced: a replicate that is missing in one condition
    df2 = df[~((df["Treatment"] == "Drug B") & (df["Replicate"] == "Rep 3"))]
    data = table({c: df2[c].tolist() for c in df2.columns})
    p, _ = payload("superplot", data, {**SUPER, "connect": True, "stat_test": "auto"})
    assert p["frames"]["summary"]["n"].tolist() == [3, 3, 2]
    b = {(x["g1"], x["g2"]): x["p"] for x in p["computed"]["brackets"]}
    m = _rep_means(df2)
    both = m["Control"].index.intersection(m["Drug B"].index)
    raw = stats.ttest_rel(m["Control"][both], m["Drug B"][both]).pvalue
    assert b[("Control", "Drug B")] >= raw                                 # complete pairs only (then Holm)
    with pytest.raises(AnalysisError):
        payload("superplot", sample("superplot_cells"), {"dep": "Cell speed (µm/h)", "group": "Treatment"})


@pytest.mark.parametrize("extra", [{}, {"connect": True, "mean_shape": "auto", "flip": True, "stat_test": "auto"},
                                   {"y_scale": "log10", "point_layout": "jitter", "stat_test": "tukey", "theme": "dark"},
                                   {"show_points": False, "show_summary": False, "legend_position": "bottom"}])
def test_superplot_draws_in_all_engines(extra):
    draw_everywhere("superplot", sample("superplot_cells"), {**SUPER, **extra})


# ========================================================= estimation plot
RNG = np.random.default_rng(42)
A = RNG.normal(10, 2, 14)
B = RNG.normal(12.5, 3, 11)
PA = RNG.normal(50, 8, 16)
PB = PA + RNG.normal(3, 4, 16)


def _scipy_ci(a, b, effect, paired, level=0.95, n=20000):
    def stat(x, y, axis=-1):
        return compute.effect_statistic(x, y, effect, paired, axis=axis)
    res = stats.bootstrap((a, b), stat, n_resamples=n, confidence_level=level, method="BCa", paired=paired,
                          vectorized=True, random_state=np.random.default_rng(99))
    return res.confidence_interval.low, res.confidence_interval.high


@pytest.mark.parametrize("effect", ["mean_diff", "median_diff", "hedges_g"])
@pytest.mark.parametrize("paired", [False, True])
def test_bootstrap_bca_interval_agrees_with_scipy(effect, paired):
    a, b = (PA, PB) if paired else (A, B)
    res = compute.bootstrap_effect(a, b, effect, paired, 0.95, 20000, seed=1)
    lo, hi = _scipy_ci(a, b, effect, paired)
    assert res["method"] == "bca" and res["n_boot"] == 20000
    width = hi - lo
    # two independent Monte-Carlo runs of the same estimator; medians have a lumpier bootstrap distribution
    tol = (0.12 if effect == "median_diff" else 0.04) * width
    assert abs(res["lo"] - lo) < tol and abs(res["hi"] - hi) < tol
    assert res["lo"] < res["effect"] < res["hi"]


def test_effect_sizes_match_their_definitions():
    assert compute.effect_statistic(A, B, "mean_diff") == pytest.approx(B.mean() - A.mean())
    assert compute.effect_statistic(A, B, "median_diff") == pytest.approx(np.median(B) - np.median(A))
    assert compute.effect_statistic(PA, PB, "median_diff", paired=True) == pytest.approx(np.median(PB - PA))
    na, nb = len(A), len(B)
    sp = math.sqrt(((na - 1) * A.var(ddof=1) + (nb - 1) * B.var(ddof=1)) / (na + nb - 2))
    j = math.gamma((na + nb - 2) / 2) / (math.sqrt((na + nb - 2) / 2) * math.gamma((na + nb - 3) / 2))
    assert compute.effect_statistic(A, B, "hedges_g") == pytest.approx((B.mean() - A.mean()) / sp * j)
    assert j == pytest.approx(1 - 3 / (4 * (na + nb) - 9), abs=2e-4)       # the usual approximation
    sav = math.sqrt((PA.var(ddof=1) + PB.var(ddof=1)) / 2)
    assert compute.effect_statistic(PA, PB, "hedges_g", paired=True) == pytest.approx(
        (PB.mean() - PA.mean()) / sav * compute._hedges_correction(2 * len(PA) - 2))


def test_bootstrap_is_deterministic_for_a_seed():
    r1 = compute.bootstrap_effect(A, B, "mean_diff", False, 0.95, 5000, seed=7)
    r2 = compute.bootstrap_effect(A, B, "mean_diff", False, 0.95, 5000, seed=7)
    r3 = compute.bootstrap_effect(A, B, "mean_diff", False, 0.95, 5000, seed=8)
    assert (r1["lo"], r1["hi"]) == (r2["lo"], r2["hi"]) and np.array_equal(r1["dist"], r2["dist"])
    assert (r1["lo"], r1["hi"]) != (r3["lo"], r3["hi"])
    assert abs(r1["lo"] - r3["lo"]) < 0.1 * (r1["hi"] - r1["lo"])          # ... but only by Monte-Carlo noise
    wide = compute.bootstrap_effect(A, B, "mean_diff", False, 0.99, 5000, seed=7)
    assert wide["lo"] < r1["lo"] and wide["hi"] > r1["hi"]
    # the interval matches a Welch t interval roughly (same question, different method)
    t = stats.ttest_ind(B, A, equal_var=False).confidence_interval(0.95)
    assert abs(r1["lo"] - t.low) < 0.5 and abs(r1["hi"] - t.high) < 0.5


def test_estimation_prep_matches_the_bootstrap_and_is_reproducible():
    data = sample("treatment_groups")
    opts = {"layout": "wide", "columns": ["Control", "Drug A", "Drug B", "Drug C"]}
    p1, meta = payload("estimation_plot", data, opts)
    p2, _ = payload("estimation_plot", data, opts)
    c = p1["computed"]
    assert c["comparisons"] == p2["computed"]["comparisons"]               # same seed, same numbers
    assert p1["frames"]["dist"].equals(p2["frames"]["dist"])
    assert c["layout"] == "stacked" and c["control"] == "Control" and c["resamples"] == 5000 and c["seed"] == 12345
    df = frame("treatment_groups")
    for i, (row, comp) in enumerate(zip(p1["frames"]["effects"].itertuples(), c["comparisons"])):
        ref = compute.bootstrap_effect(df["Control"].dropna(), df[comp["group"]].dropna(), "mean_diff", False, 0.95,
                                       5000, 12345 + i)
        assert comp["effect"] == pytest.approx(df[comp["group"]].mean() - df["Control"].mean())
        assert (comp["lo"], comp["hi"]) == (ref["lo"], ref["hi"])
        assert (row.effect, row.lo, row.hi) == (comp["effect"], comp["lo"], comp["hi"])     # frame = computed
        lo, hi = _scipy_ci(df["Control"].dropna().to_numpy(), df[comp["group"]].dropna().to_numpy(), "mean_diff",
                           False, n=10000)
        assert abs(comp["lo"] - lo) < 0.06 * (hi - lo) and abs(comp["hi"] - hi) < 0.06 * (hi - lo)
    assert any("5000 bootstrap resamples" in w and "BCa" in w for w in meta["warnings"])
    other, _ = payload("estimation_plot", data, {**opts, "seed": 1})
    assert other["computed"]["comparisons"][0]["lo"] != c["comparisons"][0]["lo"]
    d = p1["frames"]["dist"]
    assert set(d["group"].astype(str)) == {"Drug A", "Drug B", "Drug C"} and d["d"].max() == pytest.approx(1.0)
    summ = p1["frames"]["summary"].set_index("group")
    assert summ.loc["Control", "center"] == pytest.approx(df["Control"].mean())
    assert summ.loc["Control", "hi"] - summ.loc["Control", "center"] == pytest.approx(df["Control"].std(ddof=1))


def test_estimation_control_layout_and_paired():
    data = sample("treatment_groups")
    p, _ = payload("estimation_plot", data, {"layout": "wide", "columns": ["Control", "Drug A", "Drug B"],
                                             "control": "Drug B", "effect": "median_diff"})
    df = frame("treatment_groups")
    assert p["computed"]["groups"] == ["Drug B", "Control", "Drug A"]       # the control is drawn first
    assert p["computed"]["comparisons"][0]["effect"] == pytest.approx(df["Control"].median() - df["Drug B"].median())
    assert p["computed"]["effect_label"] == "Median difference"
    assert p["frames"]["summary"].set_index("group").loc["Control", "lo"] == pytest.approx(df["Control"].quantile(0.25))
    two, meta = payload("estimation_plot", data, {"layout": "wide", "columns": ["Control", "Drug B"], "effect": "hedges_g"})
    c = two["computed"]
    assert c["layout"] == "floating" and c["ref"] == pytest.approx(df["Control"].mean())
    g = c["comparisons"][0]["effect"]
    assert c["ref"] + c["scale"] * g == pytest.approx(df["Drug B"].mean())     # the effect dot is level with the test mean
    three, meta = payload("estimation_plot", data, {"layout": "wide", "columns": ["Control", "Drug A", "Drug B"],
                                                    "est_layout": "floating"})
    assert three["computed"]["layout"] == "stacked" and any("two groups" in w for w in meta["warnings"])
    bp = frame("paired_bp")
    pp, _ = payload("estimation_plot", sample("paired_bp"), {"layout": "wide", "columns": ["Before", "After"], "paired": True})
    c = pp["computed"]
    assert c["paired"] and c["effect_label"] == "Paired mean difference" and "subject" in pp["frames"]["main"]
    assert c["comparisons"][0]["effect"] == pytest.approx((bp["After"] - bp["Before"]).mean())
    ref = compute.bootstrap_effect(bp["Before"], bp["After"], "mean_diff", True, 0.95, 5000, 12345)
    assert (c["comparisons"][0]["lo"], c["comparisons"][0]["hi"]) == (ref["lo"], ref["hi"])
    t = stats.ttest_rel(bp["After"], bp["Before"]).confidence_interval(0.95)
    assert abs(ref["lo"] - t.low) < 0.25 * (t.high - t.low) and abs(ref["hi"] - t.high) < 0.25 * (t.high - t.low)
    unp, _ = payload("estimation_plot", sample("paired_bp"), {"layout": "wide", "columns": ["Before", "After"]})
    u = unp["computed"]["comparisons"][0]
    assert u["hi"] - u["lo"] > 1.5 * (ref["hi"] - ref["lo"])                # pairing removes between-subject scatter


def test_estimation_edge_cases():
    tiny = table({"A": [1.0, 2.0, 3.0, None], "B": [4.0, None, None, None]})
    p, meta = payload("estimation_plot", tiny, {"layout": "wide", "columns": ["A", "B"]})
    c = p["computed"]["comparisons"][0]
    assert c["effect"] == pytest.approx(2.0) and c["lo"] is None and any("no confidence interval" in w for w in meta["warnings"])
    assert math.isnan(p["frames"]["effects"]["lo"][0]) and len(p["frames"]["dist"]) == 0
    draw_everywhere("estimation_plot", tiny, {"layout": "wide", "columns": ["A", "B"]})
    flat = table({"A": [3.0] * 5, "B": [3.0] * 5, "C": [5.0] * 5})
    draw_everywhere("estimation_plot", flat, {"layout": "wide", "columns": ["A", "B", "C"]}, ggplot=False)
    draw_everywhere("estimation_plot", flat, {"layout": "wide", "columns": ["A", "B"], "effect": "hedges_g"}, ggplot=False)
    with pytest.raises(AnalysisError):
        payload("estimation_plot", tiny, {"layout": "wide", "columns": ["A"]})
    big = table({"A": list(np.random.default_rng(0).normal(0, 1, 3000)), "B": list(np.random.default_rng(1).normal(0.1, 1, 3000))})
    p, _ = payload("estimation_plot", big, {"layout": "wide", "columns": ["A", "B"], "resamples": 20000})
    assert p["computed"]["comparisons"][0]["n_boot"] == 20000


@pytest.mark.parametrize("opts", [
    {"layout": "wide", "columns": ["Control", "Drug A", "Drug B", "Drug C"], "theme": "dark", "legend_position": "right"},
    {"layout": "wide", "columns": ["Control", "Drug B"], "effect": "hedges_g", "ci": 90},
    {"layout": "wide", "columns": ["Control", "Drug B"], "est_layout": "stacked", "effect": "median_diff"},
    {"layout": "long", "dep": "Response", "group": "Treatment", "violin_width": 0, "show_summary": False},
])
def test_estimation_draws_in_all_engines(opts):
    name = "two_way" if opts["layout"] == "long" else "treatment_groups"
    draw_everywhere("estimation_plot", sample(name), opts)


def test_estimation_paired_draws_and_engines_show_the_prepared_numbers():
    opts = {"layout": "wide", "columns": ["Before", "After"], "paired": True}
    draw_everywhere("estimation_plot", sample("paired_bp"), opts)
    p, _ = payload("estimation_plot", sample("paired_bp"), opts)
    comp = p["computed"]["comparisons"][0]
    fig = plotly_fig("estimation_plot", sample("paired_bp"), {**opts, "width": 4, "height": 3})
    from analysis_ui.graphs.plotly_engine.base import fmt
    hover = " ".join(str(t) for tr in fig["data"] for t in (tr.get("hovertext") or []))
    assert fmt(comp["effect"]) in hover and fmt(comp["lo"]) in hover and fmt(comp["hi"]) in hover
    # floating axis: the dot sits at ref + scale × effect on the data axis
    ys = [tr["y"][0] for tr in fig["data"] if tr.get("hovertext") and "bootstrap" in str(tr["hovertext"][0])]
    assert ys == pytest.approx([p["computed"]["ref"] + p["computed"]["scale"] * comp["effect"]])


# ============================================================ venn / upset
def _sets(names):
    df = frame("gene_sets")
    return {n: {str(v).strip() for v in df[n].dropna() if str(v).strip()} for n in names}


def _exclusive(sets: dict, inside: list[str]) -> set:
    core = set.intersection(*[sets[n] for n in inside])
    for n in sets:
        if n not in inside:
            core = core - sets[n]
    return core


@pytest.mark.parametrize("k", [2, 3])
def test_venn_region_counts_match_python_sets(k):
    names = SETS4[:k]
    sets = _sets(names)
    p, _ = payload("venn", sample("gene_sets"), {"sets": names, "show_percent": True})
    c = p["computed"]
    union = set().union(*sets.values())
    assert c["total"] == len(union)
    assert [s["size"] for s in c["sets"]] == [len(sets[n]) for n in names]
    got = {frozenset(r["sets"]): r["count"] for r in c["regions"]}
    for r in range(1, k + 1):
        for combo in itertools.combinations(names, r):
            assert got.get(frozenset(combo), 0) == len(_exclusive(sets, list(combo))), combo
    assert sum(got.values()) == len(union)
    reg = p["frames"]["regions"]
    assert len(reg) == 2 ** k - 1 and reg["count"].sum() == len(union)
    assert reg["pct"].sum() == pytest.approx(100.0)
    for r in reg.itertuples():                       # every label sits inside exactly the circles of its region
        inside = {s["name"] for s in c["sets"] if math.hypot(r.x - s["cx"], r.y - s["cy"]) < s["r"]}
        assert inside == set(r.key.split("&")), r.key
        assert r.text == f"{r.count}\n({r.pct:.1f}%)"
    circ = p["frames"]["circles"]
    for s in c["sets"]:
        pts = circ[circ["set"].astype(str) == s["name"]]
        assert np.allclose(np.hypot(pts["x"] - s["cx"], pts["y"] - s["cy"]), s["r"])
        assert pts["x"].min() >= c["xlim"][0] and pts["x"].max() <= c["xlim"][1]
        assert pts["y"].min() >= c["ylim"][0] and pts["y"].max() <= c["ylim"][1]


def test_venn_two_sets_are_area_proportional():
    names = SETS4[:2]
    sets = _sets(names)
    p, _ = payload("venn", sample("gene_sets"), {"sets": names})
    c = p["computed"]
    assert c["proportional"] is True
    a, b = c["sets"]
    n1, n2, n12 = len(sets[names[0]]), len(sets[names[1]]), len(sets[names[0]] & sets[names[1]])
    assert (b["r"] / a["r"]) ** 2 == pytest.approx(n2 / n1)
    lens = compute._lens_area(a["r"], b["r"], b["cx"] - a["cx"])
    assert lens / (math.pi * a["r"] ** 2) == pytest.approx(n12 / n1, rel=1e-6)
    fixed, _ = payload("venn", sample("gene_sets"), {"sets": names, "proportional": False})
    assert fixed["computed"]["proportional"] is False and [s["r"] for s in fixed["computed"]["sets"]] == [1.0, 1.0]
    three, _ = payload("venn", sample("gene_sets"), {"sets": SETS4[:3]})
    assert three["computed"]["proportional"] is False and {s["r"] for s in three["computed"]["sets"]} == {1.0}


def test_venn_geometry_special_cases():
    assert compute._lens_area(1, 1, 0) == pytest.approx(math.pi) and compute._lens_area(1, 1, 2) == 0
    assert compute._lens_area(1, 1, 1) == pytest.approx(2 * math.pi / 3 - math.sqrt(3) / 2)
    r1, r2, d = compute.venn2_geometry(10, 10, 0)
    assert d > r1 + r2                                                      # disjoint: apart
    r1, r2, d = compute.venn2_geometry(100, 25, 25)
    assert d + r2 < r1                                                      # subset: inside
    cases = {
        "disjoint": {"A": ["a", "b", "c"], "B": ["x", "y", None]},
        "subset": {"A": ["a", "b", "c", "d"], "B": ["a", "b", None, None]},
        "identical": {"A": ["a", "b"], "B": ["b", "a"]},
        "one_empty": {"A": ["a", "b"], "B": [None, None]},
        "numbers_and_repeats": {"A": [1, 2, 2, 3], "B": [3, 4, 4, None], "C": [1, 3, 5, 5]},
    }
    for name, cols in cases.items():
        data = table(cols)
        p, _ = payload("venn", data, {"sets": list(cols)})
        sets = {k: {str(int(v)) if isinstance(v, (int, float)) else str(v) for v in vals if v is not None}
                for k, vals in cols.items()}
        assert p["computed"]["total"] == len(set().union(*sets.values())), name
        assert sum(r["count"] for r in p["computed"]["regions"]) == p["computed"]["total"], name
        draw_everywhere("venn", data, {"sets": list(cols)}, ggplot=name in ("subset", "numbers_and_repeats"))
    with pytest.raises(AnalysisError):
        payload("venn", sample("gene_sets"), {"sets": SETS4})               # four sets: use an UpSet plot
    with pytest.raises(AnalysisError):
        payload("venn", sample("gene_sets"), {"sets": SETS4[:1]})
    with pytest.raises(AnalysisError):
        payload("venn", table({"A": [None, None], "B": [None, None]}), {"sets": ["A", "B"]})


def test_upset_intersections_match_python_sets():
    sets = _sets(SETS4)
    p, meta = payload("upset", sample("gene_sets"), {"sets": SETS4})
    c = p["computed"]
    union = set().union(*sets.values())
    assert c["total"] == len(union) and c["set_sizes"] == {n: len(s) for n, s in sets.items()}
    assert c["sets"] == sorted(SETS4, key=lambda n: -len(sets[n]))           # largest set on top
    expected = {}
    for r in range(1, 5):
        for combo in itertools.combinations(SETS4, r):
            n = len(_exclusive(sets, list(combo)))
            if n:
                expected[frozenset(combo)] = n
    got = {frozenset(i["sets"]): i["count"] for i in c["intersections"]}
    assert got == expected and c["n_total"] == c["n_shown"] == len(expected) and not meta["warnings"]
    assert sum(got.values()) == len(union)                                   # exclusive regions partition the union
    inter, mat = p["frames"]["intersections"], p["frames"]["matrix"]
    assert inter["count"].tolist() == sorted(inter["count"], reverse=True)
    assert inter["text"].tolist() == [str(v) for v in inter["count"]]
    assert len(mat) == len(inter) * 4
    for row, item in zip(inter.itertuples(), c["intersections"]):
        members = set(mat[(mat["id"] == row.id) & (mat["member"] == 1)]["set"].astype(str))
        assert members == set(item["sets"]) and row.degree == len(members) and row.count == item["count"]
        assert row.label == " ∩ ".join(item["sets"])
    assert p["frames"]["sets"]["size"].tolist() == [len(sets[n]) for n in c["sets"]]


def test_upset_sorting_and_limits():
    data = sample("gene_sets")
    p, _ = payload("upset", data, {"sets": SETS4, "sort_by": "degree"})
    inter = p["frames"]["intersections"]
    assert inter["degree"].tolist() == sorted(inter["degree"])
    for _, sub in inter.groupby("degree"):
        assert sub["count"].tolist() == sorted(sub["count"], reverse=True)
    p, meta = payload("upset", data, {"sets": SETS4, "max_intersections": 4})
    assert len(p["frames"]["intersections"]) == 4 and any("4 of 11" in w for w in meta["warnings"])
    p, _ = payload("upset", data, {"sets": SETS4, "min_size": 12})
    assert p["frames"]["intersections"]["count"].min() >= 12
    p, _ = payload("upset", data, {"sets": SETS4, "sort_sets": "data", "show_counts": False})
    assert p["computed"]["sets"] == SETS4 and set(p["frames"]["intersections"]["text"]) == {""}
    with pytest.raises(AnalysisError):
        payload("upset", data, {"sets": SETS4, "min_size": 10 ** 6})
    rng = np.random.default_rng(5)
    eight = table({f"S{i}": [f"g{v}" for v in rng.choice(300, 60, replace=False)] for i in range(8)})
    p, _ = payload("upset", eight, {"sets": [f"S{i}" for i in range(8)]})
    assert len(p["frames"]["sets"]) == 8 and len(p["frames"]["intersections"]) == 30      # the default cut-off
    draw_everywhere("upset", eight, {"sets": [f"S{i}" for i in range(8)]})
    with pytest.raises(AnalysisError):
        payload("upset", table({f"S{i}": ["a"] for i in range(9)}), {"sets": [f"S{i}" for i in range(9)]})


@pytest.mark.parametrize("gid,opts", [
    ("venn", {"sets": SETS4[:3], "theme": "dark", "outline": "black", "show_counts": False, "show_percent": True}),
    ("venn", {"sets": SETS4[:2], "set_labels": "none", "fill_alpha": 0, "title": "Overlap"}),
    ("upset", {"sets": SETS4, "show_set_sizes": False, "theme": "dark", "title": "Overlap", "caption": "note"}),
    ("upset", {"sets": SETS4[:2], "sort_by": "degree"}),
])
def test_set_graphs_draw_in_all_engines(gid, opts):
    draw_everywhere(gid, sample("gene_sets"), opts)


# ============================================================== dot matrix
def test_dot_matrix_frames():
    df = frame("marker_genes")
    p, meta = payload("dot_matrix", sample("marker_genes"), DOTS)
    main, c = p["frames"]["main"], p["computed"]
    assert len(main) == len(df) == 72 and not meta["warnings"]
    assert c["x_levels"] == list(dict.fromkeys(df["Cluster"])) and c["y_levels"] == list(dict.fromkeys(df["Gene"]))
    assert c["has_size"] and c["has_color"]
    assert (c["size_label"], c["color_label"]) == ("Percent expressing", "Mean expression (scaled)")
    assert (c["vmin"], c["vmax"]) == (df["Mean expression (scaled)"].min(), df["Mean expression (scaled)"].max())
    merged = main.assign(x=main["x"].astype(str), y=main["y"].astype(str)).merge(
        df, left_on=["x", "y"], right_on=["Cluster", "Gene"])
    assert len(merged) == 72
    assert np.allclose(merged["size"], merged["Percent expressing"])
    assert np.allclose(merged["color"], merged["Mean expression (scaled)"])
    # dot area grows with the value: diameter = min + (max − min) √(v / vmax)
    vmax = df["Percent expressing"].max()
    assert np.allclose(merged["d"], 1.5 + (14 - 1.5) * np.sqrt(merged["Percent expressing"] / vmax))
    key = p["frames"]["size_key"]
    assert key["value"].tolist() == [25.0, 50.0, 75.0] and key["label"].tolist() == ["25", "50", "75"]
    assert np.allclose(key["d"], 1.5 + 12.5 * np.sqrt(key["value"] / vmax))


def test_dot_matrix_options_and_edge_cases():
    data = sample("marker_genes")
    p, _ = payload("dot_matrix", data, {**DOTS, "center_zero": True, "size_max": 20, "size_min": 0})
    c = p["computed"]
    assert c["vmin"] == -c["vmax"] and p["frames"]["main"]["d"].max() == pytest.approx(20)
    p, _ = payload("dot_matrix", data, {**DOTS, "color_min": -1, "color_max": 1})
    assert (p["computed"]["vmin"], p["computed"]["vmax"]) == (-1, 1)
    only_size, _ = payload("dot_matrix", data, {"x": "Cluster", "y": "Gene", "size": "Percent expressing"})
    assert only_size["computed"]["has_size"] and not only_size["computed"]["has_color"]
    only_color, _ = payload("dot_matrix", data, {"x": "Cluster", "y": "Gene", "color": "Mean expression (scaled)"})
    assert len(only_color["frames"]["size_key"]) == 0 and only_color["frames"]["main"]["d"].nunique() == 1
    with pytest.raises(AnalysisError):
        payload("dot_matrix", data, {"x": "Cluster", "y": "Gene"})
    dup = table({"x": ["a", "a", "b", "b"], "y": ["r", "r", "r", "s"], "v": [1.0, 3.0, 5.0, None], "w": [-2.0, 0.0, 1.0, 4.0]})
    p, meta = payload("dot_matrix", dup, {"x": "x", "y": "y", "size": "v", "color": "w"})
    m = p["frames"]["main"]
    assert len(m) == 3 and any("averaged" in w for w in meta["warnings"])
    first = m[(m["x"] == "a") & (m["y"] == "r")].iloc[0]
    assert (first["size"], first["color"]) == (2.0, -1.0)
    assert math.isnan(m[(m["x"] == "b") & (m["y"] == "s")].iloc[0]["d"])     # no size value: no dot
    for opts in ({"x": "x", "y": "y", "size": "v", "color": "w"}, {"x": "x", "y": "y", "size": "w"}):
        draw_everywhere("dot_matrix", dup, opts)
    for opts in ({"x": "Cluster", "y": "Gene", "size": "Percent expressing"},
                 {"x": "Gene", "y": "Cluster", "color": "Mean expression (scaled)", "theme": "dark"},
                 {**DOTS, "dot_outline": True, "show_colorbar": False, "show_size_legend": False, "colormap": "rdbu"}):
        draw_everywhere("dot_matrix", data, opts)


def test_bubble_cannot_replace_the_dot_matrix():
    """Why ``dot_matrix`` is its own type: the bubble chart needs numeric axes."""
    names = {o["name"]: o for o in GRAPHS["bubble"].options}
    assert names["x"]["permitted"] == ["continuous"] and "color" not in names


# ====================================================== clustered heat map
def test_clustered_heatmap_trees_and_annotation():
    from scipy.cluster.hierarchy import leaves_list, linkage
    df = frame("biomarker_panel")
    opts = {"columns": PANEL, "row_annotation": "Subtype"}
    p, meta = payload("clustered_heatmap", sample("biomarker_panel"), opts)
    c, fr = p["computed"], p["frames"]
    z = (df[PANEL] - df[PANEL].mean()) / df[PANEL].std(ddof=1)               # the preset standardizes columns
    order = list(leaves_list(linkage(z.to_numpy(), method="average", optimal_ordering=True)))
    assert c["rows"] == [str(i + 1) for i in order]
    col_order = list(leaves_list(linkage(z.to_numpy().T, method="average", optimal_ordering=True)))
    assert c["cols"] == [PANEL[i] for i in col_order]
    assert np.allclose(np.array(c["values"], dtype=float), z.to_numpy()[np.ix_(order, col_order)])
    for name, n in (("row_tree", len(df)), ("col_tree", len(PANEL))):
        t = fr[name]
        assert len(t) == 3 * (n - 1)                                         # every merge is drawn as a "U"
        assert t[["h0", "h1"]].to_numpy().min() == 0 and t[["h0", "h1"]].to_numpy().max() == pytest.approx(1.0)
        pos = t[["pos0", "pos1"]].to_numpy()
        assert pos.min() == 0 and pos.max() == n - 1
        leaves = sorted(set(t.loc[t["h0"] == 0, "pos0"]) | set(t.loc[t["h1"] == 0, "pos1"]))
        assert leaves == list(range(n))                                      # one leaf under every row / column
    ann = fr["annotation"]
    assert ann["row"].astype(str).tolist() == c["rows"]
    assert ann["category"].astype(str).tolist() == [df["Subtype"].iloc[i] for i in order]    # follows the clustering
    assert c["annotation_levels"] == ["Type I", "Type II", "Type III"] and c["annotation_label"] == "Subtype"
    assert [g["name"] for g in meta["groups"]] == ["Type I", "Type II", "Type III"]
    plain, _ = payload("heatmap", sample("biomarker_panel"), {"columns": PANEL, "cluster_rows": True})
    assert set(plain["frames"]) == {"cells"}                                 # dendrograms are opt-in on the plain type
    ward, _ = payload("heatmap", sample("biomarker_panel"), {"columns": PANEL, "cluster_rows": True, "linkage": "ward",
                                                             "distance": "correlation", "show_dendrogram": True})
    assert "row_tree" in ward["frames"] and "col_tree" not in ward["frames"]
    assert ward["computed"]["rows"] != plain["computed"]["rows"]


def test_cluster_tree_of_a_known_matrix():
    m = np.array([[0.0, 0.0], [0.1, 0.0], [5.0, 5.0], [5.0, 5.2], [20.0, 20.0]])
    order, segs = compute.cluster_tree(m, "average", "euclidean")
    assert sorted(order) == [0, 1, 2, 3, 4] and len(segs) == 12
    where = {row: i for i, row in enumerate(order)}
    assert abs(where[0] - where[1]) == 1 and abs(where[2] - where[3]) == 1    # the close pairs are neighbours
    tops = sorted({s[1] for s in segs if s[1] == s[3]})                       # heights of the four merges
    assert len(tops) == 4
    mid = np.mean([np.hypot(5, 5), np.hypot(5, 5.2), np.hypot(4.9, 5), np.hypot(4.9, 5.2)])   # average linkage
    assert tops[2] / tops[0] == pytest.approx(mid / 0.1)
    assert tops[-1] == pytest.approx(1.0) and tops[0] / tops[1] == pytest.approx(0.5)
    assert compute.cluster_tree(m[:1], "average", "euclidean") == ([0], [])
    order, segs = compute.cluster_tree(np.array([[1.0, np.nan], [np.nan, np.nan], [3.0, 4.0]]), "complete", "correlation")
    assert sorted(order) == [0, 1, 2] and len(segs) == 6


@pytest.mark.parametrize("opts", [
    {"row_annotation": "Subtype"},
    {"cluster_cols": False, "square": True, "theme": "dark", "title": "Clustered"},
    {"cluster_rows": False, "show_colorbar": False, "dendrogram_size": 1.0, "linkage": "ward"},
    {"row_annotation": "Subtype", "show_dendrogram": False, "cell_border": "none", "label": "Subtype"},
])
def test_clustered_heatmap_draws_in_all_engines(opts):
    draw_everywhere("clustered_heatmap", sample("biomarker_panel"), {"columns": PANEL, **opts})


def test_clustered_heatmap_plotly_keeps_cells_and_margins_inside_the_panel():
    fig = plotly_fig("clustered_heatmap", sample("biomarker_panel"),
                     {"columns": PANEL, "row_annotation": "Subtype", "width": 5, "height": 4})
    lay = fig["layout"]
    x0, x1 = lay["xaxis"]["range"]
    y0, y1 = lay["yaxis"]["range"]
    assert x0 == -0.5 and x1 > len(PANEL) - 0.5 and y0 == 90 - 0.5 and y1 < -0.5      # room for strip and trees
    lines = [t for t in fig["data"] if t.get("mode") == "lines" and not t.get("fill")]
    xs = [v for t in lines for v in t["x"] if v is not None]
    ys = [v for t in lines for v in t["y"] if v is not None]
    assert min(xs) >= x0 and max(xs) <= x1 and min(ys) >= y1 and max(ys) <= y0
    assert sum(1 for t in fig["data"] if t.get("fill") == "toself") == 3                # one strip trace per subtype
    assert lay["legend"]["title"]["text"] == "Subtype"


# ------------------------------------------------------------------ layout
@pytest.mark.parametrize("extra", [{}, {"title": "A title", "caption": "Caption text", "width": 4.5, "height": 3.5},
                                   {"width": 3, "height": 2.6}, {"width": 9, "height": 3}])
def test_matplotlib_keeps_everything_inside_the_canvas(extra):
    """Titles, tick labels, legends, colour bars, dendrograms and the floating
    effect axis of every new gallery case lie inside the figure."""
    from matplotlib import rc_context

    from analysis_ui.core.plotstyle import MPL_LOCK
    from analysis_ui.graphs import mpl
    from analysis_ui.graphs.mpl.base import Plot, build_rc
    for case in gallery.CASES:
        if case[0] not in NEW_TYPES + ["clustered_heatmap"]:
            continue
        p, _ = payload(case[0], sample(case[1]), {**case[2], **extra})
        p.update(format="svg", dpi=100, editable_text=False)
        o = p["options"]
        with MPL_LOCK, rc_context(rc=build_rc(o["_fonts"], o["_theme"], False)):
            plot = Plot(p).begin()
            mpl.DRAWERS[p["type"]](plot)
            plot.finish()
            r, fig = plot.renderer, plot.fig.bbox
            boxes = [ax.get_tightbbox(r) for ax in plot.axes] + [t.get_window_extent(r) for t in plot._texts.values()]
            if plot.legend is not None:
                boxes.append(plot.legend.get_window_extent(r))
            for b in boxes:
                if b is not None:
                    assert b.x0 >= fig.x0 - 1.5 and b.y0 >= fig.y0 - 1.5 and b.x1 <= fig.x1 + 1.5 and b.y1 <= fig.y1 + 1.5, \
                        (case[0], extra, b)


def test_plotly_panels_of_multi_panel_graphs_do_not_overlap():
    for gid, name, opts in (("upset", "gene_sets", {"sets": SETS4}),
                            ("estimation_plot", "treatment_groups", {"layout": "wide", "columns": ["Control", "Drug A", "Drug B"]})):
        lay = plotly_fig(gid, sample(name), {**opts, "width": 5, "height": 4})["layout"]
        boxes = []
        for key in lay:
            if key.startswith("xaxis"):
                boxes.append((*lay[key]["domain"], *lay["yaxis" + key[5:]]["domain"]))
        assert len(boxes) == (4 if gid == "upset" else 2)
        for i, a in enumerate(boxes):
            assert 0 <= a[0] < a[1] <= 1 and 0 <= a[2] < a[3] <= 1
            for b in boxes[i + 1:]:
                assert a[1] <= b[0] + 1e-9 or b[1] <= a[0] + 1e-9 or a[3] <= b[2] + 1e-9 or b[3] <= a[2] + 1e-9
    up = plotly_fig("upset", sample("gene_sets"), {"sets": SETS4, "width": 5, "height": 4})["layout"]
    wide = sorted({round(up[k]["domain"][1] - up[k]["domain"][0], 4) for k in up if k.startswith("xaxis")})
    assert len(wide) == 2 and wide[0] < 0.5 * wide[1]                       # narrow set-size column, wide matrix


# ================================================= panels, axis limits (0.6)
def _with(data: dict, name: str, values: list) -> dict:
    return {"columns": data["columns"] + [{"name": name, "type": "nominal", "values": values}]}


def _subset(data: dict, keep: list[bool]) -> dict:
    return {"columns": [dict(c, values=[v for v, k in zip(c["values"], keep) if k]) for c in data["columns"]]}


def test_facets_are_offered_for_superplot_and_dot_matrix_only():
    def names(gid):
        return [o["name"] for o in GRAPHS[gid].options]
    for gid in ("superplot", "dot_matrix"):
        assert {"facet", "facet_cols", "facet_labels"} <= set(names(gid))
    assert "facet_axes" in names("superplot") and "facet_axes" not in names("dot_matrix")   # categories are always shared
    for gid in ("estimation_plot", "venn", "upset"):
        assert not [n for n in names(gid) if n.startswith("facet")]
        guide = json.dumps(GRAPHS[gid].public()["guide"])
        assert "panels" in guide, f"the {gid} guide should say that it cannot be split into panels"


def test_superplot_panels_are_prepared_separately():
    cells = sample("superplot_cells")
    n = len(cells["columns"][0]["values"])
    day = ["Day 1" if i % 2 else "Day 2" for i in range(n)]
    data = _with(cells, "Day", day)
    opts = {**SUPER, "facet": "Day", "stat_test": "welch", "stat_comparisons": "control"}
    p, meta = payload("superplot", data, opts)
    c = p["computed"]
    assert c["facets"] == ["Day 2", "Day 1"] and c["facet_axes"] == "shared"
    assert c["replicates"] == ["Rep 1", "Rep 2", "Rep 3"]                # one colour per replicate in every panel
    for name in ("main", "means", "summary"):
        assert list(p["frames"][name]["facet"].cat.categories) == c["facets"]
    assert len(p["frames"]["main"]) == n
    for lev in c["facets"]:
        sub, _ = payload("superplot", _subset(cells, [d == lev for d in day]), {k: v for k, v in opts.items() if k != "facet"})
        for name in ("means", "summary"):
            got = p["frames"][name][p["frames"][name]["facet"] == lev].drop(columns="facet").reset_index(drop=True)
            pd.testing.assert_frame_equal(got, sub["frames"][name], check_categorical=False)
        got = [(b["g1"], b["g2"], b["p"]) for b in c["brackets"] if b["facet"] == lev]
        assert got == [(b["g1"], b["g2"], b["p"]) for b in sub["computed"]["brackets"]] and len(got) == 2
    # the notes describe the panels (178 cells each), not the pooled data
    assert len(meta["warnings"]) == 1 and "not the 178 individual measurements" in meta["warnings"][0]
    draw_everywhere("superplot", data, {**opts, "facet_axes": "free_y", "show_excluded": True})
    fig = plotly_fig("superplot", data, {**opts, "width": 6, "height": 3.5})
    assert {"xaxis", "xaxis2", "yaxis", "yaxis2"} <= set(fig["layout"])
    assert sum(bool(t.get("showlegend")) for t in fig["data"]) == 3      # one legend for both panels


def _two_tissues() -> dict:
    genes = sample("marker_genes")
    n = len(genes["columns"][0]["values"])
    cols = []
    for c in genes["columns"]:
        other = [None if v is None else round(v * 0.5, 4) for v in c["values"]] if c["type"] == "continuous" else list(c["values"])
        cols.append(dict(c, values=list(c["values"]) + other))
    return {"columns": cols + [{"name": "Tissue", "type": "nominal", "values": ["Lung"] * n + ["Liver"] * n}]}


def test_dot_matrix_panels_share_sizes_and_colors():
    data = _two_tissues()
    opts = {**DOTS, "facet": "Tissue"}
    p, meta = payload("dot_matrix", data, opts)
    c, main = p["computed"], p["frames"]["main"]
    assert c["facets"] == ["Lung", "Liver"] and not meta["warnings"]     # nothing is averaged across the panels
    one, _ = payload("dot_matrix", sample("marker_genes"), DOTS)
    assert c["x_levels"] == one["computed"]["x_levels"] and c["y_levels"] == one["computed"]["y_levels"]
    assert len(main) == 2 * len(one["frames"]["main"])
    lung = main[main["facet"] == "Lung"].drop(columns="facet").reset_index(drop=True)
    pd.testing.assert_frame_equal(lung, one["frames"]["main"], check_categorical=False)     # the full-scale panel is unchanged
    liver = main[main["facet"] == "Liver"].reset_index(drop=True)
    # one size scale: half the value -> 1/sqrt(2) of the area-proportional part of the diameter
    lo, hi, _ = c["size_range"]
    d_min, d_max = 1.5, 14.0
    assert lo == 0 and hi == pytest.approx(float(lung["size"].max()))
    expect = d_min + (d_max - d_min) * np.sqrt(liver["size"].to_numpy() / hi)
    assert liver["d"].to_numpy() == pytest.approx(expect)
    assert float(liver["d"].max()) < float(lung["d"].max())
    # one colour scale over all panels; one size key
    assert c["vmin"] == pytest.approx(float(main["color"].min())) and c["vmax"] == pytest.approx(float(main["color"].max()))
    key = p["frames"]["size_key"]
    a, b = (key[key["facet"] == f].drop(columns="facet").reset_index(drop=True) for f in c["facets"])
    pd.testing.assert_frame_equal(a, b)
    pd.testing.assert_frame_equal(a, one["frames"]["size_key"])
    # without panels, repeated X–Y pairs are still averaged (and reported)
    _, meta = payload("dot_matrix", data, DOTS)
    assert meta["warnings"] == ["Some X–Y combinations occur more than once; their values were averaged."]


def test_dot_matrix_panels_draw_in_all_engines():
    data = _two_tissues()
    opts = {**DOTS, "facet": "Tissue"}
    draw_everywhere("dot_matrix", data, opts)
    draw_everywhere("dot_matrix", data, {**opts, "show_colorbar": False, "facet_cols": 1, "facet_labels": False,
                                         "show_size_legend": False}, ggplot=False)
    fig = plotly_fig("dot_matrix", data, {**opts, "width": 6, "height": 3.6})
    lay = fig["layout"]
    assert {"xaxis", "xaxis2"} <= set(lay) and "xaxis3" not in lay
    bars = [t for t in fig["data"] if (t.get("marker") or {}).get("showscale")]
    assert len(bars) == 1                                                # one colour bar for both panels
    right = max(lay["xaxis"]["domain"][1], lay["xaxis2"]["domain"][1])
    assert bars[0]["marker"]["colorbar"]["x"] > right                    # ... placed right of the grid
    assert lay["yaxis2"]["showticklabels"] is False                      # row labels once
    sizes = {t["xaxis"]: max(t["marker"]["size"]) for t in fig["data"] if isinstance((t.get("marker") or {}).get("size"), list)}
    assert sizes["x2"] < sizes["x"]
    from matplotlib import rc_context

    from analysis_ui.core.plotstyle import MPL_LOCK
    from analysis_ui.graphs.mpl import DRAWERS
    from analysis_ui.graphs.mpl.base import Plot, build_rc
    p, _ = payload("dot_matrix", data, {**opts, "width": 6, "height": 3.6})
    p.update(format="svg", dpi=100, editable_text=False)
    o = p["options"]
    with MPL_LOCK, rc_context(rc=build_rc(o["_fonts"], o["_theme"], False)):
        plot = Plot(p).begin()
        plot.draw_facets(DRAWERS["dot_matrix"])
        plot.finish()
        plot.fig.canvas.draw()
        assert len(plot.axes) == 2 and len(plot.fig.axes) == 3           # two panels + one colour bar
        cax = [a for a in plot.fig.axes if a not in plot.axes][0]
        fig_w = plot.fig.bbox.width
        assert cax.bbox.x0 > max(a.bbox.x1 for a in plot.axes)
        assert cax.get_tightbbox(plot.renderer).x1 <= fig_w
        assert plot.axes[0].get_ylim() == plot.axes[1].get_ylim()


def test_estimation_axis_limits_stacked_layout():
    data = sample("treatment_groups")
    base = {"layout": "wide", "columns": ["Control", "Drug A", "Drug B"], "resamples": 500, "width": 5, "height": 4}
    lim = {"y_min": 0, "y_max": 40, "effect_min": -5, "effect_max": 15}
    for k in lim:                                                        # the options exist and are explained
        o = next(o for o in GRAPHS["estimation_plot"].public()["options"] if o["name"] == k)
        assert o["section"] == "Axes" and o["default"] is None and o["help"]
    p0, _ = payload("estimation_plot", data, base)
    p1, _ = payload("estimation_plot", data, {**base, **lim})
    assert p1["computed"] == p0["computed"]                              # limits change the picture, not the numbers
    fig0, fig1 = plotly_fig("estimation_plot", data, base), plotly_fig("estimation_plot", data, {**base, **lim})
    assert fig1["layout"]["yaxis"]["range"] == [0, 40] and fig1["layout"]["yaxis2"]["range"] == [-5, 15]
    assert fig0["layout"]["yaxis"]["range"] != [0, 40] and fig0["layout"]["yaxis2"]["range"] != [-5, 15]
    one = plotly_fig("estimation_plot", data, {**base, "effect_max": 15})
    assert one["layout"]["yaxis2"]["range"][1] == 15 and one["layout"]["yaxis2"]["range"][0] == fig0["layout"]["yaxis2"]["range"][0]
    assert one["layout"]["yaxis"]["range"] == fig0["layout"]["yaxis"]["range"]
    from matplotlib import rc_context

    from analysis_ui.core.plotstyle import MPL_LOCK
    from analysis_ui.graphs.mpl import DRAWERS
    from analysis_ui.graphs.mpl.base import Plot, build_rc
    p1.update(format="svg", dpi=100, editable_text=False)
    o = p1["options"]
    with MPL_LOCK, rc_context(rc=build_rc(o["_fonts"], o["_theme"], False)):
        plot = Plot(p1).begin()
        DRAWERS["estimation_plot"](plot)
        assert plot.axes[0].get_ylim() == (0, 40) and plot.axes[1].get_ylim() == (-5, 15)
    assert mpl_svg("estimation_plot", data, {**base, **lim}) != mpl_svg("estimation_plot", data, base)
    gg = lambda o: render_graph({"type": "estimation_plot", "engine": "ggplot2", "options": o}, data, fmt="svg")[0]   # noqa: E731
    full, top_only, bottom_only = gg({**base, **lim}), gg({**base, "y_min": 0, "y_max": 40}), gg({**base, "effect_min": -5, "effect_max": 15})
    assert len({full, top_only, bottom_only, gg(base)}) == 4             # each axis follows its own limits


def test_estimation_axis_limits_floating_layout_keeps_the_axes_tied():
    data = sample("treatment_groups")
    base = {"layout": "wide", "columns": ["Control", "Drug B"], "resamples": 500, "width": 5, "height": 4}
    p, _ = payload("estimation_plot", data, base)
    assert p["computed"]["layout"] == "floating"
    ref, scale = p["computed"]["ref"], p["computed"]["scale"]
    lim = {"y_min": 60, "y_max": 160}
    fig = plotly_fig("estimation_plot", data, {**base, **lim})
    assert fig["layout"]["yaxis"]["range"] == [60, 160] and "yaxis2" not in fig["layout"]
    # the effect axis is the data axis relabelled: its zero stays level with the control mean
    ticks = [a for a in fig["layout"]["annotations"] if a.get("xref") == "x domain" and a.get("x") == 1.0 and a.get("yref") == "y"]
    zero = next(a for a in ticks if a["text"] == "0")
    assert zero["y"] == pytest.approx(ref)
    values = sorted(float(a["text"].replace("−", "-")) for a in ticks)
    assert len(values) >= 3 and values[0] >= (60 - ref) / scale - 1e-9 and values[-1] <= (160 - ref) / scale + 1e-9
    assert [a["y"] for a in ticks] == pytest.approx([ref + scale * float(a["text"].replace("−", "-")) for a in ticks])
    # the effect-axis limits belong to the stacked layout: they change nothing here
    dump = lambda f: json.dumps(f, sort_keys=True, default=str)          # noqa: E731
    assert dump(plotly_fig("estimation_plot", data, {**base, **lim, "effect_min": -1, "effect_max": 1})) == dump(fig)
    assert mpl_svg("estimation_plot", data, {**base, **lim, "effect_min": -1, "effect_max": 1}) == \
        mpl_svg("estimation_plot", data, {**base, **lim}) != mpl_svg("estimation_plot", data, base)
    gg = lambda o: render_graph({"type": "estimation_plot", "engine": "ggplot2", "options": o}, data, fmt="svg")[0]   # noqa: E731
    assert gg({**base, **lim, "effect_min": -1, "effect_max": 1}) == gg({**base, **lim}) != gg(base)
    y_max = next(o for o in GRAPHS["estimation_plot"].public()["options"] if o["name"] == "y_max")
    assert "limits apply to the data axis" in y_max["info"] and "raw data" in y_max["help"]
