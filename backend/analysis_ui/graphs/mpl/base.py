"""Shared machinery of the matplotlib engine.

:class:`Plot` owns one figure for one render. ``begin()`` builds the themed
figure/axes, the type-specific drawer adds its artists, ``finish()`` builds the
legend and lays everything out, ``save()`` encodes the image.

Layout is done by hand instead of with constrained layout: it is faster, it is
deterministic, and it lets us reserve exact room for the things journals care
about (outside legends, significance brackets, risk tables, colour bars).
The algorithm: reserve header / caption / legend strips, then repeatedly place
the axes and measure their tight bounding box until the decorations fit.

Geometry that depends on the final size of the axes in pixels (beeswarms,
bracket stacking, automatic tick rotation, label de-overlapping) is registered
as a *hook* and runs between layout passes:

    phase 0   may change the size of axis decorations a lot (tick rotation)
    phase 1   may change axis limits (significance brackets, label fitting)
    phase 2   only draws inside the axes (beeswarm points, point labels)
"""
from __future__ import annotations

import io
import math
import re
import warnings

import matplotlib
import numpy as np
from matplotlib import colors as mcolors
from matplotlib import ticker as mticker
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.collections import LineCollection, PolyCollection
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.transforms import Bbox

from .. import markup
from ..axes import BreakScale, break_scale, connectors, split_polyline

FALLBACK_COLOR = "#3B6FE0"
Z_REF, Z_BAND, Z_FILL, Z_LINE, Z_POINT, Z_SUMMARY, Z_TEXT = 1.5, 2.0, 2.5, 3.0, 4.0, 5.0, 6.0


# ------------------------------------------------------------------ colours
def rgb(c) -> np.ndarray:
    try:
        return np.array(mcolors.to_rgb(c))
    except ValueError:
        return np.array(mcolors.to_rgb(FALLBACK_COLOR))


def darken(c, amount: float = 0.35) -> str:
    """Mix a colour with black (amount 0–1)."""
    return mcolors.to_hex(rgb(c) * (1 - amount))


def lighten(c, amount: float = 0.5) -> str:
    """Mix a colour with white (amount 0–1)."""
    v = rgb(c)
    return mcolors.to_hex(v + (1 - v) * amount)


def mix(c1, c2, t: float) -> str:
    return mcolors.to_hex(rgb(c1) * (1 - t) + rgb(c2) * t)


def rgba(c, alpha: float = 1.0) -> tuple:
    return (*rgb(c), float(alpha))


def luminance(c) -> float:
    r, g, b = rgb(c)
    return 0.299 * r + 0.587 * g + 0.114 * b


def excluded_color(panel) -> str:
    """Grey of the "×" that marks values excluded in the data table."""
    return "#D1D5DB" if luminance(panel) < 0.4 else "#5B6472"


def contrast_text(bg) -> str:
    """Black or white, whichever reads better on ``bg``."""
    return "#111111" if luminance(bg) > 0.58 else "#FFFFFF"


# ------------------------------------------------------------------ markers
_MARKERS = {"circle": ("o", 1.0), "square": ("s", 0.88), "triangle": ("^", 1.08), "diamond": ("D", 0.76)}
SHAPE_CYCLE = ["circle", "square", "triangle", "diamond", "circle_open", "square_open", "triangle_open"]
LINE_CYCLE = ["-", (0, (5, 2)), (0, (1, 1.6)), (0, (5, 2, 1, 2)), (0, (8, 2, 2, 2))]
LINE_STYLES = {"solid": "-", "dashed": (0, (5, 2)), "dotted": (0, (1, 1.6))}
HATCHES = {"diagonal": "////", "back_diagonal": "\\\\\\\\", "cross": "xxxx", "horizontal": "----",
           "vertical": "||||", "dots": "...."}
_OUR_MATH = re.compile(r"\\math(rm|it|bf|bfit)\{")         # strings built by markup.mathtext


def point_style(shape: str, color, size: float, alpha: float = 1.0, point_color: str = "group",
                ink: str = "#111111", on_fill: bool = False) -> dict:
    """Resolve the point options into concrete marker properties.

    ``size`` is the marker diameter in points. ``on_fill`` marks points drawn
    on top of a filled shape of the same colour (bars, boxes): they get a
    darker rim so they stay visible.
    """
    shape = shape or "circle"
    is_open = shape.endswith("_open")
    marker, k = _MARKERS.get(shape.replace("_open", ""), _MARKERS["circle"])
    d = max(float(size), 0.1) * k
    base = {"group": color, "dark": darken(color, 0.4), "black": ink, "gray": "#8C8C8C",
            "white": color}.get(point_color, color)
    rim = max(0.5, min(1.5, d / 6))
    if is_open:
        fc, ec, lw = "none", base, max(0.8, min(1.8, d / 4.5))
    elif point_color == "white":
        fc, ec, lw = "#FFFFFF", color, max(0.8, min(1.6, d / 5))
    elif on_fill:
        fc, ec, lw = base, darken(base, 0.55), rim
    else:
        fc, ec, lw = base, "none", 0.0
    return {"marker": marker, "d": d, "fc": fc, "ec": ec, "lw": lw, "alpha": float(alpha)}


def line_marker_kw(st: dict) -> dict:
    """``point_style`` result as Line2D keyword arguments."""
    return {"marker": st["marker"], "markersize": st["d"], "markerfacecolor": st["fc"],
            "markeredgecolor": st["ec"], "markeredgewidth": st["lw"]}


# ------------------------------------------------------------------- scales
def scale_fwd(scale):
    """Data -> linear axis position for a scale name or a :class:`BreakScale`."""
    if isinstance(scale, BreakScale):
        return scale.fwd
    return {"log10": np.log10, "log2": np.log2,
            "sqrt": lambda v: np.sqrt(np.maximum(v, 0.0))}.get(scale, lambda v: np.asarray(v, dtype=float))


def scale_inv(scale):
    if isinstance(scale, BreakScale):
        return scale.inv
    return {"log10": lambda t: np.power(10.0, t), "log2": lambda t: np.power(2.0, t),
            "sqrt": lambda t: np.square(np.maximum(t, 0.0))}.get(scale, lambda t: np.asarray(t, dtype=float))


def _plain(v: float) -> str:
    return format(v, ".10g").replace("-", "−")


def _log_formatter(base: int, lo: float, hi: float):
    plain = (lo >= 0.9e-4 and hi <= 1.1e6) if base == 10 else (lo >= 1 / 2048 and hi <= 70000)

    def fmt(v, _pos=None):
        if not v > 0:
            return ""
        if plain:
            return _plain(v)
        e = math.log(v, base)
        if abs(e - round(e)) < 1e-9:
            return rf"$\mathdefault{{{base}^{{{int(round(e))}}}}}$"
        e10 = math.floor(math.log10(v))
        return rf"$\mathdefault{{{v / 10 ** e10:g}{{\times}}10^{{{e10}}}}}$"
    return mticker.FuncFormatter(fmt)


# -------------------------------------------------------------- geometry
def beeswarm(v_px: np.ndarray, d_px: float, max_half_px: float) -> np.ndarray:
    """Offsets (px) across the category axis that make a non-overlapping swarm.

    Points are visited in order of value; each one takes the free position
    closest to the centre line among "centre" and "touching an already placed
    neighbour". If the swarm becomes wider than ``max_half_px`` it is squeezed
    (points then overlap sideways, like every compact beeswarm does).
    """
    n = len(v_px)
    out = np.zeros(n)
    if n < 2 or d_px <= 0:
        return out
    order = np.argsort(v_px, kind="stable")
    y = np.asarray(v_px, dtype=float)[order]
    x = np.zeros(n)
    d2 = d_px * d_px
    start = 0
    for i in range(1, n):
        while y[i] - y[start] >= d_px:
            start += 1
        if start == i:
            continue
        nx, dy2 = x[start:i], (y[i] - y[start:i]) ** 2
        off = np.sqrt(np.maximum(d2 - dy2, 0.0))
        cands = np.concatenate(([0.0], nx - off, nx + off))
        cands = cands[np.argsort(np.abs(cands), kind="stable")]
        ok = ((cands[:, None] - nx[None, :]) ** 2 + dy2[None, :] >= d2 - 1e-6).all(axis=1)
        x[i] = cands[int(np.argmax(ok))] if ok.any() else 0.0
    m = np.abs(x).max()
    if m > max_half_px > 0:
        x *= max_half_px / m
    elif max_half_px <= 0:
        x[:] = 0
    out[order] = x
    return out


def kde_curve(vals: np.ndarray, adjust: float = 1.0, trim: bool = True, cut: float = 2.0, n: int = 128):
    """Gaussian KDE (Scott bandwidth × ``adjust``) on a grid: ``(grid, density)``,
    or ``None`` when the values have no spread."""
    v = np.asarray(vals, dtype=float)
    v = v[np.isfinite(v)]
    if len(v) < 2:
        return None
    sd = v.std(ddof=1)
    if not sd > 0:
        return None
    bw = sd * len(v) ** (-0.2) * max(float(adjust), 0.05)
    lo, hi = (v.min(), v.max()) if trim else (v.min() - cut * bw, v.max() + cut * bw)
    grid = np.linspace(lo, hi, n)
    src = v if len(v) <= 4000 else np.quantile(v, np.linspace(0, 1, 4000))
    z = (grid[:, None] - src[None, :]) / bw
    dens = np.exp(-0.5 * z * z).sum(axis=1) / (len(src) * bw * math.sqrt(2 * math.pi))
    return grid, dens


# ---------------------------------------------------------------- rc params
_RC_BASE: dict | None = None
_RC_SKIP = {"backend", "backend_fallback", "interactive", "toolbar", "figure.raise_window", "tk.window_focus",
            "webagg.port", "webagg.address", "webagg.port_retries", "webagg.open_in_browser", "timezone"}


def build_rc(fonts: dict, theme: dict, editable: bool) -> dict:
    """A complete rc dict: matplotlib's factory defaults plus our style, so the
    result never depends on what other code did to the global rcParams."""
    global _RC_BASE
    if _RC_BASE is None:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            _RC_BASE = {k: v for k, v in matplotlib.rcParamsDefault.items()
                        if k not in _RC_SKIP and not k.startswith("_")}
    family = fonts.get("family") or "DejaVu Sans"
    rc = dict(_RC_BASE)
    rc.update({
        "font.family": [family, "DejaVu Sans"], "font.size": fonts["base"],
        "mathtext.fontset": "custom", "mathtext.rm": family, "mathtext.it": f"{family}:italic",
        "mathtext.bf": f"{family}:bold", "mathtext.default": "regular",
        "mathtext.cal": family, "mathtext.sf": family, "mathtext.tt": family,
        "axes.unicode_minus": True, "axes.formatter.use_mathtext": True,
        "svg.fonttype": "none" if editable else "path", "pdf.fonttype": 42 if editable else 3,
        "svg.hashsalt": "analysis-ui",
        "text.color": theme["text"], "axes.labelcolor": theme["text"], "axes.edgecolor": theme["axis"],
        "xtick.color": theme["axis"], "ytick.color": theme["axis"],
        "xtick.labelcolor": theme["text"], "ytick.labelcolor": theme["text"],
        "figure.dpi": 100, "figure.facecolor": theme["bg"], "axes.facecolor": theme["panel_bg"],
        "savefig.facecolor": "auto", "savefig.edgecolor": "none",
        "legend.frameon": False, "lines.solid_capstyle": "butt", "lines.dash_capstyle": "butt",
        "patch.linewidth": 0.0, "hatch.linewidth": 0.6, "path.simplify": True,
    })
    if "mathtext.bfit" in matplotlib.rcParams:
        rc["mathtext.bfit"] = f"{family}:italic:bold"
    return rc


class _Hooks(list):
    """Deferred drawing steps. Each hook remembers the panel (axes, frames,
    bracket tops ...) that was current when it was queued, so drawers can keep
    writing ``p.ax`` and still work when a graph is split into facets."""

    def __init__(self, plot):
        super().__init__()
        self.plot = plot

    def append(self, fn):
        p = self.plot
        state = p._state()

        def run():
            saved = p._state()
            p._set_state(state)
            try:
                fn()
            finally:
                p._set_state(saved)
        super().append(run)


# ====================================================================== Plot
class Plot:
    def __init__(self, payload: dict):
        self.payload = payload
        self.type = payload["type"]
        self.o = o = payload["options"]
        self.frames = payload.get("frames") or {}
        self.computed = payload.get("computed") or {}
        self.theme, self.fonts, self.raw_labels = o["_theme"], o["_fonts"], o["_labels"]
        bold = {"title": bool(self.theme.get("title_bold")), "x": bool(self.theme.get("axis_title_bold")),
                "y": bool(self.theme.get("axis_title_bold"))}
        self.labels = {k: markup.mathtext(v, bold.get(k, False)) for k, v in self.raw_labels.items()}
        self.series: dict = o.get("_series") or {}   # per-series styles (graphs/series.py)
        self._right = None                           # (axes, spec) of the right-hand Y axis
        self.colors = dict(zip([str(n) for n in o.get("_color_names", [])], o.get("_color_values", [])))
        self.ink, self.axis_color = self.theme["text"], self.theme["axis"]
        self.bg, self.panel = self.theme["bg"], self.theme["panel_bg"]
        self.flip = bool(o.get("flip"))
        self.W = min(max(float(o.get("width") or 5.0), 1.0), 60.0)
        self.H = min(max(float(o.get("height") or 4.0), 1.0), 60.0)
        self.dpi = 100.0
        self.px = self.dpi / 72.0                    # pixels per typographic point
        self.fig = Figure(figsize=(self.W, self.H), dpi=self.dpi, facecolor=self.bg)
        self.canvas = FigureCanvasAgg(self.fig)
        self._renderer = None
        self.axes: list = []                         # every axes taking part in the layout
        self.ax = None
        self.scales = {"x": "linear", "y": "linear"}
        self.legend_items: list[tuple] = []          # (handle, label)
        self.legend_auto: str | None = None          # what "auto" means; None = by item count
        self.legend_kw: dict = {}
        self.legend = None
        self.legend_pos = "none"
        self.hooks: tuple[list, list, list] = (_Hooks(self), _Hooks(self), _Hooks(self))
        self.faceted = False                         # True while drawing a multi-panel graph
        self.full_frames = self.frames               # unfiltered frames (facets filter self.frames)
        self._axis_cfg: dict = {}                    # per panel: displayed axis -> (scale, tick step)
        self._sup: dict = {}                         # shared axis titles of a faceted graph
        self._grid = None                            # facet grid description
        self._measure = False
        self.placer = None                           # callable(l, b, r, t) in px -> positions the axes
        self.title_span = "axes"
        self.tops: list[tuple[float, float]] = []    # (category position, highest drawn value)
        self._texts: dict = {}
        self._inner = None
        self._in_inset = False                       # True while the inset copy of a graph is drawn
        self._grid_side = None                       # callable(l, b, r, t) -> r: places axes right of a facet grid

    # ------------------------------------------------------------ small helpers
    _STATE = ("ax", "tops", "scales", "_axis_cfg", "frames", "computed")

    def _state(self) -> tuple:
        return tuple(getattr(self, k) for k in self._STATE)

    def _set_state(self, state: tuple):
        for k, v in zip(self._STATE, state):
            setattr(self, k, v)

    @property
    def renderer(self):
        if self._renderer is None:
            self._renderer = self.canvas.get_renderer()
        return self._renderer

    def color(self, key) -> str:
        return self.colors.get(str(key)) or FALLBACK_COLOR

    def accent(self, color, amount: float = 0.45) -> str:
        """A shade of ``color`` that stands out from it *and* from the panel:
        darker on light themes, lighter on dark ones."""
        return lighten(color, amount) if luminance(self.panel) < 0.4 else darken(color, amount)

    def sty(self, key) -> dict:
        """The style of one series beyond its colour ({} = the graph's options)."""
        return self.series.get(str(key)) or {}

    def bar_bases(self, keys, default: float):
        """Where the bars of these series start: ``default``, or one value per bar
        when some series are read on the right-hand axis."""
        bases = (self.o.get("_y2") or {}).get("bars")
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
        """Which displayed axis carries the values of a categorical graph."""
        return "x" if self.flip else "y"

    @property
    def cname(self) -> str:
        return "y" if self.flip else "x"

    def text_size(self, text: str, size: float, bold: bool = False) -> tuple[float, float]:
        """Width and height of a (possibly multi-line) string in pixels."""
        from matplotlib.font_manager import FontProperties
        fp = FontProperties(size=size, weight="bold" if bold else "normal")
        w = h = 0.0
        for line in str(text).split("\n"):
            lw, lh, _ = self.renderer.get_text_width_height_descent(line or " ", fp, bool(_OUR_MATH.search(line)))
            w, h = max(w, lw), h + max(lh, size * self.px * 1.0) * 1.15
        return w, h

    def wrap(self, text: str, size: float, max_px: float, bold: bool = False) -> str:
        """Greedy word wrap so that long titles and captions stay on the canvas."""
        out = []
        for para in str(text).split("\n"):
            line = ""
            for word in para.split(" "):
                trial = f"{line} {word}" if line else word
                if line and self.text_size(trial, size, bold)[0] > max_px:
                    out.append(line)
                    line = word
                else:
                    line = trial
            out.append(line)
        return "\n".join(out)

    def wrap_label(self, key: str, size: float, max_px: float, bold: bool = False) -> str:
        """:meth:`wrap` of a title / caption, which may carry markup."""
        raw = self.raw_labels[key]
        if not markup.has_markup(raw):
            return self.wrap(self.labels[key], size, max_px, bold)
        lines = markup.wrap(raw, lambda s: self.text_size(markup.mathtext(s, bold), size, bold)[0] > max_px)
        return "\n".join(markup.mathtext(line, bold) for line in lines)

    # ---------------------------------------------------------------- begin
    def begin(self):
        f, th = self.fonts, self.theme
        fig = self.fig
        ha = "center" if th.get("title_align") == "center" else "left"
        room = self.fig.bbox.width - 1.5 * f["base"] * self.px
        if self.labels.get("title"):
            bold = bool(th.get("title_bold"))
            self._texts["title"] = fig.text(0.5, 1, self.wrap_label("title", f["title"], room, bold), ha=ha,
                                            va="top", fontsize=f["title"], color=self.ink, linespacing=1.15,
                                            fontweight="bold" if bold else "normal")
        if self.labels.get("subtitle"):
            self._texts["subtitle"] = fig.text(0.5, 1, self.wrap_label("subtitle", f["subtitle"], room),
                                               ha=ha, va="top", fontsize=f["subtitle"], linespacing=1.15,
                                               color=mix(self.ink, self.bg, 0.25))
        if self.labels.get("caption"):
            self._texts["caption"] = fig.text(0, 0, self.wrap_label("caption", f["caption"], room),
                                              ha="left", va="bottom", fontsize=f["caption"], linespacing=1.15,
                                              color=mix(self.ink, self.bg, 0.3))
        self.ax = self.new_axes()
        self.placer = self._place_single
        return self

    def new_axes(self, **kw):
        ax = self.fig.add_axes([0.16, 0.16, 0.74, 0.7], **kw)
        self.style_axes(ax)
        self.axes.append(ax)
        return ax

    def style_axes(self, ax):
        th, f = self.theme, self.fonts
        ax.set_facecolor(self.panel)
        ax.set_axisbelow(True)
        lw = float(th.get("axis_width") or 0)
        frame = th.get("frame", "L")
        visible = {"L": ("left", "bottom"), "box": ("left", "bottom", "top", "right")}.get(frame, ())
        for side, sp in ax.spines.items():
            sp.set_visible(side in visible and lw > 0)
            sp.set_linewidth(lw)
            sp.set_color(self.axis_color)
            sp.set_capstyle("projecting")
        tick_dir = th.get("tick_dir", "out")
        k = max(f["base"] / 11.0, 0.6)
        length = 0 if tick_dir == "none" else 4.0 * k
        tw = lw if lw > 0 else 0.6
        common = dict(direction="out" if tick_dir == "none" else tick_dir, color=self.axis_color,
                      labelcolor=self.ink, labelsize=f["tick"], pad=3.0 * k)
        ax.tick_params(axis="both", which="major", length=length, width=tw, **common)
        ax.tick_params(axis="both", which="minor", length=length * 0.55, width=tw * 0.75, **common)
        grid = th.get("grid", "none")
        if self.flip and grid in ("x", "y"):         # grid lines follow the value axis
            grid = "x" if grid == "y" else "y"
        ax.grid(False)
        if grid in ("x", "y", "both"):
            ax.grid(True, axis=grid, which="major", color=th.get("grid_color", "#E6E6E6"),
                    linewidth=max(0.5, 0.75 * k), zorder=0)
        weight = "bold" if th.get("axis_title_bold") else "normal"
        for axis in (ax.xaxis, ax.yaxis):
            axis.label.set(fontsize=f["axis_title"], fontweight=weight, color=self.ink)
            axis.labelpad = 4.0 * k
            axis.get_offset_text().set(fontsize=f["tick"], color=self.ink)

    def axis_titles(self, x: str | None = None, y: str | None = None, ax=None):
        """Axis titles from ``_labels`` (x = category/horizontal role, y = value
        role; they swap sides on flipped graphs)."""
        ax = ax or self.ax
        x = self.labels.get("x", "") if x is None else x
        y = self.labels.get("y", "") if y is None else y
        if self.flip:
            x, y = y, x
        if self.faceted:                             # one shared title per axis, placed by the layout
            self._sup = {"x": x or "", "y": y or ""}
            return
        ax.set_xlabel(x or "")
        ax.set_ylabel(y or "")

    def ref_lines(self, categorical: bool = False, ax=None):
        """User reference lines. ``hlines`` are positions on the value (Y)
        axis, ``vlines`` on the X axis (1-based slots on categorical axes)."""
        ax = ax or self.ax
        kw = dict(color=self.axis_color, linewidth=max(0.6, 0.8 * self.fonts["base"] / 11), linestyle=(0, (4, 3)),
                  zorder=Z_REF)
        off = 1.0 if categorical else 0.0
        for v in self.o.get("_hlines") or []:
            (ax.axvline if self.flip else ax.axhline)(v, **kw)
        for v in self.o.get("_vlines") or []:
            (ax.axhline if self.flip else ax.axvline)(v - off, **kw)

    # ------------------------------------------------------------ axis set-up
    def cat_axis(self, labels: list[str], ax=None, pad: float = 0.6, which: str | None = None,
                 invert: bool | None = None, auto_angle: bool = True):
        """Categorical axis with one slot per label at 0..n-1."""
        ax = ax or self.ax
        which = which or self.cname
        n = max(len(labels), 1)
        ticks = np.arange(len(labels))
        if which == "x":
            ax.set_xlim(-pad, n - 1 + pad)
            ax.set_xticks(ticks, [str(l) for l in labels])
            ax.xaxis.set_minor_locator(mticker.NullLocator())
            angle = str(self.o.get("x_tick_angle") or "auto")
            if angle == "auto":
                if auto_angle:
                    self.hooks[0].append(lambda: self._auto_angle(ax))
            else:
                self.rotate_xticks(ax, float(angle))
        else:
            invert = True if invert is None else invert
            ax.set_ylim((n - 1 + pad, -pad) if invert else (-pad, n - 1 + pad))
            ax.set_yticks(ticks, [str(l) for l in labels])
            ax.yaxis.set_minor_locator(mticker.NullLocator())

    @staticmethod
    def rotate_xticks(ax, angle: float):
        for t in ax.get_xticklabels():
            if angle == 0:
                t.set(rotation=0, ha="center", va="top", rotation_mode="default")
            elif angle >= 90:
                t.set(rotation=90, ha="right", va="center", rotation_mode="anchor")
            else:
                t.set(rotation=angle, ha="right", va="top", rotation_mode="anchor")

    def _auto_angle(self, ax):
        """Rotate category labels only when they would run into each other."""
        labels = [t for t in ax.get_xticklabels() if t.get_text()]
        if len(labels) < 2:
            return
        ticks = ax.get_xticks()
        x0, x1 = ax.get_xlim()
        step = float(np.min(np.diff(np.sort(ticks)))) if len(ticks) > 1 else 1.0
        slot = ax.bbox.width * step / max(abs(x1 - x0), 1e-9)
        fs = labels[0].get_fontsize()
        sample = sorted(labels, key=lambda t: -max(len(s) for s in t.get_text().split("\n")))[:6]
        widest = max(self.text_size(t.get_text(), fs)[0] for t in sample)
        if widest + 0.6 * fs * self.px <= slot:
            return
        line_h = fs * self.px * 1.2
        self.rotate_xticks(ax, 45 if line_h * 1.3 <= slot else 90)
        if line_h > slot:                            # even vertical labels collide: shrink, then thin out
            new = max(slot / self.px / 1.2, 4.5)
            keep = max(int(math.ceil(new * self.px * 1.2 / slot - 0.05)), 1)
            for i, t in enumerate(ax.get_xticklabels()):
                t.set_fontsize(new)
                t.set_visible(i % keep == 0)

    def num_axis(self, which: str, prefix: str | None = None, *, zero: bool = False, pad: float = 0.05,
                 lo: float | None = None, hi: float | None = None, pad_lo: float | None = None,
                 pad_hi: float | None = None, ax=None, data: tuple | None = None, symmetric: bool = False):
        """Configure a numeric axis from the ``{prefix}_min/_max/_scale/_tick_step``
        options and the data limits collected so far.

        which   displayed axis ("x" | "y");  prefix  option prefix (None = no user options)
        zero    bar-like: the axis includes 0 and there is no gap between 0 and the bars
        lo/hi   fixed automatic limits (the user's min/max still win)
        data    explicit (min, max) instead of the axes' data limits
        """
        ax = ax or self.ax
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
            minpos = d0 if d0 > 0 else np.inf
        elif which == "x":
            (d0, d1), minpos = ax.dataLim.intervalx, ax.dataLim.minposx
        else:
            (d0, d1), minpos = ax.dataLim.intervaly, ax.dataLim.minposy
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
        axis = ax.xaxis if which == "x" else ax.yaxis
        set_scale = ax.set_xscale if which == "x" else ax.set_yscale
        if scale == "log10":
            set_scale("log", base=10)
        elif scale == "log2":
            set_scale("log", base=2)
        elif scale == "sqrt":
            set_scale("function", functions=(scale_fwd("sqrt"), scale_inv("sqrt")))
        elif isinstance(scale, BreakScale):
            set_scale("function", functions=(scale.fwd, scale.inv))
            ax._aui_breaks = {**getattr(ax, "_aui_breaks", {}), which: scale}
            self._break_marks(ax, which, scale)
        (ax.set_xlim if which == "x" else ax.set_ylim)(v0, v1)
        if ax is self.ax:
            self.scales[which] = scale
            self._axis_cfg[which] = (scale, step)
        self._ticks(axis, scale, v0, v1, step)
        if which == "x" and prefix is not None:
            angle = str(o.get("x_tick_angle") or "auto")
            if angle not in ("auto", "0"):
                # tick labels do not exist before the first draw: rotate through tick params
                a = float(angle)
                ax.tick_params(axis="x", labelrotation=a)
                self.hooks[0].append(lambda: self.rotate_xticks(ax, a))
        return v0, v1

    def _ticks(self, axis, scale, lo: float, hi: float, step):
        if isinstance(scale, BreakScale):            # tick positions of both segments come from the payload
            axis.set_major_locator(mticker.FixedLocator(scale.ticks))
            fmt = mticker.ScalarFormatter(useOffset=False, useMathText=True)
            fmt.set_powerlimits((-4, 6))
            axis.set_major_formatter(fmt)
            axis.set_minor_locator(mticker.NullLocator())
            return
        if scale in ("log10", "log2"):
            base = 10 if scale == "log10" else 2
            span = math.log(hi / lo, base)
            minor = mticker.NullLocator()
            if base == 10 and span >= 1.2:
                major = mticker.LogLocator(base=10, subs=(1.0,), numticks=10)
                if span <= 8:
                    minor = mticker.LogLocator(base=10, subs=np.arange(2, 10) * 1.0, numticks=40)
            elif base == 10 and span >= 0.45:
                major = mticker.LogLocator(base=10, subs=(1.0, 2.0, 5.0), numticks=10)
                minor = mticker.LogLocator(base=10, subs=np.arange(1, 10) * 1.0, numticks=40)
            elif base == 2 and span >= 1.5:
                major = mticker.LogLocator(base=2, subs=(1.0,), numticks=10)
            else:
                major = mticker.MaxNLocator(nbins=6, steps=[1, 2, 2.5, 5, 10])
            axis.set_major_locator(major)
            axis.set_major_formatter(_log_formatter(base, lo, hi))
            axis.set_minor_locator(minor)
            axis.set_minor_formatter(mticker.NullFormatter())
            return
        try:
            step = float(step) if step else 0.0
        except (TypeError, ValueError):
            step = 0.0
        if step > 0 and (hi - lo) / step <= 60:
            axis.set_major_locator(mticker.MultipleLocator(step))
        else:
            axis.set_major_locator(mticker.MaxNLocator(nbins="auto", steps=[1, 2, 2.5, 5, 10]))
        fmt = mticker.ScalarFormatter(useOffset=False, useMathText=True)
        fmt.set_powerlimits((-4, 6))
        axis.set_major_formatter(fmt)
        axis.set_minor_locator(mticker.AutoMinorLocator() if self.o.get("minor_ticks") and not self._in_inset
                               else mticker.NullLocator())

    def value_axis(self, **kw):
        """The numeric axis of a categorical graph (options are always ``y_*``)."""
        return self.num_axis(self.vname, "y", **kw)

    def _break_marks(self, ax, which: str, sc: BreakScale):
        """The gap of a broken axis: a band in the panel colour over the omitted
        range (it interrupts bars and lines that cross the break and hides what
        lies inside), the axis line cut open, and the slashes on it. Brackets and
        labels are drawn above the band."""
        from matplotlib.patches import Rectangle
        horizontal = which == "x"                    # the broken axis runs left to right
        trans = ax.get_xaxis_transform() if horizontal else ax.get_yaxis_transform()
        xy0, w, h = ((sc.a, 0.0), sc.b - sc.a, 1.0) if horizontal else ((0.0, sc.a), 1.0, sc.b - sc.a)
        band = Rectangle(xy0, w, h, transform=trans, facecolor=self.panel, edgecolor="none", linewidth=0,
                         zorder=Z_SUMMARY + 0.8)
        band.set_in_layout(False)
        ax.add_artist(band)
        lw = float(self.theme.get("axis_width") or 0)
        frame = self.theme.get("frame", "L")
        lines = {"L": (0.0,), "box": (0.0, 1.0)}.get(frame, ()) if lw > 0 else ()
        k = max(self.fonts["base"] / 11.0, 0.6)
        slash = [(-0.5, -1.0), (0.5, 1.0)] if horizontal else [(-1.0, -0.5), (1.0, 0.5)]
        for f in lines or (0.0,):                    # (the slashes mark the break even without an axis line)
            ends = ([sc.a, sc.b], [f, f]) if horizontal else ([f, f], [sc.a, sc.b])
            if f in lines:
                cut = Line2D(*ends, transform=trans, color=self.bg, linewidth=lw + 1.0, solid_capstyle="butt",
                             clip_on=False, zorder=Z_SUMMARY + 0.85)
                cut.set_in_layout(False)
                ax.add_artist(cut)
            if sc.style == "slashes":
                marks = Line2D(*ends, transform=trans, linestyle="none", marker=slash, markersize=9.0 * k,
                               markeredgecolor=self.axis_color, markeredgewidth=max(lw, 0.8), clip_on=False,
                               zorder=Z_TEXT)
                marks.set_in_layout(False)
                ax.add_artist(marks)

    def _split_at_breaks(self):
        """Lines get a vertex on each edge of a break they cross, so that their
        visible parts keep their true direction (see ``axes.split_polyline``)."""
        from matplotlib.transforms import IdentityTransform
        none = (None, "None", "none", "", " ")
        for ax in self.fig.axes:
            br = getattr(ax, "_aui_breaks", None)
            if not br:
                continue
            bx, by = br.get("x"), br.get("y")

            def other(axis, broken):
                t = axis.get_transform()
                if broken is not None or isinstance(t, IdentityTransform):
                    return None, None
                return t.transform_non_affine, t.inverted().transform_non_affine
            fx, ix = other(ax.xaxis, bx)
            fy, iy = other(ax.yaxis, by)
            for line in ax.lines:
                if line.get_transform() != ax.transData or line.get_drawstyle() != "default" \
                        or line.get_linestyle() in none:
                    continue
                x, y = np.asarray(line.get_xdata(orig=False), dtype=float), np.asarray(line.get_ydata(orig=False), dtype=float)
                x2, y2, src = split_polyline(x, y, bx, by, fx, ix, fy, iy)
                if len(x2) == len(x):
                    continue
                if line.get_marker() not in none:
                    line.set_markevery([int(i) for i in np.nonzero(src >= 0)[0]])
                line.set_data(x2, y2)
            for coll in ax.collections:
                if not isinstance(coll, LineCollection) or coll.get_transform() != ax.transData:
                    continue
                segs = [np.asarray(sg, dtype=float) for sg in coll.get_segments()]
                new = [np.column_stack(split_polyline(sg[:, 0], sg[:, 1], bx, by, fx, ix, fy, iy)[:2]) if len(sg) else sg
                       for sg in segs]
                if any(len(a) != len(b) for a, b in zip(new, segs)):
                    coll.set_segments(new)

    # ------------------------------------------------------------------ inset
    def draw_inset(self, draw, spec: dict):
        """A zoomed copy of the graph inside the main axes: ``draw`` runs again
        on a small axes restricted to ``spec["x"]`` × ``spec["y"]``; the legend,
        axis titles and layout of the main graph are left alone."""
        main = self.ax
        x0, y0, x1, y1 = spec["box"]
        iax = main.inset_axes([x0, y0, x1 - x0, y1 - y0], zorder=Z_TEXT + 0.5)
        self.style_axes(iax)
        saved = self._state()
        legend = (list(self.legend_items), self.legend_auto, dict(self.legend_kw))
        self.ax, self.tops, self.scales, self._axis_cfg = iax, [], {"x": "linear", "y": "linear"}, {}
        self._in_inset = True
        try:
            draw(self)
        finally:
            self._in_inset = False
            self._set_state(saved)
            self.legend_items, self.legend_auto, self.legend_kw = legend
        iax.set_xlim(*spec["x"])
        iax.set_ylim(*spec["y"])
        iax.set_xlabel("")
        iax.set_ylabel("")
        k = max(self.fonts["base"] / 11.0, 0.6)
        lw = max(float(self.theme.get("axis_width") or 0) * 0.8, 0.6)
        for axis, ticks in ((iax.xaxis, spec.get("x_ticks")), (iax.yaxis, spec.get("y_ticks"))):
            axis.set_major_locator(mticker.FixedLocator(list(ticks or [])))
            axis.set_minor_locator(mticker.NullLocator())
        iax.tick_params(axis="both", which="major", labelsize=self.fonts["tick"] * 0.8, labelrotation=0,
                        length=0 if self.theme.get("tick_dir") == "none" else 2.5 * k, width=lw, pad=2.0 * k)
        iax.grid(False)
        iax.set_facecolor(self.panel)
        for sp in iax.spines.values():
            sp.set_visible(True)
            sp.set_linewidth(lw)
            sp.set_color(self.axis_color)
        if spec.get("outline", True):                # the magnified region and the lines that join it to the inset
            from matplotlib.patches import ConnectionPatch, Rectangle
            (rx0, rx1), (ry0, ry1) = spec["x"], spec["y"]
            kw = dict(edgecolor=self.axis_color, linewidth=max(lw * 0.9, 0.6), zorder=Z_TEXT + 0.4)
            rect = Rectangle((rx0, ry0), rx1 - rx0, ry1 - ry0, facecolor="none", **kw)
            rect.set_in_layout(False)
            main.add_artist(rect)
            to_axes = main.transScale + main.transLimits                   # data -> axes fractions
            f = to_axes.transform([(rx0, ry0), (rx1, ry1)])
            frac = (float(f[0, 0]), float(f[0, 1]), float(f[1, 0]), float(f[1, 1]))
            for (ax_, ay_), (bx_, by_) in connectors(frac, (x0, y0, x1, y1)):
                con = ConnectionPatch(xyA=(ax_, ay_), coordsA=main.transAxes, xyB=(bx_, by_), coordsB=main.transAxes,
                                      color=self.axis_color, linewidth=kw["linewidth"], zorder=Z_TEXT + 0.4,
                                      clip_on=True)
                con.set_in_layout(False)
                main.add_artist(con)
        return iax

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

    # --------------------------------------------- flip-aware drawing helpers
    def bars(self, c, v, width, base=0.0, ax=None, **kw):
        ax = ax or self.ax
        c, v = np.asarray(c, dtype=float), np.asarray(v, dtype=float)
        base = np.broadcast_to(np.asarray(base, dtype=float), v.shape)
        if self.flip:
            return ax.barh(c, v - base, height=width, left=base, **kw)
        return ax.bar(c, v - base, width=width, bottom=base, **kw)

    def segments(self, c0, v0, c1, v1, ax=None, **kw):
        """Many straight segments (category, value) -> (category, value) as one collection."""
        ax = ax or self.ax
        c0, v0, c1, v1 = (np.atleast_1d(np.asarray(a, dtype=float)) for a in (c0, v0, c1, v1))
        c0, v0, c1, v1 = np.broadcast_arrays(c0, v0, c1, v1)
        ok = np.isfinite(c0) & np.isfinite(v0) & np.isfinite(c1) & np.isfinite(v1)
        if not ok.any():
            return None
        a, b = self.xy(c0[ok], v0[ok]), self.xy(c1[ok], v1[ok])
        segs = np.stack([np.column_stack(a), np.column_stack(b)], axis=1)
        for key in ("colors", "color"):              # per-segment colours must follow the mask
            col = kw.get(key)
            if isinstance(col, (list, np.ndarray)) and len(col) == len(ok) and not isinstance(col, str):
                kw[key] = [cc for cc, k in zip(col, ok) if k]
        kw.setdefault("capstyle", "butt")
        lc = LineCollection(segs, **kw)
        ax.add_collection(lc, autolim=False)
        ax.update_datalim(segs.reshape(-1, 2))
        return lc

    def polys(self, shapes: list, ax=None, **kw):
        """Polygons given as (category array, value array) pairs."""
        ax = ax or self.ax
        verts = [np.column_stack(self.xy(np.asarray(c, dtype=float), np.asarray(v, dtype=float))) for c, v in shapes]
        if not verts:
            return None
        pc = PolyCollection(verts, **kw)
        ax.add_collection(pc, autolim=False)
        ax.update_datalim(np.vstack(verts))
        return pc

    def line(self, c, v, ax=None, **kw):
        return (ax or self.ax).plot(*self.xy(np.asarray(c, dtype=float), np.asarray(v, dtype=float)), **kw)

    def scatter(self, c, v, st: dict, ax=None, zorder=Z_POINT, **kw):
        """Scatter with a ``point_style`` dict (size = marker diameter in pt)."""
        x, y = self.xy(np.asarray(c, dtype=float), np.asarray(v, dtype=float))
        return (ax or self.ax).scatter(x, y, s=st["d"] ** 2, marker=st["marker"], facecolors=st["fc"],
                                       edgecolors=st["ec"], linewidths=st["lw"], alpha=st["alpha"],
                                       zorder=zorder, **kw)

    def excluded_marks(self, c, v, ax=None):
        """Values excluded in the data table (``frames["excluded"]``): grey "×"
        on top of everything else, with a thin halo so they stay visible on
        bars. Part of the data limits, never of the legend."""
        c, v = np.atleast_1d(np.asarray(c, dtype=float)), np.atleast_1d(np.asarray(v, dtype=float))
        ok = np.isfinite(c) & np.isfinite(v)
        if not ok.any():
            return
        x, y = self.xy(c[ok], v[ok])
        d = min(max(self.num("point_size", 5.0), 4.0), 9.0) + 4.0
        k = max(self.fonts["base"] / 11, 0.7)
        for col, lw in ((self.panel, 3.8 * k), (excluded_color(self.panel), 1.8 * k)):
            (ax or self.ax).scatter(x, y, s=d * d, marker="x", color=col, linewidths=lw, zorder=Z_SUMMARY + 0.6)

    def note(self, c, v, ax=None):
        """Tell the autoscaler about data that will only be drawn in a hook."""
        c, v = np.atleast_1d(np.asarray(c, dtype=float)), np.atleast_1d(np.asarray(v, dtype=float))
        c, v = np.broadcast_arrays(c, v)
        ok = np.isfinite(c) & np.isfinite(v)
        if ok.any():
            (ax or self.ax).update_datalim(np.column_stack(self.xy(c[ok], v[ok])))

    def errorbars(self, c, center, lo, hi, cap: float, lw: float, color, direction: str = "both",
                  ax=None, zorder=Z_SUMMARY):
        """Error bars along the value axis. ``cap`` is the full cap width in
        category units; NaN ends are simply not drawn."""
        c, center, lo, hi = (np.atleast_1d(np.asarray(a, dtype=float)) for a in (c, center, lo, hi))
        lo_d = center if direction == "up" else np.where(np.isfinite(lo), lo, center)
        hi_d = np.where(np.isfinite(hi), hi, center)
        ok = np.isfinite(center) & (np.isfinite(lo) | np.isfinite(hi))
        if not ok.any():
            return
        cs, ls, hs = c[ok], lo_d[ok], hi_d[ok]
        C0, V0, C1, V1 = [cs], [ls], [cs], [hs]
        if cap > 0:
            up = np.isfinite(hi[ok])
            C0.append(cs[up] - cap / 2); V0.append(hs[up]); C1.append(cs[up] + cap / 2); V1.append(hs[up])
            if direction != "up":
                dn = np.isfinite(lo[ok])
                C0.append(cs[dn] - cap / 2); V0.append(ls[dn]); C1.append(cs[dn] + cap / 2); V1.append(ls[dn])
        self.segments(np.concatenate(C0), np.concatenate(V0), np.concatenate(C1), np.concatenate(V1),
                      ax=ax, colors=color, linewidths=lw, zorder=zorder)

    # --------------------------------------------------------------- legend
    def lg_patch(self, label, color, alpha: float = 1.0, ec="none", lw: float = 0.0, ls="-",
                 hatch: str | None = None, hatch_color=None):
        handle = Patch(facecolor=rgba(color, alpha), edgecolor=ec, linewidth=lw, linestyle=ls)
        if hatch:                                    # the hatching is a second patch on top (its own colour)
            handle = (handle, Patch(facecolor="none", edgecolor=hatch_color, hatch=hatch, linewidth=0))
            self.legend_kw.update(handlelength=1.8, handleheight=1.4)
        self.legend_items.append((handle, str(label)))

    def lg_point(self, label, st: dict):
        self.legend_items.append((Line2D([], [], linestyle="none", alpha=st["alpha"], **line_marker_kw(st)),
                                  str(label)))

    def lg_line(self, label, color, lw: float, ls="-", st: dict | None = None, alpha: float = 1.0):
        kw = line_marker_kw(st) if st else {}
        self.legend_items.append((Line2D([], [], color=color, linewidth=lw, linestyle=ls, alpha=alpha, **kw),
                                  str(label)))

    def _make_legend(self, pos: str, ncols: int):
        f = self.fonts
        handles = [h for h, _ in self.legend_items]
        labels = [l for _, l in self.legend_items]
        has_line = any(isinstance(h, Line2D) and h.get_linestyle() not in ("None", "none") for h in handles)
        kw = dict(fontsize=f["legend"], title=self.labels.get("legend") or None, title_fontsize=f["legend"],
                  frameon=False, borderpad=0.0, borderaxespad=0.0, handlelength=2.1 if has_line else 1.1,
                  handleheight=0.9, handletextpad=0.55, labelspacing=0.5, columnspacing=1.4, ncols=ncols,
                  labelcolor=self.ink, alignment="left")
        kw.update(self.legend_kw)
        if pos.startswith("inside"):
            loc = {"inside_tr": "upper right", "inside_tl": "upper left", "inside_br": "lower right",
                   "inside_bl": "lower left"}.get(pos, "upper right")
            kw.update(borderaxespad=0.7, frameon=True, framealpha=0.75, facecolor=self.panel, edgecolor="none",
                      borderpad=0.3, fancybox=False)
            leg = self.ax.legend(handles, labels, loc=loc, **kw)
            leg.set_zorder(Z_TEXT + 1)
        else:
            loc = {"right": "center left", "left": "center right", "top": "lower center",
                   "bottom": "upper center"}[pos]
            leg = self.fig.legend(handles, labels, loc=loc, bbox_to_anchor=(0.5, 0.5),
                                  bbox_transform=self.fig.transFigure, **kw)
        if leg.get_title() is not None:
            leg.get_title().set_color(self.ink)
        return leg

    def _build_legend(self):
        pos = str(self.o.get("legend_position") or "auto")
        if pos == "auto":
            pos = self.legend_auto or ("right" if len(self.legend_items) > 1 else "none")
        if pos == "none" or not self.legend_items or pos not in (
                "right", "left", "top", "bottom", "inside_tr", "inside_tl", "inside_br", "inside_bl"):
            self.legend_pos = "none"
            return
        self.legend_pos = pos
        n = len(self.legend_items)
        fw, fh = self.fig.bbox.width, self.fig.bbox.height
        if pos in ("top", "bottom"):
            ncols = n
            while True:
                leg = self._make_legend(pos, ncols)
                if ncols == 1 or leg.get_window_extent(self.renderer).width <= fw * 0.94:
                    break
                w = leg.get_window_extent(self.renderer).width
                leg.remove()
                ncols = max(1, min(ncols - 1, int(ncols * fw * 0.94 / w)))
        else:
            leg = self._make_legend(pos, 1)
            limit = fh * (0.8 if not pos.startswith("inside") else 0.55)
            h = leg.get_window_extent(self.renderer).height
            if h > limit and n > 2:
                leg.remove()
                leg = self._make_legend(pos, min(int(math.ceil(h / limit)), 4))
        self.legend = leg

    # --------------------------------------------------------------- layout
    def _place_single(self, l, b, r, t):
        self.set_pos(self.ax, l, b, r, t)

    def set_pos(self, ax, l, b, r, t):
        fw, fh = self.fig.bbox.width, self.fig.bbox.height
        ax.set_position([l / fw, b / fh, max(r - l, 4) / fw, max(t - b, 4) / fh])
        if self._right is not None and ax is self.ax:
            self._right[0].set_position([l / fw, b / fh, max(r - l, 4) / fw, max(t - b, 4) / fh])

    def _right_axis(self):
        """The right-hand Y axis (``options["_y2"]``). The data are already in
        left-axis coordinates, so this only writes tick labels: an empty axes
        over the main one, with a 0-1 scale, ticks placed by :meth:`_sync_right`."""
        y2 = self.o.get("_y2")
        if not y2 or self.faceted:
            return
        sec = self.fig.add_axes(self.ax.get_position().bounds, label="right")
        self.style_axes(sec)
        sec.patch.set_visible(False)
        sec.grid(False)
        sec.xaxis.set_visible(False)
        sec.yaxis.tick_right()
        sec.yaxis.set_label_position("right")
        lw = float(self.theme.get("axis_width") or 0)
        for side, sp in sec.spines.items():
            sp.set_visible(side == "right" and self.theme.get("frame", "L") in ("L", "box") and lw > 0)
        sec.yaxis.set_minor_locator(mticker.NullLocator())
        bold = bool(self.theme.get("axis_title_bold"))
        sec.set_ylabel(markup.mathtext(y2.get("title") or "", bold))
        sec.set_ylim(0.0, 1.0)
        self._right = (sec, y2)
        self.axes.append(sec)
        self._sync_right()

    def _sync_right(self):
        """Place the right-hand ticks for the present limits of the left axis."""
        if self._right is None:
            return
        sec, y2 = self._right
        fwd = scale_fwd(self.scales["y"])
        lo, hi = (float(fwd(v)) for v in self.ax.get_ylim())
        with np.errstate(all="ignore"):
            f = (np.asarray(fwd(np.asarray(y2["at"], dtype=float)), dtype=float) - lo) / (hi - lo)
        keep = [(float(v), markup.mathtext(t)) for v, t in zip(f, y2["labels"]) if -1e-6 <= v <= 1 + 1e-6]
        sec.yaxis.set_major_locator(mticker.FixedLocator([v for v, _ in keep]))
        sec.yaxis.set_major_formatter(mticker.FixedFormatter([t for _, t in keep]))

    def place_square(self, ax, l, b, r, t, aspect: float = 1.0):
        """Largest box with height/width = ``aspect`` centred in the rectangle."""
        w, h = r - l, t - b
        if h / max(w, 1e-9) > aspect:
            nh = w * aspect
            b, t = b + (h - nh) / 2, b + (h + nh) / 2
        else:
            nw = h / aspect
            l, r = l + (w - nw) / 2, l + (w + nw) / 2
        self.set_pos(ax, l, b, r, t)
        return l, b, r, t

    def _axes_box(self) -> Bbox:
        return Bbox.union([ax.bbox for ax in self.axes])

    def _layout(self):
        r = self.renderer
        fw, fh = self.fig.bbox.width, self.fig.bbox.height
        base = self.fonts["base"] * self.px
        pad = 0.65 * base
        L, B, R, T = pad, pad, fw - pad, fh - pad
        header = False
        for key in ("title", "subtitle"):
            art = self._texts.get(key)
            if art is not None:
                art.set_y(T / fh)
                T -= art.get_window_extent(r).height + 0.3 * base
                header = True
        if header:
            T -= 0.35 * base
        cap = self._texts.get("caption")
        if cap is not None:
            cap.set_position((pad / fw, B / fh))
            B += cap.get_window_extent(r).height + 0.6 * base
        leg, pos = self.legend, self.legend_pos
        gap = 0.9 * base
        if leg is not None and not pos.startswith("inside"):
            ext = leg.get_window_extent(r)
            if pos == "right":
                R -= ext.width + gap
            elif pos == "left":
                L += ext.width + gap
            elif pos == "top":
                T -= ext.height + gap * 0.8
            else:
                B += ext.height + gap * 0.8
        Lg, Bg, Rg, Tg = L, B, R, T                  # legend anchors sit outside the shared axis titles
        supx, supy = self._texts.get("supx"), self._texts.get("supy")
        if supx is not None:
            B += supx.get_window_extent(r).height + 0.45 * base
        if supy is not None:
            L += supy.get_window_extent(r).width + 0.45 * base
        min_w, min_h = 0.25 * fw, 0.25 * fh
        inner = self._inner or (L + 4 * base, B + 3 * base, R - base, T - base)
        for it in range(4):
            self._measure = it < 2                   # facet grids measure their panels on the first two rounds
            self.placer(*inner)
            box = self._axes_box()
            if self._grid is not None:               # panels were measured by the grid placer: reuse
                tight = Bbox.union([Bbox.from_extents(ax.bbox.x0 - o[0], ax.bbox.y0 - o[1], ax.bbox.x1 + o[2],
                                                      ax.bbox.y1 + o[3])
                                    for ax, o in zip(self.axes, self._grid["overhang"])])
            else:
                tight = Bbox.union([b for b in (ax.get_tightbbox(r) for ax in self.axes) if b is not None] or [box])
            ml, mb = max(box.x0 - tight.x0, 0), max(box.y0 - tight.y0, 0)
            mr, mt = max(tight.x1 - box.x1, 0), max(tight.y1 - box.y1, 0)
            l, b_, r_, t = L + ml, B + mb, R - mr, T - mt
            if r_ - l < min_w:                       # hopeless: keep a drawable axes, let things clip
                l, r_ = min(l, fw - pad - min_w), max(r_, min(l, fw - pad - min_w) + min_w)
            if t - b_ < min_h:
                b_, t = min(b_, fh - pad - min_h), max(t, min(b_, fh - pad - min_h) + min_h)
            new = (l, b_, r_, t)
            done = max(abs(p - q) for p, q in zip(new, inner)) < 0.75
            inner = new
            if done:
                break
        self._inner = inner
        self._measure = False
        self.placer(*inner)
        box = self._axes_box()
        if supx is not None:
            supx.set_position(((box.x0 + box.x1) / 2 / fw, Bg / fh))
        if supy is not None:
            supy.set_position((Lg / fw, (box.y0 + box.y1) / 2 / fh))
        span = (box.x0, box.x1) if self.title_span == "axes" else (L, R)
        for key in ("title", "subtitle"):
            art = self._texts.get(key)
            if art is None:
                continue
            w = art.get_window_extent(r).width
            if art.get_ha() == "center":
                x = min(max((span[0] + span[1]) / 2, pad + w / 2), fw - pad - w / 2)
                if w > fw - 2 * pad:
                    x = fw / 2
            else:
                x = max(min(span[0], fw - pad - w), pad)
            art.set_x(x / fw)
        if leg is not None and not pos.startswith("inside"):
            cx, cy = (box.x0 + box.x1) / 2, (box.y0 + box.y1) / 2
            ext = leg.get_window_extent(r)
            cx = min(max(cx, pad + ext.width / 2), fw - pad - ext.width / 2)
            cy = min(max(cy, pad + ext.height / 2), fh - pad - ext.height / 2)
            anchor = {"right": (Rg + gap, cy), "left": (Lg - gap, cy), "top": (cx, Tg + gap * 0.8),
                      "bottom": (cx, Bg - gap * 0.8)}[pos]
            leg.set_bbox_to_anchor((anchor[0] / fw, anchor[1] / fh), transform=self.fig.transFigure)

    def finish(self):
        self._right_axis()
        self._build_legend()
        self._layout()
        for phase in (0, 1):
            if self.hooks[phase]:
                for fn in self.hooks[phase]:
                    fn()
                if phase == 1 and self._grid is not None:
                    # brackets extended some panels: share the new limits, then redraw the
                    # brackets (they are sized in pixels) against the final limits
                    self._share_axes()
                    for fn in self.hooks[phase]:
                        fn()
                    self._share_axes()               # the second run can still nudge a limit by a hair
                self._sync_right()
                self._layout()
        for fn in self.hooks[2]:
            fn()
        self._split_at_breaks()
        self._annotations()

    # --------------------------------------------------------------- facets
    def draw_facets(self, draw):
        """Run ``draw`` once per facet, each time on its own axes with the
        frames / brackets / fits of that facet, then arrange the panels in a
        grid with shared axis titles and a single legend."""
        c = self.computed
        names = [str(n) for n in c["facets"]]
        n = len(names)
        mode = c.get("facet_axes") or "shared"
        ncols = c.get("facet_cols")
        if not ncols:
            # the grid whose panels come closest to a pleasant 5:4 shape
            ncols = min(range(1, n + 1), key=lambda k: (abs(math.log(
                (self.W / k) / (self.H / math.ceil(n / k)) / 1.25)), -k))
        ncols = int(min(max(int(ncols), 1), n))
        nrows = int(math.ceil(n / ncols))
        full_frames, full_computed = self.frames, self.computed
        self.faceted = True
        panels, legend = [], None
        f = self.fonts
        for k, name in enumerate(names):
            ax = self.ax if k == 0 else self.new_axes()
            self.ax, self.tops, self.scales, self._axis_cfg = ax, [], {"x": "linear", "y": "linear"}, {}
            self.frames = {key: df[df["facet"].astype(str).to_numpy() == name].reset_index(drop=True)
                           if "facet" in df.columns else df for key, df in full_frames.items()}
            self.computed = dict(full_computed)
            for key in ("brackets", "fits"):
                if key in full_computed:
                    self.computed[key] = [b for b in full_computed[key] or [] if str(b.get("facet")) == name]
            draw(self)
            if k == 0:                               # the legend is the same in every panel: keep the first
                legend = (list(self.legend_items), self.legend_auto, dict(self.legend_kw))
            else:
                self.legend_items, self.legend_auto, self.legend_kw = list(legend[0]), legend[1], dict(legend[2])
            if c.get("facet_labels", True):
                ax.set_title(name, fontsize=f["tick"] * 1.05, fontweight="bold", color=self.ink, pad=0.4 * f["base"])
            panels.append(self._state())
        self._set_state(panels[0])
        self.frames, self.computed = full_frames, full_computed
        # "y" in the option means the value / Y role, which is horizontal on flipped graphs
        share_x_role, share_y_role = mode != "free", mode == "shared"
        share = {"x": share_y_role if self.flip else share_x_role, "y": share_x_role if self.flip else share_y_role}
        self._grid = {"panels": panels, "ncols": ncols, "nrows": nrows, "share": share,
                      "overhang": [(0.0, 0.0, 0.0, 0.0)] * n, "hgap": 0.0, "vgap": 0.0}
        self._share_axes()
        for k, st in enumerate(panels):
            ax = st[0]
            row, col = divmod(k, ncols)
            if share["y"] and col > 0:
                ax.tick_params(axis="y", which="both", labelleft=False)
                ax.yaxis.offsetText.set_visible(False)
            if share["x"] and k + ncols < n:         # a panel below shows the labels
                ax.tick_params(axis="x", which="both", labelbottom=False)
                ax.xaxis.offsetText.set_visible(False)
            if c.get("facet_labels", True):
                self.hooks[0].append(lambda ax=ax, name=names[k]: ax.title.set_text(
                    self.wrap(name, ax.title.get_fontsize(), max(ax.bbox.width, 30), True)))
        weight = "bold" if self.theme.get("axis_title_bold") else "normal"
        kw = dict(fontsize=f["axis_title"], fontweight=weight, color=self.ink)
        if self._sup.get("x"):
            self._texts["supx"] = self.fig.text(0.5, 0, self._sup["x"], ha="center", va="bottom", **kw)
        if self._sup.get("y"):
            self._texts["supy"] = self.fig.text(0, 0.5, self._sup["y"], ha="left", va="center", rotation=90, **kw)
        self.placer = self._place_grid

    def _share_axes(self):
        """Give shared axes of all panels the same limits and ticks."""
        g = self._grid
        for which in ("x", "y"):
            if not g["share"][which]:
                continue
            lims = [(st[0].get_xlim() if which == "x" else st[0].get_ylim()) for st in g["panels"]]
            lo, hi = min(min(l) for l in lims), max(max(l) for l in lims)
            if lims[0][0] > lims[0][1]:              # inverted (categories on a flipped graph)
                lo, hi = hi, lo
            for st in g["panels"]:
                ax, cfg = st[0], st[3].get(which)
                (ax.set_xlim if which == "x" else ax.set_ylim)(lo, hi)
                if cfg is not None:
                    self._ticks(ax.xaxis if which == "x" else ax.yaxis, cfg[0], min(lo, hi), max(lo, hi), cfg[1])

    def _place_grid(self, l, b, r, t):
        g = self._grid
        if self._grid_side is not None:              # something beside the panels (a shared colour bar)
            r = self._grid_side(l, b, r, t)
        axes = [st[0] for st in g["panels"]]
        n, ncols, nrows = len(axes), g["ncols"], g["nrows"]
        base = self.fonts["base"] * self.px
        if self._measure:
            # how far the decorations of every panel stick out of its axes: (left, bottom, right, top)
            rd = self.renderer
            over = []
            for ax in axes:
                tb, bb = ax.get_tightbbox(rd), ax.bbox
                over.append((max(bb.x0 - tb.x0, 0), max(bb.y0 - tb.y0, 0), max(tb.x1 - bb.x1, 0),
                             max(tb.y1 - bb.y1, 0)) if tb is not None else (0.0, 0.0, 0.0, 0.0))
            g["overhang"] = over
            cols, rows = [k % ncols for k in range(n)], [k // ncols for k in range(n)]
            g["hgap"] = (max((o[0] for o, c in zip(over, cols) if c > 0), default=0)
                         + max((o[2] for o, c in zip(over, cols) if c < ncols - 1), default=0) + 0.9 * base)
            g["vgap"] = (max((o[1] for k, o in enumerate(over) if k + ncols < n), default=0)
                         + max((o[3] for o, rw in zip(over, rows) if rw > 0), default=0) + 0.7 * base)
        w = max((r - l - g["hgap"] * (ncols - 1)) / ncols, 8)
        h = max((t - b - g["vgap"] * (nrows - 1)) / nrows, 8)
        for k, ax in enumerate(axes):
            row, col = divmod(k, ncols)
            x0, y1 = l + col * (w + g["hgap"]), t - row * (h + g["vgap"])
            self.set_pos(ax, x0, y1 - h, x0 + w, y1)

    # ---------------------------------------------------------- annotations
    def _annotations(self):
        """Free text / arrows / lines in figure fractions from the top-left
        corner. Drawn last and never part of the layout."""
        from matplotlib.patches import FancyArrowPatch
        fig = self.fig
        for a in self.o.get("_annotations") or []:
            color = a.get("color") or self.ink
            try:
                mcolors.to_rgba(color)
            except ValueError:
                color = self.ink
            x, y = float(a["x"]), 1.0 - float(a["y"])
            if a.get("kind") == "text":
                fig.text(x, y, a.get("text", ""), ha=a.get("align") or "center", va="center",
                         rotation=float(a.get("angle") or 0), rotation_mode="anchor",
                         fontsize=float(a.get("size") or self.fonts["base"]), color=color,
                         fontweight="bold" if a.get("bold") else "normal",
                         fontstyle="italic" if a.get("italic") else "normal", zorder=100)
            elif a.get("kind") in ("arrow", "line"):
                x2, y2 = float(a["x2"]), 1.0 - float(a["y2"])
                lw = float(a.get("width") or 1.2)
                if a["kind"] == "line" or (x, y) == (x2, y2):
                    fig.add_artist(Line2D([x, x2], [y, y2], transform=fig.transFigure, color=color, linewidth=lw,
                                          solid_capstyle="round", zorder=100))
                else:
                    fig.add_artist(FancyArrowPatch(
                        (x, y), (x2, y2), transform=fig.transFigure, arrowstyle="-|>,head_length=0.9,head_width=0.38",
                        mutation_scale=5.0 + 4.5 * lw, linewidth=lw, color=color, shrinkA=0, shrinkB=0,
                        joinstyle="miter", capstyle="butt", zorder=100))

    # ---------------------------------------------------- significance brackets
    def note_top(self, c: float, v: float):
        if v is not None and np.isfinite(v):
            self.tops.append((float(c), float(v)))

    def add_brackets(self, spans: list[tuple[float, float, str]]):
        """Queue significance brackets between category positions (c1, c2, label)."""
        spans = [(min(a, b), max(a, b), str(lab)) for a, b, lab in spans if lab is not None]
        if spans:
            drawn: list = []
            self.hooks[1].append(lambda: self._draw_brackets(spans, drawn))

    def _draw_brackets(self, spans, drawn: list):
        """``drawn`` holds the artists of a previous run (facets run this twice)."""
        while drawn:
            drawn.pop().remove()
        ax, f, px = self.ax, self.fonts, self.px
        scale = self.scales[self.vname]
        fwd, inv = scale_fwd(scale), scale_inv(scale)
        lim = ax.get_xlim() if self.flip else ax.get_ylim()
        lo_t, hi0_t = float(fwd(lim[0])), float(fwd(lim[1]))
        H = ax.bbox.width if self.flip else ax.bbox.height
        cat_px = (ax.bbox.height if self.flip else ax.bbox.width) / max(
            abs(np.diff(ax.get_ylim() if self.flip else ax.get_xlim())[0]), 1e-9)
        fs = f["tick"]
        lw = max(0.7, min(float(self.theme.get("axis_width") or 0.8), 1.4))
        tick, gap, level_gap = 3.0 * px, 4.5 * px, 2.5 * px
        inset = min(3.0 * px / cat_px, 0.12)
        tops_c = np.array([c for c, _ in self.tops] or [0.0])
        tops_t = fwd(np.array([v for _, v in self.tops] or [lim[0]]))

        def is_stars(lab):
            return bool(lab) and set(lab) <= {"*"}

        def label_px(lab):                           # room taken along the value axis
            if self.flip:
                return self.text_size(lab, fs * (1.2 if is_stars(lab) else 1.0))[1] * (0.55 if is_stars(lab) else 0.9) \
                    + 2 * px
            return (fs * 0.62 if is_stars(lab) else fs * 1.12) * px + 1.5 * px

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
            need = max(p[4] for p in placed) + 2 * px * u
            new_hi = max(hi0_t, need)
            if abs(new_hi - hi_t) < 0.25 * u or (new_hi - lo_t) > 6 * (hi0_t - lo_t):
                hi_t = new_hi
                break
            hi_t = new_hi
        (ax.set_xlim if self.flip else ax.set_ylim)(lim[0], float(inv(hi_t)))
        u = (hi_t - lo_t) / max(H, 1.0)
        C0, V0, C1, V1 = [], [], [], []
        for a, b, lab, line, _ in placed:
            a2, b2 = (a + inset, b - inset) if b - a > 2.5 * inset else (a, b)
            v_line, v_tick = float(inv(line)), float(inv(line - tick * u))
            C0 += [a2, a2, b2]; V0 += [v_tick, v_line, v_line]
            C1 += [a2, b2, b2]; V1 += [v_line, v_line, v_tick]
            stars = is_stars(lab)
            size = fs * (1.2 if stars else 1.0)
            xy = self.xy((a + b) / 2, v_line)
            if self.flip:
                art = ax.annotate(lab, xy, xytext=(1.5 if not stars else -0.12 * size, 0), textcoords="offset points",
                            ha="left", va="center", rotation=270, fontsize=size, color=self.ink, zorder=Z_TEXT, annotation_clip=False)
            else:
                art = ax.annotate(lab, xy, xytext=(0, 1.5 if not stars else -0.36 * size), textcoords="offset points",
                                  ha="center", va="bottom", fontsize=size, color=self.ink, zorder=Z_TEXT,
                                  annotation_clip=False)
            drawn.append(art)
        drawn.append(self.segments(C0, V0, C1, V1, colors=self.ink, linewidths=lw, zorder=Z_TEXT,
                                   capstyle="projecting", clip_on=False))

    # ---------------------------------------------------------- point labels
    def label_points(self, x, y, texts, size: float, radius_pt: float = 3.0, color=None,
                     avoid: np.ndarray | None = None, max_labels: int = 250):
        """Label points (data coords) with a greedy search for a free spot
        around each point; labels pushed away get a thin connector."""
        self.hooks[2].append(lambda: self._label_points(np.asarray(x, dtype=float), np.asarray(y, dtype=float),
                                                        list(texts), size, radius_pt, color, avoid, max_labels))

    def _label_points(self, x, y, texts, size, radius_pt, color, avoid, max_labels):
        ax, px = self.ax, self.px
        keep = [i for i, t in enumerate(texts) if t not in (None, "") and np.isfinite(x[i]) and np.isfinite(y[i])]
        keep = keep[:max_labels]
        if not keep:
            return
        pts = ax.transData.transform(np.column_stack([x, y]))
        obstacles = pts if avoid is None else ax.transData.transform(avoid)
        obstacles = obstacles[np.isfinite(obstacles).all(axis=1)]
        box = ax.bbox
        placed = np.empty((0, 4))
        r0 = (radius_pt + 1.5) * px
        angles = [45, 135, 315, 225, 90, 270, 0, 180, 20, 160, 340, 200, 70, 110, 290, 250]
        dirs = [(math.cos(math.radians(a)), math.sin(math.radians(a))) for a in angles]
        rings = [r0, r0 + 8 * px, r0 + 18 * px, r0 + 30 * px, r0 + 46 * px]
        color = color or self.ink
        m = 1.5 * px                                 # breathing space around every label
        for i in keep:
            w, h = self.text_size(texts[i], size)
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
                    if x0 < box.x0 or x1 > box.x1 or y0 < box.y0 or y1 > box.y1:
                        cost += 60
                    if len(placed):
                        cost += 100 * ((x0 - m < placed[:, 2]) & (x1 + m > placed[:, 0])
                                       & (y0 - m < placed[:, 3]) & (y1 + m > placed[:, 1])).sum()
                    cost += ((obstacles[:, 0] > x0 - m) & (obstacles[:, 0] < x1 + m)
                             & (obstacles[:, 1] > y0 - m) & (obstacles[:, 1] < y1 + m)).sum()
                    if best is None or cost < best[0]:
                        best = (cost, ox, oy, sx, sy, (x0, y0, x1, y1), ring_i)
                if best[0] < 0.8 * (ring_i + 1):     # a free spot in this ring: stop searching
                    break
            _, ox, oy, sx, sy, rect, ring_i = best
            placed = np.vstack([placed, rect])
            ax.annotate(texts[i], (x[i], y[i]), xytext=(ox / px, oy / px), textcoords="offset points",
                        ha="right" if sx < 0 else "center" if sx == 0 else "left",
                        va="top" if sy < 0 else "center" if sy == 0 else "bottom",
                        fontsize=size, color=color, zorder=Z_TEXT,
                        arrowprops=(dict(arrowstyle="-", linewidth=0.5, color=mix(color, self.panel, 0.4),
                                         shrinkA=0.5, shrinkB=radius_pt) if ring_i > 0 else None))

    # ----------------------------------------------------------------- save
    def save(self) -> bytes:
        fmt = str(self.payload.get("format") or "svg").lower()
        dpi = int(self.payload.get("dpi") or 300)
        transparent = bool(self.theme.get("transparent")) and fmt != "jpg"
        if transparent:
            self.fig.patch.set_alpha(0.0)
            for ax in self.fig.axes:
                ax.patch.set_alpha(0.0)
        kw: dict = {"format": "jpeg" if fmt == "jpg" else fmt, "facecolor": "none" if transparent else self.bg,
                    "edgecolor": "none"}
        if fmt == "svg":
            kw["metadata"] = {"Date": None}
        elif fmt == "pdf":
            kw["metadata"] = {"CreationDate": None}
        elif fmt == "eps":
            # PostScript has no alpha channel: translucent artists are drawn opaque
            kw["dpi"] = max(dpi, 20)
            kw["facecolor"] = self.bg
            buf = io.BytesIO()
            import logging
            ps_log = logging.getLogger("matplotlib.backends.backend_ps")
            level = ps_log.level
            ps_log.setLevel(logging.ERROR)
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    self.fig.savefig(buf, **kw)
            finally:
                ps_log.setLevel(level)
            return buf.getvalue()
        else:
            kw["dpi"] = max(dpi, 20)
            if fmt == "tiff":
                kw["pil_kwargs"] = {"compression": "tiff_lzw"}
            elif fmt == "jpg":
                kw["pil_kwargs"] = {"quality": 95}
        buf = io.BytesIO()
        self.fig.savefig(buf, **kw)
        return buf.getvalue()


def tidy_labels(labels) -> list[str]:
    """Row labels as text; whole numbers that arrive as floats ("14.0") lose the ".0"."""
    out = [str(l) for l in labels]
    if out and all(s.endswith(".0") and s[:-2].lstrip("-").isdigit() for s in out):
        out = [s[:-2] for s in out]
    return out
