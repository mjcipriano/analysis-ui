"""Specialised graphs: Bland–Altman, ROC, volcano, forest, waterfall."""
from __future__ import annotations

import numpy as np

from .. import markup
from .base import LINE_STYLES, PT, Plot, Z_FILL, Z_LINE, Z_POINT, Z_REF, esc, fmt, mix, point_style, rgba, tidy_labels
from .categorical import edge_color


def _fmt(v: float) -> str:
    a = abs(v)
    s = f"{v:.0f}" if a >= 100 else f"{v:.1f}" if a >= 10 else f"{v:.2f}" if a >= 0.1 else f"{v:.3g}"
    return s.replace("-", "−")


# ============================================================ bland_altman
def bland_altman(p: Plot):
    o, c = p.o, p.computed
    df = p.frames["main"]
    x, y = df["mean"].to_numpy(dtype=float), df["diff"].to_numpy(dtype=float)
    col = p.color("Points")
    lw = p.num("line_width", 1.2)
    p.ref_lines()
    lines = [("Mean", c.get("bias"), c.get("bias_ci"), None),
             ("+1.96 SD", c.get("loa_hi"), c.get("loa_hi_ci"), (5, 3)),
             ("−1.96 SD", c.get("loa_lo"), c.get("loa_lo_ci"), (5, 3))]
    extent = [np.nanmin(y), np.nanmax(y)]
    soft = mix(p.ink, p.panel_bg, 0.25)
    fs = p.fonts["tick"] * 0.9
    room = 0.0
    for name, v, ci, pat in lines:
        if v is None or not np.isfinite(v):
            continue
        if o.get("show_ci", True) and ci and all(np.isfinite(ci)):
            p.shape("rect", 0, ci[0], 1, ci[1], xref="domain", fill=rgba(col if name == "Mean" else soft, 0.13))
            extent += [ci[0], ci[1]]
        p.hline(v, color=p.ink if name == "Mean" else soft, lw=lw, pattern=pat)
        extent.append(v)
        if o.get("show_line_labels", True):
            txt = f"{name}\n{_fmt(v)}"
            p.text(1.0, v, txt, size=fs, xref="domain", xanchor="left", xshift=5 * PT, align="left")
            room = max(room, p.measure(esc(txt), fs * PT)[0] + 5 * PT + 2)
    p.panel.extra_r = room
    st = point_style(o.get("point_shape") or "circle", col, p.num("point_size", 5.5), p.num("point_alpha", 0.85),
                     ink=p.ink)
    unit = "Ratio" if c.get("ratio") else ("Difference (% of mean)" if c.get("percent") else "Difference")
    p.scatter(x, y, st, note=False,
              hover=f"Mean of the two methods: %{{x:.4~g}}<br>{unit}: %{{y:.4~g}}<extra></extra>")
    p.num_axis("x", "x", data=(float(np.nanmin(x)), float(np.nanmax(x))), pad=0.06)
    p.num_axis("y", "y", data=(float(min(extent)), float(max(extent))), pad=0.08)
    p.axis_titles()


# ===================================================================== roc
def roc(p: Plot):
    o, c = p.o, p.computed
    df = p.frames["roc"]
    curves = c.get("curves") or []
    pct = bool(c.get("percent"))
    top = 100.0 if pct else 1.0
    lw = p.num("line_width", 1.8)
    names = df["name"].astype(str).to_numpy()
    if o.get("show_diagonal", True):
        p.line([0, top], [0, top], mix(p.ink, p.panel_bg, 0.55), max(0.8, lw * 0.5), pattern=(4, 3), z=Z_REF,
               note=False)
    p.ref_lines()
    f3 = ":.1f}%" if pct else ":.3f}"
    for cv in curves:
        name = str(cv["name"])
        m, col = names == name, p.color(name)
        f, t = df["fpr"].to_numpy(dtype=float)[m], df["tpr"].to_numpy(dtype=float)[m]
        if o.get("fill_area"):
            p.band(f, np.zeros(len(f)), t, col, 0.12, key=name)
        auc = f"<br>AUC = {cv['auc']:.3f}" if cv.get("auc") is not None else ""
        if cv.get("lo") is not None and cv.get("hi") is not None and auc:
            auc += f" (95% CI {cv['lo']:.3f} – {cv['hi']:.3f})"
        s = p.sty(name)
        glw, pat = s.get("line_width", lw), LINE_STYLES[s.get("line_style", "solid")]
        p.line(f, t, col, glw, z=Z_LINE, key=name, note=False, cliponaxis=False, pattern=pat,
               hover=f"<b>{esc(name)}</b><br>Sensitivity: %{{y{f3}<br>1 − Specificity: %{{x{f3}{auc}<extra></extra>")
        p.lg_line(cv.get("label") or name if o.get("show_auc", True) else name, col, glw, pat, key=name)
    p.num_axis("x", None, lo=0.0, hi=top, pad_lo=0.015, pad_hi=0.015)
    p.num_axis("y", None, lo=0.0, hi=top, pad_lo=0.015, pad_hi=0.015)
    p.panel.x.user_angle = True
    p.axis_titles()
    # ROC convention: square panel, legend in the empty lower-right corner
    p.panel.aspect = 1.0
    p.legend_auto = "inside_br"


# ================================================================= volcano
def volcano(p: Plot):
    o, c = p.o, p.computed
    df = p.frames["main"]
    x, y = df["x"].to_numpy(dtype=float), df["y"].to_numpy(dtype=float)
    status = df["status"].astype(str).to_numpy()
    counts = c.get("counts") or {}
    size, alpha = p.num("point_size", 3.5), p.num("point_alpha", 0.75)
    xlab = markup.html(p.labels.get("x") or "Effect")
    p.ref_lines()
    if o.get("show_thresholds", True):
        kw = dict(color=mix(p.ink, p.panel_bg, 0.45), lw=0.8, pattern=(4, 3))
        xt, yt = c.get("x_threshold"), c.get("y_threshold")
        if xt:
            p.vline(xt, **kw)
            p.vline(-xt, **kw)
        if yt is not None and np.isfinite(yt):
            p.hline(yt, **kw)
    labs = [("" if (l is None or l != l) else str(l)) for l in df["label"]] if "label" in df else [""] * len(x)
    with np.errstate(all="ignore"):
        pvals = np.power(10.0, -y)
    for z, key in enumerate(["Not significant", "Down", "Up"]):       # NS underneath
        m = status == key
        st = point_style("circle", p.color(key), size, alpha, ink=p.ink)
        if m.any():
            heads = [f"<b>{esc(l)}</b> · {key}" if l else f"<b>{key}</b>" for l in np.asarray(labs, dtype=object)[m]]
            p.scatter(x[m], y[m], st, z=Z_POINT + z * 0.1, key=key, text=heads, customdata=[fmt(v, 3) for v in pvals[m]],
                      hover=f"%{{text}}<br>{xlab}: %{{x:.3~g}}<br>P = %{{customdata}}<extra></extra>")
    for key in ["Down", "Not significant", "Up"]:
        n = counts.get(key, int((status == key).sum()))
        p.lg_point(f"{key} ({n})", point_style("circle", p.color(key), max(size, 5), 1.0, ink=p.ink), key=key)
    p.legend_auto = "right"
    labelled = any(labs)
    if labelled:
        p.label_points(x, y, labs, float(o.get("label_size") or p.fonts["tick"] * 0.82), radius_pt=size / 2,
                       color=p.ink)
    p.num_axis("x", "x", data=(float(np.nanmin(x)), float(np.nanmax(x))), pad=0.06, symmetric=True)
    p.num_axis("y", "y", data=(0.0, float(np.nanmax(y)) or 1.0), zero=True, pad=0.07,
               pad_hi=0.14 if labelled else None)                  # head-room for labels above the top hits
    p.axis_titles()


# ================================================================== forest
def forest(p: Plot):
    o, c = p.o, p.computed
    df = p.frames["main"]
    labels = [str(l) for l in df["label"]]
    n = len(labels)
    est = df["est"].to_numpy(dtype=float)
    lo, hi = df["lo"].to_numpy(dtype=float), df["hi"].to_numpy(dtype=float)
    is_log = (o.get("x_scale") or "linear") in ("log10", "log2")
    if is_log:
        est, lo, hi = (np.where(a > 0, a, np.nan) for a in (est, lo, hi))
    col = p.color("Estimate")
    lw = p.num("line_width", 1.4)
    rows = np.arange(n, dtype=float)
    xlab = markup.html(p.labels.get("x") or "Estimate")
    ref = c.get("ref_line")
    try:
        ref = float(ref) if ref is not None else None
    except (TypeError, ValueError):
        ref = None
    if ref is not None and np.isfinite(ref) and not (is_log and ref <= 0):
        p.vline(ref, color=mix(p.ink, p.panel_bg, 0.35), lw=max(0.8, float(p.theme.get("axis_width") or 0.8) * 0.8))
    else:
        ref = None
    p.ref_lines()
    ok = np.isfinite(lo) & np.isfinite(hi)
    if ok.any():
        p.segments(lo[ok], rows[ok], hi[ok], rows[ok], col, lw, z=Z_LINE, key="Estimate", note=False)
        cap = p.num("error_cap", 0)
        if cap > 0:
            st = {"symbol": "line-ns", "d": cap, "fc": col, "ec": col, "lw": lw, "alpha": 1.0}
            p.scatter(np.concatenate([lo[ok], hi[ok]]), np.concatenate([rows[ok], rows[ok]]), st, z=Z_LINE,
                      key="Estimate", note=False)
    st = point_style(o.get("point_shape") or "square", col, p.num("point_size", 7), 1.0, ink=p.ink)
    texts = [f"<b>{esc(l)}</b><br>{xlab}: {fmt(e)}" + (f"<br>95% CI: {fmt(a)} – {fmt(b)}" if np.isfinite(a) and np.isfinite(b) else "")
             for l, e, a, b in zip(labels, est, lo, hi)]
    p.scatter(est, rows, st, key="Estimate", note=False, hovertext=texts, hover="%{hovertext}<extra></extra>")
    ay = p.cat_axis(labels, which="y", pad=0.6, invert=True)
    ay.show_ticks = ay.grid_ok = False
    ay.label_pad = 3.0
    allv = np.concatenate([est, lo, hi, [ref] if ref is not None else []]).astype(float)
    allv = allv[np.isfinite(allv)]
    data = (float(allv.min()), float(allv.max())) if len(allv) else None
    p.num_axis("x", "x", data=data, pad=0.06)
    if c.get("show_text", True) and "text" in df:
        fs = p.fonts["tick"]
        room = 0.0
        for i, t in enumerate(df["text"]):
            if t:
                p.text(1.0, i, str(t), size=fs, xref="domain", xanchor="left", xshift=9 * PT)
                room = max(room, p.measure(esc(t), fs * PT)[0] + 9 * PT + 2)
        p.panel.extra_r = room
    p.panel.x.title, p.panel.y.title = p.labels.get("x", ""), p.labels.get("y", "")


# =============================================================== waterfall
def waterfall(p: Plot):
    o, c = p.o, p.computed
    df = p.frames["main"]
    labels = tidy_labels(df["label"])
    v = df["value"].to_numpy(dtype=float)
    grp = df["group"].astype(str).to_numpy()
    groups = [str(g) for g in (c.get("groups") or [])]
    n = len(v)
    alpha, outline = p.num("fill_alpha", 1.0), o.get("outline") or "match"
    lw = p.num("outline_width", 1.0) if outline != "none" else 0.0
    lw = min(lw, max(p.W * 72 / max(n, 1) / 8, 0.2))                   # thin outlines for many bars
    colors = [p.color(g) for g in grp]
    ylab = p.value_label()
    p.ref_lines(categorical=True)
    multi = bool(c.get("has_group")) and len(groups) > 1
    hover = [f"<b>{esc(l)}</b>" + (f" · {esc(g)}" if multi else "") + f"<br>{ylab}: {fmt(val)}"
             for l, g, val in zip(labels, grp, v)]
    p.bars(np.arange(n), v, p.num("bar_width", 0.85), colors=colors, alpha=alpha,
           edge=[edge_color(outline, k, p.ink) for k in colors], lw=lw, z=Z_FILL, keys=list(grp), hovertext=hover)
    if np.nanmin(v) < 0:
        p.hline(0, color=p.axis_color, lw=max(float(p.theme.get("axis_width") or 0.8), 0.6), layer="above")
    ax = p.cat_axis(labels, which="x", pad=0.7)
    if not c.get("show_labels"):
        ax.show_labels = ax.show_ticks = False
        ax.lo, ax.hi = -0.7, n - 0.3
    ax.grid_ok = False
    p.num_axis("y", "y", zero=True, pad=0.06)
    for g in groups:
        k = p.color(g)
        p.lg_patch(g, k, alpha, ec=edge_color(outline, k, p.ink) if lw > 0 else "none", lw=min(lw, 1.5))
    p.legend_auto = "right" if multi else "none"
    p.panel.x.title, p.panel.y.title = p.labels.get("x", ""), p.labels.get("y", "")


DRAWERS = {"bland_altman": bland_altman, "roc": roc, "volcano": volcano, "forest": forest, "waterfall": waterfall}
