"""Pharmacokinetics: non-compartmental analysis of concentration–time data
(the calculations are in ``core/nca.py``)."""
from __future__ import annotations

import math
import re

import numpy as np
import pandas as pd

from ..core import COLORS, AnalysisError, Context, Results, analysis, new_figure
from ..core import nca as N
from ..core import options as opt

LONG = {"layout": "long"}
WIDE = {"layout": "wide"}
CONC_UNITS = {"ng/mL": 1e-3, "µg/mL": 1.0, "mg/L": 1.0, "µg/L": 1e-3, "pg/mL": 1e-6, "nM": None, "µM": None}
DOSE_UNITS = {"mg": 1.0, "µg": 1e-3, "ng": 1e-6, "g": 1e3, "mg/kg": 1.0, "µg/kg": 1e-3}
TIME_UNITS = {"h": "h", "min": "min", "day": "day"}
MAX_SUBJECTS = 500
_BLQ = re.compile(r"^(b\.?l\.?[qd]\.?|b\.?q\.?l\.?|<.*|n\.?d\.?|not detected|below.*)$", re.I)


def read_concentrations(series: pd.Series, lloq: float | None) -> tuple[np.ndarray, np.ndarray]:
    """(values, below-limit mask) from a column that may hold "BLQ" or "<0.5"."""
    values = np.full(len(series), np.nan)
    below = np.zeros(len(series), dtype=bool)
    bad = []
    for i, v in enumerate(series.astype(object)):
        if v is None or (not isinstance(v, str) and pd.isna(v)):
            continue
        if isinstance(v, str):
            s = v.strip()
            if not s:
                continue
            if _BLQ.match(s):
                below[i] = True
                continue
            try:
                v = float(s)
            except ValueError:
                bad.append(s)
                continue
        values[i] = float(v)
        if lloq is not None and values[i] < lloq:
            below[i] = True
            values[i] = np.nan
    if bad:
        raise AnalysisError("Some concentrations are neither numbers nor “BLQ”: "
                            + ", ".join(f"“{s}”" for s in list(dict.fromkeys(bad))[:5]) + ".")
    return values, below


def profiles(ctx: Context) -> tuple[list[dict], bool]:
    """[{subject, group, dose, time, conc, below}] and whether the data were pooled."""
    lloq = ctx.opt("lloq")
    time_name = ctx.var("time")
    time = ctx.numeric(time_name).to_numpy()
    out: list[dict] = []
    pooled = False
    if ctx.opt("layout", "long") == "wide":
        for name in ctx.vars("columns", min=1):
            if name == time_name:
                continue
            conc, below = read_concentrations(ctx.column(name), lloq)
            out.append({"subject": name, "group": "", "dose": None, "time": time, "conc": conc, "below": below})
    else:
        conc_name = ctx.var("conc")
        conc, below = read_concentrations(ctx.column(conc_name), lloq)
        labels = {}
        for key in ("subject", "group"):
            name = ctx.var(key, required=False)
            if name:
                labels[key] = np.array([None if pd.isna(v) else
                                        (str(int(v)) if isinstance(v, float) and v.is_integer() else str(v))
                                        for v in ctx.column(name).astype(object)], dtype=object)
        dose_col = ctx.var("dose_column", required=False)
        doses = ctx.numeric(dose_col).to_numpy() if dose_col else None
        frame = pd.DataFrame({"t": time, "c": conc, "b": below,
                              "s": labels.get("subject", ""), "g": labels.get("group", ""),
                              "d": doses if doses is not None else np.nan})
        frame = frame[np.isfinite(frame["t"]) & frame["s"].notna() & frame["g"].notna()]
        if "subject" not in labels and frame.duplicated(["g", "t"]).any():
            # destructive sampling: one profile per group from the mean concentration at each time
            pooled = True
            frame = frame.assign(v=frame["c"].where(~frame["b"], 0.0))
            frame = (frame.groupby(["g", "s", "t"], sort=False)
                     .agg(c=("v", "mean"), b=("b", "all"), d=("d", "mean")).reset_index())
        for (s, g), sub in frame.groupby(["s", "g"], sort=False):
            dose = sub["d"].dropna().unique()
            if len(dose) > 1:
                raise AnalysisError(f"Subject “{s or g}” has several different doses in the dose column. NCA here "
                                    "is for a single dose per subject.")
            out.append({"subject": s or g or "Mean profile", "group": g,
                        "dose": float(dose[0]) if len(dose) else None,
                        "time": sub["t"].to_numpy(), "conc": sub["c"].to_numpy(), "below": sub["b"].to_numpy()})
    if not out:
        raise AnalysisError("There are no concentration–time data.")
    if len(out) > MAX_SUBJECTS:
        raise AnalysisError(f"At most {MAX_SUBJECTS} subjects can be analysed at once.")
    return out, pooled


def _units(ctx: Context) -> dict:
    conc = ctx.opt("conc_unit", "ng/mL")
    dose = ctx.opt("dose_unit", "mg")
    time = ctx.opt("time_unit", "h")
    factor = CONC_UNITS.get(conc)
    if factor is None:
        mw = ctx.opt("mol_weight")
        factor = None if not mw else float(mw) * (1e-6 if conc == "nM" else 1e-3)
    per_kg = "/kg" if dose.endswith("/kg") else ""
    return {"conc": conc, "time": time, "dose": dose, "auc": f"{time}·{conc}", "mg_per_l": factor,
            "dose_mg": DOSE_UNITS[dose], "cl": f"L/{time}{per_kg}", "v": f"L{per_kg}"}


def _plot(results: list[dict], units: dict):
    n = len(results)
    if n <= 12:
        ncol = 1 if n == 1 else 2 if n <= 4 else 3
        nrow = math.ceil(n / ncol)
        fig, axes = new_figure(max(5.0, 2.7 * ncol), 2.2 * nrow + 0.4, nrow, ncol, squeeze=False,
                               sharex=True, sharey=True)
        cells = list(axes.flat)
    else:
        fig, ax = new_figure(6, 4)
        cells = [ax] * n
    for i, (ax, res) in enumerate(zip(cells, results)):
        t, c = np.asarray(res["curve_t"]), np.asarray(res["curve_c"])
        color = COLORS[0] if n <= 12 else COLORS[i % len(COLORS)]
        pos = c > 0
        ax.plot(t[pos], c[pos], "o-", ms=3.5, lw=1.1, color=color)
        fit = res.get("fit")
        if fit:
            x = np.array([fit["start"], fit["end"]])
            ax.plot(x, np.exp(fit["intercept"] - fit["lz"] * x), color="#111111" if n <= 12 else color,
                    lw=1.3, ls="--")
            used = np.isin(t, fit["times"]) & pos
            ax.plot(t[used], c[used], "o", ms=4.5, mfc="white", mec=color)
        ax.set_yscale("log")
        if n <= 12 and n > 1:
            ax.set_title(res["subject"], fontsize=9)
    if n <= 12:
        for ax in list(axes.flat)[n:]:
            ax.set_axis_off()
        fig.supxlabel(f"Time ({units['time']})", fontsize=10)
        fig.supylabel(f"Concentration ({units['conc']}), log scale", fontsize=10)
    else:
        cells[0].set_xlabel(f"Time ({units['time']})")
        cells[0].set_ylabel(f"Concentration ({units['conc']}), log scale")
    return fig


@analysis(
    id="pk_nca",
    name="Pharmacokinetics (non-compartmental)",
    category="Drug discovery",
    description="Cmax, Tmax, AUC, half-life, clearance, volume and MRT for every subject, with group summaries.",
    keywords="pk pharmacokinetics nca auc cmax tmax half-life clearance volume of distribution mrt bioavailability "
             "exposure non-compartmental",
    options=[
        opt.choice("layout", "Data layout", [("long", "One row per sample: subject, time, concentration"),
                                             ("wide", "One time column and one column per subject")],
                   "long", section="Data"),
        opt.variable("time", "Time after dose", opt.CONTINUOUS, section="Data"),
        opt.variable("conc", "Concentration", opt.ANY, visible=LONG, section="Data"),
        opt.variable("subject", "Subject (optional)", opt.ANY, required=False, visible=LONG, section="Data"),
        opt.variable("group", "Group (optional)", opt.ANY, required=False, visible=LONG, section="Data"),
        opt.variables("columns", "Concentration columns, one per subject", opt.ANY, visible=WIDE, section="Data"),
        opt.choice("route", "Route", [("extravascular", "Oral or other extravascular"), ("iv_bolus", "IV bolus"),
                                      ("iv_infusion", "IV infusion")], "extravascular", section="Dose"),
        opt.number("dose", "Dose (for every subject)", None, min=0, section="Dose"),
        opt.variable("dose_column", "…or a dose column", opt.CONTINUOUS, required=False, visible=LONG,
                     section="Dose"),
        opt.number("tinf", "Infusion time", None, min=0, visible={"route": "iv_infusion"}, section="Dose"),
        opt.choice("auc_method", "AUC method", [("linlog", "Linear up, log down"), ("linear", "Linear trapezoids")],
                   "linlog", section="Method"),
        opt.choice("lz_method", "Terminal points", [("best", "Chosen by adjusted R²"),
                                                    ("window", "A time window you give")], "best",
                   section="Method"),
        opt.number("lz_from", "Terminal phase from time", None, visible={"lz_method": "window"}, section="Method"),
        opt.number("lz_to", "Terminal phase to time", None, visible={"lz_method": "window"}, section="Method"),
        opt.number("lloq", "Lower limit of quantification (optional)", None, min=0, section="Method"),
        opt.choice("blq", "Below-limit samples after the first measurable one",
                   [("exclude", "Leave out"), ("zero", "Count as 0")], "exclude", section="Method"),
        opt.choice("conc_unit", "Concentration unit", list(CONC_UNITS), "ng/mL", section="Units"),
        opt.choice("dose_unit", "Dose unit", list(DOSE_UNITS), "mg", section="Units"),
        opt.choice("time_unit", "Time unit", list(TIME_UNITS), "h", section="Units"),
        opt.number("mol_weight", "Molecular weight (g/mol), for molar units", None, min=0, section="Units"),
    ],
)
def pk_nca(ctx: Context) -> Results:
    r = Results()
    subjects, pooled = profiles(ctx)
    units = _units(ctx)
    route = ctx.opt("route", "extravascular")
    method = ctx.opt("auc_method", "linlog")
    manual = None
    if ctx.opt("lz_method", "best") == "window":
        manual = (ctx.opt("lz_from"), ctx.opt("lz_to"))
    dose_all = ctx.opt("dose")
    results, failed = [], []
    blq_total = excluded_total = 0
    no_volume = False
    for p in subjects:
        try:
            t, c, info = N.prepare_profile(p["time"], p["conc"], p["below"], after=ctx.opt("blq", "exclude"))
            blq_total += info["blq"]
            excluded_total += info["excluded"]
            dose = p["dose"] if p["dose"] is not None else (float(dose_all) if dose_all else None)
            scaled = None
            if dose is not None and dose > 0:
                if units["mg_per_l"] is None:
                    no_volume = True
                else:
                    # dose expressed in (concentration unit) × litres, so that dose / AUC is a clearance in L
                    scaled = dose * units["dose_mg"] / units["mg_per_l"]
            res = N.nca(t, c, route=route, method=method, dose=scaled, tinf=ctx.opt("tinf"), manual=manual)
        except AnalysisError as exc:
            failed.append(f"{p['subject']}: {exc}")
            continue
        res.update(subject=p["subject"], group=p["group"], dose=dose)
        results.append(res)
    if not results:
        raise AnalysisError("No profile could be analysed. " + " ".join(failed[:3]))
    for f in failed:
        r.warn(f)
    if pooled:
        r.warn("No subject column was chosen and several samples share a time, so the parameters are those of the "
               "mean concentration at each time (naive pooled data, as with one sample per animal). They carry no "
               "measure of variability between subjects.")
    if no_volume:
        r.warn("Molar concentrations need the molecular weight to give clearance and volume.")
    if blq_total:
        r.warn(f"{blq_total} sample(s) below the limit of quantification: before the first measurable sample they "
               "count as 0; " + (f"{excluded_total} later one(s) were left out." if excluded_total else
                                 "later ones count as 0." if ctx.opt("blq") == "zero" else "none came later."))
    groups = list(dict.fromkeys(x["group"] for x in results))
    has_group = any(groups)
    has_dose = any(x["cl"] is not None for x in results)
    iv = route != "extravascular"
    f = "" if iv else "/F"
    au, tu, cu = units["auc"], units["time"], units["conc"]

    def median_of(key, rows=results):
        v = [x[key] for x in rows if x[key] is not None]
        return float(np.median(v)) if v else None
    bits = [f"median Cmax {median_of('cmax'):.4g} {cu}", f"median Tmax {median_of('tmax'):.3g} {tu}"]
    if median_of("auc_inf") is not None:
        bits.append(f"median AUC(0–∞) {median_of('auc_inf'):.4g} {au}")
        bits.append(f"median half-life {median_of('half_life'):.3g} {tu}")
    r.summary(f"Non-compartmental analysis of {len(results)} profile(s): " + ", ".join(bits) + ".")

    head = [("subject", "Subject", "text")] + ([("group", "Group", "text")] if has_group else [])
    cols = head + [("n", "Samples", "int"), ("cmax", f"Cmax ({cu})"), ("tmax", f"Tmax ({tu})"),
                   ("tlast", f"Tlast ({tu})"), ("clast", f"Clast ({cu})"), ("auc_last", f"AUC 0–Tlast ({au})"),
                   ("auc_inf", f"AUC 0–∞ ({au})"), ("auc_inf_pred", "AUC 0–∞ predicted"),
                   ("pct_extrap", "Extrapolated (%)")]
    if route == "iv_bolus":
        cols.insert(len(head) + 1, ("c0", f"C0 ({cu})"))
    t = r.table("Exposure", cols)
    for x in results:
        t.add_row({k[0]: x.get(k[0]) for k in cols})
    t.note(("Linear up / log down trapezoids" if method == "linlog" else "Linear trapezoids")
           + (" from time 0; C0 is back-extrapolated from the first two samples." if route == "iv_bolus" else
              " from time 0, where the concentration is taken as 0 if not sampled."))

    cols = head + [("lz", f"λz (1/{tu})"), ("half_life", f"t½ ({tu})"), ("adj_r2", "Adjusted R²"),
                   ("lz_n", "Points", "int"), ("lz_start", f"From ({tu})"), ("lz_end", f"To ({tu})"),
                   ("mrt", f"MRT ({tu})")]
    if has_dose:
        cols += [("cl", f"CL{f} ({units['cl']})"), ("vz", f"Vz{f} ({units['v']})")]
        if iv:
            cols.append(("vss", f"Vss ({units['v']})"))
    t = r.table("Elimination and disposition", cols)
    for x in results:
        t.add_row({k[0]: x.get(k[0]) for k in cols})
    t.note("λz is the slope of ln concentration against time over the points shown; t½ = ln 2 / λz. MRT = "
           "AUMC / AUC" + (" − half the infusion time." if route == "iv_infusion" else "."))
    if not iv and has_dose:
        t.note("After an extravascular dose the bioavailability F is unknown, so CL/F and Vz/F are reported; MRT "
               "includes the time spent being absorbed.")
    if not has_dose:
        t.note("Enter a dose to obtain clearance and volume of distribution.")

    params = [("cmax", f"Cmax ({cu})"), ("tmax", f"Tmax ({tu})"), ("auc_last", f"AUC 0–Tlast ({au})"),
              ("auc_inf", f"AUC 0–∞ ({au})"), ("half_life", f"t½ ({tu})"), ("mrt", f"MRT ({tu})")]
    if has_dose:
        params += [("cl", f"CL{f} ({units['cl']})"), ("vz", f"Vz{f} ({units['v']})")]
        if iv:
            params.append(("vss", f"Vss ({units['v']})"))
    if len(results) > 1:
        cols = [("param", "Parameter", "text")] + ([("group", "Group", "text")] if has_group else []) + [
            ("n", "n", "int"), ("mean", "Mean"), ("sd", "SD"), ("cv", "CV %"), ("gmean", "Geometric mean"),
            ("gcv", "Geometric CV %"), ("median", "Median"), ("min", "Min"), ("max", "Max")]
        t = r.table("Summary" + (" by group" if has_group else ""), cols)
        for key, label in params:
            for g in groups:
                st = N.summary_stats([x[key] for x in results if x["group"] == g])
                if not st["n"]:
                    continue
                if key == "tmax":          # a sampling time: only median and range are meaningful
                    st.update(mean=None, sd=None, cv=None, gmean=None, gcv=None)
                t.add_row(param=label, group=g, **st)
        t.note("Geometric mean and geometric CV (100·√(exp(SD² of ln x) − 1)) suit Cmax, AUC, clearance and "
               "volume, which are roughly log-normal. Tmax is summarised by its median and range.")

    notes = [f"{x['subject']}: {n}" for x in results for n in x["notes"]]
    if notes:
        r.text("\n".join(notes[:40]) + (f"\n… and {len(notes) - 40} more." if len(notes) > 40 else ""),
               title="Check these profiles", kind="warning")
    r.plot("Profiles on a log scale, with the terminal fit", _plot(results, units))

    if ctx.opt("layout", "long") == "wide":
        common = {"x": ctx.var("time"), "y": ctx.vars("columns", min=1)}
    else:
        conc = ctx.column(ctx.var("conc"))
        common = None
        if not isinstance(conc.dtype, pd.CategoricalDtype):
            common = {"x": ctx.var("time"), "y": [ctx.var("conc")]}
            who = ctx.var("subject", required=False) or ctx.var("group", required=False)
            if who:
                common["group"] = who
    if common:
        common["x_label"] = f"Time ({tu})"
        common["y_label"] = f"Concentration ({cu})"
        r.graph("Concentration–time graph (semi-log)", "xy_line", {**common, "y_scale": "log10"})
        r.graph("Concentration–time graph (linear)", "xy_line", common)
    return r
