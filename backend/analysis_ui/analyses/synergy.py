"""Drug-combination synergy (the models are in ``core/synergy.py``)."""
from __future__ import annotations

import math

import numpy as np
from scipy import stats

from ..core import AnalysisError, Context, Results, analysis, new_figure
from ..core import options as opt
from ..core import synergy as S

LONG = {"layout": "long"}
MATRIX = {"layout": "matrix"}


def data_options(section="Data") -> list[dict]:
    """The options that say where the dose matrix is (also used by the graphs)."""
    return [
        opt.choice("layout", "Data layout", [("long", "One row per well: dose A, dose B, response"),
                                             ("matrix", "Matrix: dose A in rows, one column per dose of B")],
                   "long", section=section),
        opt.variable("dose_a", "Dose of drug A", opt.CONTINUOUS, visible=LONG, section=section),
        opt.variable("dose_b", "Dose of drug B", opt.CONTINUOUS, visible=LONG, section=section),
        opt.variable("response", "Response", opt.CONTINUOUS, visible=LONG, section=section),
        opt.variable("row_dose", "Dose of drug A (row labels)", opt.CONTINUOUS, visible=MATRIX, section=section),
        opt.variables("columns", "Response columns (header = dose of drug B)", opt.CONTINUOUS, visible=MATRIX,
                      section=section),
        opt.choice("response_type", "The response is", [("inhibition", "% inhibition (0 = untreated)"),
                                                        ("viability", "% viability (100 = untreated)")],
                   "inhibition", section=section),
        opt.variable("replicate", "Replicate (optional)", opt.ANY, required=False, visible=LONG, section=section),
    ]


def matrix_from(ctx: Context, rows=None) -> tuple[S.Matrix, str, str]:
    """(dose matrix, name of drug A, name of drug B) from the options; ``rows`` is a boolean mask."""
    df = ctx.df
    mask = np.ones(len(df), dtype=bool) if rows is None else np.asarray(rows, dtype=bool)
    kind = ctx.opt("response_type", "inhibition")
    if ctx.opt("layout", "long") == "matrix":
        row_name = ctx.var("row_dose")
        cols = ctx.vars("columns", min=2)
        doses = []
        for c in cols:
            d = S.parse_dose_header(c)
            if d is None:
                raise AnalysisError(f"The column “{c}” has no dose in its header. In a matrix layout every response "
                                    "column is headed by the dose of drug B, such as 0, 0.1 or 1 µM.")
            doses.append(d)
        base = ctx.numeric(row_name).to_numpy()[mask]
        a = np.concatenate([base] * len(cols))
        b = np.concatenate([np.full(len(base), d) for d in doses])
        y = np.concatenate([ctx.numeric(c).to_numpy()[mask] for c in cols])
        # repeated rows (or repeated dose-B headers) of one dose pair are replicates, numbered in order of appearance
        seen: dict = {}
        rep = []
        for x, z, v in zip(a, b, y):
            if not (np.isfinite(x) and np.isfinite(v)):
                rep.append(None)
                continue
            seen[(x, z)] = seen.get((x, z), 0) + 1
            rep.append(str(seen[(x, z)]))
        replicated = max(seen.values(), default=1) > 1
        return (S.build_matrix(a, b, y, rep if replicated else None, kind), str(row_name), "Drug B")
    names = [ctx.var("dose_a"), ctx.var("dose_b"), ctx.var("response")]
    if len(set(names)) < 3:
        raise AnalysisError("Choose three different columns for dose A, dose B and the response.")
    rep = ctx.var("replicate", required=False)
    values = [ctx.numeric(n).to_numpy()[mask] for n in names]
    reps = ctx.column(rep).astype(object).to_numpy()[mask] if rep else None
    return S.build_matrix(values[0], values[1], values[2], reps, kind), str(names[0]), str(names[1])


def _verdict(score: float, lo=None, hi=None) -> str:
    if not math.isfinite(score):
        return "not available"
    word = "synergy" if score > 10 else "antagonism" if score < -10 else "close to additivity"
    if lo is not None and lo <= 0 <= hi:
        word += ", but the interval includes 0"
    return word


def _pair(at) -> str:
    return f"{at[0]:.3g} + {at[1]:.3g}"


def _heatmaps(res: S.Synergy, names: tuple[str, str]):
    shown = [m for m in S.MODELS if m in res.models]
    ncol = 2 if len(shown) > 1 else 1
    nrow = (len(shown) + ncol - 1) // ncol
    m = res.matrix
    fig, axes = new_figure(3.6 * ncol + 0.6, 2.9 * nrow, nrow, ncol, squeeze=False)
    top = max([float(np.nanmax(np.abs(res.models[k].excess))) for k in shown
               if np.isfinite(res.models[k].excess).any()] + [10.0])
    image = None
    for ax, key in zip(axes.flat, shown):
        x = res.models[key].excess[1:, 1:]
        image = ax.imshow(x, origin="lower", cmap="RdBu_r", vmin=-top, vmax=top, aspect="auto")
        ax.set_xticks(range(len(m.b) - 1), [f"{v:g}" for v in m.b[1:]], rotation=45 if len(m.b) > 6 else 0)
        ax.set_yticks(range(len(m.a) - 1), [f"{v:g}" for v in m.a[1:]])
        ax.set_title(S.MODEL_SHORT[key])
        ax.set_xlabel(names[1])
        ax.set_ylabel(names[0])
        if x.size <= 80:
            for (i, j), v in np.ndenumerate(x):
                if np.isfinite(v):
                    ax.text(j, i, f"{v:.0f}", ha="center", va="center", fontsize=7,
                            color="white" if abs(v) > 0.6 * top else "#111111")
    for ax in list(axes.flat)[len(shown):]:
        ax.set_axis_off()
    if image is not None:
        fig.colorbar(image, ax=axes, shrink=0.7, label="Excess (percentage points)")
    return fig


def _analyze_block(ctx: Context, r: Results, rows, label: str | None, summary_rows: list) -> None:
    matrix, na, nb = matrix_from(ctx, rows)
    reference = ctx.opt("single_agent", "observed")
    zip_eff = ctx.opt("zip_efficacy", "fitted")
    res = S.synergy(matrix, reference=reference, zip_efficacy=zip_eff)
    if not res.models:
        raise AnalysisError("No model could be computed from this matrix.")
    a, b = matrix.a, matrix.b
    nrep = len(matrix.reps)
    prefix = f"{label}: " if label else ""
    for w in res.warnings:
        r.warn(prefix + w)

    cols = [("model", "Model", "text"), ("score", "Mean excess (points)")]
    if nrep > 1:
        cols += [("sem", "SEM"), ("lo", "95% CI low"), ("hi", "95% CI high")]
    cols += [("call", "Reading", "text"), ("max", "Largest excess"), ("max_at", f"at {na} + {nb}", "text"),
             ("min", "Smallest excess"), ("min_at", f"at {na} + {nb}", "text")]
    t = r.table(prefix + "Synergy scores", cols)
    lines = []
    for key in S.MODELS:
        if key not in res.models:
            continue
        sc = res.score(key)
        row = {"model": S.MODEL_NAMES[key], "score": sc["score"]}
        lo = hi = None
        if nrep > 1:
            v = np.asarray(res.replicate_scores[key], dtype=float)
            sem = float(v.std(ddof=1) / math.sqrt(len(v)))
            half = float(stats.t.ppf(0.975, len(v) - 1) * sem)
            lo, hi = sc["score"] - half, sc["score"] + half
            row.update(sem=sem, lo=lo, hi=hi)
        row["call"] = _verdict(sc["score"], lo, hi)
        if "max" in sc:
            row.update(max=sc["max"], max_at=_pair(sc["max_at"]), min=sc["min"], min_at=_pair(sc["min_at"]))
        t.add_row(row)
        lines.append(f"{S.MODEL_SHORT[key]} {sc['score']:+.1f}")
        summary_rows.append({"block": label, "model": S.MODEL_SHORT[key], "score": sc["score"], "lo": lo, "hi": hi,
                             "call": row["call"]})
    t.note("Excess = observed − expected % inhibition, averaged over the wells that contain both drugs. "
           "Positive values mean more effect than the model expects. Reading: above +10 points synergy, below −10 "
           "antagonism, a common rule of thumb rather than a test.")
    if nrep > 1:
        t.note(f"Each of the {nrep} replicate matrices was analysed on its own; SEM and interval are across the "
               "replicate scores.")
    else:
        t.note("One response per dose combination (or no replicate column): no interval can be given. Repeat the "
               "matrix to learn how reproducible the score is.")
    r.summary(f"{prefix}Mean excess over the expectation (percentage points of inhibition): {', '.join(lines)}. "
              "The models define “no interaction” differently; a combination worth following up is one that stands "
              "out under more than one of them, at doses that matter.")

    shown = [k for k in S.MODELS if k in res.models]
    combos = [(i, j) for i in range(1, len(a)) for j in range(1, len(b))]
    t = r.table(prefix + "Observed, expected and excess by dose combination",
                [("a", na), ("b", nb), ("n", "Wells", "int"), ("obs", "Observed % inhibition")]
                + [c for k in shown for c in ((f"e_{k}", f"{S.MODEL_SHORT[k]} expected"),
                                              (f"x_{k}", f"{S.MODEL_SHORT[k]} excess"))])
    mean = matrix.mean
    for i, j in combos:
        row = {"a": float(a[i]), "b": float(b[j]), "n": int(matrix.n[i, j]), "obs": float(mean[i, j])}
        for k in shown:
            row[f"e_{k}"] = float(res.models[k].expected[i, j])
            row[f"x_{k}"] = float(res.models[k].excess[i, j])
        t.add_row(row)
    if "zip" in shown:
        t.note("ZIP excess (δ) compares the fitted combination curves, not the raw observation, with the expected "
               "value.")

    ca, cb = res.curves
    if ca is not None or cb is not None:
        t = r.table(prefix + "Each drug alone", [("drug", "Drug", "text"), ("ec50", "EC50"), ("h", "Hill slope"),
                                                 ("emax", "Maximal effect (%)"), ("r2", "R²")])
        for name, c in ((na, ca), (nb, cb)):
            if c is not None:
                t.add_row(drug=name, ec50=c.ec50, h=c.h, emax=c.emax, r2=c.r2)
        t.note("Log-logistic curve through 0 % at dose 0, fitted to the mean response at each dose.")

    if ctx.opt("combination_index", True):
        ci = S.combination_index(a, b, mean)
        if ci is None:
            r.warn(prefix + "The combination index needs, for each drug alone, at least two doses with an effect "
                   "between 0 and 100 % that rises with dose; it was not computed.")
        else:
            for w in ci.warnings:
                r.warn(prefix + w)
            t = r.table(prefix + "Median-effect fits (for the combination index)",
                        [("drug", "Drug", "text"), ("dm", "Dm (median-effect dose)"), ("m", "Slope m"),
                         ("r", "r"), ("n", "Doses", "int")])
            for name, f in ((na, ci.a), (nb, ci.b)):
                t.add_row(drug=name, dm=f.dm, m=f.m, r=f.r, n=f.n)
            t = r.table(prefix + "Combination index",
                        [("a", na), ("b", nb), ("fa", "Fraction affected"), ("ci", "CI"),
                         ("dri_a", f"Dose reduction, {na}"), ("dri_b", f"Dose reduction, {nb}"),
                         ("call", "Reading", "text")])
            for p in ci.points:
                call = None
                if p["ci"] is not None:
                    call = "synergy" if p["ci"] < 0.9 else "antagonism" if p["ci"] > 1.1 else "nearly additive"
                t.add_row(a=p["a"], b=p["b"], fa=p["fa"], **{k: None if p[k] is None else float(p[k])
                                                          for k in ("ci", "dri_a", "dri_b")}, call=call)
            t.note("Chou–Talalay, mutually exclusive form: CI = a/Dx(A) + b/Dx(B), where Dx is the dose of one drug "
                   "alone with the same effect. Below 0.9 is read as synergy, above 1.1 as antagonism. Wells with "
                   "0 % or 100 % effect have no index.")
            if ci.ratios:
                t = r.table(prefix + "Combination index at fixed effect levels (constant-ratio series)",
                            [("ratio", f"Ratio {na} : {nb}"), ("n", "Points", "int"), ("r", "r"),
                             ("ci50", "CI at ED50"), ("ci75", "CI at ED75"), ("ci90", "CI at ED90")])
                for q in ci.ratios:
                    t.add_row(ratio=q["ratio"], n=q["n"], r=q["r"], ci50=q["ci"][0.5], ci75=q["ci"][0.75],
                              ci90=q["ci"][0.9])
                t.note("A median-effect line is fitted to each set of wells with the same dose ratio (a diagonal "
                       "of the matrix) with at least three points.")
    r.plot(prefix + "Excess by dose combination", _heatmaps(res, (na, nb)))


@analysis(
    id="drug_synergy",
    name="Drug-combination synergy",
    category="Drug discovery",
    description="Bliss, HSA, Loewe and ZIP synergy, and the combination index, from a dose matrix.",
    keywords="synergy antagonism combination matrix checkerboard bliss loewe hsa zip chou talalay index isobole",
    options=[
        *data_options(),
        opt.variable("block", "Separate matrices by (optional)", opt.ANY, required=False, section="Data"),
        opt.choice("single_agent", "Single-agent effects for HSA and Bliss",
                   [("observed", "Observed means"), ("fitted", "Fitted curves")], "observed", section="Models"),
        opt.choice("zip_efficacy", "ZIP curves reach",
                   [("fitted", "A fitted maximum"), ("full", "100 % (the original simplification)")], "fitted",
                   section="Models"),
        opt.boolean("combination_index", "Combination index (Chou–Talalay)", True, section="Models"),
    ],
)
def drug_synergy(ctx: Context) -> Results:
    r = Results()
    block = ctx.var("block", required=False)
    summary_rows: list = []
    if block:
        f = ctx.factor(block)
        levels = [str(v) for v in f.cat.categories]
        if len(levels) > 12:
            raise AnalysisError(f"“{block}” has {len(levels)} different values (at most 12 matrices at a time).")
        for level in levels:
            r.heading(f"{block}: {level}")
            try:
                _analyze_block(ctx, r, (f.astype(str) == level).to_numpy(), level, summary_rows)
            except AnalysisError as exc:
                r.warn(f"{level}: {exc}")
        if not summary_rows:
            raise AnalysisError("None of the matrices could be analysed. " + " ".join(
                e["content"] for e in r.elements if e.get("kind") == "warning")[:500])
    else:
        _analyze_block(ctx, r, None, None, summary_rows)
        if ctx.opt("layout", "long") == "long":
            common = {"layout": "long", "dose_a": ctx.var("dose_a"), "dose_b": ctx.var("dose_b"),
                      "response": ctx.var("response"), "replicate": ctx.var("replicate", required=False)}
        else:
            common = {"layout": "matrix", "row_dose": ctx.var("row_dose"), "columns": ctx.vars("columns", min=2)}
        common.update(response_type=ctx.opt("response_type", "inhibition"),
                      single_agent=ctx.opt("single_agent", "observed"),
                      zip_efficacy=ctx.opt("zip_efficacy", "fitted"))
        common = {k: v for k, v in common.items() if v not in (None, "")}
        r.graph("Heat map of the ZIP synergy", "synergy_map", {**common, "value": "zip"})
        r.graph("Heat map of the response", "synergy_map", {**common, "value": "response"})
        r.graph("Synergy surface", "synergy_surface", {**common, "value": "bliss"})
    return r
