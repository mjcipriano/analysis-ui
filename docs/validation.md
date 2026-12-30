# Validation report

_Generated 2026-12-30 by `scripts/validation_report.py`. Do not edit by hand._

This report shows how far the numbers of this app can be trusted. Every analysis below was run exactly as the app runs it, on a problem whose answer is known from outside the app, and the two answers were compared.

## Result

**Every comparison agrees within its tolerance.** 2,290 comparisons on 205 problems, covering 60 of the 61 analyses. Not validated: t-SNE / UMAP embedding.

| Kind of evidence | Analyses | Problems | Comparisons | Failed |
|---|---|---|---|---|
| Certified (NIST) | 6 | 59 | 752 | 0 |
| Published worked example | 2 | 2 | 55 | 0 |
| Independent implementation | 60 | 144 | 1,483 | 0 |

* **Certified**: the value certified by the US National Institute of Standards and Technology (Statistical Reference Datasets), computed by NIST in high precision.
* **Published worked example**: a result printed in a publication, or shipped as the expected output with an independent statistics library.
* **Independent implementation**: the same quantity computed by other code (R's own functions for what the app computes in Python; Python libraries or the written-out formula for what it computes in R). This shows two implementations agree; it is not a certification.

**Agreement** is the number of significant digits shared with the reference (15 is the limit of the computer's arithmetic). The required number was set per kind of problem: high for closed-form results, lower where both sides iterate or integrate numerically, or where NIST's problem is at the limit of double-precision numbers.

## Faults this validation found, now fixed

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

## Problems the app declines

NIST certifies answers for these; the app refuses rather than print numbers it cannot stand behind.

* **StRD linear regression: Wampler1 (exact polynomial, no scatter).** The app says: “The predictors reproduce the outcome exactly (the residual variation is zero), so standard errors and P values cannot be computed. Check whether a predictor is a copy or an exact function of the outcome.”
* **StRD linear regression: Wampler2 (exact polynomial, no scatter).** The app says: “The predictors reproduce the outcome exactly (the residual variation is zero), so standard errors and P values cannot be computed. Check whether a predictor is a copy or an exact function of the outcome.”
* **StRD linear regression: Filip (tenth-degree polynomial).** The app says: “Perfect collinearity: the following term cannot be estimated because it is an (almost) exact combination of other predictors: I(x^10). Remove the redundant predictor (for example one of two variables that carry the same information, or a category that is fully determined by another variable).”

## Limits of precision

* StRD univariate: NumAcc3: agrees to 9.5 digits.
* StRD univariate: NumAcc4: agrees to 8.3 digits.
* StRD ANOVA: SmLs07: agrees to 4.0 digits.
* StRD ANOVA: SmLs08: agrees to 3.9 digits.
* StRD ANOVA: SmLs09: agrees to 3.9 digits.
* The SmLs07–09 and NumAcc3–4 values share up to 13 leading digits; a double-precision number holds 15–17. No program that reads them as ordinary numbers can do much better. Laboratory data are far from this.

## Where a difference from other software is expected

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

## Coverage by analysis

| Analysis | Evidence | Problems | Comparisons | Result |
|---|---|---|---|---|
| Descriptive statistics | certified, independent | 11 | 36 | pass |
| Normality & lognormality tests | independent | 3 | 18 | pass |
| Identify outliers | independent | 3 | 11 | pass |
| Frequency distribution | independent | 1 | 16 | pass |
| One-sample t test & Wilcoxon | independent | 2 | 12 | pass |
| Circular statistics (angles, times of day) | independent | 1 | 12 | pass |
| Adjust P values (multiple testing) | independent | 1 | 75 | pass |
| Unpaired t test | independent | 4 | 31 | pass |
| Mann–Whitney test | independent | 3 | 8 | pass |
| Paired t test | independent | 2 | 13 | pass |
| Wilcoxon matched-pairs signed rank test | independent | 2 | 7 | pass |
| Kolmogorov–Smirnov test (two samples) | independent | 2 | 4 | pass |
| Multiple t tests (one per variable) | independent | 2 | 26 | pass |
| Equivalence and non-inferiority test (TOST) | independent | 2 | 8 | pass |
| Bayesian t test (JZS Bayes factor) | independent | 2 | 7 | pass |
| Estimation statistics (effect size with bootstrap CI) | independent | 2 | 7 | pass |
| qPCR relative expression (ΔΔCt) | independent | 1 | 12 | pass |
| Test for trend across ordered groups | independent | 2 | 6 | pass |
| One-way ANOVA | certified, independent | 16 | 136 | pass |
| Kruskal–Wallis test | independent | 2 | 14 | pass |
| Repeated-measures one-way ANOVA | independent | 2 | 9 | pass |
| Friedman test | independent | 2 | 7 | pass |
| Two-way / N-way ANOVA | independent | 7 | 99 | pass |
| Repeated-measures / mixed ANOVA (two-way and beyond) | independent | 3 | 22 | pass |
| Linear mixed-effects model | independent | 3 | 17 | pass |
| Nested t test / nested one-way ANOVA | independent | 2 | 6 | pass |
| Correlation | independent | 2 | 12 | pass |
| Simple linear regression | certified, independent | 5 | 36 | pass |
| Deming regression | independent | 2 | 8 | pass |
| Meta-analysis (fixed and random effects) | published, independent | 3 | 22 | pass |
| Multiple linear regression | certified, independent | 9 | 79 | pass |
| Logistic regression | independent | 2 | 19 | pass |
| Poisson / negative-binomial regression (counts) | independent | 2 | 16 | pass |
| Nonlinear regression (curve fit) | certified, independent | 45 | 698 | pass |
| Interpolate a standard curve | independent | 2 | 24 | pass |
| Area under the curve | independent | 2 | 5 | pass |
| Global curve fit (shared parameters) | certified, independent | 6 | 89 | pass |
| Contingency table: chi-square & Fisher's exact | independent | 5 | 54 | pass |
| Binomial & chi-square goodness of fit | independent | 1 | 5 | pass |
| McNemar's test (paired proportions) | independent | 1 | 5 | pass |
| Confidence interval of a proportion | independent | 1 | 8 | pass |
| Overlap / enrichment test (hypergeometric) | independent | 1 | 3 | pass |
| Cox proportional hazards regression | independent | 2 | 22 | pass |
| Kaplan–Meier survival analysis | published, independent | 4 | 183 | pass |
| ROC curve analysis | independent | 2 | 8 | pass |
| Bland–Altman method comparison | independent | 2 | 10 | pass |
| Intraclass correlation (ICC) | independent | 2 | 26 | pass |
| Cohen's kappa (agreement between two raters) | independent | 1 | 11 | pass |
| Principal component analysis (PCA) | independent | 2 | 30 | pass |
| K-means clustering | independent | 2 | 8 | pass |
| Hierarchical clustering | independent | 2 | 6 | pass |
| t-SNE / UMAP embedding | none | 0 | 0 | not validated |
| Reliability analysis (Cronbach's alpha) | independent | 2 | 15 | pass |
| Exploratory factor analysis | independent | 2 | 20 | pass |
| Drug-combination synergy | independent | 2 | 53 | pass |
| Pharmacokinetics (non-compartmental) | independent | 3 | 180 | pass |
| Sample size & power: t tests | independent | 1 | 5 | pass |
| Sample size & power: one-way ANOVA | independent | 1 | 3 | pass |
| Sample size & power: two proportions | independent | 1 | 4 | pass |
| Sample size & power: survival (log-rank) | independent | 1 | 2 | pass |
| Sample size & power: correlation | independent | 1 | 2 | pass |

## What is not validated

Not checked against an outside reference anywhere in this report:

* Graphs: the statistics, error bars and significance marks drawn on graphs; how data are imported, transformed or excluded; exported files; the AI assistant.
* Every option not named in the tables below. In particular:

| Analysis | Not checked |
|---|---|
| Descriptive statistics | median-CI and summary-table (mean/SD/N) input beyond the unit check |
| Normality & lognormality tests | lognormality tests (same code on log values); Lilliefors P is approximate by nature |
| Identify outliers | ROUT: no independent implementation was available (only that it does not depend on the unit) |
| Frequency distribution | automatic choice of bins |
| One-sample t test & Wilcoxon | one-tailed P values |
| Circular statistics (angles, times of day) | V test; confidence interval of the mean direction |
| Adjust P values (multiple testing) | Storey q-values |
| Multiple t tests (one per variable) | Mann–Whitney option |
| Equivalence and non-inferiority test (TOST) | non-inferiority wording and margins given in SD units |
| Bayesian t test (JZS Bayes factor) | posterior median and credible interval; one-sample design |
| Estimation statistics (effect size with bootstrap CI) | median differences and paired designs; bootstrap limits are random and agree only approximately |
| qPCR relative expression (ΔΔCt) | efficiency-corrected (Pfaffl) calculation; median of technical replicates |
| Test for trend across ordered groups | permutation and exact P values |
| One-way ANOVA | test for linear trend; effect-size intervals |
| Repeated-measures one-way ANOVA | mixed-model option for missing values (unit check only) |
| Two-way / N-way ANOVA | Dunnett, Bonferroni, Holm and Šidák follow-ups; three-way follow-ups |
| Repeated-measures / mixed ANOVA (two-way and beyond) | mixed-effects option (unit check only); follow-up comparisons; missing data |
| Linear mixed-effects model | crossed or nested random effects; categorical fixed factors |
| Nested t test / nested one-way ANOVA | unbalanced designs; follow-up comparisons |
| Correlation | correlation matrices; approximate CIs of Spearman and Kendall coefficients |
| Simple linear regression | runs test; Fieller CI of the X intercept |
| Deming regression | jackknife SE for unequal variance ratios |
| Logistic regression | categorical predictors and interactions; Hosmer–Lemeshow test |
| Poisson / negative-binomial regression (counts) | offsets and quasi-Poisson |
| Nonlinear regression (curve fit) | weighting by 1/SD² and fitting replicate means; most derived values (log EC50, half-life …) and their CIs; AICc weights; runs test; confidence bands drawn on the plot; bounds on parameters; dissociation-only kinetics |
| Interpolate a standard curve | standard curves other than the 4-parameter logistic |
| Area under the curve | standard error and CI from replicates; peak detection; negative peaks |
| Global curve fit (shared parameters) | 1/Y, 1/Y (observed) and 1/SD² weighting; interpolation; uncompetitive and non-competitive inhibition on their own; comparison with a second model; the replicates test |
| Contingency table: chi-square & Fisher's exact | Monte Carlo estimate of Fisher's test for very large tables; likelihood ratios; mid-P interval |
| Binomial & chi-square goodness of fit | one-tailed P values |
| Cox proportional hazards regression | strata, interactions and the proportional-hazards test |
| Kaplan–Meier survival analysis | pairwise comparisons; log-rank (O/E) hazard ratio; ratio of medians |
| Principal component analysis (PCA) | parallel analysis for choosing the number of components |
| K-means clustering | automatic choice of the number of clusters; silhouette widths |
| Hierarchical clustering | Manhattan and correlation distances; complete and single linkage |
| t-SNE / UMAP embedding | not validated at all: a t-SNE or UMAP map is one of many equally valid pictures and has no reference value |
| Reliability analysis (Cronbach's alpha) | McDonald's omega |
| Exploratory factor analysis | parallel analysis, promax/oblimin rotations, KMO and Bartlett tests, minres |
| Drug-combination synergy | the matrix layout, viability input, fitted single-agent effects for HSA and Bliss, separate matrices, constant-ratio combination index |
| Pharmacokinetics (non-compartmental) | molar and per-kilogram units, the manual terminal window, the wide layout, naive pooled profiles |
| Sample size & power: t tests | power curves |
| Sample size & power: one-way ANOVA | power curves |
| Sample size & power: two proportions | power curves |

The comparisons were run on the operating system listed below. Run the script on your own computer to confirm them there; the last digits can differ between systems.

## Results by analysis

### Descriptive statistics

**StRD univariate: Lew** — certified (NIST). Reference: NIST Statistical Reference Datasets, univariate summary statistics, Lew (data/univariate.json).

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Mean | -177.435 | -177.435 | ≥15 | 14 digits | pass |
| Standard deviation | 277.332168044 | 277.332168044 | ≥15 | 13 digits | pass |

**StRD univariate: Lottery** — certified (NIST). Reference: NIST Statistical Reference Datasets, univariate summary statistics, Lottery (data/univariate.json).

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Mean | 518.958715596 | 518.958715596 | ≥15 | 14 digits | pass |
| Standard deviation | 291.699727471 | 291.699727471 | ≥15 | 13 digits | pass |

**StRD univariate: Mavro** — certified (NIST). Reference: NIST Statistical Reference Datasets, univariate summary statistics, Mavro (data/univariate.json).

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Mean | 2.001856 | 2.001856 | ≥15 | 14 digits | pass |
| Standard deviation | 0.000429123454003 | 0.000429123454003 | 13.1 | 12 digits | pass |

**StRD univariate: Michelso** — certified (NIST). Reference: NIST Statistical Reference Datasets, univariate summary statistics, Michelso (data/univariate.json).

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Mean | 299.8524 | 299.8524 | ≥15 | 14 digits | pass |
| Standard deviation | 0.0790105478191 | 0.0790105478191 | 13.8 | 12 digits | pass |

**StRD univariate: PiDigits** — certified (NIST). Reference: NIST Statistical Reference Datasets, univariate summary statistics, PiDigits (data/univariate.json).

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Mean | 4.5348 | 4.5348 | ≥15 | 14 digits | pass |
| Standard deviation | 2.86733906029 | 2.86733906029 | ≥15 | 13 digits | pass |

**StRD univariate: NumAcc1** — certified (NIST). Reference: NIST Statistical Reference Datasets, univariate summary statistics, NumAcc1 (data/univariate.json).

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Mean | 10000002 | 10000002 | ≥15 | 14 digits | pass |
| Standard deviation | 1 | 1 | ≥15 | 13 digits | pass |

**StRD univariate: NumAcc2** — certified (NIST). Reference: NIST Statistical Reference Datasets, univariate summary statistics, NumAcc2 (data/univariate.json).

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Mean | 1.2 | 1.2 | ≥15 | 14 digits | pass |
| Standard deviation | 0.1 | 0.1 | ≥15 | 13 digits | pass |

**StRD univariate: NumAcc3** — certified (NIST). Reference: NIST Statistical Reference Datasets, univariate summary statistics, NumAcc3 (data/univariate.json).
  Values with many constant leading digits: the SD limit is that of the numbers as stored in double precision.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Mean | 1000000.2 | 1000000.2 | ≥15 | 14 digits | pass |
| Standard deviation | 0.1 | 0.100000000035 | 9.5 | 9 digits | pass |

**StRD univariate: NumAcc4** — certified (NIST). Reference: NIST Statistical Reference Datasets, univariate summary statistics, NumAcc4 (data/univariate.json).
  Values with many constant leading digits: the SD limit is that of the numbers as stored in double precision.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Mean | 10000000.2 | 10000000.2 | ≥15 | 14 digits | pass |
| Standard deviation | 0.1 | 0.100000000559 | 8.3 | 8 digits | pass |

**Percentiles, confidence interval, shape and geometric statistics** — independent implementation. Reference: R quantile(type = 6), t.test and the standard formulas; R data set airquality (Ozone).

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| 25% percentile | 18 | 18 | ≥15 | 12 digits | pass |
| Median | 31.5 | 31.5 | ≥15 | 12 digits | pass |
| 75% percentile | 63.75 | 63.75 | ≥15 | 12 digits | pass |
| Mean | 42.1293103448 | 42.1293103448 | ≥15 | 10 digits | pass |
| Std. deviation | 32.9878845144 | 32.9878845144 | 14.8 | 10 digits | pass |
| Std. error | 3.06284818533 | 3.06284818533 | ≥15 | 10 digits | pass |
| Coefficient | 78.3015061116 | 78.3015061116 | ≥15 | 10 digits | pass |
| Sum | 4887 | 4887 | ≥15 | 10 digits | pass |
| Skewness | 1.24179640441 | 1.24179640441 | ≥15 | 10 digits | pass |
| Excess kurtosis | 1.2903026785 | 1.2903026785 | 14.5 | 10 digits | pass |
| Geometric mean | 30.5240562065 | 30.5240562065 | ≥15 | 10 digits | pass |
| Geometric SD | 2.37613338269 | 2.37613338269 | ≥15 | 10 digits | pass |
| 95% CI of mean, lower | 36.0623975621 | 36.0623975621 | ≥15 | 10 digits | pass |
| 95% CI of mean, upper | 48.1962231276 | 48.1962231276 | ≥15 | 10 digits | pass |
| 95% CI of geometric mean, lower | 26.0324221768 | 26.0324221768 | ≥15 | 10 digits | pass |
| 95% CI of geometric mean, upper | 35.7906767557 | 35.7906767557 | ≥15 | 10 digits | pass |

**Same data in another unit (×10⁻⁹ and ×10⁹):** pass. 12 unit-free statistics (P values, test statistics, ratios) compared to 4 significant digits.

### Normality & lognormality tests

**Normality tests, skewed data** — independent implementation. Reference: R shapiro.test, nortest::ad.test and lillie.test, D'Agostino–Pearson formulas; R data set airquality.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Shapiro–Wilk W | 0.878665999172 | 0.878665999172 | 15.0 | 7 digits | pass |
| Shapiro–Wilk P | 2.78960157024e-08 | 2.78960157024e-08 | 13.1 | 5 digits | pass |
| Anderson–Darling A²* | 4.55112439072 | 4.55112439072 | ≥15 | 9 digits | pass |
| Anderson–Darling P | 2.7871615551e-11 | 2.7871615551e-11 | 14.8 | 9 digits | pass |
| D'Agostino–Pearson K² | 26.5335126417 | 26.5335126417 | 14.9 | 9 digits | pass |
| D'Agostino–Pearson P | 1.73109514001e-06 | 1.73109514001e-06 | 13.9 | 9 digits | pass |
| Lilliefors D | 0.147989667027 | 0.147989667027 | 14.6 | 10 digits | pass |
| Lilliefors P (approximation) — both are approximations from different tables | 1.46961475223e-06 | 0.001 | differs by 0.001 | ±0.01 | pass |

**Normality tests, near-Gaussian data** — independent implementation. Reference: as above; R data set trees (Height).

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Shapiro–Wilk W | 0.965454250479 | 0.965454250479 | ≥15 | 7 digits | pass |
| Shapiro–Wilk P | 0.40341816903 | 0.40341816903 | 13.9 | 5 digits | pass |
| Anderson–Darling A²* | 0.368797069156 | 0.368797069156 | ≥15 | 9 digits | pass |
| Anderson–Darling P | 0.428237117971 | 0.428237117971 | ≥15 | 9 digits | pass |
| D'Agostino–Pearson K² | 1.16711247246 | 1.16711247246 | ≥15 | 9 digits | pass |
| D'Agostino–Pearson P | 0.557910771981 | 0.557910771981 | ≥15 | 9 digits | pass |
| Lilliefors D | 0.122017766721 | 0.122017766721 | ≥15 | 10 digits | pass |
| Lilliefors P (approximation) — both are approximations from different tables | 0.282605968098 | 0.282103263736 | differs by 0.0005 | ±0.01 | pass |

**Same data in another unit (×10⁻⁹ and ×10⁹):** pass. 16 unit-free statistics (P values, test statistics, ratios) compared to 4 significant digits.

### Identify outliers

**Grubbs' test, Tukey fences and robust Z score** — independent implementation. Reference: written out in R from the published formulas; R data set rivers.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Grubbs G | 6.31504299786 | 6.31504299786 | ≥15 | 12 digits | pass |
| Grubbs critical value (α = 0.05) | 3.4973809918 | 3.4973809918 | 14.9 | 10 digits | pass |
| Grubbs P | 1.08901777787e-09 | 1.08901777787e-09 | 14.3 | 9 digits | pass |
| Number beyond Tukey fences | 10 | 10 | ≥15 | 15 digits | pass |
| Number with |modified Z| > 3.5 | 12 | 12 | ≥15 | 15 digits | pass |

**Generalized ESD test** — independent implementation. Reference: scikit-posthocs outliers_gesd (independent implementation); R data set rivers.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Number of outliers | 8 | 8 | ≥15 | 15 digits | pass |
| The outlying values | 1450,1459,1770,1885,2315,2348,2533,3710 | 1450,1459,1770,1885,2315,2348,2533,3710 | identical | identical | pass |

**Same data in another unit (×10⁻⁹ and ×10⁹):** pass. 4 unit-free statistics (P values, test statistics, ratios) compared to 4 significant digits.

### Frequency distribution

**Histogram counts** — independent implementation. Reference: R cut() and table(); R data set faithful (eruptions).

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Count in bin (worst of 8) | 51 | 51 | ≥15 | 15 digits | pass |
| Cumulative fraction (worst of 8) | 0.356617647059 | 0.356617647059 | 14.9 | 12 digits | pass |

### One-sample t test & Wilcoxon

**One-sample t test and Wilcoxon signed-rank test** — independent implementation. Reference: R t.test and wilcox.test; R data set women (height) and a sample without ties.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| t | 1.75191091755 | 1.75191091755 | 14.8 | 11 digits | pass |
| df | 30 | 30 | ≥15 | 15 digits | pass |
| P | 0.0900071025296 | 0.0900071025296 | 14.5 | 9 digits | pass |
| CI of difference, lower | -0.857284281781 | -0.857284281781 | 14.4 | 9 digits | pass |
| CI of difference, upper | 11.2022197657 | 11.2022197657 | 14.8 | 9 digits | pass |
| Sum of positive ranks (V) | 294 | 294 | ≥15 | 15 digits | pass |
| Exact P | 0.377730395645 | 0.377730395645 | ≥15 | 12 digits | pass |
| Pseudo-median — R finds it by root search | 27.976475 | 27.976475 | ≥15 | 7 digits | pass |
| CI of pseudo-median, lower | 22.001 | 22.001 | ≥15 | 7 digits | pass |
| CI of pseudo-median, upper | 36.05195 | 36.05195 | ≥15 | 7 digits | pass |

**Same data in another unit (×10⁻⁹ and ×10⁹):** pass. 12 unit-free statistics (P values, test statistics, ratios) compared to 4 significant digits.

### Circular statistics (angles, times of day)

**Mean direction, resultant length, Rayleigh and Watson–Williams tests** — independent implementation. Reference: SciPy circmean and circstd; test formulas of Zar (2010) written out in NumPy.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Mean direction, group 1 | 24.161751227 | 24.161751227 | ≥15 | 11 digits | pass |
| Resultant length R, group 1 | 0.958680670293 | 0.958680670293 | ≥15 | 11 digits | pass |
| Circular SD, group 1 | 16.6448413874 | 16.6448413874 | 14.8 | 10 digits | pass |
| Rayleigh z, group 1 | 7.35254902074 | 7.35254902074 | ≥15 | 11 digits | pass |
| Rayleigh P, group 1 | 6.31047741062e-05 | 6.31047741062e-05 | 14.8 | 9 digits | pass |
| Mean direction, group 2 | 94.3549578055 | 94.3549578055 | ≥15 | 11 digits | pass |
| Resultant length R, group 2 | 0.966540952883 | 0.966540952883 | ≥15 | 11 digits | pass |
| Circular SD, group 2 | 14.9478548103 | 14.9478548103 | ≥15 | 10 digits | pass |
| Rayleigh z, group 2 | 7.4736113088 | 7.4736113088 | ≥15 | 11 digits | pass |
| Rayleigh P, group 2 | 4.82101661382e-05 | 4.82101661382e-05 | ≥15 | 9 digits | pass |
| Watson–Williams F | 67.3344541906 | 67.3344541906 | ≥15 | 9 digits | pass |
| Watson–Williams P | 1.01771964895e-06 | 1.01771964895e-06 | 14.6 | 8 digits | pass |

### Adjust P values (multiple testing)

**Multiple-testing corrections** — independent implementation. Reference: R p.adjust; the 15 P values of Benjamini & Hochberg (1995).

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| BH (worst of 15) | 0.0015 | 0.0015 | ≥15 | 12 digits | pass |
| BY (worst of 15) | 0.200089208292 | 0.200089208292 | 14.8 | 12 digits | pass |
| holm (worst of 15) | 0.0015 | 0.0015 | ≥15 | 12 digits | pass |
| hochberg (worst of 15) | 0.0015 | 0.0015 | ≥15 | 12 digits | pass |
| bonferroni (worst of 15) | 0.0015 | 0.0015 | ≥15 | 12 digits | pass |

### Unpaired t test

**Welch's t test** — independent implementation. Reference: R t.test and var.test; R data set mtcars (mpg by am).

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| t | 3.76712314514 | 3.76712314514 | 14.7 | 11 digits | pass |
| df | 18.3322516384 | 18.3322516384 | 14.7 | 11 digits | pass |
| P | 0.00137363833307 | 0.00137363833307 | 14.3 | 9 digits | pass |
| Difference of means | 7.24493927126 | 7.24493927126 | ≥15 | 11 digits | pass |
| 95% CI lower | 3.20968418747 | 3.20968418747 | 14.7 | 9 digits | pass |
| 95% CI upper | 11.280194355 | 11.280194355 | 14.4 | 9 digits | pass |
| Cohen's d | 1.4779470958 | 1.4779470958 | 14.9 | 11 digits | pass |
| F test: F | 2.58691051745 | 2.58691051745 | 14.8 | 11 digits | pass |
| F test: P | 0.0669059242159 | 0.0669059242159 | ≥15 | 9 digits | pass |

**Student's t test** — independent implementation. Reference: R t.test(var.equal = TRUE); R data set sleep.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| t | 1.86081346749 | 1.86081346749 | 14.8 | 11 digits | pass |
| df | 18 | 18 | ≥15 | 11 digits | pass |
| P | 0.0791867142159 | 0.0791867142159 | ≥15 | 9 digits | pass |
| Difference of means | 1.58 | 1.58 | ≥15 | 11 digits | pass |
| 95% CI lower | -0.203874032288 | -0.203874032288 | ≥15 | 9 digits | pass |
| 95% CI upper | 3.36387403229 | 3.36387403229 | ≥15 | 9 digits | pass |
| Cohen's d | 0.83218108135 | 0.83218108135 | ≥15 | 11 digits | pass |
| F test: F | 1.25259503558 | 1.25259503558 | ≥15 | 11 digits | pass |
| F test: P | 0.742719931726 | 0.742719931726 | ≥15 | 9 digits | pass |

**Welch's t test from mean, SD and N** — independent implementation. Reference: R t.test on the raw values; R data set mtcars.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| t | 3.76712314514 | 3.76712314514 | 14.7 | 11 digits | pass |
| df | 18.3322516384 | 18.3322516384 | 14.7 | 11 digits | pass |
| P | 0.00137363833307 | 0.00137363833307 | 14.3 | 9 digits | pass |
| Difference of means | 7.24493927126 | 7.24493927126 | ≥15 | 11 digits | pass |
| 95% CI lower | 3.20968418747 | 3.20968418747 | 14.7 | 9 digits | pass |
| 95% CI upper | 11.280194355 | 11.280194355 | 14.4 | 9 digits | pass |
| Cohen's d | 1.4779470958 | 1.4779470958 | 14.9 | 11 digits | pass |
| F test: F | 2.58691051745 | 2.58691051745 | 14.9 | 11 digits | pass |
| F test: P | 0.0669059242159 | 0.0669059242159 | 14.7 | 9 digits | pass |

**Same data in another unit (×10⁻⁹ and ×10⁹):** pass. 40 unit-free statistics (P values, test statistics, ratios) compared to 4 significant digits.

### Mann–Whitney test

**Mann–Whitney test (exact)** — independent implementation. Reference: R wilcox.test(exact = TRUE, conf.int = TRUE); Hollander & Wolfe permeability data as printed in ?wilcox.test.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| U | 15 | 15 | ≥15 | 15 digits | pass |
| Exact P | 0.254412254412 | 0.254412254412 | 14.8 | 12 digits | pass |
| Hodges–Lehmann shift | 0.305 | 0.305 | ≥15 | 12 digits | pass |
| CI lower | -0.15 | -0.15 | ≥15 | 12 digits | pass |
| CI upper | 0.76 | 0.76 | ≥15 | 12 digits | pass |

**Mann–Whitney test with ties (normal approximation)** — independent implementation. Reference: R wilcox.test(exact = FALSE, correct = TRUE); R data set mtcars.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| P | 0.00187139133318 | 0.00187139133318 | 14.5 | 11 digits | pass |

**Same data in another unit (×10⁻⁹ and ×10⁹):** pass. 10 unit-free statistics (P values, test statistics, ratios) compared to 4 significant digits.

### Paired t test

**Paired t test and ratio paired t test** — independent implementation. Reference: R t.test(paired = TRUE); R data set sleep.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| t | 4.06212768338 | 4.06212768338 | ≥15 | 11 digits | pass |
| P | 0.00283289019738 | 0.00283289019738 | ≥15 | 9 digits | pass |
| Mean of differences | 1.58 | 1.58 | ≥15 | 11 digits | pass |
| 95% CI lower | 0.700114236723 | 0.700114236723 | ≥15 | 9 digits | pass |
| 95% CI upper | 2.45988576328 | 2.45988576328 | ≥15 | 9 digits | pass |
| Pairing: r | 0.795170205834 | 0.795170205834 | ≥15 | 11 digits | pass |
| Ratio test: t | 4.03229096145 | 4.03229096145 | ≥15 | 11 digits | pass |
| Ratio test: P | 0.00296274482813 | 0.00296274482813 | 14.7 | 9 digits | pass |
| Geometric mean ratio | 1.28703854006 | 1.28703854006 | 14.6 | 11 digits | pass |
| Ratio 95% CI lower | 1.11714501421 | 1.11714501421 | 14.6 | 9 digits | pass |
| Ratio 95% CI upper | 1.4827691862 | 1.4827691862 | 14.8 | 9 digits | pass |

**Same data in another unit (×10⁻⁹ and ×10⁹):** pass. 14 unit-free statistics (P values, test statistics, ratios) compared to 4 significant digits.

### Wilcoxon matched-pairs signed rank test

**Wilcoxon matched-pairs signed-rank test (exact)** — independent implementation. Reference: R wilcox.test(paired = TRUE); Hamilton depression scores as printed in ?wilcox.test.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Sum of positive ranks (V) | 5 | 5 | ≥15 | 15 digits | pass |
| Exact P | 0.0390625 | 0.0390625 | ≥15 | 12 digits | pass |
| Hodges–Lehmann estimate | -0.46 | -0.46 | ≥15 | 12 digits | pass |
| CI lower | -0.786 | -0.786 | ≥15 | 12 digits | pass |
| CI upper | -0.01 | -0.01 | ≥15 | 12 digits | pass |

**Same data in another unit (×10⁻⁹ and ×10⁹):** pass. 10 unit-free statistics (P values, test statistics, ratios) compared to 4 significant digits.

### Kolmogorov–Smirnov test (two samples)

**Two-sample Kolmogorov–Smirnov test** — independent implementation. Reference: R ks.test(exact = TRUE); R data set sleep.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| D | 0.420833333333 | 0.420833333333 | ≥15 | 12 digits | pass |
| Exact P | 0.093326298667 | 0.093326298667 | ≥15 | 10 digits | pass |

**Same data in another unit (×10⁻⁹ and ×10⁹):** pass. 4 unit-free statistics (P values, test statistics, ratios) compared to 4 significant digits.

### Multiple t tests (one per variable)

**Multiple t tests with correction** — independent implementation. Reference: R t.test per variable, p.adjust; R data set iris (versicolor vs virginica).

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Benjamini–Hochberg q (worst of 4) | 8.44613760395e-25 | 8.44613760395e-25 | 13.1 | 9 digits | pass |
| Benjamini–Yekutieli q (worst of 4) | 1.75961200082e-24 | 1.75961200082e-24 | 13.1 | 9 digits | pass |
| Bonferroni P (worst of 4) | 8.44613760395e-25 | 8.44613760395e-25 | 13.1 | 9 digits | pass |
| Holm–Šidák P (worst of 4) | 3.73228842721e-07 | 3.7322884265e-07 | 9.7 | 9 digits | pass |
| Welch P (worst of 4) | 2.11153440099e-25 | 2.11153440099e-25 | 13.2 | 9 digits | pass |
| Student P (worst of 4) | 1.72485630245e-07 | 1.72485630245e-07 | 13.1 | 9 digits | pass |

**Same data in another unit (×10⁻⁹ and ×10⁹):** pass. 8 unit-free statistics (P values, test statistics, ratios) compared to 4 significant digits.

### Equivalence and non-inferiority test (TOST)

**Two one-sided tests (Welch and paired)** — independent implementation. Reference: R t.test against each margin; R data sets mtcars and sleep.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| 90% CI lower | 3.91325581695 | 3.91325581695 | 14.7 | 10 digits | pass |
| 90% CI upper | 10.5766227256 | 10.5766227256 | 14.4 | 10 digits | pass |
| P against lower margin | 1.99724528369e-08 | 1.99724528369e-08 | 14.4 | 9 digits | pass |
| P against upper margin | 0.0844111020516 | 0.0844111020516 | 14.5 | 9 digits | pass |
| Paired: P against lower margin | 3.55234415925e-06 | 3.55234415925e-06 | ≥15 | 9 digits | pass |
| Paired: P against upper margin | 0.154157235669 | 0.154157235669 | 14.6 | 9 digits | pass |

**Same data in another unit (×10⁻⁹ and ×10⁹):** pass. 24 unit-free statistics (P values, test statistics, ratios) compared to 4 significant digits.

### Bayesian t test (JZS Bayes factor)

**JZS Bayes factor** — independent implementation. Reference: Rouder et al. (2009) eq. 1 integrated in R with integrate(); R data set sleep.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| BF10 for r = 0.5, 0.707, 1, 1.41 (worst of 4) | 1.14793805987 | 1.14793805987 | 14.6 | 7 digits | pass |
| BF10, paired | 17.2588802678 | 17.2588802678 | 14.7 | 7 digits | pass |

**Same data in another unit (×10⁻⁹ and ×10⁹):** pass. 28 unit-free statistics (P values, test statistics, ratios) compared to 4 significant digits.

### Estimation statistics (effect size with bootstrap CI)

**Effect sizes, permutation P value and bootstrap interval** — independent implementation. Reference: NumPy formulas and complete enumeration of the permutations; boot::boot.ci (BCa) for the interval.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Mean difference | 1.04285714286 | 1.04285714286 | ≥15 | 12 digits | pass |
| Exact permutation P | 0.00407925407925 | 0.00407925407925 | ≥15 | 10 digits | pass |
| BCa bootstrap CI lower — random resampling: agreement within 5% of the interval width | 0.542857142857 | 0.542857142857 | differs by 5.6e-16 | ±0.0492857 | pass |
| BCa bootstrap CI upper — random resampling | 1.52857142857 | 1.54285714286 | differs by 0.014 | ±0.0492857 | pass |
| Hedges' g (approximate correction) | 1.91994757926 | 1.91994757926 | ≥15 | 12 digits | pass |

**Same data in another unit (×10⁻⁹ and ×10⁹):** pass. 2 unit-free statistics (P values, test statistics, ratios) compared to 4 significant digits.

### qPCR relative expression (ΔΔCt)

**ΔΔCt fold changes with Welch t tests and with Dunnett comparisons** — independent implementation. Reference: the Livak & Schmittgen (2001) calculation written out in R; R t.test and multcomp::glht.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| lo: ΔΔCt | -1.1 | -1.1 | 14.7 | 9 digits | pass |
| lo: fold change | 2.14354692507 | 2.14354692507 | 14.5 | 9 digits | pass |
| lo: Welch P | 0.000694109310863 | 0.000694109310863 | 13.6 | 9 digits | pass |
| lo: CI lower | 1.6076953911 | 1.6076953911 | 14.4 | 9 digits | pass |
| lo: CI upper | 2.85799999517 | 2.85799999517 | ≥15 | 9 digits | pass |
| hi: ΔΔCt | -2.675 | -2.675 | ≥15 | 9 digits | pass |
| hi: fold change | 6.38638709085 | 6.38638709085 | ≥15 | 9 digits | pass |
| hi: Welch P | 2.17063015648e-05 | 2.17063015648e-05 | 13.8 | 9 digits | pass |
| hi: CI lower | 4.45251636036 | 4.45251636036 | ≥15 | 9 digits | pass |
| hi: CI upper | 9.16019993488 | 9.16019993488 | ≥15 | 9 digits | pass |
| lo: Dunnett P — both integrate numerically | 0.000542055359468 | 0.000489278681277 | differs by 5.3e-05 | ±0.001 | pass |
| hi: Dunnett P — both integrate numerically | 4.16057504116e-07 | 1.82628834278e-09 | differs by 4.1e-07 | ±0.001 | pass |

### Test for trend across ordered groups

**Jonckheere–Terpstra test** — independent implementation. Reference: statistic and tie-corrected normal approximation written out in R; R data set PlantGrowth.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| J | 226.5 | 226.5 | ≥15 | 15 digits | pass |
| Mean under H0 | 150 | 150 | ≥15 | 15 digits | pass |
| z | 2.90915691958 | 2.90915691958 | 14.9 | 11 digits | pass |
| P (normal approximation) | 0.00362404907861 | 0.00362404907861 | ≥15 | 9 digits | pass |

**Same data in another unit (×10⁻⁹ and ×10⁹):** pass. 6 unit-free statistics (P values, test statistics, ratios) compared to 4 significant digits.

### One-way ANOVA

**Tukey comparisons, Brown–Forsythe and Bartlett tests** — independent implementation. Reference: statsmodels pairwise_tukeyhsd, SciPy levene and bartlett; R data set PlantGrowth.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| F | 4.84608786238 | 4.84608786238 | 15.0 | 10 digits | pass |
| P | 0.0159099583256 | 0.0159099583256 | ≥15 | 9 digits | pass |
| Tukey ctrl − trt1: difference | 0.371 | 0.371 | 14.9 | 5 digits | pass |
| Tukey ctrl − trt1: P | 0.390871144202 | 0.390871144202 | 13.3 | 5 digits | pass |
| Tukey ctrl − trt1: CI lower | -0.320216051403 | -0.32021605141 | 10.6 | 5 digits | pass |
| Tukey ctrl − trt1: CI upper | 1.0622160514 | 1.06221605141 | 11.1 | 5 digits | pass |
| Tukey ctrl − trt2: difference | -0.494 | -0.494 | ≥15 | 5 digits | pass |
| Tukey ctrl − trt2: P | 0.1979959913 | 0.1979959913 | 12.2 | 5 digits | pass |
| Tukey ctrl − trt2: CI lower | -1.1852160514 | -1.18521605141 | 11.2 | 5 digits | pass |
| Tukey ctrl − trt2: CI upper | 0.197216051403 | 0.19721605141 | 10.4 | 5 digits | pass |
| Tukey trt1 − trt2: difference | -0.865 | -0.865 | ≥15 | 5 digits | pass |
| Tukey trt1 − trt2: P | 0.0120064239795 | 0.0120064239795 | 11.5 | 5 digits | pass |
| Tukey trt1 − trt2: CI lower | -1.5562160514 | -1.55621605141 | 11.3 | 5 digits | pass |
| Tukey trt1 − trt2: CI upper | -0.173783948597 | -0.17378394859 | 10.4 | 5 digits | pass |
| Brown–Forsythe F | 1.11918569487 | 1.11918569487 | ≥15 | 10 digits | pass |
| Brown–Forsythe P | 0.341226624125 | 0.341226624125 | 14.9 | 9 digits | pass |
| Bartlett K² | 2.87857378724 | 2.87857378724 | 14.9 | 10 digits | pass |
| Bartlett P | 0.237096773635 | 0.237096773635 | ≥15 | 9 digits | pass |

**Dunnett and Šidák comparisons with a control** — independent implementation. Reference: SciPy dunnett and t distribution; R data set PlantGrowth.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Dunnett trt1 − ctrl: difference | -0.371 | -0.371 | 14.9 | 11 digits | pass |
| Dunnett trt1 − ctrl: P — both integrate numerically | 0.322731647903 | 0.322695685769 | differs by 3.6e-05 | ±0.002 | pass |
| Dunnett trt2 − ctrl: difference | 0.494 | 0.494 | 14.9 | 11 digits | pass |
| Dunnett trt2 − ctrl: P — both integrate numerically | 0.153463681973 | 0.153485861515 | differs by 2.2e-05 | ±0.002 | pass |
| Šidák trt1 − ctrl: P | 0.350989112197 | 0.350989112197 | 14.4 | 9 digits | pass |
| Šidák trt2 − ctrl: P | 0.167675273984 | 0.167675273984 | 14.1 | 9 digits | pass |

**Welch and Brown–Forsythe ANOVA, Games–Howell comparisons** — independent implementation. Reference: statsmodels anova_oneway and pairwise_tukeyhsd(use_var='unequal'); R data set chickwts.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Welch F | 19.6617243608 | 19.6617243608 | 14.7 | 10 digits | pass |
| Welch denominator df | 29.9520363861 | 29.9520363861 | 14.8 | 10 digits | pass |
| Welch P | 1.17705971607e-08 | 1.17705971607e-08 | 14.1 | 8 digits | pass |
| Brown–Forsythe F | 15.5194506385 | 15.5194506385 | 14.7 | 10 digits | pass |
| Brown–Forsythe denominator df | 58.6502148848 | 58.6502148848 | ≥15 | 10 digits | pass |
| Brown–Forsythe P | 1.04488597185e-09 | 1.04488597185e-09 | 13.9 | 8 digits | pass |
| Games–Howell casein − horsebean: difference | 163.383333333 | 163.383333333 | 14.7 | 4 digits | pass |
| Games–Howell casein − horsebean: P | 9.435928087e-06 | 9.43590003943e-06 | 5.5 | 4 digits | pass |
| Games–Howell casein − soybean: difference | 77.1547619048 | 77.1547619048 | ≥15 | 4 digits | pass |
| Games–Howell casein − soybean: P | 0.0360427832192 | 0.0360427832239 | 9.9 | 4 digits | pass |
| Games–Howell horsebean − meatmeal: difference | -116.709090909 | -116.709090909 | ≥15 | 4 digits | pass |
| Games–Howell horsebean − meatmeal: P | 0.00123740893266 | 0.00123740893428 | 8.9 | 4 digits | pass |
| Games–Howell linseed − meatmeal: difference | -58.1590909091 | -58.1590909091 | ≥15 | 4 digits | pass |
| Games–Howell linseed − meatmeal: P | 0.220930657367 | 0.22093065739 | 10.0 | 4 digits | pass |
| Games–Howell meatmeal − soybean: difference | 30.4805194805 | 30.4805194805 | ≥15 | 4 digits | pass |
| Games–Howell meatmeal − soybean: P | 0.805998475819 | 0.805998475823 | 11.3 | 4 digits | pass |

**One-way ANOVA from mean, SD and N** — independent implementation. Reference: SciPy f_oneway on the raw values; R data set PlantGrowth.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| F | 4.84608786238 | 4.84608786238 | 15.0 | 10 digits | pass |
| P | 0.0159099583256 | 0.0159099583256 | ≥15 | 9 digits | pass |

**StRD ANOVA: SiRstv** — certified (NIST). Reference: NIST Statistical Reference Datasets, analysis of variance, SiRstv (data/SiRstv.dat).

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| df between groups | 4 | 4 | ≥15 | 15 digits | pass |
| df within groups | 20 | 20 | ≥15 | 15 digits | pass |
| SS between groups | 0.0511462616 | 0.0511462616 | 14.0 | 10 digits | pass |
| SS within groups | 0.21663656 | 0.21663656 | 13.1 | 10 digits | pass |
| MS between groups | 0.0127865654 | 0.0127865654 | 14.1 | 10 digits | pass |
| MS within groups | 0.010831828 | 0.010831828 | 13.1 | 10 digits | pass |
| F | 1.1804623744 | 1.1804623744 | 13.1 | 10 digits | pass |
| R² | 0.190999039051 | 0.190999039051 | 13.2 | 10 digits | pass |

**StRD ANOVA: SmLs01** — certified (NIST). Reference: NIST Statistical Reference Datasets, analysis of variance, SmLs01 (data/SmLs01.dat).

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| df between groups | 8 | 8 | ≥15 | 15 digits | pass |
| df within groups | 180 | 180 | ≥15 | 15 digits | pass |
| SS between groups | 1.68 | 1.68 | ≥15 | 12 digits | pass |
| SS within groups | 1.8 | 1.8 | ≥15 | 12 digits | pass |
| MS between groups | 0.21 | 0.21 | ≥15 | 12 digits | pass |
| MS within groups | 0.01 | 0.01 | ≥15 | 12 digits | pass |
| F | 21 | 21 | ≥15 | 12 digits | pass |
| R² | 0.48275862069 | 0.48275862069 | ≥15 | 12 digits | pass |

**StRD ANOVA: SmLs02** — certified (NIST). Reference: NIST Statistical Reference Datasets, analysis of variance, SmLs02 (data/SmLs02.dat).

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| df between groups | 8 | 8 | ≥15 | 15 digits | pass |
| df within groups | 1800 | 1800 | ≥15 | 15 digits | pass |
| SS between groups | 16.08 | 16.08 | ≥15 | 12 digits | pass |
| SS within groups | 18 | 18 | ≥15 | 12 digits | pass |
| MS between groups | 2.01 | 2.01 | ≥15 | 12 digits | pass |
| MS within groups | 0.01 | 0.01 | ≥15 | 12 digits | pass |
| F | 201 | 201 | ≥15 | 12 digits | pass |
| R² | 0.471830985915 | 0.471830985915 | ≥15 | 12 digits | pass |

**StRD ANOVA: SmLs03** — certified (NIST). Reference: NIST Statistical Reference Datasets, analysis of variance, SmLs03 (data/SmLs03.dat).

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| df between groups | 8 | 8 | ≥15 | 15 digits | pass |
| df within groups | 18000 | 18000 | ≥15 | 15 digits | pass |
| SS between groups | 160.08 | 160.08 | ≥15 | 11 digits | pass |
| SS within groups | 180 | 180 | ≥15 | 11 digits | pass |
| MS between groups | 20.01 | 20.01 | ≥15 | 11 digits | pass |
| MS within groups | 0.01 | 0.01 | ≥15 | 11 digits | pass |
| F | 2001 | 2001 | ≥15 | 11 digits | pass |
| R² | 0.470712773465 | 0.470712773465 | ≥15 | 11 digits | pass |

**StRD ANOVA: AtmWtAg** — certified (NIST). Reference: NIST Statistical Reference Datasets, analysis of variance, AtmWtAg (data/AtmWtAg.dat).

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| df between groups | 1 | 1 | ≥15 | 15 digits | pass |
| df within groups | 46 | 46 | ≥15 | 15 digits | pass |
| SS between groups | 3.638341875e-09 | 3.63834187479e-09 | 10.2 | 9 digits | pass |
| SS within groups | 1.04951729167e-08 | 1.04951729168e-08 | 10.9 | 9 digits | pass |
| MS between groups | 3.638341875e-09 | 3.63834187479e-09 | 10.2 | 9 digits | pass |
| MS within groups | 2.28155932971e-10 | 2.28155932974e-10 | 10.9 | 9 digits | pass |
| F | 15.9467335678 | 15.9467335667 | 10.2 | 9 digits | pass |
| R² | 0.257426544538 | 0.257426544525 | 10.3 | 9 digits | pass |

**StRD ANOVA: SmLs04** — certified (NIST). Reference: NIST Statistical Reference Datasets, analysis of variance, SmLs04 (data/SmLs04.dat).

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| df between groups | 8 | 8 | ≥15 | 15 digits | pass |
| df within groups | 180 | 180 | ≥15 | 15 digits | pass |
| SS between groups | 1.68 | 1.68000000015 | 10.1 | 9 digits | pass |
| SS within groups | 1.8 | 1.80000000009 | 10.3 | 9 digits | pass |
| MS between groups | 0.21 | 0.210000000019 | 10.1 | 9 digits | pass |
| MS within groups | 0.01 | 0.0100000000005 | 10.3 | 9 digits | pass |
| F | 21 | 21.0000000008 | 10.4 | 9 digits | pass |
| R² | 0.48275862069 | 0.482758620699 | 10.7 | 9 digits | pass |

**StRD ANOVA: SmLs05** — certified (NIST). Reference: NIST Statistical Reference Datasets, analysis of variance, SmLs05 (data/SmLs05.dat).

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| df between groups | 8 | 8 | ≥15 | 15 digits | pass |
| df within groups | 1800 | 1800 | ≥15 | 15 digits | pass |
| SS between groups | 16.08 | 16.0800000018 | 9.9 | 9 digits | pass |
| SS within groups | 18 | 18.0000000009 | 10.3 | 9 digits | pass |
| MS between groups | 2.01 | 2.01000000023 | 9.9 | 9 digits | pass |
| MS within groups | 0.01 | 0.0100000000005 | 10.3 | 9 digits | pass |
| F | 201 | 201.000000012 | 10.2 | 9 digits | pass |
| R² | 0.471830985915 | 0.471830985931 | 10.5 | 9 digits | pass |

**StRD ANOVA: SmLs06** — certified (NIST). Reference: NIST Statistical Reference Datasets, analysis of variance, SmLs06 (data/SmLs06.dat).

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| df between groups | 8 | 8 | ≥15 | 15 digits | pass |
| df within groups | 18000 | 18000 | ≥15 | 15 digits | pass |
| SS between groups | 160.08 | 160.080000019 | 9.9 | 9 digits | pass |
| SS within groups | 180 | 180.000000009 | 10.3 | 9 digits | pass |
| MS between groups | 20.01 | 20.0100000023 | 9.9 | 9 digits | pass |
| MS within groups | 0.01 | 0.0100000000005 | 10.3 | 9 digits | pass |
| F | 2001 | 2001.00000013 | 10.2 | 9 digits | pass |
| R² | 0.470712773465 | 0.470712773481 | 10.5 | 9 digits | pass |

**StRD ANOVA: SmLs07** — certified (NIST). Reference: NIST Statistical Reference Datasets, analysis of variance, SmLs07 (data/SmLs07.dat).
  The values share 13 leading digits and a double-precision number holds 15–17: exact arithmetic on the numbers as stored agrees with the certified F to only about 4 digits, so no program that reads them as ordinary numbers can do much better.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| df between groups | 8 | 8 | ≥15 | 15 digits | pass |
| df within groups | 180 | 180 | ≥15 | 15 digits | pass |
| SS between groups | 1.68 | 1.6801562694 | 4.0 | 3.5 digits | pass |
| SS within groups | 1.8 | 1.80009783733 | 4.3 | 3.5 digits | pass |
| MS between groups | 0.21 | 0.210019533675 | 4.0 | 3.5 digits | pass |
| MS within groups | 0.01 | 0.0100005435407 | 4.3 | 3.5 digits | pass |
| F | 21 | 21.0008118878 | 4.4 | 3.5 digits | pass |
| R² | 0.48275862069 | 0.482768274348 | 4.7 | 3.5 digits | pass |

**StRD ANOVA: SmLs08** — certified (NIST). Reference: NIST Statistical Reference Datasets, analysis of variance, SmLs08 (data/SmLs08.dat).
  The values share 13 leading digits and a double-precision number holds 15–17: exact arithmetic on the numbers as stored agrees with the certified F to only about 4 digits, so no program that reads them as ordinary numbers can do much better.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| df between groups | 8 | 8 | ≥15 | 15 digits | pass |
| df within groups | 1800 | 1800 | ≥15 | 15 digits | pass |
| SS between groups | 16.08 | 16.0819142842 | 3.9 | 3.5 digits | pass |
| SS within groups | 18 | 18.0009782463 | 4.3 | 3.5 digits | pass |
| MS between groups | 2.01 | 2.01023928553 | 3.9 | 3.5 digits | pass |
| MS within groups | 0.01 | 0.0100005434701 | 4.3 | 3.5 digits | pass |
| F | 201 | 201.013004096 | 4.2 | 3.5 digits | pass |
| R² | 0.471830985915 | 0.471847108335 | 4.5 | 3.5 digits | pass |

**StRD ANOVA: SmLs09** — certified (NIST). Reference: NIST Statistical Reference Datasets, analysis of variance, SmLs09 (data/SmLs09.dat).
  The values share 13 leading digits and a double-precision number holds 15–17: exact arithmetic on the numbers as stored agrees with the certified F to only about 4 digits, so no program that reads them as ordinary numbers can do much better.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| df between groups | 8 | 8 | ≥15 | 15 digits | pass |
| df within groups | 18000 | 18000 | ≥15 | 15 digits | pass |
| SS between groups | 160.08 | 160.099494436 | 3.9 | 3.5 digits | pass |
| SS within groups | 180 | 180.009782329 | 4.3 | 3.5 digits | pass |
| MS between groups | 20.01 | 20.0124368045 | 3.9 | 3.5 digits | pass |
| MS within groups | 0.01 | 0.0100005434627 | 4.3 | 3.5 digits | pass |
| F | 2001 | 2001.13492622 | 4.2 | 3.5 digits | pass |
| R² | 0.470712773465 | 0.470729572444 | 4.4 | 3.5 digits | pass |

**Same data in another unit (×10⁻⁹ and ×10⁹):** pass. 146 unit-free statistics (P values, test statistics, ratios) compared to 4 significant digits.

### Kruskal–Wallis test

**Kruskal–Wallis test and Dunn's comparisons (with ties)** — independent implementation. Reference: SciPy kruskal, scikit-posthocs posthoc_dunn; R data set airquality (Ozone by month).

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| H | 29.2665763061 | 29.2665763061 | 14.9 | 11 digits | pass |
| P | 6.90071411855e-06 | 6.90071411855e-06 | ≥15 | 9 digits | pass |
| Dunn m5 vs m6: adjusted P | 1 | 1 | ≥15 | 9 digits | pass |
| Dunn m5 vs m7: adjusted P | 9.89429615e-05 | 9.89429615e-05 | ≥15 | 9 digits | pass |
| Dunn m5 vs m8: adjusted P | 0.000358349614331 | 0.000358349614331 | ≥15 | 9 digits | pass |
| Dunn m5 vs m9: adjusted P | 1 | 1 | ≥15 | 9 digits | pass |
| Dunn m6 vs m7: adjusted P | 0.248190194704 | 0.248190194704 | ≥15 | 9 digits | pass |
| Dunn m6 vs m8: adjusted P | 0.41486420725 | 0.41486420725 | ≥15 | 9 digits | pass |
| Dunn m6 vs m9: adjusted P | 1 | 1 | ≥15 | 9 digits | pass |
| Dunn m7 vs m8: adjusted P | 1 | 1 | ≥15 | 9 digits | pass |
| Dunn m7 vs m9: adjusted P | 0.0129448721645 | 0.0129448721645 | ≥15 | 9 digits | pass |
| Dunn m8 vs m9: adjusted P | 0.0346868316115 | 0.0346868316115 | ≥15 | 9 digits | pass |

**Same data in another unit (×10⁻⁹ and ×10⁹):** pass. 24 unit-free statistics (P values, test statistics, ratios) compared to 4 significant digits.

### Repeated-measures one-way ANOVA

**Repeated-measures one-way ANOVA with Greenhouse–Geisser correction** — independent implementation. Reference: statsmodels AnovaRM; sphericity epsilons written out in NumPy; R data set attitude.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| F | 55.8213680533 | 55.8213680533 | ≥15 | 10 digits | pass |
| Greenhouse–Geisser ε | 0.750872687933 | 0.750872687933 | ≥15 | 9 digits | pass |
| Huynh–Feldt ε | 0.817258078696 | 0.817258078696 | ≥15 | 6 digits | pass |
| P (Greenhouse–Geisser) | 9.3736034605e-16 | 9.3736034605e-16 | 13.7 | 8 digits | pass |
| P (sphericity assumed) | 3.2464585614e-20 | 3.2464585614e-20 | 13.5 | 8 digits | pass |

**Same data in another unit (×10⁻⁹ and ×10⁹):** pass. 120 unit-free statistics (P values, test statistics, ratios) compared to 4 significant digits.

### Friedman test

**Friedman test** — independent implementation. Reference: SciPy friedmanchisquare; R data set warpbreaks arranged in blocks.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Chi-square | 38.8144329897 | 38.8144329897 | 14.8 | 11 digits | pass |
| P | 1.90009435976e-08 | 1.90009435976e-08 | 13.7 | 9 digits | pass |
| Kendall's W | 0.431271477663 | 0.431271477663 | 14.8 | 11 digits | pass |
| Dunn rating vs complaints: z | -0.45 | -0.45 | ≥15 | 11 digits | pass |
| Dunn rating vs complaints: adjusted P | 1 | 1 | ≥15 | 9 digits | pass |

**Same data in another unit (×10⁻⁹ and ×10⁹):** pass. 26 unit-free statistics (P values, test statistics, ratios) compared to 4 significant digits.

### Two-way / N-way ANOVA

**Two-way ANOVA, balanced** — independent implementation. Reference: statsmodels anova_lm; R data set warpbreaks.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| type III: SS wool | 450.666666667 | 450.666666667 | 14.5 | 9 digits | pass |
| type III: F wool | 3.76528836112 | 3.76528836112 | 14.3 | 9 digits | pass |
| type III: P wool | 0.0582129759596 | 0.0582129759596 | 14.1 | 7 digits | pass |
| type III: SS tension | 2034.25925926 | 2034.25925926 | ≥15 | 9 digits | pass |
| type III: F tension | 8.49804664836 | 8.49804664836 | ≥15 | 9 digits | pass |
| type III: P tension | 0.000692620936713 | 0.000692620936713 | 14.9 | 7 digits | pass |
| type III: SS wool × tension | 1002.77777778 | 1002.77777778 | 14.7 | 9 digits | pass |
| type III: F wool × tension | 4.18906896685 | 4.18906896685 | ≥15 | 9 digits | pass |
| type III: P wool × tension | 0.0210441907279 | 0.0210441907279 | 14.6 | 7 digits | pass |
| type III: SS Residual | 5745.11111111 | 5745.11111111 | ≥15 | 9 digits | pass |

**Two-way ANOVA, unbalanced, type III and type II sums of squares** — independent implementation. Reference: statsmodels anova_lm; R data set warpbreaks with rows removed.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| type III: SS wool | 538.411489807 | 538.411489807 | 14.9 | 9 digits | pass |
| type III: F wool | 4.50500641203 | 4.50500641203 | 14.7 | 9 digits | pass |
| type III: P wool | 0.0398816892784 | 0.0398816892784 | 14.2 | 7 digits | pass |
| type III: SS tension | 2257.46409182 | 2257.46409182 | 14.7 | 9 digits | pass |
| type III: F tension | 9.44434730787 | 9.44434730787 | 14.4 | 9 digits | pass |
| type III: P tension | 0.000423155217876 | 0.000423155217876 | 13.6 | 7 digits | pass |
| type III: SS wool × tension | 1009.92594524 | 1009.92594524 | ≥15 | 9 digits | pass |
| type III: F wool × tension | 4.22513537055 | 4.22513537055 | 14.4 | 9 digits | pass |
| type III: P wool × tension | 0.021459087554 | 0.021459087554 | 13.8 | 7 digits | pass |
| type III: SS Residual | 4900.07539683 | 4900.07539683 | 14.8 | 9 digits | pass |
| type II: SS wool | 392.071056122 | 392.071056122 | 14.3 | 9 digits | pass |
| type II: F wool | 3.28054407314 | 3.28054407314 | 14.3 | 9 digits | pass |
| type II: P wool | 0.0774363277044 | 0.0774363277044 | 14.1 | 7 digits | pass |
| type II: SS tension | 2114.71320339 | 2114.71320339 | 14.4 | 9 digits | pass |
| type II: F tension | 8.84713339258 | 8.84713339258 | 14.5 | 9 digits | pass |
| type II: P tension | 0.000639525089436 | 0.000639525089436 | 13.7 | 7 digits | pass |
| type II: SS wool × tension | 1009.92594524 | 1009.92594524 | ≥15 | 9 digits | pass |
| type II: F wool × tension | 4.22513537055 | 4.22513537055 | 14.4 | 9 digits | pass |
| type II: P wool × tension | 0.021459087554 | 0.021459087554 | 13.8 | 7 digits | pass |
| type II: SS Residual | 4900.07539683 | 4900.07539683 | 14.8 | 9 digits | pass |

**Three-way ANOVA** — independent implementation. Reference: statsmodels anova_lm; R data set npk.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| type III: SS N | 189.281666667 | 189.281666667 | 14.9 | 9 digits | pass |
| type III: F N | 6.16076054084 | 6.16076054084 | 14.9 | 9 digits | pass |
| type III: P N | 0.0245421094143 | 0.0245421094143 | 14.4 | 7 digits | pass |
| type III: SS P | 8.40166666667 | 8.40166666667 | 14.6 | 9 digits | pass |
| type III: F P | 0.273458372323 | 0.273458372323 | 14.7 | 9 digits | pass |
| type III: P P | 0.60818750101 | 0.60818750101 | 15.0 | 7 digits | pass |
| type III: SS K | 95.2016666667 | 95.2016666667 | 14.4 | 9 digits | pass |
| type III: F K | 3.09863433554 | 3.09863433554 | 14.6 | 9 digits | pass |
| type III: P K | 0.0974576803102 | 0.0974576803102 | 14.4 | 7 digits | pass |
| type III: SS N × P | 21.2816666667 | 21.2816666667 | 14.0 | 9 digits | pass |
| type III: F N × P | 0.692678031382 | 0.692678031382 | 14.1 | 9 digits | pass |
| type III: P N × P | 0.417504736738 | 0.417504736738 | 14.3 | 7 digits | pass |
| type III: SS N × K | 33.135 | 33.135 | 14.1 | 9 digits | pass |
| type III: F N × K | 1.07848163066 | 1.07848163066 | 14.1 | 9 digits | pass |
| type III: P N × K | 0.314477857658 | 0.314477857658 | 14.1 | 7 digits | pass |
| type III: SS P × K | 0.481666666667 | 0.481666666667 | 14.5 | 9 digits | pass |
| type III: F P × K | 0.0156773397345 | 0.0156773397345 | 14.4 | 9 digits | pass |
| type III: P P × K | 0.901917664764 | 0.901917664764 | ≥15 | 7 digits | pass |
| type III: SS N × P × K | 37.0016666667 | 37.0016666667 | 14.6 | 9 digits | pass |
| type III: F N × P × K | 1.20433432334 | 1.20433432334 | 14.9 | 9 digits | pass |
| type III: P N × P × K | 0.288698985559 | 0.288698985559 | ≥15 | 7 digits | pass |
| type III: SS Residual | 491.58 | 491.58 | ≥15 | 9 digits | pass |

**Two-way ANOVA from mean, SD and N** — independent implementation. Reference: statsmodels anova_lm on the raw values; R data set warpbreaks.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| F wool | 3.76528836112 | 3.76528836112 | 14.6 | 9 digits | pass |
| F tension | 8.49804664836 | 8.49804664836 | 14.8 | 9 digits | pass |
| F wool × tension | 4.18906896685 | 4.18906896685 | ≥15 | 9 digits | pass |

**Two-way ANOVA follow-up comparisons (Tukey on main effects, simple effects)** — independent implementation. Reference: written out in NumPy with SciPy's studentized range distribution; R data set warpbreaks.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| tension L − M: difference | 10 | 10 | ≥15 | 11 digits | pass |
| tension L − M: SE | 3.64676134574 | 3.64676134574 | 14.8 | 10 digits | pass |
| tension L − M: Tukey P | 0.0228553984065 | 0.0228553984021 | 9.7 | 4 digits | pass |
| tension L − H: difference | 14.7222222222 | 14.7222222222 | 14.9 | 11 digits | pass |
| tension L − H: SE | 3.64676134574 | 3.64676134574 | 14.8 | 10 digits | pass |
| tension L − H: Tukey P | 0.000559539224895 | 0.000559539221794 | 8.3 | 4 digits | pass |
| tension M − H: difference | 4.72222222222 | 4.72222222222 | ≥15 | 11 digits | pass |
| tension M − H: SE | 3.64676134574 | 3.64676134574 | 14.8 | 10 digits | pass |
| tension M − H: Tukey P | 0.404944196251 | 0.40494419625 | 11.5 | 4 digits | pass |
| wool A, L − M: difference | 20.5555555556 | 20.5555555556 | 14.7 | 11 digits | pass |
| wool A, L − M: Tukey P | 0.000657274461951 | 0.00065727445921 | 8.4 | 4 digits | pass |
| wool A, L − H: difference | 20 | 20 | ≥15 | 11 digits | pass |
| wool A, L − H: Tukey P | 0.000918548493292 | 0.000918548490392 | 8.5 | 4 digits | pass |
| wool A, M − H: difference | -0.555555555556 | -0.555555555556 | 13.8 | 11 digits | pass |
| wool A, M − H: Tukey P | 0.993623772208 | 0.993623772208 | 13.9 | 4 digits | pass |
| wool B, L − M: difference | -0.555555555556 | -0.555555555556 | 13.8 | 11 digits | pass |
| wool B, L − M: Tukey P | 0.993623772208 | 0.993623772208 | 13.9 | 4 digits | pass |
| wool B, L − H: difference | 9.44444444444 | 9.44444444444 | ≥15 | 11 digits | pass |
| wool B, L − H: Tukey P | 0.170351791508 | 0.170351791506 | 10.8 | 4 digits | pass |
| wool B, M − H: difference | 10 | 10 | 15.0 | 11 digits | pass |
| wool B, M − H: Tukey P | 0.13885702542 | 0.138857025417 | 10.7 | 4 digits | pass |
| Cell mean A L | 44.5555555556 | 44.5555555556 | ≥15 | 11 digits | pass |
| Cell SE A L | 3.64676134574 | 3.64676134574 | 14.8 | 10 digits | pass |
| Cell mean A M | 24 | 24 | ≥15 | 11 digits | pass |
| Cell SE A M | 3.64676134574 | 3.64676134574 | 14.8 | 10 digits | pass |
| Cell mean A H | 24.5555555556 | 24.5555555556 | 14.8 | 11 digits | pass |
| Cell SE A H | 3.64676134574 | 3.64676134574 | 14.8 | 10 digits | pass |
| Cell mean B L | 28.2222222222 | 28.2222222222 | ≥15 | 11 digits | pass |
| Cell SE B L | 3.64676134574 | 3.64676134574 | 14.8 | 10 digits | pass |
| Cell mean B M | 28.7777777778 | 28.7777777778 | ≥15 | 11 digits | pass |
| Cell SE B M | 3.64676134574 | 3.64676134574 | 14.8 | 10 digits | pass |
| Cell mean B H | 18.7777777778 | 18.7777777778 | 14.9 | 11 digits | pass |
| Cell SE B H | 3.64676134574 | 3.64676134574 | 14.8 | 10 digits | pass |

**Analysis of covariance (one factor and one covariate)** — independent implementation. Reference: statsmodels anova_lm, type III; R data set ToothGrowth.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| SS supp | 205.35 | 205.35 | 14.2 | 10 digits | pass |
| F supp | 11.4467677447 | 11.4467677447 | 14.3 | 10 digits | pass |
| P supp | 0.001300662474 | 0.001300662474 | 13.8 | 8 digits | pass |
| SS dose | 2224.30429762 | 2224.30429762 | 14.8 | 10 digits | pass |
| F dose | 123.988773744 | 123.988773744 | 14.8 | 10 digits | pass |
| P dose | 6.31351904532e-16 | 6.31351904532e-16 | 14.7 | 8 digits | pass |
| SS Residual | 1022.55503571 | 1022.55503571 | 14.3 | 10 digits | pass |

**Same data in another unit (×10⁻⁹ and ×10⁹):** pass. 154 unit-free statistics (P values, test statistics, ratios) compared to 4 significant digits.

### Repeated-measures / mixed ANOVA (two-way and beyond)

**Two-way repeated-measures ANOVA (both factors within subjects)** — independent implementation. Reference: statsmodels AnovaRM; R data set CO2-style complete design generated from attitude.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| F time | 6.73520301182 | 6.73520301182 | 14.0 | 9 digits | pass |
| P time | 0.0146782414367 | 0.0146782414367 | 13.5 | 7 digits | pass |
| error df time | 29 | 29 | ≥15 | 9 digits | pass |
| F dose | 5.32430273514 | 5.32430273514 | 15.0 | 9 digits | pass |
| P dose | 0.00753515084757 | 0.00753515084757 | 14.2 | 7 digits | pass |
| error df dose | 58 | 58 | ≥15 | 9 digits | pass |
| F time × dose | 65.7170901278 | 65.7170901278 | 14.8 | 9 digits | pass |
| P time × dose | 1.2391385468e-15 | 1.2391385468e-15 | 13.6 | 7 digits | pass |
| error df time × dose | 58 | 58 | ≥15 | 9 digits | pass |

**Mixed design: one between-subjects and one within-subjects factor** — independent implementation. Reference: R aov() with an Error stratum (a different code path from the app's); R data set ChickWeight (balanced part).

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| F diet | 2.54727332895 | 2.54727332895 | 14.4 | 9 digits | pass |
| P diet | 0.0732955695645 | 0.0732955695645 | 13.8 | 7 digits | pass |
| error df diet | 32 | 32 | ≥15 | 12 digits | pass |
| F time | 276.578405986 | 276.578405986 | ≥15 | 9 digits | pass |
| P time | 3.19964874928e-32 | 3.19964874928e-32 | 13.8 | 7 digits | pass |
| error df time | 64 | 64 | ≥15 | 12 digits | pass |
| F diet × time | 2.22559295382 | 2.22559295382 | 14.4 | 9 digits | pass |
| P diet × time | 0.0517486551266 | 0.0517486551266 | 14.1 | 7 digits | pass |
| error df diet × time | 64 | 64 | ≥15 | 12 digits | pass |

**Same data in another unit (×10⁻⁹ and ×10⁹):** pass. 164 unit-free statistics (P values, test statistics, ratios) compared to 4 significant digits.

### Linear mixed-effects model

**Random-intercept model (sleep deprivation study)** — independent implementation. Reference: statsmodels MixedLM (REML); lme4 data set sleepstudy.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Estimate Intercept | 251.405104848 | 251.405104848 | 14.3 | 6 digits | pass |
| SE Intercept — two iterative optimisers | 9.74686524395 | 9.74671626921 | 4.8 | 4 digits | pass |
| Estimate Days | 10.4672859596 | 10.4672859596 | 14.4 | 6 digits | pass |
| SE Days — two iterative optimisers | 0.804219897644 | 0.804221428945 | 5.7 | 4 digits | pass |
| Between-subject variance — two iterative optimisers | 1378.23205026 | 1378.17851381 | 4.4 | 3 digits | pass |
| Residual variance | 960.452920994 | 960.45657856 | 5.4 | 3 digits | pass |

**Random intercept and slope (sleep deprivation study)** — independent implementation. Reference: R nlme::lme (a different fitting engine from the app's lme4); lme4 data set sleepstudy.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Fixed estimate (worst of 2) | 251.405104848 | 251.405104848 | ≥15 | 7 digits | pass |
| Fixed SE (worst of 2) | 6.82451602451 | 6.82459669495 | 4.9 | 4 digits | pass |
| Intercept variance — two iterative optimisers | 612.07951113 | 612.100158025 | 4.5 | 3 digits | pass |
| Slope variance | 35.0713017931 | 35.0717144509 | 4.9 | 3 digits | pass |
| Correlation | 0.0655638347149 | 0.0655512382381 | 3.7 | 3 digits | pass |
| Residual variance | 654.942403528 | 654.94000826 | 5.4 | 4 digits | pass |
| REML log-likelihood | -871.814135981 | -871.81413598 | 12.2 | 8 digits | pass |

**Same data in another unit (×10⁻⁹ and ×10⁹):** pass. 54 unit-free statistics (P values, test statistics, ratios) compared to 4 significant digits.

### Nested t test / nested one-way ANOVA

**Nested t test and nested one-way ANOVA (balanced)** — independent implementation. Reference: SciPy t test and F test on the subgroup means; R data set PlantGrowth split into subgroups.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| F | 11.6159055229 | 11.6159055229 | 15.0 | 8 digits | pass |
| P | 0.00864742059771 | 0.00864742059771 | 14.6 | 6 digits | pass |
| t | 1.69879246362 | 1.69879246362 | ≥15 | 7 digits | pass |
| P | 0.164587689787 | 0.164587689787 | 14.7 | 5 digits | pass |

**Same data in another unit (×10⁻⁹ and ×10⁹):** pass. 14 unit-free statistics (P values, test statistics, ratios) compared to 4 significant digits.

### Correlation

**Pearson, Spearman and Kendall correlation** — independent implementation. Reference: R cor.test; R data set mtcars.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Pearson r | -0.867659376517 | -0.867659376517 | ≥15 | 12 digits | pass |
| Pearson P | 1.29395870135e-10 | 1.29395870135e-10 | 14.3 | 9 digits | pass |
| Pearson CI lower | -0.933826413285 | -0.933826413285 | ≥15 | 9 digits | pass |
| Pearson CI upper | -0.74408719646 | -0.74408719646 | ≥15 | 9 digits | pass |
| Spearman ρ (small n) | 0.857142857143 | 0.857142857143 | ≥15 | 12 digits | pass |
| Spearman exact P | 0.0107142857143 | 0.0107142857143 | 14.9 | 9 digits | pass |
| Kendall τ | 0.714285714286 | 0.714285714286 | ≥15 | 12 digits | pass |
| Kendall exact P | 0.0141369047619 | 0.0141369047619 | 14.4 | 9 digits | pass |
| Spearman ρ (ties) | -0.88642203327 | -0.88642203327 | ≥15 | 12 digits | pass |
| Spearman P (ties) | 1.48759485813e-11 | 1.48759485813e-11 | 13.4 | 9 digits | pass |

**Same data in another unit (×10⁻⁹ and ×10⁹):** pass. 6 unit-free statistics (P values, test statistics, ratios) compared to 4 significant digits.

### Simple linear regression

**StRD linear regression: Norris** — certified (NIST). Reference: NIST Statistical Reference Datasets, Norris (data/Norris.dat).

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Intercept | -0.262323073774 | -0.262323073774 | 13.3 | 11 digits | pass |
| Slope | 1.00211681802 | 1.00211681802 | 14.4 | 13 digits | pass |
| SE of intercept | 0.232818234301 | 0.232818234301 | 13.9 | 11 digits | pass |
| SE of slope | 0.0004297968482 | 0.0004297968482 | 14.0 | 11 digits | pass |
| Residual SD | 0.884796396144 | 0.884796396144 | 14.0 | 11 digits | pass |
| R² | 0.999993745884 | 0.999993745884 | ≥15 | 13 digits | pass |
| F | 5436385.5408 | 5436385.5408 | 13.7 | 11 digits | pass |

**StRD linear regression through the origin: NoInt1** — certified (NIST). Reference: NIST Statistical Reference Datasets, NoInt1 (data/NoInt1.json).

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Slope | 2.07438016529 | 2.07438016529 | 14.7 | 13 digits | pass |
| SE of slope | 0.0165289256198 | 0.0165289256198 | ≥15 | 12 digits | pass |
| R² (uncentred) | 0.999365492299 | 0.999365492299 | ≥15 | 13 digits | pass |
| Residual sum of squares | 127.272727273 | 127.272727273 | ≥15 | 12 digits | pass |

**StRD linear regression through the origin: NoInt2** — certified (NIST). Reference: NIST Statistical Reference Datasets, NoInt2 (data/NoInt2.json).

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Slope | 0.727272727273 | 0.727272727273 | ≥15 | 13 digits | pass |
| SE of slope | 0.0420827318078 | 0.0420827318078 | ≥15 | 12 digits | pass |
| R² (uncentred) | 0.993348115299 | 0.993348115299 | ≥15 | 13 digits | pass |
| Residual sum of squares | 0.272727272727 | 0.272727272727 | 14.1 | 12 digits | pass |

**Simple linear regression and comparison of lines** — independent implementation. Reference: R lm, predict and anova; R data sets ToothGrowth and iris.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Intercept | 7.4225 | 7.4225 | 14.9 | 11 digits | pass |
| Slope | 9.76357142857 | 9.76357142857 | ≥15 | 11 digits | pass |
| SE of intercept | 1.26008263056 | 1.26008263056 | 14.6 | 11 digits | pass |
| SE of slope | 0.952532934815 | 0.952532934815 | ≥15 | 11 digits | pass |
| Intercept CI lower | 4.90017056694 | 4.90017056694 | 14.5 | 10 digits | pass |
| Slope CI upper | 11.6702732584 | 11.6702732584 | 14.9 | 10 digits | pass |
| R² | 0.644313273863 | 0.644313273863 | ≥15 | 11 digits | pass |
| Sy.x | 4.60117120719 | 4.60117120719 | ≥15 | 11 digits | pass |
| At dose 1.5: y | 22.0678571429 | 22.0678571429 | 14.7 | 10 digits | pass |
| At dose 1.5: lo | 20.7196153493 | 20.7196153493 | 14.8 | 10 digits | pass |
| At dose 1.5: hi | 23.4160989364 | 23.4160989364 | 14.7 | 10 digits | pass |
| At dose 1.5: plo | 12.7594541549 | 12.7594541549 | 14.5 | 10 digits | pass |
| At dose 1.5: phi | 31.3762601308 | 31.3762601308 | 14.9 | 10 digits | pass |
| Equal slopes: F | 0.774834921612 | 0.774834921612 | 13.8 | 9 digits | pass |
| Equal slopes: P | 0.380923767724 | 0.380923767724 | 14.1 | 8 digits | pass |
| Equal intercepts: F | 0.218418479219 | 0.218418479219 | 13.0 | 9 digits | pass |
| Equal intercepts: P | 0.641295801623 | 0.641295801623 | 13.6 | 8 digits | pass |

**Same data in another unit (×10⁻⁹ and ×10⁹):** pass. 58 unit-free statistics (P values, test statistics, ratios) compared to 4 significant digits.

### Deming regression

**Deming regression** — independent implementation. Reference: orthogonal distance regression (SciPy ODR) and R prcomp, jackknife by refitting; R data set women.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Slope (equal variances) | 1.27629014 | 1.27629014 | ≥15 | 9 digits | pass |
| Intercept (equal variances) | -8.90986815599 | -8.90986815599 | ≥15 | 9 digits | pass |
| Jackknife SE of slope | 0.161474487278 | 0.161474487278 | 14.9 | 8 digits | pass |
| Jackknife SE of intercept | 2.3763286111 | 2.3763286111 | ≥15 | 8 digits | pass |
| Slope (variance ratio 4) | 1.09480919157 | 1.09480918657 | 8.3 | 6 digits | pass |
| Intercept (variance ratio 4) | -6.11506152176 | -6.11506147315 | 8.1 | 5 digits | pass |

**Same data in another unit (×10⁻⁹ and ×10⁹):** pass. 6 unit-free statistics (P values, test statistics, ratios) compared to 4 significant digits.

### Meta-analysis (fixed and random effects)

**Fixed-effect, random-effects and Hartung–Knapp results of metafor** — published worked example. Reference: Input data and output of the R package metafor shipped with statsmodels (statsmodels/stats/tests/results/results_meta.py).

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| DerSimonian–Laird: estimate | 62.3901386045 | 62.3901386045 | ≥15 | 11 digits | pass |
| DerSimonian–Laird: CI lower | 61.9084781059 | 61.9084781059 | 13.9 | 11 digits | pass |
| DerSimonian–Laird: CI upper | 62.871799103 | 62.871799103 | 13.8 | 11 digits | pass |
| DerSimonian–Laird: z or t | 253.876797076 | 253.876797076 | 11.8 | 11 digits | pass |
| Hartung–Knapp: estimate | 62.3901386045 | 62.3901386045 | ≥15 | 11 digits | pass |
| Hartung–Knapp: CI lower | 61.7103837981 | 61.7103837981 | 14.1 | 11 digits | pass |
| Hartung–Knapp: CI upper | 63.0698934108 | 63.0698934108 | 14.0 | 11 digits | pass |
| Hartung–Knapp: z or t | 211.652666908 | 211.652666908 | 12.1 | 11 digits | pass |
| Common effect: estimate | 62.583397094 | 62.583397094 | ≥15 | 11 digits | pass |
| Common effect: CI lower | 62.3720233953 | 62.3720233953 | ≥15 | 11 digits | pass |
| Common effect: CI upper | 62.7947707927 | 62.7947707927 | ≥15 | 11 digits | pass |
| Common effect: z or t | 580.304953312 | 580.304953312 | ≥15 | 11 digits | pass |
| Cochran's Q | 24.8018977418 | 24.8018977417 | 11.5 | 11 digits | pass |
| τ² | 0.288049246974 | 0.288049246972 | 11.3 | 11 digits | pass |
| I² | 0.677444037417 | 0.677444037416 | 11.8 | 11 digits | pass |
| H² | 3.10023721773 | 3.10023721772 | 11.5 | 11 digits | pass |

**REML and DerSimonian–Laird estimates** — independent implementation. Reference: statsmodels combine_effects; the REML log-likelihood maximised in R; R data set of eight schools (Rubin 1981).

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| DL estimate | 16.6761115608 | 16.6761115608 | ≥15 | 10 digits | pass |
| DL τ² | 229.831893616 | 229.831893616 | ≥15 | 10 digits | pass |
| REML τ² | 237.847645863 | 237.847654829 | 7.4 | 5 digits | pass |
| REML estimate | 16.6928894508 | 16.6928894691 | 9.0 | 7 digits | pass |

**Same data in another unit (×10⁻⁹ and ×10⁹):** pass. 28 unit-free statistics (P values, test statistics, ratios) compared to 4 significant digits.

### Multiple linear regression

**StRD linear regression: Longley (six collinear predictors)** — certified (NIST). Reference: NIST Statistical Reference Datasets, Longley (data/Longley.json).

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Coefficient B (worst of 7) | 15.0618722714 | 15.0618722714 | 13.0 | 11 digits | pass |
| SE of B (worst of 7) | 0.226073200069 | 0.226073200069 | 14.1 | 12 digits | pass |
| Residual sum of squares | 836424.055506 | 836424.055506 | 14.0 | 11 digits | pass |
| R² (as displayed) | 0.9955 | 0.9955 | ≥15 | 15 digits | pass |

**StRD linear regression: Pontius (quadratic)** — certified (NIST). Reference: NIST Statistical Reference Datasets, Pontius (data/Pontius.json).

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Coefficient B (worst of 3) | 0.000673565789474 | 0.000673565789474 | 12.7 | 11 digits | pass |
| SE of B (worst of 3) | 4.86652849992e-17 | 4.86652849992e-17 | 13.2 | 11 digits | pass |
| Residual sum of squares | 1.55761768797e-06 | 1.55761768797e-06 | 12.9 | 11 digits | pass |

**StRD linear regression: Wampler3 (fifth-degree polynomial)** — certified (NIST). Reference: NIST Statistical Reference Datasets, Wampler3 (data/Wampler3.json).

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Coefficient B (worst of 6) | 1 | 1.00000000048 | 9.3 | 8 digits | pass |
| SE of B (worst of 6) | 2363.5517347 | 2363.5517347 | 13.6 | 11 digits | pass |
| Residual sum of squares | 83554268 | 83554268 | ≥15 | 11 digits | pass |
| R² (as displayed) | 1 | 1 | ≥15 | 15 digits | pass |

**StRD linear regression: Wampler4 (fifth-degree polynomial)** — certified (NIST). Reference: NIST Statistical Reference Datasets, Wampler4 (data/Wampler4.json).

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Coefficient B (worst of 6) | 1 | 0.999999966345 | 7.5 | 7 digits | pass |
| SE of B (worst of 6) | 236355.17347 | 236355.17347 | 13.6 | 11 digits | pass |
| Residual sum of squares | 835542680000 | 835542680000 | ≥15 | 11 digits | pass |
| R² (as displayed) | 0.9575 | 0.9575 | ≥15 | 15 digits | pass |

**StRD linear regression: Wampler1 (exact polynomial, no scatter)** — certified (NIST). Reference: NIST Statistical Reference Datasets, Wampler1 (data/Wampler1.json).

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| The app says why it declines | yes | yes | identical | identical | pass |

**StRD linear regression: Wampler2 (exact polynomial, no scatter)** — certified (NIST). Reference: NIST Statistical Reference Datasets, Wampler2 (data/Wampler2.json).

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| The app says why it declines | yes | yes | identical | identical | pass |

**StRD linear regression: Filip (tenth-degree polynomial)** — certified (NIST). Reference: NIST Statistical Reference Datasets, Filip (data/Filip.json).

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| The app gives no number rather than a wrong one | yes | yes | identical | identical | pass |

**Multiple regression with a categorical predictor and interaction** — independent implementation. Reference: statsmodels OLS and variance_inflation_factor; GVIF from determinants; R data set mtcars.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Coefficient (worst of 5) | -0.0231198091545 | -0.0231198091545 | 13.0 | 11 digits | pass |
| Standard error (worst of 5) | 2.81146832422 | 2.81146832422 | 14.2 | 11 digits | pass |
| P (worst of 5) | 0.0636126864018 | 0.0636126864019 | 12.4 | 8 digits | pass |
| Generalized VIF of wt | 2.58087651732 | 2.58087651732 | 15.0 | 9 digits | pass |
| Generalized VIF of hp | 3.49601426611 | 3.49601426611 | 14.9 | 9 digits | pass |
| Generalized VIF of cyl | 5.10581136966 | 5.10581136966 | ≥15 | 9 digits | pass |
| Interaction model coefficient (worst of 4) | 0.0278481483187 | 0.0278481483187 | 12.8 | 10 digits | pass |
| VIF of wt (model with interaction) | 10.3244176404 | 10.3244176404 | ≥15 | 9 digits | pass |

**Same data in another unit (×10⁻⁹ and ×10⁹):** pass. 60 unit-free statistics (P values, test statistics, ratios) compared to 4 significant digits.

### Logistic regression

**Logistic regression with profile-likelihood intervals and ROC area** — independent implementation. Reference: statsmodels GLM; profile limits recomputed from its deviance; scikit-learn roc_auc_score; R data set infert.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Coefficient (worst of 3) | 0.418129395048 | 0.418129395048 | 13.5 | 7 digits | pass |
| Standard error (worst of 3) | 0.267709483688 | 0.267709465632 | 7.2 | 6 digits | pass |
| P (worst of 3) | 1.77634934791e-10 | 1.77634435731e-10 | 5.6 | 5 digits | pass |
| Profile CI lower, spontaneous | 0.793934088544 | 0.793944944384 | 4.9 | 3 digits | pass |
| Profile CI upper, spontaneous | 1.62656925439 | 1.62658302807 | 5.1 | 3 digits | pass |
| Odds ratio, spontaneous | 3.31085026913 | 3.31085026913 | 13.6 | 7 digits | pass |
| Profile CI lower, induced | 0.0158670856788 | 0.0158628149941 | 3.6 | 3 digits | pass |
| Profile CI upper, induced | 0.825236522345 | 0.825247590599 | 4.9 | 3 digits | pass |
| Odds ratio, induced | 1.51911722793 | 1.51911722793 | 13.9 | 7 digits | pass |
| Area under ROC curve | 0.7285505659 | 0.7285505659 | ≥15 | 9 digits | pass |
| Log-likelihood | -139.805989417 | -139.805989417 | ≥15 | 9 digits | pass |

**Same data in another unit (×10⁻⁹ and ×10⁹):** pass. 20 unit-free statistics (P values, test statistics, ratios) compared to 4 significant digits.

### Poisson / negative-binomial regression (counts)

**Poisson and negative-binomial regression of counts** — independent implementation. Reference: statsmodels GLM (Poisson) and NegativeBinomial; R data set warpbreaks.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Poisson coefficient Intercept | 3.69196314494 | 3.69196314495 | 11.5 | 7 digits | pass |
| Poisson SE Intercept — the app's (R glm's) standard errors use the weights of the last but one iteration | 0.0454107943428 | 0.0454106925992 | 5.6 | 5 digits | pass |
| Poisson coefficient wool [B] | -0.205988442639 | -0.205988442649 | 10.3 | 7 digits | pass |
| Poisson SE wool [B] — the app's (R glm's) standard errors use the weights of the last but one iteration | 0.0515712427837 | 0.0515711686464 | 5.8 | 5 digits | pass |
| Poisson coefficient tension [M] | -0.321320431601 | -0.3213204316 | 11.9 | 7 digits | pass |
| Poisson SE tension [M] — the app's (R glm's) standard errors use the weights of the last but one iteration | 0.0602659166955 | 0.0602658019343 | 5.7 | 5 digits | pass |
| Poisson coefficient tension [H] | -0.518488496512 | -0.518488496517 | 11.0 | 7 digits | pass |
| Poisson SE tension [H] — the app's (R glm's) standard errors use the weights of the last but one iteration | 0.0639595193959 | 0.0639594433127 | 5.9 | 5 digits | pass |
| Residual deviance | 210.391888762 | 210.391888762 | ≥15 | 8 digits | pass |
| Pearson chi-square | 213.076094198 | 213.076094196 | 11.1 | 8 digits | pass |
| Negative-binomial coefficient Intercept — two iterative optimisers | 3.67335456658 | 3.67335456662 | 11.0 | 4 digits | pass |
| Negative-binomial coefficient wool [B] — two iterative optimisers | -0.186211052351 | -0.18621105239 | 9.7 | 4 digits | pass |
| Negative-binomial coefficient tension [M] — two iterative optimisers | -0.299227238629 | -0.299227238668 | 9.9 | 4 digits | pass |
| Negative-binomial coefficient tension [H] — two iterative optimisers | -0.511395515191 | -0.511395515205 | 10.6 | 4 digits | pass |

**Same data in another unit (×10⁻⁹ and ×10⁹):** pass. 10 unit-free statistics (P values, test statistics, ratios) compared to 4 significant digits.

### Nonlinear regression (curve fit)

**StRD linear regression: Pontius with the built-in quadratic** — certified (NIST). Reference: NIST Statistical Reference Datasets, Pontius (data/Pontius.json).

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Coefficient B (worst of 3) | 0.000673565789474 | 0.000673565789474 | 12.7 | 10 digits | pass |
| SE of B (worst of 3) | 1.57817399982e-10 | 1.57817399982e-10 | 12.9 | 8 digits | pass |
| Residual sum of squares | 1.55761768797e-06 | 1.55761768797e-06 | 12.6 | 10 digits | pass |

**StRD nonlinear regression: Misra1a as “exp_assoc”** — certified (NIST). Reference: NIST Statistical Reference Datasets, Misra1a (data/Misra1a.dat).
  NIST difficulty: lower.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Plateau | 238.94212918 | 238.942129179 | 11.3 | 8 digits | pass |
| SE of Plateau | 2.7070075241 | 2.70700752414 | 10.8 | 7 digits | pass |
| K | 0.00055015643181 | 0.000550156431806 | 11.1 | 8 digits | pass |
| SE of K | 7.2668688436e-06 | 7.26686884362e-06 | 11.6 | 7 digits | pass |
| Residual sum of squares | 0.12455138894 | 0.124551388944 | 10.5 | 8 digits | pass |
| Residual standard deviation | 0.1018787633 | 0.101878763302 | 10.6 | 8 digits | pass |

**StRD nonlinear regression: BoxBOD as “exp_assoc”** — certified (NIST). Reference: NIST Statistical Reference Datasets, BoxBOD (data/BoxBOD.dat).
  NIST difficulty: higher.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Plateau | 213.80940889 | 213.80940889 | 11.7 | 8 digits | pass |
| SE of Plateau | 12.354515176 | 12.3545151765 | 10.4 | 7 digits | pass |
| K | 0.54723748542 | 0.547237485419 | 11.7 | 8 digits | pass |
| SE of K | 0.10455993237 | 0.10455993237 | 12.7 | 7 digits | pass |
| Residual sum of squares | 1168.0088766 | 1168.00887656 | 10.4 | 8 digits | pass |
| Residual standard deviation | 17.088072423 | 17.0880724232 | 11.1 | 8 digits | pass |

**StRD nonlinear regression: DanWood as “power”** — certified (NIST). Reference: NIST Statistical Reference Datasets, DanWood (data/DanWood.dat).
  NIST difficulty: lower.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| A | 0.76886226176 | 0.768862261766 | 11.1 | 8 digits | pass |
| SE of A | 0.01828197386 | 0.0182819738602 | 11.1 | 7 digits | pass |
| B | 3.8604055871 | 3.86040558707 | 11.2 | 8 digits | pass |
| SE of B | 0.051726610913 | 0.0517266109129 | 11.6 | 7 digits | pass |
| Residual sum of squares | 0.0043173084083 | 0.00431730840829 | 11.7 | 8 digits | pass |
| Residual standard deviation | 0.032853114039 | 0.0328531140392 | 11.2 | 8 digits | pass |

**StRD nonlinear regression: Misra1d as “michaelis_menten”** — certified (NIST). Reference: NIST Statistical Reference Datasets, Misra1d (data/Misra1d.dat).
  NIST difficulty: average. Km = 1/b2.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Vmax | 437.36970754 | 437.36970754 | 12.6 | 8 digits | pass |
| SE of Vmax | 3.6489174345 | 3.64891743452 | 11.2 | 7 digits | pass |
| Km | 3308.26501594 | 3308.26501594 | 12.8 | 8 digits | pass |
| SE of Km | 32.1053286908 | 32.1053286911 | 11.1 | 7 digits | pass |
| Residual sum of squares | 0.056419295283 | 0.0564192952826 | 11.2 | 8 digits | pass |
| Residual standard deviation | 0.068568272111 | 0.0685682721105 | 11.1 | 8 digits | pass |

**StRD nonlinear regression: Eckerle4 as “gaussian”** — certified (NIST). Reference: NIST Statistical Reference Datasets, Eckerle4 (data/Eckerle4.dat).
  NIST difficulty: higher. Amplitude = b1/b2.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Amplitude | 0.380153220069 | 0.380153220055 | 10.4 | 8 digits | pass |
| Mean | 451.54121844 | 451.541218436 | 11.1 | 8 digits | pass |
| SE of Mean | 0.046800518816 | 0.0468005188164 | 11.1 | 7 digits | pass |
| SD | 4.0888321754 | 4.08883217542 | 11.3 | 8 digits | pass |
| SE of SD | 0.046803020753 | 0.0468030207533 | 11.2 | 7 digits | pass |
| Residual sum of squares | 0.0014635887487 | 0.00146358874873 | 10.7 | 8 digits | pass |
| Residual standard deviation | 0.0067629245447 | 0.00676292454473 | 11.3 | 8 digits | pass |

**StRD nonlinear regression: Rat42 as “logistic_growth”** — certified (NIST). Reference: NIST Statistical Reference Datasets, Rat42 (data/Rat42.dat).
  NIST difficulty: higher. Y0 = b1/(1 + exp(b2)).

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| YM | 72.462237576 | 72.4622375756 | 11.2 | 8 digits | pass |
| SE of YM | 1.7340283401 | 1.73402834005 | 10.6 | 7 digits | pass |
| k | 0.067359200066 | 0.0673592000661 | 11.8 | 8 digits | pass |
| SE of k | 0.0034465663377 | 0.00344656633768 | 11.3 | 7 digits | pass |
| Y0 | 4.92627624122 | 4.92627624115 | 10.9 | 8 digits | pass |
| Residual sum of squares | 8.0565229338 | 8.05652293381 | 11.9 | 8 digits | pass |
| Residual standard deviation | 1.1587725499 | 1.15877254986 | 10.4 | 8 digits | pass |

**StRD nonlinear regression: Rat42 as “4pl_log”** — certified (NIST). Reference: NIST Statistical Reference Datasets, Rat42 (data/Rat42.dat).
  NIST difficulty: higher. The 4-parameter logistic with Bottom = 0 and X = x/ln 10.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Top | 72.462237576 | 72.4622375755 | 11.2 | 8 digits | pass |
| SE of Top | 1.7340283401 | 1.73402834005 | 10.5 | 7 digits | pass |
| HillSlope | 0.067359200066 | 0.0673592000662 | 11.6 | 8 digits | pass |
| SE of HillSlope | 0.0034465663377 | 0.00344656633768 | 11.4 | 7 digits | pass |
| LogEC50 | 16.879896492 | 16.879896492 | 11.9 | 8 digits | pass |
| Residual sum of squares | 8.0565229338 | 8.05652293381 | 11.9 | 8 digits | pass |
| Residual standard deviation | 1.1587725499 | 1.15877254986 | 10.4 | 8 digits | pass |

**StRD nonlinear regression: Rat43 as “5pl”** — certified (NIST). Reference: NIST Statistical Reference Datasets, Rat43 (data/Rat43.dat).
  NIST difficulty: higher. The 5-parameter logistic with Bottom = 0 and X = exp(x); S = 1/b4.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Top | 699.6415127 | 699.641512696 | 11.3 | 8 digits | pass |
| SE of Top | 16.302297817 | 16.3022978167 | 10.7 | 7 digits | pass |
| HillSlope | 0.75962938329 | 0.759629383294 | 11.3 | 8 digits | pass |
| SE of HillSlope | 0.19566123451 | 0.195661234509 | 11.2 | 7 digits | pass |
| S | 0.781709018375 | 0.78170901837 | 11.2 | 8 digits | pass |
| SE of S | 0.420182869766 | 0.42018286976 | 10.8 | 7 digits | pass |
| EC50 | 1039.99755462 | 1039.99755452 | 10.0 | 8 digits | pass |
| Residual sum of squares | 8786.404908 | 8786.40490796 | 11.4 | 8 digits | pass |
| Residual standard deviation | 28.262414662 | 28.2624146623 | 11.0 | 8 digits | pass |

**StRD nonlinear regression: MGH17 as “exp_decay2”** — certified (NIST). Reference: NIST Statistical Reference Datasets, MGH17 (data/MGH17.dat).
  NIST difficulty: average.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Plateau | 0.37541005211 | 0.375410052107 | 11.1 | 8 digits | pass |
| SE of Plateau | 0.0020723153551 | 0.00207231535515 | 10.6 | 7 digits | pass |
| SpanFast | -1.4646871366 | -1.46468713661 | 11.1 | 8 digits | pass |
| SE of SpanFast | 0.22175707739 | 0.221757077387 | 10.9 | 7 digits | pass |
| KFast | 0.022122699662 | 0.0221226996617 | 10.8 | 8 digits | pass |
| SE of KFast | 0.00089471996575 | 0.000894719965745 | 11.2 | 7 digits | pass |
| SpanSlow | 1.9358469127 | 1.93584691271 | 11.2 | 8 digits | pass |
| SE of SpanSlow | 0.22031669222 | 0.220316692224 | 10.8 | 7 digits | pass |
| KSlow | 0.01286753464 | 0.0128675346401 | 11.4 | 8 digits | pass |
| SE of KSlow | 0.00044861358114 | 0.000448613581142 | 11.4 | 7 digits | pass |
| Residual sum of squares | 5.4648946975e-05 | 5.46489469748e-05 | 11.5 | 8 digits | pass |
| Residual standard deviation | 0.0013970497866 | 0.0013970497866 | 11.9 | 8 digits | pass |

**StRD nonlinear regression: Chwirut1 as a typed equation** — certified (NIST). Reference: NIST Statistical Reference Datasets, Chwirut1 (data/Chwirut1.dat).
  NIST difficulty: lower.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| b1, start 1 | 0.1902781837 | 0.190278183696 | 10.7 | 8 digits | pass |
| SE of b1, start 1 | 0.021938557035 | 0.0219385570347 | 10.9 | 7 digits | pass |
| b2, start 1 | 0.0061314004477 | 0.00613140044771 | 11.8 | 8 digits | pass |
| SE of b2, start 1 | 0.00034500025051 | 0.000345000250505 | 10.9 | 7 digits | pass |
| b3, start 1 | 0.010530908399 | 0.0105309083989 | 11.2 | 8 digits | pass |
| SE of b3, start 1 | 0.00079281847748 | 0.000792818477479 | 11.8 | 7 digits | pass |
| Residual sum of squares, start 1 | 2384.4771393 | 2384.47713931 | 11.4 | 8 digits | pass |
| Residual standard deviation, start 1 | 3.361672132 | 3.36167213196 | 10.9 | 8 digits | pass |
| b1, start 2 | 0.1902781837 | 0.190278183696 | 10.7 | 8 digits | pass |
| SE of b1, start 2 | 0.021938557035 | 0.0219385570347 | 10.9 | 7 digits | pass |
| b2, start 2 | 0.0061314004477 | 0.00613140044771 | 11.8 | 8 digits | pass |
| SE of b2, start 2 | 0.00034500025051 | 0.000345000250505 | 10.9 | 7 digits | pass |
| b3, start 2 | 0.010530908399 | 0.0105309083989 | 11.2 | 8 digits | pass |
| SE of b3, start 2 | 0.00079281847748 | 0.000792818477479 | 11.8 | 7 digits | pass |
| Residual sum of squares, start 2 | 2384.4771393 | 2384.47713931 | 11.4 | 8 digits | pass |
| Residual standard deviation, start 2 | 3.361672132 | 3.36167213196 | 10.9 | 8 digits | pass |
| Residual sum of squares, automatic start | 2384.4771393 | 2384.47713931 | 11.4 | 8 digits | pass |
| Residual standard deviation, automatic start | 3.361672132 | 3.36167213196 | 10.9 | 8 digits | pass |

**StRD nonlinear regression: Chwirut2 as a typed equation** — certified (NIST). Reference: NIST Statistical Reference Datasets, Chwirut2 (data/Chwirut2.dat).
  NIST difficulty: lower.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| b1, start 1 | 0.16657666537 | 0.166576665368 | 10.9 | 8 digits | pass |
| SE of b1, start 1 | 0.03830328681 | 0.0383032868103 | 11.1 | 7 digits | pass |
| b2, start 1 | 0.0051653291286 | 0.00516532912857 | 11.3 | 8 digits | pass |
| SE of b2, start 1 | 0.00066621605126 | 0.000666216051264 | 11.2 | 7 digits | pass |
| b3, start 1 | 0.012150007096 | 0.0121500070958 | 10.9 | 8 digits | pass |
| SE of b3, start 1 | 0.0015304234767 | 0.00153042347669 | 11.0 | 7 digits | pass |
| Residual sum of squares, start 1 | 513.04802941 | 513.048029407 | 11.2 | 8 digits | pass |
| Residual standard deviation, start 1 | 3.171713304 | 3.17171330396 | 10.9 | 8 digits | pass |
| b1, start 2 | 0.16657666537 | 0.166576665368 | 10.9 | 8 digits | pass |
| SE of b1, start 2 | 0.03830328681 | 0.0383032868103 | 11.1 | 7 digits | pass |
| b2, start 2 | 0.0051653291286 | 0.00516532912857 | 11.3 | 8 digits | pass |
| SE of b2, start 2 | 0.00066621605126 | 0.000666216051264 | 11.2 | 7 digits | pass |
| b3, start 2 | 0.012150007096 | 0.0121500070958 | 10.9 | 8 digits | pass |
| SE of b3, start 2 | 0.0015304234767 | 0.00153042347669 | 11.0 | 7 digits | pass |
| Residual sum of squares, start 2 | 513.04802941 | 513.048029407 | 11.2 | 8 digits | pass |
| Residual standard deviation, start 2 | 3.171713304 | 3.17171330396 | 10.9 | 8 digits | pass |
| Residual sum of squares, automatic start | 513.04802941 | 513.048029407 | 11.2 | 8 digits | pass |
| Residual standard deviation, automatic start | 3.171713304 | 3.17171330396 | 10.9 | 8 digits | pass |

**StRD nonlinear regression: Lanczos1 as a typed equation** — certified (NIST). Reference: NIST Statistical Reference Datasets, Lanczos1 (data/Lanczos1.dat).
  NIST difficulty: average.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| b1, start 1 | 0.095100000027 | 0.0951000000274 | 11.3 | 8 digits | pass |
| SE of b1, start 1 | 5.3347304234e-11 | 5.33085551616e-11 | 3.1 | 2 digits | pass |
| b2, start 1 | 1.0000000001 | 1.00000000013 | 10.6 | 8 digits | pass |
| SE of b2, start 1 | 2.7473038179e-10 | 2.7453083005e-10 | 3.1 | 2 digits | pass |
| b3, start 1 | 0.86070000013 | 0.860700000134 | 11.3 | 8 digits | pass |
| SE of b3, start 1 | 1.3576062225e-10 | 1.35662011864e-10 | 3.1 | 2 digits | pass |
| b4, start 1 | 3.0000000002 | 3.00000000023 | 10.9 | 8 digits | pass |
| SE of b4, start 1 | 3.3308253069e-10 | 3.32840594582e-10 | 3.1 | 2 digits | pass |
| b5, start 1 | 1.5575999998 | 1.55759999984 | 10.6 | 8 digits | pass |
| SE of b5, start 1 | 1.8815731448e-10 | 1.880206455e-10 | 3.1 | 2 digits | pass |
| b6, start 1 | 5.0000000001 | 5.00000000011 | 11.6 | 8 digits | pass |
| SE of b6, start 1 | 1.1057500538e-10 | 1.10494688692e-10 | 3.1 | 2 digits | pass |
| Residual sum of squares, start 1 | 1.4307867721e-25 | 1.42870900916e-25 | 2.8 | 2 digits | pass |
| Residual standard deviation, start 1 | 8.9156129349e-14 | 8.90913703626e-14 | 3.1 | 2 digits | pass |
| b1, start 2 | 0.095100000027 | 0.0951000000274 | 11.3 | 8 digits | pass |
| SE of b1, start 2 | 5.3347304234e-11 | 5.33174777619e-11 | 3.3 | 2 digits | pass |
| b2, start 2 | 1.0000000001 | 1.00000000013 | 10.6 | 8 digits | pass |
| SE of b2, start 2 | 2.7473038179e-10 | 2.74576780064e-10 | 3.3 | 2 digits | pass |
| b3, start 2 | 0.86070000013 | 0.860700000134 | 11.3 | 8 digits | pass |
| SE of b3, start 2 | 1.3576062225e-10 | 1.35684718499e-10 | 3.3 | 2 digits | pass |
| b4, start 2 | 3.0000000002 | 3.00000000023 | 10.9 | 8 digits | pass |
| SE of b4, start 2 | 3.3308253069e-10 | 3.32896304282e-10 | 3.3 | 2 digits | pass |
| b5, start 2 | 1.5575999998 | 1.55759999984 | 10.6 | 8 digits | pass |
| SE of b5, start 2 | 1.8815731448e-10 | 1.88052115741e-10 | 3.3 | 2 digits | pass |
| b6, start 2 | 5.0000000001 | 5.00000000011 | 11.6 | 8 digits | pass |
| SE of b6, start 2 | 1.1057500538e-10 | 1.10513182909e-10 | 3.3 | 2 digits | pass |
| Residual sum of squares, start 2 | 1.4307867721e-25 | 1.42918731386e-25 | 3.0 | 2 digits | pass |
| Residual standard deviation, start 2 | 8.9156129349e-14 | 8.91062821659e-14 | 3.3 | 2 digits | pass |
| Residual sum of squares, automatic start | 1.4307867721e-25 | 1.42812126397e-25 | 2.7 | 2 digits | pass |
| Residual standard deviation, automatic start | 8.9156129349e-14 | 8.90730431839e-14 | 3.0 | 2 digits | pass |

**StRD nonlinear regression: Lanczos2 as a typed equation** — certified (NIST). Reference: NIST Statistical Reference Datasets, Lanczos2 (data/Lanczos2.dat).
  NIST difficulty: average.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| b1, start 1 | 0.096251029939 | 0.096251029939 | 12.3 | 8 digits | pass |
| SE of b1, start 1 | 0.00066770575477 | 0.000667705754735 | 10.3 | 7 digits | pass |
| b2, start 1 | 1.0057332849 | 1.00573328486 | 10.4 | 8 digits | pass |
| SE of b2, start 1 | 0.0033989646176 | 0.00339896461745 | 10.4 | 7 digits | pass |
| b3, start 1 | 0.86424689056 | 0.864246890555 | 11.3 | 8 digits | pass |
| SE of b3, start 1 | 0.0017185846685 | 0.00171858466841 | 10.3 | 7 digits | pass |
| b4, start 1 | 3.0078283915 | 3.00782839149 | 11.5 | 8 digits | pass |
| SE of b4, start 1 | 0.0041707005856 | 0.00417070058543 | 10.4 | 7 digits | pass |
| b5, start 1 | 1.5529016879 | 1.55290168787 | 10.7 | 8 digits | pass |
| SE of b5, start 1 | 0.0023744381417 | 0.00237443814156 | 10.2 | 7 digits | pass |
| b6, start 1 | 5.00287981 | 5.00287980998 | 11.5 | 8 digits | pass |
| SE of b6, start 1 | 0.0013958787284 | 0.00139587872836 | 10.6 | 7 digits | pass |
| Residual sum of squares, start 1 | 2.2299428125e-11 | 2.22994281229e-11 | 10.0 | 8 digits | pass |
| Residual standard deviation, start 1 | 1.1130395851e-06 | 1.11303958507e-06 | 10.6 | 8 digits | pass |
| b1, start 2 | 0.096251029939 | 0.0962510299389 | 12.0 | 8 digits | pass |
| SE of b1, start 2 | 0.00066770575477 | 0.000667705754741 | 10.4 | 7 digits | pass |
| b2, start 2 | 1.0057332849 | 1.00573328486 | 10.4 | 8 digits | pass |
| SE of b2, start 2 | 0.0033989646176 | 0.00339896461748 | 10.4 | 7 digits | pass |
| b3, start 2 | 0.86424689056 | 0.864246890555 | 11.2 | 8 digits | pass |
| SE of b3, start 2 | 0.0017185846685 | 0.00171858466843 | 10.4 | 7 digits | pass |
| b4, start 2 | 3.0078283915 | 3.00782839149 | 11.5 | 8 digits | pass |
| SE of b4, start 2 | 0.0041707005856 | 0.00417070058547 | 10.5 | 7 digits | pass |
| b5, start 2 | 1.5529016879 | 1.55290168787 | 10.7 | 8 digits | pass |
| SE of b5, start 2 | 0.0023744381417 | 0.00237443814158 | 10.3 | 7 digits | pass |
| b6, start 2 | 5.00287981 | 5.00287980998 | 11.5 | 8 digits | pass |
| SE of b6, start 2 | 0.0013958787284 | 0.00139587872837 | 10.7 | 7 digits | pass |
| Residual sum of squares, start 2 | 2.2299428125e-11 | 2.22994281233e-11 | 10.1 | 8 digits | pass |
| Residual standard deviation, start 2 | 1.1130395851e-06 | 1.11303958508e-06 | 10.8 | 8 digits | pass |
| Residual sum of squares, automatic start | 2.2299428125e-11 | 2.22994281229e-11 | 10.0 | 8 digits | pass |
| Residual standard deviation, automatic start | 1.1130395851e-06 | 1.11303958507e-06 | 10.6 | 8 digits | pass |

**StRD nonlinear regression: Lanczos3 as a typed equation** — certified (NIST). Reference: NIST Statistical Reference Datasets, Lanczos3 (data/Lanczos3.dat).
  NIST difficulty: lower.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| b1, start 1 | 0.086816414977 | 0.0868164149772 | 11.6 | 8 digits | pass |
| SE of b1, start 1 | 0.017197908859 | 0.0171979088591 | 11.2 | 7 digits | pass |
| b2, start 1 | 0.95498101505 | 0.954981015046 | 11.4 | 8 digits | pass |
| SE of b2, start 1 | 0.097041624475 | 0.0970416244748 | 11.8 | 7 digits | pass |
| b3, start 1 | 0.84400777463 | 0.844007774625 | 11.2 | 8 digits | pass |
| SE of b3, start 1 | 0.041488663282 | 0.0414886632821 | 11.5 | 7 digits | pass |
| b4, start 1 | 2.9515951832 | 2.95159518319 | 11.5 | 8 digits | pass |
| SE of b4, start 1 | 0.10766312506 | 0.10766312506 | 11.5 | 7 digits | pass |
| b5, start 1 | 1.5825685901 | 1.58256859015 | 10.5 | 8 digits | pass |
| SE of b5, start 1 | 0.058371576281 | 0.0583715762806 | 11.1 | 7 digits | pass |
| b6, start 1 | 4.9863565084 | 4.9863565084 | 12.7 | 8 digits | pass |
| SE of b6, start 1 | 0.034436403035 | 0.034436403035 | 13.5 | 7 digits | pass |
| Residual sum of squares, start 1 | 1.6117193594e-08 | 1.61171935936e-08 | 10.6 | 8 digits | pass |
| Residual standard deviation, start 1 | 2.9923229172e-05 | 2.99232291721e-05 | 11.4 | 8 digits | pass |
| b1, start 2 | 0.086816414977 | 0.0868164149773 | 11.5 | 8 digits | pass |
| SE of b1, start 2 | 0.017197908859 | 0.0171979088591 | 11.2 | 7 digits | pass |
| b2, start 2 | 0.95498101505 | 0.954981015046 | 11.4 | 8 digits | pass |
| SE of b2, start 2 | 0.097041624475 | 0.0970416244747 | 11.5 | 7 digits | pass |
| b3, start 2 | 0.84400777463 | 0.844007774625 | 11.3 | 8 digits | pass |
| SE of b3, start 2 | 0.041488663282 | 0.0414886632821 | 11.5 | 7 digits | pass |
| b4, start 2 | 2.9515951832 | 2.95159518319 | 11.5 | 8 digits | pass |
| SE of b4, start 2 | 0.10766312506 | 0.10766312506 | 11.6 | 7 digits | pass |
| b5, start 2 | 1.5825685901 | 1.58256859015 | 10.5 | 8 digits | pass |
| SE of b5, start 2 | 0.058371576281 | 0.0583715762806 | 11.1 | 7 digits | pass |
| b6, start 2 | 4.9863565084 | 4.9863565084 | 12.8 | 8 digits | pass |
| SE of b6, start 2 | 0.034436403035 | 0.034436403035 | 13.4 | 7 digits | pass |
| Residual sum of squares, start 2 | 1.6117193594e-08 | 1.61171935935e-08 | 10.6 | 8 digits | pass |
| Residual standard deviation, start 2 | 2.9923229172e-05 | 2.99232291721e-05 | 11.5 | 8 digits | pass |
| Residual sum of squares, automatic start | 1.6117193594e-08 | 1.61171935936e-08 | 10.6 | 8 digits | pass |
| Residual standard deviation, automatic start | 2.9923229172e-05 | 2.99232291721e-05 | 11.4 | 8 digits | pass |

**StRD nonlinear regression: Gauss1 as a typed equation** — certified (NIST). Reference: NIST Statistical Reference Datasets, Gauss1 (data/Gauss1.dat).
  NIST difficulty: lower.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| b1, start 1 | 98.778210871 | 98.778210871 | 12.4 | 8 digits | pass |
| SE of b1, start 1 | 0.5752731273 | 0.575273127302 | 11.5 | 7 digits | pass |
| b2, start 1 | 0.010497276517 | 0.0104972765172 | 10.8 | 8 digits | pass |
| SE of b2, start 1 | 0.00011406289017 | 0.000114062890173 | 10.6 | 7 digits | pass |
| b3, start 1 | 100.48990633 | 100.48990633 | 11.4 | 8 digits | pass |
| SE of b3, start 1 | 0.58831775752 | 0.588317757522 | 11.6 | 7 digits | pass |
| b4, start 1 | 67.481111276 | 67.4811112763 | 11.3 | 8 digits | pass |
| SE of b4, start 1 | 0.10460593412 | 0.10460593412 | 11.4 | 7 digits | pass |
| b5, start 1 | 23.12977336 | 23.1297733597 | 10.8 | 8 digits | pass |
| SE of b5, start 1 | 0.17439951146 | 0.174399511462 | 10.9 | 7 digits | pass |
| b6, start 1 | 71.994503004 | 71.9945030037 | 11.4 | 8 digits | pass |
| SE of b6, start 1 | 0.62622793913 | 0.62622793913 | 12.5 | 7 digits | pass |
| b7, start 1 | 178.99805021 | 178.998050207 | 10.8 | 8 digits | pass |
| SE of b7, start 1 | 0.12436988217 | 0.12436988217 | 11.4 | 7 digits | pass |
| b8, start 1 | 18.389389025 | 18.3893890255 | 10.6 | 8 digits | pass |
| SE of b8, start 1 | 0.20134312832 | 0.201343128322 | 11.1 | 7 digits | pass |
| Residual sum of squares, start 1 | 1315.8222432 | 1315.8222432 | 11.6 | 8 digits | pass |
| Residual standard deviation, start 1 | 2.331798018 | 2.33179801799 | 11.4 | 8 digits | pass |
| b1, start 2 | 98.778210871 | 98.778210871 | 12.4 | 8 digits | pass |
| SE of b1, start 2 | 0.5752731273 | 0.575273127302 | 11.5 | 7 digits | pass |
| b2, start 2 | 0.010497276517 | 0.0104972765172 | 10.8 | 8 digits | pass |
| SE of b2, start 2 | 0.00011406289017 | 0.000114062890173 | 10.6 | 7 digits | pass |
| b3, start 2 | 100.48990633 | 100.48990633 | 11.4 | 8 digits | pass |
| SE of b3, start 2 | 0.58831775752 | 0.588317757522 | 11.6 | 7 digits | pass |
| b4, start 2 | 67.481111276 | 67.4811112763 | 11.3 | 8 digits | pass |
| SE of b4, start 2 | 0.10460593412 | 0.10460593412 | 11.4 | 7 digits | pass |
| b5, start 2 | 23.12977336 | 23.1297733597 | 10.8 | 8 digits | pass |
| SE of b5, start 2 | 0.17439951146 | 0.174399511462 | 10.9 | 7 digits | pass |
| b6, start 2 | 71.994503004 | 71.9945030037 | 11.4 | 8 digits | pass |
| SE of b6, start 2 | 0.62622793913 | 0.62622793913 | 12.5 | 7 digits | pass |
| b7, start 2 | 178.99805021 | 178.998050207 | 10.8 | 8 digits | pass |
| SE of b7, start 2 | 0.12436988217 | 0.12436988217 | 11.4 | 7 digits | pass |
| b8, start 2 | 18.389389025 | 18.3893890255 | 10.6 | 8 digits | pass |
| SE of b8, start 2 | 0.20134312832 | 0.201343128322 | 11.1 | 7 digits | pass |
| Residual sum of squares, start 2 | 1315.8222432 | 1315.8222432 | 11.6 | 8 digits | pass |
| Residual standard deviation, start 2 | 2.331798018 | 2.33179801799 | 11.4 | 8 digits | pass |
| Residual sum of squares, automatic start | 1315.8222432 | 1315.8222432 | 11.6 | 8 digits | pass |
| Residual standard deviation, automatic start | 2.331798018 | 2.33179801799 | 11.4 | 8 digits | pass |

**StRD nonlinear regression: Gauss2 as a typed equation** — certified (NIST). Reference: NIST Statistical Reference Datasets, Gauss2 (data/Gauss2.dat).
  With automatic starting values the app does not find this solution; NIST's (typed as starting values) are needed.
  NIST difficulty: lower.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| b1, start 1 | 99.018328406 | 99.0183284059 | 12.1 | 8 digits | pass |
| SE of b1, start 1 | 0.53748766879 | 0.537487668787 | 11.2 | 7 digits | pass |
| b2, start 1 | 0.010994945399 | 0.0109949453986 | 10.5 | 8 digits | pass |
| SE of b2, start 1 | 0.00013335306766 | 0.000133353067655 | 10.4 | 7 digits | pass |
| b3, start 1 | 101.88022528 | 101.880225275 | 10.3 | 8 digits | pass |
| SE of b3, start 1 | 0.59217315772 | 0.592173157724 | 11.2 | 7 digits | pass |
| b4, start 1 | 107.03095519 | 107.030955186 | 10.4 | 8 digits | pass |
| SE of b4, start 1 | 0.15006798316 | 0.150067983161 | 11.2 | 7 digits | pass |
| b5, start 1 | 23.578584029 | 23.5785840286 | 10.7 | 8 digits | pass |
| SE of b5, start 1 | 0.22695595067 | 0.226955950669 | 11.3 | 7 digits | pass |
| b6, start 1 | 72.045589471 | 72.0455894707 | 11.3 | 8 digits | pass |
| SE of b6, start 1 | 0.61721965884 | 0.617219658839 | 11.9 | 7 digits | pass |
| b7, start 1 | 153.27010194 | 153.270101941 | 11.1 | 8 digits | pass |
| SE of b7, start 1 | 0.19466674341 | 0.194666743407 | 10.9 | 7 digits | pass |
| b8, start 1 | 19.525972636 | 19.5259726363 | 10.8 | 8 digits | pass |
| SE of b8, start 1 | 0.26416549393 | 0.264165493931 | 11.4 | 7 digits | pass |
| Residual sum of squares, start 1 | 1247.5282092 | 1247.52820923 | 10.6 | 8 digits | pass |
| Residual standard deviation, start 1 | 2.2704790782 | 2.27047907825 | 10.7 | 8 digits | pass |
| b1, start 2 | 99.018328406 | 99.0183284059 | 12.2 | 8 digits | pass |
| SE of b1, start 2 | 0.53748766879 | 0.537487668787 | 11.3 | 7 digits | pass |
| b2, start 2 | 0.010994945399 | 0.0109949453986 | 10.5 | 8 digits | pass |
| SE of b2, start 2 | 0.00013335306766 | 0.000133353067655 | 10.4 | 7 digits | pass |
| b3, start 2 | 101.88022528 | 101.880225275 | 10.3 | 8 digits | pass |
| SE of b3, start 2 | 0.59217315772 | 0.592173157724 | 11.2 | 7 digits | pass |
| b4, start 2 | 107.03095519 | 107.030955186 | 10.4 | 8 digits | pass |
| SE of b4, start 2 | 0.15006798316 | 0.150067983161 | 11.1 | 7 digits | pass |
| b5, start 2 | 23.578584029 | 23.5785840286 | 10.7 | 8 digits | pass |
| SE of b5, start 2 | 0.22695595067 | 0.226955950669 | 11.4 | 7 digits | pass |
| b6, start 2 | 72.045589471 | 72.0455894706 | 11.3 | 8 digits | pass |
| SE of b6, start 2 | 0.61721965884 | 0.617219658839 | 11.9 | 7 digits | pass |
| b7, start 2 | 153.27010194 | 153.270101941 | 11.1 | 8 digits | pass |
| SE of b7, start 2 | 0.19466674341 | 0.194666743408 | 10.9 | 7 digits | pass |
| b8, start 2 | 19.525972636 | 19.5259726363 | 10.8 | 8 digits | pass |
| SE of b8, start 2 | 0.26416549393 | 0.264165493931 | 11.3 | 7 digits | pass |
| Residual sum of squares, start 2 | 1247.5282092 | 1247.52820923 | 10.6 | 8 digits | pass |
| Residual standard deviation, start 2 | 2.2704790782 | 2.27047907825 | 10.7 | 8 digits | pass |

**StRD nonlinear regression: Gauss3 as a typed equation** — certified (NIST). Reference: NIST Statistical Reference Datasets, Gauss3 (data/Gauss3.dat).
  NIST difficulty: average.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| b1, start 1 | 98.94036897 | 98.9403689699 | 11.9 | 8 digits | pass |
| SE of b1, start 1 | 0.53005192833 | 0.530051928327 | 11.3 | 7 digits | pass |
| b2, start 1 | 0.010945879335 | 0.0109458793349 | 11.0 | 8 digits | pass |
| SE of b2, start 1 | 0.00012554058911 | 0.000125540589106 | 10.5 | 7 digits | pass |
| b3, start 1 | 100.69553078 | 100.695530778 | 10.7 | 8 digits | pass |
| SE of b3, start 1 | 0.81256587317 | 0.812565873174 | 11.3 | 7 digits | pass |
| b4, start 1 | 111.63619459 | 111.636194587 | 10.6 | 8 digits | pass |
| SE of b4, start 1 | 0.35317859757 | 0.35317859757 | 11.9 | 7 digits | pass |
| b5, start 1 | 23.300500029 | 23.3005000292 | 11.2 | 8 digits | pass |
| SE of b5, start 1 | 0.36584783023 | 0.365847830233 | 11.1 | 7 digits | pass |
| b6, start 1 | 73.705031418 | 73.7050314176 | 11.3 | 8 digits | pass |
| SE of b6, start 1 | 1.2091239082 | 1.20912390822 | 10.7 | 7 digits | pass |
| b7, start 1 | 147.76164251 | 147.761642505 | 10.5 | 8 digits | pass |
| SE of b7, start 1 | 0.40488183351 | 0.404881833506 | 11.0 | 7 digits | pass |
| b8, start 1 | 19.66822123 | 19.6682212296 | 10.7 | 8 digits | pass |
| SE of b8, start 1 | 0.37806634336 | 0.378066343358 | 11.2 | 7 digits | pass |
| Residual sum of squares, start 1 | 1244.484636 | 1244.48463601 | 11.0 | 8 digits | pass |
| Residual standard deviation, start 1 | 2.2677077625 | 2.26770776246 | 10.8 | 8 digits | pass |
| b1, start 2 | 98.94036897 | 98.9403689699 | 11.9 | 8 digits | pass |
| SE of b1, start 2 | 0.53005192833 | 0.530051928327 | 11.3 | 7 digits | pass |
| b2, start 2 | 0.010945879335 | 0.0109458793349 | 11.0 | 8 digits | pass |
| SE of b2, start 2 | 0.00012554058911 | 0.000125540589106 | 10.5 | 7 digits | pass |
| b3, start 2 | 100.69553078 | 100.695530778 | 10.7 | 8 digits | pass |
| SE of b3, start 2 | 0.81256587317 | 0.812565873173 | 11.4 | 7 digits | pass |
| b4, start 2 | 111.63619459 | 111.636194587 | 10.6 | 8 digits | pass |
| SE of b4, start 2 | 0.35317859757 | 0.35317859757 | 11.9 | 7 digits | pass |
| b5, start 2 | 23.300500029 | 23.3005000292 | 11.1 | 8 digits | pass |
| SE of b5, start 2 | 0.36584783023 | 0.365847830233 | 11.1 | 7 digits | pass |
| b6, start 2 | 73.705031418 | 73.7050314176 | 11.3 | 8 digits | pass |
| SE of b6, start 2 | 1.2091239082 | 1.20912390822 | 10.7 | 7 digits | pass |
| b7, start 2 | 147.76164251 | 147.761642505 | 10.5 | 8 digits | pass |
| SE of b7, start 2 | 0.40488183351 | 0.404881833506 | 11.0 | 7 digits | pass |
| b8, start 2 | 19.66822123 | 19.6682212296 | 10.7 | 8 digits | pass |
| SE of b8, start 2 | 0.37806634336 | 0.378066343358 | 11.2 | 7 digits | pass |
| Residual sum of squares, start 2 | 1244.484636 | 1244.48463601 | 11.0 | 8 digits | pass |
| Residual standard deviation, start 2 | 2.2677077625 | 2.26770776246 | 10.8 | 8 digits | pass |
| Residual sum of squares, automatic start | 1244.484636 | 1244.48463601 | 11.0 | 8 digits | pass |
| Residual standard deviation, automatic start | 2.2677077625 | 2.26770776246 | 10.8 | 8 digits | pass |

**StRD nonlinear regression: Misra1b as a typed equation** — certified (NIST). Reference: NIST Statistical Reference Datasets, Misra1b (data/Misra1b.dat).
  NIST difficulty: lower.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| b1, start 1 | 337.99746163 | 337.997461634 | 10.9 | 8 digits | pass |
| SE of b1, start 1 | 3.1643950207 | 3.16439502066 | 10.9 | 7 digits | pass |
| b2, start 1 | 0.00039039091287 | 0.000390390912865 | 10.9 | 8 digits | pass |
| SE of b2, start 1 | 4.2547321834e-06 | 4.25473218341e-06 | 11.8 | 7 digits | pass |
| Residual sum of squares, start 1 | 0.075464681533 | 0.0754646815334 | 11.3 | 8 digits | pass |
| Residual standard deviation, start 1 | 0.079301471998 | 0.0793014719984 | 11.3 | 8 digits | pass |
| b1, start 2 | 337.99746163 | 337.997461634 | 11.0 | 8 digits | pass |
| SE of b1, start 2 | 3.1643950207 | 3.16439502065 | 10.8 | 7 digits | pass |
| b2, start 2 | 0.00039039091287 | 0.000390390912866 | 11.0 | 8 digits | pass |
| SE of b2, start 2 | 4.2547321834e-06 | 4.25473218341e-06 | 11.8 | 7 digits | pass |
| Residual sum of squares, start 2 | 0.075464681533 | 0.0754646815334 | 11.3 | 8 digits | pass |
| Residual standard deviation, start 2 | 0.079301471998 | 0.0793014719984 | 11.3 | 8 digits | pass |
| Residual sum of squares, automatic start | 0.075464681533 | 0.0754646815334 | 11.3 | 8 digits | pass |
| Residual standard deviation, automatic start | 0.079301471998 | 0.0793014719984 | 11.3 | 8 digits | pass |

**StRD nonlinear regression: Misra1c as a typed equation** — certified (NIST). Reference: NIST Statistical Reference Datasets, Misra1c (data/Misra1c.dat).
  NIST difficulty: average.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| b1, start 1 | 636.42725809 | 636.427258093 | 11.3 | 8 digits | pass |
| SE of b1, start 1 | 4.6638326572 | 4.66383265724 | 11.1 | 7 digits | pass |
| b2, start 1 | 0.00020813627256 | 0.000208136272563 | 10.8 | 8 digits | pass |
| SE of b2, start 1 | 1.7728423155e-06 | 1.77284231554e-06 | 10.6 | 7 digits | pass |
| Residual sum of squares, start 1 | 0.040966836971 | 0.0409668369707 | 11.1 | 8 digits | pass |
| Residual standard deviation, start 1 | 0.058428615257 | 0.0584286152574 | 11.2 | 8 digits | pass |
| b1, start 2 | 636.42725809 | 636.427258093 | 11.3 | 8 digits | pass |
| SE of b1, start 2 | 4.6638326572 | 4.66383265724 | 11.1 | 7 digits | pass |
| b2, start 2 | 0.00020813627256 | 0.000208136272563 | 10.8 | 8 digits | pass |
| SE of b2, start 2 | 1.7728423155e-06 | 1.77284231554e-06 | 10.6 | 7 digits | pass |
| Residual sum of squares, start 2 | 0.040966836971 | 0.0409668369707 | 11.1 | 8 digits | pass |
| Residual standard deviation, start 2 | 0.058428615257 | 0.0584286152573 | 11.2 | 8 digits | pass |
| Residual sum of squares, automatic start | 0.040966836971 | 0.0409668369707 | 11.1 | 8 digits | pass |
| Residual standard deviation, automatic start | 0.058428615257 | 0.0584286152574 | 11.2 | 8 digits | pass |

**StRD nonlinear regression: Kirby2 as a typed equation** — certified (NIST). Reference: NIST Statistical Reference Datasets, Kirby2 (data/Kirby2.dat).
  NIST difficulty: average.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| b1, start 1 | 1.6745063063 | 1.67450630632 | 10.9 | 8 digits | pass |
| SE of b1, start 1 | 0.087989634338 | 0.0879896343381 | 12.1 | 7 digits | pass |
| b2, start 1 | -0.13927397867 | -0.139273978675 | 10.5 | 8 digits | pass |
| SE of b2, start 1 | 0.0041182041386 | 0.00411820413861 | 11.6 | 7 digits | pass |
| b3, start 1 | 0.0025961181191 | 0.00259611811909 | 11.6 | 8 digits | pass |
| SE of b3, start 1 | 4.1856520458e-05 | 4.18565204581e-05 | 11.5 | 7 digits | pass |
| b4, start 1 | -0.001724181187 | -0.00172418118698 | 11.0 | 8 digits | pass |
| SE of b4, start 1 | 5.8931897355e-05 | 5.89318973555e-05 | 11.1 | 7 digits | pass |
| b5, start 1 | 2.1664802578e-05 | 2.16648025777e-05 | 10.8 | 8 digits | pass |
| SE of b5, start 1 | 2.0129761919e-07 | 2.01297619194e-07 | 10.7 | 7 digits | pass |
| Residual sum of squares, start 1 | 3.9050739624 | 3.90507396239 | 11.6 | 8 digits | pass |
| Residual standard deviation, start 1 | 0.16354535131 | 0.163545351307 | 10.8 | 8 digits | pass |
| b1, start 2 | 1.6745063063 | 1.67450630632 | 10.9 | 8 digits | pass |
| SE of b1, start 2 | 0.087989634338 | 0.0879896343381 | 12.0 | 7 digits | pass |
| b2, start 2 | -0.13927397867 | -0.139273978675 | 10.5 | 8 digits | pass |
| SE of b2, start 2 | 0.0041182041386 | 0.00411820413861 | 11.6 | 7 digits | pass |
| b3, start 2 | 0.0025961181191 | 0.00259611811909 | 11.6 | 8 digits | pass |
| SE of b3, start 2 | 4.1856520458e-05 | 4.18565204581e-05 | 11.5 | 7 digits | pass |
| b4, start 2 | -0.001724181187 | -0.00172418118698 | 11.0 | 8 digits | pass |
| SE of b4, start 2 | 5.8931897355e-05 | 5.89318973555e-05 | 11.1 | 7 digits | pass |
| b5, start 2 | 2.1664802578e-05 | 2.16648025777e-05 | 10.8 | 8 digits | pass |
| SE of b5, start 2 | 2.0129761919e-07 | 2.01297619194e-07 | 10.7 | 7 digits | pass |
| Residual sum of squares, start 2 | 3.9050739624 | 3.90507396239 | 11.6 | 8 digits | pass |
| Residual standard deviation, start 2 | 0.16354535131 | 0.163545351307 | 10.8 | 8 digits | pass |
| Residual sum of squares, automatic start | 3.9050739624 | 3.90507396239 | 11.6 | 8 digits | pass |
| Residual standard deviation, automatic start | 0.16354535131 | 0.163545351307 | 10.8 | 8 digits | pass |

**StRD nonlinear regression: Hahn1 as a typed equation** — certified (NIST). Reference: NIST Statistical Reference Datasets, Hahn1 (data/Hahn1.dat).
  NIST difficulty: average.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| b1, start 1 | 1.0776351733 | 1.07763517331 | 11.1 | 8 digits | pass |
| SE of b1, start 1 | 0.17070154742 | 0.170701547421 | 11.1 | 7 digits | pass |
| b2, start 1 | -0.12269296921 | -0.12269296921 | 11.8 | 8 digits | pass |
| SE of b2, start 1 | 0.012000289189 | 0.0120002891894 | 10.5 | 7 digits | pass |
| b3, start 1 | 0.004086375061 | 0.00408637506105 | 10.9 | 8 digits | pass |
| SE of b3, start 1 | 0.00022508314937 | 0.000225083149367 | 10.9 | 7 digits | pass |
| b4, start 1 | -1.4262662514e-06 | -1.42626625141e-06 | 11.3 | 8 digits | pass |
| SE of b4, start 1 | 2.7578037666e-07 | 2.75780376662e-07 | 11.2 | 7 digits | pass |
| b5, start 1 | -0.0057609940901 | -0.00576099409009 | 11.9 | 8 digits | pass |
| SE of b5, start 1 | 0.00024712888219 | 0.00024712888219 | 12.2 | 7 digits | pass |
| b6, start 1 | 0.00024053735503 | 0.000240537355032 | 11.1 | 8 digits | pass |
| SE of b6, start 1 | 1.0449373768e-05 | 1.04493737677e-05 | 10.5 | 7 digits | pass |
| b7, start 1 | -1.2314450199e-07 | -1.23144501992e-07 | 10.8 | 8 digits | pass |
| SE of b7, start 1 | 1.3027335327e-08 | 1.30273353272e-08 | 10.8 | 7 digits | pass |
| Residual sum of squares, start 1 | 1.5324382854 | 1.53243828536 | 10.6 | 8 digits | pass |
| Residual standard deviation, start 1 | 0.081803852243 | 0.0818038522427 | 11.5 | 8 digits | pass |
| b1, start 2 | 1.0776351733 | 1.07763517331 | 11.0 | 8 digits | pass |
| SE of b1, start 2 | 0.17070154742 | 0.170701547421 | 11.1 | 7 digits | pass |
| b2, start 2 | -0.12269296921 | -0.12269296921 | 11.7 | 8 digits | pass |
| SE of b2, start 2 | 0.012000289189 | 0.0120002891894 | 10.5 | 7 digits | pass |
| b3, start 2 | 0.004086375061 | 0.00408637506105 | 10.9 | 8 digits | pass |
| SE of b3, start 2 | 0.00022508314937 | 0.000225083149367 | 10.9 | 7 digits | pass |
| b4, start 2 | -1.4262662514e-06 | -1.42626625141e-06 | 11.2 | 8 digits | pass |
| SE of b4, start 2 | 2.7578037666e-07 | 2.75780376662e-07 | 11.2 | 7 digits | pass |
| b5, start 2 | -0.0057609940901 | -0.00576099409009 | 11.9 | 8 digits | pass |
| SE of b5, start 2 | 0.00024712888219 | 0.00024712888219 | 12.3 | 7 digits | pass |
| b6, start 2 | 0.00024053735503 | 0.000240537355032 | 11.1 | 8 digits | pass |
| SE of b6, start 2 | 1.0449373768e-05 | 1.04493737677e-05 | 10.5 | 7 digits | pass |
| b7, start 2 | -1.2314450199e-07 | -1.23144501992e-07 | 10.8 | 8 digits | pass |
| SE of b7, start 2 | 1.3027335327e-08 | 1.30273353272e-08 | 10.8 | 7 digits | pass |
| Residual sum of squares, start 2 | 1.5324382854 | 1.53243828536 | 10.6 | 8 digits | pass |
| Residual standard deviation, start 2 | 0.081803852243 | 0.0818038522427 | 11.5 | 8 digits | pass |
| Residual sum of squares, automatic start | 1.5324382854 | 1.53243828536 | 10.6 | 8 digits | pass |
| Residual standard deviation, automatic start | 0.081803852243 | 0.0818038522427 | 11.5 | 8 digits | pass |

**StRD nonlinear regression: Thurber as a typed equation** — certified (NIST). Reference: NIST Statistical Reference Datasets, Thurber (data/Thurber.dat).
  NIST difficulty: higher.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| b1, start 1 | 1288.13968 | 1288.13967995 | 10.4 | 8 digits | pass |
| SE of b1, start 1 | 4.6647963344 | 4.66479633436 | 11.0 | 7 digits | pass |
| b2, start 1 | 1491.0792535 | 1491.07925354 | 10.5 | 8 digits | pass |
| SE of b2, start 1 | 39.571156086 | 39.5711560859 | 11.5 | 7 digits | pass |
| b3, start 1 | 583.23836877 | 583.238368767 | 11.2 | 8 digits | pass |
| SE of b3, start 1 | 28.698696102 | 28.6986961016 | 10.8 | 7 digits | pass |
| b4, start 1 | 75.416644291 | 75.416644291 | 13.0 | 8 digits | pass |
| SE of b4, start 1 | 5.567537027 | 5.56753702703 | 11.2 | 7 digits | pass |
| b5, start 1 | 0.96629502864 | 0.966295028645 | 11.3 | 8 digits | pass |
| SE of b5, start 1 | 0.031333340687 | 0.0313333406871 | 11.6 | 7 digits | pass |
| b6, start 1 | 0.39797285797 | 0.397972857974 | 11.0 | 8 digits | pass |
| SE of b6, start 1 | 0.014984928198 | 0.0149849281977 | 10.8 | 7 digits | pass |
| b7, start 1 | 0.049727297349 | 0.0497272973488 | 11.4 | 8 digits | pass |
| SE of b7, start 1 | 0.0065842344623 | 0.00658423446232 | 11.5 | 7 digits | pass |
| Residual sum of squares, start 1 | 5642.7082397 | 5642.70823967 | 11.2 | 8 digits | pass |
| Residual standard deviation, start 1 | 13.714600784 | 13.7146007837 | 10.6 | 8 digits | pass |
| b1, start 2 | 1288.13968 | 1288.13967995 | 10.4 | 8 digits | pass |
| SE of b1, start 2 | 4.6647963344 | 4.66479633436 | 11.0 | 7 digits | pass |
| b2, start 2 | 1491.0792535 | 1491.07925354 | 10.5 | 8 digits | pass |
| SE of b2, start 2 | 39.571156086 | 39.5711560859 | 11.6 | 7 digits | pass |
| b3, start 2 | 583.23836877 | 583.238368767 | 11.2 | 8 digits | pass |
| SE of b3, start 2 | 28.698696102 | 28.6986961016 | 10.9 | 7 digits | pass |
| b4, start 2 | 75.416644291 | 75.416644291 | 12.8 | 8 digits | pass |
| SE of b4, start 2 | 5.567537027 | 5.56753702703 | 11.2 | 7 digits | pass |
| b5, start 2 | 0.96629502864 | 0.966295028645 | 11.3 | 8 digits | pass |
| SE of b5, start 2 | 0.031333340687 | 0.0313333406871 | 11.5 | 7 digits | pass |
| b6, start 2 | 0.39797285797 | 0.397972857974 | 11.0 | 8 digits | pass |
| SE of b6, start 2 | 0.014984928198 | 0.0149849281977 | 10.8 | 7 digits | pass |
| b7, start 2 | 0.049727297349 | 0.0497272973488 | 11.4 | 8 digits | pass |
| SE of b7, start 2 | 0.0065842344623 | 0.00658423446233 | 11.4 | 7 digits | pass |
| Residual sum of squares, start 2 | 5642.7082397 | 5642.70823967 | 11.2 | 8 digits | pass |
| Residual standard deviation, start 2 | 13.714600784 | 13.7146007837 | 10.6 | 8 digits | pass |
| Residual sum of squares, automatic start | 5642.7082397 | 5642.70823967 | 11.2 | 8 digits | pass |
| Residual standard deviation, automatic start | 13.714600784 | 13.7146007837 | 10.6 | 8 digits | pass |

**StRD nonlinear regression: Roszman1 as a typed equation** — certified (NIST). Reference: NIST Statistical Reference Datasets, Roszman1 (data/Roszman1.dat).
  NIST difficulty: average.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| b1, start 1 | 0.20196866396 | 0.201968663961 | 11.3 | 8 digits | pass |
| SE of b1, start 1 | 0.019172666023 | 0.0191726660229 | 11.1 | 7 digits | pass |
| b2, start 1 | -6.1953516256e-06 | -6.19535162558e-06 | 11.4 | 8 digits | pass |
| SE of b2, start 1 | 3.2058931691e-06 | 3.20589316913e-06 | 11.0 | 7 digits | pass |
| b3, start 1 | 1204.4556708 | 1204.45567078 | 10.9 | 8 digits | pass |
| SE of b3, start 1 | 74.050983057 | 74.050983057 | 12.5 | 7 digits | pass |
| b4, start 1 | -181.34269537 | -181.342695369 | 11.3 | 8 digits | pass |
| SE of b4, start 1 | 49.573513849 | 49.5735138494 | 11.1 | 7 digits | pass |
| Residual sum of squares, start 1 | 0.00049484847331 | 0.00049484847331 | 12.2 | 8 digits | pass |
| Residual standard deviation, start 1 | 0.004854298406 | 0.00485429840603 | 11.3 | 8 digits | pass |
| b1, start 2 | 0.20196866396 | 0.201968663961 | 11.3 | 8 digits | pass |
| SE of b1, start 2 | 0.019172666023 | 0.0191726660229 | 11.1 | 7 digits | pass |
| b2, start 2 | -6.1953516256e-06 | -6.19535162558e-06 | 11.4 | 8 digits | pass |
| SE of b2, start 2 | 3.2058931691e-06 | 3.20589316913e-06 | 11.0 | 7 digits | pass |
| b3, start 2 | 1204.4556708 | 1204.45567078 | 10.9 | 8 digits | pass |
| SE of b3, start 2 | 74.050983057 | 74.050983057 | 12.5 | 7 digits | pass |
| b4, start 2 | -181.34269537 | -181.342695369 | 11.3 | 8 digits | pass |
| SE of b4, start 2 | 49.573513849 | 49.5735138494 | 11.1 | 7 digits | pass |
| Residual sum of squares, start 2 | 0.00049484847331 | 0.00049484847331 | 12.2 | 8 digits | pass |
| Residual standard deviation, start 2 | 0.004854298406 | 0.00485429840603 | 11.3 | 8 digits | pass |
| Residual sum of squares, automatic start | 0.00049484847331 | 0.00049484847331 | 12.2 | 8 digits | pass |
| Residual standard deviation, automatic start | 0.004854298406 | 0.00485429840603 | 11.3 | 8 digits | pass |

**StRD nonlinear regression: ENSO as a typed equation** — certified (NIST). Reference: NIST Statistical Reference Datasets, ENSO (data/ENSO.dat).
  With automatic starting values the app does not find this solution; NIST's (typed as starting values) are needed.
  NIST difficulty: average.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| b1, start 1 | 10.510749193 | 10.5107491928 | 10.7 | 8 digits | pass |
| SE of b1, start 1 | 0.17488832467 | 0.174888324671 | 11.4 | 7 digits | pass |
| b2, start 1 | 3.0762128085 | 3.07621280854 | 10.9 | 8 digits | pass |
| SE of b2, start 1 | 0.24310052139 | 0.243100521391 | 11.5 | 7 digits | pass |
| b3, start 1 | 0.53280138227 | 0.532801382266 | 11.1 | 8 digits | pass |
| SE of b3, start 1 | 0.24354686618 | 0.243546866181 | 11.6 | 7 digits | pass |
| b4, start 1 | 44.3110887 | 44.3110887002 | 11.3 | 8 digits | pass |
| SE of b4, start 1 | 0.94408025976 | 0.944080259764 | 11.3 | 7 digits | pass |
| b5, start 1 | -1.6231428586 | -1.62314285863 | 10.8 | 8 digits | pass |
| SE of b5, start 1 | 0.28078369611 | 0.280783696106 | 10.8 | 7 digits | pass |
| b6, start 1 | 0.52554493756 | 0.525544937558 | 11.5 | 8 digits | pass |
| SE of b6, start 1 | 0.48073701119 | 0.480737011187 | 11.2 | 7 digits | pass |
| b7, start 1 | 26.88761444 | 26.88761444 | 12.0 | 8 digits | pass |
| SE of b7, start 1 | 0.4161293913 | 0.416129391295 | 10.9 | 7 digits | pass |
| b8, start 1 | 0.21232288488 | 0.212322884882 | 11.1 | 8 digits | pass |
| SE of b8, start 1 | 0.51460022911 | 0.514600229111 | 11.7 | 7 digits | pass |
| b9, start 1 | 1.4966870418 | 1.49668704183 | 10.7 | 8 digits | pass |
| SE of b9, start 1 | 0.25434468893 | 0.254344688932 | 11.1 | 7 digits | pass |
| Residual sum of squares, start 1 | 788.53978668 | 788.539786683 | 11.4 | 8 digits | pass |
| Residual standard deviation, start 1 | 2.2269642403 | 2.2269642403 | 12.0 | 8 digits | pass |
| b1, start 2 | 10.510749193 | 10.5107491928 | 10.7 | 8 digits | pass |
| SE of b1, start 2 | 0.17488832467 | 0.174888324671 | 11.4 | 7 digits | pass |
| b2, start 2 | 3.0762128085 | 3.07621280854 | 10.9 | 8 digits | pass |
| SE of b2, start 2 | 0.24310052139 | 0.243100521391 | 11.5 | 7 digits | pass |
| b3, start 2 | 0.53280138227 | 0.532801382266 | 11.1 | 8 digits | pass |
| SE of b3, start 2 | 0.24354686618 | 0.243546866181 | 11.6 | 7 digits | pass |
| b4, start 2 | 44.3110887 | 44.3110887002 | 11.3 | 8 digits | pass |
| SE of b4, start 2 | 0.94408025976 | 0.944080259764 | 11.3 | 7 digits | pass |
| b5, start 2 | -1.6231428586 | -1.62314285863 | 10.8 | 8 digits | pass |
| SE of b5, start 2 | 0.28078369611 | 0.280783696106 | 10.8 | 7 digits | pass |
| b6, start 2 | 0.52554493756 | 0.525544937558 | 11.5 | 8 digits | pass |
| SE of b6, start 2 | 0.48073701119 | 0.480737011187 | 11.2 | 7 digits | pass |
| b7, start 2 | 26.88761444 | 26.88761444 | 12.0 | 8 digits | pass |
| SE of b7, start 2 | 0.4161293913 | 0.416129391295 | 10.9 | 7 digits | pass |
| b8, start 2 | 0.21232288488 | 0.212322884882 | 11.1 | 8 digits | pass |
| SE of b8, start 2 | 0.51460022911 | 0.514600229111 | 11.7 | 7 digits | pass |
| b9, start 2 | 1.4966870418 | 1.49668704183 | 10.7 | 8 digits | pass |
| SE of b9, start 2 | 0.25434468893 | 0.254344688932 | 11.1 | 7 digits | pass |
| Residual sum of squares, start 2 | 788.53978668 | 788.539786683 | 11.4 | 8 digits | pass |
| Residual standard deviation, start 2 | 2.2269642403 | 2.2269642403 | 12.0 | 8 digits | pass |

**StRD nonlinear regression: MGH09 as a typed equation** — certified (NIST). Reference: NIST Statistical Reference Datasets, MGH09 (data/MGH09.dat).
  NIST difficulty: higher.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| b1, start 1 | 0.19280693458 | 0.192806934579 | 11.3 | 8 digits | pass |
| SE of b1, start 1 | 0.011435312227 | 0.0114353122266 | 10.4 | 7 digits | pass |
| b2, start 1 | 0.19128232873 | 0.191282328734 | 10.6 | 8 digits | pass |
| SE of b2, start 1 | 0.19633220911 | 0.19633220911 | 11.9 | 7 digits | pass |
| b3, start 1 | 0.12305650693 | 0.123056506926 | 10.5 | 8 digits | pass |
| SE of b3, start 1 | 0.080842031232 | 0.0808420312318 | 11.6 | 7 digits | pass |
| b4, start 1 | 0.13606233068 | 0.136062330684 | 10.5 | 8 digits | pass |
| SE of b4, start 1 | 0.090025542308 | 0.0900255423083 | 11.5 | 7 digits | pass |
| Residual sum of squares, start 1 | 0.00030750560385 | 0.000307505603849 | 11.6 | 8 digits | pass |
| Residual standard deviation, start 1 | 0.0066279236551 | 0.00662792365515 | 11.1 | 8 digits | pass |
| b1, start 2 | 0.19280693458 | 0.192806934579 | 11.3 | 8 digits | pass |
| SE of b1, start 2 | 0.011435312227 | 0.0114353122266 | 10.4 | 7 digits | pass |
| b2, start 2 | 0.19128232873 | 0.191282328734 | 10.6 | 8 digits | pass |
| SE of b2, start 2 | 0.19633220911 | 0.19633220911 | 11.9 | 7 digits | pass |
| b3, start 2 | 0.12305650693 | 0.123056506926 | 10.5 | 8 digits | pass |
| SE of b3, start 2 | 0.080842031232 | 0.0808420312318 | 11.6 | 7 digits | pass |
| b4, start 2 | 0.13606233068 | 0.136062330684 | 10.5 | 8 digits | pass |
| SE of b4, start 2 | 0.090025542308 | 0.0900255423083 | 11.5 | 7 digits | pass |
| Residual sum of squares, start 2 | 0.00030750560385 | 0.000307505603849 | 11.6 | 8 digits | pass |
| Residual standard deviation, start 2 | 0.0066279236551 | 0.00662792365515 | 11.1 | 8 digits | pass |
| Residual sum of squares, automatic start | 0.00030750560385 | 0.000307505603849 | 11.6 | 8 digits | pass |
| Residual standard deviation, automatic start | 0.0066279236551 | 0.00662792365515 | 11.1 | 8 digits | pass |

**StRD nonlinear regression: MGH10 as a typed equation** — certified (NIST). Reference: NIST Statistical Reference Datasets, MGH10 (data/MGH10.dat).
  NIST difficulty: higher.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| b1, start 1 | 0.005609636471 | 0.00560963647103 | 11.3 | 8 digits | pass |
| SE of b1, start 1 | 0.00015687892471 | 0.000156878924709 | 11.1 | 7 digits | pass |
| b2, start 1 | 6181.3463463 | 6181.34634629 | 11.7 | 8 digits | pass |
| SE of b2, start 1 | 23.309021107 | 23.3090211069 | 11.3 | 7 digits | pass |
| b3, start 1 | 345.22363462 | 345.223634624 | 10.9 | 8 digits | pass |
| SE of b3, start 1 | 0.78486103508 | 0.784861035076 | 11.3 | 7 digits | pass |
| Residual sum of squares, start 1 | 87.945855171 | 87.9458551708 | 11.7 | 8 digits | pass |
| Residual standard deviation, start 1 | 2.6009740065 | 2.60097400648 | 11.1 | 8 digits | pass |
| b1, start 2 | 0.005609636471 | 0.00560963647103 | 11.3 | 8 digits | pass |
| SE of b1, start 2 | 0.00015687892471 | 0.000156878924709 | 11.1 | 7 digits | pass |
| b2, start 2 | 6181.3463463 | 6181.34634629 | 11.7 | 8 digits | pass |
| SE of b2, start 2 | 23.309021107 | 23.3090211069 | 11.2 | 7 digits | pass |
| b3, start 2 | 345.22363462 | 345.223634624 | 10.9 | 8 digits | pass |
| SE of b3, start 2 | 0.78486103508 | 0.784861035076 | 11.3 | 7 digits | pass |
| Residual sum of squares, start 2 | 87.945855171 | 87.9458551707 | 11.5 | 8 digits | pass |
| Residual standard deviation, start 2 | 2.6009740065 | 2.60097400648 | 11.0 | 8 digits | pass |
| Residual sum of squares, automatic start | 87.945855171 | 87.9458551707 | 11.4 | 8 digits | pass |
| Residual standard deviation, automatic start | 2.6009740065 | 2.60097400647 | 11.0 | 8 digits | pass |

**StRD nonlinear regression: Bennett5 as a typed equation** — certified (NIST). Reference: NIST Statistical Reference Datasets, Bennett5 (data/Bennett5.dat).
  NIST difficulty: higher.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| b1, start 1 | -2523.5058043 | -2523.5058043 | 12.2 | 8 digits | pass |
| SE of b1, start 1 | 297.15175411 | 297.151754109 | 11.7 | 7 digits | pass |
| b2, start 1 | 46.736564644 | 46.7365646436 | 11.0 | 8 digits | pass |
| SE of b2, start 1 | 1.2448871856 | 1.24488718555 | 10.4 | 7 digits | pass |
| b3, start 1 | 0.93218483193 | 0.932184831933 | 11.5 | 8 digits | pass |
| SE of b3, start 1 | 0.020272299378 | 0.0202722993783 | 10.9 | 7 digits | pass |
| Residual sum of squares, start 1 | 0.00052404744073 | 0.000524047440726 | 11.2 | 8 digits | pass |
| Residual standard deviation, start 1 | 0.0018629312528 | 0.00186293125276 | 10.6 | 8 digits | pass |
| b1, start 2 | -2523.5058043 | -2523.5058043 | 12.0 | 8 digits | pass |
| SE of b1, start 2 | 297.15175411 | 297.151754109 | 11.7 | 7 digits | pass |
| b2, start 2 | 46.736564644 | 46.7365646436 | 11.0 | 8 digits | pass |
| SE of b2, start 2 | 1.2448871856 | 1.24488718555 | 10.4 | 7 digits | pass |
| b3, start 2 | 0.93218483193 | 0.932184831933 | 11.5 | 8 digits | pass |
| SE of b3, start 2 | 0.020272299378 | 0.0202722993783 | 10.9 | 7 digits | pass |
| Residual sum of squares, start 2 | 0.00052404744073 | 0.000524047440726 | 11.2 | 8 digits | pass |
| Residual standard deviation, start 2 | 0.0018629312528 | 0.00186293125276 | 10.6 | 8 digits | pass |
| Residual sum of squares, automatic start | 0.00052404744073 | 0.000524047440726 | 11.2 | 8 digits | pass |
| Residual standard deviation, automatic start | 0.0018629312528 | 0.00186293125276 | 10.6 | 8 digits | pass |

**Competitive binding and enzyme IC50: Ki by Cheng–Prusoff** — independent implementation. Reference: R nls, confint and anova; the Cheng–Prusoff relation applied to R's IC50.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| competitive_ki: Ki = IC50 / factor | 14.9558120994 | 14.9558120757 | 8.8 | 6 digits | pass |
| competitive_ki: SE of Ki | 0.595863289582 | 0.595863278102 | 7.7 | 5 digits | pass |
| competitive_ki: IC50 | 46.1137539733 | 46.1137539 | 8.8 | 6 digits | pass |
| ki_enzyme: Ki = IC50 / factor | 12.5764783563 | 12.5764783364 | 8.8 | 6 digits | pass |
| ki_enzyme: SE of Ki | 0.501066857148 | 0.501066847495 | 7.7 | 5 digits | pass |
| ki_enzyme: IC50 | 46.1137539733 | 46.1137539 | 8.8 | 6 digits | pass |

**Tight-binding inhibitor (Morrison equation)** — independent implementation. Reference: R nls, confint and anova.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| V0 | 100.290047894 | 100.290047877 | 9.8 | 6 digits | pass |
| Ki | 0.378921027114 | 0.378921028139 | 8.6 | 6 digits | pass |
| SE of Ki | 0.0248711907844 | 0.0248711923336 | 7.2 | 5 digits | pass |
| Profile CI of Ki, lower | 0.32651972399 | 0.326519696721 | 7.1 | 3 digits | pass |
| Profile CI of Ki, upper | 0.436682909064 | 0.436679331052 | 5.1 | 3 digits | pass |

**Typed equations with abs, max and floor (where complex-step derivatives fail)** — independent implementation. Reference: R lm with the break point found by optimize; standard errors from the written-out derivatives.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| abs: a | 4.12766116262 | 4.1276611589 | 9.0 | 5 digits | pass |
| abs: SE of a | 0.120266314264 | 0.120266314264 | 14.1 | 4 digits | pass |
| abs: b | 1.78855512081 | 1.78855512215 | 9.1 | 5 digits | pass |
| abs: SE of b | 0.0195834147542 | 0.0195834147542 | 14.6 | 4 digits | pass |
| abs: c | 7.30592780246 | 7.30592780989 | 9.0 | 5 digits | pass |
| abs: SE of c | 0.0397642852265 | 0.0397642851673 | 8.8 | 4 digits | pass |
| max: a | 2.01918745951 | 2.01918746272 | 8.8 | 5 digits | pass |
| max: SE of a | 0.0654003884052 | 0.0654003884052 | ≥15 | 4 digits | pass |
| max: b | 0.676628707313 | 0.67662870865 | 8.7 | 5 digits | pass |
| max: SE of b | 0.0174444113687 | 0.0174444113687 | 14.9 | 4 digits | pass |
| max: c | 8.63961077379 | 8.63961079382 | 8.6 | 5 digits | pass |
| max: SE of c | 0.198700101706 | 0.198700100921 | 8.4 | 4 digits | pass |
| floor: a | 0.942697113798 | 0.942697113798 | 14.5 | 5 digits | pass |
| floor: SE of a | 0.08858969627 | 0.08858969627 | ≥15 | 4 digits | pass |
| floor: b | 2.49574649526 | 2.49574649526 | ≥15 | 5 digits | pass |
| floor: SE of b | 0.0348459415733 | 0.0348459415733 | 14.6 | 4 digits | pass |

**4-parameter logistic on ELISA data, with profile-likelihood intervals** — independent implementation. Reference: R nls and confint (profile likelihood); R data set DNase, run 1.
  R interpolates its profile with a spline, so about three digits is the agreement to expect for the profile limits.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Parameter (Bottom, Top, EC50, Hill) (worst of 4) | -0.00789716161733 | -0.00789717436609 | 5.8 | 5 digits | pass |
| Standard error (worst of 4) | 0.460889287285 | 0.460889396533 | 6.6 | 6 digits | pass |
| Profile 95% CI lower (worst of 4) | -0.0488294736024 | -0.0488261683178 | 4.2 | 3 digits | pass |
| Profile 95% CI upper (worst of 4) | 0.0279594297299 | 0.0279615245058 | 4.1 | 3 digits | pass |
| Sum of squares | 0.00470725495816 | 0.00470725495816 | 13.1 | 9 digits | pass |
| AICc | -114.099825192 | -114.099825192 | 13.9 | 8 digits | pass |
| Replicates (lack of fit) F | 8.76559167103 | 8.76559167103 | 13.0 | 6 digits | pass |
| Replicates test P | 0.00507061895311 | 0.00507061895311 | 12.5 | 6 digits | pass |

**Michaelis–Menten kinetics, two data sets and the shared-curve F test** — independent implementation. Reference: R nls and anova; R data set Puromycin.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| treated: Vmax — R stops at a relative offset of 1e-6 | 212.683727374 | 212.683743143 | 7.1 | 5 digits | pass |
| treated: Km | 0.0641212571145 | 0.0641212816816 | 6.4 | 5 digits | pass |
| treated: SE of Vmax | 6.94715429752 | 6.94715516004 | 6.9 | 6 digits | pass |
| treated: SE of Km | 0.00828094687226 | 0.00828094949848 | 6.5 | 6 digits | pass |
| untreated: Vmax — R stops at a relative offset of 1e-6 | 160.280050205 | 160.280046183 | 7.6 | 5 digits | pass |
| untreated: Km | 0.0477081907242 | 0.0477081845059 | 6.9 | 5 digits | pass |
| untreated: SE of Vmax | 6.48024578212 | 6.48024550485 | 7.4 | 6 digits | pass |
| untreated: SE of Km | 0.00778187605048 | 0.00778187524205 | 7.0 | 6 digits | pass |
| Shared curve: F | 24.1376690339 | 24.1376690339 | 12.3 | 7 digits | pass |
| Shared curve: P | 6.0747479782e-06 | 6.07474797818e-06 | 11.5 | 6 digits | pass |

**Weighted fits: 1/Y² (observed) and 1/Y² (fitted, reweighted)** — independent implementation. Reference: R nls with weights; reweighting iterated in R; a fixed 16-point dose–response set.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| 1/y2_obs parameter (worst of 4) | 2.13880432864 | 2.13880429075 | 7.8 | 6 digits | pass |
| 1/y2_obs SE (worst of 4) | 0.309613433857 | 0.309613424347 | 7.5 | 5 digits | pass |
| 1/y2 parameter (worst of 4) | 2.08216874142 | 2.08216871386 | 7.9 | 6 digits | pass |

**The same 4-parameter fit with concentrations in mol/L** — independent implementation. Reference: R nls on the same data in µmol/L; EC50 and its standard error must scale exactly.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| X mol/L (×1e-6): EC50 | 1.96996025984e-06 | 1.96996026159e-06 | 9.1 | 7 digits | pass |
| X mol/L (×1e-6): SE of EC50 | 1.47589542874e-07 | 1.47589543567e-07 | 8.3 | 6 digits | pass |
| X mol/L (×1e-6): Hill slope | 1.00200683876 | 1.00200683444 | 8.4 | 7 digits | pass |
| X ×1e-12: EC50 | 1.96996025984e-12 | 1.96996026159e-12 | 9.1 | 7 digits | pass |
| X ×1e-12: SE of EC50 | 1.47589542874e-13 | 1.47589543567e-13 | 8.3 | 6 digits | pass |
| X ×1e-12: Hill slope | 1.00200683876 | 1.00200683444 | 8.4 | 7 digits | pass |
| X ×1e6: EC50 | 1969960.25984 | 1969960.26159 | 9.1 | 7 digits | pass |
| X ×1e6: SE of EC50 | 147589.542874 | 147589.543567 | 8.3 | 6 digits | pass |
| X ×1e6: Hill slope | 1.00200683876 | 1.00200683444 | 8.4 | 7 digits | pass |

**Built-in model “linear”** — independent implementation. Reference: R nls with analytic derivatives; a fixed synthetic data set.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Parameter (worst of 2) | 2.04359460815 | 2.04359460815 | ≥15 | 5 digits | pass |
| Standard error (worst of 2) | 0.0723262291284 | 0.0723262291284 | ≥15 | 4 digits | pass |
| Sum of squares | 0.494954002455 | 0.494954002455 | ≥15 | 8 digits | pass |

**Built-in model “cubic”** — independent implementation. Reference: R nls with analytic derivatives; a fixed synthetic data set.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Parameter (worst of 4) | 1.74173981057 | 1.74173981057 | 14.2 | 5 digits | pass |
| Standard error (worst of 4) | 0.228191731506 | 0.228191731506 | 14.5 | 4 digits | pass |
| Sum of squares | 3.73330895108 | 3.73330895108 | 14.4 | 8 digits | pass |

**Built-in model “3pl”** — independent implementation. Reference: R nls with analytic derivatives; a fixed synthetic data set.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Parameter (worst of 3) | 5.72732196815 | 5.72732259577 | 7.0 | 5 digits | pass |
| Standard error (worst of 3) | 0.110259302524 | 0.110259310257 | 7.2 | 4 digits | pass |
| Sum of squares | 31.7870339679 | 31.7870339679 | 12.9 | 8 digits | pass |

**Built-in model “hill”** — independent implementation. Reference: R nls with analytic derivatives; a fixed synthetic data set.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Parameter (worst of 3) | 1.44174760039 | 1.44174780339 | 6.9 | 5 digits | pass |
| Standard error (worst of 3) | 0.269919486911 | 0.269919362558 | 6.3 | 4 digits | pass |
| Sum of squares | 30.7863319647 | 30.7863319647 | 12.3 | 8 digits | pass |

**Built-in model “one_site_total”** — independent implementation. Reference: R nls with analytic derivatives; a fixed synthetic data set.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Parameter (worst of 4) | 0.360742786502 | 0.36074087105 | 5.3 | 5 digits | pass |
| Standard error (worst of 4) | 16.6302982047 | 16.6303182093 | 5.9 | 4 digits | pass |
| Sum of squares | 23.6610169737 | 23.6610169737 | 12.1 | 8 digits | pass |

**Built-in model “exp_decay”** — independent implementation. Reference: R nls with analytic derivatives; a fixed synthetic data set.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Parameter (worst of 3) | 10.6393625494 | 10.6393625615 | 8.9 | 5 digits | pass |
| Standard error (worst of 3) | 0.555171285679 | 0.555171285234 | 9.1 | 4 digits | pass |
| Sum of squares | 25.7887859674 | 25.7887859674 | ≥15 | 8 digits | pass |

**Built-in model “exp_growth”** — independent implementation. Reference: R nls with analytic derivatives; a fixed synthetic data set.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Parameter (worst of 2) | 2.04722653808 | 2.04722653569 | 8.9 | 5 digits | pass |
| Standard error (worst of 2) | 0.086734948072 | 0.0867349480097 | 9.1 | 4 digits | pass |
| Sum of squares | 6.98952201574 | 6.98952201574 | ≥15 | 8 digits | pass |

**Built-in model “log_line”** — independent implementation. Reference: R nls with analytic derivatives; a fixed synthetic data set.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Parameter (worst of 2) | 3.04960750006 | 3.04960750006 | 14.8 | 5 digits | pass |
| Standard error (worst of 2) | 0.0248804641268 | 0.0248804641268 | 15.0 | 4 digits | pass |
| Sum of squares | 0.218894950611 | 0.218894950611 | 14.9 | 8 digits | pass |

**Built-in model “gompertz”** — independent implementation. Reference: R nls with analytic derivatives; a fixed synthetic data set.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Parameter (worst of 3) | 5.66621216145 | 5.66621229412 | 7.6 | 5 digits | pass |
| Standard error (worst of 3) | 0.0111332090784 | 0.0111332089816 | 8.1 | 4 digits | pass |
| Sum of squares | 37.1786343724 | 37.1786343724 | 14.1 | 8 digits | pass |

**Same data in another unit (×10⁻⁹ and ×10⁹):** pass. 42 unit-free statistics (P values, test statistics, ratios) compared to 4 significant digits.

### Interpolate a standard curve

**Reading unknowns off a 4PL ELISA standard curve** — independent implementation. Reference: R nls, inverted algebraically; R data set DNase, run 1.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Interpolated concentration (worst of 4) | 1.12560084071 | 1.12560082724 | 7.9 | 7 digits | pass |
| Interpolated concentration (concentrations ×1e-9) (worst of 4) | 1.12560084071e-09 | 1.12560082724e-09 | 7.9 | 7 digits | pass |

**95% intervals of interpolated concentrations** — independent implementation. Reference: R: where the delta-method confidence and prediction bands of the nls fit cross the signal; R data set DNase.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Interval limits (curve only) (worst of 8) | 0.144033339596 | 0.14403334264 | 7.7 | 4 digits | pass |
| Interval limits (curve + one measurement) (worst of 8) | 0.0921946342594 | 0.0921946413718 | 7.1 | 4 digits | pass |

### Area under the curve

**Area under the curve (trapezoid rule)** — independent implementation. Reference: scikit-learn metrics.auc; R data set Indometh.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Area (worst of 3) | 1.55375 | 1.55375 | ≥15 | 12 digits | pass |

**Same data in another unit (×10⁻⁹ and ×10⁹):** pass. 2 unit-free statistics (P values, test statistics, ratios) compared to 4 significant digits.

### Global curve fit (shared parameters)

**StRD nonlinear regression: Nelson as a global fit** — certified (NIST). Reference: NIST Statistical Reference Datasets, Nelson (data/Nelson.dat).
  The response is log(y) and the second predictor (temperature) is the known value of each of the four data sets; all parameters are shared.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| b1, start 1 | 2.5906836021 | 2.59068360214 | 10.9 | 8 digits | pass |
| SE of b1, start 1 | 0.019149996413 | 0.0191499964125 | 10.6 | 7 digits | pass |
| b2, start 1 | 5.6177717026e-09 | 5.61777170265e-09 | 11.1 | 8 digits | pass |
| SE of b2, start 1 | 6.112409654e-09 | 6.11240965402e-09 | 11.5 | 7 digits | pass |
| b3, start 1 | -0.057701013174 | -0.0577010131744 | 11.1 | 8 digits | pass |
| SE of b3, start 1 | 0.0039572366543 | 0.00395723665434 | 11.0 | 7 digits | pass |
| Residual sum of squares, start 1 | 3.7976833176 | 3.79768331765 | 10.9 | 8 digits | pass |
| Residual standard deviation, start 1 | 0.1743028013 | 0.1743028013 | 11.7 | 8 digits | pass |
| b1, start 2 | 2.5906836021 | 2.59068360214 | 10.9 | 8 digits | pass |
| SE of b1, start 2 | 0.019149996413 | 0.0191499964125 | 10.6 | 7 digits | pass |
| b2, start 2 | 5.6177717026e-09 | 5.61777170265e-09 | 11.1 | 8 digits | pass |
| SE of b2, start 2 | 6.112409654e-09 | 6.11240965402e-09 | 11.6 | 7 digits | pass |
| b3, start 2 | -0.057701013174 | -0.0577010131744 | 11.1 | 8 digits | pass |
| SE of b3, start 2 | 0.0039572366543 | 0.00395723665434 | 11.0 | 7 digits | pass |
| Residual sum of squares, start 2 | 3.7976833176 | 3.79768331765 | 10.9 | 8 digits | pass |
| Residual standard deviation, start 2 | 0.1743028013 | 0.1743028013 | 11.7 | 8 digits | pass |
| b1, automatic start | 2.5906836021 | 2.59068360214 | 10.9 | 8 digits | pass |
| SE of b1, automatic start | 0.019149996413 | 0.0191499964125 | 10.6 | 7 digits | pass |
| b2, automatic start | 5.6177717026e-09 | 5.61777170265e-09 | 11.1 | 8 digits | pass |
| SE of b2, automatic start | 6.112409654e-09 | 6.11240965402e-09 | 11.5 | 7 digits | pass |
| b3, automatic start | -0.057701013174 | -0.0577010131744 | 11.1 | 8 digits | pass |
| SE of b3, automatic start | 0.0039572366543 | 0.00395723665434 | 11.0 | 7 digits | pass |
| Residual sum of squares, automatic start | 3.7976833176 | 3.79768331765 | 10.9 | 8 digits | pass |
| Residual standard deviation, automatic start | 0.1743028013 | 0.1743028013 | 11.7 | 8 digits | pass |

**Global Michaelis–Menten fit with a shared Km, and the test of each parameter** — independent implementation. Reference: R nls, confint and anova; R data set Puromycin.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Vmax [treated] | 208.63007059 | 208.630070508 | 9.4 | 6 digits | pass |
| SE of Vmax [treated] | 5.80399282008 | 5.80399286985 | 8.1 | 5 digits | pass |
| Vmax [untreated] | 166.604097005 | 166.604096921 | 9.3 | 6 digits | pass |
| SE of Vmax [untreated] | 5.80742947193 | 5.80742958075 | 7.7 | 5 digits | pass |
| Km | 0.0579718330544 | 0.0579718329187 | 8.6 | 6 digits | pass |
| SE of Km | 0.00591017570596 | 0.00591017577358 | 7.9 | 5 digits | pass |
| Residual sum of squares | 2240.89143864 | 2240.89143864 | ≥15 | 8 digits | pass |
| Degrees of freedom | 20 | 20 | ≥15 | 15 digits | pass |
| Profile CI lower, Vmax [treated] | 196.393794246 | 196.393325333 | 5.6 | 3 digits | pass |
| Profile CI upper, Vmax [treated] | 221.508985323 | 221.508756505 | 6.0 | 3 digits | pass |
| Profile CI lower, Vmax [untreated] | 154.616928698 | 154.61648643 | 5.5 | 3 digits | pass |
| Profile CI upper, Vmax [untreated] | 179.251658852 | 179.251334905 | 5.7 | 3 digits | pass |
| Profile CI lower, Km [All (shared)] | 0.0459908061704 | 0.0459883366101 | 4.3 | 3 digits | pass |
| Profile CI upper, Km [All (shared)] | 0.07234273203 | 0.0723409896392 | 4.6 | 3 digits | pass |
| Km differs? F | 1.71816887058 | 1.71816887058 | 14.0 | 6 digits | pass |
| Km differs? P | 0.20555227241 | 0.20555227241 | 13.9 | 5 digits | pass |
| Vmax differs? F | 44.943324372 | 44.943324372 | ≥15 | 6 digits | pass |
| Vmax differs? P | 1.59394510005e-06 | 1.59394510005e-06 | 14.9 | 5 digits | pass |

**Global association kinetics: kon, koff and Kd over four ligand concentrations** — independent implementation. Reference: R nls, confint and anova.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| kon | 0.012068298231 | 0.0120682982302 | 10.2 | 6 digits | pass |
| SE of kon | 0.000150290890552 | 0.000150290891345 | 8.3 | 5 digits | pass |
| koff | 0.0632093884729 | 0.0632093884717 | 10.7 | 6 digits | pass |
| SE of koff | 0.00156831439043 | 0.00156831434819 | 7.6 | 5 digits | pass |
| Bmax | 120.930378823 | 120.930378826 | 10.6 | 6 digits | pass |
| SE of Bmax | 0.577563321871 | 0.577563319551 | 8.4 | 5 digits | pass |
| Residual sum of squares | 63.0382534589 | 63.0382534589 | 14.8 | 8 digits | pass |
| Kd = koff/kon | 5.23763891671 | 5.23763891694 | 10.4 | 6 digits | pass |
| Kd CI lower (delta method on log Kd) | 5.02985872233 | 5.02985872757 | 9.0 | 4 digits | pass |
| Dissociation half-life | 10.9658896772 | 10.9658896775 | 10.7 | 6 digits | pass |

**Association then dissociation, two concentrations fitted together** — independent implementation. Reference: R nls, confint and anova.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| kon | 0.00985293709974 | 0.00985293711109 | 8.9 | 6 digits | pass |
| SE of kon | 0.00023555409962 | 0.000235554089665 | 7.4 | 5 digits | pass |
| koff | 0.0808633810228 | 0.0808633810399 | 9.7 | 6 digits | pass |
| SE of koff | 0.00103513554938 | 0.00103513553243 | 7.8 | 5 digits | pass |
| Bmax | 91.0442060688 | 91.0442060321 | 9.4 | 6 digits | pass |
| SE of Bmax | 1.18140759948 | 1.18140755981 | 7.5 | 5 digits | pass |

**Enzyme inhibition: competitive and mixed, four inhibitor concentrations** — independent implementation. Reference: R nls, confint and anova; AICc differences from the residual sums of squares.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Vmax | 150.225464397 | 150.225464307 | 9.2 | 5 digits | pass |
| SE of Vmax | 1.29504097215 | 1.29504095284 | 7.8 | 4 digits | pass |
| Km | 11.9470103234 | 11.9470102979 | 8.7 | 5 digits | pass |
| SE of Km | 0.345122313035 | 0.345122312123 | 8.6 | 4 digits | pass |
| Ki | 3.57508408737 | 3.57508407187 | 8.4 | 5 digits | pass |
| SE of Ki | 0.197137522693 | 0.197137523968 | 8.2 | 4 digits | pass |
| Alpha | 5.9834938026 | 5.98349386618 | 8.0 | 5 digits | pass |
| SE of Alpha | 0.698198223572 | 0.698198221593 | 8.5 | 4 digits | pass |
| SS, competitive model | 960.010090502 | 960.010090502 | ≥15 | 7 digits | pass |
| AICc competitive − mixed | 96.5156553863 | 96.5156553863 | 15.0 | 5 digits | pass |
| Competitive Vmax | 141.623690369 | 141.623690297 | 9.3 | 5 digits | pass |
| Competitive SE of Vmax | 2.48338956255 | 2.48338954104 | 8.1 | 4 digits | pass |
| Competitive Km | 9.88577902893 | 9.88577901651 | 8.9 | 5 digits | pass |
| Competitive SE of Km | 0.639953383067 | 0.63995338334 | 9.4 | 4 digits | pass |
| Competitive Ki | 1.98902806643 | 1.98902806916 | 8.9 | 5 digits | pass |
| Competitive SE of Ki | 0.148620648837 | 0.148620651007 | 7.8 | 4 digits | pass |

**Parallel dose–response curves weighted by 1/Y²: shared plateaus, F test of the EC50s** — independent implementation. Reference: R nls, confint and anova.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Bottom | 6.02034657358 | 6.02034657344 | 10.6 | 5 digits | pass |
| SE of Bottom | 0.182992874909 | 0.182992877746 | 7.8 | 4 digits | pass |
| Top | 94.766053105 | 94.7660530812 | 9.6 | 5 digits | pass |
| SE of Top | 2.01404206019 | 2.01404207943 | 8.0 | 4 digits | pass |
| EC50 [A] | 1.38655820434 | 1.38655820259 | 8.9 | 5 digits | pass |
| SE of EC50 [A] | 0.0954129891611 | 0.0954129892347 | 9.1 | 4 digits | pass |
| EC50 [B] | 7.10623233486 | 7.10623233332 | 9.7 | 5 digits | pass |
| SE of EC50 [B] | 0.533098602089 | 0.533098609302 | 7.9 | 4 digits | pass |
| HillSlope [A] | 1.21567397626 | 1.21567397672 | 9.4 | 5 digits | pass |
| SE of HillSlope [A] | 0.0504686563955 | 0.0504686562903 | 8.7 | 4 digits | pass |
| HillSlope [B] | 1.09946835554 | 1.09946835576 | 9.7 | 5 digits | pass |
| SE of HillSlope [B] | 0.0457384893756 | 0.0457384894425 | 8.8 | 4 digits | pass |
| Weighted sum of squares | 0.071467457134 | 0.071467457134 | ≥15 | 7 digits | pass |
| EC50 differs? F | 393.458596027 | 393.458596027 | ≥15 | 5 digits | pass |
| EC50 differs? P | 3.18309308155e-17 | 3.18309308155e-17 | ≥15 | 4 digits | pass |

### Contingency table: chi-square & Fisher's exact

**r × c table: chi-square, G test and Cramér's V** — independent implementation. Reference: R chisq.test; R data set HairEyeColor (male students).

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Chi-square | 41.280288791 | 41.280288791 | ≥15 | 12 digits | pass |
| df | 9 | 9 | ≥15 | 15 digits | pass |
| P | 4.44727947369e-06 | 4.44727947369e-06 | ≥15 | 9 digits | pass |
| G statistic | 44.4449109946 | 44.4449109946 | 15.0 | 12 digits | pass |
| Cramér's V | 0.222079583589 | 0.222079583589 | 14.8 | 12 digits | pass |

**r × c table: exact Fisher–Freeman–Halton test** — independent implementation. Reference: R fisher.test; R data set mtcars (cylinders by gears).

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Exact P | 8.25971568462e-05 | 8.25971568462e-05 | 13.7 | 9 digits | pass |

**2 × 2 table: tests and effect sizes** — independent implementation. Reference: R chisq.test, fisher.test, prop.test and interval definitions written out in R (counts 15, 5, 7, 18).

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Chi-square | 9.8226284585 | 9.8226284585 | ≥15 | 12 digits | pass |
| Chi-square with Yates | 8.03174407115 | 8.03174407115 | ≥15 | 12 digits | pass |
| Yates P | 0.00459645591316 | 0.00459645591316 | ≥15 | 9 digits | pass |
| Fisher exact P | 0.00265140405285 | 0.00265140405285 | ≥15 | 9 digits | pass |
| Relative risk | 2.67857142857 | 2.67857142857 | ≥15 | 11 digits | pass |
| Relative risk (Koopman CI), lower | 1.42935758372 | 1.42935758378 | 10.4 | 6 digits | pass |
| Relative risk (Koopman CI), upper | 5.43685079879 | 5.43685078817 | 8.7 | 6 digits | pass |
| Odds ratio | 7.71428571429 | 7.71428571429 | ≥15 | 11 digits | pass |
| Odds ratio (Baptista–Pike CI), lower | 1.85416021866 | 1.85416021866 | 14.9 | 6 digits | pass |
| Odds ratio (Baptista–Pike CI), upper | 30.132789249 | 30.132789249 | 14.8 | 6 digits | pass |
| Risk difference | 0.47 | 0.47 | ≥15 | 11 digits | pass |
| Risk difference (Newcombe CI), lower | 0.176479266577 | 0.176479266577 | 14.7 | 9 digits | pass |
| Risk difference (Newcombe CI), upper | 0.664667552654 | 0.664667552654 | ≥15 | 9 digits | pass |
| Sensitivity | 0.681818181818 | 0.681818181818 | ≥15 | 12 digits | pass |
| Sensitivity CI (Wilson), lower | 0.47318597741 | 0.47318597741 | 14.9 | 9 digits | pass |
| Specificity | 0.782608695652 | 0.782608695652 | ≥15 | 12 digits | pass |
| Relative risk, Katz CI, lower | 1.36026648837 | 1.36026648837 | ≥15 | 10 digits | pass |
| Relative risk, Katz CI, upper | 5.27451419212 | 5.27451419212 | ≥15 | 10 digits | pass |
| Odds ratio, Woolf CI, lower | 2.02676839017 | 2.02676839017 | 15.0 | 10 digits | pass |
| Odds ratio, Woolf CI, upper | 29.3621137818 | 29.3621137818 | ≥15 | 10 digits | pass |
| Risk difference, Wald CI, lower | 0.211173416408 | 0.211173416408 | 14.7 | 10 digits | pass |
| Risk difference, Wald CI, upper | 0.728826583592 | 0.728826583592 | ≥15 | 10 digits | pass |

**2 × 2 table with a rare outcome** — independent implementation. Reference: as above (the aspirin/myocardial infarction counts of the Physicians' Health Study as given in statistics textbooks: 104, 10933, 189, 10845).

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Chi-square | 25.0138839672 | 25.0138839672 | 14.8 | 12 digits | pass |
| Chi-square with Yates | 24.4290565152 | 24.4290565152 | 14.8 | 12 digits | pass |
| Yates P | 7.70970754751e-07 | 7.70970754751e-07 | ≥15 | 9 digits | pass |
| Fisher exact P | 5.03283559972e-07 | 5.03283559972e-07 | 15.0 | 9 digits | pass |
| Relative risk | 0.55011498121 | 0.55011498121 | ≥15 | 11 digits | pass |
| Relative risk (Koopman CI), lower | 0.433893532583 | 0.433893531607 | 8.6 | 6 digits | pass |
| Relative risk (Koopman CI), upper | 0.697396846865 | 0.697396846927 | 10.1 | 6 digits | pass |
| Odds ratio | 0.545835456656 | 0.545835456656 | ≥15 | 11 digits | pass |
| Odds ratio (Baptista–Pike CI), lower | 0.427652376969 | 0.427652376969 | 12.7 | 6 digits | pass |
| Odds ratio (Baptista–Pike CI), upper | 0.694789278172 | 0.694789278172 | 13.0 | 6 digits | pass |
| Risk difference | -0.007706023976 | -0.007706023976 | ≥15 | 11 digits | pass |
| Risk difference (Newcombe CI), lower | -0.0107750837769 | -0.0107750837769 | ≥15 | 9 digits | pass |
| Risk difference (Newcombe CI), upper | -0.00470202974638 | -0.00470202974638 | ≥15 | 9 digits | pass |
| Sensitivity | 0.354948805461 | 0.354948805461 | ≥15 | 12 digits | pass |
| Sensitivity CI (Wilson), lower | 0.302360135042 | 0.302360135042 | ≥15 | 9 digits | pass |
| Specificity | 0.497979612453 | 0.497979612453 | ≥15 | 12 digits | pass |
| Relative risk, Katz CI, lower | 0.433673115909 | 0.433673115909 | 14.9 | 10 digits | pass |
| Relative risk, Katz CI, upper | 0.697821657489 | 0.697821657489 | ≥15 | 10 digits | pass |
| Odds ratio, Woolf CI, lower | 0.429040967942 | 0.429040967942 | ≥15 | 10 digits | pass |
| Odds ratio, Woolf CI, upper | 0.694424001446 | 0.694424001446 | ≥15 | 10 digits | pass |
| Risk difference, Wald CI, lower | -0.010724297277 | -0.010724297277 | 14.6 | 10 digits | pass |
| Risk difference, Wald CI, upper | -0.00468775067505 | -0.00468775067505 | ≥15 | 10 digits | pass |

**Chi-square test for trend (Cochran–Armitage)** — independent implementation. Reference: R prop.trend.test; smokers among lung cancer patients as printed in ?prop.trend.test.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Chi-square for trend | 8.2249222852 | 8.2249222852 | 14.4 | 11 digits | pass |
| P | 0.00413189747764 | 0.00413189747764 | 13.8 | 9 digits | pass |
| Test for trend analysis: chi-square | 8.2249222852 | 8.2249222852 | 14.4 | 11 digits | pass |
| Test for trend analysis: P | 0.00413189747764 | 0.00413189747764 | 13.7 | 9 digits | pass |

### Binomial & chi-square goodness of fit

**Binomial test and chi-square goodness of fit** — independent implementation. Reference: R binom.test and chisq.test.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Exact binomial P | 0.382491559575 | 0.382491559575 | ≥15 | 9 digits | pass |
| Clopper–Pearson CI, lower | 0.707668264079 | 0.707668264079 | ≥15 | 9 digits | pass |
| Clopper–Pearson CI, upper | 0.765406558242 | 0.765406558242 | ≥15 | 9 digits | pass |
| Goodness-of-fit chi-square | 0.470023980815 | 0.470023980815 | ≥15 | 11 digits | pass |
| Goodness-of-fit P | 0.925425895104 | 0.925425895104 | ≥15 | 9 digits | pass |

### McNemar's test (paired proportions)

**McNemar's test** — independent implementation. Reference: R mcnemar.test and binom.test; counts of the ?mcnemar.test example.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Exact P | 3.71593613957e-05 | 3.71593613957e-05 | 13.9 | 9 digits | pass |
| McNemar chi-square | 17.3559322034 | 17.3559322034 | 14.7 | 11 digits | pass |
| McNemar P | 3.09929344105e-05 | 3.09929344105e-05 | 14.8 | 9 digits | pass |
| With continuity correction: chi-square | 16.8177966102 | 16.8177966102 | ≥15 | 11 digits | pass |
| With continuity correction: P | 4.11456228135e-05 | 4.11456228135e-05 | ≥15 | 9 digits | pass |

### Confidence interval of a proportion

**Confidence intervals of a proportion** — independent implementation. Reference: R binom.test (Clopper–Pearson), prop.test (Wilson), Wald and Agresti–Coull formulas.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Clopper lower | 0.0581917003404 | 0.0581917003404 | ≥15 | 9 digits | pass |
| Clopper upper | 0.267396002497 | 0.267396002497 | 14.8 | 9 digits | pass |
| Wilson lower | 0.0695083342702 | 0.0695083342702 | ≥15 | 9 digits | pass |
| Wilson upper | 0.261861937106 | 0.261861937106 | 14.8 | 9 digits | pass |
| Wald lower | 0.0438218692205 | 0.0438218692205 | ≥15 | 9 digits | pass |
| Wald upper | 0.236178130779 | 0.236178130779 | ≥15 | 9 digits | pass |
| Agresti lower | 0.0663743434942 | 0.0663743434942 | ≥15 | 9 digits | pass |
| Agresti upper | 0.264995927882 | 0.264995927882 | 14.7 | 9 digits | pass |

### Overlap / enrichment test (hypergeometric)

**Overlap of two lists: hypergeometric tests** — independent implementation. Reference: R phyper and fisher.test.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| P enrichment | 4.46751355881e-10 | 4.46751355881e-10 | 14.8 | 9 digits | pass |
| P depletion | 0.999999999945 | 0.999999999945 | ≥15 | 9 digits | pass |
| Fisher two-sided P | 4.46751355881e-10 | 4.46751355881e-10 | ≥15 | 9 digits | pass |

### Cox proportional hazards regression

**Cox proportional hazards (Efron and Breslow ties)** — independent implementation. Reference: statsmodels PHReg and lifelines CoxPHFitter; survival data set lung.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| efron: coefficient (worst of 3) | 0.0110667645961 | 0.0110667645601 | 8.5 | 6 digits | pass |
| efron: standard error (worst of 3) | 0.00926741101437 | 0.0092674110137 | 10.1 | 6 digits | pass |
| efron: hazard ratio (worst of 3) | 1.58999118965 | 1.58999119005 | 9.6 | 6 digits | pass |
| breslow: coefficient (worst of 3) | 0.0110411363857 | 0.0110411363495 | 8.5 | 6 digits | pass |
| breslow: standard error (worst of 3) | 0.0092667701142 | 0.00926677011354 | 10.1 | 6 digits | pass |
| breslow: hazard ratio (worst of 3) | 1.58874920056 | 1.58874920097 | 9.6 | 6 digits | pass |
| Concordance | 0.637135493 | 0.637135493 | ≥15 | 3 digits | pass |
| Likelihood-ratio χ² | 30.500668773 | 30.5006687732 | 11.3 | 6 digits | pass |

**Same data in another unit (×10⁻⁹ and ×10⁹):** pass. 28 unit-free statistics (P values, test statistics, ratios) compared to 4 significant digits.

### Kaplan–Meier survival analysis

**Kaplan–Meier and log-rank test, two groups** — independent implementation. Reference: R survival (survfit, survdiff) and lifelines; survival data set aml.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Maintained: events | 7 | 7 | ≥15 | 15 digits | pass |
| Maintained: median | 31 | 31 | ≥15 | 12 digits | pass |
| Maintained: median CI lower | 13 | 13 | ≥15 | 12 digits | pass |
| Maintained: median CI upper | not defined | – | identical | 12 digits | pass |
| Maintained: restricted mean | 30.7386363636 | 30.7386363636 | 14.9 | 10 digits | pass |
| Maintained: SE of restricted mean | 4.11408624001 | 4.11408624001 | ≥15 | 9 digits | pass |
| Nonmaintained: events | 11 | 11 | ≥15 | 15 digits | pass |
| Nonmaintained: median | 23 | 23 | ≥15 | 12 digits | pass |
| Nonmaintained: median CI lower | 5 | 5 | ≥15 | 12 digits | pass |
| Nonmaintained: median CI upper | 33 | 33 | ≥15 | 12 digits | pass |
| Nonmaintained: restricted mean | 22.7083333333 | 22.7083333333 | 14.8 | 10 digits | pass |
| Nonmaintained: SE of restricted mean | 4.18094198103 | 4.18094198103 | 15.0 | 9 digits | pass |
| S(t) (worst of 6) | 0.909090909091 | 0.909090909091 | ≥15 | 11 digits | pass |
| Greenwood SE (worst of 6) | 0.138715169135 | 0.138715169135 | 14.6 | 10 digits | pass |
| 95% CI (log-log) lower (worst of 6) | 0.270138924085 | 0.270138924085 | 15.0 | 9 digits | pass |
| 95% CI (log-log) upper (worst of 6) | 0.986673822668 | 0.986673822668 | ≥15 | 9 digits | pass |
| Number at risk (worst of 6) | 10 | 10 | ≥15 | 15 digits | pass |
| Log-rank χ² | 3.39638869898 | 3.39638869898 | ≥15 | 10 digits | pass |
| Log-rank P | 0.0653393220405 | 0.0653393220405 | 14.5 | 8 digits | pass |
| Expected events (worst of 2) | 10.6893359923 | 10.6893359923 | 14.7 | 10 digits | pass |
| Mantel–Haenszel hazard ratio | 0.39828151442 | 0.39828151442 | 14.3 | 9 digits | pass |
| Gehan–Breslow–Wilcoxon χ² | 2.72331154684 | 2.72331154684 | ≥15 | 10 digits | pass |
| Gehan–Breslow–Wilcoxon P | 0.0988926513652 | 0.0988926513652 | 14.5 | 8 digits | pass |
| Tarone–Ware χ² | 2.98160362201 | 2.98160362201 | 14.7 | 10 digits | pass |
| Tarone–Ware P | 0.0842157942838 | 0.0842157942838 | 14.3 | 8 digits | pass |

**Kaplan–Meier, four groups and the trend test** — independent implementation. Reference: R survival; trend statistic written out in R from the log-rank scores; survival data set veteran.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| squamous: events | 31 | 31 | ≥15 | 15 digits | pass |
| squamous: median | 118 | 118 | ≥15 | 12 digits | pass |
| squamous: median CI lower | 44 | 44 | ≥15 | 12 digits | pass |
| squamous: median CI upper | 242 | 242 | ≥15 | 12 digits | pass |
| squamous: restricted mean | 113.804010025 | 113.804010025 | 14.5 | 10 digits | pass |
| squamous: SE of restricted mean | 12.370308315 | 12.370308315 | 14.5 | 9 digits | pass |
| smallcell: events | 45 | 45 | ≥15 | 15 digits | pass |
| smallcell: median | 51 | 51 | ≥15 | 12 digits | pass |
| smallcell: median CI lower | 24 | 24 | ≥15 | 12 digits | pass |
| smallcell: median CI upper | 61 | 61 | ≥15 | 12 digits | pass |
| smallcell: restricted mean | 64.2064686214 | 64.2064686214 | ≥15 | 10 digits | pass |
| smallcell: SE of restricted mean | 8.28588242128 | 8.28588242128 | ≥15 | 9 digits | pass |
| adeno: events | 26 | 26 | ≥15 | 15 digits | pass |
| adeno: median | 51 | 51 | ≥15 | 12 digits | pass |
| adeno: median CI lower | 24 | 24 | ≥15 | 12 digits | pass |
| adeno: median CI upper | 90 | 90 | ≥15 | 12 digits | pass |
| adeno: restricted mean | 65.5555555556 | 65.5555555556 | ≥15 | 10 digits | pass |
| adeno: SE of restricted mean | 9.93028587986 | 9.93028587986 | ≥15 | 9 digits | pass |
| large: events | 26 | 26 | ≥15 | 15 digits | pass |
| large: median | 156 | 156 | ≥15 | 12 digits | pass |
| large: median CI lower | 100 | 100 | ≥15 | 12 digits | pass |
| large: median CI upper | 216 | 216 | ≥15 | 12 digits | pass |
| large: restricted mean | 128.037037037 | 128.037037037 | ≥15 | 10 digits | pass |
| large: SE of restricted mean | 11.9857576068 | 11.9857576068 | 14.6 | 9 digits | pass |
| S(t) (worst of 12) | 0.37037037037 | 0.37037037037 | 14.9 | 11 digits | pass |
| Greenwood SE (worst of 12) | 0.071305502153 | 0.071305502153 | ≥15 | 10 digits | pass |
| 95% CI (log-log) lower (worst of 12) | 0.00299855961872 | 0.00299855961872 | 14.6 | 9 digits | pass |
| 95% CI (log-log) upper (worst of 12) | 0.202010423884 | 0.202010423884 | 14.7 | 9 digits | pass |
| Number at risk (worst of 12) | 27 | 27 | ≥15 | 15 digits | pass |
| Log-rank χ² | 25.4037003458 | 25.4037003458 | ≥15 | 10 digits | pass |
| Log-rank P | 1.27124593901e-05 | 1.27124593901e-05 | 13.8 | 8 digits | pass |
| Expected events (worst of 4) | 30.1020793268 | 30.1020793268 | 14.8 | 10 digits | pass |
| Log-rank test for trend χ² | 0.54619845097 | 0.54619845097 | 13.9 | 10 digits | pass |

**Worked examples with published results** — published worked example. Reference: Examples and expected values shipped with SciPy's survival tests (scipy/stats/tests/test_survival.py), which cite the sources: Boston University BS704 (Kaplan–Meier) and Bland & Altman, BMJ 2004 (log-rank).

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Example 2: S(8) — published to three decimals | 0.9 | 0.9 | differs by 0 | ±0.001 | pass |
| Example 2: S(12) — published to three decimals | 0.788 | 0.7875 | differs by 0.0005 | ±0.001 | pass |
| Example 2: S(14) — published to three decimals | 0.675 | 0.675 | differs by 0 | ±0.001 | pass |
| Example 2: S(20) — published to three decimals | 0.675 | 0.675 | differs by 0 | ±0.001 | pass |
| Example 2: S(21) — published to three decimals | 0.54 | 0.54 | differs by 0 | ±0.001 | pass |
| Example 2: S(26) — published to three decimals | 0.405 | 0.405 | differs by 0 | ±0.001 | pass |
| Example 2: S(27) — published to three decimals | 0.27 | 0.27 | differs by 5.6e-17 | ±0.001 | pass |
| Example 2: S(32) — published to three decimals | 0.27 | 0.27 | differs by 5.6e-17 | ±0.001 | pass |
| Example 2: S(40) — published to three decimals | 0.27 | 0.27 | differs by 5.6e-17 | ±0.001 | pass |
| Example 3: S(25) — published to three decimals | 1 | 1 | differs by 0 | ±0.001 | pass |
| Example 3: S(28) — published to three decimals | 0.875 | 0.875 | differs by 0 | ±0.001 | pass |
| Example 3: S(33) — published to three decimals | 0.75 | 0.75 | differs by 0 | ±0.001 | pass |
| Example 3: S(37) — published to three decimals | 0.75 | 0.75 | differs by 0 | ±0.001 | pass |
| Example 3: S(41) — published to three decimals | 0.6 | 0.6 | differs by 1.1e-16 | ±0.001 | pass |
| Example 3: S(43) — published to three decimals | 0.6 | 0.6 | differs by 1.1e-16 | ±0.001 | pass |
| Example 3: S(48) — published to three decimals | 0.6 | 0.6 | differs by 1.1e-16 | ±0.001 | pass |
| Example 4: S(1) — published to three decimals | 0.95 | 0.95 | differs by 0 | ±0.001 | pass |
| Example 4: S(2) — published to three decimals | 0.95 | 0.95 | differs by 0 | ±0.001 | pass |
| Example 4: S(3) — published to three decimals | 0.897 | 0.897222222222 | differs by 0.00022 | ±0.001 | pass |
| Example 4: S(5) — published to three decimals | 0.844 | 0.844444444444 | differs by 0.00044 | ±0.001 | pass |
| Example 4: S(6) — published to three decimals | 0.844 | 0.844444444444 | differs by 0.00044 | ±0.001 | pass |
| Example 4: S(9) — published to three decimals | 0.844 | 0.844444444444 | differs by 0.00044 | ±0.001 | pass |
| Example 4: S(10) — published to three decimals | 0.844 | 0.844444444444 | differs by 0.00044 | ±0.001 | pass |
| Example 4: S(11) — published to three decimals | 0.844 | 0.844444444444 | differs by 0.00044 | ±0.001 | pass |
| Example 4: S(12) — published to three decimals | 0.844 | 0.844444444444 | differs by 0.00044 | ±0.001 | pass |
| Example 4: S(13) — published to three decimals | 0.844 | 0.844444444444 | differs by 0.00044 | ±0.001 | pass |
| Example 4: S(14) — published to three decimals | 0.76 | 0.76 | differs by 1.1e-16 | ±0.001 | pass |
| Example 4: S(17) — published to three decimals | 0.676 | 0.675555555556 | differs by 0.00044 | ±0.001 | pass |
| Example 4: S(18) — published to three decimals | 0.676 | 0.675555555556 | differs by 0.00044 | ±0.001 | pass |
| Example 4: S(19) — published to three decimals | 0.676 | 0.675555555556 | differs by 0.00044 | ±0.001 | pass |
| Example 4: S(21) — published to three decimals | 0.676 | 0.675555555556 | differs by 0.00044 | ±0.001 | pass |
| Example 4: S(23) — published to three decimals | 0.507 | 0.506666666667 | differs by 0.00033 | ±0.001 | pass |
| Example 4: S(24) — published to three decimals | 0.507 | 0.506666666667 | differs by 0.00033 | ±0.001 | pass |
| Log-rank example 1: χ² | 6.91598157449 | 6.91598157449 | 12.7 | 9 digits | pass |
| Log-rank example 1: P | 0.008542873404 | 0.00854287340412 | 10.8 | 7 digits | pass |
| Log-rank example 2: χ² | 0.835004855038 | 0.835004855038 | 13.6 | 9 digits | pass |
| Log-rank example 2: P | 0.3608293039 | 0.360829303865 | 10.0 | 7 digits | pass |
| Log-rank example 3: χ² | 7.49659416854 | 7.49659416854 | 12.2 | 9 digits | pass |
| Log-rank example 3: P | 0.006181578637 | 0.00618157863746 | 10.1 | 7 digits | pass |

**Same data in another unit (×10⁻⁹ and ×10⁹):** pass. 12 unit-free statistics (P values, test statistics, ratios) compared to 4 significant digits.

### ROC curve analysis

**ROC curves, DeLong intervals and the comparison of two markers** — independent implementation. Reference: pROC (auc, ci.auc, roc.test); pROC data set aSAH.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| AUC of S100B | 0.731368563686 | 0.731368563686 | ≥15 | 12 digits | pass |
| AUC of WFNS grade | 0.823678861789 | 0.823678861789 | ≥15 | 12 digits | pass |
| 95% CI lower (DeLong) | 0.630118211762 | 0.630118211762 | ≥15 | 9 digits | pass |
| 95% CI upper (DeLong) | 0.83261891561 | 0.83261891561 | ≥15 | 9 digits | pass |
| DeLong z (absolute value) | 2.20898359144 | 2.20898359144 | ≥15 | 9 digits | pass |
| DeLong P | 0.0271757822292 | 0.0271757822292 | 14.5 | 8 digits | pass |

**Same data in another unit (×10⁻⁹ and ×10⁹):** pass. 144 unit-free statistics (P values, test statistics, ratios) compared to 4 significant digits.

### Bland–Altman method comparison

**Bland–Altman bias and limits of agreement** — independent implementation. Reference: the formulas of Bland & Altman (1986) written out in R; R data sets women (two scalings).
  The app follows Bland & Altman (1986): limits are bias ± 1.96 × SD (not ± 1.959964) and their standard error is the paper's approximation √(3·SD²/n). Software using the exact normal quantile and the exact standard error differs in the 4th–5th digit of the limits and in the 2nd–3rd digit of their confidence limits.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Bias | -4.102 | -4.102 | 15.0 | 11 digits | pass |
| SD of the differences | 1.60282429302 | 1.60282429302 | 14.6 | 11 digits | pass |
| Bias CI lower | -4.98961450784 | -4.98961450784 | ≥15 | 10 digits | pass |
| Lower limit of agreement | -7.24353561431 | -7.24353561431 | ≥15 | 10 digits | pass |
| Upper limit of agreement | -0.960464385687 | -0.960464385687 | ≥15 | 10 digits | pass |
| CI of lower limit, lower | -8.78092903944 | -8.78092903944 | ≥15 | 9 digits | pass |
| CI of upper limit, upper | 0.576929039436 | 0.576929039436 | ≥15 | 9 digits | pass |
| Proportional-bias slope | -0.047666165216 | -0.047666165216 | ≥15 | 9 digits | pass |

**Same data in another unit (×10⁻⁹ and ×10⁹):** pass. 2 unit-free statistics (P values, test statistics, ratios) compared to 4 significant digits.

### Intraclass correlation (ICC)

**Intraclass correlation coefficients** — independent implementation. Reference: psych::ICC; the ratings of Shrout & Fleiss (1979), as in ?psych::ICC.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| ICC (worst of 6) | 0.165741768405 | 0.165741768405 | 14.5 | 10 digits | pass |
| 95% CI lower (worst of 6) | 0.342464765034 | 0.342464765034 | 14.5 | 8 digits | pass |
| 95% CI upper (worst of 6) | 0.722560062328 | 0.722560062328 | ≥15 | 8 digits | pass |
| F (worst of 6) | 1.79467849224 | 1.79467849224 | ≥15 | 10 digits | pass |

**Same data in another unit (×10⁻⁹ and ×10⁹):** pass. 60 unit-free statistics (P values, test statistics, ratios) compared to 4 significant digits.

### Cohen's kappa (agreement between two raters)

**Cohen's kappa, unweighted and weighted** — independent implementation. Reference: psych::cohen.kappa (quadratic weights) and statsmodels cohens_kappa.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Kappa (none) | 0.493005595524 | 0.493005595524 | ≥15 | 11 digits | pass |
| SE (none) | 0.056743150408 | 0.056743150408 | ≥15 | 9 digits | pass |
| 95% CI lower (none) | 0.381791064354 | 0.381791064354 | ≥15 | 8 digits | pass |
| Kappa (linear) | 0.64880952381 | 0.64880952381 | ≥15 | 11 digits | pass |
| SE (linear) | 0.0476524223564 | 0.0476524223564 | ≥15 | 9 digits | pass |
| 95% CI lower (linear) | 0.555412492215 | 0.555412492215 | ≥15 | 8 digits | pass |
| Kappa (quadratic) | 0.783821871477 | 0.783821871477 | ≥15 | 11 digits | pass |
| SE (quadratic) | 0.0386703361372 | 0.0386703361372 | ≥15 | 9 digits | pass |
| 95% CI lower (quadratic) | 0.708029405378 | 0.708029405378 | ≥15 | 8 digits | pass |
| Kappa, psych | 0.493005595524 | 0.493005595524 | ≥15 | 11 digits | pass |
| Quadratic-weighted kappa, psych | 0.783821871477 | 0.783821871477 | ≥15 | 11 digits | pass |

### Principal component analysis (PCA)

**Principal component analysis** — independent implementation. Reference: R prcomp; R data set USArrests.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Eigenvalue (worst of 4) | 0.356563180581 | 0.356563180581 | 14.9 | 11 digits | pass |
| Loading PC1 (worst of 4) | 0.843976440338 | 0.843976440338 | ≥15 | 10 digits | pass |
| Score PC1 (worst of 8) | 0.0472298063469 | 0.0472298063469 | 13.5 | 9 digits | pass |
| Loading PC2 (worst of 4) | -0.187021128076 | -0.187021128076 | 14.9 | 10 digits | pass |
| Score PC2 (worst of 8) | -1.06242691953 | -1.06242691953 | 14.2 | 9 digits | pass |

**Same data in another unit (×10⁻⁹ and ×10⁹):** pass. 12 unit-free statistics (P values, test statistics, ratios) compared to 4 significant digits.

### K-means clustering

**K-means clustering** — independent implementation. Reference: R kmeans with 200 random starts; R data set USArrests.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Total within-cluster sum of squares | 56.4031734583 | 56.4031734569 | 10.6 | 10 digits | pass |
| Between-cluster sum of squares | 139.596826542 | 139.59682654 | 10.8 | 10 digits | pass |
| Cluster size (sorted) (worst of 4) | 8 | 8 | ≥15 | 15 digits | pass |

**Same data in another unit (×10⁻⁹ and ×10⁹):** pass. 56 unit-free statistics (P values, test statistics, ratios) compared to 4 significant digits.

### Hierarchical clustering

**Hierarchical clustering (Ward and average linkage)** — independent implementation. Reference: R hclust (ward.D2 and average) and cutree; R data set USArrests.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| ward: items in a different cluster | 0 | 0 | ≥15 | 15 digits | pass |
| ward: cophenetic correlation (as displayed) | 0.698 | 0.698 | ≥15 | 15 digits | pass |
| average: items in a different cluster | 0 | 0 | ≥15 | 15 digits | pass |
| average: cophenetic correlation (as displayed) | 0.718 | 0.718 | ≥15 | 15 digits | pass |

**Same data in another unit (×10⁻⁹ and ×10⁹):** pass. 48 unit-free statistics (P values, test statistics, ratios) compared to 4 significant digits.

### Reliability analysis (Cronbach's alpha)

**Cronbach's alpha and item statistics** — independent implementation. Reference: the alpha formulas written out in NumPy; R data set attitude.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Cronbach's alpha | 0.875732500767 | 0.875732500767 | ≥15 | 11 digits | pass |
| Standardized alpha | 0.87658461194 | 0.87658461194 | ≥15 | 11 digits | pass |
| Average inter-item correlation | 0.586869636315 | 0.586869636315 | ≥15 | 11 digits | pass |
| Alpha if item dropped (worst of 5) | 0.836669815796 | 0.836669815796 | ≥15 | 10 digits | pass |
| Item-rest correlation (worst of 5) | 0.756330148252 | 0.756330148252 | ≥15 | 10 digits | pass |

**Same data in another unit (×10⁻⁹ and ×10⁹):** pass. 8 unit-free statistics (P values, test statistics, ratios) compared to 4 significant digits.

### Exploratory factor analysis

**Maximum-likelihood factor analysis, two factors with varimax** — independent implementation. Reference: R stats::factanal (the app uses the psych package); R data set of six ability tests (ability.cov).

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Uniqueness (worst of 6) — two iterative optimisers | 0.0524411709843 | 0.0524411709843 | 12.6 | 3 digits | pass |
| Loading general, factor 1 | 0.49943782904 | 0.49943782904 | differs by 5e-15 | ±0.002 | pass |
| Loading picture, factor 1 | 0.156070079431 | 0.156070079431 | differs by 1e-15 | ±0.002 | pass |
| Loading blocks, factor 1 | 0.205786989959 | 0.205786989959 | differs by 5e-15 | ±0.002 | pass |
| Loading maze, factor 1 | 0.108530754441 | 0.108530754441 | differs by 4e-15 | ±0.002 | pass |
| Loading reading, factor 1 | 0.95624247028 | 0.95624247028 | differs by 6e-15 | ±0.002 | pass |
| Loading vocab, factor 1 | 0.784768183878 | 0.784768183878 | differs by 0 | ±0.002 | pass |
| Loading general, factor 2 | 0.543449046931 | 0.543449046931 | differs by 8e-15 | ±0.002 | pass |
| Loading picture, factor 2 | 0.621537989912 | 0.621537989912 | differs by 7e-15 | ±0.002 | pass |
| Loading blocks, factor 2 | 0.859925885384 | 0.859925885384 | differs by 1.8e-14 | ±0.002 | pass |
| Loading maze, factor 2 | 0.467761017323 | 0.467761017323 | differs by 2e-14 | ±0.002 | pass |
| Loading reading, factor 2 | 0.182096319922 | 0.182096319922 | differs by 3e-15 | ±0.002 | pass |
| Loading vocab, factor 2 | 0.224822136874 | 0.224822136874 | differs by 3e-15 | ±0.002 | pass |

**Same data in another unit (×10⁻⁹ and ×10⁹):** pass. 14 unit-free statistics (P values, test statistics, ratios) compared to 4 significant digits.

### Drug-combination synergy

**Synergy scores and combination index of a 6 × 6 matrix in triplicate** — independent implementation. Reference: the model definitions written out in R (curves fitted with minpack.lm, Loewe solved with uniroot, median-effect lines with lm).

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| HSA score | 11.548 | 11.548 | ≥15 | 9 digits | pass |
| HSA SEM | 0.56997309878 | 0.56997309878 | 14.8 | 9 digits | pass |
| HSA 95% CI low | 9.09560369065 | 9.09560369065 | ≥15 | 9 digits | pass |
| Bliss score | 4.88904133333 | 4.88904133333 | ≥15 | 9 digits | pass |
| Bliss SEM | 0.748497051638 | 0.748497051638 | ≥15 | 9 digits | pass |
| Bliss 95% CI low | 1.66851845089 | 1.66851845089 | 14.6 | 9 digits | pass |
| Loewe score | 8.16705499304 | 8.16705499397 | 9.9 | 4 digits | pass |
| Loewe SEM | 0.56542382528 | 0.565423822962 | 8.4 | 3 digits | pass |
| Loewe 95% CI low | 5.73423262773 | 5.73423263864 | 8.7 | 3 digits | pass |
| ZIP score | 5.13824470457 | 5.13824468691 | 8.5 | 4 digits | pass |
| ZIP SEM | 0.783800862131 | 0.783800857868 | 8.3 | 3 digits | pass |
| ZIP 95% CI low | 1.76582178554 | 1.76582178622 | 9.4 | 3 digits | pass |
| single-drug EC50 | 0.116947619101 | 0.116947619167 | 9.2 | 4 digits | pass |
| single-drug Hill slope | 1.44932270967 | 1.44932271077 | 9.1 | 4 digits | pass |
| single-drug maximum | 89.9298648179 | 89.9298648208 | 10.5 | 4 digits | pass |
| single-drug EC50 | 1.4089177444 | 1.40891774374 | 9.3 | 4 digits | pass |
| single-drug Hill slope | 1.24711334359 | 1.24711334334 | 9.7 | 4 digits | pass |
| single-drug maximum | 78.9091339526 | 78.9091339549 | 10.5 | 4 digits | pass |
| median-effect dose | 0.16451262808 | 0.16451262808 | 14.7 | 9 digits | pass |
| median-effect slope | 1.11268344752 | 1.11268344752 | 14.6 | 9 digits | pass |
| median-effect r | 0.991024734565 | 0.991024734565 | ≥15 | 9 digits | pass |
| median-effect dose | 2.81261266042 | 2.81261266042 | ≥15 | 9 digits | pass |
| median-effect slope | 0.955972020976 | 0.955972020976 | ≥15 | 9 digits | pass |
| median-effect r | 0.993354999158 | 0.993354999158 | ≥15 | 9 digits | pass |
| combination index (worst of 25) | 1.07965259605 | 1.07965259605 | 14.6 | 9 digits | pass |
| ZIP score, curves reaching 100 % | 4.15370516538 | 4.15370515974 | 8.9 | 4 digits | pass |

**A combination built to be exactly Bliss independent** — independent implementation. Reference: closed form: effects generated as E_A + E_B − E_A·E_B have no excess over Bliss.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Bliss score | 0 | 0 | differs by 0 | ±1e-09 | pass |
| EC50 of the first drug | 0.5 | 0.5 | ≥15 | 6 digits | pass |
| maximum of the second drug | 90 | 90 | ≥15 | 6 digits | pass |

### Pharmacokinetics (non-compartmental)

**Oral profiles of eight subjects with below-limit samples** — independent implementation. Reference: the non-compartmental definitions written out in R (areas of the exponential segments by numerical integration, terminal slopes with lm).

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| cmax, linear up / log down (worst of 8) | 1218.1 | 1218.1 | ≥15 | 12 digits | pass |
| tmax, linear up / log down (worst of 8) | 1 | 1 | ≥15 | 12 digits | pass |
| auc_last, linear up / log down (worst of 8) | 13669.6485602 | 13669.6485602 | 14.5 | 9 digits | pass |
| auc_inf, linear up / log down (worst of 8) | 11255.9457489 | 11255.9457489 | 14.5 | 9 digits | pass |
| half_life, linear up / log down (worst of 8) | 5.38770612822 | 5.38770612822 | 14.6 | 9 digits | pass |
| adj_r2, linear up / log down (worst of 8) | 0.999356323947 | 0.999356323947 | ≥15 | 8 digits | pass |
| lz_n, linear up / log down (worst of 8) | 3 | 3 | ≥15 | 12 digits | pass |
| mrt, linear up / log down (worst of 8) | 10.2306100158 | 10.2306100158 | 14.6 | 9 digits | pass |
| cl, linear up / log down (worst of 8) | 10.4947097965 | 10.4947097965 | 14.5 | 9 digits | pass |
| vz, linear up / log down (worst of 8) | 53.1235145147 | 53.1235145147 | 14.6 | 9 digits | pass |
| geometric mean of Cmax, Tablet | 1281.37422678 | 1281.37422678 | 14.4 | 9 digits | pass |
| geometric CV of Cmax, Tablet | 11.8796972987 | 11.8796972987 | ≥15 | 8 digits | pass |
| geometric mean of AUC 0–∞, Tablet | 11134.925291 | 11134.925291 | 14.7 | 9 digits | pass |
| geometric CV of AUC 0–∞, Tablet | 18.1736672599 | 18.1736672599 | 14.7 | 8 digits | pass |
| geometric mean of Cmax, Capsule | 1341.56879537 | 1341.56879537 | ≥15 | 9 digits | pass |
| geometric CV of Cmax, Capsule | 13.9012284153 | 13.9012284153 | ≥15 | 8 digits | pass |
| geometric mean of AUC 0–∞, Capsule | 12679.165725 | 12679.165725 | 14.5 | 9 digits | pass |
| geometric CV of AUC 0–∞, Capsule | 11.8464925097 | 11.8464925097 | ≥15 | 8 digits | pass |
| cmax, linear trapezoids (worst of 8) | 1218.1 | 1218.1 | ≥15 | 12 digits | pass |
| tmax, linear trapezoids (worst of 8) | 1 | 1 | ≥15 | 12 digits | pass |
| auc_last, linear trapezoids (worst of 8) | 10188.125 | 10188.125 | ≥15 | 9 digits | pass |
| auc_inf, linear trapezoids (worst of 8) | 15250.3224659 | 15250.3224659 | 14.5 | 9 digits | pass |
| half_life, linear trapezoids (worst of 8) | 5.38770612822 | 5.38770612822 | 14.6 | 9 digits | pass |
| adj_r2, linear trapezoids (worst of 8) | 0.999356323947 | 0.999356323947 | ≥15 | 8 digits | pass |
| lz_n, linear trapezoids (worst of 8) | 3 | 3 | ≥15 | 12 digits | pass |
| mrt, linear trapezoids (worst of 8) | 6.84383899022 | 6.84383899022 | ≥15 | 9 digits | pass |
| cl, linear trapezoids (worst of 8) | 9.55135704768 | 9.55135704768 | ≥15 | 9 digits | pass |
| vz, linear trapezoids (worst of 8) | 44.9310563202 | 44.9310563202 | 14.7 | 9 digits | pass |

**An intravenous bolus that follows one exponential exactly** — independent implementation. Reference: closed form of the one-compartment model: AUC = C0/k, MRT = 1/k, CL = dose/AUC, V = CL/k.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| C0 | 100 | 100 | ≥15 | 10 digits | pass |
| AUC 0–∞ | 333.333333333 | 333.333333333 | ≥15 | 10 digits | pass |
| half-life | 2.31049060187 | 2.31049060187 | ≥15 | 10 digits | pass |
| MRT | 3.33333333333 | 3.33333333333 | ≥15 | 10 digits | pass |
| clearance (L/h) | 0.03 | 0.03 | ≥15 | 10 digits | pass |
| volume of distribution (L) | 0.1 | 0.1 | ≥15 | 10 digits | pass |
| steady-state volume (L) | 0.1 | 0.1 | ≥15 | 10 digits | pass |

**A constant-rate infusion** — independent implementation. Reference: closed form of the one-compartment model with a finely sampled profile: AUC = dose/CL, MRT = 1/k.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| AUC 0–∞ | 20 | 19.9999918027 | 6.4 | 5 digits | pass |
| half-life | 2.77258872224 | 2.77258872224 | ≥15 | 8 digits | pass |
| MRT | 4 | 4.00000495238 | 5.9 | 4 digits | pass |
| clearance (L/h) | 5 | 5.00000204932 | 6.4 | 5 digits | pass |
| volume of distribution (L) | 20 | 20.0000081973 | 6.4 | 5 digits | pass |

### Sample size & power: t tests

**Sample size and power of t tests** — independent implementation. Reference: R power.t.test and pwr::pwr.t2n.test.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| n per group, two-sample (exact solution, 2 decimals) | 63.77 | 63.77 | ≥15 | 15 digits | pass |
| Power with n = 25 | 0.410100332442 | 0.410100332442 | 12.1 | 9 digits | pass |
| Pairs needed (paired) | 55.15 | 55.15 | ≥15 | 15 digits | pass |
| n, one-sample, one-tailed α = 0.01 | 68.64 | 68.64 | ≥15 | 15 digits | pass |
| Power with unequal groups (30 and 60) | 0.756139006199 | 0.756139006198 | 12.0 | 6 digits | pass |

### Sample size & power: one-way ANOVA

**Sample size and power of one-way ANOVA** — independent implementation. Reference: R power.anova.test and pwr::pwr.anova.test.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| n per group (exact solution, 2 decimals) | 52.4 | 52.4 | ≥15 | 15 digits | pass |
| Power, k = 4, f = 0.3, n = 20 | 0.578595635572 | 0.578595635496 | 9.9 | 9 digits | pass |
| n from group means | 20.05 | 20.05 | ≥15 | 15 digits | pass |

### Sample size & power: two proportions

**Sample size for two proportions** — independent implementation. Reference: R power.prop.test and pwr::pwr.2p.test.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| n, pooled normal approximation | 92.9988448275 | 92.9988448275 | ≥15 | 9 digits | pass |
| n, with continuity correction | 102.755548964 | 102.755548964 | 14.5 | 9 digits | pass |
| n, arcsine transformation | 92.6960802372 | 92.6960801904 | 9.3 | 7 digits | pass |
| Power with n = 80 | 0.73741729941 | 0.73741729941 | ≥15 | 9 digits | pass |

### Sample size & power: survival (log-rank)

**Events needed for a log-rank test** — independent implementation. Reference: Schoenfeld (1981) and Freedman (1982) formulas written out in R.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| Events, Schoenfeld (2 decimals) | 120.32 | 120.32 | ≥15 | 15 digits | pass |
| Events, Freedman (2 decimals) | 125.58 | 125.58 | ≥15 | 15 digits | pass |

### Sample size & power: correlation

**Sample size and power for a correlation** — independent implementation. Reference: pwr::pwr.r.test.

| Quantity | Reference | App | Digits | Required | Result |
|---|---|---|---|---|---|
| n for r = 0.3 (2 decimals) | 84.07 | 84.07 | ≥15 | 15 digits | pass |
| Power, r = 0.4, n = 40 | 0.74048594039 | 0.74048594039 | ≥15 | 6 digits | pass |

## Reference data

The NIST files are copied unchanged; values taken from public test suites are extracted by `backend/tests/validation/fetch_reference_data.py`, never typed. Data sets named in the tables as R data sets are read from R at run time. NIST's own site was not reachable when the files were fetched, so these are the mirrors used (`--check` re-downloads and compares).

| File in `backend/tests/validation/data/` | Source | SHA-256 (start) |
|---|---|---|
| AtmWtAg.dat | https://raw.githubusercontent.com/scipy/scipy/v1.18.1/scipy/stats/tests/data/nist_anova/AtmWtAg.dat | 41d7748bb1f8 |
| Bennett5.dat | https://raw.githubusercontent.com/lmfit/lmfit-py/1.3.4/NIST_STRD/Bennett5.dat | e2be71fffe2a |
| BoxBOD.dat | https://raw.githubusercontent.com/lmfit/lmfit-py/1.3.4/NIST_STRD/BoxBOD.dat | 406992ecdd17 |
| Chwirut1.dat | https://raw.githubusercontent.com/lmfit/lmfit-py/1.3.4/NIST_STRD/Chwirut1.dat | a934a5834643 |
| Chwirut2.dat | https://raw.githubusercontent.com/lmfit/lmfit-py/1.3.4/NIST_STRD/Chwirut2.dat | 968142c6f542 |
| DanWood.dat | https://raw.githubusercontent.com/lmfit/lmfit-py/1.3.4/NIST_STRD/DanWood.dat | e8d05d54bc36 |
| ENSO.dat | https://raw.githubusercontent.com/lmfit/lmfit-py/1.3.4/NIST_STRD/ENSO.dat | f27b059fb680 |
| Eckerle4.dat | https://raw.githubusercontent.com/lmfit/lmfit-py/1.3.4/NIST_STRD/Eckerle4.dat | b91c6505f0f0 |
| Filip.json | https://raw.githubusercontent.com/ampl/gsl/master/multifit/test_filip.c<br>https://raw.githubusercontent.com/apache/commons-math/master/commons-math-legacy/src/test/java/org/apache/commons/math4/legacy/stat/regression/MillerUpdatingRegressionTest.java | f6a55469412c<br>d4292c50cfae |
| Gauss1.dat | https://raw.githubusercontent.com/lmfit/lmfit-py/1.3.4/NIST_STRD/Gauss1.dat | c7ce799e2a66 |
| Gauss2.dat | https://raw.githubusercontent.com/lmfit/lmfit-py/1.3.4/NIST_STRD/Gauss2.dat | 77182830681f |
| Gauss3.dat | https://raw.githubusercontent.com/lmfit/lmfit-py/1.3.4/NIST_STRD/Gauss3.dat | 14c252a4d796 |
| Hahn1.dat | https://raw.githubusercontent.com/lmfit/lmfit-py/1.3.4/NIST_STRD/Hahn1.dat | 251ab6520101 |
| Kirby2.dat | https://raw.githubusercontent.com/lmfit/lmfit-py/1.3.4/NIST_STRD/Kirby2.dat | 64f9f1c525a7 |
| Lanczos1.dat | https://raw.githubusercontent.com/lmfit/lmfit-py/1.3.4/NIST_STRD/Lanczos1.dat | 42a9c2d11fd7 |
| Lanczos2.dat | https://raw.githubusercontent.com/lmfit/lmfit-py/1.3.4/NIST_STRD/Lanczos2.dat | 4a3aaac05a11 |
| Lanczos3.dat | https://raw.githubusercontent.com/lmfit/lmfit-py/1.3.4/NIST_STRD/Lanczos3.dat | 1a9fc8e9adef |
| Longley.json | https://raw.githubusercontent.com/ampl/gsl/master/multifit/test_longley.c<br>https://raw.githubusercontent.com/apache/commons-math/master/commons-math-legacy/src/test/java/org/apache/commons/math4/legacy/stat/regression/MillerUpdatingRegressionTest.java | ce1a827fc4a8<br>d4292c50cfae |
| MGH09.dat | https://raw.githubusercontent.com/lmfit/lmfit-py/1.3.4/NIST_STRD/MGH09.dat | 6913c6e6f158 |
| MGH10.dat | https://raw.githubusercontent.com/lmfit/lmfit-py/1.3.4/NIST_STRD/MGH10.dat | f89e5ff39d3b |
| MGH17.dat | https://raw.githubusercontent.com/lmfit/lmfit-py/1.3.4/NIST_STRD/MGH17.dat | 8f8c6156dce6 |
| Misra1a.dat | https://raw.githubusercontent.com/lmfit/lmfit-py/1.3.4/NIST_STRD/Misra1a.dat | 45c8da1de19d |
| Misra1b.dat | https://raw.githubusercontent.com/lmfit/lmfit-py/1.3.4/NIST_STRD/Misra1b.dat | 521c50ed2063 |
| Misra1c.dat | https://raw.githubusercontent.com/lmfit/lmfit-py/1.3.4/NIST_STRD/Misra1c.dat | bf51450b3582 |
| Misra1d.dat | https://raw.githubusercontent.com/lmfit/lmfit-py/1.3.4/NIST_STRD/Misra1d.dat | 55a26f4017fe |
| Nelson.dat | https://raw.githubusercontent.com/lmfit/lmfit-py/1.3.4/NIST_STRD/Nelson.dat | fc368adf8ac8 |
| NoInt1.json | https://raw.githubusercontent.com/JuliaStats/GLM.jl/master/test/runtests.jl | 420f233c3533 |
| NoInt2.json | https://raw.githubusercontent.com/JuliaStats/GLM.jl/master/test/runtests.jl | 420f233c3533 |
| Norris.dat | https://raw.githubusercontent.com/scipy/scipy/v1.18.1/scipy/stats/tests/data/nist_linregress/Norris.dat | cc3fd14d1c5f |
| Pontius.json | https://raw.githubusercontent.com/ampl/gsl/master/multifit/test_pontius.c | de0d160bda6b |
| Rat42.dat | https://raw.githubusercontent.com/lmfit/lmfit-py/1.3.4/NIST_STRD/Rat42.dat | a06bacb71139 |
| Rat43.dat | https://raw.githubusercontent.com/lmfit/lmfit-py/1.3.4/NIST_STRD/Rat43.dat | 5bcbb1664925 |
| Roszman1.dat | https://raw.githubusercontent.com/lmfit/lmfit-py/1.3.4/NIST_STRD/Roszman1.dat | b62c19e840e9 |
| SiRstv.dat | https://raw.githubusercontent.com/scipy/scipy/v1.18.1/scipy/stats/tests/data/nist_anova/SiRstv.dat | c7dc09da0d6a |
| SmLs01.dat | https://raw.githubusercontent.com/scipy/scipy/v1.18.1/scipy/stats/tests/data/nist_anova/SmLs01.dat | 29d9c979d46d |
| SmLs02.dat | https://raw.githubusercontent.com/scipy/scipy/v1.18.1/scipy/stats/tests/data/nist_anova/SmLs02.dat | 9c23f2c51935 |
| SmLs03.dat | https://raw.githubusercontent.com/scipy/scipy/v1.18.1/scipy/stats/tests/data/nist_anova/SmLs03.dat | eb23c78904a4 |
| SmLs04.dat | https://raw.githubusercontent.com/scipy/scipy/v1.18.1/scipy/stats/tests/data/nist_anova/SmLs04.dat | 7c8f87a60245 |
| SmLs05.dat | https://raw.githubusercontent.com/scipy/scipy/v1.18.1/scipy/stats/tests/data/nist_anova/SmLs05.dat | 8894da016505 |
| SmLs06.dat | https://raw.githubusercontent.com/scipy/scipy/v1.18.1/scipy/stats/tests/data/nist_anova/SmLs06.dat | ae23a4613f8b |
| SmLs07.dat | https://raw.githubusercontent.com/scipy/scipy/v1.18.1/scipy/stats/tests/data/nist_anova/SmLs07.dat | 42d492d7577e |
| SmLs08.dat | https://raw.githubusercontent.com/scipy/scipy/v1.18.1/scipy/stats/tests/data/nist_anova/SmLs08.dat | aabc5043423a |
| SmLs09.dat | https://raw.githubusercontent.com/scipy/scipy/v1.18.1/scipy/stats/tests/data/nist_anova/SmLs09.dat | aa610b390c8d |
| Thurber.dat | https://raw.githubusercontent.com/lmfit/lmfit-py/1.3.4/NIST_STRD/Thurber.dat | b66224bd6ec2 |
| Wampler1.json | https://raw.githubusercontent.com/apache/commons-math/master/commons-math-legacy/src/test/java/org/apache/commons/math4/legacy/stat/regression/MillerUpdatingRegressionTest.java | d4292c50cfae |
| Wampler2.json | https://raw.githubusercontent.com/apache/commons-math/master/commons-math-legacy/src/test/java/org/apache/commons/math4/legacy/stat/regression/MillerUpdatingRegressionTest.java | d4292c50cfae |
| Wampler3.json | https://raw.githubusercontent.com/apache/commons-math/master/commons-math-legacy/src/test/java/org/apache/commons/math4/legacy/stat/regression/MillerUpdatingRegressionTest.java | d4292c50cfae |
| Wampler4.json | https://raw.githubusercontent.com/apache/commons-math/master/commons-math-legacy/src/test/java/org/apache/commons/math4/legacy/stat/regression/MillerUpdatingRegressionTest.java | d4292c50cfae |
| univariate.json | https://raw.githubusercontent.com/ampl/gsl/master/statistics/test_nist.c | 517483fdbb74 |

## Software versions

| Component | Version |
|---|---|
| Python | 3.13.18 |
| Operating system | Linux x86_64 |
| numpy | 2.5.5 |
| scipy | 1.18.1 |
| pandas | 3.1.2 |
| statsmodels | 0.15.0 |
| scikit-learn | 1.10.0 |
| lifelines | 0.30.0 |
| scikit-posthocs | 0.20.0 |
| R | R version 4.3.3 (2024-02-29) |
| R package lme4 | 1.1.35.1 |
| R package lmerTest | 3.1.3 |
| R package nlme | 3.1.164 |
| R package survival | 3.5.8 |
| R package car | 3.1.2 |
| R package emmeans | 1.10.0 |
| R package afex | 1.3.1 |
| R package psych | 2.4.1 |
| R package pROC | 1.18.5 |
| R package nortest | 1.0.4 |
| R package multcomp | 1.4.25 |
| R package boot | 1.3.30 |
| R package pwr | 1.3.0 |
| R package jsonlite | 1.8.8 |

## How to reproduce

From the project folder, with the app's Python environment and R installed:

```
cd backend
.venv/bin/python -m pytest tests/validation          # pass / fail
.venv/bin/python ../scripts/validation_report.py     # rewrite this report
```

On Windows use `.venv\Scripts\python.exe` in place of `.venv/bin/python`. R needs, besides the app's packages, `nlme`, `boot`, `pwr`, `pROC`, `psych`, `nortest`, `multcomp` and `jsonlite`; `Rscript` must be on the PATH.
