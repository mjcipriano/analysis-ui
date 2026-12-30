"""Run the validation suite and write ``docs/validation.md``.

    backend/.venv/bin/python scripts/validation_report.py

The cases are the ones ``pytest tests/validation`` runs (``vcases_*.py``), so
the report states what the tests check. Exit status 1 if a comparison fails.
Needs R with the packages the app uses, plus the reference packages listed
under “Software versions” in the report.
"""
from __future__ import annotations

import datetime
import json
import math
import platform
import re
import sys
import time
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SUITE = ROOT / "backend" / "tests" / "validation"
sys.path[:0] = [str(SUITE), str(ROOT / "backend")]

import vharness  # noqa: E402

KIND = {"certified": "Certified (NIST)", "published": "Published worked example", "independent": "Independent implementation"}

# What no case checks, per analysis. Everything listed here rests on the app's
# own unit tests only, not on an outside reference.
NOT_CHECKED = {
    "drug_synergy": "the matrix layout, viability input, fitted single-agent effects for HSA and Bliss, separate "
                    "matrices, constant-ratio combination index",
    "pk_nca": "molar and per-kilogram units, the manual terminal window, the wide layout, naive pooled profiles",
    "descriptives": "median-CI and summary-table (mean/SD/N) input beyond the unit check",
    "normality": "lognormality tests (same code on log values); Lilliefors P is approximate by nature",
    "outliers": "ROUT: no independent implementation was available (only that it does not depend on the unit)",
    "frequency": "automatic choice of bins",
    "one_sample": "one-tailed P values",
    "contingency": "Monte Carlo estimate of Fisher's test for very large tables; likelihood ratios; mid-P interval",
    "binomial": "one-tailed P values",
    "correlation": "correlation matrices; approximate CIs of Spearman and Kendall coefficients",
    "linear_regression": "runs test; Fieller CI of the X intercept",
    "deming": "jackknife SE for unequal variance ratios",
    "nonlinear_regression": "weighting by 1/SD² and fitting replicate means; most derived values (log EC50, "
                            "half-life …) and their CIs; AICc weights; runs test; confidence bands drawn on the plot; "
                            "bounds on parameters; dissociation-only kinetics",
    "global_curve_fit": "1/Y, 1/Y (observed) and 1/SD² weighting; interpolation; uncompetitive and non-competitive "
                        "inhibition on their own; comparison with a second model; the replicates test",
    "interpolate_standard_curve": "standard curves other than the 4-parameter logistic",
    "auc": "standard error and CI from replicates; peak detection; negative peaks",
    "multiple_ttests": "Mann–Whitney option",
    "equivalence_test": "non-inferiority wording and margins given in SD units",
    "bayes_ttest": "posterior median and credible interval; one-sample design",
    "estimation_stats": "median differences and paired designs; bootstrap limits are random and agree only "
                        "approximately",
    "qpcr_ddct": "efficiency-corrected (Pfaffl) calculation; median of technical replicates",
    "p_adjust": "Storey q-values",
    "trend_test": "permutation and exact P values",
    "circular_stats": "V test; confidence interval of the mean direction",
    "anova_oneway": "test for linear trend; effect-size intervals",
    "anova_rm_oneway": "mixed-model option for missing values (unit check only)",
    "anova_factorial": "Dunnett, Bonferroni, Holm and Šidák follow-ups; three-way follow-ups",
    "anova_mixed": "mixed-effects option (unit check only); follow-up comparisons; missing data",
    "mixed_model": "crossed or nested random effects; categorical fixed factors",
    "nested_anova": "unbalanced designs; follow-up comparisons",
    "logistic_regression": "categorical predictors and interactions; Hosmer–Lemeshow test",
    "poisson_regression": "offsets and quasi-Poisson",
    "cox_regression": "strata, interactions and the proportional-hazards test",
    "kaplan_meier": "pairwise comparisons; log-rank (O/E) hazard ratio; ratio of medians",
    "reliability": "McDonald's omega",
    "factor_analysis": "parallel analysis, promax/oblimin rotations, KMO and Bartlett tests, minres",
    "pca": "parallel analysis for choosing the number of components",
    "kmeans": "automatic choice of the number of clusters; silhouette widths",
    "hclust": "Manhattan and correlation distances; complete and single linkage",
    "tsne": "not validated at all: a t-SNE or UMAP map is one of many equally valid pictures and has no reference "
            "value",
    "power_ttest": "power curves", "power_anova": "power curves", "power_proportions": "power curves",
}

FINDINGS = """## Faults this validation found, now fixed

Each has a test that fails if it returns. **If you ran any of these before the fix on data like that described, run
it again.**

### 1. Dose–response and binding curves with concentrations in small units (mol/L) were wrong

Affected the models with limits on their parameters (3-, 4- and 5-parameter logistic, specific binding with Hill
slope, Gompertz), including standard-curve interpolation and curves drawn on XY graphs. No warning was guaranteed.
The same 16-point dose–response data, fitted before the fix (correct EC50 1.970 in the unit of the doses, SE 0.148):

| X entered as | EC50 then shown (scaled back) | Its SE |
|---|---|---|
| ×10⁻⁶ (µM data in mol/L) | 1.970 | 0.148 |
| ×10⁻⁹ (nM data in mol/L) | 1.916 | 1.31 |
| ×10⁻¹² (pM data in mol/L) | 4.69 | 101 000 |

On another test curve the errors were larger (EC50 15 % low at ×10⁻⁹); a Hill binding fit gave a Kd 36 times too
large at ×10⁻¹². Unknowns interpolated from a 4PL curve at ×10⁻⁹ were off by 1–2.5 % with intervals about twice too
wide. Cause: the optimiser used finite-difference steps of at least 1.5×10⁻⁸ and a starting EC50 of at least 10⁻¹².

### 2. Very small values were treated as “all identical”

Data whose whole range was below 10⁻¹² (for example picomolar values typed in mol/L) were refused by t tests,
Mann–Whitney, linear and Deming regression and correlation (“all values are identical”), and skipped by the
one-sample t test.

### 3. Mixed models and nested tests gave wrong P values for values below about 10⁻⁵

Nested t test / nested ANOVA, mixed-effects models and the mixed-model options of repeated-measures ANOVA computed
wrong degrees of freedom, with no warning. Example (same data, only the unit changed):

| Values | Nested t test P | Mixed model P |
|---|---|---|
| as measured | 0.205 | 0.012 |
| ×10⁻⁶ | 0.187 | 0.0026 |
| ×10⁻⁹ | 0.998 | 0.998 |

### 4. ANOVA tables with very small values

With values around 10⁻⁹: the repeated-measures/mixed ANOVA showed P < 0.0001 for every effect (true values 0.04,
0.00004 and 0.85 in the test data); two-way ANOVA refused (“residual sum of squares is 0”); multiple regression left
out its ANOVA table without saying so.

### 5. Mixed ANOVA with replicate measurements crashed

More than one value per subject and condition (technical replicates) ended in an error message (`ValueError`)
instead of averaging them.

### 6. Two-phase exponential decay could collapse into one phase

On NIST's MGH17 problem the app reported the same rate constant for both phases (K = 0.00272), a sum of squares of
0.0506 instead of the certified 0.0000546, and flagged the fit as ambiguous. It now finds the certified solution.
The phase with the larger rate constant is now always the one labelled “fast”.

### 7. Smaller corrections

* Weighted fits (1/Y, 1/Y²) with reweighting could stop before settling. In a test case the Gaussian amplitude was
  53.783 instead of 53.805. Some poorly posed weighted fits that used to return numbers now say they did not settle.
* Curve-fit results are more precise: parameters of hard NIST problems agreed to about 5–6 digits, now 10 or more;
  standard errors of polynomial curve fits to about 5 digits, now 12 or more.
* One-way ANOVA on values with many constant leading digits gained about half a digit.
* Meta-analysis (REML) stopped slightly early when effects were very small numbers.
"""

DEFINITIONS = """## Where a difference from other software is expected

These are choices of method, not faults; the comparisons above use the same definition as the app.

* **Percentiles** use the (n+1)p rule (R's type 6). Spreadsheet and R defaults differ slightly.
* **Bland–Altman** limits are bias ± 1.96 × SD with the 1986 paper's standard error √(3·SD²/n). The exact normal
  quantile and standard error change the 4th–5th digit of the limits and the 2nd–3rd digit of their intervals.
* **Hedges' g** uses the usual approximate correction 1 − 3/(4·df − 1), not the exact gamma-function one.
* **Poisson regression** standard errors use the weights of the last-but-one iteration (as R's `glm` does); other
  programs differ around the 6th digit.
* **Lilliefors** P values come from approximation formulas; implementations differ in the 2nd–3rd digit.
* **Power** for proportions ignores rejections in the wrong direction (R's default).
* **Logistic regression** intervals are profile-likelihood intervals; many programs print Wald intervals.
* **ZIP synergy** fits the maximal effect of every curve; the published simplification fixes it at 100 % (an option of
  the analysis). **Loewe** sets the term of a drug that cannot reach the combination's effect to zero.
* **Non-compartmental PK**: terminal points are chosen by adjusted R² (a fit up to 0.0001 lower wins with more
  points), and later below-limit samples are left out unless "count as 0" is chosen. Other programs may differ in both.
"""


def fmt(value) -> str:
    if value is None:
        return "–"
    if isinstance(value, str):
        return value.replace("|", "\\|")
    if isinstance(value, float) and math.isnan(value):
        return "not defined"
    return f"{value:.12g}"


def base_name(quantity: str) -> tuple[str, bool]:
    m = re.fullmatch(r"(.*) \[\d+\]", quantity)
    return (m.group(1), True) if m else (quantity, False)


def rows_of(checks) -> list[tuple]:
    """One row per check; the elements of a list collapse into their worst one."""
    groups: list[list] = []
    previous = None
    for c in checks:
        name, listed = base_name(c.quantity)
        if listed and groups and previous == name:
            groups[-1].append(c)
        else:
            groups.append([c])
        previous = name if listed else None
    out = []
    for group in groups:
        def badness(c):
            if not c.passed:
                return -1
            if c.abs_tol is not None:
                return 100
            return c.agreement if c.agreement is not None else 100
        worst = min(group, key=badness)
        name = base_name(worst.quantity)[0]
        if len(group) > 1:
            name += f" (worst of {len(group)})"
        if worst.abs_tol is not None:
            agree = f"differs by {abs(float(worst.value) - float(worst.reference)):.2g}" \
                if isinstance(worst.value, (int, float)) else "–"
        elif worst.agreement is None:
            agree = "identical" if worst.passed else "differs"
        else:
            agree = "≥15" if worst.agreement >= 15 else f"{worst.agreement:.1f}"
        note = next((c.note for c in group if c.note), "")
        out.append((name + (f" — {note}" if note else ""), fmt(worst.reference), fmt(worst.value), agree,
                    worst.tolerance, "pass" if all(c.passed for c in group) else "**FAIL**"))
    return out


def versions() -> list[tuple[str, str]]:
    out = [("Python", platform.python_version()), ("Operating system", f"{platform.system()} {platform.machine()}")]
    for name in ("numpy", "scipy", "pandas", "statsmodels", "scikit-learn", "lifelines", "scikit-posthocs"):
        out.append((name, metadata.version(name)))
    ref = vharness.R("""out$R <- R.version.string
for (p in c('lme4', 'lmerTest', 'nlme', 'survival', 'car', 'emmeans', 'afex', 'psych', 'pROC', 'nortest', 'multcomp',
            'boot', 'pwr', 'jsonlite')) out[[p]] <- as.character(packageVersion(p))""")
    out += [("R", ref.pop("R"))] + [(f"R package {k}", v) for k, v in ref.items()]
    return out


def main() -> int:
    started = time.time()
    cases = vharness.load_cases()
    analyses = vharness.registry.ANALYSES
    results = []
    for case in cases:
        try:
            rec = vharness.run_case(case)
            error = ""
        except Exception as exc:  # a case that cannot run is a failure, and is reported
            rec, error = vharness.Recorder(case), f"{type(exc).__name__}: {exc}"[:1000]
        results.append((case, rec, error))
        print(f"{'FAIL' if error or rec.failures else 'ok  '} {case.id}", flush=True)

    failed_cases = [(c, r, e) for c, r, e in results if e or r.failures]
    n_checks = sum(len(r.checks) for _, r, _ in results)
    n_failed = sum(len(r.failures) for _, r, _ in results)
    covered = {a for c in cases for a in c.analyses}

    L: list[str] = []
    add = L.append
    add("# Validation report")
    add("")
    add(f"_Generated {datetime.date.today().isoformat()} by `scripts/validation_report.py`. Do not edit by hand._")
    add("")
    add("This report shows how far the numbers of this app can be trusted. Every analysis below was run exactly as "
        "the app runs it, on a problem whose answer is known from outside the app, and the two answers were compared.")
    add("")
    add("## Result")
    add("")
    verdict = ("**Every comparison agrees within its tolerance.**" if not failed_cases else
               f"**{n_failed} comparisons in {len(failed_cases)} problems FAIL** (listed below).")
    add(f"{verdict} {n_checks:,} comparisons on {len(cases)} problems, covering {len(covered)} of the "
        f"{len(analyses)} analyses. Not validated: " +
        ", ".join(analyses[a].name for a in analyses if a not in covered) + ".")
    add("")
    add("| Kind of evidence | Analyses | Problems | Comparisons | Failed |")
    add("|---|---|---|---|---|")
    for kind, label in KIND.items():
        sub = [(c, r) for c, r, _ in results if c.evidence == kind]
        add(f"| {label} | {len({a for c, _ in sub for a in c.analyses})} | {len(sub)} | "
            f"{sum(len(r.checks) for _, r in sub):,} | {sum(len(r.failures) for _, r in sub)} |")
    add("")
    add("* **Certified**: the value certified by the US National Institute of Standards and Technology (Statistical "
        "Reference Datasets), computed by NIST in high precision.")
    add("* **Published worked example**: a result printed in a publication, or shipped as the expected output with "
        "an independent statistics library.")
    add("* **Independent implementation**: the same quantity computed by other code (R's own functions for what the "
        "app computes in Python; Python libraries or the written-out formula for what it computes in R). This shows "
        "two implementations agree; it is not a certification.")
    add("")
    add("**Agreement** is the number of significant digits shared with the reference (15 is the limit of the "
        "computer's arithmetic). The required number was set per kind of problem: high for closed-form results, "
        "lower where both sides iterate or integrate numerically, or where NIST's problem is at the limit of "
        "double-precision numbers.")
    add("")
    if failed_cases:
        add("## Failing comparisons")
        add("")
        for c, r, e in failed_cases:
            add(f"* `{c.id}` — {c.title}: " + (e if e else "; ".join(
                f"{f.quantity}: reference {fmt(f.reference)}, app {fmt(f.value)}" for f in r.failures[:6])))
        add("")

    add(FINDINGS)
    add("## Problems the app declines")
    add("")
    add("NIST certifies answers for these; the app refuses rather than print numbers it cannot stand behind.")
    add("")
    for c, r, _ in results:
        if r.declined:
            add(f"* **{c.title}.** The app says: “{r.declined}”")
    add("")
    add("## Limits of precision")
    add("")
    for c, r, _ in results:
        if any("double precision" in t or "double-precision" in t for t in r.remarks):
            digits = min((x.agreement for x in r.checks if x.agreement is not None), default=None)
            add(f"* {c.title}: agrees to {digits:.1f} digits.")
    add("* The SmLs07–09 and NumAcc3–4 values share up to 13 leading digits; a double-precision number holds 15–17. "
        "No program that reads them as ordinary numbers can do much better. Laboratory data are far from this.")
    add("")
    add(DEFINITIONS)

    add("## Coverage by analysis")
    add("")
    add("| Analysis | Evidence | Problems | Comparisons | Result |")
    add("|---|---|---|---|---|")
    order = sorted(analyses.values(), key=lambda d: vharness.registry.CATEGORIES.index(d.category))
    for d in order:
        sub = [(c, r, e) for c, r, e in results if d.id in c.analyses]
        kinds = ", ".join(k for k in KIND if any(c.evidence == k for c, _, _ in sub)) or "none"
        state = "not validated" if not sub else ("**FAIL**" if any(e or r.failures for _, r, e in sub) else "pass")
        add(f"| {d.name} | {kinds} | {len(sub)} | {sum(len(r.checks) for _, r, _ in sub)} | {state} |")
    add("")

    add("## What is not validated")
    add("")
    add("Not checked against an outside reference anywhere in this report:")
    add("")
    add("* Graphs: the statistics, error bars and significance marks drawn on graphs; how data are imported, "
        "transformed or excluded; exported files; the AI assistant.")
    add("* Every option not named in the tables below. In particular:")
    add("")
    add("| Analysis | Not checked |")
    add("|---|---|")
    for d in order:
        if d.id in NOT_CHECKED:
            add(f"| {d.name} | {NOT_CHECKED[d.id]} |")
    add("")
    add("The comparisons were run on the operating system listed below. Run the script on your own computer to "
        "confirm them there; the last digits can differ between systems.")
    add("")

    add("## Results by analysis")
    shown: set[str] = set()
    for d in order:
        sub = [(c, r, e) for c, r, e in results if c.analyses[0] == d.id]
        if not sub:
            continue
        add("")
        add(f"### {d.name}")
        unit = [(c, r, e) for c, r, e in sub if c.id.endswith("-units")]
        for c, r, e in sub:
            if c.id in shown or c.id.endswith("-units"):
                continue
            shown.add(c.id)
            add("")
            add(f"**{c.title}** — {KIND[c.evidence][0].lower() + KIND[c.evidence][1:]}. Reference: {c.source}.")
            for remark in r.remarks:
                add(f"  {remark}")
            add("")
            if e:
                add(f"**FAIL** — the case could not run: {e}")
                continue
            add("| Quantity | Reference | App | Digits | Required | Result |")
            add("|---|---|---|---|---|---|")
            for row in rows_of(r.checks):
                add("| " + " | ".join(row) + " |")
        for c, r, e in unit:
            add("")
            ok = not (e or r.failures)
            add(f"**Same data in another unit (×10⁻⁹ and ×10⁹):** {'pass' if ok else '**FAIL**'}. "
                + " ".join(r.remarks) + ("" if ok else " " + (e or "; ".join(str(f.value) for f in r.failures))))

    add("")
    add("## Reference data")
    add("")
    add("The NIST files are copied unchanged; values taken from public test suites are extracted by "
        "`backend/tests/validation/fetch_reference_data.py`, never typed. Data sets named in the tables as R data "
        "sets are read from R at run time. NIST's own site was not reachable when the files were fetched, so these "
        "are the mirrors used (`--check` re-downloads and compares).")
    add("")
    add("| File in `backend/tests/validation/data/` | Source | SHA-256 (start) |")
    add("|---|---|---|")
    for name, entry in sorted(json.loads((SUITE / "data" / "SOURCES.json").read_text(encoding="utf-8")).items()):
        add(f"| {name} | " + "<br>".join(s["url"] for s in entry["sources"]) + " | "
            + "<br>".join(s["sha256"][:12] for s in entry["sources"]) + " |")
    add("")
    add("## Software versions")
    add("")
    add("| Component | Version |")
    add("|---|---|")
    for name, version in versions():
        add(f"| {name} | {version} |")
    add("")
    add("## How to reproduce")
    add("")
    add("From the project folder, with the app's Python environment and R installed:")
    add("")
    add("```")
    add("cd backend")
    add(".venv/bin/python -m pytest tests/validation          # pass / fail")
    add(".venv/bin/python ../scripts/validation_report.py     # rewrite this report")
    add("```")
    add("")
    add("On Windows use `.venv\\Scripts\\python.exe` in place of `.venv/bin/python`. R needs, besides the app's "
        "packages, `nlme`, `boot`, `pwr`, `pROC`, `psych`, `nortest`, `multcomp` and `jsonlite`; `Rscript` must be "
        "on the PATH.")
    add("")

    target = ROOT / "docs" / "validation.md"
    target.write_text("\n".join(L), encoding="utf-8")
    print(f"{len(cases)} problems, {n_checks} comparisons, {n_failed} failed, "
          f"{sum(1 for _, _, e in results if e)} could not run; wrote {target} in {time.time() - started:.0f} s")
    return 1 if failed_cases else 0


if __name__ == "__main__":
    raise SystemExit(main())
