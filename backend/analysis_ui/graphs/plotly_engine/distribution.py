"""Distribution graphs: histogram, density (overlay / ridgeline), QQ, ECDF."""
from __future__ import annotations

import numpy as np

from .. import markup
from .base import (LINE_STYLES, Plot, Z_BAND, Z_FILL, Z_LINE, Z_POINT, darken, esc, fmt, hatch, luminance,
                   point_style)


def _groups(p: Plot, frame, col: str = "group") -> list[str]:
    return [str(g) for g in (p.computed.get("groups") or frame[col].astype(str).unique())]


# =============================================================== histogram
def histogram(p: Plot):
    o = p.o
    bins = p.frames["bins"]
    groups = _groups(p, bins)
    curve, main = p.frames.get("curve"), p.frames.get("main")
    style = o.get("hist_style") or "overlay"
    if len(groups) < 2:
        style = "overlay"
    alpha = p.num("fill_alpha", 0.6)
    outline = o.get("outline") or "white"
    lw_curve = p.num("line_width", 1.5)
    bgrp = bins["group"].astype(str).to_numpy()
    left, right = bins["left"].to_numpy(dtype=float), bins["right"].to_numpy(dtype=float)
    height = bins["height"].to_numpy(dtype=float)
    nb = max(int((bgrp == groups[0]).sum()), 1)
    edge_lw = 0.0 if outline == "none" else float(np.clip(p.W * 72 / nb / 9, 0.25, 0.8))
    if style == "dodge":
        edge_lw = min(edge_lw, float(np.clip(p.W * 72 / nb / len(groups) / 6, 0.15, 0.8)))
    stat = {"count": "Count", "percent": "Percent", "density": "Density"}.get(p.computed.get("stat"), "Count")
    xlab = markup.html(p.labels.get("x") or "Value")

    def edge(col):
        return {"white": p.panel_bg, "match": col, "black": p.ink}.get(outline, "none")

    # one panel per group for "facet", otherwise everything in the main panel
    first = p.panel
    panels = {g: first for g in groups}
    if style == "facet":
        for g in groups[1:]:
            panels[g] = p.new_panel()
    for pn in dict.fromkeys(panels.values()):
        p.panel = pn
        p.ref_lines()

    y_top = 0.0
    stack_base = np.zeros(nb)
    for j, g in enumerate(groups):
        p.panel = panels[g]
        col = p.color(g)
        m = bgrp == g
        l, r, h = left[m], right[m], np.nan_to_num(height[m])
        w = r - l
        texts = [f"<b>{esc(g)}</b><br>{xlab}: {fmt(a)} – {fmt(b)}<br>{stat}: {fmt(v)}" for a, b, v in zip(l, r, h)]
        kw = dict(colors=[col] * len(h), alpha=alpha, edge=[edge(col)] * len(h), lw=edge_lw, z=Z_FILL + j * 0.01,
                  keys=[g] * len(h), hovertext=texts)
        s = p.sty(g)
        if s:
            kw["styles"] = [{"alpha": 0.0 if s.get("open") else alpha, "dash": None,
                             "ec": s["edge"] if s.get("open") else edge(col),
                             "lw": max(edge_lw, 0.9) if s.get("open") else edge_lw,
                             "hatch": s.get("pattern"), "hatch_color": s.get("hatch")}] * len(h)
        flip, p.flip = p.flip, False
        if style == "stack" and len(h) == nb:
            p.bars(l + w / 2, stack_base + h, w, base=stack_base, **kw)
            stack_base = stack_base + h
            y_top = max(y_top, float(stack_base.max(initial=0)))
        elif style == "dodge":
            p.bars(l + w * (j + 0.5) / len(groups), h, w / len(groups), **kw)
            y_top = max(y_top, float(h.max(initial=0)))
        else:
            p.bars(l + w / 2, h, w, **kw)
            y_top = max(y_top, float(h.max(initial=0)))
        p.flip = flip
        if curve is not None and len(curve):
            cv = curve[curve["group"].astype(str) == g]
            kinds = list(dict.fromkeys(cv["kind"].astype(str)))
            for kind in kinds:
                c = cv[cv["kind"].astype(str) == kind]
                dashed = kind == "normal" and "kde" in kinds
                name = "Normal curve" if kind == "normal" else "Density curve"
                p.line(c["x"].to_numpy(dtype=float), c["y"].to_numpy(dtype=float),
                       darken(col, 0.25) if alpha > 0.3 else col, lw_curve, pattern=(4, 2) if dashed else None,
                       z=Z_LINE + 1, key=g, note=False,
                       hover=f"<b>{esc(g)}</b> · {name}<br>{xlab}: %{{x:.4~g}}<br>{stat}: %{{y:.4~g}}<extra></extra>")
                y_top = max(y_top, float(np.nanmax(c["y"].to_numpy(dtype=float), initial=0)))
        if o.get("show_rug") and main is not None:
            p.rug(main.loc[main["group"].astype(str) == g, "value"], col, "x", 0.03, key=g)
        if style == "facet":
            p.text(0.985, 0.93, g, bold=True, xref="domain", yref="domain", xanchor="right", yanchor="top",
                   color=darken(col, 0.25) if luminance(p.panel_bg) > 0.5 else col)
        ec, lw_edge = (edge(col), 0.8) if outline in ("match", "black") else ("none", 0.0)
        if s.get("open"):
            ec, lw_edge = s["edge"], 1.0
        p.lg_patch(g, col, 0.0 if s.get("open") else alpha, ec=ec, lw=lw_edge,
                   fill_pattern=hatch(s["pattern"], s["hatch"]) if s.get("pattern") else None)

    lo_x, hi_x = float(np.nanmin(left)), float(np.nanmax(right))
    plist = list(dict.fromkeys(panels.values()))
    for pn in plist:
        p.num_axis("x", "x", data=(lo_x, hi_x), pad=0.03, panel=pn)
        p.num_axis("y", "y", data=(0.0, y_top or 1.0), zero=True, pad=0.06, panel=pn)
    p.panel = first
    if style == "facet":                             # panels stacked vertically, first group on top, shared axes
        for pn in plist[:-1]:
            pn.x.show_labels = False
        p.grid = {"panels": plist, "ncols": 1, "nrows": len(plist), "share": {"x": True, "y": True}, "vpad": 0.75}
        p._share_axes()
        p._sup = {"x": p.labels.get("x", ""), "y": p.labels.get("y", "")}
        p.legend_auto = "none"
    else:
        p.axis_titles()


# ================================================================= density
def density(p: Plot):
    o = p.o
    dens = p.frames["density"]
    groups = _groups(p, dens)
    main = p.frames.get("main")
    alpha, lw = p.num("fill_alpha", 0.35), p.num("line_width", 1.5)
    dgrp = dens["group"].astype(str).to_numpy()
    X, Y = dens["x"].to_numpy(dtype=float), np.nan_to_num(dens["y"].to_numpy(dtype=float))
    ridge = (p.computed.get("style") or o.get("density_style")) == "ridgeline"
    xlab = markup.html(p.labels.get("x") or "Value")
    p.ref_lines()
    if not ridge:
        for j, g in enumerate(groups):
            m, col = dgrp == g, p.color(g)
            s = p.sty(g)
            glw, pat = s.get("line_width", lw), LINE_STYLES[s.get("line_style", "solid")]
            if alpha > 0:
                p.band(X[m], np.zeros(int(m.sum())), Y[m], col, alpha, z=Z_BAND + j * 0.01, key=g)
            p.line(X[m], Y[m], col, glw, z=Z_LINE, key=g, note=False, pattern=pat,
                   hover=f"<b>{esc(g)}</b><br>{xlab}: %{{x:.4~g}}<br>Density: %{{y:.4~g}}<extra></extra>")
            if o.get("show_rug") and main is not None:
                p.rug(main.loc[main["group"].astype(str) == g, "value"], col, "x", 0.03, key=g)
            p.lg_patch(g, col, max(alpha, 0.25), ec=col, lw=min(lw, 1.5))
        p.num_axis("x", "x", data=(float(X.min()), float(X.max())), pad=0.0)
        p.num_axis("y", "y", data=(0.0, float(Y.max()) or 1.0), zero=True, pad=0.05)
        p.axis_titles()
        return
    # ridgeline: one row per group, first group on top, rows overlap by ``ridge_overlap``
    n = len(groups)
    overlap = p.num("ridge_overlap", 1.5)
    k = overlap / (float(Y.max()) or 1.0)
    for j, g in enumerate(groups):
        m, col = dgrp == g, p.color(g)
        base = float(n - 1 - j)
        x, y = X[m], base + Y[m] * k
        z = Z_FILL + j * 0.1                         # lower rows in front of the rows above
        b = np.full(len(x), base)
        p.band(x, b, y, p.panel_bg, 1.0, z=z, key=g)
        p.band(x, b, y, col, alpha, z=z + 0.01, key=g)
        edge = darken(col, 0.15)
        s = p.sty(g)
        p.line(x, y, edge, s.get("line_width", lw), z=z + 0.02, key=g, note=False, customdata=Y[m].tolist(),
               pattern=LINE_STYLES[s.get("line_style", "solid")],
               hover=f"<b>{esc(g)}</b><br>{xlab}: %{{x:.4~g}}<br>Density: %{{customdata:.4~g}}<extra></extra>")
        p.line([x.min(), x.max()], [base, base], edge, max(lw * 0.5, 0.6), z=z + 0.02, key=g, note=False)
        if o.get("show_rug") and main is not None:
            p.rug(main.loc[main["group"].astype(str) == g, "value"], col, "x", -0.07 / (n - 1 + overlap * 1.04 + 0.12),
                  at=base, alpha=0.7, key=g)
        p.lg_patch(g, col, alpha)
    p.legend_auto = "none"
    p.num_axis("x", "x", data=(float(X.min()), float(X.max())), pad=0.0)
    ax = p.cat_axis(groups[::-1], which="y", invert=False)
    ax.lo, ax.hi = (-0.12 if o.get("show_rug") else -0.04), n - 1 + overlap * 1.04
    ax.show_ticks = ax.show_line = ax.grid_ok = False
    p.axis_titles()


# ====================================================================== qq
def qq(p: Plot):
    o = p.o
    df, lines = p.frames["qq"], p.frames.get("line")
    groups = _groups(p, df)
    p.ref_lines()
    g_col = df["group"].astype(str).to_numpy()
    T, S = df["theoretical"].to_numpy(dtype=float), df["sample"].to_numpy(dtype=float)
    lw = p.num("line_width", 1.2)
    span = np.array([T.min(), T.max()]) + np.array([-0.15, 0.15]) * (np.ptp(T) or 1.0) * 0.3
    for g in groups:
        m, col = g_col == g, p.color(g)
        st = point_style(o.get("point_shape") or "circle", col, p.num("point_size", 5), p.num("point_alpha", 0.85),
                         ink=p.ink)
        if o.get("show_line", True) and lines is not None:
            row = lines[lines["group"].astype(str) == g]
            if len(row):
                s, i = float(row["slope"].iloc[0]), float(row["intercept"].iloc[0])
                if np.isfinite(s) and np.isfinite(i):
                    p.line(span, i + s * span, col if len(groups) > 1 else p.ink, lw, alpha=0.9, z=Z_LINE, key=g,
                           pattern=None if len(groups) > 1 else (5, 2.5), note=False)
        p.scatter(T[m], S[m], st, z=Z_POINT, key=g, note=False,
                  hover=f"<b>{esc(g)}</b><br>Theoretical quantile: %{{x:.3f}}<br>Sample value: %{{y:.4~g}}<extra></extra>")
        p.lg_point(g, point_style(o.get("point_shape") or "circle", col, min(p.num("point_size", 5), 9), 1.0, ink=p.ink))
    p.num_axis("x", "x", data=(float(T.min()), float(T.max())), pad=0.06)
    p.num_axis("y", "y", data=(float(np.nanmin(S)), float(np.nanmax(S))), pad=0.06)
    p.axis_titles()


# ==================================================================== ecdf
def ecdf(p: Plot):
    df = p.frames["ecdf"]
    groups = _groups(p, df)
    p.ref_lines()
    g_col = df["group"].astype(str).to_numpy()
    X, Y = df["x"].to_numpy(dtype=float), df["y"].to_numpy(dtype=float)
    lw = p.num("line_width", 1.6)
    pct = bool(p.computed.get("percent"))
    top = 100.0 if pct else 1.0
    xlab = markup.html(p.labels.get("x") or "Value")
    for g in groups:
        m, col = g_col == g, p.color(g)
        s = p.sty(g)
        glw, pat = s.get("line_width", lw), LINE_STYLES[s.get("line_style", "solid")]
        p.line(X[m], Y[m], col, glw, z=Z_LINE, key=g, shape="hv", note=False, pattern=pat,
               hover=f"<b>{esc(g)}</b><br>{xlab} ≤ %{{x:.4~g}}<br>"
                     + ("%{y:.1f}% of values" if pct else "Fraction of values: %{y:.3f}") + "<extra></extra>")
        p.lg_line(g, col, glw, pat)
    p.num_axis("x", "x", data=(float(np.nanmin(X)), float(np.nanmax(X))), pad=0.04)
    p.num_axis("y", "y", data=(0.0, top), lo=0.0, hi=top, pad_hi=0.03)
    p.axis_titles()


DRAWERS = {"histogram": histogram, "density": density, "qq": qq, "ecdf": ecdf}
