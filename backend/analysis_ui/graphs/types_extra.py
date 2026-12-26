"""Graph types that close gaps against current biology papers: rose plots
(circular histograms), MA plots, Manhattan plots and sample-attrition flow
diagrams (CONSORT style).

Same contract as ``types.py``: every ``_prep_*`` function does all the
computation and documents the payload (frames + computed) the three drawing
engines receive; the engines only draw.

Canvas payload (``rose`` and ``flow_diagram``)
----------------------------------------------
Both are drawings without data axes. Their geometry is computed here, once,
in one coordinate system with equal units on x and y, and handed to the
engines as three frames of primitives, drawn in this order:

  polys   id (int, one polygon per id, vertices in order), x, y, key (colour key or ""),
          style (what the polygon is — the engine maps it to fill / outline)
  lines   id (int, one open path per id), x, y, key, style
  texts   x, y, text ("\\n" separates lines), ha ("left" | "center" | "right"),
          va ("top" | "middle" | "bottom"), key, style

``computed["xlim"]``, ``["ylim"]`` bound the drawing. With ``computed["em"]``
true the unit is the *em* (the font size): the engine must draw the text no
larger than one unit and may add empty space around the drawing, but never
stretch it.
"""
from __future__ import annotations

import math
import re
import textwrap

import numpy as np
import pandas as pd

from ..analyses.extra import UNITS, circ_period, circ_summary, circ_unit_name, circ_units_hint, _clock
from ..core import options as opt
from ..core.context import Context
from ..core.errors import AnalysisError
from .registry import Prepared, graph
from .types import _label_text


class _Canvas:
    """Collects polygons, paths and texts for the canvas payload."""

    def __init__(self):
        self.p: list[tuple] = []
        self.l: list[tuple] = []
        self.t: list[dict] = []
        self._pid = 0
        self._lid = 0

    def poly(self, x, y, style: str, key: str = ""):
        self._pid += 1
        self.p += [(self._pid, float(a), float(b), key, style) for a, b in zip(x, y)]

    def line(self, x, y, style: str, key: str = ""):
        self._lid += 1
        self.l += [(self._lid, float(a), float(b), key, style) for a, b in zip(x, y)]

    def text(self, x, y, text: str, style: str, ha: str = "center", va: str = "middle", key: str = ""):
        self.t.append({"x": float(x), "y": float(y), "text": str(text), "ha": ha, "va": va, "key": key,
                       "style": style})

    def arrow(self, x0, y0, x1, y1, style: str, key: str = "", head: float = 0.7, half: float = 0.28):
        """A straight arrow: the shaft as a path, the head as a triangle."""
        d = math.hypot(x1 - x0, y1 - y0)
        if d <= 0:
            return
        ux, uy = (x1 - x0) / d, (y1 - y0) / d
        h = min(head, d)
        bx, by = x1 - ux * h, y1 - uy * h
        self.line([x0, bx + ux * h * 0.2], [y0, by + uy * h * 0.2], style, key)
        self.poly([x1, bx - uy * half, bx + uy * half], [y1, by + ux * half, by - ux * half], style + "_head", key)

    def frames(self) -> dict:
        cols = ["id", "x", "y", "key", "style"]
        return {"polys": pd.DataFrame(self.p, columns=cols), "lines": pd.DataFrame(self.l, columns=cols),
                "texts": pd.DataFrame(self.t, columns=["x", "y", "text", "ha", "va", "key", "style"])}


# ==================================================================== ROSE
def _nice_rings(vmax: float) -> list[float]:
    """Two to four round values in (0, vmax] for the radial grid."""
    if not vmax > 0:
        return []
    raw = vmax / 3
    mag = 10 ** math.floor(math.log10(raw))
    step = min((s for s in (1, 2, 2.5, 5, 10) if s * mag >= raw), default=10) * mag
    out = [round(step * i, 10) for i in range(1, 6) if step * i <= vmax * 1.0001]
    return out or [vmax]


def _fmt_ring(v: float, percent: bool) -> str:
    s = f"{v:g}"
    return s + "%" if percent else s


def _prep_rose(ctx: Context) -> Prepared:
    """Render type: rose (canvas payload, see the module docstring).

    frames
      polys   styles "wedge" (one per non-empty bin; key = group), "mean_head" (arrow head; key = group)
      lines   styles "ring", "spoke", "frame" (outer circle), "mean" (arrow shaft; key = group),
              "ci" (arc spanning the confidence interval of the mean direction; key = group)
      texts   styles "direction" (labels around the circle), "ring" (value of a grid ring),
              "panel" (group name above its panel, small multiples only)
      bins    group, bin (0-based), start, end (data units), count, value (count or % of the group),
              radius (0–1, what is drawn)  — for tests and tooltips, not drawn directly
    computed
      xlim, ylim, em = False
      groups, units, period, n_bins, scale ("area" | "length"), stat ("count" | "percent"), vmax,
      arrangement ("overlay" | "panels"), legend (bool: show a legend),
      stats   [{group, n, mean (data units; None when undefined), R, ci_lo, ci_hi, text}]
      note    one sentence with the mean direction and R of every group
    Colour keys are the groups.
    """
    units = ctx.opt("units", "degrees")
    period = circ_period(units, ctx.opt("period"))
    groups = ctx.groups(min_groups=1)
    if len(groups) > 12:
        raise AnalysisError(f"A rose plot can show at most 12 groups, but {len(groups)} were found.")
    names = list(groups)
    nb = int(ctx.opt("bins", 24) or 24)
    nb = min(max(nb, 4), 180)
    scale = ctx.opt("scale", "area")
    stat = ctx.opt("stat", "count")
    arrangement = ctx.opt("arrangement", "overlay") if len(names) > 1 else "overlay"
    to_rad = 2 * math.pi / period
    edges = np.linspace(0, 2 * math.pi, nb + 1)
    warnings: list[str] = []
    allv = np.concatenate(list(groups.values()))
    outside = int(((allv < 0) | (allv > period)).sum())
    if outside:
        warnings.append(f"{outside} value{'s' if outside != 1 else ''} outside 0–{period:g}{circ_unit_name(units)} "
                        "were wrapped onto the circle. Check that the right units are selected.")
    hint = circ_units_hint(allv, units, period)
    if hint:
        warnings.append(hint)
    rad, counts, values = {}, {}, {}
    for g, v in groups.items():
        th = (np.asarray(v, dtype=float) * to_rad) % (2 * math.pi)
        rad[g] = th
        idx = np.minimum((th / (2 * math.pi) * nb).astype(int), nb - 1)     # bin k holds [k, k + 1) · period / nb
        c = np.bincount(idx, minlength=nb)
        counts[g] = c
        values[g] = c / len(th) * 100 if stat == "percent" else c.astype(float)
    vmax = max(float(v.max()) for v in values.values())
    if not vmax > 0:
        raise AnalysisError("There are no values to plot yet.")

    def radius(v):
        return np.sqrt(np.asarray(v, dtype=float) / vmax) if scale == "area" else np.asarray(v, dtype=float) / vmax

    zero = {"top": math.pi / 2, "right": 0.0, "bottom": -math.pi / 2, "left": math.pi}.get(ctx.opt("zero", "top"),
                                                                                             math.pi / 2)
    sign = -1.0 if ctx.opt("clockwise", True) else 1.0

    def xy(theta, r, cx=0.0, cy=0.0):
        phi = zero + sign * np.asarray(theta, dtype=float)
        return cx + r * np.cos(phi), cy + r * np.sin(phi)

    # ---- panels: one for all groups (overlay) or one per group, on a grid
    PW, PH, TITLE = 2.72, 2.44, 0.5                   # cell size around a unit circle; room for a panel title
    if arrangement == "panels":
        PW, PH = 3.5, 2.6                             # the labels of neighbouring circles must not meet
        ncol = min(len(names), 2 if len(names) <= 4 else 3 if len(names) <= 9 else 4)
        nrow = math.ceil(len(names) / ncol)
        centers = {g: ((i % ncol) * PW, -(i // ncol) * (PH + TITLE)) for i, g in enumerate(names)}
        panels = [(g, centers[g], [g]) for g in names]
        xlim = [-PW / 2, (ncol - 1) * PW + PW / 2]
        ylim = [-(nrow - 1) * (PH + TITLE) - PH / 2, PH / 2 + TITLE]
    else:
        panels = [("", (0.0, 0.0), names)]
        xlim, ylim = [-PW / 2, PW / 2], [-PH / 2, PH / 2]
    cv = _Canvas()
    rings = _nice_rings(vmax)
    labels_mode = ctx.opt("direction_labels", "auto")
    if units == "hours":
        lab4 = ["00:00", "06:00", "12:00", "18:00"]
    elif units == "radians":
        lab4 = ["0", "π/2", "π", "3π/2"]
    elif units == "degrees":
        lab4 = ["0°", "90°", "180°", "270°"]
    else:
        lab4 = [f"{period * k / 4:g}" for k in range(4)]
    if labels_mode == "compass":
        lab4 = ["N", "E", "S", "W"]
    arc = np.linspace(0, 2 * math.pi, 145)
    show_rings = bool(ctx.opt("show_rings", True))
    stats_out, bins_rows = [], []
    summ = {g: circ_summary(th) for g, th in rad.items()}
    for title, (cx, cy), members in panels:
        if show_rings:
            for rv in rings:
                rr = float(radius(rv))
                if rr < 0.999:
                    cv.line(*xy(arc, rr, cx, cy), "ring")
            for k in range(8):
                x, y = xy([k * math.pi / 4] * 2, np.array([0.0, 1.0]), cx, cy)
                cv.line(x, y, "spoke")
        cv.line(*xy(arc, 1.0, cx, cy), "frame")
        for g in members:
            rr = radius(values[g])
            for k in range(nb):
                if counts[g][k] == 0:
                    continue
                a = np.linspace(edges[k], edges[k + 1], max(int(math.ceil(360 / nb / 3)) + 1, 3))
                x, y = xy(a, rr[k], cx, cy)
                cv.poly(np.r_[cx, x], np.r_[cy, y], "wedge", g)
        if show_rings:                                # ring values along a direction between two spokes
            for rv in rings:
                rr = float(radius(rv))
                x, y = xy(math.pi / 8, rr, cx, cy)
                cv.text(x, y, _fmt_ring(rv, stat == "percent"), "ring")
        if labels_mode != "none":
            for k, lab in enumerate(lab4):
                x, y = xy(k * math.pi / 2, 1.05, cx, cy)
                dx, dy = x - cx, y - cy
                ha = "center" if abs(dx) < 0.3 else ("left" if dx > 0 else "right")
                va = "middle" if abs(dy) < 0.3 else ("bottom" if dy > 0 else "top")
                cv.text(x, y, lab, "direction", ha, va)
        if title:
            cv.text(cx, cy + PH / 2 + TITLE * 0.5, f"{title} (n = {len(rad[title])})", "panel", "center", "middle", title)
        for g in members:
            s = summ[g]
            if not math.isfinite(s["mean"]):
                continue
            if ctx.opt("show_mean", True) and s["R"] > 0.02:
                x, y = xy([0.0, s["mean"]], np.array([0.0, s["R"]]), cx, cy)
                # the arrow head is sized relative to the unit circle
                cv.arrow(cx, cy, float(x[1]), float(y[1]), "mean", g, head=min(0.16, s["R"] * 0.6), half=0.06)
            if ctx.opt("show_ci", False) and math.isfinite(s["ci"]):
                a = np.linspace(s["mean"] - s["ci"], s["mean"] + s["ci"], max(int(math.degrees(2 * s["ci"]) / 3) + 2, 3))
                cv.line(*xy(a, 1.035, cx, cy), "ci", g)
    for g in names:
        s = summ[g]
        m = s["mean"] / to_rad if math.isfinite(s["mean"]) else None
        h = s["ci"] / to_rad if math.isfinite(s["ci"]) else None
        mt = "undefined" if m is None else (_clock(m) if units == "hours" else f"{m:.4g}{circ_unit_name(units)}")
        stats_out.append({"group": g, "n": int(s["n"]), "mean": m, "R": float(s["R"]),
                          "ci_lo": None if (m is None or h is None) else (m - h) % period,
                          "ci_hi": None if (m is None or h is None) else (m + h) % period,
                          "text": f"{g}: mean direction {mt}, R = {s['R']:.2f}, n = {s['n']}"})
        rr = radius(values[g])
        for k in range(nb):
            bins_rows.append({"group": g, "bin": k, "start": period * k / nb, "end": period * (k + 1) / nb,
                              "count": int(counts[g][k]), "value": float(values[g][k]), "radius": float(rr[k])})
    frames = cv.frames()
    bins = pd.DataFrame(bins_rows)
    bins["group"] = pd.Categorical(bins["group"], categories=names)
    frames["bins"] = bins
    note = "; ".join(s["text"] for s in stats_out) + "."
    if ctx.opt("show_mean", True):
        note += " The arrow points in the mean direction; its length is R (the outer circle is R = 1)."
    warnings.append(note)
    legend = arrangement == "overlay" and len(names) > 1
    return Prepared(frames=frames,
                    computed={"xlim": xlim, "ylim": ylim, "em": False, "groups": names, "units": units,
                              "period": period, "n_bins": nb, "scale": scale, "stat": stat, "vmax": vmax,
                              "arrangement": arrangement, "legend": legend, "stats": stats_out, "note": note,
                              "rings": rings},
                    color_keys=names, legend_title=(ctx.options.get("group") or "") if ctx.opt("layout") == "long" else "",
                    warnings=warnings)


graph(id="rose", name="Rose plot (circular histogram)", category="Distribution",
      description="Histogram of angles or times of day drawn around a circle, with the mean direction as an arrow.",
      features={"palette", "legend"}, prepare=_prep_rose,
      options=[
          *opt.group_layout(min_groups=1),
          opt.choice("units", "The values are", UNITS, default="degrees", section="Data"),
          opt.number("period", "Length of one full cycle", None, min=0, placeholder="e.g. 12", section="Data",
                     visible={"units": "custom"}),
          opt.integer("bins", "Number of bins", 24, min=4, max=180, section="Bars"),
          opt.choice("scale", "Bar size shows the value by", [("area", "Area (radius ∝ √value)"),
                                                              ("length", "Length (radius ∝ value)")],
                     default="area", section="Bars"),
          opt.choice("stat", "Bars show", [("count", "Number of values"), ("percent", "Percent of the group")],
                     default="count", section="Bars"),
          opt.choice("arrangement", "Several groups", [("overlay", "Overlaid in one circle"),
                                                       ("panels", "One circle per group")],
                     default="overlay", section="Bars"),
          opt.number("fill_alpha", "Fill opacity", 0.6, min=0.05, max=1, step=0.05, section="Bars"),
          opt.choice("outline", "Bar outline", [("panel", "Background color"), ("match", "Fill color"),
                                                ("black", "Black"), ("none", "None")], default="panel", section="Bars"),
          opt.boolean("show_mean", "Mean direction arrow (length = R)", True, section="Mean direction"),
          opt.boolean("show_ci", "95% CI of the mean direction (arc)", False, section="Mean direction"),
          opt.choice("zero", "Zero is at the", [("top", "Top"), ("right", "Right"), ("bottom", "Bottom"),
                                                ("left", "Left")], default="top", section="Circle"),
          opt.boolean("clockwise", "Values increase clockwise", True, section="Circle"),
          opt.choice("direction_labels", "Labels around the circle",
                     [("auto", "Values (degrees, clock times …)"), ("compass", "Compass points (N, E, S, W)"),
                      ("none", "None")], default="auto", section="Circle"),
          opt.boolean("show_rings", "Grid rings and spokes", True, section="Circle"),
          opt.number("label_size", "Label text size (pt)", None, min=3, max=30, step=0.5, section="Circle",
                     placeholder="auto"),
      ])


# ================================================================= MA PLOT
def _prep_ma_plot(ctx: Context) -> Prepared:
    """Render type: ma_plot.

    frames
      main   x (mean expression after the chosen transform), y (log fold change), status (factor:
             "Down", "Not significant", "Up"), label (chr; "" when the point is not labelled)
    computed
      y_threshold (≥ 0; draw horizontal lines at ±y_threshold when > 0), zero_line (bool),
      p_threshold, transform ("log10" | "log2" | "none"),
      counts {Down, "Not significant", Up}, n_missing_p (rows without an adjusted P value, drawn as
      not significant)
    Colour keys are the three status levels.
    """
    mv, ev, pv = ctx.var("mean"), ctx.var("effect"), ctx.var("p")
    lv = ctx.var("label", required=False)
    df = pd.DataFrame({"m": ctx.numeric(mv).to_numpy(), "y": ctx.numeric(ev).to_numpy(),
                       "p": ctx.numeric(pv).to_numpy()})
    df["label"] = (ctx.column(lv).astype(object).map(lambda v: "" if pd.isna(v) else str(v)).to_numpy() if lv else "")
    df = df[np.isfinite(df["m"]) & np.isfinite(df["y"])].reset_index(drop=True)
    warnings = []
    tr = ctx.opt("mean_transform", "log10")
    if tr in ("log10", "log2"):
        bad = int((df["m"] <= 0).sum())
        if bad:
            warnings.append(f"{bad} row{'s' if bad != 1 else ''} with a mean of 0 or less cannot be shown on a "
                            "log scale and were left out.")
            df = df[df["m"] > 0].reset_index(drop=True)
        df["x"] = np.log10(df["m"]) if tr == "log10" else np.log2(df["m"])
    else:
        df["x"] = df["m"]
    if df.empty:
        raise AnalysisError("There are no complete mean / fold change rows to plot yet.")
    p_thr = float(ctx.opt("p_threshold", 0.05))
    fc = abs(float(ctx.opt("fc_threshold", 0.0) or 0.0))
    sig = (df["p"] < p_thr) & np.isfinite(df["p"])
    status = np.where(sig & (df["y"] >= fc) & (df["y"] > 0), "Up",
                      np.where(sig & (df["y"] <= -fc) & (df["y"] < 0), "Down", "Not significant"))
    levels = ["Down", "Not significant", "Up"]
    df["status"] = pd.Categorical(status, categories=levels)
    n_missing = int((~np.isfinite(df["p"])).sum())
    if n_missing:
        warnings.append(f"{n_missing} row{'s' if n_missing != 1 else ''} without an adjusted P value "
                        f"{'are' if n_missing != 1 else 'is'} drawn as not significant.")
    top = int(ctx.opt("label_top", 10) or 0)
    show = pd.Series(False, index=df.index)
    if lv and top > 0:
        cand = df[df["status"] != "Not significant"]
        order = cand.assign(a=-cand["y"].abs()).sort_values(["p", "a"]).head(top).index
        show.loc[order] = True
    df["label"] = np.where(show, df["label"], "")
    counts = {l: int((df["status"] == l).sum()) for l in levels}
    warnings.append(f"{counts['Up']} up and {counts['Down']} down of {len(df)} at adjusted P < {p_thr:g}"
                    + (f" and |log fold change| ≥ {fc:g}" if fc > 0 else "") + ".")
    x_label = {"log10": f"{mv} (log10)", "log2": f"{mv} (log2)"}.get(tr, mv)
    p = Prepared(frames={"main": df[["x", "y", "status", "label"]]},
                 computed={"y_threshold": fc, "zero_line": True, "p_threshold": p_thr, "transform": tr,
                           "counts": counts, "n_missing_p": n_missing},
                 color_keys=levels, x_label=x_label, y_label=ev, warnings=warnings)
    p.default_colors = {"Down": "#2C6FBB", "Not significant": "#B8BDC4", "Up": "#D7402B"}
    return p


graph(id="ma_plot", name="MA plot", category="Specialized",
      description="Log fold change against mean expression for every gene, with the significant ones highlighted.",
      features={"axes", "x_num", "y_num", "palette", "legend"}, prepare=_prep_ma_plot,
      options=[opt.variable("mean", "Mean expression (e.g. baseMean)", opt.CONTINUOUS, section="Data"),
               opt.choice("mean_transform", "Show the mean as", [("log10", "log10 of the column"),
                                                                 ("log2", "log2 of the column"),
                                                                 ("none", "As is (already a log value)")],
                          default="log10", section="Data"),
               opt.variable("effect", "Log fold change", opt.CONTINUOUS, section="Data"),
               opt.variable("p", "Adjusted P value", opt.CONTINUOUS, section="Data"),
               opt.variable("label", "Labels (e.g. gene)", opt.ANY, required=False, section="Data"),
               opt.number("p_threshold", "Adjusted P value cut-off", 0.05, min=1e-300, max=1, step=0.01,
                          section="Thresholds"),
               opt.number("fc_threshold", "Log fold change cut-off (±)", 0.0, min=0, step=0.1, section="Thresholds"),
               opt.boolean("show_thresholds", "Draw the zero and cut-off lines", True, section="Thresholds"),
               opt.integer("label_top", "Label the top N hits", 10, min=0, max=200, section="Thresholds"),
               opt.number("point_size", "Point size (pt)", 3.0, min=0.5, max=30, step=0.5, section="Points"),
               opt.number("point_alpha", "Point opacity", 0.7, min=0.05, max=1, step=0.05, section="Points"),
               opt.number("label_size", "Label text size (pt)", None, min=3, max=30, step=0.5, section="Points",
                          placeholder="auto")])


# =============================================================== MANHATTAN
_CHR_SPECIAL = {"X": 1000, "Y": 1001, "XY": 1002, "PAR": 1002, "M": 1003, "MT": 1003, "W": 1001.5, "Z": 1000.5}


def chrom_key(name: str) -> tuple:
    """Sort key giving the natural chromosome order: 1, 2, … 22, X, Y, MT, then other names."""
    s = str(name).strip()
    core = re.sub(r"^(chromosome|chrom|chr)[\s_]*", "", s, flags=re.I).strip()
    try:
        v = float(core)
        if v == int(v):
            return (0, int(v), "")
    except ValueError:
        pass
    if core.upper() in _CHR_SPECIAL:
        return (0, _CHR_SPECIAL[core.upper()], "")
    parts = [(int(t) if t.isdigit() else t.lower()) for t in re.findall(r"\d+|\D+", core)]
    return (1, 0, tuple((0, q, "") if isinstance(q, int) else (1, 0, q) for q in parts))


def chrom_label(name: str) -> str:
    s = str(name).strip()
    core = re.sub(r"^(chromosome|chrom|chr)[\s_]*", "", s, flags=re.I).strip()
    try:
        v = float(core)
        if v == int(v):
            return str(int(v))
    except ValueError:
        pass
    return core or s


THIN_ABOVE = 20000            # thin the non-significant bulk when there are more points than this
THIN_GRID = (800, 200)        # cells across the genome × cells up to the suggestive line


def _prep_manhattan(ctx: Context) -> Prepared:
    """Render type: manhattan.

    frames
      main   x (cumulative genomic position), y (−log10 P), chrom (factor, natural order), pos (position
             within the chromosome), status (factor: "Odd chromosomes", "Even chromosomes" and, when
             highlighting is on, "Genome-wide significant"), label (chr; "" when not labelled)
      ticks  chrom, label (tick text), x (centre of the chromosome), start, end (cumulative extent)
    computed
      genome_line, suggestive_line (−log10 of the thresholds; None = do not draw),
      x_range [lo, hi], y_max, n_total (points before thinning), n_drawn, thinned (bool),
      rasterize (bool: draw the point layer as an image inside vector files, where the engine can),
      counts {genome: n above the genome-wide line, suggestive: n above the suggestive line} (all points),
      chroms [names in order]
    Colour keys are the status levels.
    """
    cv, pv_, pcol = ctx.var("chrom"), ctx.var("pos"), ctx.var("p")
    lv = ctx.var("label", required=False)
    chrom = ctx.column(cv).astype(object).map(_label_text)
    df = pd.DataFrame({"chrom": chrom.to_numpy(), "pos": ctx.numeric(pv_).to_numpy(),
                       "p": ctx.numeric(pcol).to_numpy()})
    df["label"] = (ctx.column(lv).astype(object).map(lambda v: "" if pd.isna(v) else str(v)).to_numpy() if lv else "")
    df = df[df["chrom"].notna() & np.isfinite(df["pos"]) & np.isfinite(df["p"])]
    if ctx.opt("p_is_log", False):
        df = df[df["p"] >= 0].copy()
        df["y"] = df["p"]
    else:
        df = df[(df["p"] >= 0) & (df["p"] <= 1)].copy()
        floor = df.loc[df["p"] > 0, "p"].min() if (df["p"] > 0).any() else 1e-300
        df["y"] = -np.log10(df["p"].clip(lower=floor * 0.1))
    if df.empty:
        raise AnalysisError("There are no complete chromosome / position / P value rows to plot yet.")
    chroms = sorted(df["chrom"].unique(), key=chrom_key)
    if len(chroms) > 200:
        raise AnalysisError(f"“{cv}” has {len(chroms)} different values; choose the column that names the "
                            "chromosome (1–22, X, Y, MT or contig names).")
    df["chrom"] = pd.Categorical(df["chrom"], categories=chroms)
    code = df["chrom"].cat.codes.to_numpy()
    lens = df.groupby("chrom", observed=False)["pos"].max().to_numpy(dtype=float)
    lens = np.maximum(lens, 1.0)
    gap = float(lens.sum()) * (0.006 if len(chroms) > 1 else 0.0)
    starts = np.concatenate([[0.0], np.cumsum(lens + gap)[:-1]])
    df["x"] = starts[code] + df["pos"].to_numpy(dtype=float)
    ticks = pd.DataFrame({"chrom": chroms, "label": [chrom_label(c) for c in chroms], "x": starts + lens / 2,
                          "start": starts, "end": starts + lens})

    def line(name, default):
        v = ctx.opt(name, default)
        return -math.log10(float(v)) if v is not None and 0 < float(v) < 1 else None

    genome = line("genome_p", 5e-8) if ctx.opt("show_genome", True) else None
    sugg = line("suggestive_p", 1e-5) if ctx.opt("show_suggestive", True) else None
    g_cut = -math.log10(float(ctx.opt("genome_p", 5e-8) or 5e-8))
    s_cut = -math.log10(float(ctx.opt("suggestive_p", 1e-5) or 1e-5))
    highlight = bool(ctx.opt("highlight", True))
    status = np.where(code % 2 == 0, "Odd chromosomes", "Even chromosomes")       # 1st, 3rd … chromosome = "odd"
    levels = ["Odd chromosomes", "Even chromosomes"]
    if highlight:
        status = np.where(df["y"].to_numpy() >= g_cut, "Genome-wide significant", status)
        levels.append("Genome-wide significant")
    df["status"] = pd.Categorical(status, categories=levels)
    n_total = len(df)
    counts = {"genome": int((df["y"] >= g_cut).sum()), "suggestive": int((df["y"] >= s_cut).sum())}
    # ---- labels: the lead variant of each locus, most significant first
    top = int(ctx.opt("label_top", 10) or 0)
    show = np.zeros(n_total, dtype=bool)
    if lv and top > 0:
        cut = g_cut if counts["genome"] else s_cut
        cand = np.flatnonzero((df["y"].to_numpy() >= cut) & (df["label"].to_numpy() != ""))
        cand = cand[np.argsort(-df["y"].to_numpy()[cand], kind="stable")]
        window = float(ctx.opt("label_window", 1.0) or 0.0) * 1e6
        taken: list[tuple[int, float]] = []
        posv = df["pos"].to_numpy(dtype=float)
        for i in cand:
            if len(taken) >= top:
                break
            if any(code[i] == c and abs(posv[i] - q) <= window for c, q in taken):
                continue
            taken.append((int(code[i]), float(posv[i])))
            show[i] = True
    df["label"] = np.where(show, df["label"], "")
    # ---- thinning: among the points below the suggestive line keep one per occupied grid cell
    warnings = []
    thinned = False
    if n_total > THIN_ABOVE and ctx.opt("thin", True):
        y = df["y"].to_numpy()
        bulk = (y < s_cut) & ~show
        span = float(starts[-1] + lens[-1]) or 1.0
        gx = np.minimum((df["x"].to_numpy() / span * THIN_GRID[0]).astype(np.int64), THIN_GRID[0] - 1)
        gy = np.minimum((y / max(s_cut, 1e-9) * THIN_GRID[1]).astype(np.int64), THIN_GRID[1] - 1)
        cell = gx * THIN_GRID[1] + gy
        first = np.zeros(n_total, dtype=bool)
        idx = np.flatnonzero(bulk)
        _, where = np.unique(cell[idx], return_index=True)
        first[idx[where]] = True
        keep = ~bulk | first
        if keep.sum() < n_total:
            df = df[keep]
            thinned = True
            warnings.append(f"Showing {int(keep.sum()):,} of {n_total:,} points: below the suggestive line, points "
                            "that would be drawn on top of each other were thinned (one per pixel-sized cell). "
                            "Every point above the line is kept.")
    df = df.reset_index(drop=True)
    mode = ctx.opt("rasterize", "auto")
    rasterize = mode == "always" or (mode == "auto" and len(df) > 5000)
    y_max = float(df["y"].max())
    p = Prepared(frames={"main": df[["x", "y", "chrom", "pos", "status", "label"]], "ticks": ticks},
                 computed={"genome_line": genome, "suggestive_line": sugg,
                           "x_range": [0.0, float(starts[-1] + lens[-1])], "y_max": y_max, "n_total": n_total,
                           "n_drawn": int(len(df)), "thinned": thinned, "rasterize": rasterize, "counts": counts,
                           "chroms": [str(c) for c in chroms]},
                 color_keys=levels, x_label="Chromosome", y_label="−log10 (P value)", warnings=warnings)
    p.default_colors = {"Odd chromosomes": "#27408B", "Even chromosomes": "#7F9BD1",
                        "Genome-wide significant": "#D7402B"}
    return p


graph(id="manhattan", name="Manhattan plot", category="Specialized",
      description="Significance of every variant along the genome, chromosome by chromosome, with genome-wide "
                  "and suggestive threshold lines.",
      features={"axes", "y_num", "palette"}, prepare=_prep_manhattan,
      options=[opt.variable("chrom", "Chromosome", opt.ANY, section="Data"),
               opt.variable("pos", "Position (base pairs)", opt.CONTINUOUS, section="Data"),
               opt.variable("p", "P value", opt.CONTINUOUS, section="Data"),
               opt.boolean("p_is_log", "P column is already −log10(P)", False, section="Data"),
               opt.variable("label", "Labels (e.g. SNP or gene)", opt.ANY, required=False, section="Data"),
               opt.boolean("show_genome", "Genome-wide significance line", True, section="Thresholds"),
               opt.number("genome_p", "Genome-wide P value", 5e-8, min=1e-300, max=1, section="Thresholds"),
               opt.boolean("show_suggestive", "Suggestive line", True, section="Thresholds"),
               opt.number("suggestive_p", "Suggestive P value", 1e-5, min=1e-300, max=1, section="Thresholds"),
               opt.boolean("highlight", "Highlight genome-wide significant points", True, section="Thresholds"),
               opt.integer("label_top", "Label the top N loci", 10, min=0, max=100, section="Thresholds"),
               opt.number("label_window", "One label per (Mb)", 1.0, min=0, step=0.5, section="Thresholds"),
               opt.number("point_size", "Point size (pt)", 2.5, min=0.3, max=20, step=0.5, section="Points"),
               opt.number("point_alpha", "Point opacity", 0.9, min=0.05, max=1, step=0.05, section="Points"),
               opt.boolean("thin", "Thin overplotted points in large data sets", True, section="Points"),
               opt.choice("rasterize", "Points in vector files (SVG, PDF)",
                          [("auto", "Image above 5,000 points, otherwise vector"), ("always", "Always an image"),
                           ("never", "Always vector")], default="auto", section="Points"),
               opt.number("label_size", "Label text size (pt)", None, min=3, max=30, step=0.5, section="Points",
                          placeholder="auto")])


# ============================================================ FLOW DIAGRAM
_CW, _LH, _PADX, _PADY = 0.56, 1.3, 0.9, 0.55        # em: mean character width, line height, box padding
_VGAP, _HGAP, _ARMGAP = 2.2, 1.6, 1.8                # em: between boxes, box to exclusion box, between arms


def _wrap(text: str, width: int) -> list[str]:
    """Wrap to ``width`` characters; a count such as “(n = 19)” is never split."""
    out: list[str] = []
    for part in str(text).split("\n"):
        glued = re.sub(r"\([^()]{1,14}\)", lambda m: m.group(0).replace(" ", "\u00a0"), part.strip())
        lines = textwrap.wrap(glued, width=max(width, 6), break_long_words=True) or [""]
        out += [q.replace("\u00a0", " ") for q in lines]
    return out


def _n_text(v) -> str:
    return f"{int(round(v)):,}" if abs(v - round(v)) < 1e-9 else f"{v:g}"


def _prep_flow_diagram(ctx: Context) -> Prepared:
    """Render type: flow_diagram (canvas payload, see the module docstring; unit = em).

    frames
      polys   styles "box" (key "Steps"), "exclusion" (key "Excluded"), "arrow_head"
      lines   style "arrow" (shafts and connectors)
      texts   styles "box" (centred), "exclusion" (left aligned)
      boxes   id, kind ("step" | "exclusion"), arm ("" for the common part), row (0-based input row),
              x, y (centre), w, h, n (count shown; NaN when none), text — for tests, not drawn directly
      arrows  from_id, to_id (box ids; −1 = a junction) — for tests
    computed
      xlim, ylim, em = True, arms [names], n_steps, n_exclusions,
      checks  [text] arithmetic inconsistencies found in the counts (also returned as warnings)
    Colour keys: "Steps", "Excluded".
    """
    lv, nv = ctx.var("step"), ctx.var("n")
    ev, rv, av = (ctx.var(k, required=False) for k in ("excluded", "reason", "arm"))

    def text_col(c):
        return [(_label_text(v) or "").strip() for v in ctx.column(c).astype(object).tolist()] if c else None

    def num_col(c):
        return [float(v) if v == v else math.nan for v in ctx.numeric(c).to_numpy(dtype=float)] if c else None

    lab, n, exc = text_col(lv), num_col(nv), num_col(ev)
    rea, arm = text_col(rv), text_col(av)
    rows = []
    for i in range(len(lab)):
        if not lab[i] and not (n[i] == n[i]):
            continue
        rows.append({"row": i, "label": lab[i], "n": n[i], "exc": exc[i] if exc is not None else math.nan,
                     "reason": rea[i] if rea is not None else "", "arm": arm[i] if arm is not None else ""})
    if not rows:
        raise AnalysisError("There are no steps to draw yet: choose the column with the step labels and the "
                            "column with the number of samples at each step.")
    if len(rows) > 40:
        raise AnalysisError(f"A flow diagram can show at most 40 steps, but the table has {len(rows)} rows.")
    arms = list(dict.fromkeys(r["arm"] for r in rows if r["arm"]))
    if len(arms) == 1:
        raise AnalysisError(f"The arm column names only one arm (“{arms[0]}”). A split needs 2 to 4 arms; leave the "
                            "arm column empty for a single column of boxes.")
    if len(arms) > 4:
        raise AnalysisError(f"A flow diagram can split into at most 4 arms, but the arm column has {len(arms)} values.")
    first_arm = next((i for i, r in enumerate(rows) if r["arm"]), len(rows))
    last_arm = max((i for i, r in enumerate(rows) if r["arm"]), default=-1)
    trunk = rows[:first_arm]
    tail = [r for r in rows[last_arm + 1:]] if arms else []
    by_arm = {a: [r for r in rows[first_arm:last_arm + 1] if r["arm"] == a] for a in arms}
    stray = [r for r in rows[first_arm:last_arm + 1] if not r["arm"]]
    warnings: list[str] = []
    if stray:
        warnings.append(f"{len(stray)} row{'s' if len(stray) != 1 else ''} without an arm between the arm rows "
                        f"{'were' if len(stray) != 1 else 'was'} left out. Steps common to all arms must come "
                        "before the first or after the last arm row.")
    wrap_w = int(ctx.opt("box_chars", 28) or 28)
    arm_w = max(12, min(wrap_w, int(wrap_w * (1.0 if len(arms) <= 2 else 0.8))))
    show_auto = bool(ctx.opt("auto_excluded", True))
    excl_word = (ctx.opt("excluded_word", "") or "Excluded").strip() or "Excluded"

    def chain(seq, start_prev=None):
        """Fill in the exclusion shown before every step of one column and check the arithmetic."""
        prev = start_prev
        for r in seq:
            k = r["exc"]
            auto = (prev - r["n"]) if (prev is not None and prev == prev and r["n"] == r["n"]) else math.nan
            if not (k == k) and show_auto and auto == auto and auto > 0:
                k = auto
            elif k == k and auto == auto and abs(auto - k) > 1e-9:
                warnings.append(f"“{r['label']}”: {_n_text(prev)} − {_n_text(k)} excluded = {_n_text(prev - k)}, "
                                f"but the step has n = {_n_text(r['n'])}.")
            r["k"] = k
            prev = r["n"] if r["n"] == r["n"] else prev
        return prev

    last_trunk = chain(trunk)
    for a in arms:
        # the first box of an arm follows an allocation, not an exclusion: only an explicit count is shown
        seq = by_arm[a]
        if seq:
            seq[0]["k"] = seq[0]["exc"]
            chain(seq[1:], seq[0]["n"])
    if arms and trunk and all(by_arm[a] for a in arms):
        tot = sum(by_arm[a][0]["n"] + (by_arm[a][0]["k"] if by_arm[a][0]["k"] == by_arm[a][0]["k"] else 0) for a in arms)
        if last_trunk == last_trunk and tot == tot and abs(tot - last_trunk) > 1e-9:
            warnings.append(f"The arms start with {_n_text(tot)} in total, but the step before the split has "
                            f"n = {_n_text(last_trunk)}.")
    if tail:
        ends = [by_arm[a][-1]["n"] for a in arms if by_arm[a]]
        chain(tail, sum(ends) if all(e == e for e in ends) else None)

    def box_text(r, width):
        lines = _wrap(r["label"], width) if r["label"] else []
        if r["n"] == r["n"]:
            lines.append(f"(n = {_n_text(r['n'])})")
        return lines or [""]

    def excl_text(r, width):
        has_k = r["k"] == r["k"] and r["k"] > 0
        if not has_k and not r["reason"]:
            return None
        lines = [f"{excl_word} (n = {_n_text(r['k'])})"] if has_k else []
        for part in re.split(r"[;\n]+", r["reason"]):
            if part.strip():
                w = _wrap(part.strip(), width)
                lines += [w[0]] + ["  " + q for q in w[1:]]
        return lines

    def size(lines):
        return max(len(q) for q in lines) * _CW + 2 * _PADX, len(lines) * _LH + 2 * _PADY

    for r in trunk + tail:
        r["lines"], r["ex"] = box_text(r, wrap_w), excl_text(r, wrap_w)
    for a in arms:
        for r in by_arm[a]:
            r["lines"], r["ex"] = box_text(r, arm_w), excl_text(r, arm_w if len(arms) > 2 else wrap_w)
    w_trunk = max([size(r["lines"])[0] for r in trunk + tail] or [0.0])
    arm_rows = [r for a in arms for r in by_arm[a]]
    w_arm = max([size(r["lines"])[0] for r in arm_rows] or [0.0])
    w_arm_ex = max([size(r["ex"])[0] for r in arm_rows if r["ex"]] or [0.0])
    slot = w_arm + (_HGAP + w_arm_ex if w_arm_ex else 0.0)
    arm_x = {a: i * (slot + _ARMGAP) for i, a in enumerate(arms)}                 # centre of the arm's boxes
    cx = (arm_x[arms[0]] + arm_x[arms[-1]]) / 2 if arms else 0.0

    cv = _Canvas()
    boxes: list[dict] = []
    links: list[tuple[int, int]] = []

    def add_box(kind, r, x, top, w, h, lines, arm_name=""):
        bid = len(boxes)
        boxes.append({"id": bid, "kind": kind, "arm": arm_name, "row": r["row"], "x": x, "y": -(top + h / 2), "w": w,
                      "h": h, "n": (r["n"] if kind == "step" else r.get("k", math.nan)), "text": "\n".join(lines)})
        x0, x1, y0, y1 = x - w / 2, x + w / 2, -top, -(top + h)
        cv.poly([x0, x1, x1, x0], [y0, y0, y1, y1], "box" if kind == "step" else "exclusion",
                "Steps" if kind == "step" else "Excluded")
        if kind == "step":
            cv.text(x, -(top + h / 2), "\n".join(lines), "box", "center", "middle", "Steps")
        else:
            cv.text(x0 + _PADX, -(top + h / 2), "\n".join(lines), "exclusion", "left", "middle", "Excluded")
        return bid

    def gap_for(r):
        return max(_VGAP, size(r["ex"])[1] + 1.2) if r["ex"] else _VGAP

    def side_box(r, x, w_main, y_mid, arm_name=""):
        """The exclusion box of step ``r``, right of the arrow that enters the step at height ``y_mid``."""
        w, h = size(r["ex"])
        left = x + w_main / 2 + _HGAP
        bid = add_box("exclusion", r, left + w / 2, y_mid - h / 2, w, h, r["ex"], arm_name)
        cv.arrow(x, -y_mid, left, -y_mid, "arrow")
        return bid

    y = 0.0
    prev_id, prev_bottom = None, 0.0
    for r in trunk:
        h = size(r["lines"])[1]
        if prev_id is not None:
            g = gap_for(r)
            if r["ex"]:
                links.append((prev_id, side_box(r, cx, w_trunk, prev_bottom + g / 2)))
            y = prev_bottom + g
            cv.arrow(cx, -prev_bottom, cx, -y, "arrow")
        elif r["ex"]:                                     # an exclusion before the very first box: hang it beside it
            pass
        bid = add_box("step", r, cx, y, w_trunk, h, r["lines"])
        if prev_id is not None:
            links.append((prev_id, bid))
        prev_id, prev_bottom = bid, y + h
    arm_last: dict[str, tuple[int, float]] = {}
    if arms:
        depth = max(len(by_arm[a]) for a in arms)
        level_top = prev_bottom
        for lvl in range(depth):
            level = {a: by_arm[a][lvl] for a in arms if lvl < len(by_arm[a])}
            g = max(gap_for(r) for r in level.values())
            if lvl == 0:
                g += 1.0 if trunk else 0.0                # room for the horizontal bus
                bus = level_top + 1.0
                if trunk:
                    cv.line([cx, cx], [-level_top, -bus], "arrow")
                    cv.line([arm_x[arms[0]], arm_x[arms[-1]]], [-bus, -bus], "arrow")
            top = level_top + g if (trunk or lvl > 0) else level_top
            h = max(size(r["lines"])[1] for r in level.values())
            for a, r in level.items():
                x = arm_x[a]
                start = (bus if lvl == 0 else arm_last[a][1]) if (trunk or lvl > 0) else None
                if start is not None:
                    cv.arrow(x, -start, x, -top, "arrow")
                    if r["ex"]:
                        eid = side_box(r, x, w_arm, (start + top) / 2, a)
                        links.append((prev_id if lvl == 0 else arm_last[a][0], eid))
                bid = add_box("step", r, x, top, w_arm, h, r["lines"], a)
                if start is not None:
                    links.append((prev_id if lvl == 0 else arm_last[a][0], bid))
                arm_last[a] = (bid, top + h)
            level_top = top + h
        prev_bottom = max(b for _, b in arm_last.values())
        if tail:
            bus = prev_bottom + 1.0
            for a in arms:
                cv.line([arm_x[a], arm_x[a]], [-arm_last[a][1], -bus], "arrow")
            cv.line([arm_x[arms[0]], arm_x[arms[-1]]], [-bus, -bus], "arrow")
            prev_bottom = bus
    for j, r in enumerate(tail):
        h = size(r["lines"])[1]
        g = gap_for(r) if (r["ex"] or j > 0 or not arms) else max(_VGAP - 1.0, 1.4)
        if r["ex"]:
            eid = side_box(r, cx, w_trunk, prev_bottom + g / 2)
            for src in ([i for i, _ in arm_last.values()] if j == 0 else [prev_id]):
                links.append((src, eid))
        y = prev_bottom + g
        cv.arrow(cx, -prev_bottom, cx, -y, "arrow")
        bid = add_box("step", r, cx, y, w_trunk, h, r["lines"])
        for src in ([i for i, _ in arm_last.values()] if j == 0 else [prev_id]):
            links.append((src, bid))
        prev_id, prev_bottom = bid, y + h
    bx = pd.DataFrame(boxes)
    x0 = float((bx["x"] - bx["w"] / 2).min()) - 0.6
    x1 = float((bx["x"] + bx["w"] / 2).max()) + 0.6
    y0 = float((bx["y"] - bx["h"] / 2).min()) - 0.6
    y1 = float((bx["y"] + bx["h"] / 2).max()) + 0.6
    frames = cv.frames()
    frames["boxes"] = bx
    frames["arrows"] = pd.DataFrame(links, columns=["from_id", "to_id"])
    p = Prepared(frames=frames,
                 computed={"xlim": [x0, x1], "ylim": [y0, y1], "em": True, "arms": arms,
                           "n_steps": int((bx["kind"] == "step").sum()),
                           "n_exclusions": int((bx["kind"] == "exclusion").sum()), "checks": list(warnings)},
                 color_keys=["Steps", "Excluded"], warnings=warnings)
    p.default_colors = {"Steps": "#3B6FE0", "Excluded": "#D7402B"}
    return p


graph(id="flow_diagram", name="Flow diagram (sample attrition)", category="Specialized",
      description="CONSORT-style flow chart: how many samples, animals or patients remained at each step, and "
                  "why the others were excluded.",
      features={"palette"}, prepare=_prep_flow_diagram,
      options=[opt.variable("step", "Step label", opt.ANY, section="Data"),
               opt.variable("n", "Number at this step", opt.CONTINUOUS, section="Data"),
               opt.variable("excluded", "Number excluded before this step", opt.CONTINUOUS, required=False,
                            section="Data"),
               opt.variable("reason", "Reason(s) for exclusion", opt.ANY, required=False, section="Data"),
               opt.variable("arm", "Arm (splits into parallel columns)", opt.ANY, required=False, section="Data"),
               opt.boolean("auto_excluded", "Compute missing exclusion counts from the drop in n", True,
                           section="Boxes"),
               opt.text("excluded_word", "Word for “excluded”", "", placeholder="Excluded", section="Boxes"),
               opt.integer("box_chars", "Box width (characters per line)", 28, min=10, max=60, section="Boxes"),
               opt.choice("box_fill", "Box fill", [("none", "None (outline only)"), ("tint", "Light tint of the color")],
                          default="none", section="Boxes"),
               opt.number("line_width", "Line thickness (pt)", 1.0, min=0.2, max=4, step=0.1, section="Boxes"),
               opt.number("text_size", "Text size (pt)", None, min=4, max=30, step=0.5, section="Boxes",
                          placeholder="auto")])
