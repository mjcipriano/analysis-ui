"""Graph types for drug discovery: synergy heat map and surface, spider plot
(change of every subject over time) and swimmer plot (one bar per subject with
event markers).

Same contract as ``types.py``: every ``_prep_*`` function does all the
computation and documents the payload the three drawing engines receive.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

from ..analyses.synergy import data_options, matrix_from
from ..core import options as opt
from ..core import synergy as S
from ..core.context import Context
from ..core.errors import AnalysisError
from .registry import Prepared, graph
from .types import _label_text, _matrix_cell_opts, _matrix_payload
from .types_extra import _Canvas

MAX_SUBJECTS = 200
SYNERGY_VALUES = [("response", "Observed response (% inhibition)"), ("zip", "ZIP synergy (δ)"),
                  ("bliss", "Excess over Bliss"), ("hsa", "Excess over HSA"), ("loewe", "Excess over Loewe")]


def _synergy_surface_data(ctx: Context):
    """(matrix, name A, name B, value matrix over all doses, legend label, is excess, block label)."""
    rows = None
    block = ctx.var("block", required=False)
    label = ""
    if block:
        f = ctx.factor(block)
        levels = [str(v) for v in f.cat.categories]
        want = str(ctx.opt("level", "") or "") or levels[0]
        if want not in levels:
            raise AnalysisError(f"“{block}” has no value “{want}”.")
        rows = (f.astype(str) == want).to_numpy()
        label = f"{block}: {want}"
    matrix, na, nb = matrix_from(ctx, rows)
    value = ctx.opt("value", "zip")
    if value == "response":
        return matrix, na, nb, matrix.mean, "% inhibition", False, label, list(matrix.warnings)
    res = S.synergy(matrix, models=(value,), reference=ctx.opt("single_agent", "observed"),
                    zip_efficacy=ctx.opt("zip_efficacy", "fitted"))
    if value not in res.models:
        raise AnalysisError(f"{S.MODEL_SHORT[value]} needs at least three doses above 0 for each drug. "
                            "Choose Bliss or HSA for this matrix.")
    text = "ZIP δ" if value == "zip" else f"Excess over {S.MODEL_SHORT[value]}"
    score = res.score(value)["score"]
    warnings = list(res.warnings)
    note = f"mean {score:+.1f}" if math.isfinite(score) else ""
    return matrix, na, nb, res.models[value].excess, f"{text} (points)", True, \
        " · ".join(x for x in (label, note) if x), warnings


def _limit(ctx: Context, x: np.ndarray) -> float:
    given = ctx.opt("color_limit")
    if given:
        return float(given)
    good = x[np.isfinite(x)]
    return max(10.0, math.ceil(float(np.abs(good).max()) / 5) * 5) if len(good) else 10.0


# ============================================================== SYNERGY MAP
def _prep_synergy_map(ctx: Context) -> Prepared:
    """Render type: heatmap (the payload of ``types._prep_heatmap``). Dose of
    drug B along x (ascending to the right), dose of drug A along y (ascending
    upwards, so the first row of the payload is the highest dose)."""
    matrix, na, nb, x, legend, excess, note, warnings = _synergy_surface_data(ctx)
    a, b = matrix.a, matrix.b
    if excess:                                   # only wells with both drugs have a value
        a, b, x = a[1:], b[1:], x[1:, 1:]
        top = _limit(ctx, x)
        vmin, vmax = -top, top
    else:
        vmin, vmax = 0.0, float(ctx.opt("color_limit") or 100.0)
    x = x[::-1]
    rows = [f"{v:g}" for v in a[::-1]]
    cols = [f"{v:g}" for v in b]
    digits = int(ctx.opt("value_digits", 0) or 0)
    show = bool(ctx.opt("show_values", True))
    values = [[float(v) if np.isfinite(v) else None for v in line] for line in x]
    text = [[(f"{v:.{digits}f}".replace("-", "−") if show and v is not None else "") for v in line]
            for line in values]
    cells, comp = _matrix_payload(rows, cols, values, text)
    comp.update(vmin=vmin, vmax=vmax, legend_label=legend, note=note)
    return Prepared(frames={"cells": cells}, computed=comp, color_keys=[], x_label=str(nb), y_label=str(na),
                    warnings=warnings)


_COMMON_SYNERGY = [
    opt.variable("block", "Several matrices: separate by (optional)", opt.ANY, required=False, section="Data"),
    opt.level("level", "Show the matrix of", ["block"], section="Data"),
]
_MODEL_OPTS = [
    opt.choice("single_agent", "Single-agent effects for HSA and Bliss",
               [("observed", "Observed means"), ("fitted", "Fitted curves")], "observed", section="Models"),
    opt.choice("zip_efficacy", "ZIP curves reach",
               [("fitted", "A fitted maximum"), ("full", "100 % (the original simplification)")], "fitted",
               section="Models"),
]


def _cell_options():
    out = []
    for o in _matrix_cell_opts:
        o = dict(o)
        if o["name"] == "show_values":
            o["default"] = True
        if o["name"] == "value_digits":
            o["default"] = 0
        out.append(o)
    return out


def _style_default(definition, name, value):
    for o in definition.options:
        if o["name"] == name:
            o["default"] = value


d = graph(id="synergy_map", name="Synergy heat map", category="Matrix",
          description="A dose-combination matrix as coloured cells: the response, or the excess over a synergy model.",
          features={"axes", "colormap"}, prepare=_prep_synergy_map,
          options=[*data_options(), *_COMMON_SYNERGY,
                   opt.choice("value", "Colour shows", SYNERGY_VALUES, "zip", section="Data"),
                   *_MODEL_OPTS,
                   opt.number("color_limit", "Colour scale limit (±)", None, min=1, section="Cells",
                              placeholder="auto"),
                   *_cell_options()])
d.render_type = "heatmap"
_style_default(d, "colormap", "rdbu")


# ========================================================== SYNERGY SURFACE
def _prep_synergy_surface(ctx: Context) -> Prepared:
    """Render type: synergy_surface — a surface drawn in an oblique projection,
    computed here so that all engines show the same picture.

    frames (the canvas payload of ``types_extra``, painted back to front)
      polys   styles "face" (key = position on the colour scale, "0.000"–"1.000")
      lines   styles "floor" (base grid), "axis" (value axis and its ticks), "zero" (outline of 0)
      texts   styles "dose" (dose labels), "title" (axis names), "value" (value-axis labels)
    computed
      xlim, ylim, em = False, vmin, vmax (of the colour scale), legend_label,
      grid      [[dose A, dose B, value], …] — for tests and tooltips
    """
    matrix, na, nb, x, legend, excess, note, warnings = _synergy_surface_data(ctx)
    a, b = matrix.a, matrix.b
    if excess:
        a, b, x = a[1:], b[1:], x[1:, 1:]
    n_a, n_b = x.shape
    if n_a < 2 or n_b < 2:
        raise AnalysisError("A surface needs at least two doses of each drug" + (" above 0." if excess else "."))
    if not np.isfinite(x).any():
        raise AnalysisError("There are no values to plot yet.")
    good = x[np.isfinite(x)]
    if excess:
        top = _limit(ctx, x)
        cmin, cmax = -top, top
        zmin, zmax = min(0.0, float(good.min())), max(0.0, float(good.max()), 5.0)
    else:
        cmin, cmax = 0.0, float(ctx.opt("color_limit") or 100.0)
        zmin, zmax = min(0.0, float(good.min())), max(100.0, float(good.max()))
    step = _nice_step((zmax - zmin) / 4)
    zmin, zmax = math.floor(zmin / step + 1e-9) * step, math.ceil(zmax / step - 1e-9) * step

    az = math.radians(float(ctx.opt("azimuth", 40)))
    el = math.radians(float(ctx.opt("elevation", 28)))
    height = float(ctx.opt("z_height", 0.6))

    def project(u, v, z):
        """u, v in [-0.5, 0.5] along drug B and drug A; z in data units. -> (x, y, depth)"""
        xr = u * math.cos(az) - v * math.sin(az)
        yr = u * math.sin(az) + v * math.cos(az)
        zr = (z - zmin) / (zmax - zmin) * height
        return xr, zr * math.cos(el) + yr * math.sin(el), yr * math.cos(el) - zr * math.sin(el)

    us = np.linspace(-0.5, 0.5, n_b)
    vs = np.linspace(-0.5, 0.5, n_a)
    cv = _Canvas()
    points: list[tuple[float, float]] = []

    def pt(u, v, z):
        px, py, _ = project(u, v, z)
        points.append((px, py))
        return px, py

    def line(p, q, style):
        cv.line([p[0], q[0]], [p[1], q[1]], style)

    # floor grid at the bottom of the value axis
    for u in us:
        line(pt(u, -0.5, zmin), pt(u, 0.5, zmin), "floor")
    for v in vs:
        line(pt(-0.5, v, zmin), pt(0.5, v, zmin), "floor")
    corners = [(-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5)]
    # value axis at the leftmost corner of the floor
    cu, cvv = min(corners, key=lambda c: (project(c[0], c[1], zmin)[0], -project(c[0], c[1], zmin)[2]))
    line(pt(cu, cvv, zmin), pt(cu, cvv, zmax), "axis")
    ticks = [zmin + step * k for k in range(int(round((zmax - zmin) / step)) + 1)]
    for z in ticks:
        p = pt(cu, cvv, z)
        line(p, (p[0] - 0.025, p[1]), "axis")
        cv.text(p[0] - 0.04, p[1], f"{z:g}".replace("-", "−"), "value", ha="right")
    top_p = pt(cu, cvv, zmax)
    cv.text(top_p[0] - 0.03, top_p[1] + 0.075, legend, "title", ha="left")

    faces = []
    for i in range(n_a - 1):
        for j in range(n_b - 1):
            quad = [(us[j], vs[i], x[i, j]), (us[j + 1], vs[i], x[i, j + 1]),
                    (us[j + 1], vs[i + 1], x[i + 1, j + 1]), (us[j], vs[i + 1], x[i + 1, j])]
            if not all(np.isfinite(q[2]) for q in quad):
                continue
            proj = [project(*q) for q in quad]
            mean = float(np.mean([q[2] for q in quad]))
            t = min(max((mean - cmin) / (cmax - cmin), 0.0), 1.0)
            about = (f"{na} {a[i]:g} to {a[i + 1]:g}\n{nb} {b[j]:g} to {b[j + 1]:g}\n"
                     f"{legend}, mean of the four doses: {mean:.3g}")
            faces.append((float(np.mean([p[2] for p in proj])), proj, f"{t:.3f}", about))
    if not faces:
        raise AnalysisError("The matrix has no complete block of four neighbouring doses to draw a surface from.")
    faces.sort(key=lambda f: -f[0])                                  # farthest first
    for _, proj, key, _about in faces:
        points += [(p[0], p[1]) for p in proj]
        cv.poly([p[0] for p in proj], [p[1] for p in proj], "face", key)

    # dose labels along the two floor edges nearest the viewer
    front = min(corners, key=lambda c: project(c[0], c[1], zmin)[2])

    def edge_labels(values, along_u: bool, name: str):
        fixed = front[1] if along_u else front[0]
        out = np.array(project(0, fixed, zmin)[:2] if along_u else project(fixed, 0, zmin)[:2])
        out = out - np.array(project(0, 0, zmin)[:2])               # from the floor's centre towards the edge
        out = out / (np.linalg.norm(out) or 1.0)
        ha = "left" if out[0] > 0.2 else "right" if out[0] < -0.2 else "center"
        positions = us if along_u else vs
        every = max(1, math.ceil(len(positions) / 7))
        for k, (pos, val) in enumerate(zip(positions, values)):
            if k % every:
                continue
            px, py = pt(pos, fixed, zmin) if along_u else pt(fixed, pos, zmin)
            cv.text(px + out[0] * 0.055, py + out[1] * 0.055 - 0.015, f"{val:g}", "dose", ha=ha, va="top")
        mx, my = pt(0, fixed, zmin) if along_u else pt(fixed, 0, zmin)
        tx, ty = mx + out[0] * 0.17, my + out[1] * 0.17 - 0.06
        points.append((tx, ty - 0.03))
        cv.text(tx, ty, name, "title", ha=ha, va="top")
    edge_labels(b, True, str(nb))
    edge_labels(a, False, str(na))

    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    xlim = [min(xs) - 0.2, max(xs) + 0.2]
    ylim = [min(ys) - 0.12, max(ys) + 0.14]
    comp = {"xlim": xlim, "ylim": ylim, "em": False, "vmin": cmin, "vmax": cmax, "legend_label": legend,
            "note": note, "face_text": [f[3] for f in faces],
            "grid": [[float(a[i]), float(b[j]), float(x[i, j]) if np.isfinite(x[i, j]) else None]
                     for i in range(n_a) for j in range(n_b)]}
    return Prepared(frames=cv.frames(), computed=comp, color_keys=[], warnings=warnings)


def _nice_step(raw: float) -> float:
    if not raw > 0:
        return 1.0
    mag = 10 ** math.floor(math.log10(raw))
    return min((s for s in (1, 2, 2.5, 5, 10) if s * mag >= raw * 0.999), default=10) * mag


d = graph(id="synergy_surface", name="Synergy surface", category="Specialized",
          description="The dose-combination matrix as a tilted 3D surface of response or synergy.",
          features={"colormap"}, prepare=_prep_synergy_surface,
          options=[*data_options(), *_COMMON_SYNERGY,
                   opt.choice("value", "Height and colour show", SYNERGY_VALUES, "bliss", section="Data"),
                   *_MODEL_OPTS,
                   opt.number("azimuth", "Rotation (degrees)", 40, min=0, max=360, step=5, section="View"),
                   opt.number("elevation", "Tilt (degrees)", 28, min=5, max=80, step=1, section="View"),
                   opt.number("z_height", "Height of the value axis", 0.6, min=0.1, max=2, step=0.05,
                              section="View"),
                   opt.number("color_limit", "Colour scale limit (±)", None, min=1, section="View",
                              placeholder="auto")])
_style_default(d, "colormap", "rdbu")


# =================================================================== SPIDER
def _labels_column(ctx: Context, name: str) -> np.ndarray:
    return np.array([_label_text(v) for v in ctx.column(name).astype(object)], dtype=object)


def _spider_long(ctx: Context) -> pd.DataFrame:
    time = ctx.numeric(ctx.var("time")).to_numpy()
    if ctx.opt("layout", "long") == "wide":
        parts = []
        for c in ctx.vars("columns", min=1):
            parts.append(pd.DataFrame({"subject": c, "time": time, "value": ctx.numeric(c).to_numpy(),
                                       "group": None, "status": None}))
        out = pd.concat(parts, ignore_index=True)
    else:
        out = pd.DataFrame({"subject": _labels_column(ctx, ctx.var("subject")), "time": time,
                            "value": ctx.numeric(ctx.var("value")).to_numpy()})
        for key in ("group", "status"):
            name = ctx.var(key, required=False)
            out[key] = _labels_column(ctx, name) if name else None
    out = out[out["subject"].notna() & np.isfinite(out["time"]) & np.isfinite(out["value"])]
    if out.empty:
        raise AnalysisError("There are no subjects with a time and a value to plot yet.")
    return out


def _prep_spider(ctx: Context) -> Prepared:
    """Render type: spider — one line per subject through time.

    frames
      lines   subject, key (colour), x, y — points in time order within a subject
      ends    subject, key, x, y, ongoing (bool) — the last point of every subject
    computed
      thresholds [{value, label}], zero (draw the baseline), show_points,
      label_subjects, has_ongoing, keys, n_subjects
    """
    data = _spider_long(ctx)
    kind = ctx.opt("values", "as_is")
    subjects = list(dict.fromkeys(data["subject"]))
    if len(subjects) > MAX_SUBJECTS:
        raise AnalysisError(f"A spider plot can show at most {MAX_SUBJECTS} subjects; this table has {len(subjects)}.")
    percent = kind != "change"
    add_zero = bool(ctx.opt("start_at_zero", True))
    warnings: list[str] = []
    curves, groups, ongoing = {}, {}, {}
    word = str(ctx.opt("ongoing_value", "Ongoing") or "").strip().lower()
    dropped = []
    for s in subjects:
        sub = data[data["subject"] == s].sort_values("time", kind="stable")
        t, v = sub["time"].to_numpy(dtype=float), sub["value"].to_numpy(dtype=float)
        if len(np.unique(t)) < len(t):
            sub = sub.groupby("time", sort=True)["value"].mean()
            t, v = sub.index.to_numpy(dtype=float), sub.to_numpy(dtype=float)
            warnings.append(f"{s} has several values at one time; their mean is shown.")
        if kind in ("percent", "change"):
            base = v[0]
            if kind == "percent":
                if base == 0:
                    dropped.append(s)
                    continue
                v = 100 * (v - base) / abs(base)
            else:
                v = v - base
        elif add_zero and t[0] > 0:
            t, v = np.r_[0.0, t], np.r_[0.0, v]
        curves[s] = (t, v)
        rows = data[data["subject"] == s]
        g = rows["group"].dropna()
        groups[s] = str(g.iloc[0]) if len(g) else None
        ongoing[s] = bool(word) and any(str(x).strip().lower() == word for x in rows["status"].dropna())
    if dropped:
        warnings.append("Left out because the first value is 0, so no percent change exists: "
                        + ", ".join(dropped[:8]) + ".")
    if not curves:
        raise AnalysisError("No subject has a usable baseline value.")
    lower, upper = ctx.opt("lower_threshold", -30), ctx.opt("upper_threshold", 20)
    colour_by = ctx.opt("color_by", "auto")
    has_group = any(g is not None for g in groups.values())
    if colour_by == "auto":
        colour_by = "group" if has_group else "best" if percent else "subject"
    if colour_by == "group" and not has_group:
        raise AnalysisError("Choose a group column, or colour the lines by best change or by subject.")
    fmt = (lambda v: f"{v:+g}".replace("-", "−") + (" %" if percent else ""))
    default_colors: dict = {}
    if colour_by == "group":
        key_of = {s: groups[s] or "No group" for s in curves}
        keys = [k for k in dict.fromkeys(key_of.values())]
    elif colour_by == "subject":
        key_of = {s: s for s in curves}
        keys = list(curves)
    else:
        down = f"Best change ≤ {fmt(lower)}"
        up = f"Best change ≥ {fmt(upper)}"
        mid = "In between"
        key_of = {}
        for s, (t, v) in curves.items():
            after = v[1:] if len(v) > 1 else v
            best = float(after.min())
            key_of[s] = down if best <= lower else up if best >= upper else mid
        keys = [k for k in (up, mid, down) if k in set(key_of.values())]
        default_colors = {down: "#1B7F5A", mid: "#8A8F98", up: "#C0392B"}
    lines, ends = [], []
    for s, (t, v) in curves.items():
        for x, y in zip(t, v):
            lines.append((s, key_of[s], float(x), float(y)))
        ends.append((s, key_of[s], float(t[-1]), float(v[-1]), ongoing[s]))
    frames = {"lines": pd.DataFrame(lines, columns=["subject", "key", "x", "y"]),
              "ends": pd.DataFrame(ends, columns=["subject", "key", "x", "y", "ongoing"])}
    for f in frames.values():
        f["key"] = pd.Categorical(f["key"], categories=keys)
    thresholds = []
    if ctx.opt("show_thresholds", True):
        for v in (upper, lower):
            if v is not None:
                thresholds.append({"value": float(v), "label": fmt(v) if ctx.opt("threshold_labels", True) else ""})
    time_name = ctx.var("time")
    y_label = ("Change from baseline (%)" if percent else "Change from baseline")
    if kind == "as_is" and ctx.opt("layout", "long") == "long":
        y_label = str(ctx.var("value"))
    return Prepared(
        frames=frames,
        computed={"thresholds": thresholds, "zero": True, "keys": keys, "n_subjects": len(curves),
                  "show_points": bool(ctx.opt("show_points", True)),
                  "label_subjects": bool(ctx.opt("label_subjects", False)),
                  "has_ongoing": any(ongoing.values())},
        color_keys=keys, x_label=str(time_name), y_label=y_label, warnings=warnings, default_colors=default_colors)


graph(id="spider", name="Spider plot", category="Specialized",
      description="How every subject changes over time, one line each, with response thresholds.",
      features={"axes", "x_num", "y_num", "palette", "legend"}, prepare=_prep_spider,
      options=[
          opt.choice("layout", "Data layout", [("long", "One row per measurement: subject, time, value"),
                                               ("wide", "One time column and one column per subject")], "long",
                     section="Data"),
          opt.variable("time", "Time", opt.CONTINUOUS, section="Data"),
          opt.variable("subject", "Subject", opt.ANY, visible={"layout": "long"}, section="Data"),
          opt.variable("value", "Value", opt.CONTINUOUS, visible={"layout": "long"}, section="Data"),
          opt.variable("group", "Group (optional)", opt.ANY, required=False, visible={"layout": "long"},
                       section="Data"),
          opt.variable("status", "Status (optional)", opt.ANY, required=False, visible={"layout": "long"},
                       section="Data"),
          opt.variables("columns", "Subject columns", opt.CONTINUOUS, visible={"layout": "wide"}, section="Data"),
          opt.choice("values", "The values are", [("as_is", "Already percent change"),
                                                  ("percent", "Measurements: show % change from the first"),
                                                  ("change", "Measurements: show the change from the first")],
                     "as_is", section="Data"),
          opt.boolean("start_at_zero", "Start every line at 0", True, visible={"values": "as_is"}, section="Data"),
          opt.choice("color_by", "Colour by", [("auto", "Automatic"), ("group", "Group"),
                                               ("best", "Best change (thresholds)"), ("subject", "Subject")],
                     "auto", section="Lines"),
          opt.number("line_width", "Line width (pt)", 1.4, min=0.2, max=6, step=0.1, section="Lines"),
          opt.number("line_alpha", "Line opacity", 0.9, min=0.05, max=1, step=0.05, section="Lines"),
          opt.boolean("show_points", "Show measurements", True, section="Lines"),
          opt.number("point_size", "Point size (pt)", 3.5, min=1, max=14, step=0.5, section="Lines"),
          opt.boolean("label_subjects", "Label lines with the subject", False, section="Lines"),
          opt.text("ongoing_value", "Status that means still on study", "Ongoing", section="Lines"),
          opt.boolean("show_thresholds", "Show threshold lines", True, section="Thresholds"),
          opt.number("lower_threshold", "Lower threshold", -30, section="Thresholds"),
          opt.number("upper_threshold", "Upper threshold", 20, section="Thresholds"),
          opt.boolean("threshold_labels", "Label the thresholds", True, section="Thresholds"),
      ])


# ================================================================== SWIMMER
EVENT_SHAPES = ["triangle", "circle", "diamond", "square", "triangle_open", "circle_open"]
EVENT_COLORS = ["#111111", "#C62828", "#6A1B9A", "#00695C", "#EF6C00", "#1565C0"]
_YES = {"yes", "y", "true", "1", "1.0", "ongoing"}


def _prep_swimmer(ctx: Context) -> Prepared:
    """Render type: swimmer — one horizontal bar per subject, with event markers.

    frames
      bars     subject (factor, top to bottom), start, end, key (colour)
      events   subject, time, event (factor), shape, color
      arrows   subject, end, key — subjects still on study
    computed
      subjects (top to bottom), events [{name, shape, color}], groups [keys of
      the bars], has_group, has_ongoing, bar_width
    """
    sname = ctx.var("subject")
    subject = _labels_column(ctx, sname)
    end = ctx.numeric(ctx.var("end")).to_numpy()
    start_name = ctx.var("start", required=False)
    start = ctx.numeric(start_name).to_numpy() if start_name else np.zeros(len(end))
    start = np.where(np.isfinite(start), start, 0.0)
    gname = ctx.var("group", required=False)
    group = _labels_column(ctx, gname) if gname else None
    oname = ctx.var("ongoing", required=False)
    going = _labels_column(ctx, oname) if oname else None
    ev_names = [n for n in ctx.vars("events", min=0) if n]
    if len(ev_names) > 6:
        raise AnalysisError("A swimmer plot shows at most 6 kinds of event.")
    ev_times = [ctx.numeric(n).to_numpy() for n in ev_names]

    rows = [i for i in range(len(end)) if subject[i] is not None and np.isfinite(end[i])]
    if not rows:
        raise AnalysisError("There are no subjects with a duration to plot yet.")
    if any(end[i] < start[i] for i in rows):
        raise AnalysisError("A bar cannot end before it starts: check the start and end columns.")
    subjects = list(dict.fromkeys(subject[i] for i in rows))
    if len(subjects) > MAX_SUBJECTS:
        raise AnalysisError(f"A swimmer plot can show at most {MAX_SUBJECTS} subjects; this table has "
                            f"{len(subjects)}.")
    mine = {s: [i for i in rows if subject[i] == s] for s in subjects}
    key_of = lambda i: (group[i] or "No group") if group is not None else "Time on study"
    keys = list(dict.fromkeys(key_of(i) for i in rows))
    total = {s: max(end[i] for i in mine[s]) for s in subjects}
    order = ctx.opt("sort", "duration")
    if order == "duration":
        subjects = sorted(subjects, key=lambda s: -total[s])
    elif order == "group":
        subjects = sorted(subjects, key=lambda s: (keys.index(key_of(mine[s][0])), -total[s]))
    bars, events, arrows = [], [], []
    styles = [{"name": n, "shape": EVENT_SHAPES[k], "color": EVENT_COLORS[k]} for k, n in enumerate(ev_names)]
    clash = set(keys) & set(ev_names)
    if clash:
        raise AnalysisError(f"A group and an event column are both called “{sorted(clash)[0]}”. Rename one.")
    for s in subjects:
        for i in mine[s]:
            bars.append((s, float(start[i]), float(end[i]), key_of(i)))
            for name, times in zip(ev_names, ev_times):
                if np.isfinite(times[i]):
                    events.append((s, float(times[i]), name))
        last = max(mine[s], key=lambda i: end[i])
        if going is not None and any(str(going[i]).strip().lower() in _YES for i in mine[s] if going[i] is not None):
            arrows.append((s, float(end[last]), key_of(last)))
    bars = pd.DataFrame(bars, columns=["subject", "start", "end", "key"])
    events = pd.DataFrame(events, columns=["subject", "time", "event"])
    arrows = pd.DataFrame(arrows, columns=["subject", "end", "key"])
    for f in (bars, events, arrows):
        f["subject"] = pd.Categorical(f["subject"], categories=subjects)
    bars["key"] = pd.Categorical(bars["key"], categories=keys)
    arrows["key"] = pd.Categorical(arrows["key"], categories=keys)
    events["event"] = pd.Categorical(events["event"], categories=ev_names)
    default_colors = {s["name"]: s["color"] for s in styles}
    end_name = str(ctx.var("end"))
    return Prepared(
        frames={"bars": bars, "events": events, "arrows": arrows},
        computed={"subjects": [str(s) for s in subjects], "events": styles, "groups": keys,
                  "has_group": group is not None, "has_ongoing": len(arrows) > 0,
                  "ongoing_label": str(ctx.opt("ongoing_label", "Ongoing") or "Ongoing")},
        color_keys=keys + ev_names, x_label=end_name, y_label=str(sname), default_colors=default_colors,
        single_color=False)


graph(id="swimmer", name="Swimmer plot", category="Specialized",
      description="One bar per subject for time on study, with markers for response, progression and other events.",
      features={"axes", "x_num", "palette", "legend"}, prepare=_prep_swimmer,
      options=[
          opt.variable("subject", "Subject", opt.ANY, section="Data"),
          opt.variable("end", "Duration (end of the bar)", opt.CONTINUOUS, section="Data"),
          opt.variable("start", "Start of the bar (optional)", opt.CONTINUOUS, required=False, section="Data"),
          opt.variable("group", "Colour bars by (optional)", opt.ANY, required=False, section="Data"),
          opt.variables("events", "Event time columns", opt.CONTINUOUS, min=0, section="Data",
                        help="Each column is one kind of event; its cells hold the time it happened."),
          opt.variable("ongoing", "Still on study? (optional)", opt.ANY, required=False, section="Data"),
          opt.choice("sort", "Order of subjects", [("duration", "Longest at the top"), ("group", "By group, then length"),
                                                   ("data", "As in the table")], "duration", section="Bars"),
          opt.number("bar_width", "Bar thickness", 0.7, min=0.1, max=1, step=0.05, section="Bars"),
          opt.number("fill_alpha", "Bar opacity", 0.85, min=0.05, max=1, step=0.05, section="Bars"),
          opt.number("point_size", "Marker size (pt)", 7, min=2, max=20, step=0.5, section="Bars"),
          opt.text("ongoing_label", "Legend text for the arrow", "Ongoing", section="Bars"),
      ])
