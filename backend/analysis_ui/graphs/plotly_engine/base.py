"""Shared machinery of the Plotly engine.

:class:`Plot` collects traces, in-plot texts and shapes for one render and
turns them into a Plotly figure dict in :meth:`Plot.finish`. It mirrors the
matplotlib engine (``graphs/mpl/base.py``) so that the per-type drawers read
the same way: flip-aware helpers taking *(category, value)* pairs, numeric
axes configured from the ``x_*`` / ``y_*`` options, hooks for geometry that
needs the final size of the plot area, facets, legend rules.

How the layout works
--------------------
Plotly cannot measure text for us, so the engine does its own layout in
pixels: text is measured with the real font file (Pillow), the header,
caption, legend, tick labels and axis titles are given exact strips, and what
is left is the plot rectangle. The figure margins are set to 0 and every axis
gets an explicit ``domain`` — "paper" coordinates are therefore *figure
fractions*, which makes annotations, legends and shared titles easy to place.
``automargin`` stays on as a safety net: if a browser font is wider than the
measured one, Plotly shrinks the plot a little instead of clipping a label.

Units: the figure is ``inches × 96`` px and every size given in points is
converted with ``PT`` (96/72), so a static export at ``scale = dpi / 96`` has
the same proportions as the matplotlib / ggplot2 output.

Scales: ``log10`` / ``log2`` use Plotly's log axis (log2 with explicit ticks);
``sqrt`` has no native axis type, so values are transformed at the very end
(:meth:`Plot._apply_sqrt`) and the ticks are relabelled; hover texts keep
showing the original values. A broken axis (``graphs/axes.py``) works the same
way with its piecewise-linear scale; such an axis cannot be zoomed, because
its gap band and break marks are placed for the range it was drawn with.
"""
from __future__ import annotations

import html
import math
import re
from functools import lru_cache

import numpy as np

from ..mpl.base import (FALLBACK_COLOR, SHAPE_CYCLE, beeswarm, contrast_text, darken, excluded_color, kde_curve,  # noqa: F401
                        lighten, luminance, mix, point_style as _mpl_point_style, rgb, scale_fwd, scale_inv,
                        tidy_labels)

from .. import markup
from ..axes import BreakScale, break_scale, split_polyline
from ..series import Secondary

PT = 96.0 / 72.0                                     # pixels per typographic point
Z_REF, Z_BAND, Z_FILL, Z_LINE, Z_POINT, Z_SUMMARY, Z_TEXT = 1.5, 2.0, 2.5, 3.0, 4.0, 5.0, 6.0

CENTER_NAMES = {"mean": "Mean", "median": "Median", "geomean": "Geometric mean"}
ERROR_NAMES = {"sd": "SD", "sem": "SEM", "ci95": "95% CI", "iqr": "IQR", "range": "Range"}

CONFIG = {"displaylogo": False, "responsive": False,
          "modeBarButtonsToRemove": ["lasso2d", "select2d", "autoScale2d"],
          "toImageButtonOptions": {"format": "png", "scale": 3}}


# ------------------------------------------------------------------- small
def esc(s) -> str:
    """Text -> Plotly pseudo-HTML (escaped; newlines become <br>)."""
    return html.escape(str(s), quote=False).replace("\n", "<br>")


def fmt(v, digits: int = 4) -> str:
    """A number for hover texts: 4 significant digits, real minus sign."""
    try:
        v = float(v)
    except (TypeError, ValueError):
        return str(v)
    if not math.isfinite(v):
        return "–"
    if v == int(v) and abs(v) < 1e15:
        return str(int(v)).replace("-", "−")
    return format(v, f".{digits}g").replace("-", "−")


def rgba(c, alpha: float = 1.0) -> str:
    r, g, b = rgb(c)
    return f"rgba({round(r * 255)},{round(g * 255)},{round(b * 255)},{round(float(alpha), 3)})"


def lst(a) -> list:
    """Numbers -> plain list with None for NaN / inf."""
    out = []
    for v in np.asarray(a, dtype=float).ravel().tolist():
        out.append(v if math.isfinite(v) else None)
    return out


def clean(obj):
    """Make a nested structure plain-JSON safe (no numpy types, NaN -> None)."""
    if isinstance(obj, dict):
        return {str(k): clean(v) for k, v in obj.items() if not str(k).startswith("_")}
    if isinstance(obj, (list, tuple)):
        return [clean(v) for v in obj]
    if isinstance(obj, np.ndarray):
        return clean(obj.tolist())
    if isinstance(obj, (np.floating, float)):
        v = float(obj)
        return v if math.isfinite(v) else None
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    if obj is None or isinstance(obj, (str, int, bool)):
        return obj
    return str(obj)


# ------------------------------------------------------------- text metrics
_SERIF = ("serif", "times")
_MONO = ("mono", "courier")


def css_family(family: str) -> str:
    """The chosen font with web fallbacks of the same class."""
    low = (family or "").lower()
    if any(k in low for k in _MONO):
        rest = ["Liberation Mono", "Courier New", "monospace"]
    elif any(k in low for k in _SERIF) and "sans" not in low:
        rest = ["Liberation Serif", "Times New Roman", "Times", "serif"]
    else:
        rest = ["Liberation Sans", "Arial", "Helvetica", "sans-serif"]
    names = [family] + [r for r in rest if r != family] if family else rest
    return ", ".join(f'"{n}"' if " " in n and n not in ("sans-serif",) else n for n in names)


@lru_cache(maxsize=32)
def _pil_font(family: str, bold: bool):
    try:
        from matplotlib import font_manager as fm
        from PIL import ImageFont
        path = fm.findfont(fm.FontProperties(family=[family, "DejaVu Sans"], weight="bold" if bold else "normal"))
        return ImageFont.truetype(path, 100)
    except Exception:                                # no font file: fall back to an average glyph width
        return None


@lru_cache(maxsize=50000)
def _line_w100(family: str, bold: bool, line: str) -> float:
    f = _pil_font(family, bold)
    if f is None:
        return 55.0 * len(line) * (1.07 if bold else 1.0)
    try:
        return float(f.getlength(line))
    except Exception:
        return 55.0 * len(line)


_TAG = re.compile(r"<(?!br)[^>]*>")


def text_size(text: str, size_px: float, family: str, bold: bool = False) -> tuple[float, float]:
    """Width and height in px of a (possibly multi-line) Plotly string."""
    s = _TAG.sub("", str(text)).replace("<br>", "\n")
    s = html.unescape(s)
    lines = s.split("\n")
    w = max(_line_w100(family, bold, ln) for ln in lines) * size_px / 100.0
    return w, len(lines) * size_px * 1.2


# ------------------------------------------------------------------ markers
#            plotly symbol, size factor (so the marks have the same extent as matplotlib's)
_MARKERS = {"circle": ("circle", 1.0), "square": ("square", 0.88), "triangle": ("triangle-up", 0.94),
            "diamond": ("diamond", 0.83)}
LINE_CYCLE = [None, (5, 2), (1, 1.6), (5, 2, 1, 2), (8, 2, 2, 2)]
LINE_STYLES = {"solid": None, "dashed": (5, 2), "dotted": (1, 1.6)}
HATCHES = {"diagonal": "/", "back_diagonal": "\\", "cross": "x", "horizontal": "-", "vertical": "|", "dots": "."}


def hatch(shape: str, color: str) -> dict:
    """A Plotly fill pattern drawn over the fill colour."""
    return {"shape": HATCHES[shape], "fgcolor": color, "size": 7, "solidity": 0.22 if shape == "dots" else 0.18,
            "fillmode": "overlay", "fgopacity": 1.0}


def point_style(shape: str, color, size: float, alpha: float = 1.0, point_color: str = "group",
                ink: str = "#111111", on_fill: bool = False) -> dict:
    """Same decisions as the matplotlib engine (fill / rim / open), with a
    Plotly symbol. ``d`` stays the marker diameter in points."""
    st = _mpl_point_style(shape, color, size, alpha, point_color, ink, on_fill)
    sym, k = _MARKERS.get((shape or "circle").replace("_open", ""), _MARKERS["circle"])
    st["d"] = max(float(size), 0.1) * k
    st["symbol"] = sym + ("-open" if st["fc"] == "none" else "")
    return st


def marker(st: dict, size=None) -> dict:
    """``point_style`` result -> Plotly ``marker`` dict (sizes in px)."""
    d = (st["d"] if size is None else size)
    d = [round(float(v) * PT, 2) for v in d] if isinstance(d, (list, np.ndarray)) else round(float(d) * PT, 2)
    if st["fc"] == "none":                           # open symbols take the stroke from marker.color
        return {"symbol": st["symbol"], "size": d, "color": st["ec"], "opacity": st["alpha"],
                "line": {"width": round(st["lw"] * PT, 2), "color": st["ec"]}}
    m = {"symbol": st["symbol"], "size": d, "color": st["fc"], "opacity": st["alpha"],
         "line": {"width": round(st["lw"] * PT, 2) if st["ec"] != "none" else 0}}
    if st["ec"] != "none":
        m["line"]["color"] = st["ec"]
    return m


def dash(pattern, lw_pt: float) -> str:
    """matplotlib-style dash pattern (in line widths) -> Plotly dash string."""
    if not pattern:
        return "solid"
    k = max(lw_pt, 0.5) * PT
    return ",".join(f"{round(v * k, 1)}px" for v in pattern)


# --------------------------------------------------------------------- ticks
def nice_step(span: float, max_ticks: int) -> float:
    """Smallest 1–2–5 step that needs at most ``max_ticks`` intervals."""
    if not span > 0 or not math.isfinite(span):
        return 1.0
    raw = span / max(max_ticks, 1)
    e = math.floor(math.log10(raw))
    for m in (1, 2, 5, 10):
        if m * 10 ** e >= raw * 0.999999:
            return float(m * 10 ** e)
    return float(10 ** (e + 1))


def _five(step: float) -> bool:
    """Does a major step divide into 5 minor ones (1, 2.5, 5 × 10ⁿ) rather than 4?"""
    m = 10 ** (math.log10(step) % 1)
    return any(abs(m - k) < 1e-6 for k in (1, 2.5, 5, 10))


def ticks_between(lo: float, hi: float, step: float) -> list[float]:
    k0, k1 = math.ceil(lo / step - 1e-9), math.floor(hi / step + 1e-9)
    if k1 - k0 > 200:
        return []
    return [round(k * step, 12) for k in range(k0, k1 + 1)]


def _plain(v: float) -> str:
    return format(v, ".10g").replace("-", "−")


def _pow_label(v: float, base: int) -> str:
    e = math.log(v, base)
    if abs(e - round(e)) < 1e-9:
        return f"{base}<sup>{int(round(e))}</sup>".replace("-", "−")
    e10 = math.floor(math.log10(v))
    return f"{v / 10 ** e10:g}×10<sup>{e10}</sup>".replace("-", "−")


# ---------------------------------------------------------------- structure
class Axis:
    """One displayed axis of a panel (configured by ``cat_axis`` / ``num_axis``)."""

    def __init__(self, which: str):
        self.which = which                            # "x" | "y"
        self.kind: str | None = None                  # "num" | "cat" | None (not configured)
        self.lo, self.hi = 0.0, 1.0                   # displayed range in data units (cat: may be inverted)
        self.scale, self.step = "linear", None
        self.labels: list[str] = []                   # category labels
        self.label_colors: list[str] | None = None
        self.title = ""
        self.show_labels = True                       # tick labels
        self.show_ticks = True                        # tick marks
        self.show_line = True
        self.grid_ok = True                           # False: never draw grid lines for this axis
        self.user_angle = True                        # honour x_tick_angle
        self.minor = False                            # minor tick marks (linear and square-root scales)
        self.visible = True
        self.label_pad = 0.0                          # extra px between tick marks and labels
        self.reserve = 0.0                            # minimum room (px) beside the axis, e.g. for hand-made labels
        self.matches: str | None = None
        # filled by the layout
        self.props: dict = {}
        self.extent = (0.0, 0.0)                      # room needed by tick marks + labels (+ title): (across, along)

    @property
    def is_log(self) -> bool:
        return self.scale in ("log10", "log2")

    def t(self, v):
        """Data value(s) -> linear position along the axis (for pixel maths)."""
        return scale_fwd(self.scale)(np.asarray(v, dtype=float)) if self.kind == "num" else np.asarray(v, dtype=float)

    def span_t(self) -> tuple[float, float]:
        a, b = float(self.t(self.lo)), float(self.t(self.hi))
        return a, b


class Panel:
    """One set of axes: the whole graph, or one facet."""

    def __init__(self, index: int, frames: dict, computed: dict):
        self.index = index
        self.suffix = "" if index == 0 else str(index + 1)
        self.x, self.y = Axis("x"), Axis("y")
        self.frames, self.computed = frames, computed
        self.tops: list[tuple[float, float]] = []     # (category position, highest drawn value)
        self.lim = {"x": [math.inf, -math.inf, math.inf], "y": [math.inf, -math.inf, math.inf]}   # min, max, min>0
        self.rect = (0.0, 0.0, 100.0, 100.0)          # l, b, r, t in px (origin bottom-left)
        self.title = ""
        self.aspect: float | None = None              # height / width of the plot area
        self.extra_r = 0.0                            # px reserved right of the axes (text columns, colour bar)
        self.extra_t = 0.0
        self.background = True
        self.polar = False                            # no cartesian axes (pie)

    @property
    def xid(self) -> str:
        return "x" + self.suffix

    @property
    def yid(self) -> str:
        return "y" + self.suffix

    @property
    def w(self) -> float:
        return max(self.rect[2] - self.rect[0], 1.0)

    @property
    def h(self) -> float:
        return max(self.rect[3] - self.rect[1], 1.0)

    def axis(self, which: str) -> Axis:
        return self.x if which == "x" else self.y

    def px_per_unit(self, which: str) -> float:
        """Pixels per (transformed) unit along a displayed axis."""
        a, b = self.axis(which).span_t()
        return (self.w if which == "x" else self.h) / max(abs(b - a), 1e-12)


class _Hooks(list):
    """Deferred drawing steps; each remembers the panel that was current when
    it was queued."""

    def __init__(self, plot):
        super().__init__()
        self.plot = plot

    def append(self, fn):
        p = self.plot
        panel = p.panel

        def run():
            saved = p.panel
            p.panel = panel
            try:
                fn()
            finally:
                p.panel = saved
        super().append(run)


# ====================================================================== Plot
class Plot:
    def __init__(self, payload: dict):
        self.payload = payload
        self.type = payload["type"]
        self.o = o = payload["options"]
        self.full_frames = payload.get("frames") or {}
        self.full_computed = payload.get("computed") or {}
        self.theme, self.fonts, self.labels = o["_theme"], o["_fonts"], o["_labels"]
        self.colors = dict(zip([str(n) for n in o.get("_color_names", [])], o.get("_color_values", [])))
        self.ink, self.axis_color = self.theme["text"], self.theme["axis"]
        self.bg, self.panel_bg = self.theme["bg"], self.theme["panel_bg"]
        self.flip = bool(o.get("flip"))
        self.W = min(max(float(o.get("width") or 5.0), 1.0), 60.0)
        self.H = min(max(float(o.get("height") or 4.0), 1.0), 60.0)
        self.fw, self.fh = round(self.W * 96), round(self.H * 96)
        self.family = self.fonts.get("family") or "Liberation Sans"
        self.fpx = {k: float(v) * PT for k, v in self.fonts.items() if k != "family"}     # font sizes in px
        self.k = max(self.fonts["base"] / 11.0, 0.6)                                      # size factor for small parts
        self.panels: list[Panel] = [Panel(0, self.full_frames, self.full_computed)]
        self.panel = self.panels[0]
        self.traces: list[tuple[float, int, dict]] = []
        self.texts: list[dict] = []                   # in-plot texts (data or axis-domain coordinates)
        self.shapes: list[dict] = []
        self.legend_items: list[dict] = []            # legend-only traces
        self.legend_auto: str | None = None
        self.legend_pos = "none"
        self.hooks = (_Hooks(self), _Hooks(self), _Hooks(self))
        self.faceted = False
        self.grid: dict | None = None                 # arrangement of several panels
        self._sup = {"x": "", "y": ""}
        self.title_span = "axes"
        self.paper_extra: list[dict] = []             # ready-made paper annotations
        self._legend_box = (0.0, 0.0)
        self._key_box = (0.0, 0.0)
        self.size_key: dict | None = None             # bubble-size key: {"title", "values", "d" (pt)}
        self._owner = None
        self.inset: Panel | None = None               # zoomed inset inside the first panel
        self._in_inset = False                        # True while the inset copy of a graph is drawn
        self.series: dict = o.get("_series") or {}    # per-series styles (graphs/series.py)
        self.y2 = o.get("_y2")
        self.secondary = Secondary(self.y2) if self.y2 else None

    # ------------------------------------------------------------ small helpers
    @property
    def frames(self) -> dict:
        return self.panel.frames

    @property
    def computed(self) -> dict:
        return self.panel.computed

    @property
    def panel_color(self) -> str:                    # name used by the drawers (as ``p.panel`` in the mpl engine)
        return self.panel_bg

    def color(self, key) -> str:
        return self.colors.get(str(key)) or FALLBACK_COLOR

    def accent(self, color, amount: float = 0.45) -> str:
        return lighten(color, amount) if luminance(self.panel_bg) < 0.4 else darken(color, amount)

    def sty(self, key) -> dict:
        """The style of one series beyond its colour ({} = the graph's options)."""
        return self.series.get(str(key)) or {}

    def on_right(self, key) -> bool:
        return self.y2 is not None and str(key) in self.y2["names"]

    def real(self, key, v):
        """A plotted position -> the series' own value (they differ on the right-hand axis)."""
        return float(self.secondary.to_right(v)) if self.on_right(key) else v

    def bar_bases(self, keys, default: float):
        """Where the bars of these series start: ``default``, or one value per bar
        when some series are read on the right-hand axis."""
        bases = (self.y2 or {}).get("bars")
        if not bases:
            return default
        return [bases.get(str(k), default) for k in keys]

    def opt(self, name, default=None):
        v = self.o.get(name)
        return default if v is None else v

    def num(self, name, default: float) -> float:
        try:
            v = float(self.o.get(name))
            return v if math.isfinite(v) else default
        except (TypeError, ValueError):
            return default

    def xy(self, c, v):
        """(category, value) -> (x, y), honouring ``flip``."""
        return (v, c) if self.flip else (c, v)

    @property
    def vname(self) -> str:
        return "x" if self.flip else "y"

    @property
    def cname(self) -> str:
        return "y" if self.flip else "x"

    @property
    def vtok(self) -> str:
        """Hover-template token for the value of a categorical graph."""
        return "%{" + self.vname + ":.4~g}"

    def value_label(self, default: str = "Value") -> str:
        return markup.html(self.labels.get("y") or default)

    def measure(self, text: str, size_px: float, bold: bool = False) -> tuple[float, float]:
        return text_size(text, size_px, self.family, bold)

    def wrap(self, text: str, size_px: float, max_px: float, bold: bool = False) -> str:
        """Greedy word wrap (returns Plotly text with <br>)."""
        if markup.has_markup(text):
            lines = markup.wrap(text, lambda s: self.measure(markup.html(s), size_px, bold)[0] > max_px)
            return "<br>".join(markup.html(line) for line in lines)
        out = []
        for para in str(text).split("\n"):
            line = ""
            for word in para.split(" "):
                trial = f"{line} {word}" if line else word
                if line and self.measure(esc(trial), size_px, bold)[0] > max_px:
                    out.append(line)
                    line = word
                else:
                    line = trial
            out.append(line)
        return "<br>".join(esc(ln) for ln in out)

    # ------------------------------------------------------------------ traces
    def add(self, trace: dict, z: float = Z_LINE, key=None) -> dict:
        """Add a trace to the current panel. ``key`` is the legend group: all
        traces of one colour key hide together when its legend item is clicked."""
        if not self.panel.polar:
            trace.setdefault("xaxis", self.panel.xid)
            trace.setdefault("yaxis", self.panel.yid)
        trace.setdefault("showlegend", False)
        if key is not None:
            trace["legendgroup"] = str(key)
        trace["_owner"] = self._owner
        trace["_panel"] = self.panel
        self.traces.append((z, len(self.traces), trace))
        return trace

    def drop(self, owner):
        """Remove everything a hook drew on a previous run."""
        self.traces = [t for t in self.traces if t[2].get("_owner") is not owner]
        self.texts = [t for t in self.texts if t.get("_owner") is not owner]

    def note(self, c, v):
        """Tell the autoscaler about (category, value) data."""
        c, v = np.atleast_1d(np.asarray(c, dtype=float)), np.atleast_1d(np.asarray(v, dtype=float))
        x, y = self.xy(c, v)
        for which, a in (("x", x), ("y", y)):
            a = a[np.isfinite(a)]
            if len(a):
                lim = self.panel.lim[which]
                lim[0], lim[1] = min(lim[0], float(a.min())), max(lim[1], float(a.max()))
                pos = a[a > 0]
                if len(pos):
                    lim[2] = min(lim[2], float(pos.min()))

    def scatter(self, c, v, st: dict, *, z: float = Z_POINT, key=None, hover: str | None = None, text=None,
                size=None, note: bool = True, **kw) -> dict:
        """Markers at (category, value). ``hover`` is a hovertemplate; ``text``
        an optional per-point array available as ``%{text}``."""
        c, v = np.asarray(c, dtype=float), np.asarray(v, dtype=float)
        if note:
            self.note(c, v)
        x, y = self.xy(c, v)
        tr = {"type": "scatter", "mode": "markers", "x": lst(x), "y": lst(y), "marker": marker(st, size),
              "cliponaxis": False}
        if text is not None:
            tr["text"] = [("" if t is None else str(t)) for t in text]
        if hover:
            tr["hovertemplate"] = hover
        else:
            tr["hoverinfo"] = "skip"
        tr.update(kw)
        return self.add(tr, z, key)

    def excluded_marks(self, c, v, note: bool = True, real=None):
        """Values excluded in the data table (``frames["excluded"]``): grey "×"
        on top of everything else, with a thin halo so they stay visible on
        bars. Hover says "Excluded: <value>"; never in the legend."""
        c, v = np.atleast_1d(np.asarray(c, dtype=float)), np.atleast_1d(np.asarray(v, dtype=float))
        ok = np.isfinite(c) & np.isfinite(v)
        if not ok.any():
            return
        real = v[ok] if real is None else np.atleast_1d(np.asarray(real, dtype=float))[ok]
        c, v = c[ok], v[ok]
        if note:
            self.note(c, v)
        x, y = self.xy(c, v)
        d = round((min(max(self.num("point_size", 5.0), 4.0), 9.0) + 4.0) * PT, 2)
        k = max(self.fonts["base"] / 11, 0.7)
        for col, lw, hover in ((self.panel_bg, 3.8 * k, False), (excluded_color(self.panel_bg), 1.8 * k, True)):
            tr = {"type": "scatter", "mode": "markers", "x": lst(x), "y": lst(y), "cliponaxis": False,
                  "marker": {"symbol": "x-thin", "size": d, "color": col,
                             "line": {"color": col, "width": round(lw * PT, 2)}}}
            if hover:
                tr.update(customdata=lst(real), hovertemplate="Excluded: %{customdata:.4~g}<extra></extra>")
            else:
                tr["hoverinfo"] = "skip"
            self.add(tr, Z_SUMMARY + 0.6)

    def line(self, c, v, color, lw: float, *, z: float = Z_LINE, key=None, pattern=None, shape: str = "linear",
             hover: str | None = None, text=None, alpha: float = 1.0, st: dict | None = None, note: bool = True,
             **kw) -> dict:
        """A poly-line through (category, value) points (NaN breaks the line)."""
        c, v = np.asarray(c, dtype=float), np.asarray(v, dtype=float)
        if note:
            self.note(c, v)
        x, y = self.xy(c, v)
        if shape == "hv" and self.flip:
            shape = "vh"
        tr = {"type": "scatter", "mode": "lines+markers" if st else "lines", "x": lst(x), "y": lst(y),
              "line": {"color": color, "width": round(lw * PT, 2), "dash": dash(pattern, lw), "shape": shape},
              "connectgaps": False}
        if alpha < 1:
            tr["opacity"] = alpha
        if st:
            tr["marker"] = marker(st)
        if text is not None:
            tr["text"] = [("" if t is None else str(t)) for t in text]
        if hover:
            tr["hovertemplate"] = hover
        else:
            tr["hoverinfo"] = "skip"
        tr.update(kw)
        return self.add(tr, z, key)

    def segments(self, c0, v0, c1, v1, color, lw: float, *, z: float = Z_LINE, key=None, pattern=None,
                 alpha: float = 1.0, keys=None, note: bool = True):
        """Many straight segments. ``color`` (and ``keys``) may be per-segment
        lists: segments are grouped into one trace per colour / key."""
        c0, v0, c1, v1 = (np.atleast_1d(np.asarray(a, dtype=float)) for a in (c0, v0, c1, v1))
        c0, v0, c1, v1 = np.broadcast_arrays(c0, v0, c1, v1)
        ok = np.isfinite(c0) & np.isfinite(v0) & np.isfinite(c1) & np.isfinite(v1)
        if not ok.any():
            return
        n = len(c0)
        cols = list(color) if isinstance(color, (list, tuple, np.ndarray)) else [color] * n
        ks = list(keys) if keys is not None else [key] * n
        lws = list(lw) if isinstance(lw, (list, tuple, np.ndarray)) else [lw] * n
        pats = pattern if isinstance(pattern, list) and len(pattern) == n and n and \
            (pattern[0] is None or isinstance(pattern[0], (tuple, str))) and not isinstance(pattern, tuple) \
            else [pattern] * n
        if note:
            self.note(np.concatenate([c0[ok], c1[ok]]), np.concatenate([v0[ok], v1[ok]]))
        groups: dict = {}
        for i in np.nonzero(ok)[0]:
            groups.setdefault((cols[i], ks[i], pats[i], lws[i]), []).append(i)
        for (col, k, pat, lw), idx in groups.items():
            xs, ys = [], []
            for i in idx:
                a, b = self.xy(float(c0[i]), float(v0[i])), self.xy(float(c1[i]), float(v1[i]))
                xs += [a[0], b[0], None]
                ys += [a[1], b[1], None]
            tr = {"type": "scatter", "mode": "lines", "x": xs[:-1], "y": ys[:-1], "hoverinfo": "skip",
                  "line": {"color": col, "width": round(lw * PT, 2), "dash": dash(pat, lw)}, "cliponaxis": False}
            if alpha < 1:
                tr["opacity"] = alpha
            self.add(tr, z, k)

    def poly(self, c, v, fill, *, line_color=None, lw: float = 0.0, z: float = Z_FILL, key=None,
             hover_text: str | None = None, join: str = "linear", pattern=None, fill_pattern: dict | None = None) -> dict:
        """A filled polygon given as (category array, value array). Hovering
        anywhere inside shows ``hover_text``."""
        c, v = np.asarray(c, dtype=float), np.asarray(v, dtype=float)
        self.note(c, v)
        x, y = self.xy(c, v)
        x, y = lst(x), lst(y)
        if x and (x[0] != x[-1] or y[0] != y[-1]):
            x.append(x[0]); y.append(y[0])
        has_line = lw > 0 and line_color not in (None, "none")
        tr = {"type": "scatter", "mode": "lines", "x": x, "y": y, "fill": "toself", "fillcolor": fill,
              "line": {"color": line_color if has_line else "rgba(0,0,0,0)", "width": round(lw * PT, 2) if has_line else 0,
                       "shape": join}}
        if has_line and pattern:
            tr["line"]["dash"] = dash(pattern, lw)
        if fill_pattern:
            tr["fillpattern"] = fill_pattern
        if hover_text:
            tr.update(hoveron="fills", hoverinfo="text", text=hover_text)
        else:
            tr["hoverinfo"] = "skip"
        return self.add(tr, z, key)

    def band(self, x, lo, hi, color, alpha: float, *, z: float = Z_BAND, key=None, shape: str = "linear") -> dict | None:
        """A filled band between two curves over ``x`` (displayed coordinates)."""
        x, lo, hi = (np.asarray(a, dtype=float) for a in (x, lo, hi))
        ok = np.isfinite(x) & np.isfinite(lo) & np.isfinite(hi)
        if ok.sum() < 2:
            return None
        x, lo, hi = x[ok], lo[ok], hi[ok]
        if shape == "hv":                             # step band: expand the steps into vertices
            xs = np.repeat(x, 2)[1:]
            lo, hi = np.repeat(lo, 2)[:-1], np.repeat(hi, 2)[:-1]
            x = xs
        px, py = np.concatenate([x, x[::-1]]), np.concatenate([lo, hi[::-1]])
        for which, a in (("x", px), ("y", py)):
            lim = self.panel.lim[which]
            lim[0], lim[1] = min(lim[0], float(a.min())), max(lim[1], float(a.max()))
        tr = {"type": "scatter", "mode": "lines", "x": lst(px), "y": lst(py), "fill": "toself",
              "fillcolor": rgba(color, alpha), "line": {"width": 0, "color": "rgba(0,0,0,0)"}, "hoverinfo": "skip"}
        return self.add(tr, z, key)

    def bars(self, c, v, width, base=0.0, *, colors, alpha: float = 1.0, edge=None, lw: float = 0.0,
             z: float = Z_FILL, keys=None, hovertext=None, texts=None, styles: list | None = None):
        """Bars along the value axis from ``base`` to ``v``; one trace per legend key."""
        c, v = np.atleast_1d(np.asarray(c, dtype=float)), np.atleast_1d(np.asarray(v, dtype=float))
        n = len(c)
        width = np.broadcast_to(np.asarray(width, dtype=float), (n,))
        base = np.broadcast_to(np.asarray(base, dtype=float), (n,))
        self.note(np.concatenate([c - width / 2, c + width / 2]), np.concatenate([v, base]))
        keys = list(keys) if keys is not None else [None] * n
        groups: dict = {}
        for i in range(n):
            if np.isfinite(v[i]) and np.isfinite(c[i]):
                groups.setdefault(keys[i], []).append(i)
        for k, idx in groups.items():
            pos, length, b = [float(c[i]) for i in idx], [float(v[i] - base[i]) for i in idx], [float(base[i]) for i in idx]
            mk = {"color": [rgba(colors[i], alpha) for i in idx],
                  "line": {"width": round(lw * PT, 2) if lw > 0 and edge else 0}}
            if lw > 0 and edge:
                mk["line"]["color"] = [edge[i] for i in idx]
            if styles:
                st = styles[idx[0]]                  # one style per legend key
                mk["color"] = [rgba(colors[i], styles[i]["alpha"]) for i in idx]
                solid = st["lw"] > 0 and not st["dash"]
                mk["line"] = {"width": round(st["lw"] * PT, 2) if solid else 0}
                if solid:
                    mk["line"]["color"] = [styles[i]["ec"] for i in idx]
                if st["hatch"]:                      # plotly.js drops the pattern colour when the fill is a list
                    mk["color"] = mk["color"][0]
                    mk["pattern"] = hatch(st["hatch"], st["hatch_color"])
            tr = {"type": "bar", "orientation": "h" if self.flip else "v", "base": b,
                  "width": [float(width[i]) for i in idx], "marker": mk}
            tr["x"], tr["y"] = (length, pos) if self.flip else (pos, length)
            if hovertext is not None:
                tr["hovertext"] = [hovertext[i] for i in idx]
                tr["hovertemplate"] = "%{hovertext}<extra></extra>"
            else:
                tr["hoverinfo"] = "skip"
            self.add(tr, z, k)
        for i in range(n):                           # Plotly bars have no dashed outline: draw it as segments
            st = styles[i] if styles else None
            if st and st["lw"] > 0 and st["dash"] and np.isfinite(v[i]) and np.isfinite(c[i]):
                l, r = c[i] - width[i] / 2, c[i] + width[i] / 2
                self.segments([l, l, r], [base[i], v[i], v[i]], [l, r, r], [v[i], v[i], base[i]], st["ec"], st["lw"],
                              z=z + 0.05, key=keys[i], pattern=st["dash"], note=False)

    def errorbars(self, c, center, lo, hi, cap, lw: float, color, direction: str = "both", *, z: float = Z_SUMMARY,
                  keys=None):
        """Error bars along the value axis; ``cap`` is the full cap width in
        category units (scalar or per bar). NaN ends are not drawn."""
        c, center, lo, hi = (np.atleast_1d(np.asarray(a, dtype=float)) for a in (c, center, lo, hi))
        n = len(c)
        cap = np.broadcast_to(np.asarray(cap, dtype=float), (n,))
        cols = list(color) if isinstance(color, (list, tuple, np.ndarray)) else [color] * n
        ks = list(keys) if keys is not None else [None] * n
        C0, V0, C1, V1, CO, KS = [], [], [], [], [], []
        for i in range(n):
            if not np.isfinite(center[i]) or not (np.isfinite(lo[i]) or np.isfinite(hi[i])):
                continue
            a = center[i] if (direction == "up" or not np.isfinite(lo[i])) else lo[i]
            b = hi[i] if np.isfinite(hi[i]) else center[i]
            parts = [(c[i], a, c[i], b)]
            if cap[i] > 0:
                if np.isfinite(hi[i]):
                    parts.append((c[i] - cap[i] / 2, hi[i], c[i] + cap[i] / 2, hi[i]))
                if direction != "up" and np.isfinite(lo[i]):
                    parts.append((c[i] - cap[i] / 2, lo[i], c[i] + cap[i] / 2, lo[i]))
            for q in parts:
                C0.append(q[0]); V0.append(q[1]); C1.append(q[2]); V1.append(q[3]); CO.append(cols[i]); KS.append(ks[i])
        if C0:
            self.segments(C0, V0, C1, V1, CO, lw, z=z, keys=KS)

    def hover_spots(self, c, v, hovertext, *, key=None, keys=None, size_px: float = 14.0):
        """Invisible markers that carry a hover text (for summaries drawn as lines)."""
        c, v = np.atleast_1d(np.asarray(c, dtype=float)), np.atleast_1d(np.asarray(v, dtype=float))
        ks = list(keys) if keys is not None else [key] * len(c)
        groups: dict = {}
        for i in range(len(c)):
            if np.isfinite(c[i]) and np.isfinite(v[i]):
                groups.setdefault(ks[i], []).append(i)
        for k, idx in groups.items():
            x, y = self.xy(c[idx], v[idx])
            self.add({"type": "scatter", "mode": "markers", "x": lst(x), "y": lst(y),
                      "marker": {"size": size_px, "opacity": 0, "color": "rgba(0,0,0,0)"},
                      "hovertext": [hovertext[i] for i in idx], "hovertemplate": "%{hovertext}<extra></extra>"},
                     Z_TEXT, k)

    # ------------------------------------------------------------ texts / shapes
    def text(self, x, y, text: str, *, size: float | None = None, color=None, bold: bool = False, xref: str = "data",
             yref: str = "data", xanchor: str = "center", yanchor: str = "middle", xshift: float = 0.0,
             yshift: float = 0.0, angle: float = 0.0, align: str | None = None, panel: Panel | None = None,
             bg: str | None = None, raw: bool = False):
        """Text inside a panel. ``xref`` / ``yref``: "data" or "domain" (0–1
        across the panel). ``size`` in pt; shifts in px."""
        t = text if raw else esc(text)
        self.texts.append({"x": x, "y": y, "text": f"<b>{t}</b>" if bold else t, "xref": xref, "yref": yref,
                           "xanchor": xanchor, "yanchor": yanchor, "xshift": xshift, "yshift": yshift,
                           "size": (size or self.fonts["tick"]) * PT, "color": color or self.ink, "angle": angle,
                           "align": align, "bg": bg, "_panel": panel or self.panel, "_owner": self._owner})

    def shape(self, kind: str, x0, y0, x1, y1, *, color=None, lw: float = 0.8, pattern=None, fill=None,
              xref: str = "data", yref: str = "data", layer: str = "below", panel: Panel | None = None):
        self.shapes.append({"type": kind, "x0": x0, "y0": y0, "x1": x1, "y1": y1, "xref": xref, "yref": yref,
                            "line": {"color": color or "rgba(0,0,0,0)", "width": round(lw * PT, 2) if color else 0,
                                     "dash": dash(pattern, lw)},
                            "fillcolor": fill, "layer": layer, "_panel": panel or self.panel})

    def hline(self, v, **kw):
        """A line across the panel at value ``v`` of the displayed y axis."""
        self.shape("line", 0, v, 1, v, xref="domain", **kw)

    def vline(self, v, **kw):
        self.shape("line", v, 0, v, 1, yref="domain", **kw)

    def rug(self, values, color, which: str = "x", frac: float = 0.03, at: float | None = None, lw: float = 0.7,
            alpha: float = 0.6, key=None):
        """Rug marks along an axis: short ticks from the axis (or from ``at``
        on the other axis) towards the data. Drawn once the limits are final."""
        v = np.asarray(values, dtype=float)
        v = v[np.isfinite(v)]
        if not len(v):
            return

        def run():
            other = self.panel.axis("y" if which == "x" else "x")
            a, b = other.span_t()
            inv = scale_inv(other.scale) if other.kind == "num" else (lambda t: t)
            t0 = a if at is None else float(other.t(at))
            e0, e1 = float(inv(t0)), float(inv(t0 + frac * (b - a)))
            n = len(v)
            pts = (v, np.full(n, e0), v, np.full(n, e1)) if which == "x" else (np.full(n, e0), v, np.full(n, e1), v)
            flip, self.flip = self.flip, False       # displayed coordinates
            try:
                self.segments(*pts, color, lw, z=Z_LINE + 1, alpha=alpha, key=key, note=False)
            finally:
                self.flip = flip
        self.hooks[2].append(run)

    def ref_lines(self, categorical: bool = False):
        """User reference lines. ``hlines`` are positions on the value (Y)
        axis, ``vlines`` on the X axis (1-based slots on categorical axes)."""
        kw = dict(color=self.axis_color, lw=max(0.6, 0.8 * self.k), pattern=(4, 3))
        off = 1.0 if categorical else 0.0
        for v in self.o.get("_hlines") or []:
            (self.vline if self.flip else self.hline)(v, **kw)
        for v in self.o.get("_vlines") or []:
            (self.hline if self.flip else self.vline)(v - off, **kw)

    # --------------------------------------------------------------- axis set-up
    def axis_titles(self, x: str | None = None, y: str | None = None):
        """Axis titles from ``_labels`` (x = category / horizontal role, y =
        value role; they swap sides on flipped graphs)."""
        x = self.labels.get("x", "") if x is None else x
        y = self.labels.get("y", "") if y is None else y
        if self.flip:
            x, y = y, x
        if self.faceted:
            self._sup = {"x": x or "", "y": y or ""}
            return
        self.panel.x.title, self.panel.y.title = x or "", y or ""

    def cat_axis(self, labels: list[str], pad: float = 0.6, which: str | None = None, invert: bool | None = None,
                 panel: Panel | None = None) -> Axis:
        """Categorical axis with one slot per label at 0..n-1 (numeric
        underneath, so marks can be placed anywhere between the slots)."""
        which = which or self.cname
        ax = (panel or self.panel).axis(which)
        n = max(len(labels), 1)
        ax.kind, ax.labels, ax.scale = "cat", [str(l) for l in labels], "linear"
        if which == "x":
            ax.lo, ax.hi = -pad, n - 1 + pad
        else:
            invert = True if invert is None else invert
            ax.lo, ax.hi = (n - 1 + pad, -pad) if invert else (-pad, n - 1 + pad)
        return ax

    def num_axis(self, which: str, prefix: str | None = None, *, zero: bool = False, pad: float = 0.05,
                 lo: float | None = None, hi: float | None = None, pad_lo: float | None = None,
                 pad_hi: float | None = None, data: tuple | None = None, symmetric: bool = False,
                 panel: Panel | None = None) -> tuple[float, float]:
        """Configure a numeric axis from the ``{prefix}_min/_max/_scale/_tick_step``
        options and the data limits collected so far (same rules as the
        matplotlib engine)."""
        pn = panel or self.panel
        o = self.o
        scale = (o.get(f"{prefix}_scale") if prefix else None) or "linear"
        umin = o.get(f"{prefix}_min") if prefix else None
        umax = o.get(f"{prefix}_max") if prefix else None
        step = o.get(f"{prefix}_tick_step") if prefix else None
        if scale == "linear" and not self.faceted:
            scale = break_scale(o, prefix) or scale   # broken axis: one axis with a piecewise-linear scale
        is_log = scale in ("log10", "log2")
        if data is not None:
            d0, d1 = data
            minpos = d0 if d0 > 0 else math.inf
        else:
            d0, d1, minpos = pn.lim[which]
        if not (np.isfinite(d0) and np.isfinite(d1)):
            d0, d1 = (1.0, 10.0) if is_log else (0.0, 1.0)
        if is_log:
            if d0 <= 0:
                d0 = minpos if np.isfinite(minpos) and minpos > 0 else (d1 / 100 if d1 > 0 else 1.0)
            if d1 <= 0 or d1 < d0:
                d1 = d0 * 10
        fwd, inv = scale_fwd(scale), scale_inv(scale)
        if lo is not None and not (is_log and lo <= 0):
            d0 = lo
        if hi is not None and not (is_log and hi <= 0):
            d1 = hi
        if symmetric and not is_log and scale != "sqrt" and d0 < 0 < d1:
            m = max(-d0, d1)
            d0, d1 = -m, m
        t0, t1 = float(fwd(d0)), float(fwd(d1))
        if not t1 > t0:
            if is_log:
                t0, t1 = t0 - 0.5, t0 + 0.5
            else:
                dv = abs(d0) * 0.1 or 0.5
                t0, t1 = float(fwd(d0 - dv)) if scale != "sqrt" else max(t0 - 0.5, 0), float(fwd(d0 + dv))
                if not t1 > t0:
                    t1 = t0 + 1.0
        span = t1 - t0
        a = t0 - (pad if pad_lo is None else pad_lo) * span
        b = t1 + (pad if pad_hi is None else pad_hi) * span
        if zero and not is_log:
            if d0 >= 0:
                a = float(fwd(0.0))
            if d1 <= 0:
                b = float(fwd(0.0))
        if lo is not None and pad_lo is None and not (is_log and lo <= 0):
            a = float(fwd(lo))
        if hi is not None and pad_hi is None and not (is_log and hi <= 0):
            b = float(fwd(hi))
        if scale == "sqrt":
            a = max(a, 0.0)
        v0, v1 = float(inv(a)), float(inv(b))
        if prefix == "y" and o.get("_y_range"):      # a right-hand axis: both ranges are fixed by graphs/series.py
            v0, v1 = (float(v) for v in o["_y_range"])
        if umin is not None and not (is_log and umin <= 0) and not (scale == "sqrt" and umin < 0):
            v0 = float(umin)
        if umax is not None and not (is_log and umax <= 0):
            v1 = float(umax)
        if not v1 > v0:                              # contradictory user limits: keep the one just set
            if umax is not None and umin is None:
                v0 = v1 / 10 if is_log else v1 - (abs(v1) or 1.0)
            else:
                v1 = v0 * 10 if is_log else v0 + (abs(v0) or 1.0)
        ax = pn.axis(which)
        ax.kind, ax.lo, ax.hi, ax.scale = "num", v0, v1, scale
        try:
            ax.step = float(step) if step else None
        except (TypeError, ValueError):
            ax.step = None
        ax.user_angle = prefix is not None
        ax.minor = bool(o.get("minor_ticks")) and prefix is not None and not is_log and not isinstance(scale, BreakScale)
        return v0, v1

    def value_axis(self, **kw):
        """The numeric axis of a categorical graph (options are always ``y_*``)."""
        return self.num_axis(self.vname, "y", **kw)

    def bar_base(self, values) -> float:
        """Where bars start: 0, or a sensible positive floor on log axes."""
        scale = self.o.get("y_scale") or "linear"
        if scale not in ("log10", "log2"):
            return 0.0
        umin = self.o.get("y_min")
        if umin is not None and umin > 0:
            return float(umin)
        v = np.asarray(values, dtype=float)
        v = v[np.isfinite(v) & (v > 0)]
        if not len(v):
            return 1.0
        base = 10.0 if scale == "log10" else 2.0
        return float(base ** math.floor(math.log(v.min() * 0.8, base)))

    def new_panel(self, frames: dict | None = None, computed: dict | None = None) -> Panel:
        pn = Panel(len(self.panels), self.panel.frames if frames is None else frames,
                   self.panel.computed if computed is None else computed)
        self.panels.append(pn)
        return pn

    # ------------------------------------------------------------------ legend
    def _lg(self, label, trace: dict, key=None):
        trace.update(name=esc(label), showlegend=True, legendgroup=str(label if key is None else key),
                     hoverinfo="skip")
        self.legend_items.append(trace)

    def lg_patch(self, label, color, alpha: float = 1.0, ec="none", lw: float = 0.0, key=None,
                 fill_pattern: dict | None = None):
        has = lw > 0 and ec not in (None, "none")
        trace = {"type": "bar", "x": [None], "y": [None],
                 "marker": {"color": rgba(color, alpha),
                            "line": {"color": ec if has else "rgba(0,0,0,0)", "width": round(lw * PT, 2) if has else 0}}}
        if fill_pattern:
            trace["marker"]["pattern"] = fill_pattern
        self._lg(label, trace, key)

    def lg_point(self, label, st: dict, key=None):
        self._lg(label, {"type": "scatter", "mode": "markers", "x": [None], "y": [None], "marker": marker(st)}, key)

    def lg_line(self, label, color, lw: float, pattern=None, st: dict | None = None, alpha: float = 1.0, key=None):
        tr = {"type": "scatter", "mode": "lines+markers" if st else "lines", "x": [None], "y": [None],
              "line": {"color": color, "width": round(lw * PT, 2), "dash": dash(pattern, lw)}}
        if st:
            tr["marker"] = marker(st)
        if alpha < 1:
            tr["opacity"] = alpha
        self._lg(label, tr, key)

    def _resolve_legend(self):
        pos = str(self.o.get("legend_position") or "auto")
        if pos == "auto":
            pos = self.legend_auto or ("right" if len(self.legend_items) > 1 else "none")
        if pos == "none" or not self.legend_items or pos not in (
                "right", "left", "top", "bottom", "inside_tr", "inside_tl", "inside_br", "inside_bl"):
            pos = "none"
        self.legend_pos = pos
        fs = self.fpx["legend"]
        if self.size_key and str(self.o.get("legend_position") or "auto") in ("auto", "right"):
            # Plotly legends cap marker sizes, so bubble sizes get a hand-drawn key in the right-hand strip
            k = self.size_key
            dmax = max(k["d"]) * PT
            tw = max(self.measure(t, fs)[0] for t in k["labels"])
            rows_h = sum(max(d * PT, fs * 1.3) + 4 for d in k["d"])
            self._key_box = (max(dmax + 8 + tw, self.measure(esc(k["title"]), fs)[0]) + 6, rows_h + fs * 1.5)
        if pos == "none":
            return
        rows = [self.measure(it["name"], fs) for it in self.legend_items]
        sym = 34.0                                    # symbol + gap, see legend.itemwidth
        widths = [sym + w + 3 for w, _ in rows]
        heights = [max(h * 1.08, 19.0) for _, h in rows]
        title = self.labels.get("legend") or ""
        tw, th = self.measure(markup.html(title), fs) if title else (0.0, 0.0)
        self._legend_max = None
        if pos in ("right", "left") and sum(heights) + th > self.fh * 0.86 and len(rows) > 2:
            # Plotly has no multi-column vertical legend: a long one moves below the graph if it fits there
            # as a grid; otherwise it stays (it scrolls in the browser and is cut in static images)
            per_row = max(1, int(self.fw * 0.94 // (max(w for w, _ in rows) + 50)))
            if math.ceil(len(rows) / per_row) * max(heights) <= self.fh * 0.36:
                pos = self.legend_pos = "bottom"
        if pos in ("top", "bottom"):
            # a grid of equally wide entries (legend.entrywidth), so that the wrapping is known in advance
            avail = self.fw * 0.94
            text_w = max(w for w, _ in rows) + 4
            entry = text_w + 46                       # symbol (itemwidth 30) + gaps
            ncols = max(1, min(len(rows), int(avail // entry)))
            if ncols == 1:
                text_w = max(min(text_w, avail - 46), 10)
            nrows = math.ceil(len(rows) / ncols)
            h = nrows * max(heights) + (th + 4 if title else 0)
            self._legend_cols = (ncols, text_w)
            if h + 6 > self.fh * 0.4:                # never let a legend eat the graph
                self._legend_max = h = self.fh * 0.4 - 6
            self._legend_box = (max(ncols * entry, tw) + 8, h + 6)
        else:
            h = sum(heights) + (th + 4 if title else 0) + 8
            if h > self.fh * 0.9:
                self._legend_max = h = self.fh * 0.9
            self._legend_box = (min(max(max(widths), tw + 6) + 8, self.fw * 0.45), h)

    # ------------------------------------------------------------------- ticks
    def _axis_ticks(self, ax: Axis, length: float, horizontal: bool) -> None:
        """Decide ticks and tick labels of an axis that is ``length`` px long;
        store the Plotly properties and the room the labels need."""
        fs = self.fpx["tick"]
        props: dict = {}
        tick_dir = self.theme.get("tick_dir", "out")
        tl = 0.0 if (tick_dir != "out" or not ax.show_ticks) else 4.0 * self.k * PT
        minor_len = 0.0 if (tick_dir == "none" or not ax.show_ticks) else round(4.0 * self.k * PT * 0.55, 1)
        labels: list[str] = []
        angle = 0.0
        size = fs
        if ax.kind == "cat":
            n = len(ax.labels)
            shown = [esc(l) for l in ax.labels]
            if ax.label_colors:
                shown = [f'<span style="color:{c}">{t}</span>' for t, c in zip(shown, ax.label_colors)]
            slot = length / max(abs(ax.hi - ax.lo), 1e-9)
            if horizontal:
                opt = str(self.o.get("x_tick_angle") or "auto") if ax.user_angle else "auto"
                widest = max((self.measure(t, fs)[0] for t in sorted(shown, key=len, reverse=True)[:8]), default=0.0)
                line_h = fs * 1.2
                if opt != "auto":
                    angle = float(opt)
                elif n > 1 and widest + 0.6 * fs > slot:
                    angle = 45.0 if line_h * 1.3 <= slot else 90.0
                    if line_h > slot:                # even vertical labels collide: shrink, then thin out
                        size = max(slot / 1.2, 4.5 * PT)
                        keep = max(int(math.ceil(size * 1.2 / slot - 0.05)), 1)
                        shown = [t if i % keep == 0 else "" for i, t in enumerate(shown)]
            else:
                if fs * 1.12 > slot:                 # more rows than room: shrink, then drop the labels
                    size = slot / 1.12
                    if size < 4.0 * PT:
                        shown = [""] * n
            props.update(tickmode="array", tickvals=list(range(n)), ticktext=shown)
            labels = shown
        elif ax.kind == "num":
            lo, hi = min(ax.lo, ax.hi), max(ax.lo, ax.hi)
            target = int(np.clip(length / (fs * (3.6 if horizontal else 2.3)), 2, 9))
            if horizontal and not ax.is_log:         # short labels allow denser ticks
                guess = ticks_between(lo, hi, nice_step(hi - lo, int(np.clip(length / (fs * 2.3), 2, 10))))
                wl = max((self.measure(_plain(v), fs)[0] for v in guess), default=fs * 2)
                target = int(np.clip(length / max(fs * 2.3, wl * 1.9), 2, 10))
            if isinstance(ax.scale, BreakScale):     # tick positions of both segments come from the payload
                eps = 1e-9 * max(abs(lo), abs(hi), 1.0)
                vals = [v for v in ax.scale.ticks if lo - eps <= v <= hi + eps]
                labels = [_plain(v) for v in vals]
                props.update(tickmode="array", tickvals=[float(ax.scale.fwd(v)) for v in vals], ticktext=labels)
            elif ax.is_log:
                base = 10 if ax.scale == "log10" else 2
                span = math.log(hi / lo, base)
                plain = (lo >= 0.9e-4 and hi <= 1.1e6) if base == 10 else (lo >= 1 / 2048 and hi <= 70000)
                lab = (lambda v: _plain(v)) if plain else (lambda v: _pow_label(v, base))
                if base == 10 and span >= 1.2:
                    e0, e1 = math.ceil(math.log10(lo) - 1e-9), math.floor(math.log10(hi) + 1e-9)
                    every = max(1, math.ceil((e1 - e0 + 1) / max(target, 2)))
                    labels = [lab(10.0 ** e) for e in range(e0, e1 + 1, every)]
                    props.update(tickmode="linear", tick0=e0, dtick=every, exponentformat="none" if plain else "power",
                                 showexponent="all")
                    if span <= 8 and every == 1:
                        props["minor"] = {"dtick": "D1", "ticklen": round(tl * 0.55, 1), "showgrid": False,
                                          "ticks": props.get("ticks", "outside") if tl else ""}
                else:
                    if base == 10 and span >= 0.45:
                        e0, e1 = math.floor(math.log10(lo)), math.ceil(math.log10(hi))
                        vals = [m * 10.0 ** e for e in range(e0, e1 + 1) for m in (1, 2, 5)]
                    elif base == 2 and span >= 1.5:
                        e0, e1 = math.ceil(math.log2(lo) - 1e-9), math.floor(math.log2(hi) + 1e-9)
                        every = max(1, math.ceil((e1 - e0 + 1) / max(target, 2)))
                        vals = [2.0 ** e for e in range(e0, e1 + 1, every)]
                    else:
                        vals = ticks_between(lo, hi, nice_step(hi - lo, min(target, 6)))
                    vals = [v for v in vals if lo * (1 - 1e-9) <= v <= hi * (1 + 1e-9) and v > 0]
                    labels = [lab(v) for v in vals]
                    props.update(tickmode="array", tickvals=vals, ticktext=labels)
            else:
                step = ax.step if (ax.step and ax.step > 0 and (hi - lo) / ax.step <= 60) else None
                if ax.scale == "sqrt":
                    st_ = step or nice_step(hi - lo, target)
                    vals = [v for v in ticks_between(lo, hi, st_) if v >= 0]
                    labels = [_plain(v) for v in vals]
                    props.update(tickmode="array", tickvals=[math.sqrt(v) for v in vals], ticktext=labels)
                    if ax.minor and minor_len:
                        small = st_ / (5 if _five(st_) else 4)
                        props["minor"] = {"tickmode": "array", "ticklen": minor_len, "showgrid": False,
                                          "tickvals": [math.sqrt(v) for v in ticks_between(lo, hi, small) if v >= 0]}
                else:
                    auto = nice_step(hi - lo, target)
                    vals = ticks_between(lo, hi, step or auto)
                    big = max(abs(lo), abs(hi))
                    plain = (big < 1e6 and (step or auto) >= 1e-4) or big == 0
                    labels = [_plain(v) for v in vals] if plain else [_pow_label(v, 10) if v else "0" for v in vals]
                    if step:
                        props.update(tickmode="linear", tick0=0, dtick=step)
                    else:
                        # steer Plotly's automatic ticks to the same 1-2-5 step; they then adapt when zooming
                        props.update(tickmode="auto", nticks=int(math.ceil((hi - lo) / (0.8 * auto))) + 1)
                    props.update(exponentformat="none" if plain else "power", showexponent="all",
                                 separatethousands=False)
                    if ax.minor and minor_len:
                        parts = 5 if _five(step or auto) else 4
                        props["minor"] = dict({"dtick": step / parts, "tick0": 0} if step else {"nticks": parts},
                                              ticklen=minor_len, showgrid=False)
            if horizontal and ax.user_angle:
                opt = str(self.o.get("x_tick_angle") or "auto")
                if opt not in ("auto", "0"):
                    angle = float(opt)
        if not ax.show_labels:
            labels = []
        sizes = [self.measure(t, size) for t in labels if t] or [(0.0, 0.0)]
        lw_, lh_ = max(s[0] for s in sizes), max(s[1] for s in sizes)
        gap = 3.0 * self.k * PT + 2 + ax.label_pad
        if not labels or not any(labels):
            across = tl
            along = 0.0
        elif horizontal:
            rad = math.radians(angle)
            across = tl + gap + (lh_ if angle == 0 else lw_ * math.sin(rad)
                                 + max(size * 1.1, lh_ - size * 0.1) * math.cos(rad))      # (several lines when wrapped)
            along = lw_ / 2 if angle == 0 else lw_ * math.cos(rad)       # overhang beyond the first / last tick
        else:
            across = tl + gap + lw_
            along = lh_ / 2
        across = max(across, ax.reserve)
        props["tickangle"] = -angle if horizontal else 0
        props["tickfont"] = {"size": round(size, 2), "color": self.ink}
        ax.props = props
        ax._label_room = across
        ax._along = along
        ax._angle = angle
        title_room = 0.0
        if ax.title:
            tw, th = self.measure(markup.html(ax.title), self.fpx["axis_title"], bool(self.theme.get("axis_title_bold")))
            title_room = 4.0 * self.k * PT + th * 1.02
        ax.extent = (across + title_room, along)

    # ------------------------------------------------------------------ layout
    def _overhang(self, pn: Panel) -> tuple[float, float, float, float]:
        """Room the decorations of a panel need outside its plot rectangle:
        (left, bottom, right, top) in px."""
        if pn.polar:
            return (0.0, 0.0, 0.0, 0.0)
        self._axis_ticks(pn.x, pn.w, True)
        self._axis_ticks(pn.y, pn.h, False)
        base = self.fpx["base"]
        left, bottom = pn.y.extent[0], pn.x.extent[0]
        right = max(pn.extra_r, min(pn.x._along, 0.6 * base) if pn.x._angle == 0 else 0.0)
        top = max(pn.extra_t, pn.y._along * 0.6)
        if pn.x._angle != 0 and pn.x.kind == "cat":  # rotated labels stick out to the left of the first slot
            first = pn.w * abs(0 - pn.x.lo) / max(abs(pn.x.hi - pn.x.lo), 1e-9)
            left = max(left, pn.x._along + 0.3 * base - first)
        if self.y2 and self.grid is None and pn is self.panels[0]:
            right = max(right, self._right_room(pn))
        if pn.title:
            top = max(top, self.measure(pn.title, self.fpx["tick"] * 1.05, True)[1] + 0.35 * base)
        return left, bottom, right, top

    def _right_room(self, pn: Panel) -> float:
        """Width of the right-hand axis: ticks, labels and title."""
        fs = self.fpx["tick"]
        tl = 4.0 * self.k * PT if self.theme.get("tick_dir", "out") == "out" else 0.0
        width = max((self.measure(markup.html(t), fs)[0] for t in self.y2["labels"]), default=0.0)
        room = tl + 3.0 * self.k * PT + 2 + width
        if self.y2.get("title"):
            room += 4.0 * self.k * PT + self.fpx["axis_title"] * 1.3
        return room

    def _right_axis(self, pn: Panel, layout: dict, traces: list) -> None:
        """A second Y axis over the first one. The data are already in left-axis
        coordinates; this axis only shows its own tick labels and title."""
        ref = f"y{len(self.panels) + 1}"
        d = dict(self._axis_layout(pn, pn.y, False))
        for k in ("minor", "dtick", "tick0", "nticks", "exponentformat", "showexponent", "separatethousands",
                  "title", "domain"):
            d.pop(k, None)
        at = [(self._conv(pn, "y", v), t) for v, t in zip(self.y2["at"], self.y2["labels"])]
        lo, hi = sorted((pn.y.lo, pn.y.hi))
        eps = (hi - lo) * 1e-9
        inside = [a for a, v in zip(at, self.y2["at"]) if lo - eps <= v <= hi + eps]
        d.update(overlaying=pn.yid, matches=pn.yid, side="right", anchor=pn.xid, showgrid=False, mirror=False,
                 tickmode="array", tickvals=[a for a, _ in inside], ticktext=[markup.html(t) for _, t in inside])
        if self.y2.get("title"):
            t_ = markup.html(self.y2["title"])
            d["title"] = {"text": f"<b>{t_}</b>" if self.theme.get("axis_title_bold") else t_,
                          "standoff": round(4.0 * self.k * PT, 1),
                          "font": {"size": round(self.fpx["axis_title"], 2), "color": self.ink}}
        layout["yaxis" + ref[1:]] = d
        traces.append({"type": "scatter", "x": [None], "y": [None], "xaxis": pn.xid, "yaxis": ref,
                       "showlegend": False, "hoverinfo": "skip"})

    def _right_hover(self, traces: list) -> None:
        """Hover texts of right-hand series read their own values, not the
        positions on the left axis."""
        for tr in traces:
            tpl = tr.get("hovertemplate")
            if not tpl or "%{y" not in tpl or not self.on_right(tr.get("legendgroup")):
                continue
            values = [None if v is None else float(self.secondary.to_right(v)) for v in tr["y"]]
            cd = tr.get("customdata")
            if cd is None:
                cd, col = [[v] for v in values], 0
            else:
                cd = [list(row) if isinstance(row, (list, tuple)) else [row] for row in cd]
                col = len(cd[0]) if cd else 0
                for row, v in zip(cd, values):
                    row.append(v)
            tr["customdata"] = cd
            tr["hovertemplate"] = tpl.replace("%{y", "%{customdata[" + str(col) + "]")

    def _layout(self):
        base = self.fpx["base"]
        fw, fh = self.fw, self.fh
        pad = 0.65 * base
        L, B, R, T = pad, pad, fw - pad, fh - pad
        # ---- header and caption strips
        self._header = []
        room = fw - 1.5 * base
        for key, bold, color in (("title", bool(self.theme.get("title_bold")), self.ink),
                                 ("subtitle", False, mix(self.ink, self.bg, 0.25))):
            if self.labels.get(key):
                size = self.fpx[key]
                txt = self.wrap(self.labels[key], size, room, bold)
                h = self.measure(txt, size, bold)[1] * 1.15 / 1.2
                self._header.append((key, txt, size, bold, color, T))
                T -= h + 0.3 * base
        if self._header:
            T -= 0.35 * base
        self._caption = None
        if self.labels.get("caption"):
            size = self.fpx["caption"]
            txt = self.wrap(self.labels["caption"], size, room)
            self._caption = (txt, size, B)
            B += self.measure(txt, size)[1] * 1.15 / 1.2 + 0.6 * base
        # ---- legend strip
        pos = self.legend_pos
        lw_, lh_ = self._legend_box
        gap = 0.9 * base
        side = max(lw_ if pos == "right" else 0.0, self._key_box[0])
        if side:
            R -= side + gap * 0.4
        if pos == "right":
            pass
        elif pos == "left":
            L += lw_ + gap
        elif pos == "top":
            T -= lh_ + gap * 0.5
        elif pos == "bottom":
            B += lh_ + gap * 0.6
        Lg, Bg, Rg, Tg = L, B, R, T
        # ---- shared axis titles of a panel grid
        sup_size = self.fpx["axis_title"]
        if self._sup.get("x"):
            B += sup_size * 1.25 + 0.45 * base
        if self._sup.get("y"):
            L += sup_size * 1.25 + 0.45 * base
        # ---- panels
        g = self.grid or {"panels": [self.panels[0]], "ncols": 1, "nrows": 1}
        panels: list[Panel] = g["panels"]
        n, ncols, nrows = len(panels), g["ncols"], g["nrows"]
        fixed = g.get("row_px") or [None] * nrows       # fixed row heights (px) or None = flexible
        min_w, min_h = 0.25 * fw, 0.22 * fh
        for _ in range(3):
            over = [self._overhang(pn) for pn in panels]
            cols, rows = [k % ncols for k in range(n)], [k // ncols for k in range(n)]
            ml = max((o[0] for o, c in zip(over, cols) if c == 0), default=0.0)
            mr = max((o[2] for o, c in zip(over, cols) if c == ncols - 1 or True), default=0.0)
            mb = max((o[1] for k, o in enumerate(over) if k + ncols >= n), default=0.0)
            mt = max((o[3] for o, r_ in zip(over, rows) if r_ == 0), default=0.0)
            hgap = (max((o[0] for o, c in zip(over, cols) if c > 0), default=0.0)
                    + max((o[2] for o, c in zip(over, cols) if c < ncols - 1), default=0.0) + 0.9 * base)
            vgaps = []
            for r_ in range(nrows - 1):
                below = max((o[3] for o, rr in zip(over, rows) if rr == r_ + 1), default=0.0)
                above = max((o[1] for o, rr in zip(over, rows) if rr == r_), default=0.0)
                vgaps.append(above + below + (g.get("vpad", 0.7)) * base)
            l, b, r, t = L + ml, B + mb, R - mr, T - mt
            if r - l < min_w:                        # hopeless: keep a drawable plot, let things clip
                l = min(l, fw - pad - min_w)
                r = max(r, l + min_w)
            if t - b < min_h:
                b = min(b, fh - pad - min_h)
                t = max(t, b + min_h)
            frac = g.get("col_frac") or [1.0] * ncols        # relative column widths
            avail = max(r - l - hgap * (ncols - 1), 8.0 * ncols)
            widths = [avail * f / sum(frac) for f in frac]
            lefts = [l + sum(widths[:i]) + hgap * i for i in range(ncols)]
            flex = [i for i in range(nrows) if fixed[i] is None]
            free_h = t - b - sum(vgaps) - sum(h for h in fixed if h is not None)
            if free_h < 0.3 * (t - b) and len(flex) < nrows:     # tiny figure: squeeze the fixed rows
                kf = max(0.7 * (t - b) - sum(vgaps), 8.0) / max(sum(h for h in fixed if h is not None), 1.0)
                fixed = [None if h is None else h * min(kf, 1.0) for h in fixed]
                free_h = t - b - sum(vgaps) - sum(h for h in fixed if h is not None)
            heights = [fixed[i] if fixed[i] is not None else max(free_h / max(len(flex), 1), 8.0) for i in range(nrows)]
            y = t
            tops = []
            for i in range(nrows):
                tops.append(y)
                y -= heights[i] + (vgaps[i] if i < nrows - 1 else 0.0)
            for k, pn in enumerate(panels):
                row, col = divmod(k, ncols)
                x0, w = lefts[col], widths[col]
                rect = (x0, tops[row] - heights[row], x0 + w, tops[row])
                if pn.aspect:                        # largest box of the wanted shape, centred
                    rw, rh = rect[2] - rect[0], rect[3] - rect[1]
                    if rh / max(rw, 1e-9) > pn.aspect:
                        nh = rw * pn.aspect
                        cy = (rect[1] + rect[3]) / 2
                        rect = (rect[0], cy - nh / 2, rect[2], cy + nh / 2)
                    else:
                        nw = rh / pn.aspect
                        cx = (rect[0] + rect[2]) / 2
                        rect = (cx - nw / 2, rect[1], cx + nw / 2, rect[3])
                pn.rect = rect
        if self.inset is not None:
            self._place_inset()
        self._frame = (L, B, R, T)
        self._legend_frame = (Lg, Bg, Rg, Tg)
        self._box = (min(p.rect[0] for p in panels), min(p.rect[1] for p in panels),
                     max(p.rect[2] for p in panels), max(p.rect[3] for p in panels))

    # ------------------------------------------------------------------- inset
    def draw_inset(self, draw, spec: dict):
        """A zoomed copy of the graph inside the main panel: ``draw`` runs again
        on a small panel restricted to ``spec["x"]`` × ``spec["y"]``; the legend
        and the layout of the main graph are left alone. The region is marked
        on the main graph with a rectangle (connector lines are left to the
        static engines: they could not follow zooming)."""
        main = self.panel
        legend = (list(self.legend_items), self.legend_auto, self.size_key)
        pn = self.new_panel(main.frames, main.computed)
        self.panel, self._in_inset = pn, True
        try:
            draw(self)
        finally:
            self.panel, self._in_inset = main, False
            self.legend_items, self.legend_auto, self.size_key = legend
        for which in ("x", "y"):
            ax = pn.axis(which)
            ax.lo, ax.hi = (float(v) for v in spec[which])
            ax.title, ax.step, ax.grid_ok = "", None, False
            ax._inset_ticks = [float(v) for v in spec.get(which + "_ticks") or []]
        pn.spec, pn.main = spec, main
        self.inset = pn
        # opaque background: a "below" shape on the inset's own axes sits above the traces of the main panel
        self.shape("rect", pn.x.lo, pn.y.lo, pn.x.hi, pn.y.hi, layer="below", panel=pn,
                   fill=self.bg if self.theme.get("transparent") else self.panel_bg)
        if spec.get("outline", True):
            lw = max(float(self.theme.get("axis_width") or 0) * 0.7, 0.6)
            (x0, x1), (y0, y1) = spec["x"], spec["y"]
            self.shape("rect", x0, y0, x1, y1, color=self.axis_color, lw=lw, layer="above", panel=main)
        return pn

    def _place_inset(self):
        pn = self.inset
        l, b, r, t = pn.main.rect
        x0, y0, x1, y1 = pn.spec["box"]
        pn.rect = (l + x0 * (r - l), b + y0 * (t - b), l + x1 * (r - l), b + y1 * (t - b))
        size = self.fpx["tick"] * 0.8
        for ax in (pn.x, pn.y):
            vals = [v for v in getattr(ax, "_inset_ticks", []) if min(ax.lo, ax.hi) <= v <= max(ax.lo, ax.hi)]
            pos = vals if ax.is_log else [float(ax.t(v)) for v in vals]
            ax.props = {"tickmode": "array", "tickvals": pos, "ticktext": [_plain(v) for v in vals], "tickangle": 0,
                        "tickfont": {"size": round(size, 2), "color": self.ink}}

    # ------------------------------------------------------------------ facets
    def draw_facets(self, draw):
        """Run ``draw`` once per facet, each time on its own panel with the
        frames / brackets / fits of that facet; panels are arranged in a grid
        with shared axis titles and a single legend."""
        c = self.full_computed
        names = [str(n) for n in c["facets"]]
        n = len(names)
        mode = c.get("facet_axes") or "shared"
        ncols = c.get("facet_cols")
        if not ncols:
            ncols = min(range(1, n + 1), key=lambda k: (abs(math.log(
                (self.W / k) / (self.H / math.ceil(n / k)) / 1.25)), -k))
        ncols = int(min(max(int(ncols), 1), n))
        nrows = int(math.ceil(n / ncols))
        self.faceted = True
        panels, legend = [], None
        for k, name in enumerate(names):
            frames = {key: df[df["facet"].astype(str).to_numpy() == name].reset_index(drop=True)
                      if "facet" in df.columns else df for key, df in self.full_frames.items()}
            computed = dict(c)
            for key in ("brackets", "fits"):
                if key in c:
                    computed[key] = [b for b in c[key] or [] if str(b.get("facet")) == name]
            pn = self.panels[0] if k == 0 else self.new_panel()
            pn.frames, pn.computed = frames, computed
            self.panel = pn
            draw(self)
            if k == 0:
                legend = (list(self.legend_items), self.legend_auto)
            else:
                self.legend_items, self.legend_auto = list(legend[0]), legend[1]
            if c.get("facet_labels", True):
                pn.title = name
            panels.append(pn)
        self.panel = panels[0]
        share_x_role, share_y_role = mode != "free", mode == "shared"
        share = {"x": share_y_role if self.flip else share_x_role, "y": share_x_role if self.flip else share_y_role}
        self.grid = {"panels": panels, "ncols": ncols, "nrows": nrows, "share": share}
        self._share_axes()
        for k, pn in enumerate(panels):
            col = k % ncols
            if share["y"] and col > 0:
                pn.y.show_labels = False
            if share["x"] and k + ncols < n:
                pn.x.show_labels = False

    def _share_axes(self):
        """Give shared axes of all panels the same limits (and link zooming)."""
        g = self.grid
        if not g or not g.get("share"):
            return
        for which in ("x", "y"):
            if not g["share"][which]:
                continue
            axes = [pn.axis(which) for pn in g["panels"]]
            los, his = [min(a.lo, a.hi) for a in axes], [max(a.lo, a.hi) for a in axes]
            lo, hi = min(los), max(his)
            for pn, a in zip(g["panels"], axes):
                a.lo, a.hi = (hi, lo) if a.lo > a.hi else (lo, hi)
                if pn is not g["panels"][0]:
                    a.matches = which + g["panels"][0].suffix

    # ------------------------------------------------------ significance brackets
    def note_top(self, c: float, v: float):
        if v is not None and np.isfinite(v):
            self.panel.tops.append((float(c), float(v)))

    def add_brackets(self, spans: list[tuple[float, float, str]]):
        """Queue significance brackets between category positions (c1, c2, label)."""
        spans = [(min(a, b), max(a, b), str(lab)) for a, b, lab in spans if lab is not None]
        if spans:
            owner = object()
            self.hooks[1].append(lambda: self._draw_brackets(spans, owner))

    def _draw_brackets(self, spans, owner):
        """Stack the brackets above the data without overlaps and extend the
        value axis so that they fit. Runs twice for shared facet axes."""
        self.drop(owner)
        pn = self.panel
        vax, cax = pn.axis(self.vname), pn.axis(self.cname)
        fwd, inv = scale_fwd(vax.scale), scale_inv(vax.scale)
        lo_t, hi0_t = float(fwd(vax.lo)), float(fwd(vax.hi))
        H = pn.w if self.flip else pn.h
        cat_px = (pn.h if self.flip else pn.w) / max(abs(cax.hi - cax.lo), 1e-9)
        fs = self.fonts["tick"]
        lw = max(0.7, min(float(self.theme.get("axis_width") or 0.8), 1.4))
        tick, gap, level_gap = 3.0 * PT, 4.5 * PT, 2.5 * PT
        inset = min(3.0 * PT / cat_px, 0.12)
        tops_c = np.array([c for c, _ in pn.tops] or [0.0])
        with np.errstate(all="ignore"):              # values a log axis cannot show count as "at the bottom"
            tops_t = np.asarray(fwd(np.array([v for _, v in pn.tops] or [vax.lo])), dtype=float)
        tops_t = np.where(np.isfinite(tops_t), tops_t, lo_t)

        def is_stars(lab):
            return bool(lab) and set(lab) <= {"*"}

        def label_px(lab):                           # room taken along the value axis
            if self.flip:
                return (fs * 0.62 if is_stars(lab) else fs * 1.2) * PT + 2 * PT
            return (fs * 0.62 if is_stars(lab) else fs * 1.12) * PT + 1.5 * PT

        items = sorted(spans, key=lambda s: (round(s[1] - s[0], 6), s[0]))
        hi_t, placed = hi0_t, []
        for _ in range(8):
            u = (hi_t - lo_t) / max(H, 1.0)          # scaled units per pixel
            placed = []
            for a, b, lab in items:
                under = (tops_c >= a - 0.26) & (tops_c <= b + 0.26)
                y = (tops_t[under].max() if under.any() else lo_t) + gap * u
                for pa, pb, _, _, ptop in placed:
                    if a < pb - 1e-6 and b > pa + 1e-6:
                        y = max(y, ptop + level_gap * u)
                line = y + tick * u
                placed.append((a, b, lab, line, line + label_px(lab) * u))
            need = max(q[4] for q in placed) + 2 * PT * u
            new_hi = max(hi0_t, need)
            if abs(new_hi - hi_t) < 0.25 * u or (new_hi - lo_t) > 6 * (hi0_t - lo_t):
                hi_t = new_hi
                break
            hi_t = new_hi
        vax.hi = float(inv(hi_t))
        u = (hi_t - lo_t) / max(H, 1.0)
        self._owner = owner
        try:
            C, V = [], []
            for a, b, lab, line, _ in placed:
                a2, b2 = (a + inset, b - inset) if b - a > 2.5 * inset else (a, b)
                v_line, v_tick = float(inv(line)), float(inv(line - tick * u))
                C += [a2, a2, b2, b2, np.nan]
                V += [v_tick, v_line, v_line, v_tick, np.nan]
                stars = is_stars(lab)
                size = fs * (1.25 if stars else 1.0)
                x, y = self.xy((a + b) / 2, v_line)
                if self.flip:
                    self.text(x, y, lab, size=size, xanchor="left", yanchor="middle",
                              xshift=1.5 * PT if not stars else 0.5 * PT, yshift=-0.2 * size * PT if stars else 0,
                              angle=90 if stars else 0)
                else:
                    self.text(x, y, lab, size=size, yanchor="bottom",
                              yshift=(1.0 if not stars else -0.38 * size) * PT)
            self.line(C[:-1], V[:-1], self.ink, lw, z=Z_TEXT, note=False, cliponaxis=False)
        finally:
            self._owner = None

    # --------------------------------------------------------------- point labels
    def label_points(self, x, y, texts, size: float, radius_pt: float = 3.0, color=None, max_labels: int = 250):
        """Label points (data coordinates) with a greedy search for a free spot
        around each point; labels pushed away get a thin connector."""
        self.hooks[2].append(lambda: self._label_points(np.asarray(x, dtype=float), np.asarray(y, dtype=float),
                                                        list(texts), size, radius_pt, color, max_labels))

    def _label_points(self, x, y, texts, size, radius_pt, color, max_labels):
        pn = self.panel
        keep = [i for i, t in enumerate(texts) if t not in (None, "") and np.isfinite(x[i]) and np.isfinite(y[i])]
        keep = keep[:max_labels]
        if not keep:
            return
        ax_, ay_ = pn.x, pn.y
        x0t, y0t = ax_.span_t()[0], ay_.span_t()[0]
        kx, ky = pn.px_per_unit("x"), pn.px_per_unit("y")
        sx_, sy_ = (1 if ax_.span_t()[1] >= x0t else -1), (1 if ay_.span_t()[1] >= y0t else -1)
        with np.errstate(all="ignore"):
            px = (ax_.t(x) - x0t) * kx * sx_
            py = (ay_.t(y) - y0t) * ky * sy_
        pts = np.column_stack([px, py])
        obstacles = pts[np.isfinite(pts).all(axis=1)]
        if len(obstacles) > 20000:
            obstacles = obstacles[:0]
        placed = np.empty((0, 4))
        r0 = (radius_pt + 1.5) * PT
        angles = [45, 135, 315, 225, 90, 270, 0, 180, 20, 160, 340, 200, 70, 110, 290, 250]
        dirs = [(math.cos(math.radians(a)), math.sin(math.radians(a))) for a in angles]
        rings = [r0, r0 + 8 * PT, r0 + 18 * PT, r0 + 30 * PT, r0 + 46 * PT]
        color = color or self.ink
        m = 1.5 * PT
        spx = size * PT
        CX, CY = [], []
        for i in keep:
            w, h = self.measure(esc(texts[i]), spx)
            h *= 0.95
            best = None
            for ring_i, rr in enumerate(rings):
                for ux, uy in dirs:
                    sx = 0 if abs(ux) < 0.3 else (1 if ux > 0 else -1)
                    sy = 0 if abs(uy) < 0.3 else (1 if uy > 0 else -1)
                    ox, oy = ux * rr, uy * rr
                    x0 = pts[i, 0] + ox - (w if sx < 0 else w / 2 if sx == 0 else 0)
                    y0 = pts[i, 1] + oy - (h if sy < 0 else h / 2 if sy == 0 else 0)
                    x1, y1 = x0 + w, y0 + h
                    cost = ring_i * 0.8
                    if x0 < 0 or x1 > pn.w or y0 < 0 or y1 > pn.h:
                        cost += 60
                    if len(placed):
                        cost += 100 * ((x0 - m < placed[:, 2]) & (x1 + m > placed[:, 0])
                                       & (y0 - m < placed[:, 3]) & (y1 + m > placed[:, 1])).sum()
                    cost += ((obstacles[:, 0] > x0 - m) & (obstacles[:, 0] < x1 + m)
                             & (obstacles[:, 1] > y0 - m) & (obstacles[:, 1] < y1 + m)).sum()
                    if best is None or cost < best[0]:
                        best = (cost, ox, oy, sx, sy, (x0, y0, x1, y1), ring_i)
                if best[0] < 0.8 * (ring_i + 1):
                    break
            _, ox, oy, sx, sy, rect, ring_i = best
            placed = np.vstack([placed, rect])
            self.text(float(x[i]), float(y[i]), texts[i], size=size, color=color, xshift=ox, yshift=oy,
                      xanchor="right" if sx < 0 else "center" if sx == 0 else "left",
                      yanchor="top" if sy < 0 else "middle" if sy == 0 else "bottom")
            if ring_i > 0:                           # connector from the point towards the label (data coordinates)
                inv_x, inv_y = scale_inv(ax_.scale), scale_inv(ay_.scale)
                tx = float(ax_.t(x[i])) + ox * 0.92 / kx * sx_
                ty = float(ay_.t(y[i])) + oy * 0.92 / ky * sy_
                CX += [float(x[i]), float(inv_x(tx)) if ax_.kind == "num" else tx, np.nan]
                CY += [float(y[i]), float(inv_y(ty)) if ay_.kind == "num" else ty, np.nan]
        if CX:
            self.add({"type": "scatter", "mode": "lines", "x": lst(CX[:-1]), "y": lst(CY[:-1]), "hoverinfo": "skip",
                      "line": {"color": mix(color, self.panel_bg, 0.4), "width": round(0.5 * PT, 2)}}, Z_TEXT - 0.1)

    # ------------------------------------------------------------------ finish
    def finish(self) -> dict:
        self._resolve_legend()
        self._layout()
        self._layout()                               # tick density depends on the plot size and vice versa
        for fn in self.hooks[0]:
            fn()
        if self.hooks[1]:
            for fn in self.hooks[1]:
                fn()
            if self.grid is not None and self.grid.get("share"):
                self._share_axes()
                for fn in self.hooks[1]:
                    fn()
                self._share_axes()
        self._layout()
        for fn in self.hooks[2]:
            fn()
        self._break_bands()
        return self._figure()

    # ------------------------------------------------------------ broken axes
    def _break_bands(self):
        """The gap of a broken axis: a band in the panel colour over the omitted
        range, drawn as a trace above the data and below brackets and labels. It
        interrupts bars and lines that cross the break and hides what lies inside."""
        pn = self.panels[0]
        if self.grid is not None or pn.polar:
            return
        saved, self.panel = self.panel, pn
        try:
            for which in ("x", "y"):
                ax, other = pn.axis(which), pn.axis("y" if which == "x" else "x")
                sc = ax.scale
                if ax.kind != "num" or not isinstance(sc, BreakScale):
                    continue
                t0, t1 = sorted(other.span_t())
                inv = scale_inv(other.scale) if other.kind == "num" else (lambda t: t)
                with np.errstate(all="ignore"):      # far beyond the panel, so that panning never shows an end
                    o0, o1 = float(inv(t0 - 4 * (t1 - t0))), float(inv(t1 + 4 * (t1 - t0)))
                if other.is_log:
                    o0 = max(o0, min(other.lo, other.hi) * 1e-6)
                across, along = [o0, o1, o1, o0, o0], [sc.a, sc.a, sc.b, sc.b, sc.a]
                tr = {"type": "scatter", "mode": "lines", "fill": "toself",
                      "fillcolor": self.bg if self.theme.get("transparent") else self.panel_bg,
                      "line": {"width": 0, "color": "rgba(0,0,0,0)"}, "hoverinfo": "skip"}
                tr["x"], tr["y"] = (along, across) if which == "x" else (across, along)
                self.add(tr, Z_SUMMARY + 0.8)
        finally:
            self.panel = saved

    def _break_shapes(self, panels: list[Panel]) -> list[dict]:
        """The axis line cut open at the break, and the slashes on it (paper
        coordinates: the broken axis has a fixed range)."""
        out: list[dict] = []
        th = self.theme
        lw = float(th.get("axis_width") or 0) * PT
        frame = th.get("frame", "L")
        if self.grid is not None:
            return out
        has_line = lw > 0 and frame in ("L", "box")
        fw, fh = self.fw, self.fh
        for pn in panels[:1]:
            if pn.polar:
                continue
            l, b, r, t = pn.rect
            for which in ("x", "y"):
                ax = pn.axis(which)
                sc = ax.scale
                if ax.kind != "num" or not isinstance(sc, BreakScale):
                    continue
                line = has_line and ax.show_line
                off = lw / 2 if line else 0.0
                t0, t1 = ax.span_t()
                fa, fb = ((float(sc.fwd(e)) - t0) / (t1 - t0) for e in (sc.a, sc.b))
                if not (0 < fa < fb < 1):
                    continue
                horizontal = which == "x"
                p0, p1 = (l, r) if horizontal else (b, t)
                ends = [p0 + fa * (p1 - p0), p0 + fb * (p1 - p0)]
                sides = ([b - off] + ([t + off] if frame == "box" and line else [])) if horizontal else \
                        ([l - off] + ([r + off] if frame == "box" and line else []))
                s_len, s_rise = 4.5 * self.k * PT, 2.25 * self.k * PT

                def seg(a0, c0, a1, c1, color, width):         # (along, across) -> paper line
                    x0, y0, x1, y1 = (a0, c0, a1, c1) if horizontal else (c0, a0, c1, a1)
                    return {"type": "line", "xref": "paper", "yref": "paper", "x0": x0 / fw, "y0": y0 / fh,
                            "x1": x1 / fw, "y1": y1 / fh, "line": {"color": color, "width": round(width, 2)},
                            "layer": "above"}
                for c in sides:                      # (the slashes mark the break even without an axis line)
                    if line:
                        out.append(seg(ends[0], c, ends[1], c, self.bg, lw + 2.0))
                    if sc.style == "slashes":
                        for e in ends:
                            out.append(seg(e - s_rise, c - s_len, e + s_rise, c + s_len, self.axis_color,
                                           max(lw, 0.8 * PT)))
        return out

    def _split_at_breaks(self, tr: dict, pn: Panel):
        """Plain lines and filled outlines get a vertex on each edge of a break
        they cross (see :func:`graphs.axes.split_polyline`)."""
        bx = pn.x.scale if pn.x.kind == "num" and isinstance(pn.x.scale, BreakScale) else None
        by = pn.y.scale if pn.y.kind == "num" and isinstance(pn.y.scale, BreakScale) else None
        if (bx is None and by is None) or tr.get("type") != "scatter" or tr.get("mode") != "lines":
            return
        if (tr.get("line") or {}).get("shape", "linear") != "linear" or "x" not in tr or "y" not in tr:
            return
        if any(isinstance(tr.get(k), (list, tuple)) for k in ("customdata", "text", "hovertext")):
            return
        nan = float("nan")
        x = np.array([nan if v is None else v for v in tr["x"]], dtype=float)
        y = np.array([nan if v is None else v for v in tr["y"]], dtype=float)
        tf = {w: ((ax.t, scale_inv(ax.scale)) if ax.kind == "num" and not isinstance(ax.scale, BreakScale)
                  and ax.scale != "linear" else (None, None)) for w, ax in (("x", pn.x), ("y", pn.y))}
        x2, y2, _ = split_polyline(x, y, bx, by, tf["x"][0], tf["x"][1], tf["y"][0], tf["y"][1])
        if len(x2) != len(x):
            tr["x"], tr["y"] = lst(x2), lst(y2)

    def _conv(self, pn: Panel, which: str, v):
        """Data value -> the coordinate Plotly expects (annotations on log
        axes take log10; sqrt axes are pre-transformed)."""
        ax = pn.axis(which)
        if ax.kind != "num" or v is None:
            return v
        v = float(v)
        if ax.is_log:
            return math.log10(v) if v > 0 else None
        if ax.scale == "sqrt":
            return math.sqrt(max(v, 0.0))
        if isinstance(ax.scale, BreakScale):
            return float(ax.scale.fwd(v))
        return v

    def _axis_layout(self, pn: Panel, ax: Axis, horizontal: bool) -> dict:
        th, k = self.theme, self.k
        lw = float(th.get("axis_width") or 0)
        frame = th.get("frame", "L")
        tick_dir = th.get("tick_dir", "out")
        grid = th.get("grid", "none")
        if self.flip and grid in ("x", "y"):         # grid lines follow the value axis
            grid = "x" if grid == "y" else "y"
        l, b, r, t = pn.rect
        dom = [l / self.fw, r / self.fw] if horizontal else [b / self.fh, t / self.fh]
        other = pn.yid if horizontal else pn.xid
        d: dict = {"domain": [round(max(min(v, 1.0), 0.0), 5) for v in dom], "anchor": other,
                   "zeroline": False, "automargin": False, "fixedrange": False,
                   "showline": bool(frame in ("L", "box") and lw > 0 and ax.show_line),
                   "mirror": frame == "box", "linewidth": round(max(lw, 0.01) * PT, 2), "linecolor": self.axis_color,
                   "ticks": "" if (tick_dir == "none" or not ax.show_ticks) else ("inside" if tick_dir == "in" else "outside"),
                   "ticklen": round(4.0 * k * PT, 1), "tickwidth": round((lw if lw > 0 else 0.6) * PT, 2),
                   "tickcolor": self.axis_color, "showticklabels": bool(ax.show_labels),
                   "showgrid": bool(ax.grid_ok and grid in ("both", "x" if horizontal else "y")),
                   "gridcolor": th.get("grid_color", "#E6E6E6"), "gridwidth": round(max(0.5, 0.75 * k) * PT, 2),
                   "ticklabelstandoff": int(round(1.0 * k * PT + ax.label_pad)), "layer": "above traces"}
        if not ax.visible or ax.kind is None:
            d.update(visible=False)
        if ax.kind == "num" and ax.is_log:
            d["type"] = "log"
            d["range"] = [math.log10(ax.lo), math.log10(ax.hi)]
        elif ax.kind == "num" and ax.scale == "sqrt":
            d["type"] = "linear"
            d["range"] = [math.sqrt(max(ax.lo, 0.0)), math.sqrt(max(ax.hi, 0.0))]
        elif ax.kind == "num" and isinstance(ax.scale, BreakScale):
            d["type"] = "linear"
            d["range"] = [float(ax.scale.fwd(ax.lo)), float(ax.scale.fwd(ax.hi))]
            d["fixedrange"] = True                   # the gap band and break marks are placed for this range
        else:
            d["type"] = "linear"
            d["range"] = [ax.lo, ax.hi]
        d.update(ax.props)
        if "minor" in d and d["ticks"] == "":
            d.pop("minor")
        elif "minor" in d:
            d["minor"] = dict(d["minor"], ticks=d["ticks"], tickcolor=self.axis_color,
                              tickwidth=round((lw if lw > 0 else 0.6) * PT * 0.75, 2))
        if ax.title:
            bold = bool(th.get("axis_title_bold"))
            t_ = markup.html(ax.title)
            d["title"] = {"text": f"<b>{t_}</b>" if bold else t_, "standoff": round(4.0 * k * PT, 1),
                          "font": {"size": round(self.fpx["axis_title"], 2), "color": self.ink}}
        if ax.matches:
            d["matches"] = ax.matches
        return d

    def _apply_sqrt(self, traces: list[dict]):
        """Square-root axes: transform the coordinates of every trace on such
        an axis; hover templates keep reading the original values."""
        for tr in traces:
            pn = tr.get("_panel")
            if pn is None or pn.polar:
                continue
            self._split_at_breaks(tr, pn)
            for which in ("x", "y"):
                ax = pn.axis(which)
                if ax.kind != "num" or which not in tr:
                    continue
                if isinstance(ax.scale, BreakScale):
                    f = lambda v, sc=ax.scale: None if v is None else float(sc.fwd(v))      # noqa: E731
                elif ax.scale == "sqrt":
                    f = lambda v: None if v is None else math.sqrt(max(v, 0.0))      # noqa: E731
                else:
                    continue
                vals = tr[which]
                if tr.get("type") == "bar":
                    if (tr.get("orientation") == "h") != (which == "x"):
                        continue
                    base = tr.get("base") or [0.0] * len(vals)
                    tops = [None if v is None else f(v + b) for v, b in zip(vals, base)]
                    tr["base"] = [f(b) for b in base]
                    tr[which] = [None if t is None else t - b for t, b in zip(tops, tr["base"])]
                    continue
                tpl = tr.get("hovertemplate")
                if tpl and ("%{" + which) in tpl:
                    cd = tr.get("customdata")
                    if cd is None:
                        cd, col = [[v] for v in vals], 0
                    else:
                        cd = [list(row) if isinstance(row, (list, tuple)) else [row] for row in cd]
                        col = len(cd[0]) if cd else 0
                        for row, v in zip(cd, vals):
                            row.append(v)
                    tr["customdata"] = cd
                    tr["hovertemplate"] = tpl.replace("%{" + which, "%{customdata[" + str(col) + "]")
                err = tr.get("error_" + which)
                if err and err.get("array") is not None:
                    up = [None if (v is None or e is None) else f(v + e) - f(v) for v, e in zip(vals, err["array"])]
                    dn = [None if (v is None or e is None) else f(v) - f(v - e) for v, e in zip(vals, err.get("arrayminus") or err["array"])]
                    tr["error_" + which] = dict(err, array=up, arrayminus=dn, symmetric=False)
                tr[which] = [f(v) for v in vals]

    def _figure(self) -> dict:
        th = self.theme
        fw, fh = self.fw, self.fh
        base = self.fpx["base"]
        transparent = bool(th.get("transparent"))
        ann: list[dict] = []
        shapes: list[dict] = []
        panels = (self.grid or {}).get("panels") or [self.panels[0]]
        layout: dict = {
            "width": fw, "height": fh, "autosize": False,
            "margin": {"l": 0, "r": 0, "t": 0, "b": 0, "pad": 0, "autoexpand": False},
            "paper_bgcolor": "rgba(0,0,0,0)" if transparent else self.bg,
            "plot_bgcolor": "rgba(0,0,0,0)",
            "font": {"family": css_family(self.family), "size": round(base, 2), "color": self.ink},
            "hovermode": "closest", "dragmode": "zoom", "barmode": "overlay", "bargap": 0,
            "hoverlabel": {"bgcolor": mix(self.panel_bg, self.ink, 0.04 if luminance(self.panel_bg) > 0.5 else 0.14),
                           "bordercolor": mix(self.ink, self.panel_bg, 0.55),
                           "font": {"family": css_family(self.family), "size": round(self.fpx["tick"], 2),
                                    "color": self.ink}, "align": "left"},
            "modebar": {"bgcolor": "rgba(0,0,0,0)", "color": mix(self.ink, self.bg, 0.6),
                        "activecolor": self.ink},
            "showlegend": self.legend_pos != "none",
        }
        # ---- axes and panel backgrounds
        for pn in panels:
            if pn.polar:
                continue
            layout["xaxis" + pn.suffix] = self._axis_layout(pn, pn.x, True)
            layout["yaxis" + pn.suffix] = self._axis_layout(pn, pn.y, False)
            l, b, r, t = pn.rect
            if pn.background and not transparent and self.panel_bg.lower() != self.bg.lower():
                shapes.append({"type": "rect", "xref": "paper", "yref": "paper", "x0": l / fw, "x1": r / fw,
                               "y0": b / fh, "y1": t / fh, "fillcolor": self.panel_bg, "line": {"width": 0},
                               "layer": "below"})
            if pn.title:
                size = self.fpx["tick"] * 1.05
                txt = self.wrap(pn.title, size, max(pn.w, 30), True)
                ann.append({"xref": "paper", "yref": "paper", "x": (l + r) / 2 / fw, "y": (t + 0.3 * base) / fh,
                            "text": f"<b>{txt}</b>", "showarrow": False, "xanchor": "center", "yanchor": "bottom",
                            "font": {"size": round(size, 2), "color": self.ink}})
        if self.inset is not None:                   # the zoomed inset: its own boxed axes on an opaque background
            pn = self.inset
            lw_i = max(float(th.get("axis_width") or 0) * 0.8, 0.6) * PT
            for name, ax, horizontal in (("xaxis", pn.x, True), ("yaxis", pn.y, False)):
                d = self._axis_layout(pn, ax, horizontal)
                d.update(showline=True, mirror=True, linewidth=round(lw_i, 2), tickwidth=round(lw_i, 2),
                         ticklen=round(2.5 * self.k * PT, 1), showgrid=False, fixedrange=True, ticklabelstandoff=0)
                d.pop("minor", None)
                d.pop("title", None)
                layout[name + pn.suffix] = d
        # ---- shapes in data / domain coordinates
        for s in self.shapes:
            pn = s["_panel"]
            d = {"type": s["type"], "layer": s["layer"], "line": s["line"]}
            if s.get("fillcolor"):
                d["fillcolor"] = s["fillcolor"]
            skip = False
            for which, ref in (("x", s["xref"]), ("y", s["yref"])):
                aid = pn.xid if which == "x" else pn.yid
                d[which + "ref"] = aid if ref == "data" else aid + " domain"
                for end in ("0", "1"):
                    v = s[which + end]
                    if ref == "data":
                        ax = pn.axis(which)
                        if ax.kind == "num" and ax.is_log and not (v is not None and v > 0):
                            skip = True
                        elif ax.kind == "num" and ax.scale == "sqrt":
                            v = math.sqrt(max(float(v), 0.0))
                        elif ax.kind == "num" and isinstance(ax.scale, BreakScale):
                            v = float(ax.scale.fwd(float(v)))
                    d[which + end] = v
            if not skip:
                shapes.append(d)
        # ---- in-plot texts
        for t_ in self.texts:
            pn = t_["_panel"]
            d = {"text": t_["text"], "showarrow": False, "xanchor": t_["xanchor"], "yanchor": t_["yanchor"],
                 "xshift": round(t_["xshift"], 2), "yshift": round(t_["yshift"], 2),
                 "font": {"size": round(t_["size"], 2), "color": t_["color"]}, "borderpad": 0}
            if t_["angle"]:
                d["textangle"] = t_["angle"]
            if t_["align"]:
                d["align"] = t_["align"]
            if t_["bg"]:
                d["bgcolor"] = t_["bg"]
            ok = True
            for which in ("x", "y"):
                aid = pn.xid if which == "x" else pn.yid
                if t_[which + "ref"] == "data":
                    d[which + "ref"] = aid
                    d[which] = self._conv(pn, which, t_[which])
                    ok = ok and d[which] is not None
                else:
                    d[which + "ref"] = aid + " domain"
                    d[which] = t_[which]
            if ok:
                ann.append(d)
        # ---- header, caption, shared axis titles
        box = self._box
        span = (box[0], box[2]) if self.title_span == "axes" else (self._frame[0], self._frame[2])
        pad = 0.65 * base
        center = th.get("title_align") == "center"
        for key, txt, size, bold, color, top in self._header:
            w = self.measure(txt, size, bold)[0]
            if center:
                x = min(max((span[0] + span[1]) / 2, pad + w / 2), fw - pad - w / 2)
                if w > fw - 2 * pad:
                    x = fw / 2
            else:
                x = max(min(span[0], fw - pad - w), pad)
            ann.append({"xref": "paper", "yref": "paper", "x": x / fw, "y": top / fh, "showarrow": False,
                        "text": f"<b>{txt}</b>" if bold else txt, "xanchor": "center" if center else "left",
                        "yanchor": "top", "align": "center" if center else "left",
                        "font": {"size": round(size, 2), "color": color}, "borderpad": 0})
        if self._caption:
            txt, size, bottom = self._caption
            ann.append({"xref": "paper", "yref": "paper", "x": pad / fw, "y": bottom / fh, "showarrow": False,
                        "text": txt, "xanchor": "left", "yanchor": "bottom", "align": "left", "borderpad": 0,
                        "font": {"size": round(size, 2), "color": mix(self.ink, self.bg, 0.3)}})
        Lg, Bg, Rg, Tg = self._legend_frame
        bold = bool(th.get("axis_title_bold"))
        sup_font = {"size": round(self.fpx["axis_title"], 2), "color": self.ink}
        if self._sup.get("x"):
            t_ = markup.html(self._sup["x"])
            ann.append({"xref": "paper", "yref": "paper", "x": (box[0] + box[2]) / 2 / fw, "y": Bg / fh,
                        "text": f"<b>{t_}</b>" if bold else t_, "showarrow": False, "xanchor": "center",
                        "yanchor": "bottom", "font": sup_font, "borderpad": 0})
        if self._sup.get("y"):
            t_ = markup.html(self._sup["y"])
            ann.append({"xref": "paper", "yref": "paper", "x": Lg / fw, "y": (box[1] + box[3]) / 2 / fh,
                        "text": f"<b>{t_}</b>" if bold else t_, "showarrow": False, "xanchor": "left",
                        "yanchor": "middle", "textangle": -90, "font": sup_font, "borderpad": 0})
        ann += self.paper_extra
        shapes += self._break_shapes(panels)
        # ---- legend
        traces = [t for _, _, t in sorted(self.traces, key=lambda q: (q[0], q[1]))]
        pos = self.legend_pos
        if pos != "none":
            first = panels[0]
            for it in self.legend_items:
                if not first.polar:
                    it.setdefault("xaxis", first.xid)
                    it.setdefault("yaxis", first.yid)
                it["_panel"] = None
            traces += [it for it in self.legend_items if not it.get("_pie")]
            fs = self.fpx["legend"]
            lw_, lh_ = self._legend_box
            gap = 0.9 * base
            cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
            cx = min(max(cx, pad + lw_ / 2), fw - pad - lw_ / 2)
            cy = min(max(cy, pad + lh_ / 2), fh - pad - lh_ / 2)
            lg: dict = {"font": {"size": round(fs, 2), "color": self.ink}, "bgcolor": "rgba(0,0,0,0)",
                        "borderwidth": 0, "tracegroupgap": 0, "itemwidth": 30, "itemsizing": "trace",
                        "groupclick": "togglegroup", "itemclick": "toggle", "itemdoubleclick": "toggleothers"}
            if self._legend_max:
                lg["maxheight"] = round(self._legend_max)
            title = self.labels.get("legend") or ""
            if title:
                lg["title"] = {"text": markup.html(title), "font": {"size": round(fs, 2), "color": self.ink},
                               "side": "top"}
            if pos == "right":
                up = (self._key_box[1] + gap) / 2 if self._key_box[1] else 0.0
                lg.update(x=(Rg + gap * 0.3) / fw, y=min(cy + up, fh - pad - lh_ / 2) / fh, xanchor="left",
                          yanchor="middle", orientation="v")
            elif pos == "left":
                lg.update(x=(Lg - gap) / fw, y=cy / fh, xanchor="right", yanchor="middle", orientation="v")
            elif pos in ("top", "bottom"):
                lg.update(x=cx / fw, y=(Tg + gap * 0.4) / fh if pos == "top" else (Bg - gap * 0.5) / fh,
                          xanchor="center", yanchor="bottom" if pos == "top" else "top", orientation="h")
                lg.update(entrywidth=round(self._legend_cols[1]), entrywidthmode="pixels")
            else:
                l, b, r, t = first.rect
                m = 0.7 * fs
                right, top = pos in ("inside_tr", "inside_br"), pos in ("inside_tr", "inside_tl")
                lg.update(x=((r - m) if right else (l + m)) / fw, y=((t - m) if top else (b + m)) / fh,
                          xanchor="right" if right else "left", yanchor="top" if top else "bottom", orientation="v",
                          bgcolor=rgba(self.panel_bg, 0.75))
            layout["legend"] = lg
        # ---- bubble-size key (right-hand strip, under the legend)
        if self._key_box[0]:
            k = self.size_key
            fs = self.fpx["legend"]
            kw_, kh_ = self._key_box
            gap = 0.9 * base
            x0 = Rg + gap * 0.3 + 4
            cy = (box[1] + box[3]) / 2
            lh_ = self._legend_box[1] if pos == "right" else 0.0
            top = cy + kh_ / 2 if not lh_ else min(cy + (kh_ + gap) / 2, fh - pad - lh_ / 2) - lh_ / 2 - gap
            top = max(top, pad + kh_)
            font = {"size": round(fs, 2), "color": self.ink}
            ann.append({"xref": "paper", "yref": "paper", "x": x0 / fw, "y": top / fh, "text": esc(k["title"]),
                        "showarrow": False, "xanchor": "left", "yanchor": "top", "font": font, "borderpad": 0})
            y = top - fs * 1.5
            dmax = max(k["d"]) * PT
            for d, lab in zip(k["d"], k["labels"]):
                d = d * PT
                row = max(d, fs * 1.3) + 4
                cx_, cy_ = x0 + dmax / 2, y - row / 2
                shapes.append({"type": "circle", "xref": "paper", "yref": "paper", "x0": (cx_ - d / 2) / fw,
                               "x1": (cx_ + d / 2) / fw, "y0": (cy_ - d / 2) / fh, "y1": (cy_ + d / 2) / fh,
                               "fillcolor": k["color"], "line": {"width": 0}, "layer": "above"})
                ann.append({"xref": "paper", "yref": "paper", "x": (x0 + dmax + 8) / fw, "y": cy_ / fh, "text": lab,
                            "showarrow": False, "xanchor": "left", "yanchor": "middle", "font": font, "borderpad": 0})
                y -= row
        # ---- free annotations: figure fractions from the top-left corner, above everything
        for a in self.o.get("_annotations") or []:
            color = a.get("color") or self.ink
            if not re.fullmatch(r"#[0-9a-fA-F]{3,8}|[a-zA-Z]+|rgba?\([^)]*\)", str(color)):
                color = self.ink
            x, y = float(a["x"]), 1.0 - float(a["y"])
            if a.get("kind") == "text":
                txt = esc(a.get("text", ""))
                if a.get("bold"):
                    txt = f"<b>{txt}</b>"
                if a.get("italic"):
                    txt = f"<i>{txt}</i>"
                ann.append({"xref": "paper", "yref": "paper", "x": x, "y": y, "text": txt, "showarrow": False,
                            "xanchor": a.get("align") or "center", "yanchor": "middle",
                            "textangle": -float(a.get("angle") or 0), "borderpad": 0,
                            "font": {"size": round(float(a.get("size") or self.fonts["base"]) * PT, 2), "color": color}})
            elif a.get("kind") in ("arrow", "line"):
                x2, y2 = float(a["x2"]), 1.0 - float(a["y2"])
                lw = float(a.get("width") or 1.2) * PT
                if a["kind"] == "line" or (x, y) == (x2, y2):
                    shapes.append({"type": "line", "xref": "paper", "yref": "paper", "x0": x, "y0": y, "x1": x2,
                                   "y1": y2, "line": {"color": color, "width": round(lw, 2)}, "layer": "above"})
                else:                                # head at (x2, y2); the tail is a pixel offset from it
                    ann.append({"xref": "paper", "yref": "paper", "x": x2, "y": y2, "text": "", "showarrow": True,
                                "axref": "pixel", "ayref": "pixel", "ax": round((x - x2) * fw, 2),
                                "ay": round((y2 - y) * fh, 2), "arrowhead": 2, "arrowsize": 1.0,
                                "arrowwidth": round(lw, 2), "arrowcolor": color, "standoff": 0, "startstandoff": 0})
        if self.y2:
            self._right_hover(traces)
        self._apply_sqrt(traces)
        if self.y2 and self.grid is None:
            self._right_axis(panels[0], layout, traces)
        if ann:
            layout["annotations"] = ann
        if shapes:
            layout["shapes"] = shapes
        return clean({"data": traces, "layout": layout, "config": CONFIG})
