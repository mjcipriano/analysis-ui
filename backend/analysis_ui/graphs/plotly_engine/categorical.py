"""Column and grouped graphs: one numeric axis, one categorical axis.

Same *cell* model as the matplotlib engine: a cell is one group of values at
one position on the categorical axis (which is numeric underneath, so dodging,
jitter, brackets and error bars are placed exactly). Every trace carries the
colour key of its cell as ``legendgroup`` — clicking a legend entry hides the
bars, points, error bars and outlines of that group together.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from ..mpl.categorical import box_stats
from .base import (CENTER_NAMES, ERROR_NAMES, LINE_STYLES, PT, Plot, Z_FILL, Z_LINE, Z_POINT, Z_SUMMARY, beeswarm,
                   esc, fmt, hatch, kde_curve, mix, point_style, rgba)

UP_COLOR, DOWN_COLOR = "#D7402B", "#2C6FBB"


@dataclass
class Cell:
    pos: float                    # centre on the categorical axis
    slot: float                   # width available to this cell
    key: str                      # colour key
    color: str
    values: np.ndarray
    center: float = np.nan
    lo: float = np.nan
    hi: float = np.nan
    x: str = ""                   # category label (grouped graphs)
    index: int = 0
    n: int = 0
    title: str = ""               # hover heading
    labels: np.ndarray | None = None      # per-value label (subject) for hover texts
    top: float = field(default=-np.inf)   # highest drawn value (for brackets)

    def raise_top(self, *vals):
        for v in vals:
            if v is not None and np.isfinite(v):
                self.top = max(self.top, float(v))


# ------------------------------------------------------------------- cells
def _num(v) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return np.nan


def _n(r, v) -> int:
    try:
        return int(getattr(r, "n"))
    except (TypeError, ValueError, AttributeError):
        return int(len(v))


def column_cells(p: Plot) -> tuple[list[Cell], list[str]]:
    main, summ = p.frames["main"], p.frames.get("summary")
    groups = [str(g) for g in (p.computed.get("groups") or main["group"].astype(str).unique())]
    vals = main["value"].to_numpy(dtype=float)
    grp = main["group"].astype(str).to_numpy()
    subj = main["subject"].astype(str).to_numpy() if "subject" in main.columns else None
    rows = {str(r.group): r for r in summ.itertuples()} if summ is not None else {}
    cells = []
    for i, g in enumerate(groups):
        m = (grp == g) & np.isfinite(vals)
        r = rows.get(g)
        cells.append(Cell(pos=float(i), slot=1.0, key=g, color=p.color(g), values=vals[m], index=i,
                          center=_num(getattr(r, "center", np.nan)), lo=_num(getattr(r, "lo", np.nan)),
                          hi=_num(getattr(r, "hi", np.nan)), x=g, n=_n(r, vals[m]), title=f"<b>{esc(g)}</b>",
                          labels=subj[m] if subj is not None else None))
    return cells, groups


def grouped_cells(p: Plot, dodge: float, stacked: bool = False) -> tuple[list[Cell], list[str], list[str]]:
    main, summ = p.frames["main"], p.frames.get("summary")
    xs = [str(v) for v in p.computed.get("x_levels", [])]
    gs = [str(v) for v in p.computed.get("groups", [])]
    vals = main["value"].to_numpy(dtype=float)
    xcol, gcol = main["x"].astype(str).to_numpy(), main["group"].astype(str).to_numpy()
    rows = {(str(r.x), str(r.group)): r for r in summ.itertuples()} if summ is not None else {}
    ng = max(len(gs), 1)
    slot = dodge if stacked else dodge / ng
    cells = []
    for i, x in enumerate(xs):
        in_x = xcol == x
        for j, g in enumerate(gs):
            v = vals[in_x & (gcol == g)]
            v = v[np.isfinite(v)]
            r = rows.get((x, g))
            if not len(v) and r is None:
                continue
            pos = float(i) if stacked else i + (j - (ng - 1) / 2) * slot
            title = f"<b>{esc(g)}</b> · {esc(x)}" if ng > 1 or g != x else f"<b>{esc(x)}</b>"
            cells.append(Cell(pos=pos, slot=slot, key=g, color=p.color(g), values=v, index=len(cells), x=x,
                              center=_num(getattr(r, "center", np.nan)), lo=_num(getattr(r, "lo", np.nan)),
                              hi=_num(getattr(r, "hi", np.nan)), n=_n(r, v), title=title))
    return cells, xs, gs


# -------------------------------------------------------------- hover texts
def summary_text(p: Plot, c: Cell) -> str:
    """"Drug A / Mean: 12.3 / SEM: 10.1 – 14.5 / n = 8"."""
    center, lo, hi = (p.real(c.key, v) for v in (c.center, c.lo, c.hi))
    lines = [c.title, f"{CENTER_NAMES.get(p.computed.get('center'), 'Mean')}: {fmt(center)}"]
    err = ERROR_NAMES.get(p.computed.get("error"))
    if err and (np.isfinite(lo) or np.isfinite(hi)):
        if err in ("SD", "SEM") and np.isfinite(hi):
            lines.append(f"± {err}: {fmt(hi - center)}  ({fmt(lo)} – {fmt(hi)})")
        else:
            lines.append(f"{err}: {fmt(lo)} – {fmt(hi)}")
    lines.append(f"n = {c.n}")
    return "<br>".join(lines)


def dist_text(p: Plot, c: Cell, s: dict | None = None) -> str:
    """Five-number summary of a cell (boxes, violins)."""
    s = s or box_stats(c.values, "tukey")
    values = c.values
    if p.on_right(c.key):
        values = p.secondary.to_right(values)
        s = {k: p.real(c.key, v) if k != "out" else v for k, v in s.items()}
    return "<br>".join([c.title, f"Median: {fmt(s['med'])}", f"Quartiles: {fmt(s['q1'])} – {fmt(s['q3'])}",
                        f"Range: {fmt(values.min())} – {fmt(values.max())}",
                        f"Mean: {fmt(values.mean())}", f"n = {len(values)}"])


# ---------------------------------------------------------------- elements
def edge_color(outline: str, color: str, ink: str) -> str:
    return {"match": color, "black": ink, "white": "#FFFFFF"}.get(outline, "none")


def body_style(p: Plot, c: Cell, alpha: float, outline: str, outline_width: float) -> dict:
    """Fill, outline and hatching of the bar / box / violin of one cell."""
    s = p.sty(c.key)
    ec = edge_color(outline, c.color, p.ink)
    lw = outline_width if outline != "none" else 0.0
    if "edge" in s:                                  # unfilled, or its own outline style / width
        ec = s["edge"]
        lw = s.get("outline_width") or (lw if lw > 0 else 1.2)
    return {"alpha": 0.0 if s.get("open") else alpha, "ec": ec, "lw": lw,
            "dash": LINE_STYLES[s.get("outline_style", "solid")],
            "hatch": s.get("pattern"), "hatch_color": s.get("hatch")}


def draw_bars(p: Plot, cells: list[Cell], base, width_frac: float, alpha: float, outline: str,
              outline_width: float):
    cells = [c for c in cells if np.isfinite(c.center)]
    if not cells:
        return
    lw = outline_width if outline != "none" else 0.0
    base = np.broadcast_to(np.asarray(p.bar_bases([c.key for c in cells], base), dtype=float), (len(cells),))
    p.bars([c.pos for c in cells], [c.center for c in cells], [c.slot * width_frac for c in cells], base=base, colors=[c.color for c in cells], alpha=alpha,
           edge=[edge_color(outline, c.color, p.ink) for c in cells], lw=lw, keys=[c.key for c in cells],
           hovertext=[summary_text(p, c) for c in cells],
           styles=[body_style(p, c, alpha, outline, outline_width) for c in cells] if p.series else None)
    for c, b in zip(cells, base):
        c.raise_top(c.center, b)


def draw_errors(p: Plot, cells: list[Cell], cap_frac: float, lw: float, color=None, direction: str = "both"):
    if not cells:
        return
    widths = [p.sty(c.key).get("line_width", lw) for c in cells]
    for w in sorted(set(widths)):                    # one pass per thickness
        part = [c for c, v in zip(cells, widths) if v == w]
        p.errorbars([c.pos for c in part], [c.center for c in part], [c.lo for c in part], [c.hi for c in part],
                    cap=[cap_frac * c.slot for c in part], lw=w,
                    color=[color if color is not None else c.color for c in part], direction=direction,
                    keys=[c.key for c in part])
    for c in cells:
        c.raise_top(c.hi, c.center)


def draw_center_lines(p: Plot, cells: list[Cell], width_frac: float, lw: float, color=None, hover: bool = True):
    cells = [c for c in cells if np.isfinite(c.center)]
    if not cells:
        return
    h = np.array([c.slot * width_frac / 2 for c in cells])
    pos, cen = np.array([c.pos for c in cells]), np.array([c.center for c in cells])
    styles = [p.sty(c.key) for c in cells]
    widths = [max(s["line_width"] * 1.5, 1.2) if "line_width" in s else lw for s in styles]
    dashes = [LINE_STYLES[s.get("line_style", "solid")] for s in styles]
    for d in sorted(set(dashes), key=str):
        i = [k for k, v in enumerate(dashes) if v == d]
        p.segments((pos - h)[i], cen[i], (pos + h)[i], cen[i],
                   [color if color is not None else cells[k].color for k in i], [widths[k] for k in i],
                   z=Z_SUMMARY, keys=[cells[k].key for k in i], pattern=d)
    if hover:
        p.hover_spots(pos, cen, [summary_text(p, c) for c in cells], keys=[c.key for c in cells])
    for c in cells:
        c.raise_top(c.center)


def cell_style(p: Plot, c: Cell, on_fill: bool = False, size: float | None = None, alpha: float | None = None):
    s = p.sty(c.key)
    if "size" in s:                                  # ``size`` given: the small replicates of a means plot
        size = s["size"] if size is None else max(s["size"] * size / max(p.num("point_size", 6), 0.1), 1.0)
    return point_style(s.get("shape") or p.opt("point_shape", "circle"), c.color,
                       p.num("point_size", 5) if size is None else size,
                       p.num("point_alpha", 0.9) if alpha is None else alpha, p.opt("point_color", "group"),
                       ink=p.ink, on_fill=on_fill)


def draw_points(p: Plot, cells: list[Cell], layout: str, half: float | None = None, on_fill: bool = False,
                offset: float = 0.0, size: float | None = None, alpha: float | None = None, z=Z_POINT):
    """Individual values. ``half`` is the largest half-spread in category
    units (None: a fraction of each cell's slot); ``offset`` shifts the points
    sideways (raincloud). Beeswarms are computed in a hook, once the pixel
    size of the plot area is known."""
    cells = [c for c in cells if len(c.values)]
    if not cells:
        return
    for c in cells:
        c.raise_top(c.values.max())
        p.note(c.pos + offset, [c.values.min(), c.values.max()])
    spread = {c.index: (0.38 * c.slot if half is None else half) for c in cells}
    styles = {c.index: cell_style(p, c, on_fill, size, alpha) for c in cells}
    ylab = p.value_label()

    def emit(offsets: dict):
        by_key: dict = {}
        for c in cells:
            by_key.setdefault(c.key, []).append(c)
        for key, group in by_key.items():
            pos = np.concatenate([c.pos + offset + offsets[c.index] for c in group])
            vals = np.concatenate([c.values for c in group])
            heads = np.concatenate([[c.title + (f"<br>{esc(l)}" if c.labels is not None else "")
                                     for l in (c.labels if c.labels is not None else [""] * len(c.values))]
                                    for c in group])
            p.scatter(pos, vals, styles[group[0].index], z=z, key=key, text=heads, note=False,
                      hover=f"%{{text}}<br>{ylab}: {p.vtok}<extra></extra>")

    def jitter(c):
        return np.random.default_rng(7919 + c.index).uniform(-spread[c.index], spread[c.index], len(c.values))

    if layout == "aligned" or all(s <= 0 for s in spread.values()):
        emit({c.index: np.zeros(len(c.values)) for c in cells})
    elif layout == "jitter":
        emit({c.index: jitter(c) for c in cells})
    else:
        def run():
            pn = p.panel
            vax = pn.axis(p.vname)
            cat_px, val_px = pn.px_per_unit(p.cname), pn.px_per_unit(p.vname)
            offsets = {}
            for c in cells:
                st = styles[c.index]
                if len(c.values) > 1500:             # too many to swarm: fall back to jitter
                    offsets[c.index] = jitter(c)
                    continue
                with np.errstate(all="ignore"):
                    v_px = np.nan_to_num(vax.t(c.values)) * val_px
                d_px = (st["d"] + st["lw"] * 0.5) * PT * 1.06
                offsets[c.index] = beeswarm(v_px, d_px, spread[c.index] * cat_px) / cat_px
            emit(offsets)
        p.hooks[2].append(run)


def draw_boxes(p: Plot, cells: list[Cell], *, whiskers: str = "tukey", outliers: bool = True, mean: bool = False,
               notch: bool = False, width_frac: float = 0.6, alpha: float = 0.6, outline: str = "match",
               outline_width: float = 1.0, caps: bool = True, z=Z_FILL, styled: bool = True):
    cells = [c for c in cells if len(c.values)]
    if not cells:
        return
    lw = max(outline_width, 0.0) if outline != "none" else 0.0
    line_lw = lw if lw > 0 else 1.0
    styled = styled and bool(p.series)
    widths = []                                                              # of the whisker segments
    W = {"c0": [], "v0": [], "c1": [], "v1": [], "col": [], "key": []}       # whiskers and caps
    M = {"c0": [], "v0": [], "c1": [], "v1": [], "col": [], "key": []}       # medians
    ylab = p.value_label()
    for c in cells:
        s = box_stats(c.values, whiskers)
        w = c.slot * width_frac
        l, r = c.pos - w / 2, c.pos + w / 2
        ec = edge_color(outline, c.color, p.ink)
        bs = body_style(p, c, alpha, outline, outline_width) if styled else None
        if bs:
            ec = bs["ec"]
        line_col = c.color if ec == "none" else ec
        med_half = w / 2
        if notch and len(c.values) > 1 and s["q3"] > s["q1"]:
            ci = 1.57 * (s["q3"] - s["q1"]) / np.sqrt(len(c.values))
            nlo, nhi = max(s["med"] - ci, s["q1"]), min(s["med"] + ci, s["q3"])
            med_half = w / 4
            shape = ([l, r, r, c.pos + med_half, r, r, l, l, c.pos - med_half, l],
                     [s["q1"], s["q1"], nlo, s["med"], nhi, s["q3"], s["q3"], nhi, s["med"], nlo])
        else:
            shape = ([l, r, r, l], [s["q1"], s["q1"], s["q3"], s["q3"]])
        text = dist_text(p, c, s) + f"<br>Whiskers: {fmt(p.real(c.key, s['lo']))} – {fmt(p.real(c.key, s['hi']))}"
        if bs:
            p.poly(shape[0], shape[1], rgba(c.color, bs["alpha"]), line_color=ec, lw=bs["lw"], z=z, key=c.key,
                   hover_text=text, pattern=bs["dash"],
                   fill_pattern=hatch(bs["hatch"], bs["hatch_color"]) if bs["hatch"] else None)
        else:
            p.poly(shape[0], shape[1], rgba(c.color, alpha), line_color=ec, lw=lw, z=z, key=c.key, hover_text=text)
        cap = w * 0.22 if caps else 0.0
        for a, b in ((s["lo"], s["q1"]), (s["q3"], s["hi"])):
            W["c0"].append(c.pos); W["v0"].append(a); W["c1"].append(c.pos); W["v1"].append(b)
            W["col"].append(line_col); W["key"].append(c.key)
        if cap:
            for e in (s["lo"], s["hi"]):
                W["c0"].append(c.pos - cap); W["v0"].append(e); W["c1"].append(c.pos + cap); W["v1"].append(e)
                W["col"].append(line_col); W["key"].append(c.key)
        if bs:
            widths += [bs["lw"] if bs["lw"] > 0 else 1.0] * (4 if cap else 2)
        # the median must stand out from the fill whatever the outline is
        med_col = p.ink if outline == "black" else p.accent(c.color, 0.45 if alpha > 0.5 else 0.15)
        M["c0"].append(c.pos - med_half); M["v0"].append(s["med"]); M["c1"].append(c.pos + med_half)
        M["v1"].append(s["med"]); M["col"].append(med_col); M["key"].append(c.key)
        if outliers and len(s["out"]):
            d = max(min(p.num("point_size", 4.0), 5.0), 2.5)
            st = {"symbol": "circle-open", "d": d, "fc": "none", "ec": line_col, "lw": 0.9, "alpha": 1.0}
            p.scatter(np.full(len(s["out"]), c.pos), s["out"], st, z=z + 0.3, key=c.key,
                      hover=f"{c.title}<br>Outlier: {p.vtok}<extra></extra>")
        if mean:
            st = {"symbol": "cross-thin", "d": 7.0, "fc": p.ink, "ec": p.ink, "lw": 1.3, "alpha": 1.0}
            p.scatter([c.pos], [float(np.mean(c.values))], st, z=Z_SUMMARY, key=c.key,
                      hover=f"{c.title}<br>Mean: {p.vtok}<extra></extra>")
        c.raise_top(s["hi"], c.values.max() if outliers else s["hi"])
    p.segments(W["c0"], W["v0"], W["c1"], W["v1"], W["col"], widths if styled else line_lw, z=z + 0.1, keys=W["key"])
    p.segments(M["c0"], M["v0"], M["c1"], M["v1"], M["col"], max(line_lw * 1.6, 1.6), z=z + 0.2, keys=M["key"])


def draw_violins(p: Plot, cells: list[Cell], *, inner: str = "box", scale: str = "width", trim: bool = True,
                 bw_adjust: float = 1.0, width_frac: float = 0.8, alpha: float = 0.6, outline: str = "match",
                 outline_width: float = 1.0, side: int = 0, offset: float = 0.0, cut: float = 2.0):
    """Violins (``side`` 0) or half violins (``side`` ±1, growing towards that
    side of ``pos + offset``)."""
    cells = [c for c in cells if len(c.values)]
    if not cells:
        return
    lw = max(outline_width, 0.0) if outline != "none" else 0.0
    curves = {c.index: kde_curve(c.values, bw_adjust, trim, cut) for c in cells}
    peak = max((k[1].max() for k in curves.values() if k is not None), default=1.0) or 1.0
    nmax = max(len(c.values) for c in cells)
    Q = {"c0": [], "v0": [], "c1": [], "v1": [], "col": [], "pat": [], "key": []}
    inner_cells = []
    for c in cells:
        k = curves[c.index]
        full = c.slot * width_frac * (1.0 if side else 0.5)
        centre = c.pos + offset
        ec = edge_color(outline, c.color, p.ink)
        if k is None:                                # no spread: a flat line at the value
            v = float(c.values[0])
            p.segments([centre - (0 if side > 0 else full) * 0.5], [v], [centre + (0 if side < 0 else full) * 0.5], [v],
                       c.color, max(lw, 1.2), z=Z_FILL, key=c.key)
            p.hover_spots([centre], [v], [f"{c.title}<br>All values: {fmt(p.real(c.key, v))}<br>n = {len(c.values)}"],
                          key=c.key)
            c.raise_top(v)
            continue
        grid, dens = k
        if scale == "width":
            hw = dens / dens.max() * full
        else:
            hw = dens / peak * full * (len(c.values) / nmax if scale == "count" else 1.0)
        left = centre - hw if side <= 0 else np.full_like(hw, centre)
        right = centre + hw if side >= 0 else np.full_like(hw, centre)
        outline_x, outline_y = np.concatenate([left, right[::-1]]), np.concatenate([grid, grid[::-1]])
        if p.series:
            bs = body_style(p, c, alpha, outline, outline_width)
            p.poly(outline_x, outline_y, rgba(c.color, bs["alpha"]), line_color=bs["ec"], lw=bs["lw"], z=Z_FILL,
                   key=c.key, hover_text=dist_text(p, c), pattern=bs["dash"],
                   fill_pattern=hatch(bs["hatch"], bs["hatch_color"]) if bs["hatch"] else None)
        else:
            p.poly(outline_x, outline_y, rgba(c.color, alpha), line_color=ec, lw=lw, z=Z_FILL, key=c.key,
                   hover_text=dist_text(p, c))
        c.raise_top(grid.max())
        if inner == "quartiles":
            qs = np.percentile(c.values, [25, 50, 75])
            for q, pat in zip(qs, [(3, 2), None, (3, 2)]):
                h = float(np.interp(q, grid, hw))
                Q["c0"].append(centre - (h if side <= 0 else 0)); Q["c1"].append(centre + (h if side >= 0 else 0))
                Q["v0"].append(q); Q["v1"].append(q); Q["pat"].append(pat); Q["key"].append(c.key)
                Q["col"].append(p.ink if outline == "black" else p.accent(c.color, 0.45))
        elif inner in ("box", "mean_sd"):
            inner_cells.append(c)
    if Q["c0"]:
        p.segments(Q["c0"], Q["v0"], Q["c1"], Q["v1"], Q["col"], max(lw, 1.0) * 1.1, z=Z_FILL + 0.2, keys=Q["key"],
                   pattern=Q["pat"])
    if inner_cells and side == 0:
        pos = np.array([c.pos + offset for c in inner_cells])
        dark = [p.ink if outline == "black" else p.accent(c.color, 0.6) for c in inner_cells]
        keys = [c.key for c in inner_cells]
        k = max(p.fonts["base"] / 11, 0.7)
        if inner == "box":
            st = [box_stats(c.values, "tukey") for c in inner_cells]
            p.segments(pos, [s["lo"] for s in st], pos, [s["hi"] for s in st], dark, 1.1 * k, z=Z_FILL + 0.2, keys=keys)
            p.segments(pos, [s["q1"] for s in st], pos, [s["q3"] for s in st], dark, 4.2 * k, z=Z_FILL + 0.3, keys=keys)
            mid = [s["med"] for s in st]
        else:
            mean = np.array([c.values.mean() for c in inner_cells])
            sd = np.array([c.values.std(ddof=1) if len(c.values) > 1 else 0.0 for c in inner_cells])
            p.segments(pos, mean - sd, pos, mean + sd, dark, 1.6 * k, z=Z_FILL + 0.2, keys=keys)
            mid = mean
        for c, x, m_, col in zip(inner_cells, pos, mid, dark):
            st_ = {"symbol": "circle", "d": 3.4 * k, "fc": p.panel_bg, "ec": col, "lw": 0.8 * k, "alpha": 1.0}
            p.scatter([x], [m_], st_, z=Z_FILL + 0.4, key=c.key)


# ----------------------------------------------------------------- shared
def _brackets(p: Plot, cells: list[Cell], grouped: bool):
    brs = p.computed.get("brackets") or []
    for c in cells:
        p.note_top(c.pos, c.top)
    if not brs:
        return
    if grouped:
        where = {(c.x, c.key): c.pos for c in cells}
        spans = [(where.get((str(b.get("x")), str(b["g1"]))), where.get((str(b.get("x")), str(b["g2"]))),
                  b.get("label")) for b in brs]
    else:
        where = {c.key: c.pos for c in cells}
        spans = [(where.get(str(b["g1"])), where.get(str(b["g2"])), b.get("label")) for b in brs]
    p.add_brackets([s for s in spans if s[0] is not None and s[1] is not None and s[2]])


def draw_excluded(p: Plot, cells: list[Cell], grouped: bool, offset: float = 0.0):
    """Values excluded in the data table as grey "×" at their cell (brackets clear them)."""
    ex = p.frames.get("excluded")
    if ex is None or not len(ex) or not cells:
        return
    where = {((c.x, c.key) if grouped else c.key): c for c in cells}
    grp = ex["group"].astype(str).to_numpy()
    keys = list(zip(ex["x"].astype(str).to_numpy(), grp)) if grouped and "x" in ex.columns else list(grp)
    pos, vals, real = [], [], []
    originals = ex["real"].to_numpy(dtype=float) if "real" in ex.columns else ex["value"].to_numpy(dtype=float)
    for k, v, original in zip(keys, ex["value"].to_numpy(dtype=float), originals):
        c = where.get(k)
        if c is not None and np.isfinite(v):
            pos.append(c.pos + offset); vals.append(v); real.append(original)
            c.raise_top(v)
    p.excluded_marks(pos, vals, real=real)


def _wrap_up(p: Plot, cells: list[Cell], labels: list[str], *, zero: bool = False, grouped: bool = False,
             brackets: bool = True, pad: float = 0.05, excluded_offset: float = 0.0):
    draw_excluded(p, cells, grouped, excluded_offset)
    p.cat_axis(labels)
    p.value_axis(zero=zero, pad=pad)
    p.axis_titles()
    if brackets:
        _brackets(p, cells, grouped)


def _legend(p: Plot, keys: list[str], kind: str, *, alpha: float = 1.0, auto: str | None = None, **kw):
    """One legend entry per colour key."""
    for k in keys:
        col = p.color(k)
        s = p.sty(k)
        if kind == "patch":
            outline = kw.get("outline", "match")
            lw = kw.get("outline_width", 1.0) if outline != "none" else 0.0
            if not s:
                p.lg_patch(k, col, alpha, ec=edge_color(outline, col, p.ink) if lw > 0 else "none", lw=min(lw, 1.5))
            else:
                bs = body_style(p, Cell(0.0, 1.0, k, col, np.array([])), alpha, outline, lw)
                p.lg_patch(k, col, bs["alpha"], ec=bs["ec"] if bs["lw"] > 0 else "none", lw=min(bs["lw"], 2.0),
                           fill_pattern=hatch(bs["hatch"], bs["hatch_color"]) if bs["hatch"] else None)
        elif kind == "point":
            p.lg_point(k, point_style(s.get("shape") or p.opt("point_shape", "circle"), col,
                                      min(s.get("size") or p.num("point_size", 5), 9 if "size" not in s else 14),
                                      1.0, p.opt("point_color", "group"), ink=p.ink))
        else:
            p.lg_line(k, col, s.get("line_width", kw.get("lw", 1.5)), LINE_STYLES[s.get("line_style", "solid")],
                      st=kw.get("st", {}).get(k))
    p.legend_auto = auto


def _show_points(p: Plot, default: bool = True) -> bool:
    return bool(p.o.get("show_points", default))


# ================================================================== COLUMN
def column_scatter(p: Plot):
    p.ref_lines(categorical=True)
    cells, groups = column_cells(p)
    draw_points(p, cells, p.opt("point_layout", "swarm"), half=p.num("jitter", 0.18))
    only = bool(p.computed.get("summary_only"))       # summary table: no points, so colour the means
    if p.opt("show_summary", True):
        lw = p.num("error_width", 1.0)
        ink = None if only else p.ink
        draw_center_lines(p, cells, p.num("summary_width", 0.5), max(lw * 1.5, 1.2), color=ink)
        draw_errors(p, cells, p.num("error_cap", 0.25), lw, color=ink)
    _legend(p, groups, "line" if only else "point", auto="none")
    _wrap_up(p, cells, groups)


def column_bar(p: Plot):
    p.ref_lines(categorical=True)
    cells, groups = column_cells(p)
    alpha, outline, olw = p.num("fill_alpha", 1.0), p.opt("outline", "match"), p.num("outline_width", 1.0)
    base = p.bar_base([c.center for c in cells] + [c.lo for c in cells])
    draw_bars(p, cells, base, p.num("bar_width", 0.65), alpha, outline, olw)
    draw_errors(p, cells, p.num("error_cap", 0.25), p.num("error_width", 1.0), color=p.ink,
                direction=p.opt("error_direction", "both"))
    if _show_points(p):
        draw_points(p, cells, p.opt("point_layout", "swarm"),
                    half=min(p.num("jitter", 0.18), p.num("bar_width", 0.65) / 2), on_fill=alpha > 0.35)
    _legend(p, groups, "patch", alpha=alpha, outline=outline, outline_width=olw, auto="none")
    _wrap_up(p, cells, groups, zero=True)


def box(p: Plot):
    p.ref_lines(categorical=True)
    cells, groups = column_cells(p)
    pts = _show_points(p, False)
    alpha, outline, olw = p.num("fill_alpha", 0.6), p.opt("outline", "match"), p.num("outline_width", 1.0)
    draw_boxes(p, cells, whiskers=p.opt("whiskers", "tukey"), outliers=bool(p.opt("show_outliers", True)) and not pts,
               mean=bool(p.opt("show_mean", False)), notch=bool(p.opt("notch", False)),
               width_frac=p.num("bar_width", 0.6), alpha=alpha, outline=outline, outline_width=olw)
    if pts:
        draw_points(p, cells, p.opt("point_layout", "swarm"),
                    half=min(p.num("jitter", 0.18), p.num("bar_width", 0.6) / 2), on_fill=alpha > 0.35)
    _legend(p, groups, "patch", alpha=alpha, outline=outline, outline_width=olw, auto="none")
    _wrap_up(p, cells, groups)


def violin(p: Plot):
    p.ref_lines(categorical=True)
    cells, groups = column_cells(p)
    alpha, outline, olw = p.num("fill_alpha", 0.6), p.opt("outline", "match"), p.num("outline_width", 1.0)
    draw_violins(p, cells, inner=p.opt("violin_inner", "box"), scale=p.opt("violin_scale", "width"),
                 trim=bool(p.opt("violin_trim", True)), bw_adjust=p.num("bw_adjust", 1.0),
                 width_frac=p.num("bar_width", 0.8), alpha=alpha, outline=outline, outline_width=olw)
    if _show_points(p, False):
        draw_points(p, cells, p.opt("point_layout", "swarm"),
                    half=min(p.num("jitter", 0.18), p.num("bar_width", 0.8) / 2), on_fill=alpha > 0.35,
                    z=Z_FILL + 0.15)
    _legend(p, groups, "patch", alpha=alpha, outline=outline, outline_width=olw, auto="none")
    _wrap_up(p, cells, groups)


def raincloud(p: Plot):
    p.ref_lines(categorical=True)
    cells, groups = column_cells(p)
    alpha = p.num("fill_alpha", 0.6)
    s = -1 if p.flip else 1                          # the cloud points up on horizontal graphs
    draw_violins(p, cells, inner="none", scale="width", trim=False, bw_adjust=p.num("bw_adjust", 1.0),
                 width_frac=0.42, alpha=alpha, outline="match", outline_width=1.0, side=s, offset=0.07 * s, cut=1.0)
    if p.opt("show_box", True):
        draw_boxes(p, cells, whiskers="tukey", outliers=False, width_frac=0.09, alpha=min(alpha + 0.2, 1.0),
                   outline="match", outline_width=1.0, caps=False, z=Z_LINE, styled=False)
    draw_points(p, cells, "jitter", half=0.10, offset=-0.20 * s)
    _legend(p, groups, "patch", alpha=alpha, auto="none")
    _wrap_up(p, cells, groups, excluded_offset=-0.20 * s)


def before_after(p: Plot):
    p.ref_lines(categorical=True)
    cells, groups = column_cells(p)
    main = p.frames["main"]
    mode = p.opt("line_color", "gray")
    if "subject" in main.columns and len(groups) > 1:
        wide = main.assign(group=main["group"].astype(str)).pivot_table(
            index="subject", columns="group", values="value", aggfunc="first", observed=False)
        m = wide.reindex(columns=groups).to_numpy(dtype=float)
        k = len(groups)
        c0 = np.tile(np.arange(k - 1, dtype=float), (len(m), 1))
        v0, v1 = m[:, :-1], m[:, 1:]
        if mode == "direction":
            cols = np.where(v1 > v0, UP_COLOR, np.where(v1 < v0, DOWN_COLOR, "#9A9A9A")).ravel().tolist()
            keys = np.where(v1 > v0, "Increase", np.where(v1 < v0, "Decrease", "No change")).ravel().tolist()
        else:
            cols = [p.ink if mode == "black" else mix("#8C8C8C", p.panel_bg, 0.1)] * v0.size
            keys = None
        p.segments(c0.ravel(), v0.ravel(), c0.ravel() + 1, v1.ravel(), cols, p.num("line_width", 1.0),
                   alpha=p.num("line_alpha", 0.6), z=Z_LINE, keys=keys)
    draw_points(p, cells, "aligned")
    if p.opt("show_summary", False):
        lw = p.num("error_width", 1.0)
        draw_center_lines(p, cells, 0.34, max(lw * 1.6, 1.6), color=p.ink)
        draw_errors(p, cells, p.num("error_cap", 0.25) * 0.7, lw, color=p.ink)
    _legend(p, groups, "point", auto="none")
    if mode == "direction" and len(groups) > 1:
        p.legend_items = []
        p.lg_line("Increase", UP_COLOR, max(p.num("line_width", 1.0), 1.2))
        p.lg_line("Decrease", DOWN_COLOR, max(p.num("line_width", 1.0), 1.2))
        p.legend_auto = "right"
    _wrap_up(p, cells, groups)


# ================================================================= GROUPED
def grouped_bar(p: Plot):
    p.ref_lines(categorical=True)
    stacked = p.opt("position", "dodge") == "stack"
    dodge = p.num("dodge", 0.8)
    cells, xs, gs = grouped_cells(p, dodge, stacked)
    alpha, outline, olw = p.num("fill_alpha", 1.0), p.opt("outline", "match"), p.num("outline_width", 1.0)
    wf = p.num("bar_width", 0.9)
    if stacked:
        pos_top: dict = {}
        neg_top: dict = {}
        ok = [c for c in cells if np.isfinite(c.center)]
        bases = []
        for c in ok:
            acc = pos_top if c.center >= 0 else neg_top
            bases.append(acc.get(c.x, 0.0))
            acc[c.x] = bases[-1] + c.center
        if ok:
            lw = olw if outline != "none" else 0.0
            tops = np.array(bases) + np.array([c.center for c in ok])
            p.bars([c.pos for c in ok], tops, [c.slot * wf for c in ok], base=np.array(bases),
                   colors=[c.color for c in ok], alpha=alpha, edge=[edge_color(outline, c.color, p.ink) for c in ok],
                   lw=lw, keys=[c.key for c in ok], hovertext=[summary_text(p, c) for c in ok],
                   styles=[body_style(p, c, alpha, outline, olw) for c in ok] if p.series else None)
    else:
        base = p.bar_base([c.center for c in cells] + [c.lo for c in cells])
        draw_bars(p, cells, base, wf, alpha, outline, olw)
        draw_errors(p, cells, p.num("error_cap", 0.25), p.num("error_width", 1.0), color=p.ink)
        if _show_points(p):
            draw_points(p, cells, "swarm", on_fill=alpha > 0.35)
    _legend(p, gs, "patch", alpha=alpha, outline=outline, outline_width=olw)
    _wrap_up(p, cells, xs, zero=True, grouped=True, brackets=not stacked)


def grouped_box(p: Plot):
    p.ref_lines(categorical=True)
    cells, xs, gs = grouped_cells(p, p.num("dodge", 0.8))
    pts = _show_points(p, False)
    alpha, outline, olw = p.num("fill_alpha", 0.6), p.opt("outline", "match"), p.num("outline_width", 1.0)
    draw_boxes(p, cells, whiskers=p.opt("whiskers", "tukey"), outliers=bool(p.opt("show_outliers", True)) and not pts,
               width_frac=p.num("bar_width", 0.85), alpha=alpha, outline=outline, outline_width=olw)
    if pts:
        draw_points(p, cells, "swarm", on_fill=alpha > 0.35)
    _legend(p, gs, "patch", alpha=alpha, outline=outline, outline_width=olw)
    _wrap_up(p, cells, xs, grouped=True)


def grouped_violin(p: Plot):
    p.ref_lines(categorical=True)
    cells, xs, gs = grouped_cells(p, p.num("dodge", 0.8))
    alpha, outline, olw = p.num("fill_alpha", 0.6), p.opt("outline", "match"), p.num("outline_width", 1.0)
    draw_violins(p, cells, inner=p.opt("violin_inner", "box"), bw_adjust=p.num("bw_adjust", 1.0),
                 width_frac=p.num("bar_width", 0.9), alpha=alpha, outline=outline, outline_width=olw)
    if _show_points(p, False):
        draw_points(p, cells, "swarm", half=None, on_fill=alpha > 0.35, z=Z_FILL + 0.15)
    _legend(p, gs, "patch", alpha=alpha, outline=outline, outline_width=olw)
    _wrap_up(p, cells, xs, grouped=True)


def grouped_points(p: Plot):
    p.ref_lines(categorical=True)
    cells, xs, gs = grouped_cells(p, p.num("dodge", 0.8))
    half = p.num("jitter", 0.08)
    draw_points(p, cells, "swarm" if half > 0 else "aligned", half=half)
    only = bool(p.computed.get("summary_only"))
    if p.opt("show_summary", True):
        lw = p.num("error_width", 1.0)
        ink = None if only else p.ink
        draw_center_lines(p, cells, 0.7, max(lw * 1.5, 1.2), color=ink)
        draw_errors(p, cells, p.num("error_cap", 0.25), lw, color=ink)
    _legend(p, gs, "line" if only else "point")
    _wrap_up(p, cells, xs, grouped=True)


def interaction_line(p: Plot):
    p.ref_lines(categorical=True)
    cells, xs, gs = grouped_cells(p, 1.0)
    ng = max(len(gs), 1)
    spread = p.num("dodge", 0.15)
    offs = {g: (j - (ng - 1) / 2) * (spread / max(ng - 1, 1)) for j, g in enumerate(gs)}
    xi = {x: i for i, x in enumerate(xs)}
    for c in cells:                                  # all groups share the category centre, plus a small offset
        c.pos, c.slot = xi[c.x] + offs[c.key], 0.4
    lw = p.num("line_width", 1.5)
    styles = {}
    for g in gs:
        mine = sorted((c for c in cells if c.key == g and np.isfinite(c.center)), key=lambda c: c.pos)
        col = p.color(g)
        s = p.sty(g)
        st = point_style(s.get("shape") or p.opt("point_shape", "circle"), col, s.get("size") or p.num("point_size", 6),
                         1.0, p.opt("point_color", "group"), ink=p.ink)
        styles[g] = st
        if mine:
            pos, cen = [c.pos for c in mine], [c.center for c in mine]
            p.line(pos, cen, col, s.get("line_width", lw), z=Z_LINE, key=g,
                   pattern=LINE_STYLES[s.get("line_style", "solid")])
            draw_errors(p, mine, p.num("error_cap", 0.25), p.num("error_width", 1.0))
            p.scatter(pos, cen, st, z=Z_SUMMARY + 0.1, key=g, hovertext=[summary_text(p, c) for c in mine],
                      hover="%{hovertext}<extra></extra>")
            for c in mine:
                c.raise_top(c.center)
    if p.opt("show_points", False):
        draw_points(p, cells, "swarm", half=min(0.06, 0.4 / ng), size=max(p.num("point_size", 6) * 0.55, 1.5),
                    alpha=min(p.num("point_alpha", 0.9), 0.55), z=Z_LINE - 0.2)
    for g in gs:
        s = p.sty(g)
        p.lg_line(g, p.color(g), s.get("line_width", lw), LINE_STYLES[s.get("line_style", "solid")], st=styles[g])
    _wrap_up(p, cells, xs, grouped=True, brackets=False)


DRAWERS = {"column_scatter": column_scatter, "column_bar": column_bar, "box": box, "violin": violin,
           "raincloud": raincloud, "before_after": before_after, "grouped_bar": grouped_bar,
           "grouped_box": grouped_box, "grouped_violin": grouped_violin, "grouped_points": grouped_points,
           "interaction_line": interaction_line}
