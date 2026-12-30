"""Regression tests for the faults the validation suite found."""
from __future__ import annotations

import numpy as np
import pytest
from scipy import optimize

from analysis_ui.core import curvefit
from vharness import app, registry, rscript, wire

needs_r = pytest.mark.skipif(rscript() is None, reason="needs R")

DOSE = [0.03, 0.03, 0.1, 0.1, 0.3, 0.3, 1, 1, 3, 3, 10, 10, 30, 30, 100, 100]
RESPONSE = [6.1, 4.8, 8.9, 9.6, 17.2, 19.0, 36.8, 33.1, 63.0, 66.4, 82.5, 86.9, 95.8, 91.2, 98.9, 102.3]


def _fit_4pl(xf=1.0, yf=1.0):
    out = app("nonlinear_regression", {"x": [v * xf for v in DOSE], "y": [v * yf for v in RESPONSE]}, x="x", y=["y"],
              model="4pl")
    best = {r["param"]: r for r in out.rows("Best-fit values")}
    derived = {r["param"]: r for r in out.rows("Derived values")}
    return best, derived


@pytest.mark.parametrize("xf, yf", [(1e-6, 1), (1e-9, 1), (1e-12, 1), (1e9, 1), (1, 1e-9), (1e-9, 1e-9), (1, 1e9)])
def test_dose_response_does_not_depend_on_the_units(xf, yf):
    """X in mol/L used to give a wrong EC50 (1.77 instead of 2.07 nM at ×1e-9)
    or just the starting value (×1e-12), with wrong standard errors."""
    base, base_derived = _fit_4pl()
    best, derived = _fit_4pl(xf, yf)
    for name, unit in (("Bottom", yf), ("Top", yf), ("EC50", xf), ("HillSlope", 1)):
        for key in ("value", "se", "lo", "hi"):          # profile-likelihood limits
            assert best[name][key] == pytest.approx(base[name][key] * unit, rel=1e-5), (name, key)
    assert derived["Span (Top − Bottom)"]["value"] == pytest.approx(base_derived["Span (Top − Bottom)"]["value"] * yf)


@pytest.mark.parametrize("factor", [1e-9, 1e-12])
def test_interpolation_and_its_interval_scale_with_the_concentrations(factor):
    def read(f):
        out = app("interpolate_standard_curve", {"x": [v * f for v in DOSE], "y": RESPONSE}, x="x", y="y",
                  unknown_values="20, 50, 80")
        return [(r["x"], r["lo"], r["hi"]) for r in out.rows("Interpolated values")]

    for base, scaled in zip(read(1.0), read(factor)):
        assert scaled == pytest.approx([v * factor for v in base], rel=1e-6)


@pytest.mark.parametrize("factor", [1e-9, 1e-12])
def test_michaelis_menten_ratio_interval_scales(factor):
    s = [0.02, 0.06, 0.11, 0.22, 0.56, 1.1]
    v = [61.5, 90.0, 131.0, 155.0, 196.0, 205.5]

    def ratio(f):
        out = app("nonlinear_regression", {"x": [a * f for a in s], "y": v}, x="x", y=["y"], model="michaelis_menten",
                  ci_method="asymptotic")
        r = {r["param"]: r for r in out.rows("Derived values")}["Vmax / Km"]
        return r["value"] * f, r["lo"] * f, r["hi"] * f

    assert ratio(factor) == pytest.approx(ratio(1.0), rel=1e-6)


@pytest.mark.parametrize("model", list(curvefit.MODELS))
def test_complex_step_derivatives_match_finite_differences(model):
    m = curvefit.MODELS[model]
    x = np.array([0.2, 0.5, 1.0, 2.0, 4.0, 8.0])
    y = np.array([3.0, 7.0, 15.0, 30.0, 52.0, 70.0])
    p = np.array(m.guess(x, y), float)
    # constants (concentrations, a start time) are typed in by the user: the starting values made up for them
    # here differ between machines and can make the finite differences below too rough to compare with
    for name in getattr(m, "constants", ()) or ():
        p[list(m.params).index(name)] = 3.0 if name == "T0" else 1.0
    exact = curvefit.jacobian(m.func, x, p)
    assert exact is not None
    for i in range(len(p)):
        h = 1e-6 * (abs(p[i]) or 1.0)
        up, down = p.copy(), p.copy()
        up[i] += h
        down[i] -= h
        approx = (m.func(x, *up) - m.func(x, *down)) / (2 * h)
        assert exact[:, i] == pytest.approx(approx, rel=1e-5, abs=1e-6 * (1 + np.max(np.abs(approx))))


def test_two_phase_decay_finds_both_phases_and_names_the_faster_one_fast():
    """Two phases of opposite sign (NIST MGH17 shape) used to collapse into one
    rate, with a sum of squares 900 times too large."""
    x = np.arange(0.0, 330.0, 10.0)
    y = 0.375 + 1.936 * np.exp(-0.01287 * x) - 1.465 * np.exp(-0.02212 * x)
    fit = curvefit.fit_model("exp_decay2", x, y)
    assert fit.params["KFast"] == pytest.approx(0.02212, rel=1e-6)
    assert fit.params["KSlow"] == pytest.approx(0.01287, rel=1e-6)
    assert fit.params["SpanFast"] == pytest.approx(-1.465, rel=1e-6)


def test_reweighted_fit_reaches_its_fixed_point():
    """1/Y weighting used to stop early when the optimiser did not move at its
    loose default tolerance."""
    rng = np.random.default_rng(0)
    x = np.repeat(np.linspace(0.5, 15, 10), 2)
    model = curvefit.MODELS["gaussian"]
    y = model.func(x, 50, 5, 1.5)
    y = y + rng.normal(0, 0.01 * np.ptp(y), len(x))
    fit = curvefit.fit_model("gaussian", x, y, weighting="1/y")
    p, floor = np.array([50.0, 5.0, 1.5]), np.max(np.abs(y)) * 1e-6
    for _ in range(200):
        sd = np.sqrt(np.maximum(np.abs(model.func(x, *p)), floor))
        new = optimize.least_squares(lambda q: (y - model.func(x, *q)) / sd, p, method="lm",
                                     ftol=1e-15, xtol=1e-15, gtol=1e-15).x
        done = np.max(np.abs(new / p - 1)) < 1e-10
        p = new
        if done:
            break
    assert fit.popt == pytest.approx(p, rel=1e-5)


@pytest.mark.parametrize("analysis, options", [
    ("ttest_unpaired", {"columns": ["a", "b"]}), ("ttest_paired", {"columns": ["a", "b"]}),
    ("mann_whitney", {"columns": ["a", "b"]}), ("linear_regression", {"x": "a", "y": "b"}),
    ("correlation", {"variables": ["a", "b"]}), ("deming", {"x": "a", "y": "b"})])
def test_picomolar_values_in_mol_per_litre_are_not_called_identical(analysis, options):
    data = {"a": [1.1e-13, 2.3e-13, 1.9e-13, 2.8e-13, 1.5e-13], "b": [3.0e-13, 3.6e-13, 2.9e-13, 4.1e-13, 3.3e-13]}
    res = registry.run_analysis(analysis, wire(data), options)
    assert res["status"] == "ok", res.get("message")


def test_identical_values_are_still_recognised():
    res = registry.run_analysis("correlation", wire({"a": [2e-13] * 4, "b": [1, 2, 3, 4]}),
                                {"variables": ["a", "b"]})
    assert res["status"] == "error" and "identical" in res["message"]


@needs_r
def test_mixed_anova_with_technical_replicates():
    """Two wells per subject and condition crashed with a pandas ValueError."""
    rng = np.random.default_rng(5)
    y, subject, time, group = [], [], [], []
    for i in range(8):
        base = rng.normal(10, 1)
        for j, t in enumerate("abc"):
            for _ in range(2):
                y.append(float(base + 0.8 * j + rng.normal(0, 0.6)))
                subject.append(f"s{i}"), time.append(t), group.append("g1" if i < 4 else "g2")
    out = app("anova_mixed", {"y": y, "s": subject, "t": time, "g": group}, dep="y", subject="s", within=["t"],
              between=["g"])
    rows = out.rows("Repeated-measures ANOVA")
    assert [r["dfe"] for r in rows] == [6, 12, 12]
