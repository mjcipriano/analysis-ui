"""Global curve fitting: one model, several data sets, some parameters shared."""
from __future__ import annotations

import math

import numpy as np
from scipy import stats

from ..core import AnalysisError, COLORS, Context, Results, analysis, new_figure, opt, stars
from ..core import curvefit, globalfit
from ..core.curvefit import MODELS
from . import curve_fitting as cf

NEEDS_VALUES = [m.id for m in MODELS.values() if m.constants]


@analysis(
    id="global_curve_fit", name="Global curve fit (shared parameters)", category=cf.CATEGORY,
    description="Fit several data sets at once, sharing parameters between them: binding kinetics (kon, koff), "
                "enzyme inhibition (Ki), parallel dose–response curves, or your own equation.",
    keywords="global fit shared parameters kinetics kon koff kd association dissociation inhibition ki competitive "
             "uncompetitive non-competitive mixed morrison tight binding cheng prusoff parallel curves ec50 custom "
             "equation simultaneous nonlinear regression",
    options=[
        opt.variable("x", "X", opt.CONTINUOUS),
        opt.variables("y", "Y (each column is a data set)", opt.CONTINUOUS, min=1),
        opt.variable("group", "Split Y into data sets by", opt.ANY, required=False,
                     help="Optional. Use with a single Y column."),
        opt.choice("model", "Model", cf.MODEL_CHOICES, default="4pl"),
        opt.text("equation", "Your equation", "", placeholder=cf.EQUATION_PLACEHOLDER, multiline=True,
                 visible={"model": "custom"}),
        opt.text("values", "Known values for each data set", "", placeholder="e.g. I = 0, 1, 3, 10",
                 visible={"model": NEEDS_VALUES + ["custom"]}),
        opt.choice("sharing", "Shared between data sets", [
            ("auto", "Automatic (the usual choice for the model)"), ("choose", "The parameters I list"),
            ("all", "Every parameter (one curve)"), ("none", "Nothing (separate curves)")], default="auto"),
        opt.text("shared", "Shared parameters", "", placeholder="e.g. Bottom, Top", visible={"sharing": "choose"}),
        opt.choice("test", "Test for differences between data sets", [
            ("separate", "Each separately fitted parameter"), ("chosen", "The parameters I list"),
            ("none", "No test")], default="separate", section="Differences"),
        opt.text("test_params", "Parameters to test", "", placeholder="e.g. HillSlope", section="Differences",
                 visible={"test": "chosen"}),
        opt.choice("compare", "Compare models (AICc)", [
            ("none", "No comparison"), ("inhibition", "All four enzyme inhibition mechanisms"),
            ("model", "A second model")], default="none", section="Differences"),
        opt.choice("model2", "Second model", cf.MODEL_CHOICES, default="3pl", section="Differences",
                   visible={"compare": "model"}),
        opt.text("equation2", "Equation of the second model", "", placeholder=cf.EQUATION_PLACEHOLDER,
                 multiline=True, section="Differences", visible={"compare": "model", "model2": "custom"}),
        opt.text("constraints", "Fix parameters to constants", "", placeholder="e.g. Bottom=0", section="Fitting"),
        opt.text("start", "Starting values", "", placeholder="automatic", section="Fitting"),
        opt.text("bounds", "Bounds on parameters", "", placeholder="e.g. Hill > 0, 0 < f < 1", section="Fitting"),
        opt.choice("ci_method", "Confidence intervals", [
            ("profile", "Asymmetrical (profile likelihood)"), ("asymptotic", "Symmetrical (asymptotic)")],
            default="profile", section="Fitting"),
        opt.choice("weighting", "Weighting", cf._WEIGHTS, default="none", section="Fitting"),
        opt.text("interp_y", "Interpolate X at these Y values", "", placeholder="e.g. 50, 90",
                 section="Interpolate"),
        opt.text("interp_x", "Predict Y at these X values", "", placeholder="e.g. 0.1, 1, 10",
                 section="Interpolate"),
        opt.boolean("show_derived", "Derived values (Kd, half-life, IC50 …)", True, section="Output"),
        opt.boolean("runs_test", "Runs test", True, section="Output"),
        opt.boolean("replicates_test", "Replicates test for lack of fit", True, section="Output"),
        opt.boolean("show_plot", "Plot of data and fitted curves", True, section="Plots"),
        opt.boolean("show_band", "95% confidence band", False, section="Plots"),
        opt.boolean("show_residuals", "Residual plot", True, section="Plots"),
        opt.choice("x_axis", "X axis", cf._X_AXIS, default="auto", section="Plots"),
    ])
def global_curve_fit(ctx: Context) -> Results:
    xname, sets, dropped = cf._xy_datasets(ctx)
    names = list(sets)
    model_id = ctx.opt("model", "4pl")
    base = cf.chosen_model(model_id, ctx.opt("equation", ""))
    model = cf.user_settings(base, ctx.opt("bounds", ""), ctx.opt("start", ""))
    fixed = curvefit.parse_constraints(ctx.opt("constraints", ""), model)
    values, note = globalfit.resolve_constants(model, ctx.opt("values", ""), names, fixed)
    used_values = list(dict.fromkeys(k for v in values for k in v))
    free = [p for p in model.params if p not in fixed and p not in used_values]
    if not free:
        raise AnalysisError("Every parameter is fixed, so there is nothing left to fit.")
    shared = globalfit.sharing(model, ctx.opt("sharing", "auto"), ctx.opt("shared", ""), free, bool(used_values))
    weighting = ctx.opt("weighting", "none")
    ci_method = ctx.opt("ci_method", "profile")
    data = [globalfit.DataSet(n, sets[n][0], sets[n][1], v) for n, v in zip(names, values)]
    g = globalfit.fit_global(model, data, shared, fixed, weighting=weighting)
    fit, many = g.fit, len(g.sets) > 1
    own = [p for p in g.free if p not in g.shared]

    r = Results()
    if dropped:
        r.warn(f"{dropped} row(s) with a missing X or Y value were ignored.")
    for d in g.sets:
        lost = len(sets[d.name][0]) - len(d.x)
        if lost:
            r.warn(f"Data set “{d.name}”: {lost} point(s) were excluded because this model needs "
                   f"{'positive' if model.positive_x else 'non-negative'} X values.")
    if not many:
        r.warn("There is only one data set, so nothing is shared: this is an ordinary curve fit.")
    elif not g.shared:
        r.warn("No parameter is shared, so the curves are the same as separate fits. To link the data sets, choose "
               "“The parameters I list” under “Shared between data sets”.")
    prob = _problem(g)
    if prob:
        r.warn(f"{prob}. Share more parameters, fix one to a known value, or add data that define it.")
    cf.setting_warnings(r, fit)
    cf.constant_e_warning(r, model)
    if model.id == "custom" and len(fit.model.params) >= 5 and not model.user_starts:
        r.warn("Starting values were found automatically by searching. With this many parameters the search can miss "
               "the best solution, so check the plot and, if a curve is off, type starting values.")

    lines = [model.name, fit.model.equation]
    if model.id == "custom":
        lines.append(f"x is {xname}." + (" log is the natural logarithm." if "log(" in model.equation else ""))
    elif model.description:
        lines.append(model.description)
    lines.append("Shared by all data sets (one value): " + (", ".join(g.shared) or "nothing") + ".")
    lines.append("Fitted separately for each data set: " + (", ".join(own) or "nothing") + ".")
    if note:
        lines.append(note)
    r.text("\n".join(lines), title="Model")

    # ---- data sets
    cols = [("dataset", "Data set", "text")] + [(f"c_{c}", f"{c} (known)", "num") for c in used_values] + [
        ("n", "Points", "int"), ("r2", "R²", "num"), ("ss", "Sum of squares", "num")]
    t = r.table("Data sets", cols)
    for d in g.sets:
        v = g.views[d.name]
        t.add_row(dataset=d.name, n=v.n, r2=v.r2, ss=v.ss_res, **{f"c_{c}": d.constants.get(c) for c in used_values})

    # ---- best-fit values
    t = r.table("Best-fit values", [("dataset", "Data set", "text"), ("param", "Parameter", "text"),
                                    ("value", "Best-fit value", "num"), ("se", "Std. error", "num"),
                                    ("lo", "95% CI lower", "num"), ("hi", "95% CI upper", "num")])
    everyone = "All (shared)" if many else g.sets[0].name
    ci = g.ci(ci_method)
    for p in g.shared:
        n = fit.model.params[g.index[0][g.free.index(p)]]
        t.add_row(dataset=everyone, param=p, value=fit.params[n], se=fit.se[n], lo=ci[n][0], hi=ci[n][1])
    for d, idx in zip(g.sets, g.index):
        for p in own:
            n = fit.model.params[idx[g.free.index(p)]]
            t.add_row(dataset=d.name, param=p, value=fit.params[n], se=fit.se[n], lo=ci[n][0], hi=ci[n][1])
    for p, v in fixed.items():
        t.add_row(dataset="All" if many else everyone, param=f"{p} (fixed)", value=v)
    t.note("All data sets fitted together by least squares; standard errors and intervals come from the joint fit "
           f"({fit.dof} degrees of freedom). " + cf._CI_NOTES[ci_method])
    if weighting != "none":
        t.note(cf._WEIGHT_NOTES[weighting] + " Weights are worked out within each data set.")

    # ---- derived
    if ctx.opt("show_derived", True):
        per = {d.name: cf.derived_values(g.views[d.name], g.view_ci(d.name, ci_method)) for d in g.sets}
        rows, done = [], set()
        for name, derived in per.items():
            for q in derived:
                if q["name"] in done:
                    continue
                same = [next((o for o in v if o["name"] == q["name"]), None) for v in per.values()]
                if many and all(o and math.isclose(o["value"], q["value"], rel_tol=1e-12) for o in same):
                    done.add(q["name"])
                    rows.append((everyone, q))
                else:
                    rows.append((name, q))
        if rows:
            t = r.table("Derived values", [("dataset", "Data set", "text"), ("param", "Quantity", "text"),
                                           ("value", "Value", "num"), ("lo", "95% CI lower", "num"),
                                           ("hi", "95% CI upper", "num")])
            for name, q in rows:
                t.add_row(dataset=name, param=q["name"], value=q["value"], lo=q["lo"], hi=q["hi"])
            t.note("CIs of transformed parameters are the transformed limits of the parameter's CI; CIs of "
                   "combinations of parameters use the delta method (on the logarithm for Kd-like ratios).")

    # ---- goodness of fit
    t = r.table("Goodness of fit (all data sets together)", [
        ("n", "Points analysed", "int"), ("k", "Fitted parameters", "int"), ("df", "Degrees of freedom", "int"),
        ("r2", "R²", "num"), ("adj", "Adjusted R²", "num"), ("ss", "Sum of squares", "num"), ("syx", "Sy.x", "num"),
        ("aicc", "AICc", "num")])
    t.add_row(n=fit.n, k=fit.k, df=fit.dof, r2=fit.r2, adj=fit.adj_r2, ss=fit.ss_res, syx=fit.sy_x, aicc=fit.aicc)
    t.note("R² is computed over all points around their common mean." +
           (" Sum of squares, Sy.x and R² are weighted." if weighting != "none" else ""))

    if ctx.opt("runs_test", True):
        rows = []
        for d in g.sets:
            v = g.views[d.name]
            rx, rres = cf._means_at_x(v.x, cf._weighted_residuals(v))
            rt = cf.runs_test(rres)
            if rt:
                rows.append((d.name, rt))
        if rows:
            t = r.table("Runs test", [("dataset", "Data set", "text"), ("above", "Points above curve", "int"),
                                      ("below", "Points below curve", "int"), ("runs", "Number of runs", "int"),
                                      ("p", "P value", "p"), ("verdict", "Deviation from model", "text")])
            for name, rt in rows:
                t.add_row(dataset=name, **rt, verdict="Significant" if rt["p"] < 0.05 else "Not significant")
            t.note("Wald–Wolfowitz runs test on the signs of the residuals in X order (mean residual at each X). "
                   "A small P value suggests the curve deviates systematically from that data set.")
    if ctx.opt("replicates_test", True):
        _lack_of_fit(r, g)

    sentences = _parameter_tests(r, ctx, g)
    sentences += _model_comparison(r, ctx, g, model, fixed, names, sets, used_values)

    _interpolate(r, ctx, g, xname)
    r.summary(_summary(g, ci_method) + "".join(" " + s for s in sentences))
    _plots(r, ctx, g, xname, weighting)

    gopts = {"x": xname, "y": list(ctx.options["y"]), "group": ctx.options.get("group"), "fit": model.id,
             "fit_global": True, "fit_shared": ", ".join(g.shared)}
    if used_values:
        gopts["fit_values"] = "; ".join(f"{c} = " + ", ".join(repr(float(d.constants[c])) for d in g.sets)
                                        for c in used_values)
    for graph_key, key in (("fit_equation", "equation"), ("fit_constraints", "constraints"), ("fit_start", "start"),
                           ("fit_bounds", "bounds")):
        if ctx.opt(key, "") and (key != "equation" or model.id == "custom"):
            gopts[graph_key] = ctx.opt(key)
    if weighting != "none":
        gopts["fit_weighting"] = weighting
    if cf._use_log_x(ctx.opt("x_axis", "auto"), model, [d.x for d in g.sets]):
        gopts["x_scale"] = "log10"
    r.graph("Create an XY graph with this global fit", "xy", gopts)
    return r


def _problem(g: globalfit.GlobalFit) -> str | None:
    fit = g.fit
    lost = [n for n, v in fit.se.items() if not math.isfinite(v)]
    if lost:
        return (f"The fit is ambiguous: {', '.join(lost[:6])} could not be determined from these data "
                "(infinite standard error)")
    dep = cf.dependencies(fit)
    if np.any(dep > 0.9999):
        worst = fit.model.params[int(np.nanargmax(dep))]
        return (f"The fit is ambiguous: {worst} is almost completely intertwined with the other parameters "
                "(dependency > 0.9999)")
    vague = [n for n in fit.model.params if n.split(" [")[0] in cf._SCALE_PARAMS and fit.se[n] > abs(fit.params[n])]
    if vague:
        return f"{', '.join(vague[:6])} is very uncertain (standard error larger than the estimate)"
    return None


def _lack_of_fit(r: Results, g: globalfit.GlobalFit) -> None:
    fit = g.fit
    ss_pe, n_x = 0.0, 0
    for d in g.sets:
        v = g.views[d.name]
        w = v.weights if v.weights is not None else np.ones(v.n)
        for x in np.unique(v.x):
            sel = v.x == x
            ybar = np.average(v.y[sel], weights=w[sel])
            ss_pe += float(np.sum(w[sel] * (v.y[sel] - ybar) ** 2))
            n_x += 1
    df_pe, df_lof = fit.n - n_x, n_x - fit.k
    if df_pe <= 0 or df_lof <= 0 or ss_pe <= 0:
        return
    ss_lof = max(fit.ss_res - ss_pe, 0.0)
    F = (ss_lof / df_lof) / (ss_pe / df_pe)
    p = float(stats.f.sf(F, df_lof, df_pe))
    t = r.table("Replicates test for lack of fit", [
        ("sd_replicates", "SD replicates", "num"), ("sd_lof", "SD lack of fit", "num"), ("F", "F", "num"),
        ("df1", "DFn", "int"), ("df2", "DFd", "int"), ("p", "P value", "p"),
        ("verdict", "Evidence of inadequate model?", "text")])
    t.add_row(sd_replicates=math.sqrt(ss_pe / df_pe), sd_lof=math.sqrt(ss_lof / df_lof), F=F, df1=df_lof,
              df2=df_pe, p=p, verdict="Yes" if p < 0.05 else "No")
    t.note("Scatter of the means around the global curves compared with the scatter among replicates, over all "
           "data sets.")


def _parameter_tests(r: Results, ctx: Context, g: globalfit.GlobalFit) -> list[str]:
    mode = ctx.opt("test", "separate")
    if mode == "none" or len(g.sets) < 2:
        return []
    if mode == "chosen":
        wanted = []
        for token in ctx.opt("test_params", "").replace(";", ",").split(","):
            if not token.strip():
                continue
            name = curvefit._param_name(token, g.model)
            if name not in g.free:
                raise AnalysisError(f"{name} is fixed or a known value, so it cannot be tested.")
            wanted.append(name)
        if not wanted:
            r.warn("No parameter to test was listed.")
    else:
        wanted = [p for p in g.free if p not in g.shared]
    if len(wanted) > 8:
        r.warn(f"Only the first 8 of {len(wanted)} parameters were tested.")
        wanted = wanted[:8]
    rows, sentences = [], []
    for p in wanted:
        try:
            together, apart = globalfit.compare_parameter(g, p)
        except (AnalysisError, ValueError, np.linalg.LinAlgError) as exc:
            r.warn(f"{p} could not be tested: {exc}")
            continue
        c = curvefit.compare_fits(together.fit, apart.fit)
        if not math.isfinite(c["F"]):
            r.warn(f"{p} could not be tested: too few points.")
            continue
        differs = c["p"] < 0.05
        rows.append(dict(param=p, ss1=together.fit.ss_res, df1=together.fit.dof, ss2=apart.fit.ss_res,
                         df2=apart.fit.dof, F=c["F"], dfn=c["df1"], dfd=c["df2"], p=c["p"], s=stars(c["p"]),
                         a1=together.fit.aicc, a2=apart.fit.aicc,
                         verdict="Differs between data sets" if differs else "No evidence of a difference"))
        sentences.append(f"{p} {'differs' if differs else 'does not differ detectably'} between the data sets "
                         f"(F({c['df1']}, {c['df2']}) = {c['F']:.3g}, {cf.p_phrase(c['p'])}).")
    if rows:
        t = r.table("Do parameters differ between data sets?", [
            ("param", "Parameter", "text"), ("ss1", "SS, one value", "num"), ("df1", "df", "int"),
            ("ss2", "SS, separate values", "num"), ("df2", "df", "int"), ("F", "F", "num"), ("dfn", "DFn", "int"),
            ("dfd", "DFd", "int"), ("p", "P value", "p"), ("s", "Summary", "text"),
            ("a1", "AICc, one value", "num"), ("a2", "AICc, separate", "num"), ("verdict", "Conclusion", "text")])
        for row in rows:
            t.add_row(row)
        t.note("Extra sum-of-squares F test. For each parameter two global fits are compared that differ only in "
               "that parameter: one value for all data sets (null hypothesis) or one per data set. The other "
               "parameters are shared or not as in the fit above"
               + (", and both use the weights of that fit" if g.fit.weights is not None else "")
               + ". The lower AICc is also the preferred choice. P values are not corrected for testing several "
                 "parameters.")
    return sentences


def _model_comparison(r: Results, ctx: Context, g, model, fixed, names, sets, used_values) -> list[str]:
    mode = ctx.opt("compare", "none")
    if mode == "none":
        return []
    if mode == "inhibition":
        if model.id not in curvefit.INHIBITION_MODELS:
            r.warn("The four inhibition mechanisms can only be compared when the model is one of them.")
            return []
        others = [MODELS[m] for m in curvefit.INHIBITION_MODELS if m != model.id]
    else:
        other = cf.chosen_model(ctx.opt("model2", "3pl"), ctx.opt("equation2", ""))
        if other.id == model.id and other.equation == g.model.equation:
            r.warn("The second model is the same as the first; choose a different model to compare.")
            return []
        others = [other]
    results = [(model.name, g)]
    for other in others:
        try:
            keep = {k: v for k, v in fixed.items() if k in other.params}
            bounds = {k: v for k, v in curvefit.parse_bounds(ctx.opt("bounds", ""), model).items()
                      if k in other.params}
            starts = {k: v for k, v in model.user_starts.items() if k in other.params}
            other = curvefit.with_settings(other, bounds, starts)
            known = [{k: v for k, v in d.constants.items() if k in other.params} for d in g.sets]
            missing = [c for c in other.constants if c not in keep and not all(c in k for k in known)]
            if missing:
                raise AnalysisError(f"it needs known values of {', '.join(missing)}, which the first model does not")
            free = [p for p in other.params if p not in keep and not any(p in k for k in known)]
            sharing = ctx.opt("sharing", "auto")
            if mode == "inhibition" and sharing == "choose":
                shared = [p for p in free if p in g.shared or (p == "Alpha" and "Ki" in g.shared)]
            elif sharing == "choose":
                shared = [p for p in free if p in g.shared]
            else:
                shared = globalfit.sharing(other, sharing, "", free, bool(used_values))
            data = [globalfit.DataSet(d.name, sets[d.name][0], sets[d.name][1], k) for d, k in zip(g.sets, known)]
            sigma = None if g.fit.weights is None else 1 / np.sqrt(g.fit.weights)
            fitted = globalfit.fit_global(other, data, shared, keep, sigma=sigma)
            if fitted.fit.n != g.fit.n:
                raise AnalysisError("it uses a different set of points (negative or zero X)")
            results.append((other.name, fitted))
        except (AnalysisError, ValueError, np.linalg.LinAlgError) as exc:
            r.warn(f"“{other.name}” could not be compared: {exc}")
    scored = [(n, x) for n, x in results if math.isfinite(x.fit.aicc)]
    if len(scored) < 2:
        r.warn("AICc needs more points than these data have; no comparison was made.")
        return []
    best = min(x.fit.aicc for _, x in scored)
    rel = [math.exp(-0.5 * (x.fit.aicc - best)) for _, x in scored]
    t = r.table("Comparison of models (AICc)", [
        ("model", "Model", "text"), ("k", "Fitted parameters", "int"), ("df", "df", "int"),
        ("ss", "Sum of squares", "num"), ("aicc", "AICc", "num"), ("delta", "Above the best", "num"),
        ("weight", "Akaike weight", "pct"), ("pref", "Preferred", "text")])
    for (name, x), w in zip(scored, rel):
        t.add_row(model=_short(name), k=x.fit.k, df=x.fit.dof, ss=x.fit.ss_res, aicc=x.fit.aicc,
                  delta=x.fit.aicc - best, weight=w / sum(rel), pref="Yes" if x.fit.aicc == best else "")
    t.note("The lower AICc is preferred. The Akaike weight is the relative support among the models listed only; "
           "it is not the probability that a model is true, and all of them could be wrong. Differences below "
           "about 2 do not discriminate." + (" All use the weights of the first fit." if g.fit.weights is not None
                                             else ""))
    order = sorted(zip(rel, scored), key=lambda a: -a[0])
    share = order[0][0] / sum(rel)
    clear = order[1][1][1].fit.aicc - best >= 2
    name = _short(order[0][1][0])
    return [f"AICc comparison: “{name}” is preferred (Akaike weight {100 * share:.1f}%)"
            + ("." if clear else f", but “{_short(order[1][1][0])}” fits almost as well, so the data do not "
                                 "discriminate between them.")]


def _short(name: str) -> str:
    return name.split(" (X =")[0].split(" (needs")[0]


def _interpolate(r: Results, ctx: Context, g: globalfit.GlobalFit, xname: str) -> None:
    ys = cf.parse_numbers(ctx.opt("interp_y", ""), "Y values to interpolate")
    xs = cf.parse_numbers(ctx.opt("interp_x", ""), "X values")
    if ys:
        t = r.table("Interpolated X values", [("dataset", "Data set", "text"), ("y", "Y", "num"),
                                              ("x", f"Interpolated {xname}", "num"), ("note", "Note", "text")])
        for d in g.sets:
            v = g.views[d.name]
            for y in ys:
                x = v.solve_x(y)
                note = ("The curve does not reach this Y value" if x != x else
                        "Extrapolated beyond the X range of the data" if not v.x.min() <= x <= v.x.max() else "")
                t.add_row(dataset=d.name, y=y, x=x, note=note)
        t.note("X where the fitted curve equals Y (searched within and slightly beyond the range of the data).")
    if xs:
        t = r.table("Predicted Y values", [("dataset", "Data set", "text"), ("x", xname, "num"),
                                           ("y", "Predicted Y", "num"), ("lo", "95% CI lower", "num"),
                                           ("hi", "95% CI upper", "num")])
        for d in g.sets:
            v = g.views[d.name]
            with np.errstate(all="ignore"):
                yp = v.predict(xs)
                lo, hi = v.band(xs)
            for x, y, a, b in zip(xs, yp, lo, hi):
                t.add_row(dataset=d.name, x=x, y=y, lo=a, hi=b)
        t.note("95% confidence interval of the curve (delta method), not a prediction interval for new points.")


def _summary(g: globalfit.GlobalFit, ci_method: str) -> str:
    ci = g.ci(ci_method)

    def text(label, name):
        lo, hi = (format(v, ".4g") if v == v else "undetermined" for v in ci[name])
        return f"{label} = {g.fit.params[name]:.4g} (95% CI {lo} to {hi})"

    parts = [text(p, g.fit.model.params[g.index[0][g.free.index(p)]]) for p in g.shared[:4]]
    own = [p for p in g.free if p not in g.shared]
    key = next((p for p in ("Ki", "EC50", "LogEC50", "IC50", "koff", "kon", "Km", "Kd") if p in own),
               own[0] if own else None)
    if key:
        i = g.free.index(key)
        parts += [f"{d.name}: {text(key, g.fit.model.params[idx[i]])}" for d, idx in list(zip(g.sets, g.index))[:6]]
    return (f"Global fit of “{_short(g.model.name)}” to {len(g.sets)} data set(s), {g.fit.n} points: "
            + "; ".join(parts) + f"; R² = {g.fit.r2:.4f}.")


def _plots(r: Results, ctx: Context, g: globalfit.GlobalFit, xname: str, weighting: str) -> None:
    model = g.model
    log_x = cf._use_log_x(ctx.opt("x_axis", "auto"), model, [d.x for d in g.sets])
    many = len(g.sets) > 1
    yname = ctx.options["y"][0] if len(ctx.options["y"]) == 1 else "Y"
    legend = many and len(g.sets) <= 15
    if ctx.opt("show_plot", True):
        fig, ax = new_figure(6, 4)
        for i, d in enumerate(g.sets):
            v, c = g.views[d.name], COLORS[i % len(COLORS)]
            m = d.x > 0 if log_x else np.ones(len(d.x), bool)
            ax.scatter(d.x[m], d.y[m], s=18, color=c, alpha=0.8, label=d.name if legend else None, zorder=3)
            lo = float(d.x[d.x > 0].min()) if log_x and np.any(d.x > 0) else float(d.x.min())
            grid = cf._grid(lo, float(d.x.max()), log_x)
            with np.errstate(all="ignore"):
                ax.plot(grid, v.predict(grid), color=c, lw=1.6, zorder=2)
                if ctx.opt("show_band", False):
                    blo, bhi = v.band(grid)
                    if np.all(np.isfinite(blo)):
                        ax.fill_between(grid, blo, bhi, color=c, alpha=0.15, lw=0)
        if log_x:
            ax.set_xscale("log")
        ax.set_xlabel(xname)
        ax.set_ylabel(yname)
        ax.set_title("Global fit")
        if legend:
            ax.legend()
        r.plot("Data and fitted curves", fig)
    if ctx.opt("show_residuals", True):
        fig, ax = new_figure(6, 3.2)
        for i, d in enumerate(g.sets):
            v = g.views[d.name]
            ax.scatter(v.x, cf._weighted_residuals(v), s=18, color=COLORS[i % len(COLORS)], alpha=0.8,
                       label=d.name if legend else None)
        ax.axhline(0, color="#555555", lw=0.8, ls="--")
        if log_x:
            ax.set_xscale("log")
        ax.set_xlabel(xname)
        ax.set_ylabel("Weighted residual" if weighting != "none" else "Residual")
        if legend:
            ax.legend()
        r.plot("Residuals", fig)
