"""Graph types that became standard in recent biology papers: SuperPlots,
estimation plots, Venn diagrams, UpSet plots and dot-plot matrices.

Same contract as ``types.py``: every ``_prep_*`` function does all the
computation and documents the payload (frames + computed) the three drawing
engines receive; the engines only draw.
"""
from __future__ import annotations

import copy
import math

import numpy as np
import pandas as pd

from ..core import options as opt
from ..core.context import Context
from ..core.errors import AnalysisError
from . import compute, style
from .registry import Prepared, graph
from .types import (COLOR_BY, FACET_OPTS, _add_excluded, _kde, _label_text, _on_log, _point_opts, _show_excluded,
                    _wants_excluded, faceted)


def _dark_theme(ctx: Context) -> bool:
    """Is the chosen theme dark? (Neutral default colours must stay visible.)"""
    th = next((t for t in style.themes() if t["id"] == ctx.opt("theme")), style.themes()[0])
    bg = ctx.opt("background") or th.get("panel_bg") or "#FFFFFF"
    try:
        from matplotlib.colors import to_rgb
        r, g, b = to_rgb(bg)
    except ValueError:
        return False
    return 0.299 * r + 0.587 * g + 0.114 * b < 0.4


# =============================================================== SUPERPLOT
def _prep_superplot(ctx: Context) -> Prepared:
    """Render type: superplot (Lord et al. 2020).

    frames
      main     value (num), group (factor = condition), replicate (factor = biological replicate)
               — one row per measurement (cell)
      means    group, replicate, value (mean or median of the measurements of that replicate
               in that condition), n (number of measurements)
      summary  group, n (number of REPLICATES), center (mean of the replicate means), lo, hi
               (error-bar ends from the replicate means; NaN if none)
      excluded value, group, replicate   measurements excluded in the data table (only with
               ``show_excluded``); drawn as grey "×", never part of ``main``, the replicate
               means, the summary or the tests
    computed
      groups, replicates      display orders
      brackets  [{g1, g2, p, label}]  tests computed on the replicate means
      connect   (bool) join the means of each replicate across the conditions
      error     "sem" | "sd" | "ci95" | "none";  center  "mean"
      test      the test actually used ("none", "welch", "t", "paired_t", "tukey", "dunnett")
      n_measurements {group: N}, note (text: what n means)
    Colour keys are the replicates (one colour per biological replicate).
    """
    dep, gv, rv = ctx.var("dep"), ctx.var("group"), ctx.var("replicate")
    gf, rf = ctx.factor(gv), ctx.factor(rv)
    df = pd.DataFrame({"value": ctx.numeric(dep).to_numpy(), "group": gf.astype(object).to_numpy(),
                       "replicate": rf.astype(object).to_numpy()}).dropna().reset_index(drop=True)
    warnings = []
    if ctx.opt("y_scale", "linear") in ("log10", "log2") and (df["value"] <= 0).any():
        warnings.append(f"{int((df['value'] <= 0).sum())} value(s) ≤ 0 cannot be shown on a log axis and were left out.")
        df = df[df["value"] > 0].reset_index(drop=True)
    if df.empty:
        raise AnalysisError("There are no numeric values to plot yet.")
    groups = [str(c) for c in gf.cat.categories if (df["group"] == c).any()]
    reps = [str(c) for c in rf.cat.categories if (df["replicate"] == c).any()]
    if len(reps) > 30:
        raise AnalysisError(f"“{rv}” has {len(reps)} different values. A SuperPlot colors every biological replicate "
                            "separately; choose the column that names the replicate (experiment, animal, day).")
    df["group"] = pd.Categorical(df["group"].astype(str), categories=groups)
    df["replicate"] = pd.Categorical(df["replicate"].astype(str), categories=reps)
    stat = np.median if ctx.opt("replicate_stat", "mean") == "median" else np.mean
    rows = []
    for (g, r), sub in df.groupby(["group", "replicate"], observed=True):
        rows.append({"group": str(g), "replicate": str(r), "value": float(stat(sub["value"])), "n": int(len(sub))})
    means = pd.DataFrame(rows)
    means["group"] = pd.Categorical(means["group"], categories=groups)
    means["replicate"] = pd.Categorical(means["replicate"], categories=reps)
    means = means.sort_values(["group", "replicate"]).reset_index(drop=True)
    error = ctx.opt("error", "sem")
    by_group = {g: means.loc[means["group"] == g, "value"].to_numpy(dtype=float) for g in groups}
    summary = pd.DataFrame([dict(group=g, **compute.summarize(v, "mean", error)) for g, v in by_group.items()])
    summary["group"] = pd.Categorical(summary["group"], categories=groups)
    for c in ("center", "lo", "hi"):
        summary[c] = pd.to_numeric(summary[c], errors="coerce")
    connect = bool(ctx.opt("connect", False))
    paired = means.pivot_table(index="replicate", columns="group", values="value", aggfunc="first", observed=False)
    paired.columns = [str(c) for c in paired.columns]
    test = ctx.opt("stat_test", "none")
    if test == "auto":
        test = "paired_t" if connect else "welch"
    if test == "paired_t" and len(groups) > 1:
        complete = int(paired[groups].dropna().shape[0])
        if complete < 2:
            warnings.append("A paired test needs the same replicates in the conditions that are compared "
                            "(the replicate labels must match across conditions).")
    brackets = compute.pairwise_brackets(
        by_group, test, ctx.opt("stat_comparisons", "all"), ctx.opt("stat_control", ""), ctx.opt("stat_custom", ""),
        ctx.opt("stat_adjust", "holm"), ctx.opt("stat_label", "stars"), bool(ctx.opt("stat_hide_ns", False)),
        paired=paired)
    n_rep = [int(len(v)) for v in by_group.values()]
    n_txt = str(n_rep[0]) if len(set(n_rep)) == 1 else f"{min(n_rep)}–{max(n_rep)}"
    what = {"sem": "mean ± SEM", "sd": "mean ± SD", "ci95": "mean with 95% CI", "none": "mean"}.get(error, "mean")
    note = (f"n = {n_txt} biological replicate{'s' if max(n_rep) != 1 else ''} per condition (not the {len(df)} individual "
            f"measurements). The line shows the {what} of the replicate means")
    note += "; tests compare the replicate means." if test != "none" else "."
    warnings.append(note)
    if min(n_rep) < 3 and test != "none":
        warnings.append("With fewer than 3 replicates per condition a test has almost no power.")
    p = Prepared(frames={"main": df, "means": means, "summary": summary},
                 computed={"groups": groups, "replicates": reps, "brackets": brackets, "connect": connect,
                           "center": "mean", "error": error, "test": test, "note": note,
                           "n_measurements": {g: int((df["group"] == g).sum()) for g in groups}},
                 color_keys=reps, x_label=gv, y_label=dep, legend_title=rv, warnings=warnings)
    if _wants_excluded(ctx):
        ex = pd.DataFrame({"value": ctx.excluded_values(dep), "group": gf.astype(object).to_numpy(),
                           "replicate": rf.astype(object).to_numpy()})
        ex = ex[ex["group"].isin(groups) & ex["replicate"].notna() & _on_log(ctx, "y", ex["value"])].copy()
        ex["group"] = pd.Categorical(ex["group"].astype(str), categories=groups)
        ex["replicate"] = ex["replicate"].astype(str)
        _add_excluded(p, ex)
    return p


_SUPER_TESTS = [("none", "None"), ("auto", "t test (paired when replicates are connected, otherwise Welch)"),
                ("welch", "Welch's t test"), ("t", "Student's t test"), ("paired_t", "Paired t test (matched replicates)"),
                ("tukey", "Tukey (after one-way ANOVA)"), ("dunnett", "Dunnett vs. control (after ANOVA)")]

graph(id="superplot", name="SuperPlot", category="Column",
      description="Every measurement color-coded by biological replicate, with the replicate means on top and "
                  "statistics computed from those means.",
      features={"axes", "y_num", "x_cat", "palette", "flip", "legend", "y_break"}, prepare=faceted(_prep_superplot, panel_notes=True),
      options=[
          opt.variable("dep", "Values (one row per measurement)", opt.CONTINUOUS, section="Data"),
          opt.variable("group", "Condition", opt.ANY, section="Data"),
          opt.variable("replicate", "Biological replicate", opt.ANY, section="Data"),
          *copy.deepcopy(FACET_OPTS),
          opt.boolean("show_points", "Show the individual measurements", True, section="Measurements"),
          opt.choice("point_layout", "Arrangement", [("swarm", "Beeswarm (no overlap)"), ("jitter", "Random jitter"),
                                                     ("aligned", "Aligned in a line")], default="swarm",
                     section="Measurements"),
          opt.number("jitter", "Spread width", 0.36, min=0, max=0.5, step=0.02, section="Measurements"),
          opt.number("point_size", "Point size (pt)", 3.0, min=0.5, max=30, step=0.5, section="Measurements"),
          opt.number("point_alpha", "Point opacity", 0.45, min=0.05, max=1, step=0.05, section="Measurements"),
          _show_excluded(section="Measurements"),
          opt.choice("replicate_stat", "Each replicate is summarized by its", [("mean", "Mean"), ("median", "Median")],
                     default="mean", section="Replicate means"),
          opt.number("mean_size", "Marker size (pt)", 9.0, min=2, max=40, step=0.5, section="Replicate means"),
          opt.choice("mean_shape", "Marker shape", [("circle", "Circles"), ("auto", "A different shape per replicate")],
                     default="circle", section="Replicate means"),
          opt.boolean("connect", "Connect each replicate across the conditions (paired design)", False,
                      section="Replicate means"),
          opt.number("line_width", "Connecting line thickness (pt)", 1.2, min=0.1, max=6, step=0.1,
                     section="Replicate means", visible={"connect": True}),
          opt.boolean("show_summary", "Show mean line & error bars of the replicate means", True,
                      section="Summary & error bars"),
          opt.choice("error", "Error bars", [("sem", "SEM"), ("sd", "SD"), ("ci95", "95% CI"), ("none", "None")],
                     default="sem", section="Summary & error bars"),
          opt.number("summary_width", "Mean line width", 0.5, min=0.05, max=1, step=0.05, section="Summary & error bars",
                     help="As a fraction of the group width."),
          opt.number("error_cap", "Error bar cap width", 0.2, min=0, max=1, step=0.05, section="Summary & error bars",
                     help="As a fraction of the group width; 0 for no caps."),
          opt.number("error_width", "Error bar thickness (pt)", 1.2, min=0.1, max=6, step=0.1,
                     section="Summary & error bars"),
          opt.choice("stat_test", "Test on the replicate means", _SUPER_TESTS, default="none", section="Significance"),
          opt.choice("stat_comparisons", "Comparisons", [("all", "All pairs"), ("control", "Each vs. a control group"),
                                                         ("adjacent", "Neighbouring groups"), ("custom", "Custom pairs")],
                     default="all", section="Significance"),
          opt.level("stat_control", "Control group", ["group"], section="Significance",
                    visible={"stat_comparisons": "control"}),
          opt.text("stat_custom", "Pairs", placeholder="A vs B; A vs C", section="Significance",
                   visible={"stat_comparisons": "custom"}),
          opt.choice("stat_adjust", "Multiple-comparison correction",
                     opt.P_ADJUST[:3] + [("holm_sidak", "Holm–Šidák")] + opt.P_ADJUST[3:], default="holm",
                     section="Significance", visible={"stat_test": ["auto", "welch", "t", "paired_t"]}),
          opt.choice("stat_label", "Label", [("stars", "Stars (*, **, ***)"), ("p", "P value")], default="p",
                     section="Significance"),
          opt.boolean("stat_hide_ns", "Hide non-significant", False, section="Significance"),
      ])


# ========================================================= ESTIMATION PLOT
def _prep_estimation(ctx: Context) -> Prepared:
    """Render type: estimation_plot (Gardner–Altman / Cumming plot; Ho et al. 2019).

    frames
      main     value (num), group (factor) [, subject (chr) when computed.paired]
      excluded value, group   values excluded in the data table (only with ``show_excluded``): grey "×"
               on the raw-data axis; never part of ``main``, the summaries, the bootstrap or the effects
      summary  group, n, center, lo, hi   the gapped line beside the points: mean ± SD
               (median and quartiles when the effect is the median difference)
      effects  group (factor: the test groups, i.e. every group but the control), control (chr),
               effect, lo, hi (bootstrap BCa confidence limits; NaN when not computable), n, n_control
      dist     group, y (effect value), d (density of the bootstrap distribution, scaled so that
               its maximum is 1) — the half-violin of each comparison, sorted by y
    computed
      groups        display order; computed.control is one of them
      comparisons   [{group, control, effect, lo, hi, n_boot, method}]  (same numbers as ``effects``)
      effect        "mean_diff" | "median_diff" | "hedges_g";  effect_label  axis title of the effect axis
      ci            confidence level in percent;  resamples, seed
      layout        "floating" (two groups: effect on a floating axis at the right, Gardner–Altman)
                    | "stacked" (effect axis below the data, Cumming)
      ref, scale    floating layout: the effect value e is drawn at  ref + scale × e  on the data axis
                    (ref = mean/median of the control group, so effect 0 lines up with the control)
      paired        (bool) subjects are joined by lines and the effect is the paired difference
    Axis limits: options ``y_min`` / ``y_max`` belong to the raw-data axis (in the floating layout the
    effect axis is tied to it and follows), ``effect_min`` / ``effect_max`` to the effect axis of the
    stacked layout.
    Colour keys are the groups.
    """
    paired = bool(ctx.opt("paired", False))
    long = ctx.long(with_subject=paired)
    if long.empty:
        raise AnalysisError("There are no numeric values to plot yet.")
    groups = [str(c) for c in long["group"].cat.categories if (long["group"] == c).any()]
    if len(groups) < 2:
        raise AnalysisError("An estimation plot compares groups: choose at least two groups.")
    if len(groups) > 12:
        raise AnalysisError("An estimation plot is limited to 12 groups.")
    long["group"] = pd.Categorical(long["group"].astype(str), categories=groups)
    long = long.reset_index(drop=True)
    control = ctx.opt("control") if ctx.opt("control") in groups else groups[0]
    groups = [control] + [g for g in groups if g != control]            # the control is drawn first
    long["group"] = pd.Categorical(long["group"].astype(str), categories=groups)
    effect = ctx.opt("effect", "mean_diff")
    level = float(min(max(ctx.opt("ci", 95) or 95, 50), 99.9))
    n_boot = int(min(max(ctx.opt("resamples", 5000) or 5000, 500), 20000))
    seed = int(ctx.opt("seed", 12345) or 0)
    values = {g: long.loc[long["group"] == g, "value"].to_numpy(dtype=float) for g in groups}
    wide = None
    if paired:
        wide = long.pivot_table(index="subject", columns="group", values="value", aggfunc="first", observed=False)
        wide.columns = [str(c) for c in wide.columns]
    rows = []
    for g in groups:
        v = values[g]
        if effect == "median_diff":
            c, (lo, hi) = float(np.median(v)), (float(q) for q in np.percentile(v, [25, 75]))
        else:
            c = float(np.mean(v))
            sd = float(np.std(v, ddof=1)) if len(v) > 1 else float("nan")
            lo, hi = c - sd, c + sd
        rows.append({"group": g, "n": int(len(v)), "center": c, "lo": lo, "hi": hi})
    summary = pd.DataFrame(rows)
    summary["group"] = pd.Categorical(summary["group"], categories=groups)
    tests = groups[1:]
    comps, eff_rows, dist_rows, warnings = [], [], [], []
    for i, g in enumerate(tests):
        if paired:
            sub = wide[[control, g]].dropna()
            a, b = sub[control].to_numpy(dtype=float), sub[g].to_numpy(dtype=float)
        else:
            a, b = values[control], values[g]
        res = compute.bootstrap_effect(a, b, effect, paired, level / 100.0, n_boot, seed + i)
        nan = float("nan")
        e, lo, hi = (nan if res[k] is None else float(res[k]) for k in ("effect", "lo", "hi"))
        comps.append({"group": g, "control": control, "effect": res["effect"], "lo": res["lo"], "hi": res["hi"],
                      "n_boot": res["n_boot"], "method": res["method"]})
        eff_rows.append({"group": g, "control": control, "effect": e, "lo": lo, "hi": hi, "n": int(len(b)),
                         "n_control": int(len(a))})
        if res["lo"] is None:
            warnings.append(f"{g} vs. {control}: no confidence interval could be computed "
                            "(at least two values per group and some spread are needed).")
        d = res["dist"]
        if len(d) >= 50 and d[-1] > d[0]:
            q0, q1 = np.quantile(d, [0.001, 0.999])
            grid = np.linspace(q0, q1, 100)
            src = d if len(d) <= 5000 else d[np.linspace(0, len(d) - 1, 5000).astype(int)]
            dens = _kde(src, grid, 1.0)
            if dens.max() > 0:
                dist_rows.append(pd.DataFrame({"group": g, "y": grid, "d": dens / dens.max()}))
    effects = pd.DataFrame(eff_rows)
    effects["group"] = pd.Categorical(effects["group"], categories=tests)
    dist = pd.concat(dist_rows, ignore_index=True) if dist_rows else pd.DataFrame({"group": [], "y": [], "d": []})
    dist["group"] = pd.Categorical(dist["group"], categories=tests)
    layout = ctx.opt("est_layout", "auto")
    if layout == "auto" or (layout == "floating" and len(groups) != 2):
        if layout == "floating":
            warnings.append("The floating effect axis (Gardner–Altman) is for two groups; "
                            "with more groups the effects are drawn on an axis below the data.")
        layout = "floating" if len(groups) == 2 else "stacked"
    ctrl = values[control] if not paired else wide[[control, tests[0]]].dropna()[control].to_numpy(dtype=float)
    ref = float(np.median(ctrl) if effect == "median_diff" else np.mean(ctrl)) if len(ctrl) else 0.0
    scale = 1.0
    if effect == "hedges_g":
        a, b = (ctrl, values[tests[0]]) if not paired else \
            (ctrl, wide[[control, tests[0]]].dropna()[tests[0]].to_numpy(dtype=float))
        e0 = comps[0]["effect"]
        raw = float(np.mean(b) - np.mean(a)) if len(a) and len(b) else 0.0
        scale = raw / e0 if e0 not in (None, 0) and math.isfinite(e0) and raw != 0 else 1.0
    name = compute.EFFECT_LABEL[effect]
    if paired and effect != "hedges_g":
        name = "Paired " + name.lower()
    wide_layout = ctx.opt("layout") == "wide"
    main = long[["value", "group"] + (["subject"] if paired else [])]
    done = sum(c["n_boot"] > 0 for c in comps)
    if done:
        warnings.append(f"Effect size{'s' if done > 1 else ''} with {level:g}% confidence interval{'s' if done > 1 else ''}: "
                        f"{n_boot} bootstrap resamples, bias-corrected and accelerated (BCa), seed {seed}.")
    p = Prepared(frames={"main": main, "summary": summary, "effects": effects, "dist": dist},
                 computed={"groups": groups, "control": control, "comparisons": comps, "effect": effect,
                           "effect_label": name, "ci": level, "resamples": n_boot, "seed": seed, "layout": layout,
                           "ref": ref, "scale": scale, "paired": paired},
                 color_keys=groups, x_label="" if wide_layout else (ctx.opt("group") or ""),
                 y_label="Value" if wide_layout else (ctx.opt("dep") or ""), warnings=warnings)
    p.single_color = ctx.opt("color_by", "group") == "single"
    if _wants_excluded(ctx):
        if wide_layout:
            parts = [pd.DataFrame({"value": ctx.excluded_values(c), "group": c}) for c in ctx.vars("columns", min=1)]
        else:
            parts = [pd.DataFrame({"value": ctx.excluded_values(ctx.var("dep")),
                                   "group": ctx.factor(ctx.var("group")).astype(object).to_numpy()})]
        ex = pd.concat(parts, ignore_index=True)
        ex = ex[ex["group"].isin(groups)].copy()
        ex["group"] = pd.Categorical(ex["group"].astype(str), categories=groups)
        _add_excluded(p, ex)
    return p


graph(id="estimation_plot", name="Estimation plot", category="Column",
      description="The raw data of every group next to the effect size (difference from the control) with its "
                  "bootstrap confidence interval — the Gardner–Altman / Cumming plot.",
      features={"axes", "x_cat", "palette", "legend"}, prepare=_prep_estimation,
      options=[
          *opt.group_layout(paired=True, min_groups=2),
          opt.level("control", "Control (reference) group", ["group", "columns"], section="Data",
                    help="Every other group is compared with this one. Empty: the first group."),
          opt.boolean("paired", "Paired data (the same subjects in every group)", False, section="Data"),
          opt.choice("effect", "Effect size", [("mean_diff", "Mean difference"), ("median_diff", "Median difference"),
                                               ("hedges_g", "Hedges' g (standardized mean difference)")],
                     default="mean_diff", section="Effect size"),
          opt.number("ci", "Confidence level (%)", 95, min=50, max=99.9, step=1, section="Effect size"),
          opt.integer("resamples", "Bootstrap resamples", 5000, min=500, max=20000, section="Effect size"),
          opt.integer("seed", "Random seed", 12345, min=0, max=2147483647, section="Effect size"),
          opt.choice("est_layout", "Layout", [("auto", "Automatic"), ("floating", "Effect on a floating axis at the right "
                                                                                 "(two groups)"),
                                             ("stacked", "Effect axis below the data")],
                     default="auto", section="Effect size"),
          opt.number("violin_width", "Width of the bootstrap distribution", 0.45, min=0, max=0.9, step=0.05,
                     section="Effect size", help="As a fraction of the group width; 0 hides the distribution."),
          opt.number("fill_alpha", "Distribution fill opacity", 0.45, min=0, max=1, step=0.05, section="Effect size"),
          opt.number("effect_size", "Effect marker size (pt)", 7.0, min=1, max=30, step=0.5, section="Effect size"),
          opt.number("error_width", "Interval and summary line thickness (pt)", 1.6, min=0.1, max=6, step=0.1,
                     section="Effect size"),
          *_point_opts(toggle=False, size=4.5, alpha=0.85),
          opt.boolean("show_summary", "Show mean ± SD beside the points", True, section="Points",
                      help="A vertical line from mean − SD to mean + SD with a gap at the mean "
                           "(median and quartiles for the median difference)."),
          opt.number("line_width", "Pairing line thickness (pt)", 0.9, min=0.1, max=6, step=0.1, section="Points",
                     visible={"paired": True}),
          opt.number("line_alpha", "Pairing line opacity", 0.5, min=0.05, max=1, step=0.05, section="Points",
                     visible={"paired": True}),
          opt.number("y_min", "Data axis minimum", None, section="Axes", placeholder="auto",
                     help="Lower limit of the axis with the raw data. With two groups on a floating effect axis, "
                          "the effect axis is tied to the data axis and moves with it."),
          opt.number("y_max", "Data axis maximum", None, section="Axes", placeholder="auto",
                     help="Upper limit of the axis with the raw data. In the floating (two-group) layout the limits "
                          "apply to the data axis; the effect axis follows so that zero stays level with the control mean."),
          opt.number("effect_min", "Effect axis minimum", None, section="Axes", placeholder="auto",
                     help="Lower limit of the effect-size axis below the data (stacked layout). Not used in the "
                          "floating two-group layout, where the effect axis is tied to the data axis."),
          opt.number("effect_max", "Effect axis maximum", None, section="Axes", placeholder="auto",
                     help="Upper limit of the effect-size axis below the data (stacked layout). Keep the whole "
                          "confidence interval inside the limits."),
          COLOR_BY])


# ==================================================================== SETS
def _read_sets(ctx: Context, lo: int, hi: int) -> dict[str, set]:
    names = ctx.vars("sets", min=lo)
    if len(names) > hi:
        raise AnalysisError(f"Choose at most {hi} sets (columns); {len(names)} are selected.")
    out: dict[str, set] = {}
    for n in names:
        members = set()
        for v in ctx.column(n).astype(object):
            t = _label_text(v)
            if t is not None and t.strip():
                members.add(t.strip())
        out[n] = members
    if not any(out.values()):
        raise AnalysisError("The selected columns are empty: every column should list the members of one set.")
    return out


def _region_text(count: int, total: int, counts: bool, percent: bool) -> str:
    pct = f"{count / total * 100:.1f}%" if total else "0%"
    if counts and percent:
        return f"{count}\n({pct})"
    return str(count) if counts else (pct if percent else "")


def _circle(cx: float, cy: float, r: float, n: int = 120) -> tuple[np.ndarray, np.ndarray]:
    t = np.linspace(0, 2 * math.pi, n + 1)
    return cx + r * np.cos(t), cy + r * np.sin(t)


VENN3_ANGLES = (90.0, 210.0, 330.0)          # centres of the three circles, degrees
VENN3_OFFSET, VENN3_RADIUS = 0.6, 1.0


def _prep_venn(ctx: Context) -> Prepared:
    """Render type: venn (2 or 3 sets).

    frames
      circles  set (factor), x, y        outline of every circle as a closed polygon
      regions  key (chr, e.g. "A&B"), n_sets, count, pct (of the union), text (label to draw,
               "" = none), x, y          label position of every region that is drawn
      names    set, text, x, y, va ("bottom" | "top": the text sits above / below its anchor)
    computed
      sets      [{name, size, cx, cy, r}]
      regions   [{sets: [names], count}]   every non-empty exclusive region
      total     size of the union
      xlim, ylim   the box that holds circles and names (draw with equal aspect)
      proportional (bool) circle areas and overlap follow the set sizes (two sets only;
                   three sets always use the fixed symmetric layout)
    Colour keys are the set names.
    """
    sets = _read_sets(ctx, 2, 3)
    names = list(sets)
    k = len(names)
    regions = compute.set_regions(sets)
    count = {tuple(r["sets"]): r["count"] for r in regions}
    total = len(set().union(*sets.values()))
    show_n, show_pct = bool(ctx.opt("show_counts", True)), bool(ctx.opt("show_percent", False))
    sizes = [len(sets[n]) for n in names]
    prop = False
    reg_rows, name_rows = [], []
    pad = 0.12

    def name_text(n, size):
        return f"{n}\n({size})" if ctx.opt("set_labels", "name_size") == "name_size" else n

    if k == 2:
        n12 = count.get((names[0], names[1]), 0)
        prop = bool(ctx.opt("proportional", True)) and min(sizes) > 0
        r1, r2, d = compute.venn2_geometry(sizes[0], sizes[1], n12) if prop else (1.0, 1.0, 1.15)
        centres, radii = [(0.0, 0.0), (d, 0.0)], [r1, r2]
        # regions along the line through both centres
        a_only = (-r1, min(d - r2, r1))
        b_only = (max(r1, d - r2), d + r2)
        both = (max(-r1, d - r2), min(r1, d + r2))
        for key, (x0, x1) in (((names[0],), a_only), ((names[1],), b_only), ((names[0], names[1]), both)):
            c = count.get(key, 0)
            if x1 - x0 <= 1e-9 and c == 0:
                continue                                 # a region that does not exist in the drawing
            reg_rows.append({"key": "&".join(key), "n_sets": len(key), "count": c, "x": (x0 + x1) / 2, "y": 0.0})
        apart = d >= 0.75 * max(r1, r2)
        name_rows.append({"set": names[0], "x": 0.0, "y": r1 + pad, "va": "bottom"})
        name_rows.append({"set": names[1], "x": d, "y": (r2 + pad) if apart else -(r2 + pad),
                          "va": "bottom" if apart else "top"})
    else:
        centres = [(VENN3_OFFSET * math.cos(math.radians(a)), VENN3_OFFSET * math.sin(math.radians(a)))
                   for a in VENN3_ANGLES]
        radii = [VENN3_RADIUS] * 3
        for i in range(3):                               # one set only: outwards from its centre
            a = math.radians(VENN3_ANGLES[i])
            reg_rows.append({"key": names[i], "n_sets": 1, "count": count.get((names[i],), 0),
                             "x": 1.12 * math.cos(a), "y": 1.12 * math.sin(a)})
        for i, j in ((0, 1), (0, 2), (1, 2)):            # two sets: away from the third centre
            third = 3 - i - j
            a = math.radians(VENN3_ANGLES[third] + 180)
            reg_rows.append({"key": f"{names[i]}&{names[j]}", "n_sets": 2, "count": count.get((names[i], names[j]), 0),
                             "x": 0.68 * math.cos(a), "y": 0.68 * math.sin(a)})
        reg_rows.append({"key": "&".join(names), "n_sets": 3, "count": count.get(tuple(names), 0), "x": 0.0, "y": 0.0})
        name_rows.append({"set": names[0], "x": centres[0][0], "y": centres[0][1] + 1 + pad, "va": "bottom"})
        name_rows.append({"set": names[1], "x": centres[1][0] - 0.25, "y": centres[1][1] - 1 - pad, "va": "top"})
        name_rows.append({"set": names[2], "x": centres[2][0] + 0.25, "y": centres[2][1] - 1 - pad, "va": "top"})
    for r in reg_rows:
        r["pct"] = r["count"] / total * 100 if total else 0.0
        r["text"] = _region_text(r["count"], total, show_n, show_pct)
    for r, n, size in zip(name_rows, names, sizes):
        r["text"] = "" if ctx.opt("set_labels", "name_size") == "none" else name_text(n, size)
    circ = []
    for n, (cx, cy), r in zip(names, centres, radii):
        x, y = _circle(cx, cy, max(r, 1e-6))
        circ.append(pd.DataFrame({"set": n, "x": x, "y": y}))
    circles = pd.concat(circ, ignore_index=True)
    circles["set"] = pd.Categorical(circles["set"], categories=names)
    names_df = pd.DataFrame(name_rows)
    names_df["set"] = pd.Categorical(names_df["set"], categories=names)
    labelled = ctx.opt("set_labels", "name_size") != "none"
    lines = 2.4 if ctx.opt("set_labels", "name_size") == "name_size" else 1.3
    room = 0.2 * lines if labelled else 0.0                # head-room for the names (data units, approximate)
    x0 = min(c[0] - r for c, r in zip(centres, radii)) - 0.08
    x1 = max(c[0] + r for c, r in zip(centres, radii)) + 0.08
    y0 = min(c[1] - r for c, r in zip(centres, radii)) - 0.08
    y1 = max(c[1] + r for c, r in zip(centres, radii)) + 0.08
    if labelled:
        y1 = max(y1, max(r["y"] for r in name_rows if r["va"] == "bottom") + room)
        lows = [r["y"] for r in name_rows if r["va"] == "top"]
        if lows:
            y0 = min(y0, min(lows) - room)
    return Prepared(frames={"circles": circles, "regions": pd.DataFrame(reg_rows), "names": names_df},
                    computed={"sets": [{"name": n, "size": s, "cx": c[0], "cy": c[1], "r": r}
                                       for n, s, c, r in zip(names, sizes, centres, radii)],
                              "regions": [{"sets": r["sets"], "count": r["count"]} for r in regions],
                              "total": total, "xlim": [x0, x1], "ylim": [y0, y1], "proportional": prop},
                    color_keys=names)


_SET_HELP = "Each column lists the members of one set (gene names, IDs …); blank cells and repeats are ignored."

graph(id="venn", name="Venn diagram", category="Parts of whole",
      description="Overlap between two or three lists (e.g. gene sets) as intersecting circles with counts.",
      features={"palette"}, prepare=_prep_venn,
      options=[
          opt.variables("sets", "Sets (one column each)", opt.ANY, min=2, max=3, section="Data", help=_SET_HELP),
          opt.boolean("proportional", "Area-proportional circles (two sets)", True, section="Circles"),
          opt.number("fill_alpha", "Fill opacity", 0.4, min=0, max=1, step=0.05, section="Circles"),
          opt.choice("outline", "Outline", [("match", "Same as fill"), ("black", "Black"), ("none", "None")],
                     default="match", section="Circles"),
          opt.number("outline_width", "Outline thickness (pt)", 1.5, min=0, max=6, step=0.25, section="Circles"),
          opt.boolean("show_counts", "Show counts", True, section="Labels"),
          opt.boolean("show_percent", "Show percentages (of all members)", False, section="Labels"),
          opt.choice("set_labels", "Set names", [("name_size", "Name and size"), ("name", "Name"), ("none", "None")],
                     default="name_size", section="Labels"),
          opt.number("label_size", "Label text size (pt)", None, min=3, max=40, step=0.5, section="Labels",
                     placeholder="auto"),
      ])


def _prep_upset(ctx: Context) -> Prepared:
    """Render type: upset (Lex et al. 2014), 2–8 sets.

    frames
      sets           set (factor, top-to-bottom display order of the matrix rows), size
      intersections  id (factor "1".."k", left-to-right display order), count, degree (number of
                     sets in the combination), label (e.g. "A ∩ B"), text (bar label, "" = none)
      matrix         id, set, member (1 = the set takes part in that intersection, else 0)
                     — one row for every cell of the dot matrix
    computed
      sets           [names] in display order;  set_sizes {name: size}
      intersections  [{sets: [names], count}] for the bars shown, in display order
      n_total        number of non-empty intersections;  n_shown  how many of them are drawn
      total          size of the union;  show_set_sizes (bool)
    Intersections are *exclusive*: the members that are in exactly these sets and in no other.
    Colour keys: "Intersection size", "Set size".
    """
    sets = _read_sets(ctx, 2, 8)
    names = list(sets)
    if ctx.opt("sort_sets", "size") == "size":
        names = sorted(names, key=lambda n: -len(sets[n]))               # stable: ties keep the data order
    regions = [r for r in compute.set_regions(sets)]
    order = {n: i for i, n in enumerate(names)}
    for r in regions:
        r["sets"] = sorted(r["sets"], key=order.get)
    min_size = int(ctx.opt("min_size", 1) or 0)
    n_total = len(regions)
    regions = [r for r in regions if r["count"] >= max(min_size, 1)]
    pattern = lambda r: tuple(order[s] for s in r["sets"])              # noqa: E731
    if ctx.opt("sort_by", "size") == "degree":
        regions.sort(key=lambda r: (len(r["sets"]), -r["count"], pattern(r)))
    else:
        regions.sort(key=lambda r: (-r["count"], len(r["sets"]), pattern(r)))
    regions = regions[:int(min(max(ctx.opt("max_intersections", 30) or 30, 1), 100))]
    if not regions:
        raise AnalysisError("No intersection has enough members to be shown; lower the minimum intersection size.")
    ids = [str(i + 1) for i in range(len(regions))]
    show = bool(ctx.opt("show_counts", True))
    inter = pd.DataFrame({"id": pd.Categorical(ids, categories=ids), "count": [r["count"] for r in regions],
                          "degree": [len(r["sets"]) for r in regions],
                          "label": [" ∩ ".join(r["sets"]) for r in regions],
                          "text": [str(r["count"]) if show else "" for r in regions]})
    mat = pd.DataFrame([{"id": i, "set": n, "member": int(n in r["sets"])} for i, r in zip(ids, regions) for n in names])
    mat["id"] = pd.Categorical(mat["id"], categories=ids)
    mat["set"] = pd.Categorical(mat["set"], categories=names)
    sets_df = pd.DataFrame({"set": pd.Categorical(names, categories=names), "size": [len(sets[n]) for n in names]})
    warnings = []
    if len(regions) < n_total:
        warnings.append(f"{len(regions)} of {n_total} intersections are shown.")
    p = Prepared(frames={"sets": sets_df, "intersections": inter, "matrix": mat},
                 computed={"sets": names, "set_sizes": {n: len(sets[n]) for n in names},
                           "intersections": [{"sets": r["sets"], "count": r["count"]} for r in regions],
                           "n_total": n_total, "n_shown": len(regions),
                           "total": len(set().union(*sets.values())),
                           "show_set_sizes": bool(ctx.opt("show_set_sizes", True))},
                 color_keys=["Intersection size", "Set size"], warnings=warnings,
                 x_label="Set size", y_label="Intersection size")
    dark = _dark_theme(ctx)
    p.default_colors = {"Intersection size": "#E5E7EB" if dark else "#2F3542",
                        "Set size": "#9CA3AF" if dark else "#7B8494"}
    return p


graph(id="upset", name="UpSet plot", category="Parts of whole",
      description="Overlaps between up to eight lists: a bar for the size of every intersection above a dot matrix "
                  "that says which sets it combines.",
      features={"palette"}, prepare=_prep_upset,
      options=[
          opt.variables("sets", "Sets (one column each)", opt.ANY, min=2, max=8, section="Data", help=_SET_HELP),
          opt.choice("sort_by", "Order of the intersections", [("size", "Largest first"),
                                                               ("degree", "By number of sets, then size")],
                     default="size", section="Intersections"),
          opt.integer("max_intersections", "Maximum number shown", 30, min=1, max=100, section="Intersections"),
          opt.integer("min_size", "Minimum intersection size", 1, min=0, max=1000000, section="Intersections"),
          opt.boolean("show_counts", "Print the counts on the bars", True, section="Intersections"),
          opt.number("bar_width", "Bar width", 0.6, min=0.05, max=1, step=0.05, section="Intersections"),
          opt.choice("sort_sets", "Order of the sets", [("size", "Largest first"), ("data", "As selected")],
                     default="size", section="Sets"),
          opt.boolean("show_set_sizes", "Show the set-size bars", True, section="Sets"),
          opt.number("point_size", "Dot size (pt)", 8.0, min=1, max=30, step=0.5, section="Sets"),
          opt.number("line_width", "Connecting line thickness (pt)", 1.6, min=0.1, max=6, step=0.1, section="Sets"),
      ])


# ============================================================== DOT MATRIX
def _prep_dot_matrix(ctx: Context) -> Prepared:
    """Render type: dot_matrix (marker genes × clusters, enrichment terms × comparisons …).

    frames
      main      x (factor: columns left to right), y (factor: first level at the TOP), size, color
                (the plotted numbers; NaN where there is none), d (dot diameter in pt, already scaled)
      size_key  value, d (pt), label     entries of the size legend (empty without a size variable)
    computed
      size_range  [lo, hi, smallest value] of the size variable: the dot diameters are scaled to
                  lo–hi (panels of a faceted graph share it, like the colour limits, so that dots
                  compare across panels); None without a size variable
      x_levels, y_levels
      has_size, has_color (bool);  size_label, color_label  (legend titles)
      vmin, vmax    colour-scale limits
    Colours: options["_colormap"] (hex stops from low to high); without a colour variable all
    dots have one neutral colour.
    """
    xv, yv = ctx.var("x"), ctx.var("y")
    sv, cv = ctx.var("size", required=False), ctx.var("color", required=False)
    if not sv and not cv:
        raise AnalysisError("Choose a column for the dot size, the dot color, or both.")
    xf, yf = ctx.factor(xv), ctx.factor(yv)
    df = pd.DataFrame({"x": xf.astype(object).to_numpy(), "y": yf.astype(object).to_numpy(),
                       "size": ctx.numeric(sv).to_numpy() if sv else np.nan,
                       "color": ctx.numeric(cv).to_numpy() if cv else np.nan})
    df = df[df["x"].notna() & df["y"].notna()]
    has_value = pd.Series(False, index=df.index)
    if sv:
        has_value |= df["size"].notna()
    if cv:
        has_value |= df["color"].notna()
    df = df[has_value]
    if df.empty:
        raise AnalysisError("There are no values to plot yet.")
    warnings = []
    fv = ctx.var("facet", required=False)
    split = bool(fv) and ctx.factor(fv).nunique() > 1     # the whole data of a faceted graph: panels are prepared separately
    if df.duplicated(["x", "y"]).any() and not split:
        warnings.append("Some X–Y combinations occur more than once; their values were averaged.")
        df = df.groupby(["x", "y"], sort=False, as_index=False).mean(numeric_only=True)
    xs = [str(c) for c in xf.cat.categories if (df["x"] == c).any()]
    ys = [str(c) for c in yf.cat.categories if (df["y"] == c).any()]
    if len(xs) > 200 or len(ys) > 200:
        raise AnalysisError("A dot plot matrix is limited to 200 categories on each axis.")
    df["x"] = pd.Categorical(df["x"].astype(str), categories=xs)
    df["y"] = pd.Categorical(df["y"].astype(str), categories=ys)
    d_max = float(ctx.opt("size_max", 14) or 14)
    d_min = float(min(ctx.opt("size_min", 1.5) or 0, d_max))
    key = pd.DataFrame({"value": [], "d": [], "label": []})
    if sv:
        s = df["size"].to_numpy(dtype=float)
        fin = s[np.isfinite(s)]
        smin, smax = (float(fin.min()), float(fin.max())) if len(fin) else (0.0, 1.0)
        if smin >= 0:                                    # area proportional to the value, from zero
            lo, hi = 0.0, smax or 1.0
        else:
            lo, hi = smin, smax if smax > smin else smin + 1.0
        if ctx.options.get("_size_range"):               # a panel of a faceted graph: the scale of the whole graph
            lo, hi, smin = (float(v) for v in ctx.options["_size_range"])
            smax = hi
        size_range = [lo, hi, smin]

        def diam(v):
            f = np.sqrt(np.clip((np.asarray(v, dtype=float) - lo) / (hi - lo), 0, 1))
            return d_min + (d_max - d_min) * f
        df["d"] = np.where(np.isfinite(s), diam(s), np.nan)
        from matplotlib.ticker import MaxNLocator
        ticks = [float(t) for t in MaxNLocator(nbins=4, steps=[1, 2, 2.5, 5, 10]).tick_values(max(smin, lo), hi)
                 if max(smin, lo) - 1e-12 <= t <= hi + 1e-12 and (t > lo or smin < 0)]
        if len(ticks) > 4:
            ticks = ticks[::2] if ticks[-1] == ticks[::2][-1] else ticks[1::2]
        if not ticks:
            ticks = [hi]
        if d_max - d_min > 1e-6:                         # (all dots the same size: nothing to explain)
            key = pd.DataFrame({"value": ticks, "d": [float(diam(t)) for t in ticks], "label": [f"{t:g}" for t in ticks]})
    else:
        df["d"] = d_max * 0.7
        size_range = None
    vmin, vmax = 0.0, 1.0
    if cv:
        c = df["color"].to_numpy(dtype=float)
        fin = c[np.isfinite(c)]
        if len(fin):
            vmin, vmax = float(fin.min()), float(fin.max())
        if ctx.opt("center_zero", False):
            lim = max(abs(vmin), abs(vmax)) or 1.0
            vmin, vmax = -lim, lim
        if ctx.opt("color_min") is not None:
            vmin = float(ctx.opt("color_min"))
        if ctx.opt("color_max") is not None:
            vmax = float(ctx.opt("color_max"))
        if not vmax > vmin:
            vmin, vmax = vmin - 0.5, vmin + 0.5
    df = df.sort_values(["y", "x"]).reset_index(drop=True)
    return Prepared(frames={"main": df[["x", "y", "size", "color", "d"]], "size_key": key},
                    computed={"x_levels": xs, "y_levels": ys, "has_size": bool(sv), "has_color": bool(cv),
                              "size_label": sv or "", "color_label": cv or "", "vmin": vmin, "vmax": vmax,
                              "size_range": size_range},
                    x_label=xv, y_label=yv, legend_title=cv or "", warnings=warnings)


graph(id="dot_matrix", name="Dot plot matrix", category="Matrix",
      description="A grid of dots whose size shows one number and whose color shows another — marker genes "
                  "across clusters, enriched pathways across comparisons.",
      features={"axes", "x_cat", "colormap"}, prepare=faceted(_prep_dot_matrix, panel_notes=True),
      options=[
          opt.variable("x", "Columns (X axis categories)", opt.ANY, section="Data"),
          opt.variable("y", "Rows (Y axis categories)", opt.ANY, section="Data"),
          opt.variable("size", "Dot size", opt.CONTINUOUS, required=False, section="Data"),
          opt.variable("color", "Dot color", opt.CONTINUOUS, required=False, section="Data"),
          *[o for o in copy.deepcopy(FACET_OPTS) if o["name"] != "facet_axes"],
          opt.number("size_max", "Largest dot (pt)", 14, min=2, max=60, step=1, section="Dots"),
          opt.number("size_min", "Smallest dot (pt)", 1.5, min=0, max=30, step=0.5, section="Dots"),
          opt.boolean("dot_outline", "Outline the dots", False, section="Dots"),
          opt.boolean("show_size_legend", "Show the size legend", True, section="Dots"),
          opt.boolean("center_zero", "Center the color scale on zero", False, section="Colors & theme"),
          opt.number("color_min", "Color scale minimum", None, section="Colors & theme", placeholder="auto"),
          opt.number("color_max", "Color scale maximum", None, section="Colors & theme", placeholder="auto"),
          opt.boolean("show_colorbar", "Show color scale", True, section="Colors & theme"),
      ])
