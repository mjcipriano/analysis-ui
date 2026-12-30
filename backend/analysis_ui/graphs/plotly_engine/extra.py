"""Rose plot, MA plot, Manhattan plot and flow diagram (ports of
``graphs/mpl/extra.py``).

``rose`` and ``flow_diagram`` share the *canvas* payload documented in
``graphs/types_extra.py``, drawn by :func:`canvas`.
"""
from __future__ import annotations

import numpy as np

from .. import markup
from .base import PT, Plot, Z_FILL, Z_LINE, Z_POINT, Z_REF, esc, fmt, mix, point_style, rgba

EM_FILL = 0.95                # font size as a fraction of the em unit of an "em" canvas


def _groups(df):
    if df is None or not len(df):
        return
    ids = df["id"].to_numpy()
    x, y = df["x"].to_numpy(dtype=float), df["y"].to_numpy(dtype=float)
    style, key = df["style"].astype(str).to_numpy(), df["key"].astype(str).to_numpy()
    cuts = np.flatnonzero(np.diff(ids)) + 1
    for a, b in zip(np.r_[0, cuts], np.r_[cuts, len(ids)]):
        yield ids[a], style[a], key[a], x[a:b], y[a:b]


def canvas(p: Plot, poly_style, line_style, text_style, text_pt: float | None = None, hover=None):
    """Draw a canvas payload. Callbacks as in the matplotlib engine: polygons →
    dict(fc, ec, lw, z); paths → dict(color, lw, z); texts → dict(color, size,
    bold). ``hover(style, key, i)`` → hover text of the i-th polygon of a style."""
    c, pn = p.computed, p.panel
    xlim, ylim = c.get("xlim") or [0, 1], c.get("ylim") or [0, 1]
    seen: dict = {}
    for _, style, key, x, y in _groups(p.frames.get("polys")):
        st = poly_style(style, key)
        i = seen.get(style, 0)
        seen[style] = i + 1
        fc = st.get("fc", "none")
        p.poly(x, y, "rgba(0,0,0,0)" if fc == "none" else fc, line_color=st.get("ec"), lw=st.get("lw", 0.0),
               z=st.get("z", Z_FILL), key=key or None, hover_text=hover(style, key, i) if hover else None)
    for _, style, key, x, y in _groups(p.frames.get("lines")):
        st = line_style(style, key)
        p.line(x, y, st["color"], st.get("lw", 1.0), z=st.get("z", Z_LINE), key=key or None, note=False)
    first = len(p.texts)
    texts = p.frames.get("texts")
    if texts is not None:
        for r in texts.itertuples():
            st = text_style(str(r.style), str(r.key))
            p.text(float(r.x), float(r.y), str(r.text), size=st.get("size", p.fonts["tick"]), color=st.get("color"),
                   bold=bool(st.get("bold")), xanchor=str(r.ha), yanchor=str(r.va),
                   align=str(r.ha) if "\n" in str(r.text) else None)
    mine = p.texts[first:]
    for which, (a, b) in (("x", xlim), ("y", ylim)):
        ax = pn.axis(which)
        ax.kind, ax.lo, ax.hi, ax.scale = "num", float(a), float(b), "linear"
        ax.visible = ax.show_labels = ax.show_ticks = ax.show_line = ax.grid_ok = False
    xe, ye = xlim[1] - xlim[0], ylim[1] - ylim[0]
    pn.background = False
    p.title_span = "rect"
    if c.get("em"):
        pt = float(text_pt or p.fonts["base"])

        def fit():
            # one unit = one em: never larger than the font, smaller when the drawing must shrink to fit
            s = min(pn.w / xe, pn.h / ye, pt * PT / EM_FILL)          # px per em
            cx, cy = (xlim[0] + xlim[1]) / 2, (ylim[0] + ylim[1]) / 2
            pn.x.lo, pn.x.hi = cx - pn.w / s / 2, cx + pn.w / s / 2
            pn.y.lo, pn.y.hi = cy - pn.h / s / 2, cy + pn.h / s / 2
            for t in mine:
                t["size"] = s * EM_FILL
        p.hooks[2].append(fit)
    else:
        pn.aspect = ye / max(xe, 1e-9)


# ==================================================================== rose
def rose(p: Plot):
    o, c = p.o, p.computed
    alpha = p.num("fill_alpha", 0.6)
    outline = p.opt("outline", "panel")
    grid = p.theme.get("grid_color") or mix(p.ink, p.panel_bg, 0.8)
    soft = mix(p.ink, p.panel_bg, 0.45)
    fs = float(o.get("label_size") or p.fonts["tick"])
    bins = p.frames.get("bins")
    shown = bins[bins["count"] > 0].reset_index(drop=True) if bins is not None else None
    pct = c.get("stat") == "percent"

    def poly(style, key):
        col = p.color(key)
        if style == "wedge":
            ec = {"panel": p.panel_bg, "match": col, "black": p.ink}.get(outline)
            return {"fc": rgba(col, alpha), "ec": ec, "lw": 0.0 if ec is None else 0.6, "z": Z_FILL}
        return {"fc": p.accent(col, 0.35), "z": Z_POINT + 0.1}

    def line(style, key):
        if style in ("mean", "ci"):
            return {"color": p.accent(p.color(key), 0.35), "lw": 1.8 if style == "mean" else 2.4, "z": Z_POINT}
        if style == "frame":
            return {"color": soft, "lw": 0.8, "z": Z_REF}
        return {"color": grid, "lw": 0.6, "z": Z_REF - 0.1}

    def text(style, key):
        if style == "ring":
            return {"size": fs * 0.8, "color": soft}
        if style == "panel":
            return {"size": p.fonts["base"], "bold": True}
        return {"size": fs}

    def hover(style, key, i):
        if style != "wedge" or shown is None or i >= len(shown):
            return None
        r = shown.iloc[i]
        val = f"{fmt(float(r['value']), 3)}% ({int(r['count'])})" if pct else f"{int(r['count'])}"
        return f"<b>{esc(key)}</b><br>{fmt(float(r['start']))} – {fmt(float(r['end']))}: {val}"

    canvas(p, poly, line, text, hover=hover)
    if c.get("legend"):
        for g in c.get("groups") or []:
            p.lg_patch(str(g), p.color(g), alpha, key=str(g))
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
        return {"fc": mix(col, p.panel_bg, 0.86) if tint else "none", "ec": col if tint else p.ink, "lw": lw,
                "z": Z_FILL}

    boxes = p.frames.get("boxes")
    texts = {"box": [], "exclusion": []}
    if boxes is not None:
        for kind, t in zip(boxes["kind"].astype(str), boxes["text"].astype(str)):
            texts["box" if kind == "step" else "exclusion"].append(esc(t))

    def hover(style, key, i):
        return texts[style][i] if style in texts and i < len(texts[style]) else None

    canvas(p, poly, lambda style, key: {"color": p.ink, "lw": lw, "z": Z_LINE},
           lambda style, key: {"color": p.ink}, text_pt=float(o.get("text_size") or p.fonts["base"]), hover=hover)
    p.legend_auto = "none"


# ================================================================= ma_plot
def ma_plot(p: Plot):
    o, c = p.o, p.computed
    df = p.frames["main"]
    x, y = df["x"].to_numpy(dtype=float), df["y"].to_numpy(dtype=float)
    status = df["status"].astype(str).to_numpy()
    counts = c.get("counts") or {}
    size, alpha = p.num("point_size", 3.0), p.num("point_alpha", 0.7)
    xlab, ylab = markup.html(p.labels.get("x") or "Mean"), markup.html(p.labels.get("y") or "Log fold change")
    p.ref_lines()
    if o.get("show_thresholds", True):
        kw = dict(color=mix(p.ink, p.panel_bg, 0.45), lw=0.8)
        p.hline(0, **kw)
        yt = c.get("y_threshold")
        if yt:
            p.hline(yt, pattern=(4, 3), **kw)
            p.hline(-yt, pattern=(4, 3), **kw)
    labs = [("" if (l is None or l != l) else str(l)) for l in df["label"]] if "label" in df else [""] * len(x)
    gl = len(x) > 20000
    for z, key in enumerate(["Not significant", "Down", "Up"]):       # NS underneath
        m = status == key
        if m.any():
            heads = [f"<b>{esc(l)}</b> · {key}" if l else f"<b>{key}</b>" for l in np.asarray(labs, dtype=object)[m]]
            tr = p.scatter(x[m], y[m], point_style("circle", p.color(key), size, alpha, ink=p.ink),
                           z=Z_POINT + z * 0.1, key=key, text=heads,
                           hover=f"%{{text}}<br>{xlab}: %{{x:.3~g}}<br>{ylab}: %{{y:.3~g}}<extra></extra>")
            if gl:
                _webgl(tr)
    for key in ["Up", "Not significant", "Down"]:
        n = counts.get(key, int((status == key).sum()))
        p.lg_point(f"{key} ({n})", point_style("circle", p.color(key), max(size, 5), 1.0, ink=p.ink), key=key)
    p.legend_auto = "right"
    if any(labs):
        p.label_points(x, y, labs, float(o.get("label_size") or p.fonts["tick"] * 0.82), radius_pt=size / 2,
                       color=p.ink)
    p.num_axis("x", "x", data=(float(np.nanmin(x)), float(np.nanmax(x))), pad=0.04)
    p.num_axis("y", "y", data=(float(np.nanmin(y)), float(np.nanmax(y))), pad=0.07, symmetric=True)
    p.axis_titles()


def _webgl(tr: dict):
    """Draw a marker trace with WebGL: fast with very many points, and exported
    as an image layer inside vector files."""
    tr["type"] = "scattergl"
    tr.pop("cliponaxis", None)


# =============================================================== manhattan
def manhattan(p: Plot):
    o, c = p.o, p.computed
    pn = p.panel
    df, ticks = p.frames["main"], p.frames["ticks"]
    x, y = df["x"].to_numpy(dtype=float), df["y"].to_numpy(dtype=float)
    status = df["status"].astype(str).to_numpy()
    chrom = df["chrom"].astype(str).to_numpy()
    pos = df["pos"].to_numpy(dtype=float)
    size, alpha = p.num("point_size", 2.5), p.num("point_alpha", 0.9)
    p.ref_lines()
    top = float(c.get("y_max") or np.nanmax(y) or 1.0)
    for v, pat, mixv in ((c.get("suggestive_line"), (1, 2), 0.45), (c.get("genome_line"), (5, 3), 0.2)):
        if v is not None and np.isfinite(v):
            p.hline(v, color=mix(p.ink, p.panel_bg, mixv), lw=0.9, pattern=pat)
            top = max(top, float(v))
    labs = [("" if (l is None or l != l) else str(l)) for l in df["label"]] if "label" in df else [""] * len(x)
    with np.errstate(all="ignore"):
        pvals = np.power(10.0, -y)
    for z, key in enumerate(["Odd chromosomes", "Even chromosomes", "Genome-wide significant"]):
        m = status == key
        if not m.any():
            continue
        st = point_style("circle", p.color(key), size * (1.25 if z == 2 else 1.0), alpha, ink=p.ink)
        st["ec"], st["lw"] = "none", 0.0
        heads = [(f"<b>{esc(l)}</b><br>" if l else "") + f"chr {esc(ch)}: {int(q):,}"
                 for l, ch, q in zip(np.asarray(labs, dtype=object)[m], chrom[m], pos[m])]
        tr = p.scatter(x[m], y[m], st, z=Z_POINT + z * 0.1, key=key, text=heads,
                       customdata=[fmt(v, 3) for v in pvals[m]],
                       hover="%{text}<br>P = %{customdata}<extra></extra>")
        if c.get("rasterize"):
            _webgl(tr)
    labelled = any(labs)
    if labelled:
        p.label_points(x, y, labs, float(o.get("label_size") or p.fonts["tick"] * 0.82), radius_pt=size / 2,
                       color=p.ink)
    lo, hi = c.get("x_range") or [float(np.nanmin(x)), float(np.nanmax(x))]
    pad = (hi - lo) * 0.012 or 1.0
    p.num_axis("x", None, lo=lo - pad, hi=hi + pad, pad=0.0, data=(lo - pad, hi + pad))
    p.num_axis("y", "y", data=(0.0, top), zero=True, pad=0.06, pad_hi=0.14 if labelled else None)
    pn.x.grid_ok = False
    tx = ticks["x"].to_numpy(dtype=float)
    tl = [str(t) for t in ticks["label"]]
    angle = str(o.get("x_tick_angle") or "auto")
    fs = p.fpx["tick"]

    def chrom_ticks():
        """Chromosome names at the centre of each chromosome; names that would
        run into their neighbour are left out."""
        span = max(pn.x.hi - pn.x.lo, 1e-9)
        shown, last = [], -np.inf
        for v, t in zip(tx, tl):
            w = p.measure(esc(t), fs)[0] if angle == "auto" else fs
            left = (v - pn.x.lo) / span * pn.w - w / 2
            if left < last + 2:
                shown.append("")
            else:
                shown.append(esc(t))
                last = left + w
        props = dict(pn.x.props)
        props.update(tickmode="array", tickvals=[float(v) for v in tx], ticktext=shown,
                     tickangle=0 if angle == "auto" else -float(angle))
        props.pop("dtick", None)
        props.pop("tick0", None)
        props.pop("minor", None)
        pn.x.props = props
    p.hooks[2].append(chrom_ticks)
    p.axis_titles()
    p.legend_auto = "none"


DRAWERS = {"rose": rose, "ma_plot": ma_plot, "manhattan": manhattan, "flow_diagram": flow_diagram}
