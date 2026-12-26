"""Rose plot, MA plot, Manhattan plot and flow diagram.

``rose`` and ``flow_diagram`` share the *canvas* payload documented in
``graphs/types_extra.py``: polygons, paths and texts in one coordinate system,
drawn by :func:`canvas`.
"""
from __future__ import annotations

import numpy as np

from .base import Plot, Z_FILL, Z_LINE, Z_POINT, Z_REF, Z_TEXT, mix, point_style, rgba

LINE_SPACING = 1.3            # as in the layout of types_extra (_LH) and in Plotly annotations
EM_FILL = 0.95                # font size as a fraction of the em unit of an "em" canvas


def _groups(df):
    """(id, style, key, x, y) for every primitive of a canvas frame, in id order."""
    if df is None or not len(df):
        return
    ids = df["id"].to_numpy()
    x, y = df["x"].to_numpy(dtype=float), df["y"].to_numpy(dtype=float)
    style, key = df["style"].astype(str).to_numpy(), df["key"].astype(str).to_numpy()
    cuts = np.flatnonzero(np.diff(ids)) + 1
    for a, b in zip(np.r_[0, cuts], np.r_[cuts, len(ids)]):
        yield ids[a], style[a], key[a], x[a:b], y[a:b]


def canvas(p: Plot, poly_style, line_style, text_style, text_pt: float | None = None):
    """Draw a canvas payload. The three callbacks map (style, key) to drawing
    properties: polygons → dict(fc, ec, lw, z); paths → dict(color, lw, z);
    texts → dict(color, size, bold)."""
    c, ax = p.computed, p.ax
    xlim, ylim = c.get("xlim") or [0, 1], c.get("ylim") or [0, 1]
    ax.set_axis_off()
    ax.set_xlim(*xlim)
    ax.set_ylim(*ylim)
    p.title_span = "rect"
    for _, style, key, x, y in _groups(p.frames.get("polys")):
        st = poly_style(style, key)
        ax.fill(x, y, facecolor=st.get("fc", "none"), edgecolor=st.get("ec", "none"), linewidth=st.get("lw", 0.0),
                zorder=st.get("z", Z_FILL), joinstyle="miter")
    for _, style, key, x, y in _groups(p.frames.get("lines")):
        st = line_style(style, key)
        ax.plot(x, y, color=st["color"], linewidth=st.get("lw", 1.0), zorder=st.get("z", Z_LINE),
                solid_capstyle=st.get("cap", "butt"), solid_joinstyle="round")
    arts = []
    texts = p.frames.get("texts")
    if texts is not None:
        for r in texts.itertuples():
            st = text_style(str(r.style), str(r.key))
            arts.append(ax.text(r.x, r.y, str(r.text), ha=str(r.ha), va={"middle": "center"}.get(str(r.va), str(r.va)),
                                fontsize=st.get("size", p.fonts["tick"]), color=st.get("color", p.ink),
                                fontweight="bold" if st.get("bold") else "normal", zorder=Z_TEXT,
                                linespacing=LINE_SPACING, clip_on=False))
    xe, ye = xlim[1] - xlim[0], ylim[1] - ylim[0]
    if c.get("em"):
        pt = float(text_pt or p.fonts["base"])

        def place(l, b, r, t):
            # one unit = one em: never larger than the font, smaller when the drawing must shrink to fit
            p.set_pos(ax, l, b, r, t)
            w, h = max(r - l, 4), max(t - b, 4)
            s = min(w / xe, h / ye, pt * p.px / EM_FILL)             # px per em
            cx, cy = (xlim[0] + xlim[1]) / 2, (ylim[0] + ylim[1]) / 2
            ax.set_xlim(cx - w / s / 2, cx + w / s / 2)
            ax.set_ylim(cy - h / s / 2, cy + h / s / 2)
            for a in arts:
                a.set_fontsize(s * EM_FILL / p.px)
        p.placer = place
    else:
        aspect = ye / max(xe, 1e-9)
        p.placer = lambda l, b, r, t: p.place_square(ax, l, b, r, t, aspect=aspect)


# ==================================================================== rose
def rose(p: Plot):
    o, c = p.o, p.computed
    alpha = p.num("fill_alpha", 0.6)
    outline = p.opt("outline", "panel")
    grid = p.theme.get("grid_color") or mix(p.ink, p.panel, 0.8)
    soft = mix(p.ink, p.panel, 0.45)
    fs = float(o.get("label_size") or p.fonts["tick"])

    def poly(style, key):
        col = p.color(key)
        if style == "wedge":
            ec = {"panel": p.panel, "match": col, "black": p.ink}.get(outline, "none")
            return {"fc": rgba(col, alpha), "ec": ec, "lw": 0.0 if outline == "none" else 0.6, "z": Z_FILL}
        return {"fc": p.accent(col, 0.35), "ec": "none", "z": Z_POINT + 0.1}            # arrow head

    def line(style, key):
        if style in ("mean", "ci"):
            return {"color": p.accent(p.color(key), 0.35), "lw": 1.8 if style == "mean" else 2.4, "z": Z_POINT,
                    "cap": "round" if style == "ci" else "butt"}
        if style == "frame":
            return {"color": soft, "lw": 0.8, "z": Z_REF}
        return {"color": grid, "lw": 0.6, "z": Z_REF - 0.1}

    def text(style, key):
        if style == "ring":
            return {"size": fs * 0.8, "color": soft}
        if style == "panel":
            return {"size": p.fonts["base"], "bold": True}
        return {"size": fs}

    canvas(p, poly, line, text)
    if c.get("legend"):
        ec = {"panel": "none", "match": None, "black": p.ink}.get(outline, "none")
        for g in c.get("groups") or []:
            p.lg_patch(str(g), p.color(g), alpha, ec=ec or p.color(g), lw=0.6 if ec != "none" else 0.0)
        p.legend_auto = "right"
    else:
        p.legend_auto = "none"


# ============================================================ flow_diagram
def flow_diagram(p: Plot):
    o = p.o
    lw = p.num("line_width", 1.0)
    tint = p.opt("box_fill", "none") == "tint"

    def poly(style, key):
        if style == "arrow_head":
            return {"fc": p.ink, "ec": p.ink, "lw": lw * 0.5, "z": Z_LINE}
        col = p.color(key)
        return {"fc": mix(col, p.panel, 0.86) if tint else "none", "ec": col if tint else p.ink, "lw": lw, "z": Z_FILL}

    canvas(p, poly, lambda style, key: {"color": p.ink, "lw": lw, "z": Z_LINE},
           lambda style, key: {"color": p.ink}, text_pt=float(o.get("text_size") or p.fonts["base"]))
    p.legend_auto = "none"


# ================================================================= ma_plot
def _scatter(ax, x, y, st, zorder=Z_POINT, **kw):
    return ax.scatter(x, y, s=st["d"] ** 2, marker=st["marker"], facecolors=st["fc"], edgecolors=st["ec"],
                      linewidths=st["lw"], alpha=st["alpha"], zorder=zorder, **kw)


def ma_plot(p: Plot):
    o, ax, c = p.o, p.ax, p.computed
    df = p.frames["main"]
    x, y = df["x"].to_numpy(dtype=float), df["y"].to_numpy(dtype=float)
    status = df["status"].astype(str).to_numpy()
    counts = c.get("counts") or {}
    size, alpha = p.num("point_size", 3.0), p.num("point_alpha", 0.7)
    p.ref_lines()
    if o.get("show_thresholds", True):
        kw = dict(color=mix(p.ink, p.panel, 0.45), linewidth=0.8, zorder=Z_REF)
        ax.axhline(0, **kw)
        yt = c.get("y_threshold")
        if yt:
            ax.axhline(yt, linestyle=(0, (4, 3)), **kw)
            ax.axhline(-yt, linestyle=(0, (4, 3)), **kw)
    raster = len(x) > 20000                                         # keep vector files small and fast to open
    for z, key in enumerate(["Not significant", "Down", "Up"]):       # NS underneath
        m = status == key
        if m.any():
            _scatter(ax, x[m], y[m], point_style("circle", p.color(key), size, alpha, ink=p.ink),
                     zorder=Z_POINT + z * 0.1, rasterized=raster)
    for key in ["Up", "Not significant", "Down"]:
        n = counts.get(key, int((status == key).sum()))
        p.lg_point(f"{key} ({n})", point_style("circle", p.color(key), max(size, 5), 1.0, ink=p.ink))
    p.legend_auto = "right"
    labs = [("" if (l is None or l != l) else str(l)) for l in df["label"]] if "label" in df else []
    if any(labs):
        p.label_points(x, y, labs, float(o.get("label_size") or p.fonts["tick"] * 0.82), radius_pt=size / 2,
                       color=p.ink, avoid=np.column_stack([x, y]) if len(x) <= 20000 else None)
    if raster:
        _raster_dpi(p)
    p.num_axis("x", "x", data=(float(np.nanmin(x)), float(np.nanmax(x))), pad=0.04)
    p.num_axis("y", "y", data=(float(np.nanmin(y)), float(np.nanmax(y))), pad=0.07, symmetric=True)
    p.axis_titles()


def _raster_dpi(p: Plot):
    """Rasterised artists inside SVG / PDF / EPS files are rendered at the export
    resolution (at least 300 dpi) instead of the 100 dpi layout resolution."""
    fmt = str(p.payload.get("format") or "svg").lower()
    if fmt not in ("svg", "pdf"):
        return
    dpi = max(int(p.payload.get("dpi") or 300), 300)
    save = p.fig.savefig

    def savefig(*args, **kw):
        kw.setdefault("dpi", dpi)
        return save(*args, **kw)
    p.fig.savefig = savefig


# =============================================================== manhattan
def manhattan(p: Plot):
    o, ax, c = p.o, p.ax, p.computed
    df, ticks = p.frames["main"], p.frames["ticks"]
    x, y = df["x"].to_numpy(dtype=float), df["y"].to_numpy(dtype=float)
    status = df["status"].astype(str).to_numpy()
    size, alpha = p.num("point_size", 2.5), p.num("point_alpha", 0.9)
    raster = bool(c.get("rasterize"))
    p.ref_lines()
    top = float(c.get("y_max") or np.nanmax(y) or 1.0)
    for v, ls, mixv in ((c.get("suggestive_line"), (0, (1, 2)), 0.45), (c.get("genome_line"), (0, (5, 3)), 0.2)):
        if v is not None and np.isfinite(v):
            ax.axhline(v, color=mix(p.ink, p.panel, mixv), linewidth=0.9, linestyle=ls, zorder=Z_REF)
            top = max(top, float(v))
    for z, key in enumerate(["Odd chromosomes", "Even chromosomes", "Genome-wide significant"]):
        m = status == key
        if m.any():
            st = point_style("circle", p.color(key), size * (1.25 if z == 2 else 1.0), alpha, ink=p.ink)
            ax.scatter(x[m], y[m], s=st["d"] ** 2, marker="o", facecolors=st["fc"], edgecolors="none", linewidths=0,
                       alpha=st["alpha"], zorder=Z_POINT + z * 0.1, rasterized=raster)
    labs = [("" if (l is None or l != l) else str(l)) for l in df["label"]] if "label" in df else []
    labelled = any(labs)
    if labelled:
        p.label_points(x, y, labs, float(o.get("label_size") or p.fonts["tick"] * 0.82), radius_pt=size / 2,
                       color=p.ink, avoid=None)
    if raster:
        _raster_dpi(p)
    lo, hi = c.get("x_range") or [float(np.nanmin(x)), float(np.nanmax(x))]
    pad = (hi - lo) * 0.012 or 1.0
    p.num_axis("y", "y", data=(0.0, top), zero=True, pad=0.06, pad_hi=0.14 if labelled else None)
    ax.set_xlim(lo - pad, hi + pad)
    ax.set_xticks(ticks["x"].to_numpy(dtype=float))
    ax.set_xticklabels([str(t) for t in ticks["label"]])
    ax.tick_params(axis="x", which="minor", bottom=False)
    ax.grid(False, axis="x")
    angle = str(o.get("x_tick_angle") or "auto")
    if angle != "auto":
        p.rotate_xticks(ax, float(angle))

    def thin():
        """Hide chromosome labels that would run into their neighbour."""
        r = p.renderer
        last = -np.inf
        for t in ax.get_xticklabels():
            t.set_visible(True)
            bb = t.get_window_extent(r)
            if bb.x0 < last + 1.5:
                t.set_visible(False)
            else:
                last = bb.x1
    if angle == "auto":
        p.hooks[0].append(thin)
    p.axis_titles()
    p.legend_auto = "none"


DRAWERS = {"rose": rose, "ma_plot": ma_plot, "manhattan": manhattan, "flow_diagram": flow_diagram}
