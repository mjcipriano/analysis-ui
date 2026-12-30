"""Synergy surface, spider plot and swimmer plot (ports of ``graphs/mpl/drug.py``).
The synergy heat map uses the ordinary heat-map drawer."""
from __future__ import annotations

import numpy as np

from .base import PT, Plot, Z_FILL, Z_LINE, Z_POINT, Z_REF, esc, fmt, mix, point_style, rgba
from .extra import canvas

ARROW = "▶"


def _interpolate(stops: list[str], t: float) -> str:
    """The colour at position ``t`` (0–1) of evenly spaced hex stops."""
    pos = min(max(t, 0.0), 1.0) * (len(stops) - 1)
    i = min(int(pos), len(stops) - 2)
    a, b = (np.array([int(s[k:k + 2], 16) for k in (1, 3, 5)], dtype=float) for s in stops[i:i + 2])
    rgb = np.rint(a + (b - a) * (pos - i)).astype(int)
    return "#%02X%02X%02X" % tuple(rgb)


def synergy_surface(p: Plot):
    stops = p.o.get("_colormap") or ["#2166AC", "#F7F7F7", "#B2182B"]
    soft = mix(p.ink, p.panel_bg, 0.55)
    edge = mix(p.ink, p.panel_bg, 0.45)

    def poly(style, key):
        return {"fc": _interpolate(stops, float(key)), "ec": edge, "lw": 0.5, "z": Z_FILL}

    def line(style, key):
        if style == "axis":
            return {"color": p.axis_color, "lw": 0.8, "z": Z_REF}
        return {"color": soft, "lw": 0.4, "z": Z_REF - 0.2}

    def text(style, key):
        return {"size": p.fonts["axis_title" if style == "title" else "tick"]}

    about = p.computed.get("face_text") or []
    canvas(p, poly, line, text, hover=lambda style, key, i: esc(about[i]))
    p.legend_auto = "none"


def spider(p: Plot):
    c = p.computed
    lines, ends = p.frames["lines"], p.frames["ends"]
    lw = p.num("line_width", 1.4)
    alpha = p.num("line_alpha", 0.9)
    size = p.num("point_size", 3.5)
    soft = mix(p.ink, p.panel_bg, 0.45)
    xname = esc(p.labels.get("x", "") or "Time")
    p.ref_lines()
    if c.get("zero"):
        p.hline(0, color=soft, lw=0.8)
    for t in c.get("thresholds") or []:
        p.hline(t["value"], color=soft, lw=0.9, pattern=(4, 3))
        if t.get("label"):
            p.text(1.0, t["value"], t["label"], xref="domain", xanchor="right", yanchor="bottom", color=soft,
                   size=p.fonts["tick"] * 0.85, xshift=-2)
    for name, sub in lines.groupby("subject", sort=False, observed=True):
        key = str(sub["key"].iloc[0])
        color = p.color(key)
        st = point_style("circle", color, size, 1.0, ink=p.ink) if c.get("show_points") else None
        hover = f"<b>{esc(str(name))}</b><br>{xname} %{{x:.4~g}}<br>%{{y:.3~g}}<extra>{esc(key)}</extra>"
        p.line(sub["x"], sub["y"], color, lw, z=Z_LINE, key=key, alpha=alpha, st=st, hover=hover)
    going = ends[ends["ongoing"].astype(bool)]
    for r in going.itertuples():
        p.text(float(r.x), float(r.y), ARROW, xanchor="left", color=p.color(r.key), size=max(size + 3, 7),
               xshift=(size * 0.5 + 1) * PT)
    if c.get("label_subjects"):
        dx = (4 + size * 0.5 + (size + 6 if len(going) else 0)) * PT
        for r in ends.itertuples():
            p.text(float(r.x), float(r.y), str(r.subject), xanchor="left", color=p.color(r.key),
                   size=p.fonts["tick"] * 0.8, xshift=dx)
    keys = [str(k) for k in c.get("keys") or []]
    for k in keys:
        p.lg_line(k, p.color(k), max(lw, 1.6), key=k)
    if c.get("has_ongoing"):
        p.lg_point("Still on study", {"symbol": "triangle-right", "d": 7, "fc": p.ink, "ec": p.ink, "lw": 0.0,
                                      "alpha": 1.0}, key="Still on study")
    p.legend_auto = "right" if 1 < len(keys) <= 24 or c.get("has_ongoing") else "none"
    x = lines["x"].to_numpy(dtype=float)
    span = max(x.max() - x.min(), 1e-9)
    y = lines["y"].to_numpy(dtype=float)
    marks = [t["value"] for t in c.get("thresholds") or []]
    p.num_axis("x", "x", data=(float(x.min()), float(x.max() + span * (0.1 if c.get("label_subjects") else 0.02))),
               pad=0.02)
    p.num_axis("y", "y", data=(float(min([y.min(), *marks])), float(max([y.max(), *marks]))), pad=0.07)
    p.axis_titles()


def swimmer(p: Plot):
    c = p.computed
    bars, events, arrows = p.frames["bars"], p.frames["events"], p.frames["arrows"]
    subjects = [str(s) for s in c.get("subjects") or []]
    where = {s: i for i, s in enumerate(subjects)}
    width = p.num("bar_width", 0.7)
    alpha = p.num("fill_alpha", 0.85)
    size = p.num("point_size", 7)
    p.ref_lines()
    y = bars["subject"].astype(str).map(where).to_numpy(dtype=float)
    start, end = bars["start"].to_numpy(dtype=float), bars["end"].to_numpy(dtype=float)
    keys = bars["key"].astype(str).to_numpy()
    for key in dict.fromkeys(keys):
        m = keys == key
        hover = [f"<b>{esc(subjects[int(i)])}</b><br>{esc(key)}<br>{fmt(a)} to {fmt(b)}"
                 for i, a, b in zip(y[m], start[m], end[m])]
        p.add({"type": "bar", "orientation": "h", "y": y[m].tolist(), "x": (end[m] - start[m]).tolist(),
               "base": start[m].tolist(), "width": [width] * int(m.sum()),
               "marker": {"color": rgba(p.color(key), alpha), "line": {"color": p.panel_bg, "width": 0.6 * PT}},
               "hovertext": hover, "hovertemplate": "%{hovertext}<extra></extra>"}, Z_FILL, key)
    for e in c.get("events") or []:
        sub = events[events["event"].astype(str) == e["name"]]
        st = point_style(e["shape"], p.color(e["name"]), size, 1.0, ink=p.ink)
        if st["fc"] != "none":
            st.update(ec="#FFFFFF", lw=0.8)
        if len(sub):
            pos = sub["subject"].astype(str).map(where).to_numpy(dtype=float)
            p.scatter(sub["time"], pos, st, z=Z_POINT, key=e["name"], text=sub["subject"].astype(str).tolist(),
                      hover=f"<b>%{{text}}</b><br>{esc(e['name'])}: %{{x:.4~g}}<extra></extra>")
    for r in arrows.itertuples():
        p.text(float(r.end), float(where[str(r.subject)]), ARROW, xanchor="left", color=p.color(r.key), size=size + 1,
               xshift=2 * PT)
    if c.get("has_group"):
        for k in c.get("groups") or []:
            p.lg_patch(str(k), p.color(k), alpha, key=str(k))
    for e in c.get("events") or []:
        st = point_style(e["shape"], p.color(e["name"]), size, 1.0, ink=p.ink)
        if st["fc"] != "none":
            st.update(ec=st["fc"], lw=0.0)
        p.lg_point(e["name"], st, key=e["name"])
    if c.get("has_ongoing"):
        p.lg_point(c.get("ongoing_label") or "Ongoing",
                   {"symbol": "triangle-right", "d": size, "fc": p.ink, "ec": p.ink, "lw": 0.0, "alpha": 1.0},
                   key="ongoing")
    p.legend_auto = "right" if p.legend_items else "none"
    ax = p.cat_axis(subjects, which="y", pad=0.6, invert=True)
    ax.grid_ok = False
    ax.show_ticks = False
    lo = float(min(start.min(), events["time"].min() if len(events) else start.min()))
    hi = float(max(end.max(), events["time"].max() if len(events) else end.max()))
    lo = min(lo, 0.0)
    p.num_axis("x", "x", zero=True, data=(lo, hi + (hi - lo) * 0.04), pad=0.02)
    p.axis_titles()


DRAWERS = {"synergy_surface": synergy_surface, "spider": spider, "swimmer": swimmer}
