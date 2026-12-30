"""XY graphs: scatter, line, dose–response, bubble (render type ``xy``)."""
from __future__ import annotations

import numpy as np

from .. import markup
from ..mpl.xy import wrap_fit_label
from .base import (CENTER_NAMES, ERROR_NAMES, LINE_CYCLE, LINE_STYLES, PT, SHAPE_CYCLE, Plot, Z_LINE,
                   Z_POINT, Z_SUMMARY, esc, fmt, lst, marker, mix, nice_step, point_style, rgba, ticks_between)


def xy(p: Plot):
    o = p.o
    p.ref_lines()
    main = p.frames["main"]
    summ, fit = p.frames.get("summary"), p.frames.get("fit")
    series = [str(s) for s in p.computed.get("series", [])]
    mode = p.computed.get("mode", "points")
    has_summary = mode in ("summary", "both") and summ is not None and len(summ)
    raw = mode in ("points", "both") or not has_summary
    show_points = bool(o.get("show_points", True))
    has_size = bool(p.computed.get("has_size")) and "size" in main.columns
    has_label = bool(p.computed.get("has_label")) and "label" in main.columns
    size, alpha, lw = p.num("point_size", 6), p.num("point_alpha", 0.9), p.num("line_width", 1.5)
    base_size, base_lw = size, lw
    shape_opt, ls_opt, connect = o.get("point_shape") or "circle", o.get("line_style") or "solid", o.get("connect") or "none"
    log_x, log_y = (o.get("x_scale") in ("log10", "log2")), (o.get("y_scale") in ("log10", "log2"))
    xlab, ylab = markup.html(p.labels.get("x") or "X"), markup.html(p.labels.get("y") or "Y")
    size_label = esc(p.computed.get("size_label") or o.get("size") or "Size")
    cname = CENTER_NAMES.get(p.computed.get("center"), "Mean")
    ename = ERROR_NAMES.get(p.computed.get("error"))

    grp = main["group"].astype(str).to_numpy()
    X, Y = main["x"].to_numpy(dtype=float), main["y"].to_numpy(dtype=float)
    S = main["size"].to_numpy(dtype=float) if has_size else None
    L = main["label"].to_numpy(dtype=object) if has_label else None
    S_all = p.full_frames["main"]["size"].to_numpy(dtype=float) if has_size else None     # same scale in all facets
    smax = float(np.nanmax(np.where(S_all > 0, S_all, np.nan))) if has_size and np.any(S_all > 0) else None
    d_max = p.num("size_max", 22)
    fit_labels = {str(f["group"]): f["label"] for f in (p.computed.get("fits") or [])}
    sgrp = summ["group"].astype(str).to_numpy() if has_summary else None
    fgrp = fit["group"].astype(str).to_numpy() if fit is not None and len(fit) else None
    xs_all, ys_all, fit_entries = [], [], []

    index = p.computed.get("series_index") or {}                 # keeps "auto" shapes when a series is hidden
    for i, s in enumerate(series):
        col = p.color(s)
        head = f"<b>{esc(s)}</b>"
        i = index.get(s, i)
        sty = p.sty(s)
        shape = sty.get("shape") or (SHAPE_CYCLE[i % len(SHAPE_CYCLE)] if shape_opt == "auto" else shape_opt)
        pat = LINE_CYCLE[i % len(LINE_CYCLE)] if ls_opt == "auto" else LINE_STYLES.get(ls_opt)
        own_ls = "line_style" in sty
        if own_ls:
            pat = LINE_STYLES[sty["line_style"]]
        size, lw = sty.get("size", base_size), sty.get("line_width", base_lw)
        st = point_style(shape, col, size, alpha, ink=p.ink)
        m = grp == s
        x, y = X[m], Y[m]
        sm = summ[sgrp == s] if has_summary else None
        # --- connecting line
        if connect in ("line", "step"):
            if has_summary:
                lx, ly = sm["x"].to_numpy(dtype=float), sm["center"].to_numpy(dtype=float)
            else:
                lx, ly = x, y
            order = np.argsort(lx, kind="stable")
            p.line(lx[order], ly[order], col, lw, z=Z_LINE, key=s, pattern=pat,
                   shape="hv" if connect == "step" else "linear", note=False)
        # --- summary: error bars / band and centre markers
        if has_summary and len(sm):
            cx, cc = sm["x"].to_numpy(dtype=float), sm["center"].to_numpy(dtype=float)
            lo, hi = sm["lo"].to_numpy(dtype=float), sm["hi"].to_numpy(dtype=float)
            ns = sm["n"].to_numpy() if "n" in sm.columns else [None] * len(sm)
            if log_y:
                lo = np.where(lo > 0, lo, np.nan)
            ok = np.isfinite(lo) & np.isfinite(hi) & np.isfinite(cc)
            texts = []
            for a, b, l_, h_, n_ in zip(cx, cc, lo, hi, ns):
                t = f"{head}<br>{xlab}: {fmt(a)}<br>{cname}: {fmt(p.real(s, b))}"
                if ename and np.isfinite(l_) and np.isfinite(h_):
                    t += f"<br>{ename}: {fmt(p.real(s, l_))} – {fmt(p.real(s, h_))}"
                if n_ is not None:
                    t += f"<br>n = {fmt(n_)}"
                texts.append(t)
            tr = {"type": "scatter", "mode": "markers", "x": lst(cx), "y": lst(cc), "marker": marker(st),
                  "hovertext": texts, "hovertemplate": "%{hovertext}<extra></extra>"}
            if not show_points:
                tr["marker"] = {"size": 12, "opacity": 0, "color": col}
            if ok.any():
                if (o.get("error_style") or "bars") == "band":
                    order = np.argsort(cx[ok])
                    p.band(cx[ok][order], lo[ok][order], hi[ok][order], col, 0.2, key=s)
                else:
                    elw = max(0.8, lw * 0.7)
                    tr["error_y"] = {"type": "data", "symmetric": False, "color": col,
                                     "array": lst(np.where(ok, np.maximum(hi - cc, 0), np.nan)),
                                     "arrayminus": lst(np.where(ok, np.maximum(cc - lo, 0), np.nan)),
                                     "thickness": round(elw * PT, 2), "width": round(p.num("error_cap", 3) / 2 * PT, 2)}
                ys_all += [lo[ok], hi[ok]]
            p.add(tr, Z_SUMMARY, s)
            xs_all.append(cx); ys_all.append(cc)
        # --- individual points
        if raw and len(x):
            xs_all.append(x); ys_all.append(y)
            if show_points:
                hover = f"{head}<br>{xlab}: %{{x:.4~g}}<br>{ylab}: %{{y:.4~g}}"
                kw: dict = {}
                if has_label:
                    kw["text"] = ["" if (l is None or l != l) else esc(l) for l in L[m]]
                    hover = "<b>%{text}</b> · " + esc(s) + hover[len(head):]
                if has_size and smax:
                    sz = S[m]
                    d = np.where(np.isfinite(sz) & (sz > 0), d_max * np.sqrt(np.clip(sz, 0, None) / smax), 1.5)
                    order = np.argsort(-d, kind="stable")          # small bubbles on top
                    bst = dict(st)
                    if st["fc"] != "none":
                        bst.update(ec=p.panel_bg, lw=0.6)
                    if "text" in kw:
                        kw["text"] = [kw["text"][j] for j in order]
                    p.scatter(x[order], y[order], bst, size=np.maximum(d[order], 1.5), z=Z_POINT, key=s, note=False,
                              customdata=lst(sz[order]),
                              hover=hover + f"<br>{size_label}: %{{customdata:.4~g}}<extra></extra>", **kw)
                else:
                    faint = has_summary                            # replicates behind their mean
                    rst = point_style(shape, col, size * (0.65 if faint else 1.0),
                                      alpha * (0.45 if faint else 1.0), ink=p.ink)
                    p.scatter(x, y, rst, z=Z_POINT - (0.5 if faint else 0), key=s, note=False,
                              hover=hover + "<extra></extra>", **kw)
            else:                                    # hidden points still answer the mouse (e.g. on a plain line)
                p.add({"type": "scatter", "mode": "markers", "x": lst(x), "y": lst(y),
                       "marker": {"size": 10, "opacity": 0, "color": col},
                       "hovertemplate": f"{head}<br>{xlab}: %{{x:.4~g}}<br>{ylab}: %{{y:.4~g}}<extra></extra>"},
                      Z_POINT, s)
            if o.get("marginal_rug"):
                p.rug(x, col, "x", 0.025, key=s)
                p.rug(y, col, "y", 0.025, key=s)
        # --- fitted curve
        has_fit = False
        if fgrp is not None:
            ft = fit[fgrp == s]
            if len(ft):
                has_fit = True
                fx, fy = ft["x"].to_numpy(dtype=float), ft["y"].to_numpy(dtype=float)
                flo, fhi = ft["lo"].to_numpy(dtype=float), ft["hi"].to_numpy(dtype=float)
                if log_y:
                    fy = np.where(fy > 0, fy, np.nan)
                    flo = np.where(flo > 0, flo, np.nan)
                if o.get("fit_band", True):
                    p.band(fx, flo, fhi, col, 0.16, key=s)
                label = esc(fit_labels.get(s, "Fitted curve"))
                fit_pat = pat if connect == "none" or own_ls else None
                p.line(fx, fy, col, lw, z=Z_LINE + 0.2, key=s, pattern=fit_pat, note=False,
                       hover=f"{head} · fitted curve<br>{xlab}: %{{x:.4~g}}<br>Fitted {ylab}: %{{y:.4~g}}"
                             f"<br><i>{label}</i><extra></extra>")
                xs_all.append(fx)
                fit_entries.append((s, col, fit_pat, lw))
                ys_all.append(("fit", fy))
        # --- legend entry for the series
        with_line = connect != "none" or (has_fit and not show_points)
        lst_ = point_style(shape, col, min(size, 9), 1.0, ink=p.ink)
        if show_points and with_line:
            p.lg_line(s, col, lw, pat, st=lst_)
        elif with_line or not show_points:
            p.lg_line(s, col, lw, pat)
        else:
            p.lg_point(s, lst_)

    # ---- values excluded in the data table
    excl = p.frames.get("excluded")
    if excl is not None and len(excl):
        ex, ey = excl["x"].to_numpy(dtype=float), excl["y"].to_numpy(dtype=float)
        p.excluded_marks(ex, ey, note=False,
                         real=excl["real"].to_numpy(dtype=float) if "real" in excl.columns else None)
        xs_all.append(ex); ys_all.append(ey)

    # ---- legend extras: fit results and bubble sizes
    extra = False
    if fit_entries and o.get("fit_legend", True) and p.faceted:
        # fit results differ between panels: write them inside each panel instead of the legend
        lines = [(str(fit_labels[s_]).replace(" (R²", ", R²").rstrip(")") if " (R²" in str(fit_labels[s_])
                  else str(fit_labels[s_]), col) for s_, col, _, _ in fit_entries if s_ in fit_labels]
        fs = p.fonts["tick"] * 0.85

        def fit_notes():                             # shrink to the panel width, then stack the lines
            widest = max(p.measure(esc(t), fs * PT)[0] for t, _ in lines)
            sz = max(min(fs, fs * (p.panel.w - fs * PT) / max(widest, 1.0)), 4.0)
            for k, (t, col) in enumerate(lines):
                p.text(0, 1, t, size=sz, color=p.accent(col, 0.25), xref="domain", yref="domain", xanchor="left",
                       yanchor="top", xshift=0.5 * sz * PT, yshift=-(0.4 * sz + k * sz * 1.25) * PT)
        if lines:
            p.hooks[2].append(fit_notes)
    elif fit_entries and o.get("fit_legend", True):
        if len(series) == 1:
            p.legend_items = []
        for s, col, fit_pat, fit_lw in fit_entries:
            if s in fit_labels:
                p.lg_line(wrap_fit_label(fit_labels[s]), col, fit_lw, fit_pat, key=s)
                extra = True
    if has_size and smax and show_points and raw:
        smin = float(np.nanmin(np.where(S_all > 0, S_all, np.nan)))
        vals = [v for v in ticks_between(smin, smax, nice_step(smax - smin, 4)) if v > 0] if smax > smin else []
        vals = [vals[0], vals[len(vals) // 2], vals[-1]] if len(vals) > 3 else (vals or [smax])
        gray = mix(p.ink, p.panel_bg, 0.45)
        p.size_key = {"title": str(p.computed.get("size_label") or "Size"), "values": vals,
                      "d": [max(d_max * float(np.sqrt(v / smax)), 1.5) for v in vals],
                      "labels": [f"{v:g}" for v in vals], "color": rgba(gray, 0.6)}
        if len(series) == 1:
            p.legend_items = []
    if extra:
        p.legend_auto = "right"

    # ---- labels
    if has_label and raw:
        r = (d_max * 0.35) if has_size else base_size / 2
        p.label_points(X, Y, L, p.fonts["tick"] * 0.85, radius_pt=r, color=p.ink)

    # ---- axes: limits follow the data; fitted curves may not blow them up
    def extent(parts, log):
        core = [np.asarray(a, dtype=float) for a in parts if not isinstance(a, tuple)]
        v = np.concatenate(core) if core else np.array([])
        v = v[np.isfinite(v) & ((v > 0) if log else True)]
        if not len(v):
            return None
        lo, hi = float(v.min()), float(v.max())
        span = (hi - lo) or abs(hi) or 1.0
        for a in parts:
            if isinstance(a, tuple):                 # fitted values: allowed to widen the range a little
                f = np.asarray(a[1], dtype=float)
                f = f[np.isfinite(f) & ((f > 0) if log else True)]
                if len(f):
                    if log:
                        lo, hi = min(lo, max(f.min(), lo / 10)), max(hi, min(f.max(), hi * 10))
                    else:
                        lo, hi = min(lo, max(f.min(), lo - 0.5 * span)), max(hi, min(f.max(), hi + 0.5 * span))
        return lo, hi

    pad = 0.09 if has_size else 0.05
    p.num_axis("x", "x", data=extent(xs_all, log_x), pad=pad)
    p.num_axis("y", "y", data=extent(ys_all, log_y), pad=pad)
    p.axis_titles()
    if o.get("_inset") and not p.faceted and not p._in_inset:
        p.draw_inset(xy, o["_inset"])


DRAWERS = {"xy": xy}
