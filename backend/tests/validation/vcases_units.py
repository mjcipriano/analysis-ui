"""Changing the unit of the measurements (mol/L instead of nmol/L) must not
change any statistic that has no unit. One entry per analysis that takes
measurements; ``measure`` names the columns that carry the unit."""
from __future__ import annotations

import math

import numpy as np

from vharness import case, registry, wire

_rng = np.random.default_rng(7)
_N = 24
_A = [float(v) for v in np.round(_rng.normal(10, 2, _N), 3)]
_B = [float(v) for v in np.round(0.5 * np.array(_A) + _rng.normal(7, 1.5, _N), 3)]
_C = [float(v) for v in np.round(_rng.normal(12.5, 2, _N), 3)]
_G = ["g1"] * 12 + ["g2"] * 12
_H = ["h1", "h2", "h3"] * 8
_SUB = [f"s{i // 2}" for i in range(_N)]                      # 12 subjects, two rows each
_REP = [f"r{i // 3}" for i in range(_N)]                      # 8 subjects, three conditions
_DOSE = [0.03, 0.1, 0.3, 1, 3, 10, 30, 100] * 3
_RESP = [float(v) for v in np.round(5 + 90 / (1 + (2.0 / np.array(_DOSE)) ** 1.2) + _rng.normal(0, 3, _N), 3)]
_TIME = [float(v) for v in range(1, _N + 1)]
_EVENT = [1.0, 1, 0, 1, 1, 0, 1, 1] * 3
_Y01 = [0.0, 1, 0, 0, 1, 0, 1, 1] * 3

WIDE = {"A": _A, "B": _B, "C": _C}
TWO = {"A": _A, "B": _C}

# (analysis, data, options, columns that carry the unit, options that do)
UNIT_CASES = [
    ("descriptives", WIDE, {"columns": ["A", "B"], "show_cv": True, "show_shape": True}, "ABC", ()),
    ("normality", TWO, {"columns": ["A", "B"]}, "AB", ()),
    ("outliers", {"A": _A + [31.0]}, {"columns": ["A"], "method": "rout"}, "A", ()),
    ("outliers", {"A": _A + [31.0]}, {"columns": ["A"], "method": "grubbs"}, "A", ()),
    ("one_sample", {"A": _A}, {"columns": ["A"], "mu": 9.0}, "A", ("mu",)),
    ("correlation", {"A": _A, "B": _B}, {"variables": ["A", "B"]}, "AB", ()),
    ("linear_regression", {"A": _A, "B": _B}, {"x": "A", "y": "B"}, "AB", ()),
    ("linear_regression", {"A": _A, "B": _B, "g": _G}, {"x": "A", "y": "B", "group": "g"}, "AB", ()),
    ("deming", {"A": _A, "B": _B}, {"x": "A", "y": "B"}, "AB", ()),
    ("nonlinear_regression", {"x": _DOSE, "y": _RESP}, {"x": "x", "y": ["y"], "model": "4pl"}, "x", ()),
    ("nonlinear_regression", {"x": _DOSE, "y": _RESP}, {"x": "x", "y": ["y"], "model": "4pl"}, "y", ()),
    ("nonlinear_regression", {"x": _DOSE, "y": _RESP},
     {"x": "x", "y": ["y"], "model": "michaelis_menten"}, "x", ()),
    ("auc", {"x": _TIME, "y": _A}, {"x": "x", "y": ["y"]}, "y", ()),
    ("ttest_unpaired", TWO, {"columns": ["A", "B"]}, "AB", ()),
    ("ttest_paired", TWO, {"columns": ["A", "B"]}, "AB", ()),
    ("mann_whitney", TWO, {"columns": ["A", "B"]}, "AB", ()),
    ("wilcoxon_paired", TWO, {"columns": ["A", "B"]}, "AB", ()),
    ("ks_two_sample", TWO, {"columns": ["A", "B"]}, "AB", ()),
    ("multiple_ttests", {"A": _A, "B": _C, "g": _G}, {"variables": ["A", "B"], "group": "g"}, "AB", ()),
    ("equivalence_test", TWO, {"columns": ["A", "B"], "margin": 3.0}, "AB", ("margin",)),
    ("bayes_ttest", TWO, {"columns": ["A", "B"]}, "AB", ()),
    ("estimation_stats", TWO, {"columns": ["A", "B"], "resamples": 1000}, "AB", ()),
    ("trend_test", WIDE, {"columns": ["A", "B", "C"]}, "ABC", ()),
    ("anova_oneway", WIDE, {"columns": ["A", "B", "C"]}, "ABC", ()),
    ("anova_oneway", WIDE, {"columns": ["A", "B", "C"], "variant": "welch", "posthoc": "games_howell"}, "ABC", ()),
    ("kruskal_wallis", WIDE, {"columns": ["A", "B", "C"]}, "ABC", ()),
    ("anova_rm_oneway", WIDE, {"columns": ["A", "B", "C"]}, "ABC", ()),
    ("anova_rm_oneway", WIDE, {"columns": ["A", "B", "C"], "missing": "mixed"}, "ABC", ()),
    ("friedman", WIDE, {"columns": ["A", "B", "C"]}, "ABC", ()),
    ("anova_factorial", {"y": _A, "g": _G, "h": _H}, {"dep": "y", "factors": ["g", "h"]}, "y", ()),
    ("anova_mixed", {"y": _A, "s": _REP, "t": _H, "g": ["g1"] * 12 + ["g2"] * 12},
     {"dep": "y", "subject": "s", "within": ["t"], "between": ["g"]}, "y", ()),
    ("anova_mixed", {"y": _A, "s": _REP, "t": _H}, {"dep": "y", "subject": "s", "within": ["t"], "engine": "lmm"},
     "y", ()),
    ("mixed_model", {"y": _A, "s": _REP, "t": _H}, {"dep": "y", "factors": ["t"], "random": ["s"]}, "y", ()),
    ("nested_anova", {"y": _A, "s": _REP, "g": _G}, {"dep": "y", "group": "g", "nested": "s"}, "y", ()),
    ("multiple_regression", {"y": _B, "a": _A, "g": _G}, {"dep": "y", "covariates": ["a"], "factors": ["g"]},
     "ya", ()),
    ("logistic_regression", {"y": _Y01, "a": _A}, {"dep": "y", "positive": "1", "covariates": ["a"]}, "a", ()),
    ("poisson_regression", {"y": [float(round(v)) for v in _B], "a": _A}, {"dep": "y", "covariates": ["a"]}, "a", ()),
    ("cox_regression", {"t": _TIME, "e": _EVENT, "a": _A}, {"time": "t", "event": "e", "covariates": ["a"]}, "a", ()),
    ("kaplan_meier", {"t": _TIME, "e": _EVENT, "g": _G}, {"time": "t", "event": "e", "group": "g"}, "t", ()),
    ("reliability", WIDE, {"variables": ["A", "B", "C"]}, "ABC", ()),
    ("icc_agreement", WIDE, {"variables": ["A", "B", "C"]}, "ABC", ()),
    ("bland_altman", {"A": _A, "B": _B}, {"method_a": "A", "method_b": "B"}, "AB", ()),
    ("roc", {"o": _G, "a": _A}, {"outcome": "o", "positive": "g2", "predictors": ["a"]}, "a", ()),
    ("pca", WIDE, {"variables": ["A", "B", "C"]}, "ABC", ()),
    ("kmeans", WIDE, {"variables": ["A", "B", "C"]}, "ABC", ()),
    ("hclust", WIDE, {"variables": ["A", "B", "C"], "k": 3}, "ABC", ()),
    ("factor_analysis", {"A": _A, "B": _B, "C": _C, "D": [a + c for a, c in zip(_B, _A[::-1])]},
     {"variables": ["A", "B", "C", "D"], "n_method": "fixed", "n_factors": 1}, "ABCD", ()),
    ("meta_analysis", {"y": _A[:8], "se": [v / 10 for v in _C[:8]]}, {"effect": "y", "se": "se"}, ("y", "se"), ()),
    # from mean, SD and N
    ("ttest_unpaired", {"g": ["a", "b"], "m": [10.1, 12.4], "sd": [2.0, 1.7], "n": [8, 9]},
     {"layout": "summary", "group": "g", "mean": "m", "error": "sd", "n": "n"}, ("m", "sd"), ()),
    ("anova_oneway", {"g": ["a", "b", "c"], "m": [10.1, 12.4, 11.0], "sd": [2.0, 1.7, 1.9], "n": [8, 9, 7]},
     {"layout": "summary", "group": "g", "mean": "m", "error": "sd", "n": "n"}, ("m", "sd"), ()),
    ("anova_factorial", {"g": ["a", "a", "b", "b"], "h": ["x", "y", "x", "y"], "m": [10.1, 12.4, 11.0, 14.2],
                         "sd": [2.0, 1.7, 1.9, 2.2], "n": [6, 6, 6, 6]},
     {"layout": "summary", "factors": ["g", "h"], "mean": "m", "error": "sd", "n": "n"}, ("m", "sd"), ()),
]

# table columns that carry no unit
_FREE = {"p", "padj", "p_raw", "p_perm", "p_norm", "F", "f", "t", "df", "dfn", "dfd", "dfe", "df1", "df2", "z", "r",
         "r2", "rs", "rb", "eta_p", "ges", "d", "g", "dz", "icc", "kappa", "auc", "bf10", "H", "W", "w", "u", "U",
         "D", "chi2", "q", "i2", "vif", "beta", "youden", "sens", "spec", "R", "gg", "hf", "j", "sil", "pct", "eig",
         "lof"}


# unit-free numbers that sit in columns named otherwise
_BY_LABEL = ("Coefficient of variation", "Skewness", "Excess kurtosis", "Cronbach", "Standardized alpha",
             "Average inter-item", "McDonald", "Cophenetic", "R²")


def _free_values(result: dict) -> dict:
    out = {}
    for e in result["elements"]:
        if e["type"] != "table":
            continue
        title = e["title"].split(" (")[0]                  # titles may quote a value with a unit
        for j, row in enumerate(e["rows"]):
            where = f"{title} · row {j + 1}"
            label = str(row.get("stat", row.get("Measure", row.get("item", ""))))
            for key, value in row.items():
                if not isinstance(value, (int, float)) or isinstance(value, bool):
                    continue
                if key in _FREE or (label.startswith(_BY_LABEL) and (key.startswith("g") or key == "value")):
                    out[f"{where} · {key}"] = float(value)
                elif title == "Cluster membership" and key == "cluster":
                    out[f"{where} · {key}"] = float(value)
                elif key == "statistic":
                    out[f"{where} · {key}"] = float(value)
    return out


def _run(case, factor: float):
    analysis_id, data, options, measure, scaled_options = case
    data = {k: ([v * factor for v in vals] if k in measure else vals) for k, vals in data.items()}
    options = {k: (v * factor if k in scaled_options else v) for k, v in options.items()}
    names = {o["name"] for o in registry.ANALYSES[analysis_id].options}
    for key in ("show_plot", "diag_plots", "show_resid", "show_residuals", "resid_plots"):
        if key in names:
            options[key] = False
    return registry.run_analysis(analysis_id, wire(data), options)


def compare(case, factor: float) -> tuple[int, list[str]]:
    """``(number of unit-free statistics, differences)`` between the data as
    given and in a unit ``factor`` times as large."""
    analysis_id = case[0]
    base, other = _run(case, 1.0), _run(case, factor)
    assert base["status"] == "ok", f"{analysis_id}: {base.get('message')}"
    if other["status"] != "ok":
        return 0, [f"declined at ×{factor:g}: {other['message']}"]
    a, b = _free_values(base["results"]), _free_values(other["results"])
    if analysis_id == "auc":                               # an area carries the units of X and Y
        a = {"area / unit": base["results"]["elements"][0]["rows"][0]["total"]}
        b = {"area / unit": other["results"]["elements"][0]["rows"][0]["total"] / factor}
    problems = [f"missing at ×{factor:g}: {k}" for k in a if k not in b]
    for key, value in a.items():
        if key not in b:
            continue
        new = b[key]
        if not (math.isclose(value, new, rel_tol=1e-4, abs_tol=1e-9)):
            problems.append(f"×{factor:g}: {key} = {new:.6g}, was {value:.6g}")
    return len(a), problems


def _unit_case(analysis_id: str):
    def func(c):
        total = 0
        for case_ in [u for u in UNIT_CASES if u[0] == analysis_id]:
            for factor in FACTORS:
                n, problems = compare(case_, factor)
                total += n
                c.check(f"Unit-free statistics at ×{factor:g} ({'/'.join(case_[3])} rescaled)", "unchanged",
                        "unchanged" if not problems else "; ".join(problems[:3]))
        c.remark(f"{total} unit-free statistics (P values, test statistics, ratios) compared to 4 significant digits.")

    func.__name__ = "units"
    case(analysis_id, "The same data in a different unit", "independent",
         "the app's own result in the original unit: statistics without a unit must not change")(func)


FACTORS = (1e-9, 1e9)
for _id in dict.fromkeys(u[0] for u in UNIT_CASES):
    _unit_case(_id)
