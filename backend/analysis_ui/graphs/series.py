"""Per-series styles (the ``series_styles`` option) and the right-hand Y axis,
resolved once for all three engines.

Series styles
-------------
``series_styles`` is ``{series name: {setting: value}}``; the series names are
the colour keys (the names ``group_colors`` uses). :func:`clean` validates it,
:func:`apply` turns it into what the engines draw:

* ``color`` overrides ``group_colors`` and the palette (done in ``style.resolve``);
* ``hidden`` removes the series from the prepared frames (statistics computed
  from all groups, e.g. a Tukey test, are not recomputed);
* ``axis: "right"`` — see below;
* everything else ends up in ``options["_series"][name]``, already resolved:

  ``shape``, ``size``              markers
  ``line_style``, ``line_width``   lines (XY, interaction plot, summary lines)
  ``outline_style``, ``outline_width``   outlines of bars, boxes and violins
  ``pattern``, ``hatch``           hatching of a filled body and its colour
  ``open`` (True), ``edge``        unfilled body and the colour of its outline

On a graph of points and lines ``fill`` picks the open or solid version of the
marker, so the engines see it only as ``shape``.

Right-hand axis
---------------
The engines never draw on two coordinate systems. The values of the series on
the right are *mapped into left-axis coordinates* here (:class:`Secondary`), so
bars, error bars, fits, brackets, swarms and insets land in the right place by
construction, and the engines only add a second set of tick labels::

    options["_y_range"]  [lo, hi] of the left axis (used like automatic limits)
    options["_y2"]       {"title", "names", "scale", "min", "max",
                          "at": [tick positions in LEFT coordinates], "labels": [...],
                          "bars": {name: where its bars start, left coordinates},
                          "map": [right t0, t1, left t0, t1], "left_scale"}
"""
from __future__ import annotations

import math
import re

import numpy as np
import pandas as pd

from ..core.errors import AnalysisError
from .mpl.base import SHAPE_CYCLE, darken, lighten, luminance, scale_fwd, scale_inv

SHAPES = ("circle", "square", "triangle", "diamond", "circle_open", "square_open", "triangle_open")
LINE_STYLES = ("solid", "dashed", "dotted")
PATTERNS = ("none", "diagonal", "back_diagonal", "cross", "horizontal", "vertical", "dots")
FILLS = ("solid", "open")
AXES = ("left", "right")
KEYS = ("color", "shape", "size", "line_style", "line_width", "pattern", "fill", "axis", "hidden")
LOG = ("log10", "log2")

_BODY = ("color", "shape", "size", "line_style", "line_width", "pattern", "fill", "axis", "hidden")
_POINTS = ("color", "shape", "size", "line_style", "line_width", "fill", "axis", "hidden")
_LINES = ("color", "line_style", "line_width", "hidden")
_AREAS = ("color", "pattern", "fill", "hidden")

#: render type -> the settings it honours (every other type with series: colour only)
FEATURES = {
    "column_bar": _BODY, "grouped_bar": _BODY, "box": _BODY, "grouped_box": _BODY, "violin": _BODY,
    "grouped_violin": _BODY, "raincloud": _BODY,
    "column_scatter": _POINTS, "grouped_points": _POINTS, "interaction_line": _POINTS, "xy": _POINTS,
    "before_after": ("color", "shape", "size", "fill", "hidden"),
    "ecdf": _LINES, "density": _LINES, "survival": _LINES, "roc": _LINES,
    "histogram": _AREAS, "count_bar": _AREAS,
}
BODY_TYPES = {"column_bar", "grouped_bar", "box", "grouped_box", "violin", "grouped_violin", "raincloud",
              "histogram", "count_bar"}
ZERO_BASED = {"column_bar", "grouped_bar"}
#: render types that can have a right-hand Y axis
Y2_TYPES = {t for t, keys in FEATURES.items() if "axis" in keys}


def features(render_type: str) -> tuple:
    return FEATURES.get(render_type, ("color",))


# ------------------------------------------------------------------ validation
_HEX = re.compile(r"#[0-9A-Fa-f]{6}")


def _bad(name, what) -> AnalysisError:
    return AnalysisError(f"Series style for “{name}”: {what}")


def clean(raw) -> dict[str, dict]:
    """Validated series styles. Unknown settings and values are refused; a
    setting that is empty (None or "") or switched off counts as not set.
    Names that are not series of the graph are kept and ignored."""
    if raw in (None, ""):
        return {}
    if not isinstance(raw, dict):
        raise AnalysisError("The series styles must be a list of series names, each with its settings.")
    out: dict[str, dict] = {}
    for name, style in raw.items():
        if style is None:
            continue
        if not isinstance(style, dict):
            raise _bad(name, "expected settings such as color or shape.")
        s: dict = {}
        for key, v in style.items():
            if key not in KEYS:
                raise _bad(name, f"“{key}” is not a setting. Use one of: {', '.join(KEYS)}.")
            if v is None or v == "":
                continue
            if key == "color":
                if not (isinstance(v, str) and _HEX.fullmatch(v)):
                    raise _bad(name, f"the color “{v}” is not of the form #RRGGBB (e.g. #1F77B4).")
                s[key] = v
            elif key == "hidden":
                if not isinstance(v, bool):
                    raise _bad(name, "“hidden” is either true or false.")
                if v:
                    s[key] = True
            elif key in ("size", "line_width"):
                lo, hi = (0.5, 30.0) if key == "size" else (0.1, 12.0)
                try:
                    f = float(v)
                except (TypeError, ValueError):
                    f = math.nan
                if isinstance(v, bool) or not lo <= f <= hi:
                    raise _bad(name, f"{key.replace('_', ' ')} must be a number from {lo:g} to {hi:g} points.")
                s[key] = f
            else:
                allowed = {"shape": SHAPES, "line_style": LINE_STYLES, "pattern": PATTERNS, "fill": FILLS,
                           "axis": AXES}[key]
                if v not in allowed:
                    raise _bad(name, f"{key.replace('_', ' ')} “{v}” is not available. Use one of: {', '.join(allowed)}.")
                s[key] = v
        if s:
            out[str(name)] = s
    return out


# ------------------------------------------------------------------ right axis
def requested_right(options: dict, render_type: str) -> set[str]:
    """Series that ask for the right axis, when nothing about the graph's
    options rules a second axis out (used while preparing the data)."""
    if render_type not in Y2_TYPES or blocked(render_type, options, False):
        return set()
    return {n for n, s in (options.get("series_styles") or {}).items() if (s or {}).get("axis") == "right"}


def blocked(render_type: str, o: dict, faceted: bool) -> str | None:
    """Why this graph cannot have a right-hand axis (None: it can)."""
    if render_type not in Y2_TYPES:
        return "this kind of graph has only one Y axis"
    if o.get("flip"):
        return "a horizontal graph has no right-hand axis"
    if render_type == "grouped_bar" and o.get("position") == "stack":
        return "stacked bars add up on one axis"
    if o.get("y_break") and (o.get("y_scale") or "linear") == "linear":
        return "the Y axis is broken"
    if faceted or o.get("facet"):
        return "a graph split into panels has one Y axis per panel"
    return None


class Secondary:
    """Right-axis values <-> left-axis coordinates."""

    def __init__(self, spec: dict):
        self.r0, self.r1, self.l0, self.l1 = spec["map"]
        self.fwd_r, self.inv_r = scale_fwd(spec["scale"]), scale_inv(spec["scale"])
        self.fwd_l, self.inv_l = scale_fwd(spec["left_scale"]), scale_inv(spec["left_scale"])
        self.log_r = spec["scale"] in LOG
        self.sqrt_r = spec["scale"] == "sqrt"

    def to_left(self, v):
        v = np.asarray(v, dtype=float)
        with np.errstate(all="ignore"):
            t = np.asarray(self.fwd_r(v), dtype=float)
            out = np.asarray(self.inv_l(self.l0 + (t - self.r0) / (self.r1 - self.r0) * (self.l1 - self.l0)),
                             dtype=float)
        if self.log_r:
            out = np.where(v > 0, out, np.nan)
        return np.where(np.isfinite(v), out, np.nan)

    def to_right(self, v):
        v = np.asarray(v, dtype=float)
        with np.errstate(all="ignore"):
            t = np.asarray(self.fwd_l(v), dtype=float)
            return np.asarray(self.inv_r(self.r0 + (t - self.l0) / (self.l1 - self.l0) * (self.r1 - self.r0)),
                              dtype=float)


def _value_columns(render_type: str) -> dict[str, tuple]:
    """Which columns of which frames are positions on the Y axis."""
    if render_type == "xy":
        return {"main": ("y",), "summary": ("center", "lo", "hi"), "excluded": ("y",), "fit": ("y", "lo", "hi")}
    return {"main": ("value",), "summary": ("center", "lo", "hi"), "excluded": ("value",)}


def _drawn(render_type: str, o: dict, frames: dict, computed: dict) -> list[tuple[str, tuple]]:
    """(frame, columns) whose values the graph actually shows: they set the axis ranges."""
    cols = _value_columns(render_type)
    use = ["excluded"]
    if render_type == "xy":
        has_summary = computed.get("mode") in ("summary", "both") and "summary" in frames
        if not has_summary or computed.get("mode") == "both":
            use.append("main")
        if has_summary:
            use.append("summary")
    elif render_type in ("column_bar", "grouped_bar", "interaction_line"):
        use.append("summary")
        if o.get("show_points", render_type != "interaction_line"):
            use.append("main")
    elif render_type in ("column_scatter", "grouped_points"):
        use.append("main")
        if o.get("show_summary", True):
            use.append("summary")
    else:                                             # boxes and violins
        use.append("main")
    return [(n, cols[n]) for n in use if n in frames]


def _values(frames: dict, parts: list, names: set) -> np.ndarray:
    out = [np.array([], dtype=float)]
    for frame, cols in parts:
        df = frames[frame]
        if not len(df) or "group" not in df.columns:
            continue
        sub = df[df["group"].astype(str).isin(names)]
        out += [sub[c].to_numpy(dtype=float) for c in cols if c in sub.columns]
    v = np.concatenate(out)
    return v[np.isfinite(v)]


def _tails(render_type: str, o: dict, frames: dict, names: set) -> np.ndarray:
    """Violins reach beyond their data: the ends of their densities."""
    if render_type == "raincloud":
        cut = 1.0
    elif render_type == "violin" and not o.get("violin_trim", True):
        cut = 2.0
    else:
        return np.array([], dtype=float)
    from .mpl.base import kde_curve
    df, out = frames["main"], []
    for name in names:
        v = df.loc[df["group"].astype(str) == name, "value"].to_numpy(dtype=float)
        k = kde_curve(v, float(o.get("bw_adjust") or 1.0), False, cut)
        if k is not None:
            out += [k[0][0], k[0][-1]]
    return np.array(out, dtype=float)


def _fit_extent(values: np.ndarray, fit: np.ndarray, log: bool) -> np.ndarray:
    """A fitted curve may widen the range only a little (as in the engines)."""
    fit = fit[np.isfinite(fit) & ((fit > 0) if log else True)]
    if not len(values) or not len(fit):
        return values
    lo, hi = float(values.min()), float(values.max())
    span = (hi - lo) or abs(hi) or 1.0
    if log:
        ends = [max(fit.min(), lo / 10), min(fit.max(), hi * 10)]
    else:
        ends = [max(fit.min(), lo - 0.5 * span), min(fit.max(), hi + 0.5 * span)]
    return np.r_[values, ends]


def axis_range(values: np.ndarray, scale: str, umin, umax, zero: bool, pad: float = 0.05) -> tuple[float, float]:
    """Limits of a numeric axis, by the same rules as the engines."""
    log = scale in LOG
    v = np.asarray(values, dtype=float)
    v = v[np.isfinite(v)]
    if log:
        v = v[v > 0]
    elif scale == "sqrt":
        v = np.maximum(v, 0.0)
    d0, d1 = (float(v.min()), float(v.max())) if len(v) else ((1.0, 10.0) if log else (0.0, 1.0))
    if zero and not log:
        d0, d1 = min(d0, 0.0), max(d1, 0.0)
    fwd, inv = scale_fwd(scale), scale_inv(scale)
    t0, t1 = float(fwd(d0)), float(fwd(d1))
    if not t1 > t0:
        w = 0.5 if log else (abs(t0) * 0.1 or 0.5)
        t0, t1 = t0 - w, t0 + w
    span = t1 - t0
    a, b = t0 - pad * span, t1 + pad * span
    if zero:
        if log:
            base = 10.0 if scale == "log10" else 2.0
            a = math.floor(math.log(d0 * 0.8, base)) * math.log(base, base)
        else:
            a = 0.0 if d0 == 0 else a
            b = 0.0 if d1 == 0 else b
    if scale == "sqrt":
        a = max(a, 0.0)
    lo, hi = float(inv(a)), float(inv(b))
    if umin is not None and not (log and umin <= 0) and not (scale == "sqrt" and umin < 0):
        lo = float(umin)
    if umax is not None and not (log and umax <= 0):
        hi = float(umax)
    if not hi > lo:
        if umax is not None and umin is None:
            lo = hi / 10 if log else hi - (abs(hi) or 1.0)
        else:
            hi = lo * 10 if log else lo + (abs(lo) or 1.0)
    return lo, hi


def _nice(span: float, n: int) -> float:
    raw = span / max(n, 1)
    e = math.floor(math.log10(raw))
    for m in (1, 2, 2.5, 5, 10):
        if m * 10 ** e >= raw * 0.999999:
            return float(m * 10 ** e)
    return float(10 ** (e + 1))


def _label(v: float) -> str:
    """Tick label in markup."""
    if v != 0 and (abs(v) >= 1e6 or abs(v) < 1e-4):
        e = math.floor(math.log10(abs(v)))
        m = f"{v / 10 ** e:.3g}"
        power = f"10^{{{e}}}".replace("-", "−")
        if m in ("1", "-1"):
            return ("−" if v < 0 else "") + power
        return m.replace("-", "−") + "×" + power
    return format(v, ".10g").replace("-", "−")


def ticks(scale: str, lo: float, hi: float, n: int) -> tuple[list[float], list[str]]:
    """Right-axis ticks. They go one axis length beyond ``hi``: significance
    brackets may extend the top of the graph."""
    fwd, inv = scale_fwd(scale), scale_inv(scale)
    t0, t1 = float(fwd(lo)), float(fwd(hi))
    top = float(inv(t1 + (t1 - t0)))
    if scale in LOG:
        base = 10.0 if scale == "log10" else 2.0
        span = math.log(hi / lo, base)
        e0, e1 = math.floor(math.log(lo, base)), math.ceil(math.log(top, base))
        if scale == "log10" and span >= 1.2:
            every = max(1, math.ceil(span / n))
            vals = [base ** e for e in range(e0, e1 + 1) if e % every == 0]
        elif scale == "log10" and span >= 0.45:
            vals = [m * base ** e for e in range(e0, e1 + 1) for m in (1, 2, 5)]
        elif scale == "log2" and span >= 1.5:
            every = max(1, math.ceil(span / n))
            vals = [base ** e for e in range(e0, e1 + 1, every)]
        else:
            step = _nice(hi - lo, n)
            vals = [round(k * step, 12) for k in range(math.ceil(lo / step - 1e-9), math.floor(2 * hi / step) + 1)]
    else:
        step = _nice(hi - lo, n)
        k0 = math.ceil(lo / step - 1e-9)
        k1 = min(math.floor(top / step + 1e-9), k0 + 200)
        vals = [round(k * step, 12) for k in range(k0, k1 + 1)]
    vals = [v for v in vals if v >= lo * (1 - 1e-9 if lo > 0 else 1 + 1e-9) - 1e-12 and v <= max(top, hi) * (1 + 1e-9)]
    return vals, [_label(v) for v in vals]


def _align_zero(left: tuple, right: tuple, locked_left: bool, locked_right: bool):
    """Put 0 at the same height on both linear axes of a bar graph (by widening
    them; an axis whose limits the user set stays as it is)."""
    def frac(r):
        return -r[0] / (r[1] - r[0])
    fl, fr = frac(left), frac(right)
    if abs(fl - fr) < 1e-12 or not (0 <= fl <= 1 and 0 <= fr <= 1):
        return left, right
    f = max(fl, fr)
    if f > 0.9:                                      # one side all negative: meet in between
        f = min(max((fl + fr) / 2, 0.1), 0.9)

    def widen(r, own, locked):
        if locked or own == f:
            return r
        return (-f * r[1] / (1 - f), r[1]) if own < f else (r[0], -r[0] * (1 - f) / f)
    return widen(left, fl, locked_left), widen(right, fr, locked_right)


def _right_axis(render_type: str, o: dict, prep, right: set, left: set) -> None:
    """Fill ``o["_y_range"]`` / ``o["_y2"]`` and map the right-hand series."""
    frames, computed = prep.frames, prep.computed
    scale_l, scale_r = o.get("y_scale") or "linear", o.get("y2_scale") or "linear"
    zero = render_type in ZERO_BASED
    parts = _drawn(render_type, o, frames, computed)

    def extent(names, scale):
        v = _values(frames, parts, names)
        v = np.r_[v, _tails(render_type, o, frames, names)]
        if scale in LOG:
            v = v[v > 0]
        if "fit" in frames:
            v = _fit_extent(v, _values(frames, [("fit", ("y",))], names), scale in LOG)
        return v
    pad = 0.09 if computed.get("has_size") else 0.05
    lrange = axis_range(extent(left, scale_l), scale_l, o.get("y_min"), o.get("y_max"), zero, pad)
    rrange = axis_range(extent(right, scale_r), scale_r, o.get("y2_min"), o.get("y2_max"), zero, pad)
    locked_l = o.get("y_min") is not None or o.get("y_max") is not None
    locked_r = o.get("y2_min") is not None or o.get("y2_max") is not None
    if zero and scale_l == "linear" and scale_r == "linear":
        lrange, rrange = _align_zero(lrange, rrange, locked_l, locked_r)

    fl, fr = scale_fwd(scale_l), scale_fwd(scale_r)
    spec = {"scale": scale_r, "left_scale": scale_l, "min": rrange[0], "max": rrange[1],
            "map": [float(fr(rrange[0])), float(fr(rrange[1])), float(fl(lrange[0])), float(fl(lrange[1]))]}
    sec = Secondary(spec)
    size = (o.get("_fonts") or {}).get("tick") or 10.0
    n = int(min(max(round(float(o.get("height") or 4.0) * 72 / (size * 3.6)), 3), 8))
    vals, labels = ticks(scale_r, *rrange, n)
    spec["at"] = [float(v) for v in sec.to_left(vals)]
    spec["labels"] = labels

    bars = {}
    if zero:
        base_l = lrange[0] if scale_l in LOG else 0.0
        base_r = lrange[0] if scale_r in LOG else float(sec.to_left(0.0))
        if not math.isfinite(base_r):
            base_r = lrange[0]
        bars = {**{n_: base_l for n_ in left}, **{n_: base_r for n_ in right}}
    spec["bars"] = bars

    dropped = 0
    for frame, cols in _value_columns(render_type).items():
        df = frames.get(frame)
        if df is None or not len(df) or "group" not in df.columns:
            continue
        mask = df["group"].astype(str).isin(right).to_numpy()
        if not mask.any():
            continue
        df = df.copy()
        keep = np.ones(len(df), dtype=bool)
        for c in cols:
            if c not in df.columns:
                continue
            values = df[c].to_numpy(dtype=float).copy()
            mapped = sec.to_left(values[mask])
            if c in ("value", "y", "center"):
                lost = np.isfinite(values[mask]) & ~np.isfinite(mapped)
                keep[np.nonzero(mask)[0][lost]] = False
                if frame == "main":
                    dropped += int(lost.sum())
                if frame == "excluded":              # hover texts show the original value
                    df["real"] = df[c].astype(float)
            values[mask] = mapped
            df[c] = values
        frames[frame] = df[keep].reset_index(drop=True)
    if dropped:
        prep.warnings.append(f"{dropped} value(s) ≤ 0 on the right axis cannot be shown on a log axis.")
    o["_y_range"] = [lrange[0], lrange[1]]
    o["_y2"] = spec


# ------------------------------------------------------------------------ apply
def _drop(prep, hidden: set) -> None:
    """Remove the hidden series from everything that is drawn."""
    def keep_levels(df: pd.DataFrame, col: str) -> pd.DataFrame:
        if col not in df.columns:
            return df
        levels = None
        if isinstance(df[col].dtype, pd.CategoricalDtype):
            levels = [c for c in df[col].cat.categories if str(c) not in hidden]
        df = df[~df[col].astype(str).isin(hidden) | df[col].isna()].reset_index(drop=True)
        if levels is not None:
            df[col] = pd.Categorical(df[col], categories=levels)
        return df
    c = prep.computed
    cols = ["group", "name"]
    if c.get("has_group") is False:                  # a count chart of one column: its categories are the series
        cols.append("x")
        c["x_levels"] = [x for x in c.get("x_levels", []) if str(x) not in hidden]
    for name, df in list(prep.frames.items()):
        for col in cols:
            df = keep_levels(df, col)
        prep.frames[name] = df
    for key in ("groups", "series"):
        if key in c:
            c[key] = [g for g in c[key] if str(g) not in hidden]
    for key, field in (("fits", "group"), ("medians", "group"), ("summary", "group"), ("curves", "name")):
        if isinstance(c.get(key), list):
            c[key] = [r for r in c[key] if str(r.get(field)) not in hidden]
    if c.get("brackets"):
        c["brackets"] = [b for b in c["brackets"]
                         if str(b.get("g1")) not in hidden and str(b.get("g2")) not in hidden]


def _hatch_color(color: str, ink: str, is_open: bool) -> str:
    if is_open:
        return color
    return lighten(color, 0.65) if luminance(color) < 0.3 else darken(color, 0.55)


def _engine_style(render_type: str, can: tuple, o: dict, s: dict, index: int, color: str) -> dict:
    """The part of one series' style that the engines draw, resolved."""
    s = {k: v for k, v in s.items() if k in can}
    out: dict = {}
    body = render_type in BODY_TYPES
    ink = (o.get("_theme") or {}).get("text") or "#111111"
    if "size" in s:
        out["size"] = s["size"]
    if "shape" in s:
        out["shape"] = s["shape"]
    if body:
        if "line_style" in s:
            out["outline_style"] = s["line_style"]
        if "line_width" in s:
            out["outline_width"] = s["line_width"]
        is_open = s.get("fill") == "open"
        if is_open:
            out["open"] = True
        if is_open or "line_style" in s or "line_width" in s:
            out["edge"] = ink if o.get("outline") == "black" else color
        if s.get("pattern", "none") != "none":
            out["pattern"] = s["pattern"]
            out["hatch"] = _hatch_color(color, ink, is_open)
    else:
        for key in ("line_style", "line_width"):
            if key in s:
                out[key] = s[key]
        if "fill" in s:
            base = out.get("shape") or o.get("point_shape") or "circle"
            if base == "auto":
                base = SHAPE_CYCLE[index % len(SHAPE_CYCLE)]
            base = base.replace("_open", "")
            if s["fill"] == "solid":
                out["shape"] = base
            elif base + "_open" in SHAPES:
                out["shape"] = base + "_open"
            else:
                out["shape"] = "diamond_open"
    return out


def apply(render_type: str, o: dict, prep, faceted: bool) -> tuple[list[dict], list[str]]:
    """Apply ``o["series_styles"]`` to a prepared graph. Returns
    ``meta["series"]`` and ``meta["series_features"]``."""
    styles = o.get("series_styles") or {}
    names = [str(n) for n in o.get("_color_names", [])]
    can = features(render_type)
    if prep.computed.get("has_size"):                # bubbles: the data set the size, and all are filled circles
        can = tuple(k for k in can if k not in ("shape", "size", "fill"))
    hidden = {n for n in names if styles.get(n, {}).get("hidden")} if "hidden" in can else set()
    if hidden and len(hidden) == len(set(names)):
        raise AnalysisError("Every series of this graph is hidden. Show at least one of them.")

    wanted = [n for n in names if n not in hidden and styles.get(n, {}).get("axis") == "right"]
    right: set = set()
    if wanted:
        why = blocked(render_type, o, faceted)
        left = {n for n in names if n not in hidden and n not in wanted}
        if why:
            prep.warnings.append(f"The right Y axis is not used because {why}: "
                                 f"{', '.join(wanted)} drawn on the left axis.")
        elif not left:
            prep.warnings.append("Every series is assigned to the right Y axis, which leaves nothing for the left "
                                 "one: they are drawn on the left.")
        else:
            right = set(wanted)
    meta = [{"name": n, "color": c, "axis": "right" if n in right else "left",
             **({"hidden": True} if n in hidden else {})}
            for n, c in zip(names, o.get("_color_values", []))]

    engine = {}
    for i, (n, color) in enumerate(zip(names, o.get("_color_values", []))):
        if n in styles and n not in hidden:
            s = _engine_style(render_type, can, o, styles[n], i, color)
            if s:
                engine[n] = s

    if right:
        brackets = prep.computed.get("brackets") or []
        same = [b for b in brackets if (str(b.get("g1")) in right) == (str(b.get("g2")) in right)]
        if len(same) < len(brackets):
            prep.warnings.append("Comparisons between a series on the left axis and one on the right are not drawn: "
                                 "the two are read on different scales.")
            prep.computed["brackets"] = same
    if hidden:
        _drop(prep, hidden)
        prep.computed["series_index"] = {n: i for i, n in enumerate(names)}
        o["_color_names"], o["_color_values"] = (list(v) for v in zip(*[
            (n, c) for n, c in zip(o["_color_names"], o["_color_values"]) if str(n) not in hidden]))
    if right:
        left = {n for n in names if n not in hidden and n not in right}
        order = [n for n in names if n in right]
        _right_axis(render_type, o, prep, right, left)
        labels = o["_labels"]
        if not labels["y"] and not o.get("y_label") and len(left) == 1:
            labels["y"] = next(iter(left))
        title = o.get("y2_label")
        o["_y2"]["title"] = title.strip() if title else ", ".join(order)
        o["_y2"]["names"] = order
    if engine:
        o["_series"] = engine
    return meta, list(can) if names else []
