"""Analyses that close gaps against current biology papers:

* ``equivalence_test`` – TOST equivalence and non-inferiority tests (Schuirmann 1987; Lakens 2017)
* ``circular_stats``   – circular statistics for angles and times of day: mean direction, resultant
                         length, Rayleigh, V and Watson–Williams tests (Zar 2010; Berens 2009)
* ``bayes_ttest``      – JZS (default) Bayes factor for t tests (Rouder et al. 2009)

Convention, as elsewhere in the app: differences are *second group − first group*.
"""
from __future__ import annotations

import math
import warnings

import numpy as np
from scipy import integrate, optimize, special, stats

from ..core import analysis, opt, Context, Results, AnalysisError, new_figure, COLORS, p_text
from .descriptive import fnum, layout_options
from .two_groups import descriptives_table, pairs, two_groups

DARK = "#222222"
GREY = "#8A8F98"


def _is_constant(x: np.ndarray) -> bool:
    return len(x) < 2 or float(np.ptp(x)) == 0.0


# ============================================================================
# Equivalence / non-inferiority (TOST)
# ============================================================================

def tost(diff: float, se: float, df: float, low: float, high: float, alpha: float = 0.05) -> dict:
    """Two one-sided t tests of ``diff`` against the bounds ``low`` < ``high``.

    ``p_low``  tests H0: true difference ≤ low  (small P → the difference is above the lower bound)
    ``p_high`` tests H0: true difference ≥ high (small P → the difference is below the upper bound)
    The TOST P value is the larger of the two; the (1 − 2α) confidence interval lies inside
    (low, high) exactly when it is below α. An infinite bound gives P = 0 for that side.
    """
    t_low = (diff - low) / se if math.isfinite(low) else math.inf
    t_high = (diff - high) / se if math.isfinite(high) else -math.inf
    p_low = float(stats.t.sf(t_low, df)) if math.isfinite(t_low) else 0.0
    p_high = float(stats.t.cdf(t_high, df)) if math.isfinite(t_high) else 0.0
    t0 = diff / se
    p0 = float(2 * stats.t.sf(abs(t0), df))
    q = float(stats.t.ppf(1 - alpha, df))
    q2 = float(stats.t.ppf(1 - alpha / 2, df))
    return {"t_low": t_low, "t_high": t_high, "p_low": p_low, "p_high": p_high, "p_tost": max(p_low, p_high),
            "t0": t0, "p0": p0, "ci90": (diff - q * se, diff + q * se), "ci95": (diff - q2 * se, diff + q2 * se)}


@analysis(
    id="equivalence_test", name="Equivalence and non-inferiority test (TOST)", category="Compare two groups",
    description="Show that two groups are practically the same (or that one is not worse than the other) "
                "within a margin you set, using two one-sided t tests.",
    keywords="tost equivalence non-inferiority noninferiority bioequivalence two one-sided tests schuirmann "
             "margin smallest effect size of interest sesoi absence of effect no difference similar",
    options=[
        *opt.group_layout(paired=True),
        opt.choice("design", "Design", [("welch", "Two independent groups (Welch, unequal variances)"),
                                        ("student", "Two independent groups (Student, pooled variance)"),
                                        ("paired", "Paired / matched measurements")], default="welch"),
        opt.choice("goal", "Question", [("equivalence", "Equivalence (the difference lies inside both margins)"),
                                        ("noninferiority", "Non-inferiority (the second group is not worse)")],
                   default="equivalence"),
        opt.choice("margin_type", "Margins are given in", [("raw", "The units of the data"),
                                                           ("d", "Standard deviations (Cohen's d)")],
                   default="raw", section="Margins"),
        opt.number("margin", "Margin (largest difference that does not matter)", None, min=0, step=0.1,
                   section="Margins", placeholder="required"),
        opt.number("margin_low", "Lower margin, if different", None, max=0, step=0.1, section="Margins",
                   placeholder="−margin", visible={"goal": "equivalence"}),
        opt.choice("better", "Better values are", [("higher", "Higher"), ("lower", "Lower")], default="higher",
                   section="Margins", visible={"goal": "noninferiority"}),
        opt.alpha(section="Options"),
        opt.boolean("show_descriptives", "Descriptive statistics", True, section="Output"),
        opt.boolean("show_plot", "Plot of the confidence interval against the margins", True, section="Output"),
    ])
def equivalence_test(ctx: Context) -> Results:
    design = ctx.opt("design", "welch")
    goal = ctx.opt("goal", "equivalence")
    alpha = float(ctx.opt("alpha", 0.05))
    margin = ctx.opt("margin")
    if margin is None or not float(margin) > 0:
        raise AnalysisError("Enter the margin: the largest difference between the groups that you would still "
                            "call practically irrelevant. It must be greater than zero and should be chosen "
                            "before looking at the data.")
    margin = float(margin)
    dropped = 0
    if design == "paired":
        na, a, nb, b, dropped = pairs(ctx, min_n=3)
        d = b - a
        if _is_constant(d):
            raise AnalysisError("All pairs have exactly the same difference, so there is no variability to test.")
        n = len(d)
        diff, sd_std = float(d.mean()), float(d.std(ddof=1))
        se, df = sd_std / math.sqrt(n), float(n - 1)
        sd_name = "the SD of the paired differences (dz)"
        method = "paired t tests on the differences"
    else:
        na, a, nb, b = two_groups(ctx, min_n=2)
        n1, n2 = len(a), len(b)
        v1, v2 = float(a.var(ddof=1)), float(b.var(ddof=1))
        if v1 == 0 and v2 == 0:
            raise AnalysisError("Both groups have no variability, so the test cannot be computed.")
        diff = float(b.mean() - a.mean())
        if design == "student":
            sp2 = ((n1 - 1) * v1 + (n2 - 1) * v2) / (n1 + n2 - 2)
            se, df = math.sqrt(sp2 * (1 / n1 + 1 / n2)), float(n1 + n2 - 2)
            sd_std = math.sqrt(sp2)
            sd_name = "the pooled SD"
            method = "Student's t tests (pooled variance)"
        else:
            se = math.sqrt(v1 / n1 + v2 / n2)
            df = (v1 / n1 + v2 / n2) ** 2 / ((v1 / n1) ** 2 / (n1 - 1) + (v2 / n2) ** 2 / (n2 - 1))
            sd_std = math.sqrt((v1 + v2) / 2)
            sd_name = "the root mean square of the two SDs"
            method = "Welch's t tests (unequal variances)"
    standardized = ctx.opt("margin_type", "raw") == "d"
    scale = sd_std if standardized else 1.0
    if goal == "equivalence":
        ml = ctx.opt("margin_low")
        low = (float(ml) if ml is not None and float(ml) < 0 else -margin) * scale
        high = margin * scale
    elif ctx.opt("better", "higher") == "higher":
        low, high = -margin * scale, math.inf
    else:
        low, high = -math.inf, margin * scale
    res = tost(diff, se, df, low, high, alpha)
    lo90, hi90 = res["ci90"]
    lo95, hi95 = res["ci95"]
    cl = f"{(1 - 2 * alpha) * 100:g}%"
    cl2 = f"{(1 - alpha) * 100:g}%"
    within = res["p_tost"] < alpha
    differs = res["p0"] < alpha

    r = Results()
    label = f"{nb} − {na}"
    bounds_txt = (f"{fnum(low)} to {fnum(high)}" if goal == "equivalence"
                  else (f"above {fnum(low)}" if math.isfinite(low) else f"below {fnum(high)}"))
    e = r.table("Difference between the groups",
                [("label", "Difference", "text"), ("diff", "Mean difference", "num"), ("se", "SE", "num"),
                 ("df", "df", "num"), ("lo90", f"{cl} CI lower", "num"), ("hi90", f"{cl} CI upper", "num"),
                 ("lo95", f"{cl2} CI lower", "num"), ("hi95", f"{cl2} CI upper", "num"),
                 ("d", "Standardized difference", "num")])
    e.add_row(label=label, diff=diff, se=se, df=df, lo90=lo90, hi90=hi90, lo95=lo95, hi95=hi95, d=diff / sd_std)
    e.note(f"The {cl} interval (1 − 2α) is the one that decides equivalence: the groups are equivalent at "
           f"α = {alpha:g} exactly when it lies entirely inside the margins. The {cl2} interval belongs to the "
           "ordinary two-sided test of “no difference”.")
    e.note(f"Standardized difference = mean difference ÷ {sd_name}.")
    if dropped:
        e.note(f"{dropped} subject{'s' if dropped != 1 else ''} with a missing value in one condition "
               f"{'were' if dropped != 1 else 'was'} excluded.")

    t = r.table("Equivalence test (two one-sided tests)" if goal == "equivalence" else "Non-inferiority test",
                [("test", "Test", "text"), ("bound", "Margin", "num"), ("t", "t", "num"), ("df", "df", "num"),
                 ("p", "P value", "p"), ("sig", f"P < {alpha:g}?", "text")])
    if math.isfinite(low):
        t.add_row(test="Difference is above the lower margin", bound=low, t=res["t_low"], df=df, p=res["p_low"],
                  sig="Yes" if res["p_low"] < alpha else "No")
    if math.isfinite(high):
        t.add_row(test="Difference is below the upper margin", bound=high, t=res["t_high"], df=df, p=res["p_high"],
                  sig="Yes" if res["p_high"] < alpha else "No")
    if goal == "equivalence":
        t.add_row(test="Equivalence (TOST: the larger of the two P values)", p=res["p_tost"],
                  sig="Yes" if within else "No")
    t.add_row(test="Ordinary test: difference is not zero (two-sided)", bound=0.0, t=res["t0"], df=df, p=res["p0"],
              sig="Yes" if differs else "No")
    t.note(f"Method: {method}; each margin is tested one-sided at α = {alpha:g} (Schuirmann's two one-sided "
           "tests). No multiplicity correction is needed because both one-sided tests must be significant.")
    if standardized:
        t.note(f"Margins of {'−' + fnum(abs(low / scale)) if math.isfinite(low) else '−∞'} and "
               f"{fnum(high / scale) if math.isfinite(high) else '+∞'} SD were converted to the units of the data "
               f"with {sd_name} = {fnum(sd_std)}. Because that SD is itself estimated, margins set in raw units "
               "are preferable when you can justify them.")
    t.note("Assumes independent observations and approximately Gaussian data (or differences, when paired).")

    unit = "" if not standardized else f" (±{fnum(margin)} SD)"
    ci_txt = f"{cl} CI {fnum(lo90)} to {fnum(hi90)}"
    if goal == "equivalence":
        if within and not differs:
            verdict = "equivalent"
            s = (f"The groups are statistically equivalent: the difference {label} = {fnum(diff)} ({ci_txt}) lies "
                 f"entirely inside the margins {bounds_txt}{unit} (TOST {p_text(res['p_tost'])}), and it is not "
                 f"significantly different from zero ({p_text(res['p0'])}).")
        elif within and differs:
            verdict = "both"
            s = (f"The difference {label} = {fnum(diff)} ({ci_txt}) is statistically different from zero "
                 f"({p_text(res['p0'])}) but also lies entirely inside the margins {bounds_txt}{unit} (TOST "
                 f"{p_text(res['p_tost'])}): there is a real difference, and it is too small to matter by your "
                 "own margin.")
        elif differs:
            verdict = "different"
            s = (f"The groups are different, not equivalent: the difference {label} = {fnum(diff)} ({ci_txt}) is "
                 f"significantly different from zero ({p_text(res['p0'])}) and is not confined to the margins "
                 f"{bounds_txt}{unit} (TOST {p_text(res['p_tost'])}).")
        else:
            verdict = "inconclusive"
            s = (f"Inconclusive: the difference {label} = {fnum(diff)} ({ci_txt}) is neither significantly "
                 f"different from zero ({p_text(res['p0'])}) nor shown to lie inside the margins {bounds_txt}{unit} "
                 f"(TOST {p_text(res['p_tost'])}). The data are too imprecise to decide; more data are needed.")
    else:
        worse = (diff < 0) if math.isfinite(low) else (diff > 0)
        bound = low if math.isfinite(low) else high
        if within:
            verdict = "noninferior"
            s = (f"{nb} is non-inferior to {na}: the difference {label} = {fnum(diff)} ({ci_txt}) stays "
                 f"{bounds_txt}{unit}, the non-inferiority margin ({p_text(res['p_tost'])}).")
            if differs:
                s += (f" The difference is also significantly different from zero ({p_text(res['p0'])}), in the "
                      f"{'unfavourable' if worse else 'favourable'} direction.")
        else:
            verdict = "not_shown"
            s = (f"Non-inferiority was not shown: the {cl} confidence interval of {label} ({fnum(lo90)} to "
                 f"{fnum(hi90)}) crosses the margin of {fnum(bound)} ({p_text(res['p_tost'])}).")
            if differs and worse:
                s += f" {nb} is in fact significantly worse ({p_text(res['p0'])})."
    r.summary(s)
    v = r.table("Conclusion", [("verdict", "Verdict", "text"), ("within", "Inside the margins?", "text"),
                               ("differs", "Different from zero?", "text")])
    v.add_row(verdict={"equivalent": "Equivalent", "both": "Different, but within the margins",
                       "different": "Different", "inconclusive": "Inconclusive", "noninferior": "Non-inferior",
                       "not_shown": "Non-inferiority not shown"}[verdict],
              within="Yes" if within else "No", differs="Yes" if differs else "No")
    v.note("A non-significant ordinary test alone is never evidence of “no difference”; only a confidence interval "
           "inside margins fixed in advance is.")
    if ctx.opt("show_descriptives", True):
        if design == "paired":
            descriptives_table(r, {na: a, nb: b, f"Difference ({label})": b - a}, 0.95)
        else:
            descriptives_table(r, {na: a, nb: b}, 0.95)
    if ctx.opt("show_plot", True):
        fig, ax = new_figure(5.6, 2.3)
        for bnd in (low, high):
            if math.isfinite(bnd):
                ax.axvline(bnd, color=COLORS[1 % len(COLORS)], linewidth=1.2, linestyle=(0, (5, 3)))
        ax.axvline(0, color=GREY, linewidth=0.8)
        ax.plot([lo95, hi95], [0, 0], color=DARK, linewidth=1.2, solid_capstyle="butt")
        ax.plot([lo90, hi90], [0, 0], color=DARK, linewidth=4, solid_capstyle="butt")
        ax.plot([diff], [0], "o", color="white", markeredgecolor=DARK, markersize=7, zorder=5)
        ax.set_yticks([])
        ax.set_ylim(-1, 1)
        for side in ("left", "top", "right"):
            ax.spines[side].set_visible(False)
        ax.set_xlabel(f"Difference ({label}); thick bar = {cl} CI, thin = {cl2} CI, dashed = margins")
        r.plot("Confidence interval and margins", fig)
    r.graph("Create an estimation plot of these data", "estimation_plot", layout_options(ctx))
    return r


# ============================================================================
# Circular statistics
# ============================================================================

UNITS = [("degrees", "Degrees (0–360)"), ("radians", "Radians (0–2π)"), ("hours", "Hours of a 24-hour day"),
         ("custom", "Other period")]


def circ_period(units: str, period=None) -> float:
    """Length of one full cycle in the units of the data."""
    if units == "radians":
        return 2 * math.pi
    if units == "hours":
        return 24.0
    if units == "custom":
        try:
            p = float(period)
        except (TypeError, ValueError):
            p = math.nan
        if not (math.isfinite(p) and p > 0):
            raise AnalysisError("Enter the length of one full cycle (the period), in the units of the data.")
        return p
    return 360.0


def circ_units_hint(values: np.ndarray, units: str, period: float) -> str | None:
    """A warning when the values look as if they were in other units than the selected ones."""
    v = np.asarray(values, dtype=float)
    if len(v) < 5 or units not in ("degrees", "custom") or period <= 24:
        return None
    top = float(np.max(np.abs(v)))
    if top <= 2 * math.pi + 1e-9:
        return ("All values are at most 2π ≈ 6.28. If they are radians (or hours), change “The values are”; "
                "as it stands they cover only a small part of the circle.")
    if top <= 24 and units == "degrees":
        return ("All values are at most 24. If they are hours of the day, set “The values are” to hours; as "
                "degrees they cover only a small part of the circle.")
    return None


def circ_unit_name(units: str) -> str:
    return {"degrees": "°", "radians": " rad", "hours": " h"}.get(units, "")


def kappa_ml(rbar: float) -> float:
    """Maximum-likelihood concentration of a von Mises distribution: solves I1(κ)/I0(κ) = R̄."""
    if not rbar > 0:
        return 0.0
    if rbar >= 1 - 1e-12:
        return math.inf
    if rbar < 1e-6:
        return 2 * rbar                               # κ ≈ 2R̄ for small R̄
    f = lambda k: special.ive(1, k) / special.ive(0, k) - rbar  # noqa: E731
    hi = 1.0
    while f(hi) < 0 and hi < 1e8:
        hi *= 2
    return float(optimize.brentq(f, 1e-12, hi, xtol=1e-12))


def circ_summary(theta: np.ndarray, conf: float = 0.95) -> dict:
    """Descriptive statistics of angles in radians.

    ``mean`` (radians, 0–2π; NaN when R = 0), ``R`` (mean resultant length), ``Rn`` (resultant length),
    ``var`` (1 − R), ``sd`` (√(−2 ln R), radians), ``ci`` (half-width of the CI of the mean direction in
    radians, Zar 2010 eq. 26.23–26.25; NaN when the data are too dispersed), ``kappa``.
    """
    theta = np.asarray(theta, dtype=float)
    n = len(theta)
    C, S = float(np.cos(theta).sum()), float(np.sin(theta).sum())
    Rn = math.hypot(C, S)
    R = Rn / n if n else math.nan
    mean = math.atan2(S, C) % (2 * math.pi) if Rn > 1e-12 * max(n, 1) else math.nan
    c2 = float(stats.chi2.ppf(conf, 1))
    half = math.nan
    if n >= 2 and R > 0:
        if R >= 0.9:
            t = math.sqrt(max(n ** 2 - (n ** 2 - Rn ** 2) * math.exp(c2 / n), 0.0))
            half = math.acos(min(t / Rn, 1.0))
        elif R > math.sqrt(c2 / (2 * n)):
            t = math.sqrt(2 * n * (2 * Rn ** 2 - n * c2) / (4 * n - c2))
            half = math.acos(min(t / Rn, 1.0))
    return {"n": n, "mean": mean, "R": R, "Rn": Rn, "var": 1 - R,
            "sd": math.sqrt(-2 * math.log(R)) if R > 0 else math.inf, "ci": half, "kappa": kappa_ml(R)}


def rayleigh_test(theta: np.ndarray) -> tuple[float, float]:
    """Rayleigh test of uniformity → (z, P). P by the finite-sample approximation of Zar (2010) eq. 27.4."""
    n = len(theta)
    Rn = math.hypot(float(np.cos(theta).sum()), float(np.sin(theta).sum()))
    z = Rn ** 2 / n
    p = math.exp(math.sqrt(1 + 4 * n + 4 * (n ** 2 - Rn ** 2)) - (1 + 2 * n))
    return z, min(max(p, 0.0), 1.0)


def v_test(theta: np.ndarray, mu0: float) -> tuple[float, float, float]:
    """V test (modified Rayleigh test) against the direction ``mu0`` (radians) → (V, u, one-sided P)."""
    n = len(theta)
    C, S = float(np.cos(theta).sum()), float(np.sin(theta).sum())
    V = C * math.cos(mu0) + S * math.sin(mu0)          # = Rn · cos(mean − mu0)
    u = V * math.sqrt(2.0 / n)
    return V, u, float(stats.norm.sf(u))


def watson_williams(samples: list[np.ndarray]) -> dict:
    """Watson–Williams F test for equal mean directions of k ≥ 2 samples (radians)."""
    k = len(samples)
    n = sum(len(s) for s in samples)
    Rj = [math.hypot(float(np.cos(s).sum()), float(np.sin(s).sum())) for s in samples]
    allv = np.concatenate(samples)
    R = math.hypot(float(np.cos(allv).sum()), float(np.sin(allv).sum()))
    rw = sum(Rj) / n
    kappa = kappa_ml(rw)
    K = 1 + 3 / (8 * kappa) if kappa > 0 else math.inf
    df1, df2 = k - 1, n - k
    den = n - sum(Rj)
    F = K * df2 * (sum(Rj) - R) / (df1 * den) if den > 0 and df2 > 0 else math.nan
    p = float(stats.f.sf(F, df1, df2)) if math.isfinite(F) else math.nan
    return {"F": F, "df1": df1, "df2": df2, "p": p, "rw": rw, "kappa": kappa, "K": K}


def _clock(h: float) -> str:
    """Decimal hours → HH:MM."""
    m = int(round((h % 24) * 60)) % 1440
    return f"{m // 60:02d}:{m % 60:02d}"


@analysis(
    id="circular_stats", name="Circular statistics (angles, times of day)", category="Describe & explore",
    description="Mean direction and concentration of angles or times of day, with the Rayleigh test of "
                "uniformity, the V test and the Watson–Williams test for comparing groups.",
    keywords="circular directional angle orientation phase circadian time of day clock rayleigh uniformity "
             "v test watson williams mean direction resultant vector length von mises rose polar compass",
    options=[
        *opt.group_layout(min_groups=1),
        opt.choice("units", "The values are", UNITS, default="degrees"),
        opt.number("period", "Length of one full cycle", None, min=0, placeholder="e.g. 12",
                   visible={"units": "custom"}),
        opt.boolean("rayleigh", "Rayleigh test (is there any preferred direction?)", True, section="Tests"),
        opt.number("v_direction", "V test: expected direction", None, section="Tests", placeholder="none"),
        opt.boolean("watson_williams", "Watson–Williams test (do the groups have the same mean direction?)", True,
                    section="Tests"),
        opt.alpha(section="Tests"),
        opt.number("conf_level", "Confidence level (%)", 95, min=50, max=99.99, step=1, section="Output"),
        opt.boolean("show_plot", "Rose plot", True, section="Output"),
    ])
def circular_stats(ctx: Context) -> Results:
    units = ctx.opt("units", "degrees")
    period = circ_period(units, ctx.opt("period"))
    groups = ctx.groups(min_groups=1, min_n=2)
    alpha = float(ctx.opt("alpha", 0.05))
    conf = float(ctx.opt("conf_level", 95)) / 100
    cl = f"{conf * 100:g}%"
    u = circ_unit_name(units)
    to_rad = 2 * math.pi / period
    r = Results()
    allv = np.concatenate(list(groups.values()))
    outside = int(((allv < 0) | (allv > period)).sum())
    if outside:
        r.warn(f"{outside} value{'s' if outside != 1 else ''} lie outside 0–{period:g}{u}; they were wrapped onto "
               "the circle (for example 370° is treated as 10°). Check that the right units are selected.")
    hint = circ_units_hint(allv, units, period)
    if hint:
        r.warn(hint)
    rad = {g: (np.asarray(v, dtype=float) * to_rad) % (2 * math.pi) for g, v in groups.items()}
    summ = {g: circ_summary(th, conf) for g, th in rad.items()}

    def show(angle_rad: float) -> str:
        if not math.isfinite(angle_rad):
            return "undefined"
        v = (angle_rad / to_rad) % period
        return f"{_clock(v)} ({fnum(v)} h)" if units == "hours" else f"{fnum(v)}{u}"

    cols = [("group", "Group", "text"), ("n", "n", "int"), ("mean", f"Mean direction ({u.strip() or 'units'})", "num")]
    if units == "hours":
        cols.append(("clock", "Clock time", "text"))
    cols += [("lo", f"{cl} CI lower", "num"), ("hi", f"{cl} CI upper", "num"),
             ("R", "Mean resultant length R", "num"), ("var", "Circular variance (1 − R)", "num"),
             ("sd", f"Circular SD ({u.strip() or 'units'})", "num"), ("kappa", "Concentration κ", "num")]
    t = r.table("Circular descriptive statistics", cols)
    no_ci = []
    for g, s in summ.items():
        m = s["mean"] / to_rad if math.isfinite(s["mean"]) else math.nan
        h = s["ci"] / to_rad if math.isfinite(s["ci"]) else math.nan
        if not math.isfinite(h):
            no_ci.append(g)
        t.add_row(group=g, n=s["n"], mean=m, clock=_clock(m) if units == "hours" and math.isfinite(m) else "",
                  lo=(m - h) % period if math.isfinite(h) else math.nan,
                  hi=(m + h) % period if math.isfinite(h) else math.nan,
                  R=s["R"], var=s["var"], sd=s["sd"] / to_rad if math.isfinite(s["sd"]) else math.nan,
                  kappa=s["kappa"])
    t.note("The mean direction is the direction of the average unit vector, not the arithmetic mean of the numbers "
           "(the arithmetic mean of 350° and 10° is 180°; their mean direction is 0°). R runs from 0 (no preferred "
           "direction) to 1 (all values identical).")
    t.note(f"Circular SD = √(−2 ln R), converted to the units of the data. Confidence interval of the mean "
           f"direction: Zar (2010) eq. 26.23–26.25 (Upton 1986), which assumes one preferred direction; the limits "
           f"wrap around {period:g}{u}. κ is the maximum-likelihood concentration of a von Mises distribution.")
    if no_ci:
        t.note(f"No confidence interval for {', '.join(no_ci)}: the values are too dispersed for a mean direction "
               "to be estimated reliably.")

    lines = []
    if ctx.opt("rayleigh", True):
        rt = r.table("Rayleigh test of uniformity",
                     [("group", "Group", "text"), ("n", "n", "int"), ("R", "R", "num"), ("z", "Rayleigh z", "num"),
                      ("p", "P value", "p"), ("sig", f"Directed (α = {alpha:g})?", "text")])
        for g, th in rad.items():
            z, p = rayleigh_test(th)
            rt.add_row(group=g, n=len(th), R=summ[g]["R"], z=z, p=p, sig="Yes" if p < alpha else "No")
            lines.append(f"{g}: mean direction {show(summ[g]['mean'])}, R = {summ[g]['R']:.2f}, "
                         + ("significantly directed" if p < alpha else "no significant preferred direction")
                         + f" (Rayleigh {p_text(p)})")
        rt.note("H0: the values are spread uniformly around the circle. z = n·R²; P from the finite-sample "
                "approximation of Zar (2010) eq. 27.4 (accurate to three decimals for n ≥ 10).")
        rt.note("The test looks for ONE preferred direction. Data with two opposite peaks (for example 0° and "
                "180°) can give a large P value although they are far from uniform.")
    else:
        lines = [f"{g}: mean direction {show(s['mean'])}, R = {s['R']:.2f}" for g, s in summ.items()]
    vd = ctx.opt("v_direction")
    if vd is not None:
        mu0 = (float(vd) * to_rad) % (2 * math.pi)
        vt = r.table("V test against the expected direction",
                     [("group", "Group", "text"), ("n", "n", "int"), ("expected", "Expected direction", "num"),
                      ("V", "V", "num"), ("u", "u", "num"), ("p", "P value", "p"),
                      ("sig", f"Significant (α = {alpha:g})?", "text")])
        for g, th in rad.items():
            V, uu, p = v_test(th, mu0)
            vt.add_row(group=g, n=len(th), expected=float(vd), V=V, u=uu, p=p, sig="Yes" if p < alpha else "No")
        vt.note("H0: uniform; H1: the values cluster around the expected direction. V = n·R·cos(mean − expected), "
                "u = V·√(2/n), one-sided P from the standard normal distribution (Zar 2010 §27.1; accurate for "
                "n ≥ 5 or so). More powerful than the Rayleigh test when the direction was predicted in advance; "
                "a non-significant result does not show that the mean differs from the expected direction.")
    if ctx.opt("watson_williams", True) and len(rad) >= 2:
        ww = watson_williams(list(rad.values()))
        wt = r.table("Watson–Williams test for equal mean directions",
                     [("F", "F", "num"), ("df1", "df (between)", "int"), ("df2", "df (within)", "int"),
                      ("p", "P value", "p"), ("sig", f"Significant (α = {alpha:g})?", "text"),
                      ("rw", "Mean resultant length (pooled, r_w)", "num"), ("kappa", "κ", "num")])
        wt.add_row(F=ww["F"], df1=ww["df1"], df2=ww["df2"], p=ww["p"],
                   sig=("Yes" if ww["p"] < alpha else "No") if math.isfinite(ww["p"]) else "",
                   rw=ww["rw"], kappa=ww["kappa"])
        wt.note("The circular counterpart of one-way ANOVA (t test for two groups). F = K·(N − k)(ΣRj − R) / "
                "((k − 1)(N − ΣRj)) with the correction factor K = 1 + 3/(8κ), κ estimated by maximum likelihood "
                "from r_w = ΣRj/N (Zar 2010 §27.4; Mardia & Jupp 2000).")
        wt.note("Assumes that every group follows a von Mises (circular normal) distribution with the SAME "
                "concentration, and that the concentration is high enough: the F approximation needs κ > 1 "
                "(r_w above about 0.45), and Zar recommends r_w ≥ 0.75 for two small samples.")
        small = [g for g, th in rad.items() if len(th) < 5]
        if ww["rw"] < 0.45:
            r.warn(f"The values are too dispersed for the Watson–Williams test (pooled r_w = {ww['rw']:.2f}, below "
                   "0.45): its P value is not trustworthy. Compare the rose plots instead, or collect more data.")
        elif ww["rw"] < 0.75:
            r.warn(f"The concentration is moderate (pooled r_w = {ww['rw']:.2f}); the Watson–Williams P value is "
                   "approximate. Treat a borderline result with caution.")
        if small:
            r.warn(f"Fewer than 5 values in {', '.join(small)}: the Watson–Williams test is unreliable with such "
                   "small groups.")
        ratio = max(s["R"] for s in summ.values()) / max(min(s["R"] for s in summ.values()), 1e-9)
        if ratio > 2 and ww["rw"] >= 0.45:
            r.warn("The groups differ markedly in concentration (R), which violates the equal-concentration "
                   "assumption of the Watson–Williams test.")
        if math.isfinite(ww["p"]):
            lines.append(("The mean directions differ between the groups" if ww["p"] < alpha else
                          "No significant difference between the mean directions")
                         + f" (Watson–Williams F({ww['df1']}, {ww['df2']}) = {ww['F']:.2f}, {p_text(ww['p'])})")
    r.summary(". ".join(lines) + ".")

    if ctx.opt("show_plot", True):
        fig = _rose_figure(rad, summ, units, period)
        r.plot("Rose plot", fig)
    g_opts = layout_options(ctx)
    g_opts.update(units=units, period=ctx.opt("period"))
    r.graph("Create a rose plot of these data", "rose", g_opts)
    return r


def _rose_figure(rad: dict, summ: dict, units: str, period: float):
    k = len(rad)
    ncols = min(k, 3)
    nrows = math.ceil(k / ncols)
    fig, axes = new_figure(3.1 * ncols, 3.2 * nrows, nrows, ncols)
    axes = np.atleast_1d(axes).ravel()
    nb = 24 if units == "hours" else 18
    edges = np.linspace(0, 2 * math.pi, nb + 1)
    clockwise = units in ("degrees", "hours")
    for i, (g, th) in enumerate(rad.items()):
        ax = axes[i]
        counts, _ = np.histogram(th, bins=edges)
        rmax = math.sqrt(max(counts.max(), 1))

        def xy(theta, rr):
            a = (math.pi / 2 - theta) if clockwise else theta
            return rr * np.cos(a), rr * np.sin(a)
        tt = np.linspace(0, 2 * math.pi, 181)
        for frac in (0.5, 1.0):
            ax.plot(*xy(tt, frac * rmax), color="#D5D8DD", linewidth=0.7, zorder=1)
        for j, c in enumerate(counts):
            if c:
                arc = np.linspace(edges[j], edges[j + 1], 12)
                x, y = xy(arc, math.sqrt(c))
                ax.fill(np.r_[0, x], np.r_[0, y], color=COLORS[i % len(COLORS)], alpha=0.75, linewidth=0.4,
                        edgecolor="white", zorder=2)
        s = summ[g]
        if math.isfinite(s["mean"]):
            x, y = xy(s["mean"], s["R"] * rmax)
            ax.annotate("", (float(x), float(y)), (0, 0), arrowprops=dict(arrowstyle="-|>", color=DARK, lw=1.4),
                        zorder=4)
        ticks = {"hours": [(0, "0 h"), (6, "6"), (12, "12"), (18, "18")],
                 "degrees": [(0, "0°"), (90, "90°"), (180, "180°"), (270, "270°")],
                 "radians": [(0, "0"), (math.pi / 2, "π/2"), (math.pi, "π"), (1.5 * math.pi, "3π/2")]}.get(
            units, [(0, "0"), (period / 4, f"{period / 4:g}"), (period / 2, f"{period / 2:g}"),
                    (0.75 * period, f"{0.75 * period:g}")])
        for v, lab in ticks:
            x, y = xy(v * 2 * math.pi / period, rmax * 1.14)
            ax.text(float(x), float(y), lab, ha="center", va="center", fontsize=8, color=DARK)
        ax.set_xlim(-1.3 * rmax, 1.3 * rmax)
        ax.set_ylim(-1.3 * rmax, 1.3 * rmax)
        ax.set_aspect("equal")
        ax.axis("off")
        ax.set_title(f"{g} (n = {len(th)})", fontsize=9)
    for ax in axes[k:]:
        ax.axis("off")
    return fig


# ============================================================================
# JZS Bayes factor t test
# ============================================================================

R_SCALES = [("medium", "Medium (√2/2 ≈ 0.707; the usual default)"), ("wide", "Wide (1)"),
            ("ultrawide", "Ultrawide (√2 ≈ 1.414)"), ("custom", "Other value")]
_R = {"medium": math.sqrt(2) / 2, "wide": 1.0, "ultrawide": math.sqrt(2)}


def jzs_bf10(t: float, n_eff: float, df: float, r: float = math.sqrt(2) / 2) -> float:
    """JZS Bayes factor BF10 for a t statistic (Rouder, Speckman, Sun, Morey & Iverson 2009, eq. 1 with
    the prior scale r of Morey & Rouder's BayesFactor package).

    ``n_eff`` is n for one-sample / paired tests and n1·n2/(n1 + n2) for two independent groups; ``df``
    the degrees of freedom of the t statistic. The prior on the standardized effect δ is Cauchy(0, r),
    written as δ | g ~ N(0, g) with g ~ r²·inverse-χ²(1); g is integrated out numerically.
    """
    if not (math.isfinite(t) and n_eff > 0 and df > 0 and r > 0):
        return math.nan
    log_null = -(df + 1) / 2 * math.log1p(t * t / df)

    def log_f(u: float) -> float:                      # integrand for g = exp(u), including the Jacobian g
        g = math.exp(u)
        a = 1 + n_eff * g * r * r
        return (-0.5 * math.log(a) - (df + 1) / 2 * math.log1p(t * t / (a * df))
                - 0.5 * math.log(2 * math.pi) - 1.5 * u - 1 / (2 * g) + u)

    grid = np.linspace(-25, 60, 1701)
    vals = np.array([log_f(u) for u in grid])
    u0 = float(grid[int(np.argmax(vals))])
    peak = float(vals.max())
    f = lambda u: math.exp(log_f(u) - peak)  # noqa: E731
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        left = integrate.quad(f, u0 - 60, u0, limit=400, epsabs=0, epsrel=1e-10)[0]
        right = integrate.quad(f, u0, u0 + 90, limit=400, epsabs=0, epsrel=1e-10)[0]
    log_bf = math.log(left + right) + peak - log_null
    return math.exp(log_bf) if log_bf < 700 else math.inf


def jzs_posterior(t: float, n_eff: float, df: float, r: float) -> tuple[float, float, float]:
    """Posterior median and central 95% credible interval of the standardized effect δ under H1."""
    d_hat = t / math.sqrt(n_eff)
    sd = math.sqrt(1 / n_eff + d_hat ** 2 / (2 * max(df, 1)))
    grid = np.linspace(d_hat - 12 * sd - 0.5, d_hat + 12 * sd + 0.5, 6001)
    with np.errstate(all="ignore"):
        logp = stats.nct.logpdf(t, df, grid * math.sqrt(n_eff)) + stats.cauchy.logpdf(grid, 0, r)
    logp = np.where(np.isfinite(logp), logp, -np.inf)
    w = np.exp(logp - logp.max())
    cdf = np.cumsum((w[1:] + w[:-1]) / 2)
    cdf = np.r_[0, cdf] / cdf[-1]
    med, lo, hi = (float(np.interp(q, cdf, grid)) for q in (0.5, 0.025, 0.975))
    return med, lo, hi


def bf_label(bf10: float) -> str:
    """Verbal label of a Bayes factor (Jeffreys 1961, as adapted by Lee & Wagenmakers 2013)."""
    if not math.isfinite(bf10) and bf10 != math.inf:
        return ""
    b = bf10 if bf10 >= 1 else (1 / bf10 if bf10 > 0 else math.inf)
    side = "H1 (an effect)" if bf10 >= 1 else "H0 (no effect)"
    if b == 1:
        return "No evidence either way"
    word = ("Anecdotal" if b < 3 else "Moderate" if b < 10 else "Strong" if b < 30 else "Very strong" if b < 100
            else "Extreme")
    return f"{word} evidence for {side}"


@analysis(
    id="bayes_ttest", name="Bayesian t test (JZS Bayes factor)", category="Compare two groups",
    description="How strongly do the data support a difference versus no difference? Default (JZS) Bayes "
                "factor for one-sample, paired and two-sample t tests.",
    keywords="bayes factor bayesian t test jzs cauchy prior rouder bf10 bf01 evidence for the null jasp "
             "bayesfactor ttestbf support for no effect",
    options=[
        *opt.group_layout(paired=True, min_groups=1),
        opt.choice("design", "Design", [("two", "Two independent groups"), ("paired", "Paired / matched measurements"),
                                        ("one", "One sample against a hypothetical value")], default="two"),
        opt.number("mu", "Hypothetical value", 0.0, visible={"design": "one"}),
        opt.choice("prior", "Prior width (Cauchy scale r)", R_SCALES, default="medium", section="Prior"),
        opt.number("r_custom", "Scale r", 0.5, min=0.01, max=10, step=0.05, section="Prior",
                   visible={"prior": "custom"}),
        opt.boolean("robustness", "Robustness table (other prior widths)", True, section="Output"),
        opt.boolean("show_descriptives", "Descriptive statistics", True, section="Output"),
        opt.boolean("show_plot", "Plot of the Bayes factor against the prior width", True, section="Output"),
    ])
def bayes_ttest(ctx: Context) -> Results:
    design = ctx.opt("design", "two")
    prior = ctx.opt("prior", "medium")
    r_scale = float(ctx.opt("r_custom", 0.5)) if prior == "custom" else _R[prior]
    if not r_scale > 0:
        raise AnalysisError("The prior scale r must be greater than zero.")
    named: dict[str, np.ndarray] = {}
    if design == "two":
        na, a, nb, b = two_groups(ctx, min_n=2)
        n1, n2 = len(a), len(b)
        sp2 = ((n1 - 1) * a.var(ddof=1) + (n2 - 1) * b.var(ddof=1)) / (n1 + n2 - 2)
        if sp2 == 0:
            raise AnalysisError("Both groups have no variability, so the test cannot be computed.")
        diff = float(b.mean() - a.mean())
        t = diff / math.sqrt(sp2 * (1 / n1 + 1 / n2))
        df, n_eff = float(n1 + n2 - 2), n1 * n2 / (n1 + n2)
        d = diff / math.sqrt(sp2)
        what, test_name = f"{nb} − {na}", "Student's t test (pooled variance)"
        n_txt = f"n = {n1} and {n2}"
        named = {na: a, nb: b}
    else:
        if design == "paired":
            na, a, nb, b, _ = pairs(ctx, min_n=2)
            x = b - a
            what, test_name = f"{nb} − {na}", "paired t test"
            named = {na: a, nb: b, f"Difference ({nb} − {na})": x}
        else:
            groups = ctx.groups(min_groups=1, min_n=2)
            name, x0 = next(iter(groups.items()))
            mu = float(ctx.opt("mu", 0.0))
            x = x0 - mu
            what, test_name = f"{name} − {fnum(mu)}", "one-sample t test"
            named = {name: x0}
        if _is_constant(x):
            raise AnalysisError("The values have no variability, so the test cannot be computed.")
        n = len(x)
        diff = float(x.mean())
        sd = float(x.std(ddof=1))
        t = diff / (sd / math.sqrt(n))
        df, n_eff = float(n - 1), float(n)
        d = diff / sd
        n_txt = f"n = {n}"
    p = float(2 * stats.t.sf(abs(t), df))
    bf10 = jzs_bf10(t, n_eff, df, r_scale)
    bf01 = 1 / bf10 if bf10 > 0 else math.inf
    med, lo, hi = jzs_posterior(t, n_eff, df, r_scale)

    r = Results()
    tb = r.table("Bayes factor", [("bf10", "BF₁₀ (for a difference)", "num"), ("bf01", "BF₀₁ (for no difference)", "num"),
                                  ("label", "Evidence", "text"), ("r", "Prior scale r", "num"),
                                  ("err", "Posterior probability of H1 if both were equally likely before", "pct")])
    tb.add_row(bf10=bf10, bf01=bf01, label=bf_label(bf10), r=r_scale,
               err=bf10 / (1 + bf10) if math.isfinite(bf10) else 1.0)
    tb.note("JZS Bayes factor (Rouder et al. 2009): H0 says the standardized effect δ is exactly 0; H1 gives δ a "
            f"Cauchy prior centred on 0 with scale r = {r_scale:.3g} (half of the prior lies between −r and +r), "
            "and the variance a Jeffreys prior. Two-sided. Computed by numerical integration.")
    tb.note("BF₁₀ = 5 means the data are 5 times more likely if there is a difference than if there is none; "
            "BF₀₁ = 1/BF₁₀. The verbal labels (1–3 anecdotal, 3–10 moderate, 10–30 strong, 30–100 very strong, "
            ">100 extreme) are a convention (Jeffreys 1961; Lee & Wagenmakers 2013), not thresholds.")
    c = r.table("Classical test and effect size",
                [("label", "Difference", "text"), ("diff", "Mean difference", "num"), ("t", "t", "num"),
                 ("df", "df", "num"), ("p", "P value (two-sided)", "p"), ("d", "Standardized effect (d)", "num"),
                 ("med", "Posterior median of δ", "num"), ("lo", "95% credible interval lower", "num"),
                 ("hi", "upper", "num")])
    c.add_row(label=what, diff=diff, t=t, df=df, p=p, d=d, med=med, lo=lo, hi=hi)
    c.note(f"The Bayes factor is a function of the t statistic of the {test_name} and the sample size ({n_txt}). "
           + ("For two groups it uses the pooled-variance t (it assumes equal variances); " if design == "two" else "")
           + "the data are assumed to be Gaussian.")
    c.note("The posterior of δ is the one under H1 (given that there is an effect), by numerical integration of "
           "the noncentral t likelihood times the Cauchy prior; it shrinks the observed d towards 0.")
    rows = [("Narrow (0.5)", 0.5), ("Medium (√2/2)", _R["medium"]), ("Wide (1)", 1.0), ("Ultrawide (√2)", _R["ultrawide"])]
    if ctx.opt("robustness", True):
        rb = r.table("Robustness to the prior width", [("prior", "Prior", "text"), ("r", "Scale r", "num"),
                                                        ("bf10", "BF₁₀", "num"), ("bf01", "BF₀₁", "num"),
                                                        ("label", "Evidence", "text")])
        if not any(abs(rv - r_scale) < 1e-9 for _, rv in rows):
            rows.append(("Your choice", r_scale))
        for name, rv in sorted(rows, key=lambda q: q[1]):
            b = jzs_bf10(t, n_eff, df, rv)
            rb.add_row(prior=name + (" ← used" if abs(rv - r_scale) < 1e-9 else ""), r=rv, bf10=b,
                       bf01=1 / b if b > 0 else math.inf, label=bf_label(b))
        rb.note("If the conclusion changes across reasonable prior widths, report that the evidence depends on the "
                "prior. Wider priors expect larger effects and therefore favour H0 more when the effect is small.")
    big = bf10 if bf10 >= 1 else bf01
    lab = bf_label(bf10)
    if bf10 >= 1:
        s = (f"The data are {fnum(big, 3)} times more likely under a difference than under no difference "
             f"(BF₁₀ = {fnum(bf10, 3)}): {lab.lower()}.")
    else:
        s = (f"The data are {fnum(big, 3)} times more likely under no difference than under a difference "
             f"(BF₀₁ = {fnum(bf01, 3)}): {lab.lower()}.")
    s += (f" Observed difference {what} = {fnum(diff)} (d = {d:.2f}; t({fnum(df)}) = {t:.2f}, {p_text(p)}).")
    if 1 / 3 < bf10 < 3:
        s += " A Bayes factor between 1/3 and 3 means the data do not discriminate well between the two hypotheses."
    r.summary(s)
    if ctx.opt("show_descriptives", True):
        descriptives_table(r, named, 0.95)
    if ctx.opt("show_plot", True):
        fig, ax = new_figure(5.2, 3.4)
        rs = np.exp(np.linspace(math.log(0.1), math.log(2.0), 40))
        bs = np.array([jzs_bf10(t, n_eff, df, float(v)) for v in rs])
        ok = np.isfinite(bs) & (bs > 0)
        ax.plot(rs[ok], bs[ok], color=COLORS[0], linewidth=1.8)
        ax.set_yscale("log")
        for v in (1 / 3, 1, 3):
            ax.axhline(v, color=GREY, linewidth=0.8, linestyle="-" if v == 1 else (0, (4, 3)))
        if math.isfinite(bf10) and bf10 > 0:
            ax.plot([r_scale], [bf10], "o", color=DARK, markersize=6, zorder=5)
        ax.set_xlabel("Prior scale r (Cauchy)")
        ax.set_ylabel("BF₁₀  (above 1: favours a difference)")
        r.plot("Bayes factor robustness", fig)
    return r
