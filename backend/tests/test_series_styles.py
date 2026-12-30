"""Per-series styles, the right-hand Y axis, markup in titles and minor ticks:
what reaches the engines (payload and meta) and that each engine draws it."""
from __future__ import annotations

import importlib.util
import io
import json
import re
from functools import lru_cache
from pathlib import Path

import numpy as np
import pytest

from analysis_ui.core import rbridge
from analysis_ui.core.errors import AnalysisError
from analysis_ui.graphs import GRAPHS, markup, render_graph, series
from analysis_ui.graphs.registry import build_payload, graph_figure

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("render_gallery", ROOT / "scripts" / "render_gallery.py")
gallery = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gallery)

_r = rbridge.r_info()
HAS_R = bool(_r.get("available") and _r.get("packages", {}).get("ggplot2"))
ENGINES = ["matplotlib", pytest.param("ggplot2", marks=pytest.mark.skipif(not HAS_R, reason="R / ggplot2 missing")),
           "plotly"]
SMALL = {"width": 4.0, "height": 3.2}

WIDE = {"layout": "wide", "columns": ["Control", "Drug A", "Drug B"]}
TWO = {"layout": "long", "dep": "Response", "x": "Treatment", "group": "Sex"}
XY = {"x": "Age", "y": ["Systolic BP", "BMI"], "connect": "line", "fit": "linear"}


@lru_cache(maxsize=None)
def sample(name: str) -> dict:
    return gallery.sample(name)


def table(columns: dict) -> dict:
    n = max(len(v) for v in columns.values())
    return {"columns": [{"name": k, "type": "nominal" if isinstance(v[0], str) else "continuous",
                         "values": list(v) + [None] * (n - len(v))} for k, v in columns.items()]}


def payload(gid, data, options):
    data = sample(data) if isinstance(data, str) else data
    return build_payload({"type": gid, "options": options}, data)


def shot(engine, gid, data, options):
    """Something that changes when the drawing changes."""
    data = sample(data) if isinstance(data, str) else data
    options = {**SMALL, **options}
    if engine == "plotly":
        return json.dumps(graph_figure({"type": gid, "options": options}, data)[0], sort_keys=True)
    from PIL import Image
    img, _ = render_graph({"type": gid, "engine": engine, "options": options}, data, fmt="png", dpi=60)
    return Image.open(io.BytesIO(img)).tobytes()


def svg_text(engine, gid, data, options) -> str:
    img, _ = render_graph({"type": gid, "engine": engine, "options": {**SMALL, **options}}, sample(data), fmt="svg",
                          editable_text=True)
    return " ".join(re.sub(r"<[^>]+>", " ", img.decode("utf-8")).split())


def figure(gid, data, options):
    data = sample(data) if isinstance(data, str) else data
    return graph_figure({"type": gid, "options": {**SMALL, **options}}, data)[0]


# ------------------------------------------------------------------ the option
def test_options_exist_where_they_work():
    for gid, d in GRAPHS.items():
        names = {o["name"]: o for o in d.options}
        y2 = d.render_type in series.Y2_TYPES
        assert ("y2_scale" in names) == y2, gid
        if y2:
            assert all(names[n]["section"] == "Axes" for n in ("y2_label", "y2_min", "y2_max", "y2_scale"))
        assert ("series_styles" in names) == ("group_colors" in names), gid
        if "series_styles" in names:
            assert names["series_styles"]["type"] == "series_styles" and names["series_styles"]["default"] == {}
    assert "minor_ticks" in {o["name"] for o in GRAPHS["xy"].options}
    assert "minor_ticks" not in {o["name"] for o in GRAPHS["pie"].options}


@pytest.mark.parametrize("bad", [
    ["Control"], {"Control": "red"}, {"Control": {"colour": "#000000"}}, {"Control": {"color": "red"}},
    {"Control": {"color": "#12345"}}, {"Control": {"shape": "star"}}, {"Control": {"size": 0}},
    {"Control": {"size": "big"}}, {"Control": {"line_style": "wavy"}}, {"Control": {"line_width": 40}},
    {"Control": {"pattern": "stripes"}}, {"Control": {"fill": "half"}}, {"Control": {"axis": "top"}},
    {"Control": {"hidden": "yes"}},
])
def test_unknown_settings_and_values_are_refused(bad):
    with pytest.raises(AnalysisError, match="[Ss]eries"):
        payload("column_bar", "treatment_groups", {**WIDE, "series_styles": bad})


def test_empty_settings_and_unknown_series_are_ignored():
    plain, _ = payload("column_bar", "treatment_groups", WIDE)
    pl, meta = payload("column_bar", "treatment_groups",
                       {**WIDE, "series_styles": {"Control": {"color": "", "size": None, "hidden": False},
                                                  "No such group": {"axis": "right", "pattern": "dots"}}})
    assert "_series" not in pl["options"] and "_y2" not in pl["options"] and meta["warnings"] == []
    assert pl["options"]["_color_values"] == plain["options"]["_color_values"]
    assert "_series" not in plain["options"] and "_rich" not in plain["options"] and "_minor" not in plain["options"]


def test_color_beats_group_colors_and_reaches_the_meta():
    pl, meta = payload("column_bar", "treatment_groups",
                       {**WIDE, "group_colors": {"Control": "#111111", "Drug A": "#222222"},
                        "series_styles": {"Control": {"color": "#ABCDEF"}}})
    assert meta["series"][:2] == [{"name": "Control", "color": "#ABCDEF", "axis": "left"},
                                  {"name": "Drug A", "color": "#222222", "axis": "left"}]
    assert [g["color"] for g in meta["groups"]] == pl["options"]["_color_values"]
    assert set(meta["series_features"]) == set(series.KEYS)
    assert "_series" not in pl["options"]                    # a colour needs nothing from the engines


def test_meta_texts_are_the_effective_strings():
    _, meta = payload("column_bar", "treatment_groups", {**WIDE, "title": " My *title* ", "x_label": " "})
    assert meta["texts"] == {"title": "My *title*", "x_label": "", "y_label": "Value", "y2_label": ""}
    _, meta = payload("pie", "contingency", {"category": "Outcome"})
    assert meta["texts"]["x_label"] == meta["texts"]["y_label"] == ""
    assert meta["series_features"] == ["color"] and len(meta["series"]) == 2


def test_single_series_and_no_series():
    _, meta = payload("xy", "regression", {"x": "Age", "y": ["BMI"]})
    assert [s["name"] for s in meta["series"]] == ["BMI"]
    _, meta = payload("corr_matrix", "biomarker_panel", {"columns": ["IL-6", "CRP", "VEGF"]})
    assert meta["series"] == [] and meta["series_features"] == []


def test_features_follow_the_graph():
    feats = lambda gid, data, o: set(payload(gid, data, o)[1]["series_features"])       # noqa: E731
    assert "pattern" not in feats("xy", "regression", XY)
    assert "axis" not in feats("before_after", "paired_bp", {"layout": "wide", "columns": ["Before", "After"]})
    assert feats("ecdf", "treatment_groups", WIDE) == {"color", "line_style", "line_width", "hidden"}
    bubble = feats("bubble", "regression", {"x": "Age", "y": ["Systolic BP"], "size": "BMI"})
    assert not bubble & {"size", "shape", "fill"} and "color" in bubble


def test_resolved_engine_styles():
    pl, _ = payload("column_bar", "treatment_groups",
                    {**WIDE, "series_styles": {"Control": {"fill": "open", "line_style": "dashed", "line_width": 2},
                                               "Drug A": {"pattern": "dots"}, "Drug B": {"pattern": "none"}}})
    s = pl["options"]["_series"]
    assert s["Control"]["open"] and s["Control"]["outline_width"] == 2 and s["Control"]["outline_style"] == "dashed"
    assert s["Drug A"]["pattern"] == "dots" and s["Drug A"]["hatch"].startswith("#")
    assert "Drug B" not in s
    pl, _ = payload("column_scatter", "treatment_groups",
                    {**WIDE, "series_styles": {"Control": {"fill": "open"}, "Drug A": {"shape": "square", "fill": "open"}}})
    assert pl["options"]["_series"]["Control"] == {"shape": "circle_open"}           # on points, fill is the marker's
    assert pl["options"]["_series"]["Drug A"] == {"shape": "square_open"}


# ------------------------------------------------------------------ hidden
def test_hidden_series_leave_the_drawing_but_not_the_legend_list():
    pl, meta = payload("box", "treatment_groups", {**WIDE, "stat_test": "welch",
                                                   "series_styles": {"Drug A": {"hidden": True}}})
    assert pl["computed"]["groups"] == ["Control", "Drug B"]
    assert list(pl["frames"]["main"]["group"].cat.categories) == ["Control", "Drug B"]
    assert pl["options"]["_color_names"] == ["Control", "Drug B"]
    assert all("Drug A" not in (b["g1"], b["g2"]) for b in pl["computed"]["brackets"])
    assert meta["series"][1] == {"name": "Drug A", "color": meta["series"][1]["color"], "axis": "left", "hidden": True}
    assert [g["name"] for g in meta["groups"]] == ["Control", "Drug A", "Drug B"]     # swatches stay put
    # the others keep their colours
    assert pl["options"]["_color_values"][1] == meta["series"][2]["color"]


def test_hiding_a_category_of_a_count_chart():
    pl, _ = payload("count_bar", "contingency", {"x": "Outcome", "series_styles": {"Responder": {"hidden": True}}})
    assert pl["computed"]["x_levels"] == ["Non-responder"] and len(pl["frames"]["counts"]) == 1


def test_hiding_everything_is_refused():
    with pytest.raises(AnalysisError, match="hidden"):
        payload("column_bar", "treatment_groups",
                {**WIDE, "series_styles": {g: {"hidden": True} for g in WIDE["columns"]}})


# ------------------------------------------------------------------ right axis
MIXED = {"Small": [1.0, 2.0, 3.0, 2.5], "Large": [1000.0, 1500.0, 2000.0, 1700.0]}
MIXED_WIDE = {"layout": "wide", "columns": ["Small", "Large"]}
RIGHT = {"series_styles": {"Large": {"axis": "right"}}}


def test_right_axis_ranges_and_mapping():
    pl, meta = payload("column_bar", table(MIXED), {**MIXED_WIDE, **RIGHT, "error": "sd"})
    o = pl["options"]
    left_lo, left_hi = o["_y_range"]
    assert left_lo == 0 and 3 <= left_hi < 5                               # the left axis fits the left data only
    y2 = o["_y2"]
    assert y2["min"] == 0 and 2000 <= y2["max"] < 2600 and y2["names"] == ["Large"] and y2["title"] == "Large"
    assert meta["series"][1]["axis"] == "right" and meta["texts"]["y2_label"] == "Large"
    assert meta["y2"]["max"] == y2["max"]
    sec = series.Secondary(y2)
    main, summ = pl["frames"]["main"], pl["frames"]["summary"]
    large = main[main["group"] == "Large"]["value"].to_numpy()
    assert large.max() <= left_hi                                          # mapped into left coordinates ...
    assert np.allclose(sec.to_right(large), MIXED["Large"])                # ... and exactly invertible
    row = summ[summ["group"] == "Large"].iloc[0]
    values = np.array(MIXED["Large"])
    assert np.allclose(sec.to_right([row["center"], row["lo"], row["hi"]]),
                       [values.mean(), values.mean() - values.std(ddof=1), values.mean() + values.std(ddof=1)])
    assert np.allclose(main[main["group"] == "Small"]["value"], MIXED["Small"])      # left series untouched
    assert np.allclose(sec.to_right(y2["at"]), [float(t.replace("−", "-")) for t in y2["labels"]])


def test_right_axis_user_limits_log_scale_and_labels():
    pl, _ = payload("column_scatter", table(MIXED), {**MIXED_WIDE, **RIGHT, "y2_min": 500, "y2_max": 4000,
                                                     "y2_label": "Titer (mL^{-1})"})
    y2 = pl["options"]["_y2"]
    assert (y2["min"], y2["max"], y2["title"]) == (500, 4000, "Titer (mL^{-1})") and y2["title"] in pl["options"]["_rich"]
    pl, _ = payload("column_scatter", table(MIXED), {**MIXED_WIDE, **RIGHT, "y2_scale": "log10", "y2_label": " "})
    y2 = pl["options"]["_y2"]
    assert y2["scale"] == "log10" and y2["min"] > 100 and y2["title"] == ""
    sec = series.Secondary(y2)
    assert np.allclose(sec.to_right(pl["frames"]["main"].query("group == 'Large'")["value"]), MIXED["Large"])


def test_bars_on_both_axes_share_their_zero():
    data = table({"Small": [-1.0, -2.0, -1.5], "Large": [1000.0, 1500.0, 2000.0]})
    pl, _ = payload("column_bar", data, {**MIXED_WIDE, **RIGHT})
    o = pl["options"]
    sec = series.Secondary(o["_y2"])
    assert abs(float(sec.to_left(0.0))) < 1e-9 and o["_y2"]["bars"] == pytest.approx({"Small": 0.0, "Large": 0.0})


def test_log_axes_filter_each_series_by_its_own_axis():
    data = table({"x": [1.0, 2.0, 3.0], "a": [-1.0, 0.0, 2.0], "b": [10.0, 100.0, 1000.0]})
    pl, meta = payload("xy", data, {"x": "x", "y": ["a", "b"], "y2_scale": "log10",
                                    "series_styles": {"b": {"axis": "right"}}})
    assert len(pl["frames"]["main"]) == 6 and not meta["warnings"]          # a keeps its values ≤ 0 on linear
    assert meta["texts"]["y_label"] == "a" and meta["texts"]["y2_label"] == "b"


def test_brackets_across_the_axes_are_not_drawn():
    pl, meta = payload("column_bar", "treatment_groups",
                       {**WIDE, "stat_test": "welch", "series_styles": {"Drug B": {"axis": "right"}}})
    assert {(b["g1"], b["g2"]) for b in pl["computed"]["brackets"]} == {("Control", "Drug A")}
    assert any("right" in w for w in meta["warnings"])


@pytest.mark.parametrize("gid,data,options,word", [
    ("grouped_bar", "two_way", {**TWO, "position": "stack"}, "stacked"),
    ("box", "treatment_groups", {**WIDE, "flip": True}, "horizontal"),
    ("column_bar", "treatment_groups", {**WIDE, "y_break": True}, "broken"),
    ("box", "two_way", {"layout": "long", "dep": "Response", "group": "Treatment", "facet": "Sex"}, "panels"),
    ("superplot", "superplot_cells", {"dep": "Cell speed (µm/h)", "group": "Treatment", "replicate": "Replicate"}, None),
    ("before_after", "paired_bp", {"layout": "wide", "columns": ["Before", "After"]}, "one Y axis"),
])
def test_right_axis_falls_back_to_the_left(gid, data, options, word):
    name = payload(gid, data, options)[1]["series"][-1]["name"]
    pl, meta = payload(gid, data, {**options, "series_styles": {name: {"axis": "right"}}})
    assert "_y2" not in pl["options"] and all(s["axis"] == "left" for s in meta["series"])
    if word:                                                 # (superplots ignore the setting altogether)
        assert any(word in w and "left" in w for w in meta["warnings"]), meta["warnings"]


def test_everything_on_the_right_is_drawn_on_the_left():
    pl, meta = payload("column_bar", table(MIXED),
                       {**MIXED_WIDE, "series_styles": {g: {"axis": "right"} for g in MIXED}})
    assert "_y2" not in pl["options"] and any("left" in w for w in meta["warnings"])


def test_plotly_right_axis_and_hover_values():
    fig = figure("xy", table({"x": [1.0, 2.0, 3.0], "a": [1.0, 2.0, 3.0], "b": [100.0, 200.0, 300.0]}),
                 {"x": "x", "y": ["a", "b"], "series_styles": {"b": {"axis": "right"}}})
    axes = [v for k, v in fig["layout"].items() if k.startswith("yaxis") and v.get("side") == "right"]
    assert len(axes) == 1 and axes[0]["overlaying"] == "y" and axes[0]["title"]["text"] == "<b>b</b>"      # bold in this theme
    assert "200" in axes[0]["ticktext"]
    b = next(t for t in fig["data"] if t.get("legendgroup") == "b" and "customdata" in t)
    assert [row[0] for row in b["customdata"]] == pytest.approx([100, 200, 300]) and "%{y" not in b["hovertemplate"]
    bars = figure("column_bar", table(MIXED), {**MIXED_WIDE, **RIGHT})
    hover = [t["hovertext"][0] for t in bars["data"] if t["type"] == "bar" and t.get("legendgroup") == "Large"]
    assert "1550" in hover[0]


@pytest.mark.parametrize("engine", ENGINES)
@pytest.mark.parametrize("gid,data,options", [
    ("column_scatter", "treatment_groups", WIDE), ("column_bar", "treatment_groups", WIDE),
    ("box", "treatment_groups", WIDE), ("violin", "treatment_groups", WIDE), ("raincloud", "treatment_groups", WIDE),
    ("grouped_bar", "two_way", TWO), ("grouped_box", "two_way", TWO), ("grouped_violin", "two_way", TWO),
    ("grouped_points", "two_way", TWO), ("interaction_line", "two_way", TWO), ("xy", "regression", XY),
])
def test_right_axis_renders(engine, gid, data, options):
    name = payload(gid, data, options)[1]["series"][-1]["name"]
    right = {**options, "series_styles": {name: {"axis": "right"}}, "y2_label": "RIGHTAXIS"}
    assert shot(engine, gid, data, right) != shot(engine, gid, data, options)
    if engine == "plotly":
        assert "RIGHTAXIS" in shot(engine, gid, data, right)
    elif engine == "ggplot2" or gid == "xy":
        assert "RIGHTAXIS" in svg_text(engine, gid, data, right)


# ------------------------------------------------------------- styles drawn
# (graph, data, options, settings that must each change the drawing)
FAMILIES = [
    ("column_bar", "treatment_groups", {**WIDE, "show_points": True},
     ["color", "shape", "size", "line_style", "line_width", "pattern", "fill", "hidden"]),
    ("box", "treatment_groups", {**WIDE, "show_points": True}, ["color", "line_width", "pattern", "fill", "hidden"]),
    ("violin", "treatment_groups", WIDE, ["line_style", "pattern", "fill"]),
    ("raincloud", "treatment_groups", WIDE, ["shape", "pattern", "fill"]),
    ("column_scatter", "treatment_groups", WIDE, ["shape", "size", "line_style", "line_width", "fill"]),
    ("before_after", "paired_bp", {"layout": "wide", "columns": ["Before", "After"]}, ["color", "shape", "size", "fill"]),
    ("grouped_bar", "two_way", TWO, ["shape", "size", "pattern", "fill", "line_width", "hidden"]),
    ("grouped_bar", "two_way", {**TWO, "position": "stack"}, ["pattern", "fill"]),
    ("grouped_box", "two_way", {**TWO, "show_points": True}, ["pattern", "size"]),
    ("grouped_violin", "two_way", TWO, ["pattern", "fill"]),
    ("grouped_points", "two_way", TWO, ["shape", "size", "line_width"]),
    ("interaction_line", "two_way", TWO, ["shape", "size", "line_style", "line_width", "fill", "hidden"]),
    ("xy", "regression", XY, ["color", "shape", "size", "line_style", "line_width", "fill", "hidden"]),
    ("histogram", "regression", {"layout": "long", "dep": "Systolic BP", "group": "Sex"}, ["pattern", "fill", "hidden"]),
    ("count_bar", "contingency", {"x": "Treatment", "group": "Outcome"}, ["pattern", "fill", "hidden"]),
    ("density", "treatment_groups", WIDE, ["line_style", "line_width", "hidden"]),
    ("ridgeline", "treatment_groups", WIDE, ["line_style", "line_width"]),
    ("ecdf", "treatment_groups", WIDE, ["line_style", "line_width", "hidden"]),
    ("survival", "survival", {"time": "Months", "event": "Status", "group": "Arm", "risk_table": True},
     ["color", "line_style", "line_width", "hidden"]),
    ("roc", "diagnostic", {"outcome": "Status", "positive": "Disease", "predictors": ["Marker A", "Marker B"]},
     ["line_style", "line_width", "hidden"]),
]
VALUES = {"color": "#13F0A7", "shape": "triangle", "size": 12.0, "line_style": "dotted", "line_width": 5.0,
          "pattern": "cross", "fill": "open", "hidden": True}


@pytest.mark.parametrize("engine", ENGINES)
@pytest.mark.parametrize("gid,data,options,keys", FAMILIES,
                         ids=[f"{f[0]}{'-stack' if f[2].get('position') else ''}" for f in FAMILIES])
def test_every_setting_shows(engine, gid, data, options, keys):
    meta = payload(gid, data, options)[1]
    assert set(keys) <= set(meta["series_features"])
    name = meta["series"][0]["name"]
    plain = shot(engine, gid, data, options)
    for key in keys:
        styled = shot(engine, gid, data, {**options, "series_styles": {name: {key: VALUES[key]}}})
        assert styled != plain, f"{gid} / {engine}: “{key}” changes nothing"


@pytest.mark.parametrize("engine", ENGINES)
@pytest.mark.parametrize("extra", [
    {"facet": "Sex"}, {"flip": True}, {"y_scale": "log10"}, {"theme": "dark", "transparent": True},
    {"y_break": True, "y_break_from": 10, "y_break_to": 30}, {"legend_position": "inside_tl", "stat_test": "welch"},
])
def test_styles_with_other_options(engine, extra):
    every = {"color": "#2266AA", "shape": "square", "size": 7, "line_style": "dashed", "line_width": 2,
             "pattern": "diagonal", "fill": "open"}
    options = {**TWO, **extra, "series_styles": {"Female": every, "Male": {**every, "pattern": "dots", "fill": "solid"}}}
    assert shot(engine, "grouped_bar", "two_way", options)


@pytest.mark.parametrize("engine", ENGINES)
def test_summary_data_with_styles_and_a_right_axis(engine):
    data = table({"Dose": [1.0, 2.0, 1.0, 2.0], "Drug": ["A", "A", "B", "B"], "Mean": [2.0, 3.0, 200.0, 350.0],
                  "SD": [0.2, 0.3, 20.0, 30.0], "N": [4.0, 4.0, 4.0, 4.0]})
    options = {"layout": "summary", "x": "Dose", "group": "Drug", "mean": "Mean", "error_col": "SD", "n": "N",
               "series_styles": {"B": {"axis": "right", "shape": "triangle"}}}
    pl, _ = payload("xy", data, options)
    assert pl["options"]["_y2"]["max"] >= 380 and pl["options"]["_y_range"][1] < 4
    assert shot(engine, "xy", data, options)


@pytest.mark.parametrize("engine", ENGINES)
def test_excluded_values_stay_on_their_own_axis(engine):
    data = table(MIXED)
    data["columns"][1]["values"][0] = None
    data["columns"][1]["excluded"] = [[0, 5000.0]]
    options = {**MIXED_WIDE, **RIGHT, "show_excluded": True}
    pl, _ = payload("column_scatter", data, options)
    ex, y2 = pl["frames"]["excluded"], pl["options"]["_y2"]
    assert ex["real"].tolist() == [5000.0] and y2["max"] >= 5000
    assert np.allclose(series.Secondary(y2).to_right(ex["value"]), 5000)
    assert shot(engine, "column_scatter", data, options)


# ---------------------------------------------------------------------- markup
def test_markup_parsing():
    assert markup.parse("CFU mL^{-1} of *E. coli*") == [("CFU mL", 0, False), ("-1", 1, False), (" of ", 0, False),
                                                       ("E. coli", 0, True)]
    assert markup.parse("*K*_{m}") == [("K", 0, True), ("m", -1, False)]
    assert markup.plain("IC_{50} (*n*=3)") == "IC50 (n=3)"
    for literal in ("*P<0.05, **P<0.01", "p < 0.05*, n.s.", "5 * 3 * 2", "HLA-A*02:01", "CYP2D6 *1/*2", "a * b*",
                    "(*) P<0.05 (*)", "x^2 and y_1", "A {b} c"):
        assert not markup.has_markup(literal), literal
        assert markup.mathtext(literal) == literal and markup.html(literal) == literal.replace("<", "&lt;")
    assert markup.join(markup.parse("*E. coli* x^{2}")) == "*E. coli* x^{2}"
    assert markup.html("<b>^{2}</b>") == "&lt;b&gt;<sup>2</sup>&lt;/b&gt;"
    assert markup.wrap("a^{long one} *two words*", lambda s: len(s) > 12) == ["a^{long one}", "*two words*"]


@pytest.mark.parametrize("engine", ENGINES)
def test_markup_is_typeset(engine):
    options = {**WIDE, "title": "*Escherichia coli* at IC_{50}", "y_label": "CFU mL^{-1} (cost $5, 10%)",
               "x_label": "x_{a_b} & *50% #1*", "caption": "*P<0.05, **P<0.01", "legend_title": "*G*^{*}",
               "legend_position": "right"}
    if engine == "plotly":
        text = shot(engine, "column_bar", "treatment_groups", options)
        assert "<i>Escherichia coli</i> at IC<sub>50</sub>" in text and "CFU mL<sup>-1</sup>" in text
        assert "IC_{50}" not in text and "*P&lt;0.05, **P&lt;0.01" in text
    else:
        text = svg_text(engine, "column_bar", "treatment_groups", options)
        assert "IC_{50}" not in text and "^{" not in text and "*Escherichia" not in text
        squeezed = text.replace(" ", "")                    # mathtext places its glyphs one by one
        assert "Escherichia" in squeezed and "0.05" in squeezed


@pytest.mark.parametrize("engine", ENGINES)
def test_long_marked_up_title_wraps_and_multi_line_works(engine):
    options = {**WIDE, "title": "*Saccharomyces cerevisiae* growth at OD_{600} after exposure to H_{2}O_{2} " * 2,
               "y_label": "first line\nsecond^{2}"}
    assert shot(engine, "column_bar", "treatment_groups", options)


# ----------------------------------------------------------------- minor ticks
@pytest.mark.parametrize("engine", ENGINES)
@pytest.mark.parametrize("extra", [{}, {"y_scale": "sqrt", "y_tick_step": 20}, {"tick_direction": "in"}])
def test_minor_ticks(engine, extra):
    options = {"x": "Age", "y": ["Systolic BP"], **extra}
    assert shot(engine, "xy", "regression", {**options, "minor_ticks": True}) \
        != shot(engine, "xy", "regression", options)


@pytest.mark.parametrize("engine", ENGINES)
@pytest.mark.parametrize("gid,data,options", [
    ("column_bar", "treatment_groups", {**WIDE, "flip": True}),
    ("survival", "survival", {"time": "Months", "event": "Status", "group": "Arm", "risk_table": True}),
    ("xy", "regression", {"x": "Age", "y": ["Systolic BP"], "facet": "Sex"}),
])
def test_minor_ticks_on_other_layouts(engine, gid, data, options):
    assert shot(engine, gid, data, {**options, "minor_ticks": True}) != shot(engine, gid, data, options)
