"""Kaplan–Meier survival curves with censor marks, CI bands and a risk table."""
from __future__ import annotations

import numpy as np

from .. import markup
from .base import LINE_STYLES, PT, Plot, Z_LINE, Z_POINT, darken, esc, fmt, luminance, mix


def _risk_lookup(risk, g: str):
    """Numbers at risk of one group as (times, n) sorted by time."""
    if risk is None or not len(risk):
        return None
    r = risk[risk["group"].astype(str) == g]
    if not len(r):
        return None
    t, n = r["time"].to_numpy(dtype=float), r["n"].to_numpy(dtype=float)
    order = np.argsort(t)
    return t[order], n[order]


def survival(p: Plot):
    o = p.o
    curve, censor, risk = p.frames["curve"], p.frames.get("censor"), p.frames.get("risk")
    groups = [str(g) for g in (p.computed.get("groups") or curve["group"].astype(str).unique())]
    pct = bool(p.computed.get("percent"))
    top = 100.0 if pct else 1.0
    cumulative = bool(p.computed.get("cumulative"))
    base_lw = p.num("line_width", 1.8)
    xlab = markup.html(p.labels.get("x") or "Time")
    what = "Cumulative incidence" if cumulative else "Survival"
    unit = "%" if pct else ""
    p.ref_lines()
    cg = curve["group"].astype(str).to_numpy()
    summary = {str(s["group"]): s for s in (p.computed.get("summary") or [])}
    t_max = 0.0
    for g in groups:
        m, col = cg == g, p.color(g)
        lw = p.sty(g).get("line_width", base_lw)
        pat = LINE_STYLES[p.sty(g).get("line_style", "solid")]
        t, s = curve["time"].to_numpy(dtype=float)[m], curve["surv"].to_numpy(dtype=float)[m]
        if not len(t):
            continue
        t_max = max(t_max, float(np.nanmax(t)))
        if o.get("show_ci"):
            lo, hi = curve["lo"].to_numpy(dtype=float)[m], curve["hi"].to_numpy(dtype=float)[m]
            p.band(t, lo, hi, col, 0.16, key=g, shape="hv")
        # hover: time, survival and the number at risk (exact if the frame has it, else from the risk table)
        look = _risk_lookup(risk, g)
        exact = curve["n_risk"].to_numpy(dtype=float)[m] if "n_risk" in curve.columns else None
        texts = []
        for i, (a, b) in enumerate(zip(t, s)):
            txt = f"<b>{esc(g)}</b><br>{xlab}: {fmt(a)}<br>{what}: {fmt(b, 3)}{unit}"
            if exact is not None and np.isfinite(exact[i]):
                txt += f"<br>At risk: {int(exact[i])}"
            elif look is not None:
                k = int(np.searchsorted(look[0], a, side="right")) - 1
                if k >= 0 and np.isfinite(look[1][k]):
                    txt += (f"<br>At risk: {int(look[1][k])}" if look[0][k] == a
                            else f"<br>At risk at {fmt(look[0][k])}: {int(look[1][k])}")
            sm = summary.get(g)
            if sm:
                txt += f"<br>{sm.get('events')} events / {sm.get('n')} subjects"
            texts.append(txt)
        p.line(t, s, col, lw, z=Z_LINE, key=g, shape="hv", note=False, hovertext=texts, pattern=pat,
               hover="%{hovertext}<extra></extra>")
        if o.get("show_censors", True) and censor is not None and len(censor):
            c = censor[censor["group"].astype(str) == g]
            if len(c):
                t_max = max(t_max, float(c["time"].max()))
                st = {"symbol": "line-ns", "d": max(lw * 3.6, 6.0), "fc": col, "ec": col,
                      "lw": max(lw * 0.6, 0.8), "alpha": 1.0}
                p.scatter(c["time"].to_numpy(dtype=float), c["surv"].to_numpy(dtype=float), st, z=Z_POINT, key=g,
                          note=False, hover=f"<b>{esc(g)}</b><br>Censored at {xlab}: %{{x:.4~g}}<extra></extra>")
        p.lg_line(g, col, lw, pat)
    lw = base_lw
    if o.get("median_line"):
        half = top / 2
        meds = [(str(d["group"]), d.get("median")) for d in (p.computed.get("medians") or [])]
        meds = [(g, float(v)) for g, v in meds if v is not None and np.isfinite(v)]
        if meds:
            mlw = max(0.7, lw * 0.45)
            p.line([0, max(v for _, v in meds)], [half, half], mix(p.ink, p.panel_bg, 0.35), mlw, pattern=(3, 2.5),
                   z=Z_LINE - 0.5, note=False)
            for g, v in meds:
                p.line([v, v], [0, half], p.color(g), mlw, pattern=(3, 2.5), z=Z_LINE - 0.5, key=g, note=False)
                p.hover_spots([v], [half], [f"<b>{esc(g)}</b><br>Median {what.lower()} time: {fmt(v)}"], key=g)
    if o.get("show_p", True) and p.computed.get("p_label"):
        p.text(0.04, 0.95 if cumulative else 0.06, p.computed["p_label"], xref="domain", yref="domain",
               xanchor="left", yanchor="top" if cumulative else "bottom")
    p.num_axis("x", "x", data=(0.0, t_max or 1.0), lo=0.0, pad_hi=0.03)
    times = p.computed.get("risk_times") or []
    if o.get("risk_table") and len(times) > 1 and not p.panel.x.step and p.panel.x.scale == "linear":
        p.panel.x.step = float(times[1] - times[0])  # ticks under the risk-table columns
    p.num_axis("y", "y", data=(0.0, top), lo=0.0, hi=top, pad_hi=0.03)
    p.axis_titles()
    if o.get("risk_table") and risk is not None and len(risk):
        _risk_table(p, risk, groups)


def _risk_table(p: Plot, risk, groups: list[str]):
    """Numbers at risk under the x axis: a second panel that shares the time
    axis, one row per group, columns at ``computed.risk_times``."""
    main = p.panel
    fs = p.fonts["tick"] * 0.92
    tab = p.new_panel()
    tab.background = False
    n = len(groups)
    dark_bg = luminance(p.bg) < 0.5
    cols = [p.color(g) if dark_bg else darken(p.color(g), 0.1) for g in groups]
    ax = p.cat_axis(groups, which="y", pad=0.5, invert=True, panel=tab)
    ax.show_labels = ax.show_ticks = ax.show_line = ax.grid_ok = False      # group names are written by hand below
    tx = tab.x                                       # same time axis as the curves, drawn invisibly
    tx.kind, tx.lo, tx.hi, tx.scale, tx.step = "num", main.x.lo, main.x.hi, main.x.scale, main.x.step
    tx.show_labels = tx.show_ticks = tx.show_line = tx.grid_ok = False
    tx.matches = "x" + main.suffix
    x0, x1 = sorted((main.x.lo, main.x.hi))
    rg = risk["group"].astype(str).to_numpy()
    widest = 0.0
    for i, g in enumerate(groups):
        r = risk[rg == g]
        for t, k in zip(r["time"].to_numpy(dtype=float), r["n"].to_numpy(dtype=float)):
            if x0 - 1e-9 <= t <= x1 + 1e-9 and np.isfinite(k) and not (main.x.is_log and t <= 0):
                p.text(t, i, f"{int(k)}", size=fs, color=cols[i], panel=tab)
                widest = max(widest, p.measure(f"{int(k)}", fs * PT)[0])
    p.text(0.0, 1.0, "Number at risk", size=fs, bold=True, xref="domain", yref="domain", xanchor="left",
           yanchor="bottom", panel=tab, yshift=2)
    off = widest / 2 + 6                             # keep group names clear of the first column
    for i, g in enumerate(groups):
        p.text(0.0, i, g, size=fs, color=cols[i], xref="domain", xanchor="right", xshift=-off, panel=tab)
    ax.reserve = off + max(p.measure(esc(g), fs * PT)[0] for g in groups) + 2
    row_h, title_h = fs * PT * 1.45, fs * PT * 1.7
    tab.extra_t = title_h
    p.grid = {"panels": [main, tab], "ncols": 1, "nrows": 2, "row_px": [None, n * row_h], "vpad": 0.3}


DRAWERS = {"survival": survival}
