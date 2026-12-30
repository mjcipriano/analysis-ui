"""Rose plot, MA plot, Manhattan plot and flow diagram: numeric checks of the
data preparation (the numbers every engine draws) plus rendering in the
three engines."""
from __future__ import annotations

import importlib.util
import json
import math
import re
import time
import warnings
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy import stats

from analysis_ui.core import run_analysis
from analysis_ui.core.errors import AnalysisError
from analysis_ui.graphs import GRAPHS, render_graph
from analysis_ui.graphs.registry import build_payload
from analysis_ui.graphs.types_extra import chrom_key, chrom_label

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("render_gallery", ROOT / "scripts" / "render_gallery.py")
gallery = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gallery)

NEW_TYPES = ["rose", "ma_plot", "manhattan", "flow_diagram"]
ROSE = {"layout": "long", "dep": "Activity onset (h)", "group": "Genotype", "units": "hours"}
MA = {"mean": "baseMean", "effect": "log2FoldChange", "p": "padj", "label": "Gene"}
MAN = {"chrom": "Chromosome", "pos": "Position", "p": "P value", "label": "rsID"}
FLOW = {"step": "Step", "n": "n", "excluded": "Excluded", "reason": "Reason", "arm": "Arm"}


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
        numeric = all(isinstance(x, (int, float, np.integer, np.floating)) or x is None for x in v)
        out.append({"name": k, "type": "continuous" if numeric else "nominal",
                    "values": [None if x is None else (float(x) if numeric else x) for x in v]})
    return {"columns": out}


def mpl_render(gid, data, options, fmt="svg", editable=False) -> bytes:
    from analysis_ui.core.plotstyle import MPL_LOCK
    from analysis_ui.graphs import mpl
    p, _ = payload(gid, data, options)
    p.update(format=fmt, dpi=100, editable_text=editable)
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
    options = {"width": 4.2, "height": 3.4, **options}
    svg = mpl_render(gid, data, options)
    assert svg.lstrip().startswith(b"<?xml") and len(svg) > 1500
    fig = plotly_fig(gid, data, options)
    assert fig["data"] and fig["layout"]["width"] == round(options["width"] * 96)
    if ggplot:
        img, _ = render_graph({"type": gid, "engine": "ggplot2", "options": options}, data, fmt="svg")
        assert img.rstrip().endswith(b"</svg>") and len(img) > 1500


def polygons(frames, style):
    df = frames["polys"]
    df = df[df["style"] == style]
    return [(str(g["key"].iloc[0]), g["x"].to_numpy(), g["y"].to_numpy()) for _, g in df.groupby("id", sort=True)]


def area(x, y) -> float:
    return 0.5 * abs(float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))))


# ---------------------------------------------------------------- registry
def test_new_types_are_registered_with_guides_gallery_cases_thumbnails_and_samples():
    from analysis_ui.graphs import mpl, plotly_engine
    cases = {c[0] for c in gallery.CASES}
    r = (ROOT / "backend" / "analysis_ui" / "r" / "graphs" / "90_extra.R").read_text(encoding="utf-8")
    for gid in NEW_TYPES:
        assert gid in GRAPHS and gid in cases
        pub = GRAPHS[gid].public()
        assert pub["guide"]["summary"] and pub["guide"].get("references")
        assert (ROOT / "frontend" / "public" / "thumbs" / f"{gid}.png").exists()
        assert gid in mpl.DRAWERS and gid in plotly_engine.DRAWERS and f'register("{gid}"' in r
    ids = {s["id"] for s in json.loads((ROOT / "backend" / "analysis_ui" / "sample_data" / "index.json").read_text(encoding="utf-8"))}
    assert {"circadian", "deseq_results", "gwas_small", "attrition"} <= ids


# ==================================================================== rose
def test_rose_bins_match_a_histogram_of_the_wrapped_values():
    df = frame("circadian")
    p, meta = payload("rose", sample("circadian"), {**ROSE, "bins": 12})
    bins = p["frames"]["bins"]
    assert list(bins["group"].cat.categories) == ["Wild type", "Per2 mutant"] and len(bins) == 24
    for g in ("Wild type", "Per2 mutant"):
        v = df.loc[df["Genotype"] == g, "Activity onset (h)"].to_numpy()
        expect, _ = np.histogram(v % 24, bins=np.linspace(0, 24, 13))
        got = bins[bins["group"] == g].sort_values("bin")
        assert list(got["count"]) == list(expect) and int(got["count"].sum()) == 24
        assert list(got["start"]) == [2.0 * k for k in range(12)] and list(got["end"]) == [2.0 * (k + 1) for k in range(12)]
    vmax = bins["count"].max()
    assert p["computed"]["vmax"] == vmax and p["computed"]["n_bins"] == 12
    # area-proportional by default: radius = sqrt(count / largest count)
    assert np.allclose(bins["radius"], np.sqrt(bins["count"] / vmax))
    assert len(polygons(p["frames"], "wedge")) == int((bins["count"] > 0).sum())
    lin, _ = payload("rose", sample("circadian"), {**ROSE, "bins": 12, "scale": "length"})
    assert np.allclose(lin["frames"]["bins"]["radius"], bins["count"] / vmax)
    pct, _ = payload("rose", sample("circadian"), {**ROSE, "bins": 12, "stat": "percent"})
    assert np.allclose(pct["frames"]["bins"]["value"], bins["count"] / 24 * 100)
    assert [g["name"] for g in meta["groups"]] == ["Wild type", "Per2 mutant"]


def test_rose_wedge_areas_are_proportional_to_the_counts():
    vals = [10] * 2 + [100] * 8 + [190] * 18                    # three bins of 30° with 2, 8 and 18 values
    p, _ = payload("rose", table({"a": vals}), {"layout": "wide", "columns": ["a"], "bins": 12})
    areas = sorted(area(x, y) for _, x, y in polygons(p["frames"], "wedge"))
    assert len(areas) == 3
    assert areas[1] / areas[0] == pytest.approx(4.0, rel=1e-6) and areas[2] / areas[0] == pytest.approx(9.0, rel=1e-6)
    assert areas[2] == pytest.approx(math.pi / 12, rel=0.01)    # the largest bin is a 30° sector of the unit circle
    lin, _ = payload("rose", table({"a": vals}), {"layout": "wide", "columns": ["a"], "bins": 12, "scale": "length"})
    a2 = sorted(area(x, y) for _, x, y in polygons(lin["frames"], "wedge"))
    assert a2[2] / a2[0] == pytest.approx(81.0, rel=1e-6)       # length-proportional bars exaggerate: area ∝ count²


def test_rose_mean_direction_and_r_equal_the_circular_statistics_analysis():
    data = sample("circadian")
    p, meta = payload("rose", data, ROSE)
    res = run_analysis("circular_stats", data, {"layout": "long", "dep": "Activity onset (h)", "group": "Genotype",
                                                "units": "hours"})
    assert res["status"] == "ok"
    rows = next(e for e in res["results"]["elements"] if e["type"] == "table" and "descriptive" in e["title"])["rows"]
    by = {s["group"]: s for s in p["computed"]["stats"]}
    heads = {k: (x, y) for k, x, y in polygons(p["frames"], "mean_head")}
    for r in rows:
        s = by[r["group"]]
        assert s["mean"] == pytest.approx(r["mean"]) and s["R"] == pytest.approx(r["R"]) and s["n"] == r["n"]
        assert s["ci_lo"] == pytest.approx(r["lo"]) and s["ci_hi"] == pytest.approx(r["hi"])
        # the arrow tip: zero at the top, clockwise → (R sin θ, R cos θ)
        th = r["mean"] / 24 * 2 * math.pi
        x, y = heads[r["group"]]
        assert (x[0], y[0]) == pytest.approx((r["R"] * math.sin(th), r["R"] * math.cos(th)), abs=1e-9)
    # independent check against scipy
    v = frame("circadian")
    wt = v.loc[v["Genotype"] == "Wild type", "Activity onset (h)"].to_numpy() / 24 * 2 * math.pi
    assert by["Wild type"]["mean"] == pytest.approx(stats.circmean(wt) / (2 * math.pi) * 24)
    assert by["Wild type"]["R"] == pytest.approx(1 - stats.circvar(wt))
    assert "mean direction 23:" in " ".join(meta["warnings"]) and "length is R" in " ".join(meta["warnings"])


def test_rose_orientation_units_and_arrangement_options():
    ang = [80, 85, 90, 95, 100]
    opts = {"layout": "wide", "columns": ["a"]}
    p, _ = payload("rose", table({"a": ang}), {**opts, "zero": "right", "clockwise": False})
    (_, x, y), = polygons(p["frames"], "mean_head")
    R = p["computed"]["stats"][0]["R"]
    assert (x[0], y[0]) == pytest.approx((0.0, R), abs=1e-9)        # 90° counter-clockwise from the right = up
    p, _ = payload("rose", table({"a": ang}), opts)
    (_, x, y), = polygons(p["frames"], "mean_head")
    assert (x[0], y[0]) == pytest.approx((R, 0.0), abs=1e-9)        # compass convention: 90° = east
    texts = p["frames"]["texts"]
    assert set(texts.loc[texts["style"] == "direction", "text"]) == {"0°", "90°", "180°", "270°"}
    assert p["computed"]["stats"][0]["mean"] == pytest.approx(90.0)
    rad, _ = payload("rose", table({"a": list(np.radians(ang))}), {**opts, "units": "radians"})
    assert rad["computed"]["stats"][0]["mean"] == pytest.approx(math.pi / 2)
    cust, _ = payload("rose", table({"a": [3, 3, 3]}), {**opts, "units": "custom", "period": 12,
                                                        "direction_labels": "compass"})
    assert cust["computed"]["stats"][0]["mean"] == pytest.approx(3.0) and cust["computed"]["stats"][0]["R"] == 1.0
    t = cust["frames"]["texts"]
    assert set(t.loc[t["style"] == "direction", "text"]) == {"N", "E", "S", "W"}
    with pytest.raises(AnalysisError, match="period"):
        payload("rose", table({"a": ang}), {**opts, "units": "custom"})
    # values outside one cycle are wrapped and reported
    w, meta = payload("rose", table({"a": [350, 370, 10, -10]}), opts)
    assert w["computed"]["stats"][0]["mean"] in (pytest.approx(0.0, abs=1e-6), pytest.approx(360.0, abs=1e-6))
    assert "wrapped" in " ".join(meta["warnings"])
    # overlay: one circle and a legend; panels: one titled circle per group, no legend
    over, _ = payload("rose", sample("circadian"), ROSE)
    pan, _ = payload("rose", sample("circadian"), {**ROSE, "arrangement": "panels", "show_ci": True})
    assert over["computed"]["legend"] and not pan["computed"]["legend"]
    frames_n = lambda q: int((q["frames"]["lines"].groupby("id")["style"].first() == "frame").sum())  # noqa: E731
    assert frames_n(over) == 1 and frames_n(pan) == 2
    titles = pan["frames"]["texts"]
    assert list(titles.loc[titles["style"] == "panel", "text"]) == ["Wild type (n = 24)", "Per2 mutant (n = 24)"]
    assert set(pan["frames"]["lines"]["style"]) >= {"ci", "mean", "ring", "spoke", "frame"}
    assert pan["computed"]["xlim"][1] - pan["computed"]["xlim"][0] > over["computed"]["xlim"][1] - over["computed"]["xlim"][0]
    many = {f"g{i}": [10.0 * i, 20.0] for i in range(13)}
    with pytest.raises(AnalysisError, match="at most 12"):
        payload("rose", table(many), {"layout": "wide", "columns": list(many)})


@pytest.mark.parametrize("options", [
    ROSE, {**ROSE, "arrangement": "panels", "show_ci": True, "bins": 8, "theme": "dark"},
    {**ROSE, "scale": "length", "stat": "percent", "outline": "black", "zero": "right", "clockwise": False,
     "show_rings": False, "direction_labels": "none", "show_mean": False, "title": "Onset", "caption": "n = 24"},
])
def test_rose_draws_in_every_engine(options):
    draw_everywhere("rose", sample("circadian"), options)


def test_rose_edge_cases_draw():
    one = table({"a": [45.0]})
    draw_everywhere("rose", one, {"layout": "wide", "columns": ["a"]})
    uniform = table({"a": [0, 90, 180, 270]})                     # R = 0: no arrow, no mean
    p, _ = payload("rose", uniform, {"layout": "wide", "columns": ["a"]})
    assert p["computed"]["stats"][0]["mean"] is None and not polygons(p["frames"], "mean_head")
    draw_everywhere("rose", uniform, {"layout": "wide", "columns": ["a"]}, ggplot=False)
    svg = mpl_render("rose", sample("circadian"), ROSE, editable=True)
    assert b"06:00" in svg and b"<text" in svg                    # labels stay text


# ================================================================= ma_plot
def test_ma_plot_classification_matches_a_direct_calculation():
    df = frame("deseq_results")
    p, meta = payload("ma_plot", sample("deseq_results"), MA)
    main, c = p["frames"]["main"], p["computed"]
    sig = df["padj"] < 0.05
    assert c["counts"] == {"Down": int((sig & (df["log2FoldChange"] < 0)).sum()),
                           "Not significant": int((~sig).sum()), "Up": int((sig & (df["log2FoldChange"] > 0)).sum())}
    assert len(main) == len(df) and np.allclose(main["x"], np.log10(df["baseMean"])) and np.allclose(main["y"], df["log2FoldChange"])
    assert p["options"]["_labels"]["x"] == "baseMean (log10)" and p["options"]["_labels"]["y"] == "log2FoldChange"
    assert [g["name"] for g in meta["groups"]] == ["Down", "Not significant", "Up"]
    # labels: the ten significant genes with the smallest adjusted P values
    top = set(df[sig].sort_values("padj").head(10)["Gene"])
    assert set(main.loc[main["label"] != "", "label"]) == top
    # a fold-change cut-off removes the small changes from both classes
    p2, _ = payload("ma_plot", sample("deseq_results"), {**MA, "fc_threshold": 1.0, "p_threshold": 0.01})
    s2 = df["padj"] < 0.01
    assert p2["computed"]["counts"]["Up"] == int((s2 & (df["log2FoldChange"] >= 1)).sum())
    assert p2["computed"]["counts"]["Down"] == int((s2 & (df["log2FoldChange"] <= -1)).sum())
    assert p2["computed"]["y_threshold"] == 1.0
    assert f"{c['counts']['Up']} up and {c['counts']['Down']} down of 3000" in " ".join(meta["warnings"])


def test_ma_plot_missing_p_nonpositive_means_and_transforms():
    d = table({"gene": ["a", "b", "c", "d", "e"], "mean": [100.0, 0.0, 10.0, 1000.0, 50.0],
               "lfc": [2.0, 1.0, -3.0, 0.1, 4.0], "padj": [0.001, 0.001, 0.02, 0.9, None]})
    o = {"mean": "mean", "effect": "lfc", "p": "padj", "label": "gene"}
    p, meta = payload("ma_plot", d, o)
    main = p["frames"]["main"]
    assert list(main["status"].astype(str)) == ["Up", "Down", "Not significant", "Not significant"]   # b dropped
    assert list(main["x"]) == pytest.approx([2.0, 1.0, 3.0, math.log10(50)])
    w = " ".join(meta["warnings"])
    assert "1 row with a mean of 0 or less" in w and "1 row without an adjusted P value" in w
    assert p["computed"]["n_missing_p"] == 1
    raw, _ = payload("ma_plot", d, {**o, "mean_transform": "none"})
    assert len(raw["frames"]["main"]) == 5 and list(raw["frames"]["main"]["x"]) == [100.0, 0.0, 10.0, 1000.0, 50.0]
    assert raw["options"]["_labels"]["x"] == "mean"
    l2, _ = payload("ma_plot", d, {**o, "mean_transform": "log2"})
    assert l2["frames"]["main"]["x"].iloc[0] == pytest.approx(math.log2(100))
    with pytest.raises(AnalysisError, match="no complete"):
        payload("ma_plot", table({"m": [None, None], "l": [1.0, 2.0], "p": [0.1, 0.2]}), {"mean": "m", "effect": "l", "p": "p"})


@pytest.mark.parametrize("options", [MA, {**MA, "fc_threshold": 1, "label_top": 0, "theme": "dark", "legend_position": "bottom"},
                                     {**MA, "show_thresholds": False, "y_min": -4, "y_max": 4, "label": None}])
def test_ma_plot_draws_in_every_engine(options):
    draw_everywhere("ma_plot", sample("deseq_results"), options)


def test_ma_plot_plotly_legend_and_hover():
    fig = plotly_fig("ma_plot", sample("deseq_results"), MA)
    names = [t["name"] for t in fig["data"] if t.get("showlegend")]
    c = payload("ma_plot", sample("deseq_results"), MA)[0]["computed"]["counts"]
    assert names == [f"Up ({c['Up']})", f"Not significant ({c['Not significant']})", f"Down ({c['Down']})"]
    assert any("log2FoldChange" in (t.get("hovertemplate") or "") for t in fig["data"])


# =============================================================== manhattan
def test_chromosomes_sort_naturally():
    names = ["chr10", "chr2", "chrX", "chr1", "MT", "chrY", "scaffold_12", "scaffold_2", "22", "chr3"]
    assert sorted(names, key=chrom_key) == ["chr1", "chr2", "chr3", "chr10", "22", "chrX", "chrY", "MT",
                                            "scaffold_2", "scaffold_12"]
    assert [chrom_label(n) for n in ("chr1", "Chr 7", "chrX", "MT", "scaffold_2", "3.0")] == ["1", "7", "X", "MT", "scaffold_2", "3"]


def test_manhattan_cumulative_positions_ticks_and_counts():
    df = frame("gwas_small")
    p, meta = payload("manhattan", sample("gwas_small"), MAN)
    main, ticks, c = p["frames"]["main"], p["frames"]["ticks"], p["computed"]
    order = [str(i) for i in range(1, 23)] + ["X"]
    assert c["chroms"] == order and list(ticks["label"]) == order
    df["Chromosome"] = df["Chromosome"].astype(str)
    lens = df.groupby("Chromosome")["Position"].max().reindex(order).to_numpy(dtype=float)
    gap = lens.sum() * 0.006
    starts = np.concatenate([[0], np.cumsum(lens + gap)[:-1]])
    assert np.allclose(ticks["start"], starts) and np.allclose(ticks["end"], starts + lens)
    assert np.allclose(ticks["x"], starts + lens / 2)
    off = dict(zip(order, starts))
    expect_x = df["Chromosome"].map(off).to_numpy() + df["Position"].to_numpy()
    assert len(main) == len(df) == 5000 and not c["thinned"]
    assert np.allclose(np.sort(main["x"].to_numpy()), np.sort(expect_x))
    assert np.allclose(np.sort(main["y"].to_numpy()), np.sort(-np.log10(df["P value"].to_numpy())))
    assert (np.diff(ticks["start"]) > 0).all() and c["x_range"] == [0.0, pytest.approx(starts[-1] + lens[-1])]
    # thresholds and classification
    assert c["genome_line"] == pytest.approx(-math.log10(5e-8)) and c["suggestive_line"] == pytest.approx(5.0)
    n_gw, n_sg = int((df["P value"] <= 5e-8).sum()), int((df["P value"] <= 1e-5).sum())
    assert c["counts"] == {"genome": n_gw, "suggestive": n_sg} and n_gw > 5
    st = main["status"].astype(str)
    assert int((st == "Genome-wide significant").sum()) == n_gw
    rest = main[st != "Genome-wide significant"]
    odd = rest["chrom"].astype(str).map(lambda ch: order.index(ch) % 2 == 0)
    assert ((rest["status"].astype(str) == "Odd chromosomes") == odd).all()
    assert [g["name"] for g in meta["groups"]] == ["Odd chromosomes", "Even chromosomes", "Genome-wide significant"]
    # one label per locus: the lead variant of each genome-wide significant chromosome region
    lab = main[main["label"] != ""]
    sig = df[df["P value"] <= 5e-8]
    leads = sig.loc[sig.groupby("Chromosome")["P value"].idxmin(), "rsID"]
    assert set(lab["label"]) == set(leads) and len(lab) == sig["Chromosome"].nunique()
    off_, _ = payload("manhattan", sample("gwas_small"), {**MAN, "highlight": False, "show_genome": False,
                                                          "genome_p": 1e-6, "label_window": 0, "label_top": 3})
    assert off_["computed"]["genome_line"] is None and set(off_["frames"]["main"]["status"].astype(str)) == {
        "Odd chromosomes", "Even chromosomes"}
    assert int((off_["frames"]["main"]["label"] != "").sum()) == 3
    assert off_["computed"]["counts"]["genome"] == int((df["P value"] <= 1e-6).sum())


def test_manhattan_accepts_log_p_prefixed_names_and_bad_rows():
    d = table({"chr": ["chr2", "chr1", "chrX", "chr1", None, "chr2"], "bp": [50.0, 100.0, 10.0, 300.0, 5.0, None],
               "lp": [3.0, 8.0, 1.0, 0.5, 2.0, 2.0]})
    p, _ = payload("manhattan", d, {"chrom": "chr", "pos": "bp", "p": "lp", "p_is_log": True})
    m = p["frames"]["main"]
    assert len(m) == 4 and p["computed"]["chroms"] == ["chr1", "chr2", "chrX"]
    assert list(p["frames"]["ticks"]["label"]) == ["1", "2", "X"]
    gap = (300 + 50 + 10) * 0.006
    by = {(str(r.chrom), r.pos): r.x for r in m.itertuples()}
    assert by[("chr1", 100.0)] == 100 and by[("chr2", 50.0)] == pytest.approx(300 + gap + 50)
    assert by[("chrX", 10.0)] == pytest.approx(300 + gap + 50 + gap + 10)
    assert m.loc[m["pos"] == 100.0, "y"].iloc[0] == 8.0 and p["computed"]["counts"]["genome"] == 1
    zero = table({"chr": ["1", "1", "2"], "bp": [1.0, 2.0, 3.0], "p": [0.0, 1e-4, 0.5]})
    z, _ = payload("manhattan", zero, {"chrom": "chr", "pos": "bp", "p": "p"})
    assert z["frames"]["main"]["y"].max() == pytest.approx(5.0)      # P = 0 is drawn just above the smallest P
    with pytest.raises(AnalysisError, match="no complete"):
        payload("manhattan", table({"chr": ["1"], "bp": [None], "p": [0.5]}), {"chrom": "chr", "pos": "bp", "p": "p"})


@lru_cache(maxsize=None)
def big_gwas(n: int = 100_000) -> dict:
    g = np.random.default_rng(7)
    chrom = g.integers(1, 23, n)
    pos = g.integers(1, 150_000_000, n).astype(float)
    p = g.random(n)
    hit = (chrom == 4) & (np.abs(pos - 7e7) < 4e5)
    p[hit] = 10 ** -g.uniform(5, 12, int(hit.sum()))
    return {"columns": [{"name": "chr", "type": "continuous", "values": chrom.astype(float).tolist()},
                        {"name": "pos", "type": "continuous", "values": pos.tolist()},
                        {"name": "p", "type": "continuous", "values": p.tolist()}]}


def test_manhattan_thins_the_bulk_of_100k_points_deterministically_and_stays_fast():
    data = big_gwas()
    o = {"chrom": "chr", "pos": "pos", "p": "p"}
    t = time.perf_counter()
    p, meta = payload("manhattan", data, o)
    prep = time.perf_counter() - t
    c, m = p["computed"], p["frames"]["main"]
    assert c["n_total"] == 100_000 and c["thinned"] and c["n_drawn"] == len(m) < 45_000 and c["rasterize"]
    pv = np.array(data["columns"][2]["values"])
    y_all = -np.log10(pv)
    # every point at or above the suggestive line survives; the maximum of each chromosome's bulk does too (visually)
    assert int((m["y"] >= 5).sum()) == int((y_all >= 5).sum()) == c["counts"]["suggestive"]
    assert m["y"].max() == pytest.approx(y_all.max())
    assert c["chroms"] == [str(i) for i in range(1, 23)]
    note = " ".join(meta["warnings"])
    assert f"Showing {len(m):,} of 100,000 points" in note and "thinned" in note
    p2, _ = payload("manhattan", data, o)
    assert p2["frames"]["main"].equals(m)                              # deterministic
    # no visible hole: every occupied coarse cell of the full data is still occupied
    full_x = np.sort(m["x"].to_numpy())
    assert np.diff(full_x).max() < (c["x_range"][1] - c["x_range"][0]) * 0.02
    raw, _ = payload("manhattan", data, {**o, "thin": False, "rasterize": "never"})
    assert len(raw["frames"]["main"]) == 100_000 and not raw["computed"]["thinned"] and not raw["computed"]["rasterize"]
    t = time.perf_counter()
    svg = mpl_render("manhattan", data, o)
    draw = time.perf_counter() - t
    assert b"<image" in svg and len(svg) < 3_000_000                   # the point layer is one embedded image
    assert svg.count(b"<use") < 500
    fig = plotly_fig("manhattan", data, o)
    assert {tr["type"] for tr in fig["data"] if tr.get("mode") == "markers" and tr.get("x") and tr["x"][0] is not None} == {"scattergl"}
    assert prep < 5 and draw < 20, (prep, draw)


def test_manhattan_small_data_stays_vector_and_rasterize_can_be_forced():
    svg = mpl_render("manhattan", sample("gwas_small"), {**MAN, "rasterize": "never"})
    assert b"<image" not in svg
    svg = mpl_render("manhattan", sample("gwas_small"), {**MAN, "rasterize": "always"})
    assert b"<image" in svg and b"<text" not in svg                    # outlined text by default …
    svg = mpl_render("manhattan", sample("gwas_small"), {**MAN, "rasterize": "always"}, editable=True)
    assert b"<image" in svg and b"rs1066859" in svg                    # … and real text when asked for
    pdf = mpl_render("manhattan", sample("gwas_small"), {**MAN, "rasterize": "always"}, fmt="pdf")
    assert pdf.startswith(b"%PDF") and b"/Subtype /Image" in pdf


@pytest.mark.parametrize("options", [MAN, {**MAN, "theme": "dark", "x_tick_angle": "90", "label_top": 0},
                                     {**MAN, "show_suggestive": False, "highlight": False, "point_size": 4, "y_max": 20,
                                      "title": "GWAS", "width": 7, "height": 3}])
def test_manhattan_draws_in_every_engine(options):
    draw_everywhere("manhattan", sample("gwas_small"), options)


def test_manhattan_axis_shows_chromosome_names_in_every_engine():
    fig = plotly_fig("manhattan", sample("gwas_small"), {**MAN, "width": 8})
    ax = fig["layout"]["xaxis"]
    assert ax["tickmode"] == "array" and len(ax["tickvals"]) == 23
    assert [t for t in ax["ticktext"] if t][:3] == ["1", "2", "3"] and "X" in ax["ticktext"]
    narrow = plotly_fig("manhattan", sample("gwas_small"), {**MAN, "width": 3})["layout"]["xaxis"]["ticktext"]
    assert 3 < sum(1 for t in narrow if t) < 23                        # crowded names are thinned, not overlapped
    svg = mpl_render("manhattan", sample("gwas_small"), {**MAN, "width": 12}, editable=True).decode()
    shown = re.findall(r">([0-9X]{1,2})</text>", svg)
    assert shown == [str(i) for i in range(1, 23)] + ["X"]
    svg = mpl_render("manhattan", sample("gwas_small"), {**MAN, "width": 4}, editable=True).decode()
    shown = re.findall(r">([0-9X]{1,2})</text>", svg)
    assert 3 < len(shown) < 23 and shown[0] == "1"


# ============================================================ flow_diagram
def rects(boxes: pd.DataFrame):
    return [(r.x - r.w / 2, r.y - r.h / 2, r.x + r.w / 2, r.y + r.h / 2) for r in boxes.itertuples()]


def overlap(a, b) -> bool:
    return a[0] < b[2] - 1e-9 and b[0] < a[2] - 1e-9 and a[1] < b[3] - 1e-9 and b[1] < a[3] - 1e-9


def test_flow_diagram_boxes_and_arrows_of_the_two_arm_sample():
    p, meta = payload("flow_diagram", sample("attrition"), FLOW)
    boxes, links, c = p["frames"]["boxes"], p["frames"]["arrows"], p["computed"]
    steps, excl = boxes[boxes["kind"] == "step"], boxes[boxes["kind"] == "exclusion"]
    assert c["arms"] == ["Treatment", "Placebo"] and c["n_steps"] == len(steps) == 8 and c["n_exclusions"] == len(excl) == 4
    assert c["em"] is True and not meta["warnings"]
    assert list(steps.sort_values("row")["n"]) == [248, 180, 90, 82, 80, 90, 85, 85]
    assert sorted(excl["n"]) == [2, 5, 8, 68]
    assert steps["text"].iloc[0] == "Assessed for eligibility\n(n = 248)"
    first_ex = excl[excl["n"] == 68]["text"].iloc[0].split("\n")
    assert first_ex[0] == "Excluded (n = 68)" and "Other reasons (n = 8)" in first_ex
    assert not any(re.search(r"\(n =$", line) for line in first_ex)           # counts are never split over lines
    # geometry: nothing overlaps; the trunk is centred over the arms; arms are side by side; flow runs downwards
    rr = rects(boxes)
    assert not any(overlap(a, b) for i, a in enumerate(rr) for b in rr[i + 1:])
    trunk, trt, plc = steps[steps["arm"] == ""], steps[steps["arm"] == "Treatment"], steps[steps["arm"] == "Placebo"]
    assert trunk["x"].nunique() == 1 and trt["x"].nunique() == 1 and plc["x"].nunique() == 1
    assert trunk["x"].iloc[0] == pytest.approx((trt["x"].iloc[0] + plc["x"].iloc[0]) / 2) and trt["x"].iloc[0] < plc["x"].iloc[0]
    for col in (trunk, trt, plc):
        assert (np.diff(col["y"]) < 0).all()
    assert trunk["y"].min() > max(trt["y"].max(), plc["y"].max())
    assert np.allclose(trt["y"], plc["y"]) and trt["w"].nunique() == 1              # arms are aligned row by row
    # every exclusion box sits to the right of its step's column, between the step and its predecessor
    for e in excl.itertuples():
        step = steps[steps["row"] == e.row].iloc[0]
        assert e.x - e.w / 2 > step.x + step.w / 2 and e.y > step.y
    # arrows: 7 step-to-step links (trunk 1, split 2, arms 4) and one per exclusion box
    ids = dict(zip(boxes["id"], boxes["kind"]))
    to_step = [(a, b) for a, b in zip(links["from_id"], links["to_id"]) if ids[b] == "step"]
    to_excl = [(a, b) for a, b in zip(links["from_id"], links["to_id"]) if ids[b] == "exclusion"]
    assert len(to_step) == 7 and len(to_excl) == 4 and all(ids[a] == "step" for a, _ in to_step + to_excl)
    randomized = int(steps[steps["row"] == 1]["id"].iloc[0])
    assert sum(1 for a, _ in to_step if a == randomized) == 2                      # the split
    heads = polygons(p["frames"], "arrow_head")
    assert len(heads) == 6 + 1 + 4                    # six vertical arrows between boxes, one into Randomized … and four side arrows
    # the drawing lies inside its declared limits
    polys = p["frames"]["polys"]
    assert polys["x"].min() >= c["xlim"][0] and polys["x"].max() <= c["xlim"][1]
    assert polys["y"].min() >= c["ylim"][0] and polys["y"].max() <= c["ylim"][1]
    assert [g["name"] for g in meta["groups"]] == ["Steps", "Excluded"]


def test_flow_diagram_single_column_computes_exclusions_from_the_drop_in_n():
    d = table({"step": ["Cells imaged", "Passed QC", "In focus", "Analyzed"], "n": [500, 430, 430, 401]})
    p, meta = payload("flow_diagram", d, {"step": "step", "n": "n"})
    boxes = p["frames"]["boxes"]
    excl = boxes[boxes["kind"] == "exclusion"]
    assert list(excl["n"]) == [70, 29] and list(excl["text"]) == ["Excluded (n = 70)", "Excluded (n = 29)"]
    assert boxes[boxes["kind"] == "step"]["x"].nunique() == 1 and not p["computed"]["arms"]
    assert len(polygons(p["frames"], "arrow_head")) == 3 + 2
    off, _ = payload("flow_diagram", d, {"step": "step", "n": "n", "auto_excluded": False})
    assert (off["frames"]["boxes"]["kind"] == "step").all()
    word, _ = payload("flow_diagram", d, {"step": "step", "n": "n", "excluded_word": "Filtered out"})
    assert word["frames"]["boxes"]["text"].str.startswith("Filtered out (n = 70)").any()
    big = table({"step": ["Reads", "Mapped"], "n": [12_500_000, 11_250_000]})
    t = payload("flow_diagram", big, {"step": "step", "n": "n"})[0]["frames"]["boxes"]["text"]
    assert "(n = 12,500,000)" in t.iloc[0] and t.str.contains("1,250,000").any()


def test_flow_diagram_checks_the_arithmetic_and_reports_bad_input():
    d = table({"step": ["Enrolled", "Randomized", "Analyzed"], "n": [100, 80, 70], "ex": [None, 15, None]})
    p, meta = payload("flow_diagram", d, {"step": "step", "n": "n", "excluded": "ex"})
    w = " ".join(meta["warnings"])
    assert "100 − 15 excluded = 85, but the step has n = 80" in w and p["computed"]["checks"]
    arms = table({"step": ["Randomized", "A1", "B1"], "n": [100, 60, 30], "arm": [None, "A", "B"]})
    _, meta = payload("flow_diagram", arms, {"step": "step", "n": "n", "arm": "arm"})
    assert "arms start with 90 in total" in " ".join(meta["warnings"])
    with pytest.raises(AnalysisError, match="only one arm"):
        payload("flow_diagram", table({"step": ["a", "b"], "n": [5, 4], "arm": [None, "A"]}),
                {"step": "step", "n": "n", "arm": "arm"})
    five = table({"step": list("abcdef"), "n": [9, 1, 1, 1, 1, 1], "arm": [None, "A", "B", "C", "D", "E"]})
    with pytest.raises(AnalysisError, match="at most 4 arms"):
        payload("flow_diagram", five, {"step": "step", "n": "n", "arm": "arm"})
    with pytest.raises(AnalysisError, match="no steps"):
        payload("flow_diagram", table({"step": [None], "n": [None]}), {"step": "step", "n": "n"})


def test_flow_diagram_three_arms_merge_into_a_common_final_step():
    d = table({"step": ["Screened", "Randomized", "Low dose", "Done", "High dose", "Done", "Vehicle", "Done", "Pooled analysis"],
               "n": [90, 60, 20, 18, 20, 20, 20, 19, 57],
               "arm": [None, None, "Low", "Low", "High", "High", "Vehicle", "Vehicle", None],
               "why": [None, "Ineligible", None, "Died; Humane endpoint", None, None, None, None, None]})
    o = {"step": "step", "n": "n", "arm": "arm", "reason": "why"}
    p, meta = payload("flow_diagram", d, o)
    boxes, links = p["frames"]["boxes"], p["frames"]["arrows"]
    steps = boxes[boxes["kind"] == "step"]
    assert p["computed"]["arms"] == ["Low", "High", "Vehicle"] and len(steps) == 9 and not meta["warnings"]
    xs = [steps[steps["arm"] == a]["x"].iloc[0] for a in ("Low", "High", "Vehicle")]
    assert xs[0] < xs[1] < xs[2] and steps[steps["arm"] == ""]["x"].nunique() == 1
    assert steps[steps["arm"] == ""]["x"].iloc[0] == pytest.approx(xs[1])
    pooled = steps[steps["row"] == 8].iloc[0]
    assert pooled.y < steps[steps["arm"] != ""]["y"].min()                        # below every arm box
    assert sorted(links.loc[links["to_id"] == pooled.id, "from_id"]) == sorted(
        int(steps[(steps["arm"] == a)]["id"].iloc[-1]) for a in ("Low", "High", "Vehicle"))
    rr = rects(boxes)
    assert not any(overlap(a, b) for i, a in enumerate(rr) for b in rr[i + 1:])
    ex = boxes[boxes["kind"] == "exclusion"]
    assert sorted(ex["n"]) == [1, 2, 30]
    assert "Excluded (n = 2)\nDied\nHumane endpoint" in list(ex["text"])
    draw_everywhere("flow_diagram", d, {**o, "box_fill": "tint", "theme": "dark"})


def _plotly_text_px(fig) -> set:
    return {round(a["font"]["size"], 2) for a in fig["layout"]["annotations"] if "(n = " in a.get("text", "")}


def test_flow_diagram_text_is_never_larger_than_one_em_and_shrinks_to_fit():
    from analysis_ui.graphs.plotly_engine.base import PT
    # roomy figure: the text has the base font size, the drawing is not stretched
    fig = plotly_fig("flow_diagram", sample("attrition"), {**FLOW, "width": 12, "height": 9, "font_size": 10})
    assert _plotly_text_px(fig) == {round(10 * PT, 2)}
    lay = fig["layout"]
    sx = (lay["xaxis"]["range"][1] - lay["xaxis"]["range"][0]) / ((lay["xaxis"]["domain"][1] - lay["xaxis"]["domain"][0]) * lay["width"])
    sy = (lay["yaxis"]["range"][1] - lay["yaxis"]["range"][0]) / ((lay["yaxis"]["domain"][1] - lay["yaxis"]["domain"][0]) * lay["height"])
    assert sx == pytest.approx(sy, rel=1e-3)                                     # equal units: boxes keep their shape
    assert 1 / sx == pytest.approx(10 * PT / 0.95, rel=1e-3)                     # one em = font size / 0.95
    # cramped figure: the whole drawing still fits, with smaller text
    small = plotly_fig("flow_diagram", sample("attrition"), {**FLOW, "width": 3, "height": 2.5, "font_size": 10})
    (px,) = _plotly_text_px(small)
    assert px < 10 * PT * 0.7
    c = payload("flow_diagram", sample("attrition"), FLOW)[0]["computed"]
    lay = small["layout"]
    assert lay["xaxis"]["range"][0] <= c["xlim"][0] + 1e-9 and lay["xaxis"]["range"][1] >= c["xlim"][1] - 1e-9
    assert lay["yaxis"]["range"][0] <= c["ylim"][0] + 1e-9 and lay["yaxis"]["range"][1] >= c["ylim"][1] - 1e-9
    user = plotly_fig("flow_diagram", sample("attrition"), {**FLOW, "width": 12, "height": 9, "text_size": 7})
    assert _plotly_text_px(user) == {round(7 * PT, 2)}


def test_flow_diagram_text_is_real_text_in_vector_files():
    svg = mpl_render("flow_diagram", sample("attrition"), FLOW, editable=True).decode()
    assert "<text" in svg and "Randomized" in svg and "(n = 180)" in svg and "Lost to follow-up (n = 5)" in svg
    sizes = {float(m) for m in re.findall(r"font(?:-size)?: ?([0-9.]+)px", svg)}
    assert sizes and max(sizes) <= 11 * 100 / 72 + 0.01                         # never above the base font (11 pt)
    pdf = mpl_render("flow_diagram", sample("attrition"), FLOW, fmt="pdf", editable=True)
    assert pdf.startswith(b"%PDF") and b"/Type /Font" in pdf
    img, _ = render_graph({"type": "flow_diagram", "engine": "ggplot2", "options": FLOW}, sample("attrition"), fmt="svg",
                          editable_text=True)
    assert b"Randomized" in img and b"<text" in img
    fig = plotly_fig("flow_diagram", sample("attrition"), FLOW)
    assert any("Randomized<br>(n = 180)" in a["text"] for a in fig["layout"]["annotations"])


@pytest.mark.parametrize("options", [FLOW, {**FLOW, "box_fill": "tint", "palette": "set2", "box_chars": 18, "line_width": 1.6},
                                     {"step": "Step", "n": "n", "title": "Sample flow", "theme": "dark", "transparent": True}])
def test_flow_diagram_draws_in_every_engine(options):
    draw_everywhere("flow_diagram", sample("attrition"), options)


@pytest.mark.parametrize("gid,sname,options", [("rose", "circadian", ROSE), ("ma_plot", "deseq_results", MA),
                                               ("manhattan", "gwas_small", MAN), ("flow_diagram", "attrition", FLOW)])
@pytest.mark.parametrize("engine", ["matplotlib", "ggplot2", "plotly"])
def test_new_types_export_png_and_pdf(gid, sname, options, engine):
    for fmt, magic in (("png", b"\x89PNG"), ("pdf", b"%PDF")):
        try:
            img, meta = render_graph({"type": gid, "engine": engine, "options": options}, sample(sname), fmt=fmt, dpi=72)
        except AnalysisError as e:
            if engine == "plotly" and "export" in str(e).lower():
                pytest.skip(str(e))
            raise
        assert img.startswith(magic) and len(img) > 2000 and meta["type"] == gid


def test_rose_hints_at_wrong_units():
    _, meta = payload("rose", sample("circadian"), {**ROSE, "units": "degrees"})
    assert "hours of the day" in " ".join(meta["warnings"])
    _, meta = payload("rose", sample("circadian"), ROSE)
    assert "hours of the day" not in " ".join(meta["warnings"])
    _, meta = payload("rose", table({"a": [0.1, 0.5, 1.0, 2.0, 3.0, 6.0]}), {"layout": "wide", "columns": ["a"]})
    assert "radians" in " ".join(meta["warnings"])
