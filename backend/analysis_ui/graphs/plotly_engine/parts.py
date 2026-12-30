"""Parts of a whole: pie / donut and frequency bar charts."""
from __future__ import annotations

import numpy as np

from .base import PT, Plot, Z_FILL, contrast_text, esc, fmt
from .categorical import Cell, _legend, body_style, edge_color


# ===================================================================== pie
def pie(p: Plot):
    """One ``pie`` trace: Plotly fits the labels itself (inside labels that do
    not fit their slice move outside) and its legend entries toggle slices."""
    o = p.o
    sl = p.frames["slices"]
    names = [str(v) for v in sl["label"]]
    values = sl["value"].to_numpy(dtype=float)
    texts = [str(t) if t is not None else "" for t in sl["text"]] if "text" in sl else [""] * len(names)
    hole = float(np.clip(p.num("hole", 0.0), 0.0, 0.95))
    gap = p.num("slice_gap", 1.0) if len(names) > 1 else 0.0
    outside = (o.get("label_position") or "inside") == "outside"
    fs = p.fpx["tick"]
    pn = p.panel
    pn.polar = True
    pn.aspect = 1.0
    p.title_span = "rect"
    any_text = any(texts)
    labels = [esc(t) for t in texts]
    tr = {"type": "pie", "labels": [esc(n) for n in names], "values": values.tolist(), "sort": False,
          "direction": "clockwise", "rotation": (90.0 - p.num("start_angle", 90.0)) % 360, "hole": hole,
          "marker": {"colors": [p.color(n) for n in names], "line": {"color": p.bg, "width": round(gap * PT, 2)}},
          "text": labels, "textinfo": "text" if any_text else "none",
          "textposition": "outside" if outside else "auto", "textfont": {"size": round(fs, 2)},
          "outsidetextfont": {"size": round(fs, 2), "color": p.ink}, "insidetextorientation": "horizontal",
          "hovertemplate": "<b>%{label}</b><br>%{value} of " + fmt(p.computed.get("total", values.sum()))
                           + "<br>%{percent}<extra></extra>",
          "automargin": False, "showlegend": True, "pull": 0}
    p.add(tr, Z_FILL)
    p.pie_trace = tr
    named = (o.get("slice_labels") or "percent") in ("label", "label_percent", "label_value")
    for n in names:                                  # only to size the legend strip; the pie makes its own entries
        p.legend_items.append({"name": esc(n), "_pie": True})
    p.legend_auto = "none" if named else "right"

    def place():
        """Put the pie in the largest centred square; leave room for outside labels."""
        l, b, r, t = pn.rect
        mx = my = 0.0
        if any_text:
            sizes = [p.measure(t_, fs) for t_ in labels if t_]
            wide, high = max(s[0] for s in sizes), max(s[1] for s in sizes)
            small = values / values.sum() < 0.08
            if outside or small.any():
                mx, my = wide + 0.5 * fs, high * 0.8 + 2
                if not outside:                       # only a few small slices move out
                    mx, my = mx * 0.8, my * 0.6
        side = max(min(r - l - 2 * mx, t - b - 2 * my), 0.35 * min(r - l, t - b), 20.0)
        cx, cy = (l + r) / 2, (b + t) / 2
        tr["domain"] = {"x": [(cx - side / 2) / p.fw, (cx + side / 2) / p.fw],
                        "y": [(cy - side / 2) / p.fh, (cy + side / 2) / p.fh]}
    p.hooks[2].append(place)


# =============================================================== count_bar
def count_bar(p: Plot):
    o = p.o
    df = p.frames["counts"]
    xs = [str(v) for v in p.computed.get("x_levels", [])]
    gs = [str(v) for v in p.computed.get("groups", [])]
    has_group = bool(p.computed.get("has_group"))
    position = p.computed.get("position") or "dodge"
    col_name = "pct" if p.computed.get("value") == "pct" else "count"
    alpha, outline, olw = p.num("fill_alpha", 1.0), o.get("outline") or "match", p.num("outline_width", 1.0)
    bw = p.num("bar_width", 0.75)
    p.ref_lines(categorical=True)
    xi = {x: i for i, x in enumerate(xs)}
    gi = {g: j for j, g in enumerate(gs)}
    X = df["x"].astype(str).to_numpy()
    G = df["group"].astype(str).to_numpy()
    V = np.nan_to_num(df[col_name].to_numpy(dtype=float))
    CNT, PCT = df["count"].to_numpy(dtype=float), df["pct"].to_numpy(dtype=float)
    T = [str(t) if t is not None else "" for t in df["text"]] if "text" in df else [""] * len(df)
    ng = len(gs) if has_group else 1
    stacked = position in ("stack", "fill") and has_group
    pos, base, width = np.zeros(len(df)), np.zeros(len(df)), np.zeros(len(df))
    acc: dict = {}
    order = np.lexsort((np.array([gi.get(g, 0) for g in G]), np.array([xi.get(x, 0) for x in X])))
    for k in order:
        i = xi.get(X[k], 0)
        if stacked:
            pos[k], width[k], base[k] = i, bw, acc.get(i, 0.0)
            acc[i] = base[k] + V[k]
        elif has_group:
            pos[k], width[k] = i + (gi.get(G[k], 0) - (ng - 1) / 2) * bw / ng, bw / ng
        else:
            pos[k], width[k] = i, bw
    colors = [p.color(g) for g in G]
    lw = olw if outline != "none" else 0.0
    of = " of this category" if has_group else " of all"
    hover = [(f"<b>{esc(G[k])}</b> · {esc(X[k])}" if has_group else f"<b>{esc(X[k])}</b>")
             + f"<br>Count: {fmt(CNT[k])}<br>{fmt(PCT[k], 3)}%{of}" for k in range(len(df))]
    styles = None
    if p.series:
        styles = [body_style(p, Cell(float(pos[k]), 1.0, str(G[k]), colors[k], np.array([])), alpha, outline, olw)
                  for k in range(len(df))]
    p.bars(pos, base + V, width, base=base, colors=colors, alpha=alpha,
           edge=[edge_color(outline, c, p.ink) for c in colors], lw=lw, keys=list(G), hovertext=hover, styles=styles)
    has_text = any(T)
    if has_text:
        fs = p.fonts["tick"] * 0.9
        total = float((base + V).max()) or 1.0
        for k in range(len(df)):
            if not T[k]:
                continue
            if stacked:
                if V[k] < total * 0.055:             # segment too thin for a label
                    continue
                x, y = p.xy(pos[k], base[k] + V[k] / 2)
                p.text(x, y, T[k], size=fs, color=contrast_text(colors[k]) if alpha > 0.5 else p.ink)
            else:
                x, y = p.xy(pos[k], V[k])
                p.text(x, y, T[k], size=fs, xanchor="left" if p.flip else "center",
                       yanchor="middle" if p.flip else "bottom", xshift=3 * PT if p.flip else 0,
                       yshift=0 if p.flip else 1 * PT)
    _legend(p, gs, "patch", alpha=alpha, outline=outline, outline_width=olw)
    if not has_group:
        p.legend_auto = "none"
    p.cat_axis(xs)
    if position == "fill" and has_group:
        p.value_axis(zero=True, lo=0.0, hi=100.0)
    else:
        p.value_axis(zero=True, pad=0.1 if (has_text and not stacked) else 0.05)
    p.axis_titles()


DRAWERS = {"pie": pie, "count_bar": count_bar}
