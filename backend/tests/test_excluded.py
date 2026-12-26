"""Values excluded in the data table: wire ``excluded`` lists, the
``show_excluded`` graph option and the ``excluded`` frame drawn by all engines.

Excluded values arrive as null in ``values`` (so nothing computes with them)
plus ``"excluded": [[row, value], ...]`` on the column. Graphs may *show* them
as grey crosses; they must never change a statistic.
"""
from __future__ import annotations

import copy
import json
import re

import numpy as np
import pandas as pd
import pytest

from analysis_ui.core.context import Context
from analysis_ui.core.dataset import excluded_frame, jsonable, to_frame
from analysis_ui.graphs import GRAPHS, render_graph
from analysis_ui.graphs.registry import build_payload

SMALL = {"width": 3.4, "height": 2.8}
A = [9.1, 10.4, None, 11.2, 8.7, 10.9, 9.8, 10.1]
B = [13.2, 14.9, 15.1, 12.8, 14.0, None, 13.7, 15.4]
DATA = {"columns": [
    {"name": "A", "type": "continuous", "values": A, "excluded": [[2, 25.0]]},
    {"name": "B", "type": "continuous", "values": B, "excluded": [[5, 3.5]]},
    {"name": "G", "type": "nominal", "values": ["u"] * 4 + ["v"] * 4},
    {"name": "H", "type": "nominal", "values": ["p", "q", "p", "q", "p", None, "p", "q"]},
    {"name": "X", "type": "continuous", "values": [1, 2, 3, 4, 5, 6, 7, None]},
]}
WIDE = {"layout": "wide", "columns": ["A", "B"]}
LONG = {"layout": "long", "dep": "A", "group": "G"}

CATEGORICAL = ["column_scatter", "column_bar", "box", "violin", "raincloud", "before_after"]
GROUPED = ["grouped_bar", "grouped_box", "grouped_violin", "grouped_points"]
XY = ["xy", "xy_line", "xy_regression", "dose_response"]
G_LONG = {"layout": "long", "dep": "A", "x": "G", "group": "H"}
XY_OPTS = {"x": "X", "y": ["A", "B"]}


def without_key(data: dict) -> dict:
    out = copy.deepcopy(data)
    for c in out["columns"]:
        c.pop("excluded", None)
    return out


def base_options(gid: str) -> dict:
    if gid in GROUPED:
        return dict(G_LONG, **SMALL)
    if gid in XY:                                  # (a 4PL fit of this tiny table is slow: not what is tested here)
        return dict(XY_OPTS, **SMALL, **({"fit": "linear"} if gid == "dose_response" else {}))
    return dict(WIDE, **SMALL)


def payload(gid, options, data=DATA):
    return build_payload({"type": gid, "options": options}, data)


def same_statistics(p1: dict, p2: dict):
    """Everything but the ``excluded`` frame is identical."""
    f1 = {k: v for k, v in p1["frames"].items() if k != "excluded"}
    f2 = {k: v for k, v in p2["frames"].items() if k != "excluded"}
    assert f1.keys() == f2.keys()
    for k in f1:
        pd.testing.assert_frame_equal(f1[k], f2[k])
    assert json.dumps(jsonable(p1["computed"]), sort_keys=True) == json.dumps(jsonable(p2["computed"]), sort_keys=True)


# ------------------------------------------------------------------ dataset
def test_excluded_frame_is_separate_from_the_data():
    df = to_frame(DATA)
    pd.testing.assert_frame_equal(df, to_frame(without_key(DATA)))      # analyses see exactly the same table
    ex = excluded_frame(DATA, df)
    assert list(ex.columns) == ["A", "B"] and len(ex) == len(df)
    assert ex["A"].dropna().to_dict() == {2: 25.0} and ex["B"].dropna().to_dict() == {5: 3.5}
    assert excluded_frame(without_key(DATA), df) is None
    assert Context(df, {}).excluded is None
    assert np.isnan(Context(df, {}, excluded=ex).excluded_values("X")).all()


def test_malformed_excluded_entries_are_ignored():
    data = {"columns": [
        {"name": "A", "type": "continuous", "values": [1, None, 3, None],
         "excluded": [[1, 7], [0, 99], [9, 1], [-1, 1], [3, "x"], [3, None], "junk", [2.5, 1], [3]]},
        {"name": "G", "type": "nominal", "values": ["a", "b", "a", "b"], "excluded": [[1, 5]]},
        {"name": "E", "type": "continuous", "values": [1, 2, 3, 4], "excluded": []},
    ]}
    ex = excluded_frame(data, to_frame(data))
    # row 0 still holds a value, rows 9 / -1 do not exist, "x" / null are not numbers
    assert list(ex.columns) == ["A"] and ex["A"].dropna().to_dict() == {1: 7.0}
    assert excluded_frame({"columns": [{"name": "A", "type": "continuous", "values": [1, None], "excluded": 5}]},
                          pd.DataFrame({"A": [1.0, np.nan]})) is None


# ----------------------------------------------------------- option schema
def test_option_is_offered_where_it_is_drawn():
    have = {gid for gid, d in GRAPHS.items() if any(o["name"] == "show_excluded" for o in d.options)}
    assert have == set(CATEGORICAL + GROUPED + XY + ["bubble", "superplot", "estimation_plot"])
    for gid in have:
        o = next(o for o in GRAPHS[gid].public()["options"] if o["name"] == "show_excluded")
        assert o["type"] == "bool" and o["default"] is False and o["label"] == "Show excluded values"
        assert "grey crosses" in o["help"]


# ------------------------------------------------------------------ payload
@pytest.mark.parametrize("gid", CATEGORICAL + GROUPED + XY)
def test_statistics_do_not_change(gid):
    opts = base_options(gid)
    if gid in CATEGORICAL + GROUPED:
        opts["stat_test"] = "welch"
    if gid in XY:
        opts["fit"] = "linear"
    plain, meta0 = payload(gid, opts, without_key(DATA))
    off, meta1 = payload(gid, opts)
    on, meta2 = payload(gid, dict(opts, show_excluded=True))
    on_nokey, meta3 = payload(gid, dict(opts, show_excluded=True), without_key(DATA))
    for p in (plain, off, on_nokey):
        assert "excluded" not in p["frames"]
        same_statistics(plain, p)
    same_statistics(plain, on)
    n = 1 if gid in GROUPED else 2                 # the grouped cases plot column A only
    assert len(on["frames"]["excluded"]) == n
    note = f"{n} excluded value{'s' if n > 1 else ''} shown as ×; not included in statistics."
    assert meta2["warnings"] == meta0["warnings"] + [note]
    assert meta1["warnings"] == meta0["warnings"] == meta3["warnings"]
    assert meta0["groups"] == meta2["groups"]


def test_excluded_frame_wide_and_long():
    ex = payload("column_bar", dict(WIDE, show_excluded=True))[0]["frames"]["excluded"]
    assert list(ex.columns) == ["value", "group"]
    assert list(zip(ex["value"], ex["group"].astype(str))) == [(25.0, "A"), (3.5, "B")]
    assert list(ex["group"].cat.categories) == ["A", "B"]
    # long: the group comes from the same row
    p, meta = payload("column_bar", dict(LONG, show_excluded=True))
    ex = p["frames"]["excluded"]
    assert list(zip(ex["value"], ex["group"].astype(str))) == [(25.0, "u")]
    assert meta["warnings"][-1] == "1 excluded value shown as ×; not included in statistics."
    # ... and a row without a group is dropped (B's excluded value sits on the row where H is missing)
    assert "excluded" not in payload("box", {"layout": "long", "dep": "B", "group": "H", "show_excluded": True})[0]["frames"]
    # only the plotted columns count
    ex = payload("box", {"layout": "wide", "columns": ["B"], "show_excluded": True})[0]["frames"]["excluded"]
    assert ex["value"].tolist() == [3.5]
    assert "excluded" not in payload("box", {"layout": "wide", "columns": ["X"], "show_excluded": True})[0]["frames"]


def test_excluded_frame_grouped_and_stacked():
    ex = payload("grouped_bar", dict(G_LONG, show_excluded=True))[0]["frames"]["excluded"]
    assert list(ex.columns) == ["value", "x", "group"]
    assert [(v, str(x), str(g)) for v, x, g in ex.itertuples(index=False)] == [(25.0, "u", "p")]
    wide = {"layout": "wide", "label": "G", "columns": ["A", "B"], "show_excluded": True}
    ex = payload("grouped_bar", wide)[0]["frames"]["excluded"]
    assert [(v, str(x), str(g)) for v, x, g in ex.itertuples(index=False)] == [(25.0, "u", "A"), (3.5, "v", "B")]
    p, meta = payload("grouped_bar", dict(wide, position="stack"))       # no place for single values in a stack
    assert "excluded" not in p["frames"] and not meta["warnings"]


def test_excluded_frame_xy():
    p, _ = payload("xy", dict(XY_OPTS, show_excluded=True))
    ex = p["frames"]["excluded"]
    assert list(ex.columns) == ["x", "y", "group"]
    assert [(x, y, str(g)) for x, y, g in ex.itertuples(index=False)] == [(3.0, 25.0, "A"), (6.0, 3.5, "B")]
    # the excluded value is dropped when its X is missing, or cannot be shown on a log axis
    data = copy.deepcopy(DATA)
    data["columns"][0]["values"][7] = None
    data["columns"][0]["excluded"] = [[2, 25.0], [7, -4.0]]
    ex = payload("xy", {"x": "X", "y": ["A"], "show_excluded": True}, data)[0]["frames"]["excluded"]
    assert ex[["x", "y"]].values.tolist() == [[3.0, 25.0]]
    data["columns"][4]["values"][7] = 8
    ex = payload("xy", {"x": "X", "y": ["A"], "show_excluded": True}, data)[0]["frames"]["excluded"]
    assert ex[["x", "y"]].values.tolist() == [[3.0, 25.0], [8.0, -4.0]]
    ex = payload("xy", {"x": "X", "y": ["A"], "show_excluded": True, "y_scale": "log10"}, data)[0]["frames"]["excluded"]
    assert ex[["x", "y"]].values.tolist() == [[3.0, 25.0]]
    # series from a grouping column
    ex = payload("xy", {"x": "X", "y": ["A"], "group": "G", "show_excluded": True})[0]["frames"]["excluded"]
    assert [(x, y, str(g)) for x, y, g in ex.itertuples(index=False)] == [(3.0, 25.0, "u")]


def test_facets_split_the_excluded_frame():
    opts = dict(WIDE, facet="G", show_excluded=True, stat_test="welch")
    p, meta = payload("column_scatter", opts)
    ex = p["frames"]["excluded"]
    assert [(v, str(g), str(f)) for v, g, f in ex[["value", "group", "facet"]].itertuples(index=False)] == \
        [(25.0, "A", "u"), (3.5, "B", "v")]
    assert [w for w in meta["warnings"] if "excluded" in w] == ["2 excluded values shown as ×; not included in statistics."]
    same_statistics(p, payload("column_scatter", dict(opts, show_excluded=False), without_key(DATA))[0])


# ------------------------------------------------------------------ engines
def _render(engine, gid, options, data=DATA) -> bytes:
    svg = render_graph({"type": gid, "engine": engine, "options": options}, data, fmt="svg")[0]
    if engine == "plotly":                          # plotly.js puts a random id into every export
        uid = re.search(rb'id="defs-([0-9a-f]+)"', svg)
        svg = svg.replace(uid.group(1), b"UID") if uid else svg
        svg = re.sub(rb"\btrace[0-9a-f]{6}\b", b"trace", svg)
    return svg


def _check_engine(engine, gid, extra=None):
    opts = dict(base_options(gid), **(extra or {}))
    off = _render(engine, gid, opts)
    on = _render(engine, gid, dict(opts, show_excluded=True))
    assert on.lstrip()[:5] in (b"<?xml", b"<svg ") and on != off
    # nothing changes for requests without the key, or with the option off
    assert _render(engine, gid, dict(opts, show_excluded=True), without_key(DATA)) == off
    if engine == "matplotlib":
        assert _render(engine, gid, opts, without_key(DATA)) == off


MPL_CASES = [(g, None) for g in CATEGORICAL + GROUPED + XY] + [
    ("column_bar", {"flip": True, "stat_test": "welch", "theme": "dark"}),
    ("column_scatter", {"facet": "G"}), ("xy", {"facet": "G"}), ("box", {"y_scale": "log10"})]


@pytest.mark.parametrize("gid,extra", MPL_CASES, ids=[g + ("-opts" if e else "") for g, e in MPL_CASES])
def test_matplotlib_draws_excluded_values(gid, extra):
    if extra and extra.get("theme") and extra["theme"] not in {c["value"] for o in GRAPHS[gid].options
                                                             if o["name"] == "theme" for c in o["choices"]}:
        extra = {k: v for k, v in extra.items() if k != "theme"}
    _check_engine("matplotlib", gid, extra)


def test_matplotlib_axis_range_and_legend():
    from analysis_ui.core.plotstyle import MPL_LOCK
    from analysis_ui.graphs.mpl import DRAWERS
    from analysis_ui.graphs.mpl.base import Plot, build_rc
    from matplotlib import pyplot as plt, rc_context

    def limits(gid, options):
        p = payload(gid, options)[0]
        p.update(format="svg", dpi=100, editable_text=False)
        o = p["options"]
        with MPL_LOCK, rc_context(rc=build_rc(o["_fonts"], o["_theme"], False)):
            plot = Plot(p).begin()
            DRAWERS[p["type"]](plot)
            out = plot.ax.get_xlim(), plot.ax.get_ylim(), [lab for _h, lab in plot.legend_items]
            plt.close(plot.fig)
        return out

    for gid, opts in (("column_bar", WIDE), ("xy", XY_OPTS)):
        _x0, y0, lg0 = limits(gid, opts)
        _x1, y1, lg1 = limits(gid, dict(opts, show_excluded=True))
        assert y0[1] < 25.0 <= y1[1], gid          # the excluded 25 is inside the automatic range
        assert lg0 == lg1                           # ... and adds nothing to the legend


def _figure(gid, options, data=DATA) -> dict:
    from analysis_ui.graphs import plotly_engine as pe
    return pe.figure(payload(gid, options, data)[0])


def _crosses(fig) -> list[dict]:
    return [t for t in fig["data"] if (t.get("marker") or {}).get("symbol") == "x-thin" and t.get("hovertemplate")]


@pytest.mark.parametrize("gid", CATEGORICAL + GROUPED + XY)
def test_plotly_draws_excluded_values(gid):
    opts = base_options(gid)
    off = _figure(gid, opts)
    on = _figure(gid, dict(opts, show_excluded=True))
    assert not _crosses(off)
    marks = _crosses(on)
    assert len(marks) == 1
    t = marks[0]
    assert t["hovertemplate"].startswith("Excluded: ") and not t.get("showlegend")
    assert sorted(t["customdata"]) == ([25.0] if gid in GROUPED else [3.5, 25.0])
    assert t["marker"]["color"].upper() in ("#5B6472", "#D1D5DB")
    bars = [i for i, tr in enumerate(on["data"]) if tr.get("type") == "bar" and not tr.get("showlegend")]
    assert not bars or on["data"].index(t) > max(bars)              # drawn above the bars
    dump = lambda f: json.dumps(f, sort_keys=True, default=str)      # noqa: E731
    assert dump(_figure(gid, dict(opts, show_excluded=True), without_key(DATA))) == dump(off)
    # inside the automatic value range
    if gid not in GROUPED:
        axis = on["layout"]["yaxis"]
        assert axis["range"][0] <= 3.5 and axis["range"][1] >= 25.0
        assert off["layout"]["yaxis"]["range"][1] < 25.0


def test_plotly_flip_and_facets():
    fig = _figure("column_bar", dict(WIDE, flip=True, show_excluded=True))
    t = _crosses(fig)[0]
    assert sorted(t["x"]) == [3.5, 25.0] and sorted(t["customdata"]) == [3.5, 25.0]
    fig = _figure("column_scatter", dict(WIDE, facet="G", show_excluded=True))
    marks = _crosses(fig)
    assert sorted(m["customdata"][0] for m in marks) == [3.5, 25.0]
    assert len({m["yaxis"] for m in marks}) == 2                    # one per panel


def test_plotly_static_svg():
    pytest.importorskip("kaleido")
    from analysis_ui.graphs.plotly_engine import export
    if not export.available():
        pytest.skip("kaleido could not start a browser on this machine")
    _check_engine("plotly", "column_bar")
    _check_engine("plotly", "xy")


# every graph type shares one code path per family in the R engine: a few representatives keep this fast
GG_CASES = [("column_bar", {"stat_test": "welch"}), ("column_scatter", {"facet": "G"}), ("raincloud", {"flip": True}),
            ("grouped_bar", None), ("xy_regression", None), ("xy", {"facet": "G"})]


@pytest.fixture(scope="module")
def ggplot():
    from analysis_ui.core import rbridge
    info = rbridge.r_info()
    if not (info.get("available") and info.get("packages", {}).get("ggplot2")):
        pytest.skip("R with ggplot2 is not available")


@pytest.mark.parametrize("gid,extra", GG_CASES, ids=[g + ("-opts" if e else "") for g, e in GG_CASES])
def test_ggplot_draws_excluded_values(ggplot, gid, extra):
    _check_engine("ggplot2", gid, extra)


# ------------------------------------------------- SuperPlot, estimation plot
SUPER = {"dep": "A", "group": "G", "replicate": "H"}
ESTIMATION = dict(WIDE, resamples=500)


@pytest.mark.parametrize("gid,opts", [("superplot", dict(SUPER, stat_test="welch")), ("estimation_plot", ESTIMATION),
                                      ("estimation_plot", dict(ESTIMATION, est_layout="stacked", effect="median_diff"))])
def test_superplot_and_estimation_statistics_do_not_change(gid, opts):
    plain, meta0 = payload(gid, opts, without_key(DATA))
    off, meta1 = payload(gid, opts)
    on, meta2 = payload(gid, dict(opts, show_excluded=True))
    for p in (plain, off, payload(gid, dict(opts, show_excluded=True), without_key(DATA))[0]):
        assert "excluded" not in p["frames"]
        same_statistics(plain, p)
    same_statistics(plain, on)                      # replicate means, bootstrap, tests: exactly the same numbers
    ex = on["frames"]["excluded"]
    if gid == "superplot":
        assert [(v, str(g), r) for v, g, r in ex[["value", "group", "replicate"]].itertuples(index=False)] == [(25.0, "u", "p")]
        assert 25.0 not in on["frames"]["main"]["value"].tolist()
        assert float(on["frames"]["means"]["value"].max()) < 25.0
        note = "1 excluded value shown as ×; not included in statistics."
    else:
        assert [(v, str(g)) for v, g in ex[["value", "group"]].itertuples(index=False)] == [(25.0, "A"), (3.5, "B")]
        assert list(ex["group"].cat.categories) == ["A", "B"]
        assert on["computed"]["comparisons"] == plain["computed"]["comparisons"]
        note = "2 excluded values shown as ×; not included in statistics."
    assert meta2["warnings"] == meta0["warnings"] + [note] and meta1["warnings"] == meta0["warnings"]


def test_superplot_excluded_rows_need_a_group_a_replicate_and_a_drawable_value():
    data = copy.deepcopy(DATA)
    data["columns"][1]["excluded"] = [[5, 3.5]]                          # row 5 has no replicate label (H is missing)
    p, _ = payload("superplot", dict(SUPER, dep="B", show_excluded=True), data)
    assert "excluded" not in p["frames"]
    data["columns"][0]["excluded"] = [[2, -4.0]]
    p, _ = payload("superplot", dict(SUPER, show_excluded=True, y_scale="log10"), data)
    assert "excluded" not in p["frames"]                                 # −4 cannot be shown on a log axis
    # panels: the excluded value goes to the panel of its row
    p, meta = payload("superplot", dict(SUPER, group="H", replicate="G", facet="G", show_excluded=True))
    ex = p["frames"]["excluded"]
    assert [(v, str(g), str(f)) for v, g, f in ex[["value", "group", "facet"]].itertuples(index=False)] == [(25.0, "p", "u")]
    assert meta["warnings"][-1] == "1 excluded value shown as ×; not included in statistics."


@pytest.mark.parametrize("gid,opts", [("superplot", SUPER), ("superplot", dict(SUPER, flip=True, stat_test="welch")),
                                      ("estimation_plot", ESTIMATION),
                                      ("estimation_plot", dict(ESTIMATION, est_layout="stacked"))])
def test_superplot_and_estimation_draw_excluded_values(gid, opts):
    opts = dict(opts, **SMALL)
    # matplotlib: differs with the option on; unchanged without excluded values or with the option off
    off = _render("matplotlib", gid, opts)
    on = _render("matplotlib", gid, dict(opts, show_excluded=True))
    assert on != off
    assert _render("matplotlib", gid, dict(opts, show_excluded=True), without_key(DATA)) == off
    assert _render("matplotlib", gid, opts, without_key(DATA)) == off
    # Plotly: one cross trace on the raw-data axis, inside the automatic range, not in the legend
    f_off, f_on = _figure(gid, opts), _figure(gid, dict(opts, show_excluded=True))
    assert not _crosses(f_off)
    marks = _crosses(f_on)
    assert len(marks) == 1
    t = marks[0]
    want = [25.0] if gid == "superplot" else [3.5, 25.0]
    assert sorted(t["customdata"]) == want and not t.get("showlegend")
    assert t["xaxis"] == "x" and t["yaxis"] == "y"                      # never on the effect axis
    value_axis = "xaxis" if opts.get("flip") else "yaxis"
    assert f_on["layout"][value_axis]["range"][1] >= 25.0 > f_off["layout"][value_axis]["range"][1]
    dump = lambda f: json.dumps(f, sort_keys=True, default=str)          # noqa: E731
    assert dump(_figure(gid, dict(opts, show_excluded=True), without_key(DATA))) == dump(f_off)
    if gid == "estimation_plot":                                        # the effects are drawn from the same numbers
        effects = lambda f: [tr["hovertext"] for tr in f["data"] if tr.get("hovertext") and "bootstrap" in str(tr["hovertext"][0])]   # noqa: E731
        assert effects(f_on) == effects(f_off) and effects(f_on)


def test_ggplot_draws_excluded_values_of_superplot_and_estimation(ggplot):
    for gid, opts in (("superplot", SUPER), ("estimation_plot", ESTIMATION),
                      ("estimation_plot", dict(ESTIMATION, est_layout="stacked"))):
        opts = dict(opts, **SMALL)
        off = _render("ggplot2", gid, opts)
        assert _render("ggplot2", gid, dict(opts, show_excluded=True)) != off
        assert _render("ggplot2", gid, dict(opts, show_excluded=True), without_key(DATA)) == off
