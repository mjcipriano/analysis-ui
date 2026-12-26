"""Broken (split) axes and zoomed insets.

The decisions are made once in ``graphs/axes.py`` (segment limits, tick
positions, the region an inset magnifies) and stored in the payload options,
so most checks here are numeric checks on the payload; the engines are then
checked for *applying* those numbers (matplotlib and Plotly on their figure
objects, ggplot2 through rendering).
"""
from __future__ import annotations

import json
import re
import warnings

import numpy as np
import pytest

from analysis_ui.graphs import GRAPHS, axes, render_graph
from analysis_ui.graphs.axes import BreakScale
from analysis_ui.graphs.registry import build_payload

SMALL = {"width": 3.6, "height": 3.0}
LOW_A = [7.1, 8.4, 9.0, 6.2, 8.8, 7.7]
LOW_B = [11.5, 12.9, 13.4, 10.8, 12.2, 11.9]
HIGH = [96.0, 104.5, 118.0, 99.2, 110.3, 101.0]
BARS = {"columns": [
    {"name": "Control", "type": "continuous", "values": LOW_A},
    {"name": "Drug", "type": "continuous", "values": LOW_B},
    {"name": "Positive", "type": "continuous", "values": HIGH},
    {"name": "Batch", "type": "nominal", "values": ["a", "b"] * 3},
]}
WIDE = {"layout": "wide", "columns": ["Control", "Drug", "Positive"]}
LONG = {"columns": [
    {"name": "Value", "type": "continuous", "values": LOW_A + LOW_B + HIGH},
    {"name": "Group", "type": "nominal", "values": ["Control"] * 6 + ["Drug"] * 6 + ["Positive"] * 6},
    {"name": "Sex", "type": "nominal", "values": ["f", "m"] * 9},
]}
G_LONG = {"layout": "long", "dep": "Value", "x": "Group", "group": "Sex"}
T = [0, 1, 2, 3, 4, 6, 8, 10, 15, 20, 30, 40, 50, 60]
SIGNAL = [0.5, 22.0, 39.0, 52.5, 63.0, 77.5, 86.0, 91.5, 97.5, 99.0, 100.5, 99.5, 100.0, 100.8]
CTRL = [0.2, 6.5, 12.0, 17.0, 21.5, 29.0, 35.5, 40.0, 48.5, 53.0, 57.5, 59.0, 59.6, 60.1]
CURVE = {"columns": [
    {"name": "Time", "type": "continuous", "values": T},
    {"name": "Signal", "type": "continuous", "values": SIGNAL},
    {"name": "Ctrl", "type": "continuous", "values": CTRL},
    {"name": "Run", "type": "nominal", "values": ["r1", "r2"] * 7},
]}
XY = {"x": "Time", "y": ["Signal", "Ctrl"], "connect": "line"}

CATEGORICAL = ["column_scatter", "column_bar", "box", "violin", "raincloud", "before_after"]
GROUPED = ["grouped_bar", "grouped_box", "grouped_violin", "grouped_points", "interaction_line"]
XY_FAMILY = ["xy", "xy_line", "xy_regression", "dose_response", "bubble"]
BREAK_OPTS = ["{a}_break", "{a}_break_from", "{a}_break_to", "{a}_break_ratio", "{a}_break_style"]
INSET_OPTS = ["inset", "inset_x_from", "inset_x_to", "inset_y_from", "inset_y_to", "inset_position", "inset_size",
              "inset_outline"]


def payload(gid, data, options) -> tuple[dict, dict]:
    return build_payload({"type": gid, "options": options}, data)


def base_case(gid) -> tuple[dict, dict]:
    if gid in GROUPED:
        return LONG, dict(G_LONG)
    if gid in XY_FAMILY:
        return CURVE, dict(XY, **({"fit": "linear", "x_scale": "linear"} if gid == "dose_response" else {}))
    if gid == "superplot":
        return LONG, {"dep": "Value", "group": "Group", "replicate": "Sex"}
    return BARS, dict(WIDE)


def mpl_plot(gid, data, options):
    """The drawn matplotlib ``Plot`` (figure laid out, not saved)."""
    from matplotlib import rc_context

    from analysis_ui.core.plotstyle import MPL_LOCK
    from analysis_ui.graphs.mpl import DRAWERS
    from analysis_ui.graphs.mpl.base import Plot, build_rc
    p = payload(gid, data, options)[0]
    p.update(format="svg", dpi=100, editable_text=False)
    o = p["options"]
    with MPL_LOCK, rc_context(rc=build_rc(o["_fonts"], o["_theme"], False)), warnings.catch_warnings():
        warnings.simplefilter("error")
        plot = Plot(p).begin()
        DRAWERS[p["type"]](plot)
        plot.finish()
        plot.fig.canvas.draw()
    return plot


def mpl_svg(gid, data, options) -> bytes:
    from analysis_ui.core.plotstyle import MPL_LOCK
    from analysis_ui.graphs import mpl
    p = payload(gid, data, options)[0]
    p.update(format="svg", dpi=100, editable_text=False)
    with MPL_LOCK, warnings.catch_warnings():
        warnings.simplefilter("error")
        return mpl.render(p)


def plotly_fig(gid, data, options) -> dict:
    from analysis_ui.graphs import plotly_engine as pe
    p = payload(gid, data, options)[0]
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        fig = pe.figure(p)
    json.dumps(fig, allow_nan=False)
    return fig


def dump(fig) -> str:
    return json.dumps(fig, sort_keys=True, default=str)


@pytest.fixture(scope="module")
def ggplot():
    from analysis_ui.core import rbridge
    info = rbridge.r_info()
    if not (info.get("available") and info.get("packages", {}).get("ggplot2")):
        pytest.skip("R with ggplot2 is not available")


def gg_svg(gid, data, options) -> bytes:
    return render_graph({"type": gid, "engine": "ggplot2", "options": options}, data, fmt="svg")[0]


# ============================================================ option schema
def test_break_and_inset_options_are_offered_where_they_are_drawn():
    def has(gid, name):
        return any(o["name"] == name for o in GRAPHS[gid].options)
    y_break = {g for g in GRAPHS if has(g, "y_break")}
    assert y_break == set(CATEGORICAL + GROUPED + XY_FAMILY + ["superplot"])
    assert {g for g in GRAPHS if has(g, "x_break")} == set(XY_FAMILY)
    assert {g for g in GRAPHS if has(g, "inset")} == set(XY_FAMILY)
    for gid in y_break:
        names = [o["name"] for o in GRAPHS[gid].options]
        for n in BREAK_OPTS:
            assert n.format(a="y") in names, (gid, n)
            assert (n.format(a="x") in names) == (gid in XY_FAMILY)
        for n in INSET_OPTS:
            assert (n in names) == (gid in XY_FAMILY)
    by = {o["name"]: o for o in GRAPHS["xy"].public()["options"]}
    assert by["y_break"]["default"] is False and by["y_break"]["section"] == "Axes"
    assert by["y_break"]["visible"] == {"y_scale": "linear"}             # hidden on log / sqrt axes
    assert by["y_break_from"]["default"] is None and by["y_break_from"]["visible"] == {"y_break": True, "y_scale": "linear"}
    assert by["y_break_ratio"]["min"] == 0.1 and by["y_break_ratio"]["max"] == 0.9
    assert [c["value"] for c in by["x_break_style"]["choices"]] == ["slashes", "gap"]
    assert by["inset"]["default"] is False and by["inset_size"]["default"] == 0.4
    assert [c["value"] for c in by["inset_position"]["choices"]] == ["top_right", "top_left", "bottom_right", "bottom_left"]
    # the help says plainly what a break costs the reader
    text = by["y_break"]["help"]
    assert "hides the true size of a difference" in text and "log scale" in text


def test_nothing_is_added_while_the_options_are_off():
    for gid in ("column_bar", "grouped_bar", "xy", "superplot"):
        data, opts = base_case(gid)
        p0 = payload(gid, data, opts)[0]
        extra = {"y_break": False, "y_break_from": 20, "y_break_to": 80, "y_break_ratio": 0.5}
        if gid == "xy":
            extra.update(x_break=False, x_break_from=5, inset=False, inset_x_from=0, inset_x_to=5)
        p1 = payload(gid, data, dict(opts, **extra))[0]
        for p in (p0, p1):
            assert not any(k in p["options"] for k in ("_y_break", "_x_break", "_inset"))
        assert p0["computed"] == p1["computed"]


# ============================================================== break scale
def test_break_scale_is_piecewise_linear_and_invertible():
    sc = BreakScale({"lo": 0, "from": 20, "to": 90, "hi": 120, "share": 0.6, "gap": 0.04})
    t_a = 0.6 * 0.96
    assert sc.fwd(0) == pytest.approx(0) and sc.fwd(120) == pytest.approx(1)
    assert sc.fwd(20) == pytest.approx(t_a) and sc.fwd(90) == pytest.approx(t_a + 0.04)
    assert sc.fwd(10) == pytest.approx(t_a / 2)                          # linear inside the lower segment
    assert sc.fwd(105) == pytest.approx((t_a + 0.04 + 1) / 2)            # ... and inside the upper one
    assert sc.fwd(55) == pytest.approx(t_a + 0.02)                       # the omitted range is squeezed into the gap
    assert sc.fwd(-10) == pytest.approx(-t_a / 2) and sc.fwd(135) > 1    # both ends continue linearly
    v = np.linspace(-30, 160, 400)
    t = sc.fwd(v)
    assert (np.diff(t) > 0).all()
    assert np.allclose(sc.inv(t), v)
    # the lower segment gets `share` of the drawn axis (the gap excluded)
    assert (sc.fwd(20) - sc.fwd(0)) / (1 - 0.04) == pytest.approx(0.6)


def test_split_polyline_adds_vertices_on_both_edges():
    sc = BreakScale({"lo": 0, "from": 20, "to": 80, "hi": 100, "share": 0.5})
    x, y, src = axes.split_polyline([0, 10, 20], [10, 100, 90], by=sc)
    assert src.tolist() == [0, -1, -1, 1, 2]
    assert y.tolist() == pytest.approx([10, 20, 80, 100, 90])
    assert x.tolist() == pytest.approx([0, 10 / 9, 70 / 9, 10, 20])      # on the straight line in data space
    # nothing to do: no crossing, an end exactly on an edge, NaN gaps
    for xs, ys in (([0, 1], [5, 15]), ([0, 1], [20, 80]), ([0, 1, 2], [5, np.nan, 95])):
        assert len(axes.split_polyline(xs, ys, by=sc)[0]) == len(xs)
    # the other axis is logarithmic: the new vertex lies on the line as it is drawn
    x, y, _ = axes.split_polyline([1, 100], [0, 100], by=sc, fx=np.log10, ix=lambda t: 10.0 ** t)
    assert y.tolist() == pytest.approx([0, 20, 80, 100]) and x.tolist() == pytest.approx([1, 10 ** 0.4, 10 ** 1.6, 100])
    # both axes broken
    sx = BreakScale({"lo": 0, "from": 2, "to": 8, "hi": 10, "share": 0.5})
    x, y, src = axes.split_polyline([0, 10], [0, 100], bx=sx, by=sc)
    assert sorted(x.tolist()) == pytest.approx([0, 2, 8, 10]) and (src == -1).sum() == 2    # x = 2 ↔ y = 20, x = 8 ↔ y = 80


# ======================================================== resolving a break
def test_automatic_break_cuts_across_the_widest_gap():
    p, meta = payload("column_bar", BARS, dict(WIDE, y_break=True))
    b = p["options"]["_y_break"]
    assert b["auto"] is True and b["style"] == "slashes" and b["gap"] == axes.GAP and b["hidden"] == 0
    assert b["lo"] == 0.0                                                # bars start at zero
    summ = p["frames"]["summary"]
    low_top = max(max(LOW_A + LOW_B), float(summ["hi"].iloc[:2].max()))
    assert low_top < b["from"] < b["to"] < min(HIGH)                     # nothing that is drawn is cut away
    assert b["hi"] == pytest.approx(max(HIGH))
    assert b["from"] == 20 and b["to"] == 80                             # tidy numbers
    assert 0.6 < b["share"] <= 0.7                                       # most values lie below the break
    assert meta["warnings"] == ["The Y axis is broken: 20 to 80 is left out, so distances across the break "
                                "are not to scale."]


def test_ticks_are_computed_per_segment():
    b = payload("column_bar", BARS, dict(WIDE, y_break=True))[0]["options"]["_y_break"]
    ticks = b["ticks"]
    assert ticks == sorted(ticks) and len(set(ticks)) == len(ticks)
    assert not [t for t in ticks if b["from"] < t < b["to"]]             # no tick inside the omitted range
    lower = [t for t in ticks if b["lo"] <= t <= b["from"]]
    upper = [t for t in ticks if b["to"] <= t <= b["hi"]]
    assert len(lower) >= 2 and len(upper) >= 2
    step_l, step_u = np.diff(lower), np.diff(upper)
    assert np.allclose(step_l, step_l[0]) and np.allclose(step_u, step_u[0])
    assert step_l[0] == 5 and step_u[0] == 10                            # each segment has its own 1-2-5 step
    assert max(ticks) > b["hi"]                                          # an extended axis (brackets) keeps its ticks
    # the tick interval option applies to both segments where it gives a sensible number of ticks
    t2 = payload("column_bar", BARS, dict(WIDE, y_break=True, y_tick_step=4))[0]["options"]["_y_break"]["ticks"]
    assert [t for t in t2 if 0 <= t <= 20] == [0, 4, 8, 12, 16, 20]
    assert all(t % 4 == 0 for t in t2 if t >= 80) and len([t for t in t2 if 80 <= t <= 118]) == 9
    # labels on both sides of the gap never collide
    sc = BreakScale(b)
    gaps = np.diff([float(sc.fwd(t)) for t in ticks])
    assert gaps.min() >= 0.05


def test_explicit_break_ratio_and_style():
    opts = dict(WIDE, y_break=True, y_break_from=25, y_break_to=85, y_break_ratio=0.4, y_break_style="gap")
    p, meta = payload("column_scatter", BARS, opts)
    b = p["options"]["_y_break"]
    assert (b["from"], b["to"], b["share"], b["style"], b["auto"]) == (25.0, 85.0, 0.4, "gap", False)
    assert b["lo"] == pytest.approx(min(LOW_A))                          # a scatter plot does not start at zero
    # user axis limits set the outer ends of the segments
    b = payload("column_scatter", BARS, dict(opts, y_min=5, y_max=130))[0]["options"]["_y_break"]
    assert (b["lo"], b["hi"]) == (5.0, 130.0)
    # one edge given: the other one comes from the data
    b = payload("column_scatter", BARS, dict(WIDE, y_break=True, y_break_from=30))[0]["options"]["_y_break"]
    assert b["from"] == 30.0 and 30 < b["to"] < min(HIGH) and b["auto"] is True
    b = payload("column_scatter", BARS, dict(WIDE, y_break=True, y_break_to=70))[0]["options"]["_y_break"]
    assert b["to"] == 70.0 and max(LOW_B) < b["from"] < 70
    # the ratio is clamped to a drawable range
    b = payload("column_scatter", BARS, dict(opts, y_break_ratio=0.9))[0]["options"]["_y_break"]
    assert b["share"] == 0.9


def test_values_inside_the_omitted_range_are_counted_and_reported():
    p, meta = payload("xy", CURVE, dict(XY, y_break=True, y_break_from=30, y_break_to=90))
    b = p["options"]["_y_break"]
    inside = sum(30 < v < 90 for v in SIGNAL + CTRL)
    assert b["hidden"] == inside > 0
    assert meta["warnings"][-1] == f"{inside} plotted values lie inside the omitted part of the Y axis and are not shown."
    assert meta["warnings"][-2].startswith("The Y axis is broken: 30 to 90 is left out")


def test_x_axis_break_of_xy_graphs():
    p, meta = payload("xy", CURVE, dict(XY, x_break=True, x_break_from=11, x_break_to=28))
    b = p["options"]["_x_break"]
    assert "_y_break" not in p["options"]
    assert (b["lo"], b["from"], b["to"], b["hi"]) == (0.0, 11.0, 28.0, 60.0)
    assert b["hidden"] == 2 * sum(11 < t < 28 for t in T)                # two series
    assert not [t for t in b["ticks"] if 11 < t < 28]
    assert meta["warnings"][0].startswith("The X axis is broken: 11 to 28 is left out")
    # both axes can be broken at once
    o = payload("xy", CURVE, dict(XY, x_break=True, x_break_from=11, x_break_to=28, y_break=True, y_break_from=62,
                                  y_break_to=75))[0]["options"]
    assert o["_x_break"]["from"] == 11 and o["_y_break"]["from"] == 62


@pytest.mark.parametrize("gid", CATEGORICAL + GROUPED + XY_FAMILY + ["superplot"])
def test_every_type_with_the_option_resolves_a_break(gid):
    data, opts = base_case(gid)
    p, meta = payload(gid, data, dict(opts, y_break=True, y_break_from=30, y_break_to=90))
    b = p["options"]["_y_break"]
    assert b["from"] == 30 and b["to"] == 90 and b["lo"] < 30 and b["hi"] > 90
    assert (b["lo"] == 0.0) == (gid in ("column_bar", "grouped_bar"))


UNAVAILABLE = [
    ("column_bar", {"y_scale": "log10"}, "only available on a linear axis"),
    ("column_bar", {"y_scale": "sqrt"}, "only available on a linear axis"),
    ("column_bar", {"facet": "Batch"}, "not available when the graph is split into panels"),
    ("grouped_bar", {"position": "stack"}, "not available for stacked bars"),
    ("column_bar", {"y_break_from": 80, "y_break_to": 30}, "must end above where it starts"),
    ("column_bar", {"y_break_from": 150, "y_break_to": 200}, "must lie inside the plotted range"),
    ("xy", {"x_break": True, "y_break": False, "x_scale": "log2", "x_min": 0.5}, "The X axis break is only available"),
]


@pytest.mark.parametrize("gid,extra,message", UNAVAILABLE, ids=[f"{g}-{list(e)[0]}" for g, e, _ in UNAVAILABLE])
def test_unavailable_combinations_say_so_and_still_draw(gid, extra, message):
    data, opts = base_case(gid)
    opts = {**opts, "y_break": True, **extra, **SMALL}
    p, meta = payload(gid, data, opts)
    assert "_y_break" not in p["options"] and "_x_break" not in p["options"]
    assert any(message in w for w in meta["warnings"]), meta["warnings"]
    off = {k: v for k, v in opts.items() if not k.endswith("_break")}
    assert mpl_svg(gid, data, opts) == mpl_svg(gid, data, off)           # drawn exactly like the unbroken graph
    assert dump(plotly_fig(gid, data, opts)) == dump(plotly_fig(gid, data, off))


def test_no_clear_gap_in_the_data():
    even = {"columns": [{"name": "A", "type": "continuous", "values": [1, 2, 3, 4, 5]},
                        {"name": "B", "type": "continuous", "values": [3, 4, 5, 6, 7]}]}
    p, meta = payload("column_scatter", even, {"layout": "wide", "columns": ["A", "B"], "y_break": True})
    assert "_y_break" not in p["options"]
    assert meta["warnings"] == ["The data leave no clear gap on the Y axis to break across; "
                                "type the range to leave out (“Break from” and “to”)."]
    assert axes.find_break(np.array([1.0, 2, 3, 4, 5]), 1, 5) is None
    assert axes.find_break(np.array([1.0, 2, 3, 40, 41]), 1, 41) == (5.0, 35.0)


# ===================================================== engines: broken axis
def _on_axis(fig, axis="y"):
    return [t for t in fig["data"] if t.get(axis + "axis") == axis and t.get(axis) and t[axis][0] is not None]


def test_plotly_places_every_element_in_its_segment():
    opts = dict(WIDE, y_break=True, stat_test="welch", **SMALL)
    b = payload("column_bar", BARS, opts)[0]["options"]["_y_break"]
    sc = BreakScale(b)
    t_a, t_b = float(sc.fwd(b["from"])), float(sc.fwd(b["to"]))
    fig = plotly_fig("column_bar", BARS, opts)
    ax = fig["layout"]["yaxis"]
    assert ax["type"] == "linear" and ax["fixedrange"] is True
    assert ax["range"][0] == pytest.approx(0.0) and ax["range"][1] > 1.0  # extended above `hi` for the brackets
    shown = [float(v) for v in ax["ticktext"]]
    assert shown == [t for t in b["ticks"] if 0 <= t <= shown[-1]] and len(shown) >= 6
    assert ax["tickvals"] == pytest.approx([float(sc.fwd(t)) for t in shown])
    # bars: all start at zero; the two low ones end in the lower segment, the tall one crosses the break
    bars = [t for t in fig["data"] if t["type"] == "bar" and t["y"][0] is not None]
    tops = sorted(t["y"][0] + t["base"][0] for t in bars)
    assert [t["base"][0] for t in bars] == pytest.approx([0.0] * 3)
    means = sorted(float(np.mean(v)) for v in (LOW_A, LOW_B, HIGH))
    assert tops == pytest.approx([float(sc.fwd(m)) for m in means])
    assert tops[0] < tops[1] < t_a and tops[2] > t_b
    # points: the same transform; hover texts keep the original numbers
    pts = [t for t in fig["data"] if t.get("mode") == "markers" and t.get("hovertemplate") and "customdata" in t
           and len(t["y"]) == 6]
    assert len(pts) == 3
    for t in pts:
        raw = [row[-1] if isinstance(row, list) else row for row in t["customdata"]]
        assert t["y"] == pytest.approx([float(sc.fwd(v)) for v in raw])
        assert all(v < t_a for v in t["y"]) or all(v > t_b for v in t["y"])
    # the gap band covers exactly the omitted range, above the bars and below the brackets
    band = [t for t in fig["data"] if t.get("fill") == "toself" and t.get("fillcolor") == "#FFFFFF"
            and sorted(set(t["y"])) == pytest.approx([t_a, t_b])]
    assert len(band) == 1
    i_band = fig["data"].index(band[0])
    assert i_band > max(fig["data"].index(t) for t in bars + pts)
    lines_above = [t for t in fig["data"][i_band + 1:] if t.get("mode") == "lines" and t.get("x")]
    assert lines_above and max(v for t in lines_above for v in t["y"] if v is not None) > 1.0      # the brackets
    # the axis line is cut open and carries two slashes (paper coordinates)
    paper = [s for s in fig["layout"]["shapes"] if s["xref"] == "paper" and s["type"] == "line"]
    assert len(paper) == 3
    dom = ax["domain"]
    y_a = dom[0] + (t_a - ax["range"][0]) / (ax["range"][1] - ax["range"][0]) * (dom[1] - dom[0])
    cut = next(s for s in paper if s["x0"] == s["x1"])
    assert cut["y0"] == pytest.approx(y_a, abs=1e-6) and cut["line"]["color"] == "#FFFFFF"
    gap_only = plotly_fig("column_bar", BARS, dict(opts, y_break_style="gap"))
    assert len([s for s in gap_only["layout"]["shapes"] if s["xref"] == "paper" and s["type"] == "line"]) == 1


def test_plotly_lines_are_interrupted_at_both_edges():
    opts = dict(XY, y=["Signal"], y_break=True, y_break_from=30, y_break_to=90, show_points=False, **SMALL)
    sc = BreakScale(payload("xy", CURVE, opts)[0]["options"]["_y_break"])
    t_a, t_b = float(sc.fwd(30)), float(sc.fwd(90))
    fig = plotly_fig("xy", CURVE, opts)
    line = next(t for t in fig["data"] if t.get("mode") == "lines" and t.get("fill") is None and len(t["x"]) > 10)
    assert len(line["x"]) == len(T) + 2                                  # one new vertex on each edge
    ys = line["y"]
    i, j = ys.index(pytest.approx(t_a)), ys.index(pytest.approx(t_b))
    # the new vertices lie on the original segments (linear interpolation in data units)
    x_a = np.interp(30, SIGNAL, T)
    x_b = np.interp(90, SIGNAL, T)
    assert line["x"][i] == pytest.approx(x_a) and line["x"][j] == pytest.approx(x_b)
    # error bars are re-expressed in axis units and keep their ends
    e_opts = dict(opts, xy_mode="summary", error="range", x="Run", y=["Signal"])
    data = {"columns": [{"name": "Run", "type": "continuous", "values": [1, 1, 2, 2]},
                        {"name": "Signal", "type": "continuous", "values": [10, 20, 95, 105]}]}
    fig = plotly_fig("xy", data, e_opts)
    tr = next(t for t in fig["data"] if t.get("error_y"))
    sc2 = BreakScale(payload("xy", data, e_opts)[0]["options"]["_y_break"])
    assert tr["y"] == pytest.approx([float(sc2.fwd(15)), float(sc2.fwd(100))])
    assert [y + e for y, e in zip(tr["y"], tr["error_y"]["array"])] == pytest.approx([float(sc2.fwd(20)), float(sc2.fwd(105))])
    assert [y - e for y, e in zip(tr["y"], tr["error_y"]["arrayminus"])] == pytest.approx([float(sc2.fwd(10)), float(sc2.fwd(95))])


def test_plotly_flipped_and_x_breaks():
    fig = plotly_fig("column_bar", BARS, dict(WIDE, y_break=True, flip=True, **SMALL))
    assert fig["layout"]["xaxis"]["fixedrange"] is True and "ticktext" in fig["layout"]["xaxis"]
    assert fig["layout"]["yaxis"]["fixedrange"] is False
    fig = plotly_fig("xy", CURVE, dict(XY, x_break=True, x_break_from=11, x_break_to=28, **SMALL))
    assert fig["layout"]["xaxis"]["fixedrange"] is True and fig["layout"]["yaxis"]["fixedrange"] is False
    assert [float(v) for v in fig["layout"]["xaxis"]["ticktext"]][:3] == [0.0, 5.0, 10.0]


def test_matplotlib_axis_scale_ticks_and_band():
    from matplotlib.collections import LineCollection
    from matplotlib.patches import Rectangle
    opts = dict(WIDE, y_break=True, stat_test="welch", **SMALL)
    b = payload("column_bar", BARS, opts)[0]["options"]["_y_break"]
    plot = mpl_plot("column_bar", BARS, opts)
    ax = plot.ax
    assert ax.get_yscale() == "function"
    lo, hi = ax.get_ylim()
    assert lo == pytest.approx(0.0) and hi > b["hi"]
    assert [t for t in ax.get_yticks() if lo <= t <= hi] == [t for t in b["ticks"] if lo <= t <= hi]
    # positions on the canvas follow the payload's scale: the gap takes `gap` of the axis in [lo, hi]
    sc = BreakScale(b)
    y_px = lambda v: ax.transData.transform((0, v))[1]                   # noqa: E731
    h = y_px(b["hi"]) - y_px(b["lo"])
    assert (y_px(b["to"]) - y_px(b["from"])) / h == pytest.approx(b["gap"], abs=1e-6)
    assert (y_px(b["from"]) - y_px(b["lo"])) / h == pytest.approx(float(sc.fwd(b["from"])), abs=1e-6)
    for v in (5.0, 12.5, 95.0, 118.0):
        assert (y_px(v) - y_px(b["lo"])) / h == pytest.approx(float(sc.fwd(v)), abs=1e-6)
    # the band over the omitted range sits above bars and points, below the brackets
    band = [a for a in ax.get_children() if isinstance(a, Rectangle) and a.get_height() == b["to"] - b["from"]]
    assert len(band) == 1 and band[0].get_y() == b["from"]
    bars = [p for p in ax.patches if p not in band]
    assert len(bars) == 3 and all(band[0].get_zorder() > p.get_zorder() for p in bars)
    assert sorted(p.get_height() for p in bars)[-1] > b["to"]            # the tall bar runs through both segments
    brackets = [c for c in ax.collections if isinstance(c, LineCollection) and c.get_zorder() > band[0].get_zorder()]
    assert brackets
    # an unbroken graph keeps a plain linear axis
    assert mpl_plot("column_bar", BARS, dict(WIDE, **SMALL)).ax.get_yscale() == "linear"


def test_matplotlib_lines_get_vertices_on_the_break_edges():
    opts = dict(XY, y=["Signal"], y_break=True, y_break_from=30, y_break_to=90, **SMALL)
    plot = mpl_plot("xy", CURVE, opts)
    line = next(ln for ln in plot.ax.lines if len(ln.get_xdata()) > 10)
    assert len(line.get_xdata()) == len(T) + 2
    y = list(line.get_ydata())
    assert 30.0 in [round(v, 9) for v in y] and 90.0 in [round(v, 9) for v in y]
    assert line.get_xdata()[y.index(pytest.approx(30.0))] == pytest.approx(np.interp(30, SIGNAL, T))
    # flipped categorical graph: the value axis is horizontal, so is the break
    plot = mpl_plot("column_scatter", BARS, dict(WIDE, y_break=True, flip=True, **SMALL))
    assert plot.ax.get_xscale() == "function" and plot.ax.get_yscale() == "linear"


ON_OFF = [
    ("column_bar", {"y_break": True, "stat_test": "welch"}),
    ("column_bar", {"y_break": True, "flip": True, "theme": "dark", "y_break_style": "gap"}),
    ("box", {"y_break": True, "show_points": True, "frame": "box"}),
    ("violin", {"y_break": True, "frame": "none"}),
    ("before_after", {"y_break": True, "y_break_from": 30, "y_break_to": 90}),
    ("grouped_bar", {"y_break": True}),
    ("interaction_line", {"y_break": True, "y_break_from": 30, "y_break_to": 90}),
    ("superplot", {"y_break": True, "y_break_from": 30, "y_break_to": 90}),
    ("xy", {"y_break": True, "y_break_from": 62, "y_break_to": 75}),
    ("xy", {"x_break": True, "x_break_from": 11, "x_break_to": 28, "xy_mode": "summary"}),
    ("xy_regression", {"x_break": True, "x_break_from": 11, "x_break_to": 28, "y_break": True, "y_break_from": 62,
                       "y_break_to": 75}),
    ("dose_response", {"y_break": True, "y_break_from": 62, "y_break_to": 75, "x_scale": "log10", "x_min": 0.5}),
    ("xy", {"inset": True, "inset_x_from": 0, "inset_x_to": 8, "inset_position": "bottom_right"}),
    ("xy_regression", {"inset": True, "inset_y_from": 90, "inset_y_to": 102, "inset_outline": False,
                       "inset_position": "top_left", "inset_size": 0.3}),
    ("bubble", {"inset": True, "inset_x_from": 0, "inset_x_to": 8, "size": "Ctrl", "y": ["Signal"]}),
]
ON_OFF_IDS = [f"{g}-{'-'.join(k for k in e if k in ('y_break', 'x_break', 'inset', 'flip'))}-{i}"
              for i, (g, e) in enumerate(ON_OFF)]


def _on_off(gid, extra):
    data, opts = base_case(gid)
    opts.update(SMALL)
    on = dict(opts, **extra)
    switches = {k: False for k in ("y_break", "x_break", "inset") if extra.get(k)}
    off = dict(on, **switches)                                           # the detail options stay set
    plain = {k: v for k, v in on.items() if not (k.startswith(("y_break", "x_break", "inset")))}
    return data, on, off, plain


@pytest.mark.parametrize("gid,extra", ON_OFF, ids=ON_OFF_IDS)
def test_matplotlib_draws_with_the_option_and_is_unchanged_without(gid, extra):
    data, on, off, plain = _on_off(gid, extra)
    a, b, c = mpl_svg(gid, data, on), mpl_svg(gid, data, off), mpl_svg(gid, data, plain)
    assert a.lstrip().startswith(b"<?xml") and len(a) > 3000
    assert a != b and b == c                                             # switched off: byte-identical to a plain graph


@pytest.mark.parametrize("gid,extra", ON_OFF, ids=ON_OFF_IDS)
def test_plotly_draws_with_the_option_and_is_unchanged_without(gid, extra):
    data, on, off, plain = _on_off(gid, extra)
    a, b, c = plotly_fig(gid, data, on), plotly_fig(gid, data, off), plotly_fig(gid, data, plain)
    assert dump(a) != dump(b) and dump(b) == dump(c)
    assert a["layout"]["width"] == round(3.6 * 96)


GG = [ON_OFF[i] for i in (0, 1, 2, 4, 5, 8, 9, 11, 12, 13)]


@pytest.mark.parametrize("gid,extra", GG, ids=[ON_OFF_IDS[ON_OFF.index(c)] for c in GG])
def test_ggplot_draws_with_the_option_and_is_unchanged_without(ggplot, gid, extra):
    data, on, off, plain = _on_off(gid, extra)
    a, b, c = gg_svg(gid, data, on), gg_svg(gid, data, off), gg_svg(gid, data, plain)
    assert a.rstrip().endswith(b"</svg>") and len(a) > 3000
    assert a != b and b == c


def test_plotly_static_export_of_a_broken_axis_and_an_inset():
    pytest.importorskip("kaleido")
    from analysis_ui.graphs.plotly_engine import export
    if not export.available():
        pytest.skip("kaleido could not start a browser on this machine")

    def svg(gid, data, options):
        out = render_graph({"type": gid, "engine": "plotly", "options": options}, data, fmt="svg")[0]
        uid = re.search(rb'id="defs-([0-9a-f]+)"', out)
        out = out.replace(uid.group(1), b"UID") if uid else out
        return re.sub(rb"\btrace[0-9a-f]{6}\b", b"trace", out)
    for gid, extra in (ON_OFF[0], ON_OFF[12]):
        data, on, off, plain = _on_off(gid, extra)
        a, b, c = svg(gid, data, on), svg(gid, data, off), svg(gid, data, plain)
        assert b"<svg" in a[:200] and a != b and b == c


# ==================================================================== inset
def test_inset_region_from_an_x_range():
    p, meta = payload("xy", CURVE, dict(XY, inset=True, inset_x_from=0, inset_x_to=8))
    ins = p["options"]["_inset"]
    assert not meta["warnings"]
    assert ins["x"] == [0.0, 8.0]
    inside = [(t, v) for t, s, c in zip(T, SIGNAL, CTRL) if t <= 8 for v in (s, c)]
    vals = [v for _, v in inside]
    pad = 0.08 * (max(vals) - min(vals))
    assert ins["y"] == pytest.approx([min(vals) - pad, max(vals) + pad])  # spans the points in the X range, padded
    assert ins["n_points"] == len(inside) == 14
    assert ins["position"] == "top_right" and ins["size"] == 0.4 and ins["outline"] is True
    assert ins["box"] == pytest.approx([0.56, 0.56, 0.96, 0.96])
    assert all(0 <= t <= 8 for t in ins["x_ticks"]) and len(ins["x_ticks"]) >= 2
    assert all(ins["y"][0] <= t <= ins["y"][1] for t in ins["y_ticks"]) and len(ins["y_ticks"]) >= 2


def test_inset_region_options():
    # a Y range alone: X spans the points that fall inside it
    ins = payload("xy", CURVE, dict(XY, inset=True, inset_y_from=95, inset_y_to=102))[0]["options"]["_inset"]
    ts = [t for t, s in zip(T, SIGNAL) if 95 <= s <= 102]
    assert ins["y"] == [95.0, 102.0] and ins["n_points"] == len(ts)
    pad = 0.08 * (max(ts) - min(ts))
    assert ins["x"] == pytest.approx([min(ts) - pad, max(ts) + pad])
    # all four limits; reversed limits are put in order; position and size
    ins = payload("xy", CURVE, dict(XY, inset=True, inset_x_from=20, inset_x_to=5, inset_y_from=20, inset_y_to=60,
                                    inset_position="bottom_left", inset_size=0.3, inset_outline=False))[0]["options"]["_inset"]
    assert ins["x"] == [5.0, 20.0] and ins["y"] == [20.0, 60.0] and ins["outline"] is False
    assert ins["n_points"] == sum(5 <= t <= 20 and 20 <= v <= 60 for t, s, c in zip(T, SIGNAL, CTRL) for v in (s, c))
    assert ins["box"] == pytest.approx([0.13, 0.13, 0.43, 0.43])          # room for its tick labels left and below
    assert ins["x_ticks"] == [5.0, 10.0, 15.0, 20.0] and ins["y_ticks"] == [20.0, 40.0, 60.0]
    assert payload("xy", CURVE, dict(XY, inset=True, inset_x_from=0, inset_x_to=8, inset_size=5))[0]["options"]["_inset"]["size"] == 0.7
    # fitted curves count for the free axis; a log axis gets decade (or 1-2-5) ticks
    o = dict(XY, y=["Signal"], fit="linear", x_scale="log10", inset=True, inset_x_from=1, inset_x_to=100)
    p = payload("xy", CURVE, o)[0]
    ins = p["options"]["_inset"]
    assert ins["x_ticks"] == [1.0, 10.0, 100.0]
    fit = p["frames"]["fit"]
    assert ins["y"][0] < min(float(fit["y"].min()), min(SIGNAL[1:])) and ins["y"][1] > max(SIGNAL)


INSET_NOTES = [
    ({}, "Inset: type the X range (or the Y range) of the region to magnify."),
    ({"inset_x_from": 200, "inset_x_to": 300}, "Inset: there are no points in the chosen X range."),
    ({"inset_x_from": 3, "inset_x_to": 3}, "Inset: the X range 3 to 3 cannot be shown."),
    ({"inset_x_from": 0, "inset_x_to": 8, "x_scale": "log10"}, "Inset: the X range 0 to 8 cannot be shown on a log axis."),
    ({"inset_x_from": 0, "inset_x_to": 8, "facet": "Run"}, "The inset is not available when the graph is split into panels; it was not drawn."),
    ({"inset_x_from": 0, "inset_x_to": 8, "y_break": True, "y_break_from": 62, "y_break_to": 75},
     "The inset is not drawn together with a broken axis."),
]


@pytest.mark.parametrize("extra,note", INSET_NOTES, ids=[str(i) for i in range(len(INSET_NOTES))])
def test_inset_that_cannot_be_drawn_says_why(extra, note):
    opts = dict(XY, inset=True, **extra, **SMALL)
    p, meta = payload("xy", CURVE, opts)
    assert "_inset" not in p["options"] and note in meta["warnings"]
    off = dict(opts, inset=False)
    assert mpl_svg("xy", CURVE, opts) == mpl_svg("xy", CURVE, off)
    assert dump(plotly_fig("xy", CURVE, opts)) == dump(plotly_fig("xy", CURVE, off))


def test_inset_connectors_never_cross_the_rectangles():
    box = (0.56, 0.56, 0.96, 0.96)
    # region at the bottom left of the panel, inset at the top right: upper-left and lower-right corners
    assert axes.connectors((0.0, 0.0, 0.2, 0.3), box) == [((0.0, 0.3), (0.56, 0.96)), ((0.2, 0.0), (0.96, 0.56))]
    # region left of the inset at the same height: the two right-hand corners ... of the region to the left ones? no:
    pairs = axes.connectors((0.1, 0.6, 0.3, 0.9), box)
    assert len(pairs) == 2
    for (x0, y0), (x1, y1) in pairs:
        assert (x0, y0) in ((0.1, 0.6), (0.1, 0.9), (0.3, 0.6), (0.3, 0.9))
        assert (x1, y1) in ((0.56, 0.56), (0.56, 0.96), (0.96, 0.56), (0.96, 0.96))
    # every placement gives exactly two lines
    for rect in ((0.0, 0.7, 0.2, 0.9), (0.7, 0.0, 0.9, 0.2), (0.3, 0.1, 0.5, 0.4)):
        assert len(axes.connectors(rect, box)) == 2


def test_matplotlib_inset_redraws_the_series_in_the_region():
    from matplotlib.patches import ConnectionPatch
    opts = dict(XY, inset=True, inset_x_from=0, inset_x_to=8, inset_position="bottom_right", **SMALL)
    ins = payload("xy", CURVE, opts)[0]["options"]["_inset"]
    plot = mpl_plot("xy", CURVE, opts)
    main = plot.ax
    assert plot.axes == [main]                                           # the inset is not part of the layout
    child = [a for a in main.child_axes]
    assert len(child) == 1
    iax = child[0]
    assert list(iax.get_xlim()) == ins["x"] and list(iax.get_ylim()) == pytest.approx(ins["y"])
    assert list(iax.get_xticks()) == ins["x_ticks"] and list(iax.get_yticks()) == ins["y_ticks"]
    assert iax.get_xlabel() == "" and iax.get_ylabel() == ""
    assert len(iax.lines) == len(main.lines) == 2                        # the same two series
    assert len(iax.collections) == len(main.collections)
    # where the payload says, as a fraction of the main panel
    mb, ib = main.get_position(), iax.get_position()
    got = [(ib.x0 - mb.x0) / mb.width, (ib.y0 - mb.y0) / mb.height, (ib.x1 - mb.x0) / mb.width, (ib.y1 - mb.y0) / mb.height]
    assert got == pytest.approx(ins["box"], abs=1e-6)
    assert len([a for a in main.get_children() if isinstance(a, ConnectionPatch)]) == 2
    assert [lab for _h, lab in plot.legend_items] == ["Signal", "Ctrl"]  # the legend is not doubled
    plain = mpl_plot("xy", CURVE, dict(opts, inset_outline=False))
    assert not [a for a in plain.ax.get_children() if isinstance(a, ConnectionPatch)]
    assert main.get_xlim() == plain.ax.get_xlim() and main.get_ylim() == mpl_plot("xy", CURVE, dict(XY, **SMALL)).ax.get_ylim()


def test_plotly_inset_is_a_second_pair_of_axes():
    opts = dict(XY, inset=True, inset_x_from=0, inset_x_to=8, inset_position="bottom_right", **SMALL)
    ins = payload("xy", CURVE, opts)[0]["options"]["_inset"]
    fig = plotly_fig("xy", CURVE, opts)
    plain = plotly_fig("xy", CURVE, dict(XY, **SMALL))
    lay = fig["layout"]
    assert lay["xaxis2"]["range"] == ins["x"] and lay["yaxis2"]["range"] == pytest.approx(ins["y"])
    assert lay["xaxis2"]["tickvals"] == ins["x_ticks"] and lay["yaxis2"]["tickvals"] == ins["y_ticks"]
    assert lay["xaxis2"]["mirror"] is True and "title" not in lay["xaxis2"]
    for a, k0, k1 in (("x", 0, 2), ("y", 1, 3)):                        # inside the main panel, where the payload says
        m, i = lay[a + "axis"]["domain"], lay[a + "axis2"]["domain"]
        assert (i[0] - m[0]) / (m[1] - m[0]) == pytest.approx(ins["box"][k0], abs=1e-3)
        assert (i[1] - m[0]) / (m[1] - m[0]) == pytest.approx(ins["box"][k1], abs=1e-3)
    assert lay["xaxis"]["range"] == plain["layout"]["xaxis"]["range"]    # the main graph is untouched
    main = [t for t in fig["data"] if t.get("xaxis") == "x" and t.get("x") != [None]]
    inset = [t for t in fig["data"] if t.get("xaxis") == "x2"]
    assert len(main) == len(inset) == len([t for t in plain["data"] if t.get("x") != [None]])
    assert all(t["yaxis"] == "y2" and not t.get("showlegend") for t in inset)
    assert sum(bool(t.get("showlegend")) for t in fig["data"]) == sum(bool(t.get("showlegend")) for t in plain["data"])
    # opaque background on the inset's own axes; the magnified region is outlined on the main axes
    shapes = lay["shapes"]
    bg = [s for s in shapes if s["xref"] == "x2" and s["type"] == "rect"]
    assert len(bg) == 1 and bg[0]["layer"] == "below" and bg[0]["fillcolor"] == "#FFFFFF"
    out = [s for s in shapes if s["xref"] == "x" and s["type"] == "rect"]
    assert len(out) == 1 and [out[0]["x0"], out[0]["x1"]] == ins["x"] and [out[0]["y0"], out[0]["y1"]] == pytest.approx(ins["y"])
    no_outline = plotly_fig("xy", CURVE, dict(opts, inset_outline=False))
    assert not [s for s in no_outline["layout"]["shapes"] if s["xref"] == "x" and s["type"] == "rect"]


def test_inset_on_log_axes_in_all_engines(ggplot):
    opts = dict(XY, y=["Signal"], fit="linear", x_scale="log10", y_scale="sqrt", inset=True, inset_x_from=1,
                inset_x_to=10, **SMALL)
    ins = payload("xy", CURVE, opts)[0]["options"]["_inset"]
    fig = plotly_fig("xy", CURVE, opts)
    assert fig["layout"]["xaxis2"]["type"] == "log" and fig["layout"]["xaxis2"]["range"] == pytest.approx([0.0, 1.0])
    assert fig["layout"]["yaxis2"]["range"] == pytest.approx([np.sqrt(max(ins["y"][0], 0)), np.sqrt(ins["y"][1])])
    plot = mpl_plot("xy", CURVE, opts)
    assert plot.ax.child_axes[0].get_xscale() == "log"
    assert len(gg_svg("xy", CURVE, opts)) > 3000
