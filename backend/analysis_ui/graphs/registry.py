"""Graph registry and the render pipeline.

    spec = {"type": "column_bar", "engine": "matplotlib" | "ggplot2",
            "options": {...}}
    image_bytes, meta = render_graph(spec, data, fmt="svg")

Pipeline: options are cleaned against the type's schema -> the type's
``prepare`` function turns the user's data into tidy *frames* plus
*computed* statistics (error bars, significance brackets, fitted curves,
Kaplan–Meier steps ...) -> shared style is resolved -> the chosen engine only
has to draw.
"""
from __future__ import annotations

import copy
import logging
import os
import tempfile
from dataclasses import dataclass, field
from typing import Callable

import pandas as pd

from ..core.context import Context
from ..core.dataset import excluded_frame, frame_to_r, jsonable, to_frame
from ..core.errors import AnalysisError
from ..core.registry import clean_options
from . import axes, markup, series, style

log = logging.getLogger("analysis_ui")

CATEGORIES = ["Column", "Grouped", "XY", "Distribution", "Survival",
              "Parts of whole", "Matrix", "Specialized"]
ENGINES = ("matplotlib", "ggplot2", "plotly")
FORMATS = {"svg": "image/svg+xml", "png": "image/png", "pdf": "application/pdf",
           "tiff": "image/tiff", "jpg": "image/jpeg", "eps": "application/postscript"}


@dataclass
class Prepared:
    frames: dict[str, pd.DataFrame] = field(default_factory=dict)
    computed: dict = field(default_factory=dict)
    color_keys: list[str] = field(default_factory=list)
    x_label: str = ""
    y_label: str = ""
    legend_title: str = ""
    warnings: list[str] = field(default_factory=list)
    single_color: bool = False                 # all colour keys share one colour
    default_colors: dict = field(default_factory=dict)   # key -> hex, beats the palette


@dataclass
class GraphDef:
    id: str
    name: str
    category: str
    description: str
    render_type: str
    options: list[dict]
    prepare: Callable[[Context], Prepared]
    icon: str = ""

    def public(self) -> dict:
        from .. import help as _help
        guide = _help.graph_guide(self.id) or _help.graph_guide(self.render_type)
        options = _help.apply_option_help(self.options, _help.common_option_help(), _help.style_option_help(),
                                          (guide or {}).get("options"))
        return {"id": self.id, "name": self.name, "category": self.category,
                "description": self.description, "render_type": self.render_type,
                "icon": self.icon or self.render_type, "options": options, "guide": _help.public_guide(guide)}


GRAPHS: dict[str, GraphDef] = {}


def graph(*, id: str, name: str, category: str, description: str, options: list[dict],
          features: set[str], prepare: Callable[[Context], Prepared], icon: str = "") -> GraphDef:
    if id in GRAPHS:
        raise ValueError(f"Duplicate graph id: {id}")
    if category not in CATEGORIES:
        raise ValueError(f"Unknown graph category: {category}")
    full = list(options) + style.style_options(features)
    names = [o["name"] for o in full]
    dup = {n for n in names if names.count(n) > 1}
    if dup:
        raise ValueError(f"Duplicate option names in graph {id}: {dup}")
    d = GraphDef(id=id, name=name, category=category, description=description,
                 render_type=id, options=full, prepare=prepare, icon=icon)
    GRAPHS[id] = d
    return d


def variant(*, of: str, id: str, name: str, description: str, defaults: dict,
            category: str | None = None, icon: str = "") -> GraphDef:
    """A gallery entry that is another type with different default options."""
    base = GRAPHS[of]
    opts = copy.deepcopy(base.options)
    known = {o["name"] for o in opts}
    for k in defaults:
        if k not in known:
            raise ValueError(f"variant {id}: unknown option {k}")
    for o in opts:
        if o["name"] in defaults:
            o["default"] = defaults[o["name"]]
    d = GraphDef(id=id, name=name, category=category or base.category, description=description,
                 render_type=base.render_type, options=opts, prepare=base.prepare, icon=icon or id)
    GRAPHS[id] = d
    return d


def _label(user: str | None, default: str) -> str:
    if user is None or user == "":
        return default or ""
    return user.strip()        # a single space hides the label


def _texts(d: GraphDef, o: dict) -> dict:
    """The effective title and axis titles (markup as typed; "" = none drawn)."""
    names = {opt["name"] for opt in d.options}
    lab = o["_labels"]
    return {"title": lab["title"], "x_label": lab["x"].strip() if "x_label" in names else "",
            "y_label": lab["y"].strip() if "y_label" in names else "",
            "y2_label": o["_y2"]["title"] if "_y2" in o else ""}


def _rich_texts(o: dict, texts: dict) -> dict:
    """``{string: runs}`` for every drawn label that has markup (for the ggplot2
    engine; the Python engines parse the strings themselves)."""
    strings = list(o["_labels"].values())
    if "_y2" in o:
        strings += [o["_y2"]["title"], *o["_y2"]["labels"]]
    return {s: [list(r) for r in markup.parse(s)] for s in strings if markup.has_markup(s)}


def _summary_request(d: GraphDef, given: dict | None) -> dict:
    """Requests with ``layout="summary"`` (pre-computed means): refuse the types
    that need individual values, and file an SD / SEM column sent as ``error``
    (the name the analyses use) under ``error_col`` — on a graph, ``error`` is
    the kind of error bar."""
    given = dict(given or {})
    if given.get("layout") != "summary":
        return given
    schema = {o["name"]: o for o in d.options}
    if not any(c["value"] == "summary" for c in schema.get("layout", {}).get("choices", [])):
        raise AnalysisError(
            f"This graph ({d.name}) needs the individual values, and a summary table only has means. Use a bar "
            "graph, scatter dot plot, grouped bar graph, grouped scatter, interaction plot or XY graph, or enter "
            "the raw values.")
    error = given.get("error")
    if error and error not in [c["value"] for c in schema["error"]["choices"]]:
        given.pop("error")
        if not given.get("error_col"):
            given["error_col"] = error
    return given


def build_payload(spec: dict, data: dict | None) -> tuple[dict, dict]:
    """Everything an engine needs (``payload``) plus ``meta`` for the UI."""
    d = GRAPHS.get(spec.get("type", ""))
    if d is None:
        raise AnalysisError(f"Unknown graph type: {spec.get('type')}")
    opts = clean_options(d.options, _summary_request(d, spec.get("options")))
    if "series_styles" in opts:
        opts["series_styles"] = series.clean((spec.get("options") or {}).get("series_styles", opts["series_styles"]))
    df = to_frame(data)
    ctx = Context(df, opts, excluded=excluded_frame(data, df))
    ctx._labels = {o["name"]: o["label"] for o in d.options}
    prep = d.prepare(ctx)
    o = style.resolve(opts, prep.color_keys, single=prep.single_color,
                      default_colors=prep.default_colors)
    o["_labels"] = {
        "title": (o.get("title") or "").strip(),
        "subtitle": (o.get("subtitle") or "").strip(),
        "caption": (o.get("caption") or "").strip(),
        "x": _label(o.get("x_label"), prep.x_label),
        "y": _label(o.get("y_label"), prep.y_label),
        "legend": _label(o.get("legend_title"), prep.legend_title),
    }
    # series styles, hidden series and the right-hand axis (before breaks and insets: they see what is drawn)
    meta_series, series_features = series.apply(d.render_type, o, prep, bool(prep.computed.get("facets")))
    axes.resolve(d.render_type, o, prep.frames, prep.computed, prep.warnings)   # broken axes, inset
    texts = _texts(d, o)
    if o.get("minor_ticks"):                                   # linear axes (log axes have minor ticks already)
        o["_minor"] = [a for a in ("x", "y") if f"{a}_scale" in o and o[f"{a}_scale"] in ("linear", "sqrt")]
    rich = _rich_texts(o, texts)
    if rich:
        o["_rich"] = rich
    payload = {"type": d.render_type, "options": o, "frames": prep.frames,
               "computed": prep.computed}
    meta = {"groups": [{"name": s["name"], "color": s["color"]} for s in meta_series],       # hidden ones included
            "series": meta_series, "series_features": series_features, "texts": texts,
            "warnings": prep.warnings, "type": d.id}
    if "_y2" in o:
        meta["y2"] = {k: o["_y2"][k] for k in ("min", "max", "scale")}
    return payload, meta


def render_graph(spec: dict, data: dict | None, fmt: str = "svg", dpi: int = 300,
                 editable_text: bool = False) -> tuple[bytes, dict]:
    """Render to ``fmt`` (svg | png | pdf | tiff | jpg | eps). Raises AnalysisError
    with a user-facing message when the graph cannot be drawn."""
    if fmt not in FORMATS:
        raise AnalysisError(f"Unsupported image format: {fmt}")
    engine = spec.get("engine") or "matplotlib"
    if engine not in ENGINES:
        raise AnalysisError(f"Unknown graph engine: {engine}")
    payload, meta = build_payload(spec, data)
    payload.update(format=fmt, dpi=int(dpi), editable_text=bool(editable_text))
    meta["engine"] = engine
    if engine == "plotly":
        from .plotly_engine import render as plotly_render
        return plotly_render(payload), meta
    if engine == "matplotlib":
        from ..core.plotstyle import MPL_LOCK
        from .mpl import render as mpl_render
        with MPL_LOCK:
            return mpl_render(payload), meta
    from ..core.rbridge import pool
    from . import svgtext
    fd, path = tempfile.mkstemp(suffix="." + fmt, prefix="aui-graph-")
    os.close(fd)
    try:
        reply = pool().call({
            "kind": "graph", "type": payload["type"], "options": jsonable(payload["options"]),
            "frames": {k: frame_to_r(v) for k, v in payload["frames"].items()},
            "computed": jsonable(payload["computed"]),
            "format": fmt, "dpi": int(dpi), "editable_text": bool(editable_text), "file": path,
            "can_convert": svgtext.can_convert_to_pdf()})
        with open(path, "rb") as fh:
            data = fh.read()
        if reply and reply.get("portable"):        # drawn with svglite: see graphs/svgtext.py
            data = svgtext.convert(data, fmt)
        return data, meta
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass


def graph_figure(spec: dict, data: dict | None) -> tuple[dict, dict]:
    """The interactive (Plotly) figure of a graph: ``(figure JSON, meta)``."""
    payload, meta = build_payload(spec, data)
    meta["engine"] = "plotly"
    from .plotly_engine import figure
    return figure(payload), meta


def plotly_status() -> dict:
    """Whether the interactive engine and its static export are installed."""
    import importlib.util
    return {"available": importlib.util.find_spec("plotly") is not None,
            "export": importlib.util.find_spec("kaleido") is not None}
