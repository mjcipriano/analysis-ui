"""SuperPlot, estimation plot, Venn diagram, UpSet plot and dot-plot matrix."""
from __future__ import annotations

import numpy as np
from matplotlib import colors as mcolors
from matplotlib import ticker as mticker
from matplotlib.cm import ScalarMappable

from .base import (Plot, Z_BAND, Z_FILL, Z_LINE, Z_POINT, Z_REF, Z_SUMMARY, Z_TEXT, beeswarm, darken, luminance, mix,
                   point_style, rgba)
from .categorical import Cell, _wrap_up, draw_center_lines, draw_errors, draw_excluded, draw_points, edge_color

MEAN_SHAPES = ["circle", "square", "triangle", "diamond"]


def _num(v) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return np.nan


# =============================================================== superplot
def superplot(p: Plot):
    o, c = p.o, p.computed
    main, means, summ = p.frames["main"], p.frames["means"], p.frames["summary"]
    groups = [str(g) for g in c.get("groups") or []]
    reps = [str(r) for r in c.get("replicates") or []]
    pos = {g: float(i) for i, g in enumerate(groups)}
    p.ref_lines(categorical=True)
    vals = main["value"].to_numpy(dtype=float)
    grp = main["group"].astype(str).to_numpy()
    rep = main["replicate"].astype(str).to_numpy()
    rows = {str(r.group): r for r in summ.itertuples()}
    cells = []
    for i, g in enumerate(groups):
        r = rows.get(g)
        v = vals[grp == g]
        cell = Cell(pos=float(i), slot=1.0, key=g, color=p.ink, values=v[np.isfinite(v)], index=i, x=g,
                    center=_num(getattr(r, "center", np.nan)), lo=_num(getattr(r, "lo", np.nan)),
                    hi=_num(getattr(r, "hi", np.nan)))
        cells.append(cell)

    # ---- the individual measurements, coloured by replicate
    size, alpha = p.num("point_size", 3.0), p.num("point_alpha", 0.45)
    half = p.num("jitter", 0.36)
    layout = p.opt("point_layout", "swarm")
    if o.get("show_points", True) and len(vals):
        styles = {r: point_style("circle", p.color(r), size, alpha, ink=p.ink) for r in reps}
        for cell in cells:
            if len(cell.values):
                cell.raise_top(cell.values.max())
                p.note(cell.pos, [cell.values.min(), cell.values.max()])

        def emit(offsets: np.ndarray):
            base = np.array([pos.get(g, np.nan) for g in grp])
            for r in reps:
                m = (rep == r) & np.isfinite(vals) & np.isfinite(base)
                if m.any():
                    p.scatter(base[m] + offsets[m], vals[m], styles[r], zorder=Z_POINT)

        def jitter():
            off = np.zeros(len(vals))
            for i, g in enumerate(groups):
                m = grp == g
                off[m] = np.random.default_rng(7919 + i).uniform(-half, half, int(m.sum()))
            return off

        if layout == "aligned" or half <= 0:
            emit(np.zeros(len(vals)))
        elif layout == "jitter":
            emit(jitter())
        else:
            def run():
                ax = p.ax
                lim = ax.get_ylim() if p.flip else ax.get_xlim()
                cat_px = (ax.bbox.height if p.flip else ax.bbox.width) / max(abs(lim[1] - lim[0]), 1e-9)
                off = np.zeros(len(vals))
                d_px = size * p.px * 1.06
                for i, g in enumerate(groups):
                    m = np.nonzero((grp == g) & np.isfinite(vals))[0]
                    if len(m) > 1500:
                        off[m] = np.random.default_rng(7919 + i).uniform(-half, half, len(m))
                        continue
                    pts = ax.transData.transform(np.column_stack(p.xy(np.zeros(len(m)), vals[m])))
                    v_px = pts[:, 0] if p.flip else pts[:, 1]
                    off[m] = beeswarm(v_px, d_px, half * cat_px) / cat_px
                emit(off)
            p.hooks[2].append(run)

    # ---- replicate means: large outlined markers, optionally joined across the conditions
    mv = means["value"].to_numpy(dtype=float)
    mg, mr = means["group"].astype(str).to_numpy(), means["replicate"].astype(str).to_numpy()
    nr = max(len(reps), 1)
    step = min(0.5 / nr, 0.1)
    dodge = {r: (j - (nr - 1) / 2) * step for j, r in enumerate(reps)}
    msize = p.num("mean_size", 9.0)
    auto_shape = p.opt("mean_shape", "circle") == "auto"
    rim = max(0.8, min(1.4, msize / 8))
    for j, r in enumerate(reps):
        m = mr == r
        if not m.any():
            continue
        x = np.array([pos.get(g, np.nan) for g in mg[m]]) + dodge[r]
        y = mv[m]
        col = p.color(r)
        st = point_style(MEAN_SHAPES[j % 4] if auto_shape else "circle", col, msize, 1.0, ink=p.ink)
        st.update(ec=p.ink, lw=rim)
        if c.get("connect") and len(x) > 1:
            order = np.argsort(x)
            p.line(x[order], y[order], color=col, linewidth=p.num("line_width", 1.2), zorder=Z_SUMMARY - 0.6,
                   solid_capstyle="round")
        p.scatter(x, y, st, zorder=Z_SUMMARY - 0.5)
        p.lg_point(r, st)
        for xi, yi in zip(x, y):
            if np.isfinite(xi) and np.isfinite(yi):
                cells[int(round(xi - dodge[r]))].raise_top(yi)
    p.legend_auto = "right"

    # ---- mean ± error of the replicate means
    if o.get("show_summary", True):
        lw = p.num("error_width", 1.2)
        draw_center_lines(p, cells, p.num("summary_width", 0.5), max(lw * 1.5, 1.4), color=p.ink)
        draw_errors(p, cells, p.num("error_cap", 0.2), lw, color=p.ink)
    _wrap_up(p, cells, groups)


# ========================================================= estimation plot
def _half_violin(p: Plot, ax, x0: float, ys, ds, width: float, color, alpha: float):
    ax.fill_betweenx(ys, x0, x0 + np.asarray(ds) * width, facecolor=rgba(color, alpha), edgecolor="none",
                     linewidth=0, zorder=Z_BAND)


def estimation_plot(p: Plot):
    o, c, ax = p.o, p.computed, p.ax
    main, summ, eff, dist = p.frames["main"], p.frames["summary"], p.frames["effects"], p.frames["dist"]
    groups = [str(g) for g in c.get("groups") or []]
    k = len(groups)
    floating = c.get("layout") == "floating" and k == 2
    paired = bool(c.get("paired"))
    ref, scale = float(c.get("ref") or 0.0), float(c.get("scale") or 1.0) or 1.0
    vals = main["value"].to_numpy(dtype=float)
    grp = main["group"].astype(str).to_numpy()
    rows = {str(r.group): r for r in summ.itertuples()}
    cells = []
    for i, g in enumerate(groups):
        v = vals[grp == g]
        r = rows.get(g)
        cells.append(Cell(pos=float(i), slot=1.0, key=g, color=p.color(g), values=v[np.isfinite(v)], index=i, x=g,
                          center=_num(getattr(r, "center", np.nan)), lo=_num(getattr(r, "lo", np.nan)),
                          hi=_num(getattr(r, "hi", np.nan))))
    lw = p.num("error_width", 1.6)
    p.ref_lines(categorical=True)

    # ---- raw data
    if paired and "subject" in main.columns:
        wide = main.assign(group=main["group"].astype(str)).pivot_table(
            index="subject", columns="group", values="value", aggfunc="first", observed=False)
        m = wide.reindex(columns=groups).to_numpy(dtype=float)
        c0 = np.tile(np.arange(k - 1, dtype=float), (len(m), 1))
        p.segments(c0.ravel(), m[:, :-1].ravel(), c0.ravel() + 1, m[:, 1:].ravel(),
                   colors=mix("#8C8C8C", p.panel, 0.1), linewidths=p.num("line_width", 0.9),
                   alpha=p.num("line_alpha", 0.5), zorder=Z_LINE, capstyle="round")
        draw_points(p, cells, "aligned")
    else:
        draw_points(p, cells, p.opt("point_layout", "swarm"), half=p.num("jitter", 0.18))
    if o.get("show_summary", True):
        allv = vals[np.isfinite(vals)]
        gap = 0.012 * (float(np.ptp(allv)) if len(allv) > 1 else 1.0)
        C, V0, V1, cols = [], [], [], []
        for cell in cells:
            if not np.isfinite(cell.center):
                continue
            off = (-0.22 if cell.index == 0 else 0.22) if paired else 0.3
            for a, b in ((cell.lo, cell.center - gap), (cell.center + gap, cell.hi)):
                if np.isfinite(a) and np.isfinite(b) and b > a:
                    C.append(cell.pos + off); V0.append(a); V1.append(b); cols.append(p.ink)
            cell.raise_top(cell.hi)
        if C:
            p.segments(C, V0, C, V1, colors=cols, linewidths=lw, zorder=Z_SUMMARY)
    draw_excluded(p, cells, False)                   # values excluded in the data table (raw-data axis only)

    # ---- effects
    tests = [str(g) for g in eff["group"]]
    e, lo, hi = (eff[n].to_numpy(dtype=float) for n in ("effect", "lo", "hi"))
    dg = dist["group"].astype(str).to_numpy() if len(dist) else np.array([])
    width = p.num("violin_width", 0.45)
    alpha = p.num("fill_alpha", 0.45)
    msize = p.num("effect_size", 7.0)
    where = {g: float(i) for i, g in enumerate(groups)}
    soft = mix(p.ink, p.panel, 0.55)

    def draw_effects(target, x_of, tr):
        for j, g in enumerate(tests):
            x = x_of(g)
            col = p.color(g)
            m = dg == g
            if width > 0 and m.any():
                _half_violin(p, target, x, tr(dist["y"].to_numpy(dtype=float)[m]), dist["d"].to_numpy(dtype=float)[m],
                             width, col, alpha)
                target.update_datalim(np.column_stack([np.full(int(m.sum()), x), tr(dist["y"].to_numpy(dtype=float)[m])]))
            if np.isfinite(lo[j]) and np.isfinite(hi[j]):
                target.plot([x, x], [tr(lo[j]), tr(hi[j])], color=p.ink, linewidth=max(lw * 1.25, 1.5), zorder=Z_SUMMARY,
                            solid_capstyle="butt")
            if np.isfinite(e[j]):
                target.plot([x], [tr(e[j])], marker="o", markersize=msize, markerfacecolor=p.ink,
                            markeredgecolor=p.panel, markeredgewidth=0.6, linestyle="none", zorder=Z_SUMMARY + 0.5)

    control = str(c.get("control") or groups[0])
    label_fs = p.fonts["tick"]
    if floating:
        g1 = tests[0]
        tr = lambda v: ref + scale * np.asarray(v, dtype=float)       # noqa: E731
        draw_effects(ax, lambda g: 2.0, tr)
        # where "no difference" and the observed difference sit on the data axis
        ax.plot([0.0, 2.0 + width + 0.1], [ref, ref], color=soft, linewidth=0.8, zorder=Z_REF)
        if np.isfinite(e[0]):
            ax.plot([1.0, 2.0 + width + 0.1], [tr(e[0])] * 2, color=soft, linewidth=0.8, zorder=Z_REF)
        labels = [groups[0], groups[1], f"{g1}\nminus\n{control}"]
        n_by = {str(r.group): int(r.n) for r in summ.itertuples()}
        labels[0] += f"\nN = {n_by.get(groups[0], 0)}"
        labels[1] += f"\nN = {n_by.get(groups[1], 0)}"
        p.cat_axis(labels, which="x", pad=0.6)
        ax.set_xlim(-0.6, 2.0 + max(width, 0.25) + 0.15)
        p.num_axis("y", "y", pad=0.07)           # y_min / y_max: the raw-data axis
        sec = ax.secondary_yaxis("right", functions=(lambda y: (np.asarray(y, dtype=float) - ref) / scale,
                                                     lambda v: ref + scale * np.asarray(v, dtype=float)))
        sec.set_ylabel(str(c.get("effect_label") or "Difference"), fontsize=p.fonts["axis_title"], color=p.ink,
                       fontweight="bold" if p.theme.get("axis_title_bold") else "normal")
        sec.tick_params(axis="y", which="major", labelsize=label_fs, color=p.axis_color, labelcolor=p.ink,
                        length=0 if p.theme.get("tick_dir") == "none" else 4.0 * max(p.fonts["base"] / 11, 0.6),
                        width=float(p.theme.get("axis_width") or 0.6) or 0.6,
                        direction="out" if p.theme.get("tick_dir") == "none" else p.theme.get("tick_dir", "out"))
        sec.yaxis.set_major_locator(mticker.MaxNLocator(nbins=6, steps=[1, 2, 2.5, 5, 10]))
        fmt = mticker.ScalarFormatter(useOffset=False, useMathText=True)
        fmt.set_powerlimits((-4, 6))
        sec.yaxis.set_major_formatter(fmt)
        for side, sp in sec.spines.items():
            sp.set_visible(side == "right" and float(p.theme.get("axis_width") or 0) > 0
                           and p.theme.get("frame", "L") != "none")
            sp.set_linewidth(float(p.theme.get("axis_width") or 0.8))
            sp.set_color(p.axis_color)
        ax.set_xlabel(p.labels.get("x", ""))
        ax.set_ylabel(p.labels.get("y", ""))
    else:
        n_by = {str(r.group): int(r.n) for r in summ.itertuples()}
        p.cat_axis([f"{g}\nN = {n_by.get(g, 0)}" for g in groups], which="x", pad=0.6)
        ax.set_xlim(-0.6, k - 1 + 0.6 + (0.15 if width > 0.3 else 0.0))
        p.num_axis("y", "y", pad=0.07)           # y_min / y_max: the raw-data axis
        ax.set_xlabel("")
        ax.set_ylabel(p.labels.get("y", ""))
        ax2 = p.new_axes()
        ax2.axhline(0.0, color=soft, linewidth=0.8, zorder=Z_REF)
        draw_effects(ax2, lambda g: where[g], lambda v: np.asarray(v, dtype=float))
        p.cat_axis([""] + [f"{g}\nminus\n{control}" for g in tests], ax=ax2, which="x", pad=0.6)
        ax2.set_xlim(ax.get_xlim())
        fin = np.concatenate([e, lo, hi, dist["y"].to_numpy(dtype=float) if len(dist) else [], [0.0]])
        fin = fin[np.isfinite(fin)]
        p.num_axis("y", "effect", ax=ax2, data=(float(fin.min()), float(fin.max())), pad=0.08)   # effect_min / _max
        ax2.set_ylabel(str(c.get("effect_label") or "Difference"))
        ax2.set_xlabel(p.labels.get("x", ""))
        if p.theme.get("grid") in ("x", "both"):
            ax2.grid(False, axis="x")

        def place(l, b, r, t):
            rd = p.renderer
            base = p.fonts["base"] * p.px
            tb, tb2 = ax.get_tightbbox(rd), ax2.get_tightbbox(rd)
            below = max(ax.bbox.y0 - tb.y0, 0.0) if tb is not None else 0.0
            above = max(tb2.y1 - ax2.bbox.y1, 0.0) if tb2 is not None else 0.0
            gap = below + above + 0.6 * base
            h = max(t - b - gap, 8.0)
            h2 = h * 0.38
            p.set_pos(ax2, l, b, r, b + h2)
            p.set_pos(ax, l, b + h2 + gap, r, t)
        p.placer = place
    for g in groups:
        p.lg_point(g, point_style(p.opt("point_shape", "circle"), p.color(g), min(p.num("point_size", 4.5), 9), 1.0,
                                  p.opt("point_color", "group"), ink=p.ink))
    p.legend_auto = "none"
    if p.theme.get("grid") in ("x", "both"):
        ax.grid(False, axis="x")


# ==================================================================== venn
def venn(p: Plot):
    o, c, ax = p.o, p.computed, p.ax
    circles, regions, names = p.frames["circles"], p.frames["regions"], p.frames["names"]
    xlim, ylim = c.get("xlim") or [-1.2, 2.2], c.get("ylim") or [-1.2, 1.2]
    ax.set_axis_off()
    ax.set_xlim(*xlim)
    ax.set_ylim(*ylim)
    p.title_span = "rect"
    aspect = (ylim[1] - ylim[0]) / max(xlim[1] - xlim[0], 1e-9)
    p.placer = lambda l, b, r, t: p.place_square(ax, l, b, r, t, aspect=aspect)
    alpha = p.num("fill_alpha", 0.4)
    outline = p.opt("outline", "match")
    lw = p.num("outline_width", 1.5) if outline != "none" else 0.0
    sets = [str(s) for s in circles["set"].cat.categories] if hasattr(circles["set"], "cat") else \
        list(dict.fromkeys(circles["set"].astype(str)))
    cs = circles["set"].astype(str).to_numpy()
    for s in sets:
        m = cs == s
        col = p.color(s)
        ax.fill(circles["x"].to_numpy(dtype=float)[m], circles["y"].to_numpy(dtype=float)[m],
                facecolor=rgba(col, alpha), edgecolor="none", zorder=Z_FILL)
    if lw > 0:                                       # outlines on top of all fills
        for s in sets:
            m = cs == s
            ax.plot(circles["x"].to_numpy(dtype=float)[m], circles["y"].to_numpy(dtype=float)[m],
                    color=edge_color(outline, p.color(s), p.ink), linewidth=lw, zorder=Z_FILL + 0.5,
                    solid_joinstyle="round")
    fs = float(o.get("label_size") or p.fonts["base"])
    for r in regions.itertuples():
        if r.text:
            ax.text(r.x, r.y, str(r.text), ha="center", va="center", fontsize=fs, color=p.ink, zorder=Z_TEXT,
                    linespacing=1.1)
    dark = luminance(p.panel) < 0.4
    for r in names.itertuples():
        if r.text:
            col = p.color(r.set)
            ax.text(r.x, r.y, str(r.text), ha="center", va=str(r.va), fontsize=fs, fontweight="bold",
                    color=col if dark else darken(col, 0.25), zorder=Z_TEXT, linespacing=1.1)
    p.legend_auto = "none"


# =================================================================== upset
def upset(p: Plot):
    o, c, ax = p.o, p.computed, p.ax
    sets_df, inter, mat = p.frames["sets"], p.frames["intersections"], p.frames["matrix"]
    names = [str(s) for s in sets_df["set"]]
    sizes = sets_df["size"].to_numpy(dtype=float)
    ids = [str(i) for i in inter["id"]]
    counts = inter["count"].to_numpy(dtype=float)
    k, n = len(ids), len(names)
    col_i, col_s = p.color("Intersection size"), p.color("Set size")
    show_sets = bool(c.get("show_set_sizes", True))
    f = p.fonts
    bw = p.num("bar_width", 0.6)

    # ---- intersection sizes
    ax.bar(np.arange(k), counts, width=bw, color=col_i, zorder=Z_FILL)
    ax.set_xlim(-0.6, k - 0.4)
    ax.set_xticks([])
    texts = [str(t) if t is not None else "" for t in inter["text"]]
    has_text = any(texts)
    fs = f["tick"] * 0.85
    labels = []
    for i, (v, t) in enumerate(zip(counts, texts)):
        if t:
            labels.append(ax.annotate(t, (i, v), xytext=(0, 2), textcoords="offset points", ha="center", va="bottom",
                                      fontsize=fs, color=p.ink, zorder=Z_TEXT))
    p.num_axis("y", None, zero=True, data=(0.0, float(counts.max()) if k else 1.0), pad=0.05,
               pad_hi=0.12 if has_text else 0.05)
    ax.set_ylabel(p.labels.get("y", ""))
    ax.grid(False, axis="x")
    for side in ("top", "right", "bottom"):
        ax.spines[side].set_visible(False)

    # ---- dot matrix
    axm = p.new_axes()
    axm.set_xlim(-0.6, k - 0.4)
    axm.set_ylim(n - 0.5, -0.5)
    axm.set_xticks([])
    axm.set_yticks(np.arange(n), names)
    axm.tick_params(axis="y", length=0)
    axm.grid(False)
    for sp in axm.spines.values():
        sp.set_visible(False)
    band = mix(p.ink, p.panel, 0.94)
    for j in range(0, n, 2):
        axm.axhspan(j - 0.5, j + 0.5, color=band, linewidth=0, zorder=0.5)
    member = mat["member"].to_numpy(dtype=float) > 0
    mi = np.array([ids.index(str(i)) for i in mat["id"]], dtype=float)
    ms = np.array([names.index(str(s)) for s in mat["set"]], dtype=float)
    d = p.num("point_size", 8.0)
    off_col = mix(p.ink, p.panel, 0.82)
    dots_off = axm.scatter(mi[~member], ms[~member], s=d * d, color=off_col, linewidths=0, zorder=Z_POINT)
    dots_on = axm.scatter(mi[member], ms[member], s=d * d, color=col_i, linewidths=0, zorder=Z_POINT + 0.2)
    segs_x, lo_y, hi_y = [], [], []
    for i in range(k):
        rows = ms[member & (mi == i)]
        if len(rows) > 1:
            segs_x.append(i); lo_y.append(rows.min()); hi_y.append(rows.max())
    if segs_x:
        axm.vlines(segs_x, lo_y, hi_y, colors=col_i, linewidths=p.num("line_width", 1.6), zorder=Z_POINT + 0.1)

    # ---- set sizes
    axs = None
    if show_sets:
        axs = p.new_axes()
        axs.barh(np.arange(n), sizes, height=min(bw, 0.7), color=col_s, zorder=Z_FILL)
        axs.set_ylim(n - 0.5, -0.5)
        axs.set_yticks([])
        top = float(sizes.max()) if n and sizes.max() > 0 else 1.0
        axs.set_xlim(top * 1.06, 0.0)
        axs.xaxis.set_major_locator(mticker.MaxNLocator(nbins=3, steps=[1, 2, 5, 10], integer=True))
        axs.set_xlabel(p.labels.get("x", ""))
        axs.grid(False, axis="y")
        for side in ("top", "right", "left"):
            axs.spines[side].set_visible(False)

    def fit():
        """Dots never larger than their cell; count labels only when they fit."""
        cw, ch = axm.bbox.width / max(k, 1), axm.bbox.height / max(n, 1)
        dd = min(d, 0.8 * min(cw, ch) / p.px)
        for coll in (dots_off, dots_on):
            coll.set_sizes([dd * dd])
        if labels:                                   # shrink the counts to the bar spacing, hide them when unreadable
            widest = max(p.text_size(t.get_text(), fs)[0] for t in labels)
            scale = min(1.0, 0.95 * ax.bbox.width / max(k, 1) / max(widest, 1e-9))
            for t in labels:
                t.set_fontsize(fs * scale)
                t.set_visible(fs * scale >= 4.5)
    p.hooks[2].append(fit)

    def place(l, b, r, t):
        base = f["base"] * p.px
        name_w = max((p.text_size(s, f["tick"])[0] for s in names), default=0.0) + 0.9 * base
        w = r - l
        ws = min(0.24 * w, 1.6 * p.dpi) if show_sets else 0.0
        x0 = l + ws + min(name_w, 0.45 * w)
        row = float(np.clip(1.75 * f["tick"] * p.px, 9.0, 0.5 * (t - b) / max(n, 1)))
        hm = row * n
        gap = 0.45 * base
        p.set_pos(axm, x0, b, r, b + hm)
        p.set_pos(ax, x0, b + hm + gap, r, t)
        if axs is not None:
            p.set_pos(axs, l, b, l + ws, b + hm)
    p.placer = place
    p.title_span = "rect"
    p.legend_auto = "none"


# ============================================================== dot matrix
def dot_matrix(p: Plot):
    o, c, ax = p.o, p.computed, p.ax
    df = p.frames["main"]
    key = p.frames.get("size_key")
    xs, ys = [str(v) for v in c.get("x_levels") or []], [str(v) for v in c.get("y_levels") or []]
    nx, ny = len(xs), len(ys)
    xi = np.array([xs.index(str(v)) for v in df["x"]], dtype=float)
    yi = np.array([ys.index(str(v)) for v in df["y"]], dtype=float)
    d = df["d"].to_numpy(dtype=float)
    col = df["color"].to_numpy(dtype=float)
    ok = np.isfinite(d) & (d > 0)
    has_color = bool(c.get("has_color"))
    vmin, vmax = float(c.get("vmin", 0.0)), float(c.get("vmax", 1.0))
    if not vmax > vmin:
        vmin, vmax = vmin - 0.5, vmin + 0.5
    cmap = mcolors.LinearSegmentedColormap.from_list("aui", o.get("_colormap") or ["#440154", "#21918C", "#FDE725"])
    norm = mcolors.Normalize(vmin, vmax, clip=True)
    neutral = mix(p.ink, p.panel, 0.3)
    if has_color:
        face = np.array([cmap(norm(v)) if np.isfinite(v) else mcolors.to_rgba(mix(p.ink, p.panel, 0.7)) for v in col])
    else:
        face = np.array([mcolors.to_rgba(neutral)] * len(d))
    outline = bool(o.get("dot_outline"))
    p.ref_lines(categorical=True)
    dots = ax.scatter(xi[ok], yi[ok], s=d[ok] ** 2, c=face[ok] if ok.any() else None,
                      edgecolors=p.ink if outline else "none", linewidths=0.6 if outline else 0.0, zorder=Z_POINT)
    p.cat_axis(xs, which="x", pad=0.6)
    p.cat_axis(ys, which="y", pad=0.6, invert=True)
    p.axis_titles()
    d_all = p.full_frames["main"]["d"].to_numpy(dtype=float)       # panels of a faceted graph shrink together
    d_all = d_all[np.isfinite(d_all) & (d_all > 0)]
    dmax = float(d_all.max()) if len(d_all) else 1.0
    if p.faceted:
        nf = max(len(p.full_frames["main"]["facet"].cat.categories), 1)
        k_cols = int(np.ceil(np.sqrt(nf)))
    else:
        k_cols = 1
    # dots never overlap their neighbours: all shrink together when the largest does not fit its cell. The
    # legend is built before the final size is known, so its markers start from an estimate of that factor.
    k_est = min(1.0, 0.96 * min(0.5 * p.W * 72 / k_cols / (nx + 0.2), 0.65 * p.H * 72 / (ny + 0.2)) / max(dmax, 1e-9))
    key_handles: list = []

    def fit():
        cw, ch = ax.bbox.width / max(nx + 0.2, 1), ax.bbox.height / max(ny + 0.2, 1)
        kf = min(1.0, 0.96 * min(cw, ch) / p.px / max(dmax, 1e-9))
        dots.set_sizes((d[ok] * kf) ** 2)
        if p.legend is not None:
            for h, dia in zip(p.legend.legend_handles, key_handles):
                h.set_markersize(dia * kf)
    p.hooks[2].append(fit)

    cax = None
    if has_color and o.get("show_colorbar", True) and not (p.faceted and p._grid_side is not None):
        cax = p.fig.add_axes([0.9, 0.2, 0.02, 0.6])
        if not p.faceted:
            p.axes.append(cax)
        cb = p.fig.colorbar(ScalarMappable(norm=norm, cmap=cmap), cax=cax)
        cb.outline.set_visible(False)
        cax.tick_params(axis="y", length=2.5, width=0.6, color=p.axis_color, labelcolor=p.ink,
                        labelsize=p.fonts["tick"] * 0.9, pad=2)
        if c.get("color_label"):
            cb.set_label(str(c["color_label"]), fontsize=p.fonts["legend"], color=p.ink, labelpad=5)
    if c.get("has_size") and o.get("show_size_legend", True) and key is not None and len(key):
        for r in key.itertuples():
            st = point_style("circle", neutral, float(r.d) * k_est, 1.0, ink=p.ink)
            if outline:
                st.update(ec=p.ink, lw=0.6)
            p.lg_point(str(r.label), st)
            key_handles.append(float(r.d))
        p.legend_kw = {"title": str(c.get("size_label") or ""), "labelspacing": 0.9, "handletextpad": 0.9,
                       "borderpad": 0.4}
        p.legend_auto = "right"
    else:
        p.legend_auto = "none"

    bar_w, gap = 0.13 * p.dpi, 0.14 * p.dpi
    if p.faceted:                                    # one colour bar for all panels, right of the grid
        if cax is not None:
            def side(l, b, r, t):
                tb = cax.get_tightbbox(p.renderer)
                x1 = r - (max(tb.x1 - cax.bbox.x1, 0.0) if tb is not None else 0.0)
                h = min(t - b, 2.2 * p.dpi)
                p.set_pos(cax, x1 - bar_w, (b + t) / 2 - h / 2, x1, (b + t) / 2 + h / 2)
                return x1 - bar_w - gap
            p._grid_side = side
        return

    def place(l, b, r, t):
        mr = r - (bar_w + gap if cax is not None else 0)
        p.set_pos(ax, l, b, mr, t)
        if cax is not None:
            h = min(t - b, 2.2 * p.dpi)
            mid = (b + t) / 2
            p.set_pos(cax, mr + gap, mid - h / 2, mr + gap + bar_w, mid + h / 2)
    p.placer = place


DRAWERS = {"superplot": superplot, "estimation_plot": estimation_plot, "venn": venn, "upset": upset,
           "dot_matrix": dot_matrix}
