"""Synergy surface, spider plot and swimmer plot (payloads: ``graphs/types_drug.py``).
The synergy heat map uses the ordinary heat-map drawer."""
from __future__ import annotations

import numpy as np
from matplotlib import colors as mcolors
from matplotlib import transforms as mtransforms

from .base import Plot, Z_FILL, Z_LINE, Z_POINT, Z_REF, Z_TEXT, mix, point_style, rgba
from .extra import canvas

ARROW = ">"


def synergy_surface(p: Plot):
    stops = p.o.get("_colormap") or ["#2166AC", "#F7F7F7", "#B2182B"]
    cmap = mcolors.LinearSegmentedColormap.from_list("aui", stops)
    soft = mix(p.ink, p.panel, 0.55)
    edge = mix(p.ink, p.panel, 0.45)

    def poly(style, key):
        return {"fc": cmap(float(key)), "ec": edge, "lw": 0.5, "z": Z_FILL}

    def line(style, key):
        if style == "axis":
            return {"color": p.axis_color, "lw": 0.8, "z": Z_REF}
        return {"color": soft, "lw": 0.4, "z": Z_REF - 0.2}

    def text(style, key):
        if style == "title":
            return {"size": p.fonts["axis_title"]}
        return {"size": p.fonts["tick"]}

    canvas(p, poly, line, text)
    p.legend_auto = "none"


def spider(p: Plot):
    o, ax, c = p.o, p.ax, p.computed
    lines, ends = p.frames["lines"], p.frames["ends"]
    lw = p.num("line_width", 1.4)
    alpha = p.num("line_alpha", 0.9)
    size = p.num("point_size", 3.5)
    soft = mix(p.ink, p.panel, 0.45)
    p.ref_lines()
    if c.get("zero"):
        ax.axhline(0, color=soft, linewidth=0.8, zorder=Z_REF)
    for t in c.get("thresholds") or []:
        ax.axhline(t["value"], color=soft, linewidth=0.9, linestyle=(0, (4, 3)), zorder=Z_REF)
        if t.get("label"):
            ax.annotate(t["label"], (1.0, t["value"]), xycoords=("axes fraction", "data"), xytext=(-2, 2),
                        textcoords="offset points", ha="right", va="bottom", fontsize=p.fonts["tick"] * 0.85,
                        color=soft, zorder=Z_TEXT)
    for _, sub in lines.groupby("subject", sort=False, observed=True):
        col = p.color(sub["key"].iloc[0])
        kw = {}
        if c.get("show_points"):
            kw = {"marker": "o", "markersize": size, "markerfacecolor": col, "markeredgecolor": col}
        p.line(sub["x"], sub["y"], color=col, linewidth=lw, alpha=alpha, zorder=Z_LINE, **kw)
    going = ends[ends["ongoing"].astype(bool)]
    if len(going):
        shift = mtransforms.offset_copy(ax.transData, fig=p.fig, x=size * 0.5 + 3.5, units="points")
        for r in going.itertuples():
            ax.plot([r.x], [r.y], marker=ARROW, markersize=max(size + 2, 5), linestyle="none",
                    color=p.color(r.key), transform=shift, zorder=Z_POINT, clip_on=False)
    if c.get("label_subjects"):
        dx = 4 + size * 0.5 + (size + 5 if len(going) else 0)
        for r in ends.itertuples():
            ax.annotate(str(r.subject), (r.x, r.y), xytext=(dx, 0), textcoords="offset points", ha="left",
                        va="center", fontsize=p.fonts["tick"] * 0.8, color=p.color(r.key), zorder=Z_TEXT,
                        annotation_clip=False)
    keys = [str(k) for k in c.get("keys") or []]
    for k in keys:
        p.lg_line(k, p.color(k), max(lw, 1.6))
    if c.get("has_ongoing"):
        p.lg_point("Still on study", {"marker": ARROW, "d": 6.5, "fc": p.ink, "ec": p.ink, "lw": 0.0, "alpha": 1.0})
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
    o, ax, c = p.o, p.ax, p.computed
    bars, events, arrows = p.frames["bars"], p.frames["events"], p.frames["arrows"]
    subjects = [str(s) for s in c.get("subjects") or []]
    where = {s: i for i, s in enumerate(subjects)}
    width = p.num("bar_width", 0.7)
    alpha = p.num("fill_alpha", 0.85)
    size = p.num("point_size", 7)
    p.ref_lines()
    y = bars["subject"].astype(str).map(where).to_numpy(dtype=float)
    start, end = bars["start"].to_numpy(dtype=float), bars["end"].to_numpy(dtype=float)
    ax.barh(y, end - start, left=start, height=width, color=[rgba(p.color(k), alpha) for k in bars["key"]],
            edgecolor=p.panel, linewidth=0.6, zorder=Z_FILL)
    for e in c.get("events") or []:
        sub = events[events["event"].astype(str) == e["name"]]
        color = p.color(e["name"])
        st = point_style(e["shape"], color, size, 1.0, ink=p.ink)
        if st["fc"] != "none":
            st.update(ec="#FFFFFF", lw=0.8)
        if len(sub):
            ax.scatter(sub["time"], sub["subject"].astype(str).map(where), s=st["d"] ** 2, marker=st["marker"],
                       facecolors=st["fc"], edgecolors=st["ec"], linewidths=st["lw"], zorder=Z_POINT, clip_on=False)
    if len(arrows):
        shift = mtransforms.offset_copy(ax.transData, fig=p.fig, x=size * 0.55 + 2, units="points")
        for r in arrows.itertuples():
            ax.plot([r.end], [where[str(r.subject)]], marker=ARROW, markersize=size, linestyle="none",
                    color=p.color(r.key), markeredgewidth=0, transform=shift, zorder=Z_POINT, clip_on=False)
    if c.get("has_group"):
        for k in c.get("groups") or []:
            p.lg_patch(str(k), p.color(k), alpha)
    for e in c.get("events") or []:
        st = point_style(e["shape"], p.color(e["name"]), size, 1.0, ink=p.ink)
        if st["fc"] != "none":
            st.update(ec=st["fc"], lw=0.0)
        p.lg_point(e["name"], st)
    if c.get("has_ongoing"):
        p.lg_point(c.get("ongoing_label") or "Ongoing",
                   {"marker": ARROW, "d": size, "fc": p.ink, "ec": p.ink, "lw": 0.0, "alpha": 1.0})
    p.legend_auto = "right" if p.legend_items else "none"
    p.cat_axis(subjects, which="y", pad=0.6, invert=True)
    ax.tick_params(axis="y", which="major", length=0)
    if len(subjects) > 1:                              # shrink the subject labels when the bars are thin
        def fit():
            row = ax.bbox.height / len(subjects) / p.px
            fs = min(p.fonts["tick"], row / 1.1)
            for t in ax.get_yticklabels():
                t.set_fontsize(max(fs, 1.0))
        p.hooks[0].append(fit)
        p.hooks[1].append(fit)
    lo = float(min(start.min(), events["time"].min() if len(events) else start.min()))
    hi = float(max(end.max(), events["time"].max() if len(events) else end.max()))
    lo = min(lo, 0.0)
    p.num_axis("x", "x", zero=True, data=(lo, hi + (hi - lo) * 0.04), pad=0.02)
    p.axis_titles()


DRAWERS = {"synergy_surface": synergy_surface, "spider": spider, "swimmer": swimmer}
