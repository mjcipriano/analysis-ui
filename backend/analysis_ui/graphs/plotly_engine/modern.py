"""SuperPlot, estimation plot, Venn diagram, UpSet plot and dot-plot matrix
(ports of ``graphs/mpl/modern.py``)."""
from __future__ import annotations

import numpy as np

from .base import (PT, Panel, Plot, Z_BAND, Z_FILL, Z_LINE, Z_POINT, Z_REF, Z_SUMMARY, beeswarm, darken, esc, fmt,
                   luminance, mix, nice_step, point_style, rgba, ticks_between)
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
        n = getattr(r, "n", 0)
        cells.append(Cell(pos=float(i), slot=1.0, key=g, color=p.ink, values=v[np.isfinite(v)], index=i, x=g,
                          center=_num(getattr(r, "center", np.nan)), lo=_num(getattr(r, "lo", np.nan)),
                          hi=_num(getattr(r, "hi", np.nan)), n=int(n) if n == n else 0,
                          title=f"<b>{esc(g)}</b> · replicate means"))
    ylab = p.value_label()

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
        base = np.array([pos.get(g, np.nan) for g in grp])

        def emit(offsets: np.ndarray):
            for r in reps:
                m = (rep == r) & np.isfinite(vals) & np.isfinite(base)
                if m.any():
                    heads = [f"<b>{esc(g)}</b> · {esc(r)}" for g in grp[m]]
                    p.scatter(base[m] + offsets[m], vals[m], styles[r], z=Z_POINT, key=r, text=heads, note=False,
                              hover=f"%{{text}}<br>{ylab}: {p.vtok}<extra></extra>")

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
                pn = p.panel
                vax = pn.axis(p.vname)
                cat_px, val_px = pn.px_per_unit(p.cname), pn.px_per_unit(p.vname)
                off = np.zeros(len(vals))
                d_px = size * PT * 1.06
                for i, g in enumerate(groups):
                    m = np.nonzero((grp == g) & np.isfinite(vals))[0]
                    if len(m) > 1500:
                        off[m] = np.random.default_rng(7919 + i).uniform(-half, half, len(m))
                        continue
                    with np.errstate(all="ignore"):
                        v_px = np.nan_to_num(vax.t(vals[m])) * val_px
                    off[m] = beeswarm(v_px, d_px, half * cat_px) / cat_px
                emit(off)
            p.hooks[2].append(run)

    # ---- replicate means
    mv = means["value"].to_numpy(dtype=float)
    mn = means["n"].to_numpy(dtype=float)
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
            p.line(x[order], y[order], col, p.num("line_width", 1.2), z=Z_SUMMARY - 0.6, key=r)
        texts = [f"<b>{esc(r)}</b> · {esc(g)}<br>Replicate mean: {fmt(v)}<br>{int(k)} measurements"
                 for g, v, k in zip(mg[m], y, mn[m])]
        p.scatter(x, y, st, z=Z_SUMMARY - 0.5, key=r, hovertext=texts, hover="%{hovertext}<extra></extra>")
        p.lg_point(r, st, key=r)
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
def estimation_plot(p: Plot):
    o, c = p.o, p.computed
    main_pn = p.panel
    main, summ, eff, dist = p.frames["main"], p.frames["summary"], p.frames["effects"], p.frames["dist"]
    groups = [str(g) for g in c.get("groups") or []]
    k = len(groups)
    floating = c.get("layout") == "floating" and k == 2
    paired = bool(c.get("paired"))
    ref, scale = float(c.get("ref") or 0.0), float(c.get("scale") or 1.0) or 1.0
    vals = main["value"].to_numpy(dtype=float)
    grp = main["group"].astype(str).to_numpy()
    subj = main["subject"].astype(str).to_numpy() if "subject" in main.columns else None
    rows = {str(r.group): r for r in summ.itertuples()}
    n_by = {str(r.group): int(r.n) for r in summ.itertuples()}
    cells = []
    for i, g in enumerate(groups):
        m = (grp == g) & np.isfinite(vals)
        r = rows.get(g)
        cells.append(Cell(pos=float(i), slot=1.0, key=g, color=p.color(g), values=vals[m], index=i, x=g,
                          center=_num(getattr(r, "center", np.nan)), lo=_num(getattr(r, "lo", np.nan)),
                          hi=_num(getattr(r, "hi", np.nan)), n=n_by.get(g, 0), title=f"<b>{esc(g)}</b>",
                          labels=subj[m] if subj is not None else None))
    lw = p.num("error_width", 1.6)
    p.ref_lines(categorical=True)
    median = c.get("effect") == "median_diff"

    # ---- raw data
    if paired and "subject" in main.columns:
        wide = main.assign(group=main["group"].astype(str)).pivot_table(
            index="subject", columns="group", values="value", aggfunc="first", observed=False)
        m = wide.reindex(columns=groups).to_numpy(dtype=float)
        c0 = np.tile(np.arange(k - 1, dtype=float), (len(m), 1))
        p.segments(c0.ravel(), m[:, :-1].ravel(), c0.ravel() + 1, m[:, 1:].ravel(), mix("#8C8C8C", p.panel_bg, 0.1),
                   p.num("line_width", 0.9), alpha=p.num("line_alpha", 0.5), z=Z_LINE)
        draw_points(p, cells, "aligned")
    else:
        draw_points(p, cells, p.opt("point_layout", "swarm"), half=p.num("jitter", 0.18))
    if o.get("show_summary", True):
        allv = vals[np.isfinite(vals)]
        gap = 0.012 * (float(np.ptp(allv)) if len(allv) > 1 else 1.0)
        C, V0, V1, HX, HY, HT = [], [], [], [], [], []
        for cell in cells:
            if not np.isfinite(cell.center):
                continue
            off = (-0.22 if cell.index == 0 else 0.22) if paired else 0.3
            for a, b in ((cell.lo, cell.center - gap), (cell.center + gap, cell.hi)):
                if np.isfinite(a) and np.isfinite(b) and b > a:
                    C.append(cell.pos + off); V0.append(a); V1.append(b)
            cell.raise_top(cell.hi)
            HX.append(cell.pos + off); HY.append(cell.center)
            what = "Median" if median else "Mean"
            spread = (f"Quartiles: {fmt(cell.lo)} – {fmt(cell.hi)}" if median
                      else f"± SD: {fmt(cell.hi - cell.center)}" if np.isfinite(cell.hi) else "")
            HT.append("<br>".join(t for t in (cell.title, f"{what}: {fmt(cell.center)}", spread, f"n = {cell.n}") if t))
        if C:
            p.segments(C, V0, C, V1, p.ink, lw, z=Z_SUMMARY)
            p.hover_spots(HX, HY, HT)
    draw_excluded(p, cells, False)                   # values excluded in the data table (raw-data axis only)

    # ---- effects
    tests = [str(g) for g in eff["group"]]
    e, lo, hi = (eff[n].to_numpy(dtype=float) for n in ("effect", "lo", "hi"))
    dg = dist["group"].astype(str).to_numpy() if len(dist) else np.array([])
    dy = dist["y"].to_numpy(dtype=float) if len(dist) else np.array([])
    dd = dist["d"].to_numpy(dtype=float) if len(dist) else np.array([])
    width = p.num("violin_width", 0.45)
    alpha = p.num("fill_alpha", 0.45)
    msize = p.num("effect_size", 7.0)
    control = str(c.get("control") or groups[0])
    name = str(c.get("effect_label") or "Difference")
    soft = mix(p.ink, p.panel_bg, 0.55)
    level = f"{float(c.get('ci') or 95):g}"

    def draw_effects(x_of, tr):
        for j, g in enumerate(tests):
            x = x_of(g)
            m = dg == g
            if width > 0 and m.any():
                ys, ds = tr(dy[m]), dd[m]
                p.poly(np.concatenate([[x], x + ds * width, [x]]), np.concatenate([[ys[0]], ys, [ys[-1]]]),
                       rgba(p.color(g), alpha), z=Z_BAND, key=g)
            if np.isfinite(lo[j]) and np.isfinite(hi[j]):
                p.segments([x], [tr(lo[j])], [x], [tr(hi[j])], p.ink, max(lw * 1.25, 1.5), z=Z_SUMMARY, key=g)
            if np.isfinite(e[j]):
                st = {"symbol": "circle", "d": msize, "fc": p.ink, "ec": p.panel_bg, "lw": 0.6, "alpha": 1.0}
                ci = (f"<br>{level}% CI: {fmt(lo[j])} – {fmt(hi[j])}" if np.isfinite(lo[j]) and np.isfinite(hi[j]) else "")
                text = (f"<b>{esc(g)} minus {esc(control)}</b><br>{esc(name)}: {fmt(e[j])}{ci}"
                        f"<br>{int(c.get('resamples') or 0)} bootstrap resamples (BCa)")
                p.scatter([x], [float(tr(e[j]))], st, z=Z_SUMMARY + 0.5, key=g, hovertext=[text],
                          hover="%{hovertext}<extra></extra>")

    if floating:
        tr = lambda v: ref + scale * np.asarray(v, dtype=float)       # noqa: E731
        draw_effects(lambda g: 2.0, tr)
        p.line([0.0, 2.0 + width + 0.1], [ref, ref], soft, 0.8, z=Z_REF)
        if np.isfinite(e[0]):
            p.line([1.0, 2.0 + width + 0.1], [float(tr(e[0]))] * 2, soft, 0.8, z=Z_REF)
        labels = [f"{groups[0]}\nN = {n_by.get(groups[0], 0)}", f"{groups[1]}\nN = {n_by.get(groups[1], 0)}",
                  f"{tests[0]}\nminus\n{control}"]
        ax = p.cat_axis(labels, which="x", pad=0.6)
        ax.hi = 2.0 + max(width, 0.25) + 0.15
        ax.grid_ok = False
        p.num_axis("y", "y", pad=0.07)           # y_min / y_max: the raw-data axis
        pn = p.panel
        pn.x.title, pn.y.title = p.labels.get("x", ""), p.labels.get("y", "")
        fs = p.fonts["tick"]
        tick_w = p.measure("−888.8", fs * PT)[0]
        title_h = p.fpx["axis_title"] * 1.25
        pn.extra_r = 4.0 * p.k * PT + 5 + tick_w + 6 + title_h

        def effect_axis():
            """The floating axis: the data axis relabelled in effect units."""
            y0, y1 = sorted((pn.y.lo, pn.y.hi))
            e0, e1 = sorted(((y0 - ref) / scale, (y1 - ref) / scale))
            target = int(np.clip(pn.h / (p.fpx["tick"] * 2.3), 2, 8))
            ticks = ticks_between(e0, e1, nice_step(e1 - e0, target))
            lwa = float(p.theme.get("axis_width") or 0)
            if lwa > 0 and p.theme.get("frame", "L") != "none":
                p.shape("line", 1, 0, 1, 1, xref="domain", yref="domain", color=p.axis_color, lw=lwa, layer="above")
            tl = 0.0 if p.theme.get("tick_dir") == "none" else 4.0 * p.k * PT
            frac = tl / max(pn.w, 1.0)
            for t in ticks:
                y = ref + scale * t
                if tl:
                    p.shape("line", 1, y, 1 + frac, y, xref="domain", color=p.axis_color, lw=lwa if lwa > 0 else 0.6,
                            layer="above")
                p.text(1.0, y, fmt(t), size=fs, xref="domain", xanchor="left", xshift=tl + 4)
            bold = bool(p.theme.get("axis_title_bold"))
            p.text(1.0, 0.5, name, size=p.fonts["axis_title"], xref="domain", yref="domain", xanchor="center",
                   xshift=tl + 5 + tick_w + 6 + title_h / 2, angle=-90, bold=bold)
        p.hooks[2].append(effect_axis)
    else:
        ax = p.cat_axis([f"{g}\nN = {n_by.get(g, 0)}" for g in groups], which="x", pad=0.6)
        ax.hi = k - 1 + 0.6 + (0.15 if width > 0.3 else 0.0)
        ax.grid_ok = False
        p.num_axis("y", "y", pad=0.07)           # y_min / y_max: the raw-data axis
        main_pn.y.title = p.labels.get("y", "")
        pn2 = p.new_panel()
        p.panel = pn2
        p.hline(0.0, color=soft, lw=0.8)
        where = {g: float(i) for i, g in enumerate(groups)}
        draw_effects(lambda g: where[g], lambda v: np.asarray(v, dtype=float))
        ax2 = p.cat_axis([""] + [f"{g}\nminus\n{control}" for g in tests], which="x", pad=0.6)
        ax2.lo, ax2.hi = ax.lo, ax.hi
        ax2.grid_ok = False
        ax2.matches = "x" + main_pn.suffix
        fin = np.concatenate([e, lo, hi, dy, [0.0]])
        fin = fin[np.isfinite(fin)]
        p.num_axis("y", "effect", data=(float(fin.min()), float(fin.max())), pad=0.08)    # effect_min / effect_max
        pn2.y.title = name
        pn2.x.title = p.labels.get("x", "")
        p.panel = main_pn
        p.grid = {"panels": [main_pn, pn2], "ncols": 1, "nrows": 2, "row_px": [None, 0.3 * p.fh], "vpad": 0.6}
    for g in groups:
        p.lg_point(g, point_style(p.opt("point_shape", "circle"), p.color(g), min(p.num("point_size", 4.5), 9), 1.0,
                                  p.opt("point_color", "group"), ink=p.ink), key=g)
    p.legend_auto = "none"


# ==================================================================== venn
def venn(p: Plot):
    o, c = p.o, p.computed
    pn = p.panel
    circles, regions, names = p.frames["circles"], p.frames["regions"], p.frames["names"]
    xlim, ylim = c.get("xlim") or [-1.2, 2.2], c.get("ylim") or [-1.2, 1.2]
    alpha = p.num("fill_alpha", 0.4)
    outline = p.opt("outline", "match")
    lw = p.num("outline_width", 1.5) if outline != "none" else 0.0
    sizes = {str(s["name"]): s.get("size") for s in c.get("sets") or []}
    sets = [str(s) for s in dict.fromkeys(circles["set"].astype(str))]
    cs = circles["set"].astype(str).to_numpy()
    cx, cy = circles["x"].to_numpy(dtype=float), circles["y"].to_numpy(dtype=float)
    for s in sets:
        m = cs == s
        p.poly(cx[m], cy[m], rgba(p.color(s), alpha), z=Z_FILL, key=s,
               hover_text=f"<b>{esc(s)}</b><br>{sizes.get(s, '')} members")
    if lw > 0:
        for s in sets:
            m = cs == s
            p.line(cx[m], cy[m], edge_color(outline, p.color(s), p.ink), lw, z=Z_FILL + 0.5, key=s, note=False)
    fs = float(o.get("label_size") or p.fonts["base"])
    total = c.get("total") or 0
    hx, hy, ht = [], [], []
    for r in regions.itertuples():
        if r.text:
            p.text(float(r.x), float(r.y), str(r.text), size=fs)
        members = str(r.key).split("&")
        only = "Only in " if len(members) == 1 and len(sets) > 1 else "In "
        hx.append(float(r.x)); hy.append(float(r.y))
        ht.append(f"<b>{only}{esc(' and '.join(members))}</b><br>{int(r.count)} of {int(total)} ({float(r.pct):.1f}%)")
    if hx:
        p.hover_spots(hx, hy, ht, size_px=max(fs * PT * 2.2, 18))
    dark = luminance(p.panel_bg) < 0.4
    for r in names.itertuples():
        if r.text:
            col = p.color(r.set)
            p.text(float(r.x), float(r.y), str(r.text), size=fs, bold=True, color=col if dark else darken(col, 0.25),
                   yanchor=str(r.va))
    for which, (a, b) in (("x", xlim), ("y", ylim)):
        ax = pn.axis(which)
        ax.kind, ax.lo, ax.hi, ax.scale = "num", float(a), float(b), "linear"
        ax.visible = ax.show_labels = ax.show_ticks = ax.show_line = ax.grid_ok = False
    pn.aspect = (ylim[1] - ylim[0]) / max(xlim[1] - xlim[0], 1e-9)
    pn.background = False
    p.title_span = "rect"
    p.legend_auto = "none"


# =================================================================== upset
def upset(p: Plot):
    o, c = p.o, p.computed
    sets_df, inter, mat = p.frames["sets"], p.frames["intersections"], p.frames["matrix"]
    names = [str(s) for s in sets_df["set"]]
    sizes = sets_df["size"].to_numpy(dtype=float)
    ids = [str(i) for i in inter["id"]]
    counts = inter["count"].to_numpy(dtype=float)
    labels = [str(t) for t in inter["label"]]
    k, n = len(ids), len(names)
    col_i, col_s = p.color("Intersection size"), p.color("Set size")
    show_sets = bool(c.get("show_set_sizes", True))
    bw = p.num("bar_width", 0.6)
    total = float(c.get("total") or 0) or 1.0
    bars_pn = p.panel
    fs = p.fonts["tick"] * 0.85

    # ---- intersection sizes
    hover = [f"<b>{esc(l)}</b><br>{int(v)} members only in {'this set' if ' ∩ ' not in l else 'these sets'}"
             f" ({v / total * 100:.1f}%)" for l, v in zip(labels, counts)]
    p.bars(np.arange(k), counts, bw, colors=[col_i] * k, z=Z_FILL, hovertext=hover)
    texts = [str(t) if t is not None else "" for t in inter["text"]]
    ax = p.cat_axis([""] * k, which="x", pad=0.6)
    ax.lo, ax.hi = -0.6, k - 0.4
    ax.show_labels = ax.show_ticks = ax.show_line = ax.grid_ok = False
    p.num_axis("y", None, zero=True, data=(0.0, float(counts.max()) if k else 1.0), pad=0.05,
               pad_hi=0.12 if any(texts) else 0.05)
    bars_pn.y.title = p.labels.get("y", "")

    def bar_labels():
        if not any(texts):
            return
        widest = max(p.measure(esc(t), fs * PT)[0] for t in texts if t)
        size = fs * min(1.0, 0.95 * bars_pn.w / max(k, 1) / max(widest, 1e-9))   # shrink to the bar spacing
        if size < 4.5:
            return                                   # unreadable: the hover still gives the counts
        for i, (v, t) in enumerate(zip(counts, texts)):
            if t:
                p.text(i, float(v), t, size=size, yanchor="bottom", yshift=2, panel=bars_pn)
    p.hooks[2].append(bar_labels)

    # ---- dot matrix
    mat_pn = p.new_panel()
    p.panel = mat_pn
    axm = p.cat_axis([""] * k, which="x", pad=0.6)
    axm.lo, axm.hi = -0.6, k - 0.4
    axm.show_labels = axm.show_ticks = axm.show_line = axm.grid_ok = False
    axm.matches = "x" + bars_pn.suffix
    aym = p.cat_axis(names, which="y", pad=0.5, invert=True)
    aym.show_ticks = aym.show_line = aym.grid_ok = False
    aym.label_pad = 3.0
    band = mix(p.ink, p.panel_bg, 0.94)
    for j in range(0, n, 2):
        p.shape("rect", 0, j - 0.5, 1, j + 0.5, xref="domain", fill=band)
    member = mat["member"].to_numpy(dtype=float) > 0
    mi = np.array([ids.index(str(i)) for i in mat["id"]], dtype=float)
    ms = np.array([names.index(str(s)) for s in mat["set"]], dtype=float)
    d = p.num("point_size", 8.0)
    row_px = float(np.clip(1.75 * p.fpx["tick"], 12.0, 0.5 * p.fh / max(n, 1)))
    d = min(d, 0.8 * row_px / PT)
    off = {"symbol": "circle", "d": d, "fc": mix(p.ink, p.panel_bg, 0.82), "ec": "none", "lw": 0.0, "alpha": 1.0}
    on = dict(off, fc=col_i)
    tr_off = p.scatter(mi[~member], ms[~member], off, z=Z_POINT, note=False)
    X0, Y0, Y1 = [], [], []
    for i in range(k):
        rws = ms[member & (mi == i)]
        if len(rws) > 1:
            X0.append(i); Y0.append(rws.min()); Y1.append(rws.max())
    if X0:
        p.segments(X0, Y0, X0, Y1, col_i, p.num("line_width", 1.6), z=Z_POINT + 0.1, note=False)
    tr_on = p.scatter(mi[member], ms[member], on, z=Z_POINT + 0.2, note=False,
                      hovertext=[hover[int(i)] for i in mi[member]], hover="%{hovertext}<extra></extra>")

    def fit_dots():                                  # dots never wider than their column
        dd = round(min(d * PT, 0.8 * mat_pn.w / max(k, 1)), 2)
        tr_off["marker"]["size"] = tr_on["marker"]["size"] = dd
    p.hooks[2].append(fit_dots)
    panels = [bars_pn, mat_pn]

    # ---- set sizes
    if show_sets:
        set_pn = p.new_panel()
        p.panel = set_pn
        flip, p.flip = p.flip, True
        try:
            p.bars(np.arange(n), sizes, min(bw, 0.7), colors=[col_s] * n, z=Z_FILL,
                   hovertext=[f"<b>{esc(s)}</b><br>{int(v)} members" for s, v in zip(names, sizes)])
        finally:
            p.flip = flip
        ays = p.cat_axis([""] * n, which="y", pad=0.5, invert=True)
        ays.show_labels = ays.show_ticks = ays.show_line = ays.grid_ok = False
        ays.matches = "y" + mat_pn.suffix
        top = float(sizes.max()) if n and sizes.max() > 0 else 1.0
        p.num_axis("x", None, data=(0.0, top), lo=0.0, pad_hi=0.06)
        set_pn.x.lo, set_pn.x.hi = set_pn.x.hi, 0.0           # bars grow to the left
        set_pn.x.user_angle = False
        set_pn.x.title = p.labels.get("x", "")
        set_pn.y.grid_ok = False
        blank = Panel(len(p.panels), {}, {})                  # the empty corner above the set sizes
        blank.background = False
        p.panels.append(blank)
        panels = [blank, bars_pn, set_pn, mat_pn]
        p.grid = {"panels": panels, "ncols": 2, "nrows": 2, "row_px": [None, row_px * n], "vpad": 0.45,
                  "col_frac": [0.22, 0.78]}
    else:
        p.grid = {"panels": panels, "ncols": 1, "nrows": 2, "row_px": [None, row_px * n], "vpad": 0.45}
    for pn in panels:
        pn.background = False
    p.panel = bars_pn
    p.title_span = "rect"
    p.legend_auto = "none"


# ============================================================== dot matrix
def dot_matrix(p: Plot):
    o, c = p.o, p.computed
    pn = p.panel
    df = p.frames["main"]
    key = p.frames.get("size_key")
    xs, ys = [str(v) for v in c.get("x_levels") or []], [str(v) for v in c.get("y_levels") or []]
    nx, ny = len(xs), len(ys)
    xi = np.array([xs.index(str(v)) for v in df["x"]], dtype=float)
    yi = np.array([ys.index(str(v)) for v in df["y"]], dtype=float)
    d = df["d"].to_numpy(dtype=float)
    col = df["color"].to_numpy(dtype=float)
    size = df["size"].to_numpy(dtype=float)
    ok = np.isfinite(d) & (d > 0)
    has_color, has_size = bool(c.get("has_color")), bool(c.get("has_size"))
    vmin, vmax = float(c.get("vmin", 0.0)), float(c.get("vmax", 1.0))
    if not vmax > vmin:
        vmin, vmax = vmin - 0.5, vmin + 0.5
    stops = o.get("_colormap") or ["#440154", "#21918C", "#FDE725"]
    if len(stops) == 1:
        stops = stops * 2
    cscale = [[i / (len(stops) - 1), s] for i, s in enumerate(stops)]
    neutral = mix(p.ink, p.panel_bg, 0.3)
    outline = bool(o.get("dot_outline"))
    slab, clab = esc(c.get("size_label") or "Size"), esc(c.get("color_label") or "Color")
    p.ref_lines(categorical=True)

    def texts(m):
        out = []
        for i in np.nonzero(m)[0]:
            t = f"<b>{esc(ys[int(yi[i])])}</b> × <b>{esc(xs[int(xi[i])])}</b>"
            if has_size:
                t += f"<br>{slab}: {fmt(size[i])}"
            if has_color:
                t += f"<br>{clab}: {fmt(col[i])}"
            out.append(t)
        return out

    st = {"symbol": "circle", "d": 1.0, "fc": neutral, "ec": p.ink if outline else "none",
          "lw": 0.6 if outline else 0.0, "alpha": 1.0}
    traces = []
    colored = ok & np.isfinite(col) if has_color else np.zeros(len(d), dtype=bool)
    plain = ok & ~colored
    tr_c = None
    # a faceted graph has one colour bar, carried by the first panel that has coloured dots
    own_bar = bool(o.get("show_colorbar", True)) and not (p.faceted and getattr(p, "_dm_bar", False))
    if colored.any():
        tr_c = p.scatter(xi[colored], yi[colored], st, size=list(d[colored]), note=False, hovertext=texts(colored),
                         hover="%{hovertext}<extra></extra>")
        tr_c["marker"].update(color=[float(v) for v in col[colored]], colorscale=cscale, cmin=vmin, cmax=vmax,
                              showscale=own_bar)
        traces.append((tr_c, d[colored]))
    if plain.any():
        st2 = dict(st, fc=mix(p.ink, p.panel_bg, 0.7) if has_color else neutral)
        tr_p = p.scatter(xi[plain], yi[plain], st2, size=list(d[plain]), note=False, hovertext=texts(plain),
                         hover="%{hovertext}<extra></extra>")
        traces.append((tr_p, d[plain]))
    p.cat_axis(xs, which="x", pad=0.6)
    p.cat_axis(ys, which="y", pad=0.6, invert=True)
    p.axis_titles()
    showscale = tr_c is not None and own_bar
    bar_w, bar_gap = 0.13 * 96, 0.14 * 96
    if showscale:
        tick_fs = p.fpx["tick"] * 0.9
        tick_w = max(p.measure(fmt(v, 3), tick_fs)[0] for v in (vmin, vmax, (vmin + vmax) / 2)) + 8
        room = bar_gap + bar_w + tick_w + 6 + (p.fpx["legend"] * 1.35 if clab else 0)
        if p.faceted:                                # the room is reserved beside the last column of the grid
            p._dm_bar = True
            p.hooks[0].append(lambda: setattr(p.grid["panels"][p.grid["ncols"] - 1], "extra_r", room))
        else:
            pn.extra_r = room
    d_all = p.full_frames["main"]["d"].to_numpy(dtype=float)       # panels of a faceted graph shrink together
    d_all = d_all[np.isfinite(d_all) & (d_all > 0)]
    dmax = float(d_all.max()) if len(d_all) else 1.0
    key_d = [float(v) for v in key["d"]] if key is not None and len(key) else []
    if has_size and o.get("show_size_legend", True) and key_d:
        # the key is laid out before the final cell size is known: start from an estimate of the shrink factor
        k_est = min(1.0, 0.96 * min(0.5 * p.W * 72 / (nx + 0.2), 0.65 * p.H * 72 / (ny + 0.2)) / max(dmax, 1e-9))
        p.size_key = {"title": str(c.get("size_label") or "Size"), "values": [float(v) for v in key["value"]],
                      "d": [v * k_est for v in key_d], "labels": [str(v) for v in key["label"]],
                      "color": rgba(neutral, 1.0)}

    def fit():
        l, b, r, t = pn.rect
        cw, ch = (r - l) / max(nx + 0.2, 1), (t - b) / max(ny + 0.2, 1)
        kf = min(1.0, 0.96 * min(cw, ch) / PT / max(dmax, 1e-9))
        for tr, dia in traces:
            tr["marker"]["size"] = [round(float(v) * kf * PT, 2) for v in dia]
        if p.size_key:
            p.size_key["d"] = [v * kf for v in key_d]
        if showscale:
            if p.faceted:                            # right of the whole grid, centred on it
                _, b, r, t = p._box
            h = min(t - b, 2.2 * 96)
            tr_c["marker"]["colorbar"] = {
                "x": (r + bar_gap) / p.fw, "xanchor": "left", "y": (b + t) / 2 / p.fh, "yanchor": "middle",
                "thickness": round(bar_w, 1), "len": round(h, 1), "lenmode": "pixels", "thicknessmode": "pixels",
                "outlinewidth": 0, "ticks": "outside", "ticklen": 3, "tickwidth": 0.8, "tickcolor": p.axis_color,
                "tickfont": {"size": round(p.fpx["tick"] * 0.9, 2), "color": p.ink}, "xpad": 0, "ypad": 0,
                "title": {"text": clab, "side": "right", "font": {"size": round(p.fpx["legend"], 2), "color": p.ink}}}
    p.hooks[2].append(fit)
    p.legend_auto = "none"


DRAWERS = {"superplot": superplot, "estimation_plot": estimation_plot, "venn": venn, "upset": upset,
           "dot_matrix": dot_matrix}
