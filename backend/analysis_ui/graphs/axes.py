"""Broken (split) axes and zoomed insets, resolved once for all engines.

Everything that needs a decision — where the axis is cut, how much of its
length each segment gets, where the ticks go, which data region an inset
magnifies — is computed here from the prepared frames and stored in the
options as ``_y_break`` / ``_x_break`` / ``_inset``. The three drawing engines
only apply these numbers, so they agree with each other.

Broken axis
-----------
A broken axis is drawn as ONE axis with a piecewise-linear scale
(:class:`BreakScale`): the lower segment ``[lo, from]`` takes ``share`` of the
axis length, a small gap of ``gap`` (fraction of the axis) stands for the
omitted range ``(from, to)``, the upper segment ``[to, hi]`` takes the rest.
Because it is a scale, every element lands in the right segment by itself:
bars that cross the break run through both segments, lines are interrupted at
both edges, and whatever lies inside the omitted range is hidden by the gap
band the engines draw over it.

``options["_y_break"]`` (same for ``_x_break``)::

    {"lo", "from", "to", "hi"   limits of the two segments in data units (the engines may
                                extend the outer ends a little, e.g. for significance brackets),
     "share"                    lower segment's part of the drawn axis (gap excluded), 0–1,
     "gap"                      width of the gap as a fraction of the axis,
     "ticks": [...]             tick positions for both segments (also beyond lo/hi so that
                                an extended axis keeps its ticks),
     "style"                    "slashes" | "gap",
     "auto": bool               the omitted range was chosen from the data,
     "hidden": int}             plotted values inside the omitted range

Inset
-----
``options["_inset"]``::

    {"x": [x0, x1], "y": [y0, y1]   data region to magnify,
     "position"                     "top_right" | "top_left" | "bottom_right" | "bottom_left",
     "size"                         fraction of the panel width and height,
     "box": [x0, y0, x1, y1]        where the inset's axes sit, as fractions of the main panel
                                    (origin bottom-left; its tick labels hang outside, left and below),
     "outline": bool                mark the region on the main graph (+ connector lines),
     "x_ticks": [...], "y_ticks": [...],
     "n_points": int}               points of ``frames["main"]`` inside the region
"""
from __future__ import annotations

import math

import numpy as np

GAP = 0.035                      # width of the break gap as a fraction of the axis length
BREAK_STYLES = [("slashes", "Diagonal slashes"), ("gap", "Gap only")]
INSET_POSITIONS = [("top_right", "Top right"), ("top_left", "Top left"),
                   ("bottom_right", "Bottom right"), ("bottom_left", "Bottom left")]

# which frames carry values on the Y axis, per render type:
#   (frame, columns, option that must be on (None = always), value the option must not have)
_BAR = [("summary", ("center", "lo", "hi"), None), ("main", ("value",), "show_points")]
_POINTS = [("main", ("value",), None), ("summary", ("center", "lo", "hi"), "show_summary")]
_DIST = [("main", ("value",), None)]
Y_SOURCES = {
    "column_bar": _BAR, "grouped_bar": _BAR,
    "column_scatter": _POINTS, "grouped_points": _POINTS, "before_after": _POINTS,
    "box": _DIST, "violin": _DIST, "raincloud": _DIST, "grouped_box": _DIST, "grouped_violin": _DIST,
    "interaction_line": _BAR,
    "superplot": [("main", ("value",), "show_points"), ("means", ("value",), None),
                  ("summary", ("center", "lo", "hi"), "show_summary")],
}
ZERO_BASED = {"column_bar", "grouped_bar"}


class BreakScale:
    """Piecewise-linear axis scale with an omitted range.

    ``fwd`` maps data values to axis positions (0 at ``lo``, 1 at ``hi``; values
    beyond continue linearly), ``inv`` maps back. The scale is strictly
    increasing, so it can be used like ``log`` or ``sqrt`` by every engine.
    """
    name = "break"

    def __init__(self, spec: dict):
        self.spec = spec
        self.lo, self.a, self.b, self.hi = (float(spec[k]) for k in ("lo", "from", "to", "hi"))
        self.gap = float(spec.get("gap", GAP))
        self.t_a = float(spec["share"]) * (1.0 - self.gap)
        self.t_b = self.t_a + self.gap
        self.ticks = [float(t) for t in spec.get("ticks") or []]
        self.style = spec.get("style") or "slashes"

    def fwd(self, v):
        v = np.asarray(v, dtype=float)
        low = (v - self.lo) / (self.a - self.lo) * self.t_a
        mid = self.t_a + (v - self.a) / (self.b - self.a) * self.gap
        up = self.t_b + (v - self.b) / (self.hi - self.b) * (1.0 - self.t_b)
        return np.where(v <= self.a, low, np.where(v >= self.b, up, mid))

    def inv(self, t):
        t = np.asarray(t, dtype=float)
        low = self.lo + t / self.t_a * (self.a - self.lo)
        mid = self.a + (t - self.t_a) / self.gap * (self.b - self.a)
        up = self.b + (t - self.t_b) / (1.0 - self.t_b) * (self.hi - self.b)
        return np.where(t <= self.t_a, low, np.where(t >= self.t_b, up, mid))

    def __repr__(self):
        return f"BreakScale({self.lo:g}–{self.a:g} | {self.b:g}–{self.hi:g})"


def break_scale(o: dict, prefix: str | None) -> BreakScale | None:
    """The broken-axis scale of the ``x`` / ``y`` option axis, if any."""
    spec = o.get(f"_{prefix}_break") if prefix else None
    return BreakScale(spec) if spec else None


def split_polyline(x, y, bx: BreakScale | None = None, by: BreakScale | None = None,
                   fx=None, ix=None, fy=None, iy=None) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Add a vertex wherever a poly-line crosses an edge of a break.

    The engines transform vertices and join them with straight lines, which is
    only right inside one segment of a broken axis. With a vertex on each edge
    of the omitted range, the visible parts of a line that crosses the break
    keep their true direction and the line ends exactly at both edges.

    ``bx`` / ``by`` are the broken scales (None = that axis is not broken);
    ``fx, ix`` / ``fy, iy`` are the forward / inverse transforms of an
    unbroken, non-linear axis (log, sqrt), so that the new vertices lie on the
    line as it is drawn. NaN separates sub-lines. Returns ``(x, y, source)``
    where ``source`` is the index of each vertex in the input, −1 for the
    added ones.
    """
    x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
    n = len(x)
    src = np.arange(n)
    if n < 2 or (bx is None and by is None):
        return x, y, src
    with np.errstate(all="ignore"):
        u = x if (bx is not None or fx is None) else np.asarray(fx(x), dtype=float)
        v = y if (by is not None or fy is None) else np.asarray(fy(y), dtype=float)
    edges = [(u, e) for e in ((bx.a, bx.b) if bx is not None else ())] + \
            [(v, e) for e in ((by.a, by.b) if by is not None else ())]
    ok = np.isfinite(u[:-1]) & np.isfinite(v[:-1]) & np.isfinite(u[1:]) & np.isfinite(v[1:])
    crossing = np.zeros(n - 1, dtype=bool)
    for c, e in edges:
        crossing |= (c[:-1] - e) * (c[1:] - e) < 0
    crossing &= ok
    if not crossing.any():
        return x, y, src
    ou, ov, os_ = [], [], []
    for i in range(n):
        ou.append(u[i]); ov.append(v[i]); os_.append(i)
        if i < n - 1 and crossing[i]:
            cuts = sorted({(e - c[i]) / (c[i + 1] - c[i]) for c, e in edges if (c[i] - e) * (c[i + 1] - e) < 0})
            for s in cuts:
                ou.append(u[i] + s * (u[i + 1] - u[i])); ov.append(v[i] + s * (v[i + 1] - v[i])); os_.append(-1)
    ou, ov, os_ = np.array(ou), np.array(ov), np.array(os_)
    added = os_ < 0
    xo, yo = x[np.where(added, 0, os_)].astype(float), y[np.where(added, 0, os_)].astype(float)
    xo[added] = ou[added] if (bx is not None or ix is None) else np.asarray(ix(ou[added]), dtype=float)
    yo[added] = ov[added] if (by is not None or iy is None) else np.asarray(iy(ov[added]), dtype=float)
    return xo, yo, os_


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


def _finer(step: float) -> float:
    """The next smaller 1–2–5 step."""
    e = math.floor(math.log10(step) + 1e-9)
    m = round(step / 10 ** e)
    return float({5: 2, 2: 1}.get(m, 0.5) * 10 ** e)


def ticks_between(lo: float, hi: float, step: float) -> list[float]:
    k0, k1 = math.ceil(lo / step - 1e-9), math.floor(hi / step + 1e-9)
    if k1 - k0 > 400 or k1 < k0:
        return []
    return [round(k * step, 12) + 0.0 for k in range(k0, k1 + 1)]


def _fmt(v: float) -> str:
    return format(float(v), ".6g").replace("-", "−")


def _round_in(v: float, step: float, up: bool) -> float:
    return round((math.ceil(v / step - 1e-9) if up else math.floor(v / step + 1e-9)) * step, 12)


# ---------------------------------------------------------------- the break
def _num(o: dict, name: str) -> float | None:
    v = o.get(name)
    try:
        v = None if v is None or v == "" else float(v)
    except (TypeError, ValueError):
        return None
    return v if v is not None and math.isfinite(v) else None


def _column(frames: dict, frame: str, cols) -> np.ndarray:
    df = frames.get(frame)
    if df is None or not len(df):
        return np.array([])
    parts = [df[c].to_numpy(dtype=float) for c in cols if c in df.columns]
    v = np.concatenate(parts) if parts else np.array([])
    return v[np.isfinite(v)]


def axis_values(render_type: str, o: dict, frames: dict, computed: dict, axis: str) -> np.ndarray:
    """The finite values a graph draws along its ``x`` / ``y`` option axis
    (points, summary centres and error-bar ends, excluded-value markers)."""
    parts = []
    if render_type == "xy":
        mode = computed.get("mode", "points")
        has_summary = mode in ("summary", "both") and "summary" in frames
        if axis == "x":
            parts.append(_column(frames, "main", ("x",)))
        else:
            if mode in ("points", "both") or not has_summary:
                parts.append(_column(frames, "main", ("y",)))
            if has_summary:
                parts.append(_column(frames, "summary", ("center", "lo", "hi")))
        parts.append(_column(frames, "excluded", (axis,)))
    elif axis == "y":
        for frame, cols, flag in Y_SOURCES.get(render_type, _DIST):
            if flag is None or o.get(flag, True) is not False:
                parts.append(_column(frames, frame, cols))
        parts.append(_column(frames, "excluded", ("value",)))
        if render_type in ZERO_BASED:
            parts.append(np.array([0.0]))
    return np.concatenate(parts) if parts else np.array([])


def find_break(values: np.ndarray, lo: float, hi: float, start: float | None = None,
               end: float | None = None) -> tuple[float, float] | None:
    """Choose the omitted range: the widest empty stretch of the axis, with a
    little room left around the data on both sides and rounded to tidy numbers.
    ``start`` / ``end`` fix one edge. ``None`` when the data leave no clear gap
    (the widest empty stretch is less than 30 % of the axis)."""
    v = np.unique(np.concatenate([values[(values >= lo) & (values <= hi)], [lo, hi]]))
    if start is not None:
        above = v[v > start]
        if not len(above):
            return None
        below, top = max(float(v[v <= start].max()) if (v <= start).any() else lo, lo), float(above.min())
    elif end is not None:
        under = v[v < end]
        if not len(under):
            return None
        below, top = float(under.max()), float(v[v >= end].min()) if (v >= end).any() else hi
    else:
        if len(v) < 2:
            return None
        i = int(np.argmax(np.diff(v)))
        below, top = float(v[i]), float(v[i + 1])
        if top - below < 0.3 * (hi - lo):
            return None
    width = top - below
    if not width > 0:
        return None
    a = start if start is not None else below + min(0.08 * max(below - lo, 0.0) + 0.04 * width, 0.25 * width)
    b = end if end is not None else top - min(0.08 * max(hi - top, 0.0) + 0.04 * width, 0.25 * width)
    step = nice_step(width, 8)
    if start is None:
        r = _round_in(a, step, up=True)
        a = r if below < r < top - 0.5 * width else a
    if end is None:
        r = _round_in(b, step, up=False)
        b = r if max(a, below + 0.5 * width) < r < top else b
    return (float(a), float(b)) if b > a else None


def break_ticks(lo: float, a: float, b: float, hi: float, share: float, user_step: float | None,
                gap: float = GAP, horizontal: bool = False) -> list[float]:
    """Tick positions of both segments. Each segment gets its own 1–2–5 step
    sized for its share of the axis and shows at least two ticks; the list
    continues beyond ``lo`` / ``hi`` so that an axis the engine extends
    (brackets) keeps its ticks. ``horizontal``: the labels run along the axis
    and need more room, so there are fewer of them."""
    sc = BreakScale({"lo": lo, "from": a, "to": b, "hi": hi, "share": share, "gap": gap})
    fixed = float(user_step) if user_step and user_step > 0 else None

    def step_for(v0, v1, part):
        if fixed and (v1 - v0) / fixed <= 25:
            return fixed, True
        return nice_step(v1 - v0, int(min(max(round((4.5 if horizontal else 7) * part), 2), 6))), False

    step, final = step_for(lo, a, share)
    for _ in range(6):
        lower = [t for t in ticks_between(lo - 0.5 * (a - lo), a, step) if t <= a + 1e-12 * max(abs(a), 1.0)]
        if final or len([t for t in lower if t >= lo - 1e-12 * max(abs(lo), 1.0)]) >= 2:
            break
        step = _finer(step)
    step, final = step_for(b, hi, 1.0 - share)
    for _ in range(6):
        upper = [t for t in ticks_between(b, hi + 2.0 * (hi - b), step) if t >= b - 1e-12 * max(abs(b), 1.0)]
        if lower and upper and float(sc.fwd(upper[0]) - sc.fwd(lower[-1])) < 0.07:  # labels would collide across the gap
            upper = upper[1:]
        if final or len([t for t in upper if t <= hi + 1e-12 * max(abs(hi), 1.0)]) >= 2:
            break
        step = _finer(step)
    return lower + upper


def resolve_break(o: dict, axis: str, values: np.ndarray, warnings: list[str], zero: bool = False) -> dict | None:
    """Work out the broken axis for the ``x`` / ``y`` option axis, or explain
    (in ``warnings``) why it cannot be drawn."""
    if not o.get(f"{axis}_break"):
        return None
    name = axis.upper()
    if (o.get(f"{axis}_scale") or "linear") != "linear":
        warnings.append(f"The {name} axis break is only available on a linear axis; it was not drawn. "
                        "(A log scale often makes a break unnecessary.)")
        return None
    values = np.asarray(values, dtype=float)
    values = values[np.isfinite(values)]
    if len(values) < 2:
        warnings.append(f"There are not enough values to break the {name} axis.")
        return None
    umin, umax = _num(o, f"{axis}_min"), _num(o, f"{axis}_max")
    lo = umin if umin is not None else float(values.min())
    hi = umax if umax is not None else float(values.max())
    if zero and umin is None and lo > 0:
        lo = 0.0
    if not hi > lo:
        warnings.append(f"The {name} axis has no range to break.")
        return None
    start, end = _num(o, f"{axis}_break_from"), _num(o, f"{axis}_break_to")
    auto = start is None or end is None
    if start is not None and end is not None:
        if not end > start:
            warnings.append(f"The {name} axis break must end above where it starts "
                            f"({_fmt(start)} is not below {_fmt(end)}); it was not drawn.")
            return None
        a, b = start, end
    else:
        found = find_break(values, lo, hi, start, end)
        if found is None:
            warnings.append(f"The data leave no clear gap on the {name} axis to break across; "
                            "type the range to leave out (“Break from” and “to”).")
            return None
        a, b = found
    if not (lo < a and b < hi):
        warnings.append(f"The {name} axis break ({_fmt(a)} to {_fmt(b)}) must lie inside the plotted range "
                        f"({_fmt(lo)} to {_fmt(hi)}); it was not drawn.")
        return None
    share = _num(o, f"{axis}_break_ratio")
    if share is None:                                # as much room as the lower segment has values, within reason
        inside = values[(values <= a) | (values >= b)]
        frac = float((inside <= a).mean()) if len(inside) else 0.5
        share = round(min(max(frac, 0.3), 0.7), 2)
    share = float(min(max(share, 0.1), 0.9))
    if end is None:
        # do not magnify the upper segment more than the lower one: start it early enough that a unit of
        # the data is not longer above the break than below it (as far as the empty stretch allows)
        even = hi - (a - lo) * (1.0 - share) / share
        if even < b:
            b2 = max(even, a + 0.5 * (b - a))
            r = _round_in(b2, nice_step(b - a, 8), up=False)
            b = r if a < r <= b2 else b2
    hidden = int(((values > a) & (values < b)).sum())
    spec = {"lo": float(lo), "from": float(a), "to": float(b), "hi": float(hi), "share": share, "gap": GAP,
            "ticks": break_ticks(lo, a, b, hi, share, _num(o, f"{axis}_tick_step"),
                                 horizontal=(axis == "x") != bool(o.get("flip"))),
            "style": o.get(f"{axis}_break_style") if o.get(f"{axis}_break_style") in ("slashes", "gap") else "slashes",
            "auto": bool(auto), "hidden": hidden}
    warnings.append(f"The {name} axis is broken: {_fmt(a)} to {_fmt(b)} is left out, so distances across the break "
                    "are not to scale.")
    if hidden:
        warnings.append(f"{hidden} plotted value{'' if hidden == 1 else 's'} lie{'s' if hidden == 1 else ''} inside the "
                        f"omitted part of the {name} axis and {'is' if hidden == 1 else 'are'} not shown.")
    return spec


# ----------------------------------------------------------------- the inset
def _scale_ticks(lo: float, hi: float, scale: str, n: int = 3) -> list[float]:
    if scale in ("log10", "log2") and lo > 0:
        base = 10.0 if scale == "log10" else 2.0
        e0, e1 = math.ceil(math.log(lo, base) - 1e-9), math.floor(math.log(hi, base) + 1e-9)
        if e1 - e0 >= 1:
            every = max(1, math.ceil((e1 - e0 + 1) / (n + 1)))
            return [float(base ** e) for e in range(e0, e1 + 1, every)]
        if base == 10.0:
            e = math.floor(math.log10(lo))
            cand = [m * 10.0 ** k for k in (e, e + 1) for m in (1, 2, 5)]
            cand = [c for c in cand if lo * (1 - 1e-9) <= c <= hi * (1 + 1e-9)]
            if len(cand) >= 2:
                return cand
    return [t for t in ticks_between(lo, hi, nice_step(hi - lo, n)) if scale != "sqrt" or t >= 0]


def resolve_inset(o: dict, frames: dict, computed: dict, warnings: list[str]) -> dict | None:
    """The zoomed inset of an XY graph. One pair of limits is enough: the other
    axis then spans the points (and fitted curves) that fall inside it."""
    if not o.get("inset"):
        return None
    main = frames.get("main")
    if main is None or not len(main):
        return None
    lim = {k: _num(o, f"inset_{k}") for k in ("x_from", "x_to", "y_from", "y_to")}
    x_given = lim["x_from"] is not None and lim["x_to"] is not None
    y_given = lim["y_from"] is not None and lim["y_to"] is not None
    if not x_given and not y_given:
        warnings.append("Inset: type the X range (or the Y range) of the region to magnify.")
        return None
    log = {a: (o.get(f"{a}_scale") or "linear") in ("log10", "log2") for a in ("x", "y")}
    for a, given in (("x", x_given), ("y", y_given)):
        if given:
            v0, v1 = lim[f"{a}_from"], lim[f"{a}_to"]
            if v0 > v1:
                lim[f"{a}_from"], lim[f"{a}_to"] = v0, v1 = v1, v0
            if v0 == v1 or (log[a] and v0 <= 0):
                warnings.append(f"Inset: the {a.upper()} range {_fmt(v0)} to {_fmt(v1)} cannot be shown"
                                + (" on a log axis." if log[a] and v0 <= 0 else "."))
                return None
    px, py = main["x"].to_numpy(dtype=float), main["y"].to_numpy(dtype=float)
    cx, cy = [px], [py]                              # what the free axis has to span
    summ, fit, excl = frames.get("summary"), frames.get("fit"), frames.get("excluded")
    if summ is not None and len(summ) and computed.get("mode") in ("summary", "both"):
        sx = summ["x"].to_numpy(dtype=float)
        for c in ("center", "lo", "hi"):
            cx.append(sx); cy.append(summ[c].to_numpy(dtype=float))
    if fit is not None and len(fit):
        cx.append(fit["x"].to_numpy(dtype=float)); cy.append(fit["y"].to_numpy(dtype=float))
    if excl is not None and len(excl):
        cx.append(excl["x"].to_numpy(dtype=float)); cy.append(excl["y"].to_numpy(dtype=float))
    cx, cy = np.concatenate(cx), np.concatenate(cy)

    def free_range(given_lo, given_hi, along, across, is_log):
        m = np.isfinite(along) & np.isfinite(across) & (along >= given_lo) & (along <= given_hi)
        v = across[m]
        if is_log:
            v = v[v > 0]
        if not len(v):
            return None
        v0, v1 = float(v.min()), float(v.max())
        if is_log:
            f = (v1 / v0) ** 0.08 if v1 > v0 else 1.5
            return v0 / f, v1 * f
        pad = 0.08 * (v1 - v0) if v1 > v0 else (abs(v0) * 0.1 or 0.5)
        return v0 - pad, v1 + pad

    if x_given and not y_given:
        r = free_range(lim["x_from"], lim["x_to"], cx, cy, log["y"])
        if r is None:
            warnings.append("Inset: there are no points in the chosen X range.")
            return None
        lim["y_from"], lim["y_to"] = r
    elif y_given and not x_given:
        r = free_range(lim["y_from"], lim["y_to"], cy, cx, log["x"])
        if r is None:
            warnings.append("Inset: there are no points in the chosen Y range.")
            return None
        lim["x_from"], lim["x_to"] = r
    x0, x1, y0, y1 = lim["x_from"], lim["x_to"], lim["y_from"], lim["y_to"]
    inside = np.isfinite(px) & np.isfinite(py) & (px >= x0) & (px <= x1) & (py >= y0) & (py <= y1)
    if not inside.any():
        warnings.append("Inset: no point lies inside the magnified region.")
    pos = o.get("inset_position")
    size = _num(o, "inset_size")
    spec = {"x": [float(x0), float(x1)], "y": [float(y0), float(y1)],
            "position": pos if pos in dict(INSET_POSITIONS) else "top_right",
            "size": float(min(max(size if size is not None else 0.4, 0.15), 0.7))}
    return {**spec, "box": [round(v, 6) for v in inset_box(spec)],
            "outline": o.get("inset_outline", True) is not False,
            "x_ticks": _scale_ticks(x0, x1, o.get("x_scale") or "linear"),
            "y_ticks": _scale_ticks(y0, y1, o.get("y_scale") or "linear"),
            "n_points": int(inside.sum())}


def inset_box(spec: dict, margin: float = 0.04, flip_y: bool = False) -> tuple[float, float, float, float]:
    """Where the inset sits in the main panel: ``(x0, y0, x1, y1)`` as panel
    fractions (origin bottom-left). The margin leaves room for its tick labels
    on the side that faces the panel edge."""
    s = float(spec.get("size", 0.4))
    pos = spec.get("position", "top_right")
    left = pos.endswith("left")
    top = pos.startswith("top")
    x0 = (margin + 0.09) if left else 1.0 - margin - s
    y0 = 1.0 - margin - s if top else margin + 0.09
    return x0, y0, x0 + s, y0 + s


def connectors(rect: tuple[float, float, float, float], box: tuple[float, float, float, float]) -> list[tuple]:
    """The two lines that join the marked region ``rect`` to the inset ``box``
    (both ``(x0, y0, x1, y1)`` in the same coordinates): corner pairs chosen so
    that the lines do not cross either rectangle (the rule matplotlib's
    ``indicate_inset_zoom`` uses). Returns ``[((x, y), (x, y)), ...]``."""
    x0, x1 = rect[0] < box[0], rect[2] < box[2]
    y0, y1 = rect[1] < box[1], rect[3] < box[3]
    pairs = []
    if x0 ^ y0:
        pairs.append(((rect[0], rect[1]), (box[0], box[1])))       # lower left
    if x0 == y1:
        pairs.append(((rect[0], rect[3]), (box[0], box[3])))       # upper left
    if x1 == y0:
        pairs.append(((rect[2], rect[1]), (box[2], box[1])))       # lower right
    if x1 ^ y1:
        pairs.append(((rect[2], rect[3]), (box[2], box[3])))       # upper right
    return pairs


# ------------------------------------------------------------------- entry
def resolve(render_type: str, o: dict, frames: dict, computed: dict, warnings: list[str]) -> None:
    """Add ``_y_break`` / ``_x_break`` / ``_inset`` to the resolved options
    (only the keys that apply; nothing is added while the options are off)."""
    faceted = bool(computed.get("facets"))
    for axis in ("y", "x"):
        if not o.get(f"{axis}_break"):
            continue
        if faceted:
            warnings.append(f"The {axis.upper()} axis break is not available when the graph is split into panels; "
                            "it was not drawn.")
            continue
        if axis == "y" and render_type == "grouped_bar" and o.get("position") == "stack":
            warnings.append("The Y axis break is not available for stacked bars; it was not drawn.")
            continue
        spec = resolve_break(o, axis, axis_values(render_type, o, frames, computed, axis), warnings,
                             zero=axis == "y" and render_type in ZERO_BASED)
        if spec:
            o[f"_{axis}_break"] = spec
    if o.get("inset"):
        if faceted:
            warnings.append("The inset is not available when the graph is split into panels; it was not drawn.")
        elif o.get("_x_break") or o.get("_y_break"):
            warnings.append("The inset is not drawn together with a broken axis.")
        else:
            spec = resolve_inset(o, frames, computed, warnings)
            if spec:
                o["_inset"] = spec
