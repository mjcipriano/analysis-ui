"""Plotly graph engine: every gallery case builds a valid interactive figure,
every option of every graph type can be changed without an exception, facets
and annotations arrive in the figure, edge-case data degrade gracefully and
static export through kaleido works (skipped when no browser is available).

``figure()`` is pure Python and fast, so almost everything is tested on the
figure dict; only a handful of tests start the headless browser.
"""
from __future__ import annotations

import importlib.util
import json
import re
import warnings
from functools import lru_cache
from pathlib import Path

import numpy as np
import pytest

from analysis_ui.core.errors import AnalysisError
from analysis_ui.graphs import GRAPHS, style
from analysis_ui.graphs import plotly_engine as pe
from analysis_ui.graphs.registry import build_payload

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("render_gallery", ROOT / "scripts" / "render_gallery.py")
gallery = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gallery)


@lru_cache(maxsize=None)
def sample(name: str) -> dict:
    return gallery.sample(name)


def _case(case):
    gid, sname, options = case[0], case[1], case[2]
    data = sample(sname)
    if options is None and gid == "xy_line":
        data = sample("dose_response")
        options = {"x": "Concentration (µM)", "y": ["Response (%)"], "group": "Compound", "x_scale": "log10"}
    return gid, data, dict(options or {})


CASE_IDS = [c[0] + ("-" + c[3] if len(c) > 3 else "") for c in gallery.CASES]
BASE: dict[str, tuple] = {}
for _c in gallery.CASES:
    BASE.setdefault(_c[0], _c)


def payload_for(gid, data, options) -> dict:
    return build_payload({"type": gid, "engine": "matplotlib", "options": options}, data)[0]


def figure(gid, data, options) -> dict:
    """``figure()`` for a graph spec; any warning raised while *drawing* fails
    the test (data preparation may warn, e.g. scipy on constant data)."""
    payload = payload_for(gid, data, options)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        return pe.figure(payload)


def _has_hover(tr: dict) -> bool:
    return bool(tr.get("hovertemplate")) or (tr.get("hoverinfo") == "text" and bool(tr.get("text")))


def check_figure(fig: dict, width: float, height: float, validate: bool = False) -> dict:
    """Structure every figure must have. Returns the layout."""
    assert set(fig) == {"data", "layout", "config"}
    text = json.dumps(fig, allow_nan=False)          # plain JSON: no numpy types, no NaN
    assert "NaN" not in text and "_panel" not in text and "_owner" not in text
    layout = fig["layout"]
    assert (layout["width"], layout["height"]) == (round(width * 96), round(height * 96))
    assert layout["hovermode"] == "closest"
    assert fig["config"]["displaylogo"] is False and fig["config"]["responsive"] is False
    assert len(fig["data"]) >= 1
    assert any(_has_hover(t) for t in fig["data"]), "no trace explains itself on hover"
    for t in fig["data"]:                            # nothing shows Plotly's default "trace 3" hover box
        assert _has_hover(t) or t.get("hoverinfo") == "skip", t.get("type")
    for key, ax in layout.items():
        if key.startswith(("xaxis", "yaxis")):
            lo, hi = ax["domain"]
            assert 0 <= lo < hi <= 1
            assert all(isinstance(v, (int, float)) for v in ax["range"])
    if validate:                                     # every property name / value is known to Plotly
        import plotly.graph_objects as go
        go.Figure(data=fig["data"], layout=layout)
    return layout


# ------------------------------------------------------------------ gallery
@pytest.mark.parametrize("case", gallery.CASES, ids=CASE_IDS)
def test_gallery_case_builds_a_valid_figure(case):
    gid, data, options = _case(case)
    options.update(width=4.5, height=3.5)
    check_figure(figure(gid, data, options), 4.5, 3.5, validate=True)


def test_every_render_type_has_a_drawer():
    assert {g.render_type for g in GRAPHS.values()} <= set(pe.DRAWERS)
    assert len(pe.DRAWERS) == 30


def test_unknown_type_is_a_friendly_error():
    with pytest.raises(AnalysisError):
        pe.figure({"type": "nope", "options": {}, "frames": {}, "computed": {}})
    gid, data, options = _case(BASE["pie"])
    with pytest.raises(AnalysisError):
        pe.render(dict(payload_for(gid, data, options), format="bmp"))


# ------------------------------------------------- every option, one at a time
SKIP_TYPES = {"variable", "variables", "level", "group_colors"}
NUMBER_VALUES = {"width": [3.0], "height": [2.5], "font_size": [7], "title_size": [16], "axis_title_size": [8],
                 "tick_size": [6], "legend_size": [7], "axis_width": [0], "x_tick_step": [10],
                 "y_tick_step": [10], "bins": [60], "hole": [0.5], "start_angle": [0], "slice_gap": [0],
                 "point_size": [14], "jitter": [0], "bar_width": [1], "fill_alpha": [0],
                 "outline_width": [0], "error_cap": [0], "error_width": [3], "dodge": [0.3],
                 "bw_adjust": [0.3], "line_width": [4], "line_alpha": [0.2], "point_alpha": [0.2],
                 "summary_width": [1], "size_max": [50], "loess_span": [0.3], "ridge_overlap": [4],
                 "label_top": [40], "fc_threshold": [0], "p_threshold": [0.001], "label_size": [5],
                 "value_digits": [0], "value_size": [5], "color_min": [-1], "color_max": [1],
                 "ref_line": [None, 0.8], "x_min": [0.5], "x_max": [1000], "y_min": [1], "y_max": [500],
                 "mean_size": [20], "violin_width": [0], "effect_size": [14], "ci": [80], "resamples": [800],
                 "seed": [7], "size_min": [6], "max_intersections": [3], "min_size": [9], "dendrogram_size": [1.2]}
TEXT_VALUES = {"title": "A fairly long title for this graph", "subtitle": "Subtitle text", "caption": "Source: test",
               "x_label": "Custom X", "y_label": " ", "legend_title": "Legend", "hlines": "0, 50; 100",
               "vlines": "1, 2.5", "background": "#FFF8E7", "stat_custom": "Control vs Drug A; Drug A vs Drug C",
               "event_value": "1"}
VARIANTS = {"xy_regression", "xy_line", "dose_response", "bubble", "donut", "ridgeline",
            "clustered_heatmap"}                     # same options as their base
COMMON = {o["name"] for o in style.style_options({"axes", "x_num", "y_num", "x_cat", "legend", "palette",
                                                  "colormap", "flip"})}
# figure() takes milliseconds, so (unlike the matplotlib sweep) every type gets every value of
# every boolean / choice option; only the pure colour choices are thinned out.
THIN = {"palette": 3, "colormap": 3, "font_family": 2}


def _values(o: dict, current):
    name, kind = o["name"], o.get("type")
    if kind == "bool":
        return [not bool(current)]
    if kind == "choice":
        vals = [c["value"] for c in o["choices"] if c["value"] != current]
        return vals[:THIN[name]] if name in THIN else vals
    if kind in ("number", "integer"):
        return NUMBER_VALUES.get(name, [])
    if kind in ("text", "color"):
        return [TEXT_VALUES[name]] if name in TEXT_VALUES else []
    return []


def option_variants():
    out = []
    for gid, case in BASE.items():
        if gid in VARIANTS:
            continue
        base_opts = _case(case)[2]
        for o in GRAPHS[gid].options:
            name = o["name"]
            if o.get("type") in SKIP_TYPES or name in ("layout", "pie_data") or name.startswith("facet"):
                continue
            if name in THIN and gid not in ("column_bar", "xy", "heatmap"):
                continue
            for v in _values(o, base_opts.get(name, o.get("default"))):
                out.append((gid, name, v))
    return out


def _variant_options(gid, name, value) -> dict:
    options = _case(BASE[gid])[2]
    options.update(width=3.4, height=2.6)
    if not name.startswith("stat_") and name not in ("flip", "y_scale", "theme", "font_size"):
        options.pop("stat_test", None)               # pairwise tests dominate the run time; brackets are
    options[name] = value                            # swept with the options that move them
    if name in ("stat_comparisons", "stat_adjust", "stat_label", "stat_hide_ns", "stat_custom"):
        options.setdefault("stat_test", "welch")
        if name == "stat_custom":
            options["stat_comparisons"] = "custom"
    if name in ("error_style", "center", "error") and gid in ("xy", "xy_regression", "bubble"):
        options["xy_mode"] = "summary"
    if name == "loess_span":
        options["fit"] = "loess"
    if name in ("point_layout", "jitter", "point_shape", "point_color", "point_size", "point_alpha"):
        options["show_points"] = True
    if name == "ridge_overlap":
        options["density_style"] = "ridgeline"
    if name in ("value_size", "value_digits"):
        options["show_values"] = True
    return options


def test_option_schema_was_understood():
    kinds = {v[1] for v in option_variants()}
    assert {"theme", "flip", "legend_position", "whiskers", "hist_style", "x_scale", "grid", "frame",
            "point_shape", "transparent"} <= kinds
    assert len(option_variants()) > 1500


@pytest.mark.parametrize("gid", [g for g in BASE if g not in VARIANTS])
def test_each_option_value_builds(gid):
    """Toggle every boolean, choice, number and text option of the type, one at a time."""
    data = _case(BASE[gid])[1]
    todo = [(n, v) for g, n, v in option_variants() if g == gid]
    assert len(todo) > 20
    failures = []
    for name, value in todo:
        options = _variant_options(gid, name, value)
        try:
            fig = figure(gid, data, options)
            check_figure(fig, options["width"], options["height"])
        except AnalysisError:
            continue                                 # a friendly refusal from data preparation is fine
        except Exception as exc:                     # noqa: BLE001 - report every broken option at once
            failures.append(f"{name}={value!r}: {type(exc).__name__}: {exc}")
    assert not failures, "\n".join(failures)


@pytest.mark.parametrize("gid", ["column_bar", "grouped_box", "xy_regression", "survival", "heatmap", "volcano",
                                 "histogram", "forest", "count_bar"])
def test_plotly_accepts_the_figure_for_layout_options(gid):
    """Full Plotly validation of the options that change the layout the most."""
    _, data, options = _case(BASE[gid])
    for extra in ({"theme": "dark", "legend_position": "top", "title": "T", "subtitle": "S", "caption": "C"},
                  {"flip": True, "legend_position": "inside_bl", "frame": "box", "grid": "both",
                   "tick_direction": "in"},
                  {"x_scale": "log10", "y_scale": "log2", "legend_position": "left", "transparent": True},
                  {"x_scale": "sqrt", "y_scale": "sqrt", "x_tick_angle": "45", "hlines": "1, 50", "vlines": "2"}):
        try:
            fig = figure(gid, data, {**options, **extra, "width": 4, "height": 3})
        except AnalysisError:
            continue
        check_figure(fig, 4, 3, validate=True)


# ------------------------------------------------------- what the figure shows
def test_sizes_are_converted_from_points_to_pixels():
    gid, data, options = _case(BASE["column_scatter"])
    fig = figure(gid, data, {**options, "font_size": 12, "point_size": 9, "width": 5, "height": 4,
                             "title": "Title", "point_layout": "jitter"})
    layout = fig["layout"]
    assert layout["font"]["size"] == pytest.approx(16.0)             # 12 pt = 16 px
    assert layout["margin"] == {"l": 0, "r": 0, "t": 0, "b": 0, "pad": 0, "autoexpand": False}   # paper = figure
    points = [t for t in fig["data"] if t.get("mode") == "markers" and t.get("marker", {}).get("opacity", 1) > 0
              and len(t["x"]) > 3]
    assert points and all(t["marker"]["size"] == pytest.approx(12.0) for t in points)   # 9 pt = 12 px
    title = [a for a in layout["annotations"] if a["text"] == "<b>Title</b>"]
    assert title and title[0]["font"]["size"] == pytest.approx(12 * 1.2 * 96 / 72)


def test_theme_and_palette_reach_the_figure():
    gid, data, options = _case(BASE["grouped_bar"])
    fig = figure(gid, data, {**options, "theme": "dark"})
    layout = fig["layout"]
    assert layout["paper_bgcolor"].lower() == "#111827"
    assert layout["font"]["color"].lower() == "#e5e7eb"
    assert "Liberation Sans" in layout["font"]["family"] and layout["font"]["family"].endswith("sans-serif")
    assert layout["yaxis"]["showgrid"] is True and layout["xaxis"]["showgrid"] is False      # dark theme: grid "y"
    colors = json.dumps(fig["data"])
    assert "rgba(59,111,224,1.0)" in colors and "rgba(228,87,46,1.0)" in colors              # first two palette colours
    clear = figure(gid, data, {**options, "transparent": True})["layout"]
    assert clear["paper_bgcolor"] == "rgba(0,0,0,0)" and clear["plot_bgcolor"] == "rgba(0,0,0,0)"


def test_frame_grid_and_ticks_follow_the_options():
    gid, data, options = _case(BASE["xy"])
    box = figure(gid, data, {**options, "frame": "box", "grid": "x", "tick_direction": "in", "axis_width": 2})["layout"]
    assert box["xaxis"]["mirror"] is True and box["xaxis"]["showline"] is True
    assert box["xaxis"]["linewidth"] == pytest.approx(2 * 96 / 72, abs=0.01)
    assert box["xaxis"]["showgrid"] is True and box["yaxis"]["showgrid"] is False
    assert box["xaxis"]["ticks"] == "inside"
    none = figure(gid, data, {**options, "frame": "none", "tick_direction": "none"})["layout"]
    assert none["xaxis"]["showline"] is False and none["yaxis"]["ticks"] == ""


def test_axis_limits_scales_and_tick_steps():
    gid, data, options = _case(BASE["xy"])
    lay = figure(gid, data, {**options, "x_min": 10, "x_max": 90, "y_tick_step": 20, "x_tick_angle": "45"})["layout"]
    assert lay["xaxis"]["range"] == [10, 90]
    assert lay["yaxis"]["tickmode"] == "linear" and lay["yaxis"]["dtick"] == 20
    assert lay["xaxis"]["tickangle"] == -45
    log = figure(gid, data, {**options, "x_scale": "log10", "y_scale": "log2"})["layout"]
    assert log["xaxis"]["type"] == "log" and log["yaxis"]["type"] == "log"
    assert log["yaxis"]["tickmode"] == "array"                       # log2: explicit ticks on a log axis
    sq = figure(gid, data, {**options, "y_scale": "sqrt"})
    ax = sq["layout"]["yaxis"]
    assert ax["type"] == "linear" and ax["tickmode"] == "array"
    for pos, label in zip(ax["tickvals"], ax["ticktext"]):           # relabelled: position = sqrt(label)
        assert pos == pytest.approx(float(label.replace("−", "-")) ** 0.5)
    pts = next(t for t in sq["data"] if t.get("mode") == "markers" and len(t["y"]) > 5)
    assert max(pts["y"]) < 13                                        # transformed (blood pressures ~ 90–150)
    assert "customdata[" in pts["hovertemplate"] and "%{y" not in pts["hovertemplate"]      # hover: real values
    assert max(row[-1] for row in pts["customdata"]) > 100


def test_flip_swaps_the_axes():
    gid, data, options = _case(BASE["column_bar"])
    up = figure(gid, data, options)
    side = figure(gid, data, {**options, "flip": True})
    bar_up = next(t for t in up["data"] if t["type"] == "bar" and t["x"] != [None])
    bar_side = next(t for t in side["data"] if t["type"] == "bar" and t["x"] != [None])
    assert bar_up["orientation"] == "v" and bar_side["orientation"] == "h"
    assert bar_up["y"] == bar_side["x"]
    assert up["layout"]["xaxis"]["ticktext"] == ["Control", "Drug A", "Drug B", "Drug C"]
    assert side["layout"]["yaxis"]["ticktext"] == ["Control", "Drug A", "Drug B", "Drug C"]
    assert side["layout"]["yaxis"]["range"][0] > side["layout"]["yaxis"]["range"][1]     # first group on top


def test_categories_sit_on_a_numeric_axis():
    gid, data, options = _case(BASE["grouped_bar"])
    fig = figure(gid, data, options)
    ax = fig["layout"]["xaxis"]
    assert ax["type"] == "linear" and ax["tickvals"] == [0, 1, 2]
    bars = [t for t in fig["data"] if t["type"] == "bar" and t["x"] != [None]]
    assert len(bars) == 2                                            # one trace per subgroup ...
    assert bars[0]["x"][0] == pytest.approx(-0.2) and bars[1]["x"][0] == pytest.approx(0.2)   # ... dodged exactly


@pytest.mark.parametrize("pos,expect", [("auto", None), ("right", "v"), ("top", "h"), ("bottom", "h"), ("left", "v"),
                                        ("inside_tr", "v"), ("inside_bl", "v"), ("none", None)])
def test_legend_positions(pos, expect):
    gid, data, options = _case(BASE["column_bar"])           # auto: the legend would only repeat the x categories
    layout = figure(gid, data, {**options, "legend_position": pos})["layout"]
    assert layout["showlegend"] is (expect is not None)
    if expect:
        lg = layout["legend"]
        assert lg["orientation"] == expect and 0 <= lg["x"] <= 1 and 0 <= lg["y"] <= 1
        assert lg["font"]["size"] == pytest.approx(11 * 0.9 * 96 / 72)
        if pos == "right":
            assert lg["x"] > layout["xaxis"]["domain"][1] and lg["xanchor"] == "left"
        if pos == "left":
            assert lg["x"] < layout["xaxis"]["domain"][0] and lg["xanchor"] == "right"
        if pos == "top":
            assert lg["y"] > layout["yaxis"]["domain"][1]
        if pos.startswith("inside"):
            assert layout["xaxis"]["domain"][0] < lg["x"] < layout["xaxis"]["domain"][1]


def test_auto_legend_rules():
    assert figure(*_case(BASE["grouped_bar"]))["layout"]["showlegend"] is True       # several colour keys
    assert figure(*_case(BASE["column_scatter"]))["layout"]["showlegend"] is False   # repeats the x categories
    gid, data, options = _case(BASE["xy_regression"])
    one = figure(gid, data, options)                                                 # one series, but a fit result
    assert one["layout"]["showlegend"] is True
    assert [t["name"] for t in one["data"] if t.get("showlegend")][0].startswith("Y = ")
    assert figure(gid, data, {**options, "fit": "none"})["layout"]["showlegend"] is False
    assert figure(*_case(BASE["roc"]))["layout"]["legend"]["yanchor"] == "bottom"    # ROC: inside, bottom right


def test_legend_groups_hide_all_marks_of_a_series():
    gid, data, options = _case(BASE["grouped_bar"])
    fig = figure(gid, data, {**options, "stat_test": "none"})
    groups: dict = {}
    for t in fig["data"]:
        groups.setdefault(t.get("legendgroup"), []).append(t)
    assert {"Female", "Male"} <= set(groups)
    for name in ("Female", "Male"):
        kinds = {(t["type"], t.get("mode")) for t in groups[name]}
        assert ("bar", None) in kinds and ("scatter", "markers") in kinds and ("scatter", "lines") in kinds
        assert sum(bool(t.get("showlegend")) for t in groups[name]) == 1         # one legend entry per group
    assert fig["layout"]["legend"]["groupclick"] == "togglegroup"
    gid, data, options = _case(BASE["xy_regression"])
    fig = figure(gid, data, {**options, "group": "Sex"})
    male = [t for t in fig["data"] if t.get("legendgroup") == "Male"]
    assert len(male) >= 4                                            # points, band, fitted line + legend entries


def test_hover_texts_are_plain_language():
    def hover(gid, pred=lambda t: True, **extra):
        g, data, options = _case(BASE[gid])
        fig = figure(g, data, {**options, **extra})
        out = []
        for t in fig["data"]:
            if not pred(t):
                continue
            if t.get("hovertext"):
                out += list(t["hovertext"])
            elif isinstance(t.get("text"), str) and t.get("hoverinfo") == "text":
                out.append(t["text"])
            elif t.get("hovertemplate"):
                out.append(t["hovertemplate"])
        return out

    bars = hover("column_bar", lambda t: t["type"] == "bar")
    assert any(h.startswith("<b>Control</b><br>Mean: ") and "SEM: " in h and h.endswith("n = 12") for h in bars)
    pts = hover("column_bar", lambda t: t.get("mode") == "markers")
    assert any("Value: %{y:.4~g}" in h and h.endswith("<extra></extra>") for h in pts)
    assert any("Median: " in h and "Quartiles: " in h and "Whiskers: " in h for h in hover("box"))
    assert any("<b>Female</b> · Vehicle" in h for h in hover("grouped_bar"))
    assert any("fitted curve" in h and "Fitted Systolic BP: %{y:.4~g}" in h and "R²" in h for h in hover("xy_regression"))
    surv = hover("survival")
    assert any("Months: " in h and "Survival: " in h and "At risk" in h and "events" in h for h in surv)
    assert any("Censored at Months" in h for h in surv)
    assert any("customdata[0]" in h and "customdata[1]" in h and "z-score" in h for h in hover("heatmap"))
    assert any("log2FC: %{x:.3~g}" in h and "P = %{customdata}" in h for h in hover("volcano"))
    assert any(h.startswith("<b>Overall</b><br>HR: 0.72<br>95% CI: 0.6 – 0.87") for h in hover("forest"))
    assert any("%{percent}" in h for h in hover("pie"))
    assert any("Count: 39" in h for h in hover("count_bar"))
    assert any("Sensitivity" in h and "AUC = 0.856" in h for h in hover("roc"))
    assert any("Best change (%): " in h for h in hover("waterfall"))
    assert any("Mean of the two methods" in h for h in hover("bland_altman"))
    assert any("Subject" in h or "<br>" in h for h in hover("before_after", lambda t: t.get("mode") == "markers"))


def test_error_bars_brackets_and_nan_ends():
    gid, data, options = _case(BASE["column_bar"])
    fig = figure(gid, data, {**options, "stat_test": "welch", "stat_comparisons": "all", "error_direction": "up"})
    stars = [a for a in fig["layout"]["annotations"] if set(re.sub(r"<[^>]+>", "", a["text"])) <= set("*ns")]
    assert len(stars) == 6                                           # 4 groups: 6 pairs
    top = fig["layout"]["yaxis"]["range"][1]
    plain = figure(gid, data, {**options, "stat_test": "none"})["layout"]["yaxis"]["range"][1]
    assert top > plain * 1.2                                         # the axis grew to make room
    ys = sorted(a["y"] for a in stars)
    assert all(b - a > 1e-6 for a, b in zip(ys, ys[1:])) or len(set(ys)) >= 3     # stacked on several levels
    assert all(a["y"] < top for a in stars)
    # a group with one value has no SD: NaN error-bar ends must simply not be drawn
    data1 = {"columns": [{"name": "A", "type": "continuous", "values": [5.0, None, None]},
                         {"name": "B", "type": "continuous", "values": [7.0, 8.0, 9.5]}]}
    fig1 = figure("column_bar", data1, {"layout": "wide", "columns": ["A", "B"]})
    check_figure(fig1, 5, 4, validate=True)


def test_point_layouts_are_deterministic_and_within_their_slot():
    gid, data, options = _case(BASE["column_scatter"])
    for layout in ("jitter", "swarm", "aligned"):
        a = figure(gid, data, {**options, "point_layout": layout, "point_size": 8, "width": 3, "height": 2.5})
        b = figure(gid, data, {**options, "point_layout": layout, "point_size": 8, "width": 3, "height": 2.5})
        assert a == b
        pts = [t for t in a["data"] if t.get("mode") == "markers" and t.get("marker", {}).get("opacity", 1) > 0
               and len(t["x"]) > 3]
        assert len(pts) == 4
        for i, t in enumerate(pts):
            off = np.array(t["x"]) - i
            assert np.abs(off).max() <= 0.18 + 1e-9                  # the "Spread width" option
            if layout == "aligned":
                assert np.abs(off).max() == 0
            else:
                assert np.abs(off).max() > 0.01


def test_point_shapes_map_to_plotly_symbols():
    gid, data, options = _case(BASE["column_scatter"])
    want = {"circle": "circle", "square": "square", "triangle": "triangle-up", "diamond": "diamond",
            "circle_open": "circle-open", "square_open": "square-open", "triangle_open": "triangle-up-open"}
    for shape, symbol in want.items():
        fig = figure(gid, data, {**options, "point_shape": shape})
        pts = [t for t in fig["data"] if t.get("mode") == "markers" and len(t["x"]) > 3]
        assert pts and all(t["marker"]["symbol"] == symbol for t in pts), shape


def test_survival_risk_table_and_pie_and_heatmap_structure():
    gid, data, options = _case(BASE["survival"])
    fig = figure(gid, data, {**options, "median_line": True})
    layout = fig["layout"]
    assert "xaxis2" in layout and layout["xaxis2"]["matches"] == "x"             # the table shares the time axis
    assert layout["yaxis2"]["domain"][1] < layout["yaxis"]["domain"][0]          # and sits below the curves
    texts = [a["text"] for a in layout["annotations"]]
    assert "<b>Number at risk</b>" in texts and "40" in texts and "Log-rank p = 0.0776" in texts
    assert any(t.get("line", {}).get("shape") == "hv" for t in fig["data"])      # steps

    gid, data, options = _case(BASE["donut"])
    pie = figure(gid, data, options)["data"][0]
    assert pie["type"] == "pie" and pie["hole"] == pytest.approx(0.55) and pie["textposition"] == "outside"
    dom = pie["domain"]
    w = (dom["x"][1] - dom["x"][0]) * 5 * 96
    h = (dom["y"][1] - dom["y"][0]) * 4 * 96
    assert w == pytest.approx(h, rel=0.01)                                       # a square: round pie

    gid, data, options = _case(BASE["corr_matrix"])
    hm = figure(gid, data, options)["data"][0]
    assert hm["type"] == "heatmap" and hm["zmin"] == -1 and hm["zmax"] == 1
    assert hm["text"][0][0] == "1.00" and "<br>" in hm["text"][0][1]             # value + stars
    assert hm["colorbar"]["title"]["text"] == "Pearson r"
    assert hm["colorscale"][0][0] == 0 and hm["colorscale"][-1][0] == 1


def test_volcano_legend_counts_and_labels():
    gid, data, options = _case(BASE["volcano"])
    fig = figure(gid, data, options)
    names = [t["name"] for t in fig["data"] if t.get("showlegend")]
    assert names == ["Down (185)", "Not significant (1161)", "Up (154)"]
    labels = [a["text"] for a in fig["layout"]["annotations"] if a["text"].startswith("GENE")]
    assert len(labels) == 10
    assert len([s for s in fig["layout"]["shapes"] if s["type"] == "line"]) == 3      # ±effect and P cut-offs


# ------------------------------------------------------------------- facets
FACET = {"layout": "long", "dep": "Response", "group": "Treatment", "facet": "Sex"}


def _axes(layout, which="x"):
    return sorted(k for k in layout if k.startswith(which + "axis"))


def test_facets_one_panel_per_level_with_shared_axes():
    data = sample("two_way")
    fig = figure("column_bar", data, {**FACET, "stat_test": "welch", "width": 6, "height": 3.5})
    layout = check_figure(fig, 6, 3.5, validate=True)
    assert _axes(layout) == ["xaxis", "xaxis2"] and _axes(layout, "y") == ["yaxis", "yaxis2"]
    assert layout["xaxis"]["domain"][1] < layout["xaxis2"]["domain"][0]              # side by side
    assert layout["yaxis"]["range"] == layout["yaxis2"]["range"]                     # shared
    assert layout["yaxis2"]["matches"] == "y" and layout["yaxis2"]["showticklabels"] is False
    texts = [a["text"] for a in layout["annotations"]]
    assert "<b>Female</b>" in texts and "<b>Male</b>" in texts                       # bold panel titles
    assert "<b>Response</b>" in texts and "<b>Treatment</b>" in texts                # shared axis titles
    assert "title" not in layout["xaxis"] and "title" not in layout["yaxis2"]
    for axis in ("x", "x2"):                                                         # brackets inside each panel
        assert any(a.get("xref") == axis and set(a["text"]) <= set("*ns") for a in layout["annotations"])
    assert sum(bool(t.get("showlegend")) for t in fig["data"]) in (0, 3)             # one legend at most


def test_facet_options():
    data = sample("two_way")
    free = figure("box", data, {**FACET, "facet_axes": "free_y"})["layout"]
    assert free["yaxis"]["range"] != free["yaxis2"]["range"] and "matches" not in free["yaxis2"]
    assert free["yaxis2"]["showticklabels"] is True
    assert free["xaxis2"]["matches"] == "x"
    one_col = figure("box", data, {**FACET, "facet_cols": 1})["layout"]
    assert one_col["xaxis"]["domain"] == one_col["xaxis2"]["domain"]
    assert one_col["yaxis"]["domain"][0] > one_col["yaxis2"]["domain"][1]            # first panel on top
    assert one_col["xaxis"]["showticklabels"] is False                               # labels under the last row only
    hidden = figure("box", data, {**FACET, "facet_labels": False})["layout"]
    assert "<b>Female</b>" not in [a["text"] for a in hidden.get("annotations", [])]
    flipped = figure("box", data, {**FACET, "flip": True, "facet_axes": "free_y"})["layout"]
    assert flipped["xaxis"]["range"] != flipped["xaxis2"]["range"]                   # values are horizontal now


@pytest.mark.parametrize("case", [c for c in gallery.CASES if len(c) > 3 and c[3] == "facet"],
                         ids=[c[0] for c in gallery.CASES if len(c) > 3 and c[3] == "facet"])
def test_facet_gallery_cases_have_panels_inside_the_figure(case):
    gid, data, options = _case(case)
    layout = figure(gid, data, {**options, "width": 6, "height": 4})["layout"]
    xs = _axes(layout)
    assert len(xs) >= 2
    boxes = [(layout[k]["domain"], layout[k.replace("x", "y", 1)]["domain"]) for k in xs]
    for i, (ax, ay) in enumerate(boxes):                                             # panels never overlap
        for bx, by in boxes[i + 1:]:
            assert ax[1] <= bx[0] + 1e-6 or bx[1] <= ax[0] + 1e-6 or ay[1] <= by[0] + 1e-6 or by[1] <= ay[0] + 1e-6


def test_fit_results_are_written_into_facet_panels():
    gid, data, options = _case(next(c for c in gallery.CASES if c[0] == "dose_response" and len(c) > 3))
    layout = figure(gid, data, options)["layout"]
    notes = [a for a in layout["annotations"] if a["text"].startswith("EC50")]
    assert {a["xref"] for a in notes} == {"x domain", "x2 domain"}


# -------------------------------------------------------------- annotations
def test_annotations_use_figure_fractions_from_the_top_left():
    gid, data, options = _case(BASE["column_bar"])
    ann = [{"kind": "text", "x": 0.25, "y": 0.1, "text": "Hello <b>", "bold": True, "italic": True, "size": 15,
            "color": "#AA0000", "angle": 30, "align": "left"},
           {"kind": "arrow", "x": 0.2, "y": 0.3, "x2": 0.6, "y2": 0.8, "width": 2, "color": "#00AA00"},
           {"kind": "line", "x": 0.1, "y": 0.9, "x2": 0.9, "y2": 0.9}]
    fig = figure(gid, data, {**options, "annotations": ann, "width": 5, "height": 4})
    layout = check_figure(fig, 5, 4, validate=True)
    text = next(a for a in layout["annotations"] if "Hello" in a["text"])
    assert text["text"] == "<i><b>Hello &lt;b&gt;</b></i>"                           # escaped, bold, italic
    assert (text["xref"], text["yref"]) == ("paper", "paper")
    assert (text["x"], text["y"]) == (0.25, pytest.approx(0.9))                      # y is measured downwards
    assert text["font"] == {"size": pytest.approx(20.0), "color": "#AA0000"}
    assert text["textangle"] == -30 and text["xanchor"] == "left"
    arrow = next(a for a in layout["annotations"] if a.get("showarrow"))
    assert (arrow["x"], arrow["y"]) == (0.6, pytest.approx(0.2))                     # head at (x2, y2)
    assert arrow["ax"] == pytest.approx((0.2 - 0.6) * 480) and arrow["ay"] == pytest.approx(-(0.8 - 0.3) * 384)
    assert arrow["arrowwidth"] == pytest.approx(2 * 96 / 72, abs=0.01) and arrow["arrowcolor"] == "#00AA00"
    line = next(s for s in layout["shapes"] if s["type"] == "line" and s["xref"] == "paper" and s["y0"] == s["y1"])
    assert (line["x0"], line["x1"], line["y0"]) == (0.1, 0.9, pytest.approx(0.1)) and line["layer"] == "above"
    assert layout["annotations"][-1] is arrow or layout["annotations"][-2] is text   # drawn last = on top


def test_annotations_work_on_graphs_without_axes_and_with_facets():
    ann = [{"kind": "text", "x": 0.5, "y": 0.5, "text": "Mid"}, {"kind": "arrow", "x": 0, "y": 0, "x2": 1, "y2": 1}]
    gid, data, options = _case(BASE["pie"])
    assert any(a["text"] == "Mid" for a in figure(gid, data, {**options, "annotations": ann})["layout"]["annotations"])
    fig = figure("box", sample("two_way"), {**FACET, "annotations": ann})
    assert any(a["text"] == "Mid" and a["xref"] == "paper" for a in fig["layout"]["annotations"])


def test_titles_caption_and_reference_lines():
    gid, data, options = _case(BASE["xy"])
    layout = figure(gid, data, {**options, "title": "Main", "subtitle": "Sub", "caption": "Cap", "x_label": "Years",
                                "y_label": " ", "legend_title": "Group", "hlines": "120", "vlines": "40; 50",
                                "theme": "classic"})["layout"]
    by_text = {a["text"]: a for a in layout["annotations"]}
    assert by_text["Main"]["y"] > by_text["Sub"]["y"] > layout["yaxis"]["domain"][1]     # classic: title not bold
    assert by_text["Main"]["xanchor"] == "left"
    assert by_text["Cap"]["xanchor"] == "left" and by_text["Cap"]["y"] < layout["yaxis"]["domain"][0]
    assert by_text["Cap"]["x"] < 0.05
    assert layout["xaxis"]["title"]["text"] == "Years" and "title" not in layout["yaxis"]   # a space hides the title
    assert layout["legend"]["title"]["text"] == "Group"
    lines = [s for s in layout["shapes"] if s["type"] == "line"]
    assert sorted((s["x0"], s["y0"]) for s in lines) == [(0, 120.0), (40.0, 0), (50.0, 0)]
    centered = figure(gid, data, {**options, "title": "Main"})["layout"]                 # publication theme
    main = next(a for a in centered["annotations"] if a["text"] == "<b>Main</b>")
    assert main["xanchor"] == "center"


# --------------------------------------------------------------- edge cases
def wide(columns: dict) -> tuple[dict, dict]:
    data = {"columns": [{"name": k, "type": "continuous", "values": list(v)} for k, v in columns.items()]}
    return data, {"layout": "wide", "columns": list(columns)}


COLUMN_TYPES = ["column_scatter", "column_bar", "box", "violin", "raincloud"]
DIST_TYPES = ["histogram", "density", "ridgeline", "qq", "ecdf"]
RNG = np.random.default_rng(3)
EDGE_DATA = {
    "single_group": {"Only": RNG.normal(10, 2, 9).round(2)},
    "single_point": {"A": [5.0, None, None], "B": [7.0, 8.0, 9.5]},
    "one_value": {"A": [5.0]},
    "all_equal": {"A": [3.0] * 6, "B": [3.0] * 6, "C": [4.0] * 6},
    "negative": {"A": RNG.normal(-20, 5, 8).round(2), "B": RNG.normal(4, 5, 8).round(2)},
    "thirty_groups": {f"A rather long group name {i}": RNG.normal(i, 1, 5).round(2) for i in range(30)},
    "huge_values": {"A": RNG.normal(4e7, 1e7, 12).round(0), "B": RNG.normal(9e7, 1e7, 12).round(0)},
    "tiny_values": {"A": RNG.normal(4e-7, 1e-7, 12), "B": RNG.normal(9e-7, 1e-7, 12)},
    "many_points": {"A": RNG.normal(0, 1, 2500).round(3), "B": RNG.normal(1, 1, 400).round(3)},
}


@pytest.mark.parametrize("shape", list(EDGE_DATA))
def test_edge_case_data(shape):
    data, options = wide(EDGE_DATA[shape])
    options.update(width=3.6, height=2.8, show_points=True)
    for gid in COLUMN_TYPES + DIST_TYPES:
        if shape == "many_points" and gid not in ("column_scatter", "box", "histogram"):
            continue
        opts = dict(options, stat_test="welch") if gid in COLUMN_TYPES and shape != "thirty_groups" else options
        for extra in ({}, {"flip": True, "legend_position": "bottom"}, {"y_scale": "log10", "legend_position": "right"}):
            try:
                fig = figure(gid, data, {**opts, **extra})
            except AnalysisError:
                continue                             # e.g. a QQ plot needs three values per group
            check_figure(fig, 3.6, 2.8, validate=(shape in ("single_point", "thirty_groups") and not extra))


def test_thirty_groups_rotate_thin_and_move_the_legend():
    data, options = wide(EDGE_DATA["thirty_groups"])
    layout = figure("column_bar", data, {**options, "width": 5, "height": 4, "legend_position": "right"})["layout"]
    ax = layout["xaxis"]
    assert ax["tickangle"] == -90 and len(ax["ticktext"]) == 30
    assert ax["tickfont"]["size"] < 11 * 0.9 * 96 / 72                # shrunk to fit the slots
    assert layout["yaxis"]["domain"][1] - layout["yaxis"]["domain"][0] >= 0.2
    lg = layout["legend"]                                             # 30 long names do not fit below as a grid:
    assert lg["orientation"] == "v" and lg["maxheight"] <= 0.9 * 384 + 1    # it stays and scrolls
    assert layout["xaxis"]["domain"][1] - layout["xaxis"]["domain"][0] >= 0.25
    short = {f"G{i}": v for i, v in enumerate(EDGE_DATA["thirty_groups"].values())}
    data, options = wide(short)
    lg = figure("column_bar", data, {**options, "width": 5, "height": 4, "legend_position": "right"})["layout"]["legend"]
    assert lg["orientation"] == "h" and lg["yanchor"] == "top"        # short names: moved below the graph as a grid


def test_long_labels_and_titles_are_wrapped_inside_the_figure():
    data, options = wide({"A long group label": [1, 2, 3], "B": [2, 3, 4]})
    layout = figure("column_bar", data, {**options, "width": 3, "height": 3, "caption": "word " * 16,
                                         "title": "A title that is much too long for a figure this narrow, really"})["layout"]
    title = next(a for a in layout["annotations"] if a["text"].startswith("<b>A title"))
    assert title["text"].count("<br>") >= 1
    cap = next(a for a in layout["annotations"] if a["text"].startswith("word"))
    assert cap["text"].count("<br>") >= 1
    assert 0 < layout["yaxis"]["domain"][0] < layout["yaxis"]["domain"][1] < title["y"] <= 1


@pytest.mark.parametrize("flip", [False, True])
@pytest.mark.parametrize("scale", ["log10", "log2", "sqrt"])
def test_scales_with_brackets_and_flip(scale, flip):
    for gid in ("column_bar", "box", "grouped_bar", "grouped_points"):
        _, data, options = _case(BASE[gid])
        options.update(y_scale=scale, flip=flip, stat_test="welch", width=3.6, height=2.8)
        check_figure(figure(gid, data, options), 3.6, 2.8, validate=True)


def test_log_scale_with_non_positive_values():
    data, options = wide(EDGE_DATA["negative"])
    for gid in ("column_bar", "column_scatter", "box"):
        layout = check_figure(figure(gid, data, {**options, "y_scale": "log10", "width": 3.6, "height": 2.8}), 3.6, 2.8)
        assert layout["yaxis"]["type"] == "log"


def test_contradictory_axis_limits_do_not_crash():
    _, data, options = _case(BASE["xy"])
    check_figure(figure("xy", data, {**options, "x_min": 80, "x_max": 20, "y_min": 500, "width": 4, "height": 3}), 4, 3)
    check_figure(figure("xy", data, {**options, "x_scale": "log10", "x_min": -5, "y_tick_step": 0.0001,
                                     "width": 4, "height": 3}), 4, 3)


@pytest.mark.parametrize("size", [(1.5, 1.5), (3, 2.5), (10, 6), (14, 2), (2.5, 9)])
def test_figure_sizes(size):
    for gid in BASE:
        _, data, options = _case(BASE[gid])
        check_figure(figure(gid, data, {**options, "width": size[0], "height": size[1], "title": "Title",
                                        "caption": "Caption"}), *size)


def test_figure_time_is_interactive():
    """figure() must stay fast enough to redraw while the user drags a slider."""
    import time
    gid, data, options = _case(BASE["column_bar"])
    payload = payload_for(gid, data, {**options, "stat_test": "welch"})
    pe.figure(payload)
    t = time.perf_counter()
    for _ in range(10):
        pe.figure(payload)
    assert (time.perf_counter() - t) / 10 < 0.25


# ------------------------------------------------------------ static export
@pytest.fixture(scope="module")
def kaleido():
    """Skip the static-export tests cleanly when kaleido or its browser cannot start."""
    pytest.importorskip("kaleido")
    from analysis_ui.graphs.plotly_engine import export
    if not export.available():
        pytest.skip("kaleido could not start a browser on this machine")
    return export


def render(gid, data, options, fmt="svg", dpi=300) -> bytes:
    return pe.render(dict(payload_for(gid, data, options), format=fmt, dpi=dpi))


def test_static_svg(kaleido):
    gid, data, options = _case(BASE["column_bar"])
    svg = render(gid, data, {**options, "width": 4, "height": 3, "title": "Static title", "stat_test": "welch"})
    assert svg.lstrip().startswith(b"<svg") and b"</svg>" in svg[-20:]
    m = re.search(rb'<svg[^>]*?width="(\d+)"[^>]*?height="(\d+)"', svg)
    assert m and (int(m.group(1)), int(m.group(2))) == (384, 288)    # inches × 96
    assert b"Static title" in svg and b"Control" in svg and b"Liberation Sans" in svg


@pytest.mark.parametrize("fmt,magic", [("png", b"\x89PNG"), ("pdf", b"%PDF"), ("tiff", (b"II*\x00", b"MM\x00*")),
                                       ("jpg", b"\xff\xd8")])
def test_static_raster_and_pdf(kaleido, fmt, magic):
    gid, data, options = _case(BASE["grouped_bar"])
    img = render(gid, data, {**options, "width": 4, "height": 3}, fmt=fmt, dpi=100)
    assert img.startswith(magic) and len(img) > 2000
    if fmt in ("png", "tiff", "jpg"):
        from io import BytesIO

        from PIL import Image
        im = Image.open(BytesIO(img))
        assert im.size == (400, 300)                 # exactly width × height inches × dpi
        if fmt != "jpg":
            assert round(im.info["dpi"][0]) == 100


def test_static_transparent_background(kaleido):
    from io import BytesIO

    from PIL import Image
    gid, data, options = _case(BASE["box"])
    opaque = Image.open(BytesIO(render(gid, data, {**options, "width": 3, "height": 2.5}, fmt="png", dpi=60)))
    clear = Image.open(BytesIO(render(gid, data, {**options, "width": 3, "height": 2.5, "transparent": True},
                                      fmt="png", dpi=60)))
    assert opaque.convert("RGBA").getpixel((1, 1))[3] == 255
    assert clear.convert("RGBA").getpixel((1, 1))[3] == 0
    jpg = Image.open(BytesIO(render(gid, data, {**options, "width": 3, "height": 2.5, "transparent": True,
                                                "theme": "dark"}, fmt="jpg", dpi=60)))
    assert sum(jpg.convert("RGB").getpixel((1, 1))) < 150            # JPEG: the dark theme background instead


def test_static_export_draws_what_the_layout_promises(kaleido):
    """The exported picture has ink where the engine placed the plot, the
    title and the legend — i.e. automargin did not have to move anything."""
    from io import BytesIO

    from PIL import Image
    gid, data, options = _case(BASE["grouped_bar"])
    opts = {**options, "width": 5, "height": 4, "title": "Title", "theme": "dark", "legend_position": "right"}
    fig = figure(gid, data, opts)
    im = Image.open(BytesIO(render(gid, data, opts, fmt="png", dpi=96))).convert("RGB")
    assert im.size == (480, 384)
    bg = (0x11, 0x18, 0x27)

    def ink(x0, y0, x1, y1):                         # figure fractions, y upwards
        box = im.crop((int(x0 * 480), int((1 - y1) * 384), int(x1 * 480), int((1 - y0) * 384)))
        return sum(1 for px in box.getdata() if max(abs(a - b) for a, b in zip(px, bg)) > 40)

    xd, yd = fig["layout"]["xaxis"]["domain"], fig["layout"]["yaxis"]["domain"]
    assert ink(xd[0], yd[0], xd[1], yd[1]) > 5000                    # bars inside the plot rectangle
    lg = fig["layout"]["legend"]
    assert ink(lg["x"], lg["y"] - 0.08, 1.0, lg["y"] + 0.08) > 100   # legend right of the plot
    assert ink(xd[1] + 0.01, yd[1] + 0.02, 1.0, 1.0) == 0            # nothing in the top-right corner
    assert ink(0.0, 0.0, 0.01, 1.0) == 0 and ink(0.99, 0.0, 1.0, 1.0) == 0      # nothing touches the edges
    # the y axis line sits exactly at the left edge of the x domain: Plotly did not shift the plot
    col = int(xd[0] * 480)
    strip = im.crop((col - 3, int((1 - yd[1]) * 384) + 5, col + 3, int((1 - yd[0]) * 384) - 5))
    assert sum(1 for px in strip.getdata() if max(abs(a - b) for a, b in zip(px, bg)) > 40) > 200


def test_repeated_exports_reuse_the_browser(kaleido):
    import time
    gid, data, options = _case(BASE["xy"])
    payload = dict(payload_for(gid, data, {**options, "width": 4, "height": 3}), format="png", dpi=72)
    pe.render(payload)
    t = time.perf_counter()
    for _ in range(3):
        assert pe.render(payload).startswith(b"\x89PNG")
    assert (time.perf_counter() - t) / 3 < 1.5       # a fresh browser per export takes about 2 s
