"""Heat maps (also used for correlation matrices)."""
from __future__ import annotations

import numpy as np

from .base import PT, Plot, Z_FILL, Z_LINE, esc, fmt

MAX_CELL_TEXTS = 4000


def heatmap(p: Plot):
    o, c = p.o, p.computed
    pn = p.panel
    rows, cols = [str(r) for r in c.get("rows", [])], [str(v) for v in c.get("cols", [])]
    nr, nc = len(rows), len(cols)
    vals = np.array([[np.nan if v is None else v for v in row] for row in c.get("values", [])], dtype=float)
    vals = vals.reshape(nr, nc) if vals.size == nr * nc else np.full((nr, nc), np.nan)
    text = c.get("text") or []
    vmin, vmax = float(c.get("vmin", 0.0)), float(c.get("vmax", 1.0))
    if not vmax > vmin:
        vmin, vmax = vmin - 0.5, vmin + 0.5
    stops = o.get("_colormap") or ["#440154", "#21918C", "#FDE725"]
    if len(stops) == 1:
        stops = stops * 2
    scale = [[i / (len(stops) - 1), s] for i, s in enumerate(stops)]
    label = c.get("legend_label") or "Value"
    finite = np.isfinite(vals)
    cell_text = [[(str(text[i][j]).replace("\n", "<br>") if i < len(text) and j < len(text[i]) and text[i][j]
                   and finite[i, j] else "") for j in range(nc)] for i in range(nr)]
    has_text = nr * nc <= MAX_CELL_TEXTS and any(any(r) for r in cell_text)
    # hover: row, column, value
    custom = [[[esc(rows[i]), esc(cols[j]), fmt(vals[i, j])] for j in range(nc)] for i in range(nr)]
    tr = {"type": "heatmap", "x": list(range(nc)), "y": list(range(nr)),
          "z": [[(float(v) if np.isfinite(v) else None) for v in row] for row in vals],
          "zmin": vmin, "zmax": vmax, "colorscale": scale, "hoverongaps": False, "customdata": custom,
          "hovertemplate": "<b>%{customdata[0]}</b> × <b>%{customdata[1]}</b><br>" + esc(label)
                           + ": %{customdata[2]}<extra></extra>",
          "showscale": bool(o.get("show_colorbar", True))}
    if has_text:
        tr.update(text=cell_text, texttemplate="%{text}")
    p.add(tr, Z_FILL)
    border = o.get("cell_border") or "white"
    bcol = {"white": p.panel_bg, "gray": "#9A9A9A", "black": p.ink}.get(border)

    # axes: categories on both sides, first row on top, no frame
    ax = p.cat_axis(cols, which="x", pad=0.5)
    ay = p.cat_axis(rows, which="y", pad=0.5, invert=True)
    for a in (ax, ay):
        a.show_ticks = a.show_line = a.grid_ok = False
        a.label_pad = 3.0
    ax.title, ay.title = p.labels.get("x", ""), p.labels.get("y", "")
    # ---- clustered heat map: annotation strip and row dendrogram at the right of the cells, column
    # dendrogram above them — drawn inside the same panel, whose axes are extended by the room they need
    row_tree, col_tree, annot = p.frames.get("row_tree"), p.frames.get("col_tree"), p.frames.get("annotation")
    has_rt = row_tree is not None and len(row_tree) > 0 and nr > 1
    has_ct = col_tree is not None and len(col_tree) > 0 and nc > 1
    has_an = annot is not None and len(annot) > 0 and nr > 0
    tree_px = float(np.clip(p.num("dendrogram_size", 0.45), 0.05, 4.0)) * 96
    strip_px, gap_px = 0.11 * 96, 0.03 * 96
    need_x = (strip_px + gap_px if has_an else 0.0) + (tree_px + gap_px if has_rt else 0.0)
    need_y = tree_px + gap_px if has_ct else 0.0
    ext = {"x": 0.0, "y": 0.0, "kx": 1.0, "ky": 1.0}     # extra axis length (cells) and the share actually given
    square = bool(o.get("square")) and nr and nc
    if square and not (need_x or need_y):
        pn.aspect = nr / nc
    if need_x or need_y:
        def extend():
            l, b, r, t = pn.rect
            w, h = r - l, t - b
            gx, gy = min(need_x, 0.4 * w), min(need_y, 0.4 * h)
            ext["kx"], ext["ky"] = (gx / need_x if need_x else 1.0), (gy / need_y if need_y else 1.0)
            if square:
                cell = max(min((w - gx) / nc, (h - gy) / nr), 1.0)
                pn.aspect = (nr * cell + gy) / (nc * cell + gx)
                ext["x"], ext["y"] = gx / cell, gy / cell
            else:
                ext["x"], ext["y"] = nc * gx / max(w - gx, 1.0), nr * gy / max(h - gy, 1.0)
            ax.hi = nc - 0.5 + ext["x"]
            ay.hi = -0.5 - ext["y"]
        p.hooks[1].append(extend)

        def margins():
            cw, ch = pn.w / (nc + ext["x"]), pn.h / (nr + ext["y"])
            x = nc - 0.5
            tree_lw = max(0.6, min(float(p.theme.get("axis_width") or 0.8), 1.2))
            flip, p.flip = p.flip, False
            try:
                if has_an:
                    x += gap_px * ext["kx"] / cw
                    sw = strip_px * ext["kx"] / cw
                    where = {str(r_): i for i, r_ in enumerate(rows)}
                    by_cat: dict = {}
                    for r_, cat in zip(annot["row"].astype(str), annot["category"].astype(object)):
                        i = where.get(r_)
                        if i is not None and cat is not None and cat == cat:
                            by_cat.setdefault(str(cat), []).append(i)
                    for cat, idx in by_cat.items():
                        xs_, ys_ = [], []
                        for i in idx:
                            xs_ += [x, x + sw, x + sw, x, x, None]
                            ys_ += [i - 0.5, i - 0.5, i + 0.5, i + 0.5, i - 0.5, None]
                        p.add({"type": "scatter", "mode": "lines", "x": xs_[:-1], "y": ys_[:-1], "fill": "toself",
                               "fillcolor": p.color(cat), "line": {"width": 0, "color": p.color(cat)},
                               "hoveron": "fills", "hoverinfo": "text",
                               "text": f"{esc(c.get('annotation_label') or '')}: <b>{esc(cat)}</b>"}, Z_FILL, key=cat)
                    x += sw
                if has_rt:
                    x += gap_px * ext["kx"] / cw
                    depth = max(nc - 0.5 + ext["x"] - x, 0.0) * 0.97      # lines are clipped at the panel edge
                    t_ = row_tree[["pos0", "h0", "pos1", "h1"]].to_numpy(dtype=float)
                    p.segments(x + t_[:, 1] * depth, t_[:, 0], x + t_[:, 3] * depth, t_[:, 2], p.ink, tree_lw,
                               z=Z_LINE, note=False)
                if has_ct:
                    y0 = -0.5 - gap_px * ext["ky"] / ch
                    depth = max(y0 + 0.5 + ext["y"], 0.0) * 0.97
                    t_ = col_tree[["pos0", "h0", "pos1", "h1"]].to_numpy(dtype=float)
                    p.segments(t_[:, 0], y0 - t_[:, 1] * depth, t_[:, 2], y0 - t_[:, 3] * depth, p.ink, tree_lw,
                               z=Z_LINE, note=False)
            finally:
                p.flip = flip
        p.hooks[2].append(margins)
    if has_an:
        for name in [str(v) for v in c.get("annotation_levels") or []]:
            p.lg_patch(name, p.color(name), key=name)
        p.labels = dict(p.labels, legend=str(c.get("annotation_label") or ""))
        p.legend_auto = "right"

    # colour bar: reserve room right of the cells
    bar_w, bar_gap = 0.13 * 96, 0.14 * 96
    if tr["showscale"]:
        tick_fs = p.fpx["tick"] * 0.9
        tick_w = max(p.measure(fmt(v, 3), tick_fs)[0] for v in (vmin, vmax, (vmin + vmax) / 2)) + 8
        pn.extra_r = bar_gap + bar_w + tick_w + 6 + (p.fpx["legend"] * 1.35 if label else 0)

    def fit():
        """Needs the final cell size: borders, label size, colour bar position."""
        l, b, r, t = pn.rect
        cw, ch = (r - l) / max(nc + ext["x"], 1), (t - b) / max(nr + ext["y"], 1)
        if bcol:
            g = float(np.clip(min(cw, ch) / 14 / PT, 0.0, 1.0)) * PT
            if border == "white":
                tr.update(xgap=round(g, 2), ygap=round(g, 2))
            elif g > 0.05:                           # outline every non-empty cell
                C0, V0, C1, V1 = [], [], [], []
                for i in range(nr + 1):              # horizontal edges: runs of cells that touch the edge
                    for j in range(nc):
                        if (i < nr and finite[i, j]) or (i > 0 and finite[i - 1, j]):
                            C0.append(j - 0.5); C1.append(j + 0.5); V0.append(i - 0.5); V1.append(i - 0.5)
                for j in range(nc + 1):
                    for i in range(nr):
                        if (j < nc and finite[i, j]) or (j > 0 and finite[i, j - 1]):
                            C0.append(j - 0.5); C1.append(j - 0.5); V0.append(i - 0.5); V1.append(i + 0.5)
                flip, p.flip = p.flip, False
                p.segments(C0, V0, C1, V1, bcol, g / PT, z=Z_LINE, note=False)
                p.flip = flip
        if has_text:
            fixed = o.get("value_size")
            if fixed:
                fs = float(fixed) * PT
            else:
                flat = [t_ for r_ in cell_text for t_ in r_ if t_]
                longest = max(max(len(s) for s in t_.split("<br>")) for t_ in flat)
                lines = max(t_.count("<br>") + 1 for t_ in flat)
                fs = min(p.fpx["tick"] * 0.9, cw / (0.62 * longest + 0.6), ch / (1.25 * lines))
            if fs >= 3.5 * PT or fixed:
                tr["textfont"] = {"size": round(max(fs, 1.0), 2)}
            else:                                    # too small to read: hover still shows the values
                tr.pop("text", None); tr.pop("texttemplate", None)
        if tr["showscale"]:
            cells_h = ch * nr
            h = min(cells_h, 2.6 * 96)
            tr["colorbar"] = {
                "x": (r + bar_gap) / p.fw, "xanchor": "left", "y": (b + cells_h / 2) / p.fh, "yanchor": "middle",
                "thickness": round(bar_w, 1), "len": round(h, 1), "lenmode": "pixels", "thicknessmode": "pixels",
                "outlinewidth": 0, "ticks": "outside", "ticklen": 3, "tickwidth": 0.8, "tickcolor": p.axis_color,
                "tickfont": {"size": round(p.fpx["tick"] * 0.9, 2), "color": p.ink}, "xpad": 0, "ypad": 0,
                "title": {"text": esc(label), "side": "right",
                          "font": {"size": round(p.fpx["legend"], 2), "color": p.ink}}}
    p.hooks[2].append(fit)


DRAWERS = {"heatmap": heatmap}
