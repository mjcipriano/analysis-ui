"""User-defined curve equations, global fits and the kinetics, competition and
inhibition models: parsing, exact derivatives, settings, errors and the graphs.

(The numbers are checked against R and NIST in tests/validation.)"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from analysis_ui.core import curvefit, equation, globalfit, registry, run_analysis
from analysis_ui.core.errors import AnalysisError
from analysis_ui.graphs import render_graph

registry.discover()
SAMPLES = Path(registry.__file__).resolve().parents[1] / "sample_data"


def table(columns: dict) -> dict:
    out = []
    for name, values in columns.items():
        values = [v.item() if isinstance(v, np.generic) else v for v in values]
        kind = "nominal" if any(isinstance(v, str) for v in values) else "continuous"
        out.append({"name": name, "type": kind, "values": values})
    return {"columns": out}


def sample(name: str) -> dict:
    df = pd.read_csv(SAMPLES / f"{name}.csv")
    return table({c: df[c].tolist() for c in df.columns})


def run(analysis_id, data, **options):
    result = run_analysis(analysis_id, data, options)
    if result["status"] == "error":
        raise AnalysisError(result["message"])
    return result["results"]


def rows(result, title):
    return next(e for e in result["elements"] if e["type"] == "table" and e["title"].startswith(title))["rows"]


def warnings_of(result) -> str:
    return " ".join(e["content"] for e in result["elements"] if e.get("kind") == "warning")


# ------------------------------------------------------------------ the parser

@pytest.mark.parametrize("text", [
    "__import__('os').system('x')", "x.__class__", "a[0] + x", "open('f')", "lambda: 1", "a*x; import os",
    "eval(x)", "{a: 1}", "a*x + b if x else 0", "Y + a*x", "y = ", "3 + x", "a" * 3000, "x" + "+a" * 700,
    "a if x > 0 else b",
])
def test_unsafe_or_meaningless_equations_are_rejected(text):
    with pytest.raises(AnalysisError):
        equation.parse_equation(text)


def test_parameters_and_intermediate_lines():
    eq = equation.parse_equation("kobs = kon*L + koff; Y = Bmax*kon*L/kobs*(1 - exp(-kobs*x))")
    assert list(eq.params) == ["kon", "L", "koff", "Bmax"]
    x = np.array([0.0, 1.0, 5.0])
    values = dict(kon=0.02, L=10, koff=0.1, Bmax=50)
    kobs = 0.3
    assert np.allclose(eq.value(x, values), 50 * 0.2 / kobs * (1 - np.exp(-kobs * x)))


@pytest.mark.parametrize("text", [
    "a + b*abs(x - c)", "a + b*max(x - c, 0)", "where(x < c, a, a*exp(-b*(x - c)))", "a*floor(x) + b*x + c",
    "a*min(x, c)^b", "a*erf((x - b)/c)", "a*log(1 + b*x) + sqrt(c*x + 1)", "a*x^b/(c^b + x^b)",
    "a*atan(b*x) + tanh(c*x)", "a*log10(x + b) + log2(x + c)",
])
def test_derivatives_are_right_also_where_a_complex_step_is_not(text):
    eq = equation.parse_equation(text)
    x = np.array([0.3, 1.2, 2.7, 4.1, 6.6])
    values = dict(a=2.0, b=0.7, c=3.05)
    _, J = eq.value_and_jacobian(x, values, ["a", "b", "c"])
    h = 1e-6
    for k, name in enumerate("abc"):
        up, down = dict(values), dict(values)
        up[name] += h
        down[name] -= h
        numeric = (eq.value(x, up) - eq.value(x, down)) / (2 * h)
        assert np.allclose(J[:, k], numeric, rtol=1e-5, atol=1e-7), name


def test_step_parameters_must_be_fixed():
    data = table({"x": list(range(12)), "y": [1, 1, 1, 1, 3, 3, 3, 3, 5, 5, 5, 5]})
    with pytest.raises(AnalysisError, match="steps"):
        run("nonlinear_regression", data, x="x", y=["y"], model="custom", equation="a + b*floor(x/w)")
    ok = run("nonlinear_regression", data, x="x", y=["y"], model="custom", equation="a + b*floor(x/w)",
             constraints="w=4")
    values = {r["param"]: r["value"] for r in rows(ok, "Best-fit values")}
    assert values["a"] == pytest.approx(1) and values["b"] == pytest.approx(2)


# ------------------------------------------------------------- custom settings

def decay_data():
    rng = np.random.default_rng(1)
    x = np.linspace(0, 10, 30)
    return table({"t": x, "y": 80 * np.exp(-0.45 * x) + 12 + rng.normal(0, 1, len(x))})


def test_custom_model_gives_the_same_output_as_the_built_in_one():
    d = decay_data()
    own = run("nonlinear_regression", d, x="t", y=["y"], model="custom",
              equation="Y = (Y0 - Plateau)*exp(-K*x) + Plateau", interp_y="30", interp_x="2")
    built = run("nonlinear_regression", d, x="t", y=["y"], model="exp_decay", interp_y="30", interp_x="2")
    a = {r["param"]: r for r in rows(own, "Best-fit values")}
    b = {r["param"]: r for r in rows(built, "Best-fit values")}
    for p in ("Y0", "Plateau", "K"):
        for key in ("value", "se", "lo", "hi"):
            assert a[p][key] == pytest.approx(b[p][key], rel=1e-4), (p, key)
    titles = [e.get("title") for e in own["elements"]]
    for wanted in ("Goodness of fit", "Interpolated X values", "Predicted Y values"):
        assert any(t and t.startswith(wanted) for t in titles), wanted
    assert sum(e["type"] == "plot" for e in own["elements"]) == 2      # curve and residuals


def test_start_bounds_and_fixed_values():
    d = decay_data()
    out = run("nonlinear_regression", d, x="t", y=["y"], model="custom", equation="a*exp(-k*x) + c",
              start="a=50, k=1", bounds="0 < k < 0.3, c >= 0", constraints="c=12")
    values = {r["param"]: r for r in rows(out, "Best-fit values")}
    assert values["k"]["value"] == pytest.approx(0.3)
    assert "bound" in warnings_of(out)
    assert values["c (fixed)"]["value"] == 12 and "se" not in values["c (fixed)"]


@pytest.mark.parametrize("options, message", [
    ({"start": "q=1"}, "q"), ({"bounds": "k > "}, "k >"), ({"constraints": "k=abc"}, "abc"),
    ({"bounds": "2 < k < 1"}, "k"), ({"equation": ""}, "quation"),
])
def test_bad_settings_are_explained(options, message):
    settings = {"x": "t", "y": ["y"], "model": "custom", "equation": "a*exp(-k*x)", **options}
    with pytest.raises(AnalysisError, match=message):
        run("nonlinear_regression", decay_data(), **settings)


def test_many_parameters_with_automatic_starts_are_flagged():
    rng = np.random.default_rng(2)
    x = np.linspace(0, 20, 60)
    y = 1 + 3 * np.exp(-0.2 * x) + 0.5 * x * np.exp(-x / 3) + rng.normal(0, 0.02, len(x))
    for equation, flagged in (("a + b*exp(-c*x) + d*x*exp(-x/3)", False), ("a + b*exp(-c*x) + d*x*exp(-x/f)", True)):
        out = run("nonlinear_regression", table({"x": x, "y": y}), x="x", y=["y"], model="custom", equation=equation,
                  ci_method="asymptotic")
        assert ("found automatically" in warnings_of(out)) == flagged


@pytest.mark.parametrize("text, warned", [("a*exp(-x/e)", True), ("a*e^(-k*x)", False), ("a*exp(-k*x) + 1e-3", False)])
def test_e_as_a_name_is_pointed_out(text, warned):
    out = run("nonlinear_regression", decay_data(), x="t", y=["y"], model="custom", equation=text)
    assert ("Euler" in warnings_of(out)) == warned


# ------------------------------------------------------------------ global fits

def test_values_are_read_from_column_names():
    out = run("global_curve_fit", sample("binding_kinetics"), x="Time (min)", y=["1 nM", "3 nM", "10 nM", "30 nM"],
              model="assoc_kinetics", test="none")
    best = {r["param"]: r["value"] for r in rows(out, "Best-fit values")}
    assert best["kon"] == pytest.approx(0.012, rel=0.08)
    assert best["koff"] == pytest.approx(0.06, rel=0.08)
    assert best["Bmax"] == pytest.approx(1200, rel=0.04)
    used = [r for r in rows(out, "Data sets")]
    assert [r["n"] for r in used] == [16] * 4


def test_inhibition_sample_finds_the_mechanism():
    cols = ["0 µM", "1 µM", "3 µM", "10 µM"]
    out = run("global_curve_fit", sample("enzyme_inhibition"), x="Substrate (µM)", y=cols, model="inhib_competitive",
              compare="inhibition", test="none")
    ki = next(r for r in rows(out, "Best-fit values") if r["param"] == "Ki")
    assert ki["lo"] < 2 < ki["hi"]
    ranked = sorted(rows(out, "Comparison of models"), key=lambda r: r["aicc"])
    assert ranked[0]["model"] == "Enzyme inhibition: competitive"


def test_competition_sample():
    out = run("global_curve_fit", sample("competition_binding"), x="Competitor (nM)", y=["Compound A", "Compound B"],
              model="competitive_ki", values="L = 2; KdL = 1.5", test="separate")
    ki = {r["dataset"]: r["value"] for r in rows(out, "Best-fit values") if r["param"] == "Ki"}
    assert ki["Compound A"] == pytest.approx(4, rel=0.25) and ki["Compound B"] == pytest.approx(60, rel=0.25)
    test = next(r for r in rows(out, "Do parameters differ") if r["param"] == "Ki")
    assert test["p"] < 0.001


def test_long_format_gives_the_same_fit_as_columns():
    wide = sample("enzyme_inhibition")
    cols = {c["name"]: c["values"] for c in wide["columns"]}
    s = cols.pop("Substrate (µM)")
    long = table({"s": s * len(cols), "v": [v for values in cols.values() for v in values],
                  "inhibitor": [name for name, values in cols.items() for _ in values]})
    a = run("global_curve_fit", wide, x="Substrate (µM)", y=list(cols), model="inhib_mixed", test="none")
    b = run("global_curve_fit", long, x="s", y=["v"], group="inhibitor", model="inhib_mixed", test="none")
    for ra, rb in zip(rows(a, "Best-fit values"), rows(b, "Best-fit values")):
        assert ra["param"] == rb["param"] and ra["value"] == pytest.approx(rb["value"], rel=1e-6)


@pytest.mark.parametrize("options, message", [
    ({"model": "assoc_kinetics", "y": ["A", "B"]}, "L"),
    ({"model": "assoc_kinetics", "y": ["A", "B"], "values": "L = 1, 2, 3"}, "3"),
    ({"model": "michaelis_menten", "sharing": "choose", "shared": "Nope"}, "Nope"),
])
def test_global_errors_are_explained(options, message):
    d = table({"x": [1, 2, 3, 4, 5, 6], "A": [1, 2, 3, 3.5, 3.8, 4], "B": [2, 3, 4, 4.5, 4.8, 5]})
    settings = {"x": "x", "y": ["A", "B"], **options}
    with pytest.raises(AnalysisError, match=message):
        run("global_curve_fit", d, **settings)


def test_one_value_per_data_set_is_needed():
    with pytest.raises(AnalysisError):
        globalfit.parse_value_lists("L = a, b", curvefit.MODELS["assoc_kinetics"])


def test_every_new_model_is_offered_and_computes():
    x = np.linspace(0.1, 40, 25)
    for model_id in ("assoc_kinetics", "dissoc_kinetics", "assoc_dissoc", "competitive_ki", "ki_enzyme",
                     "inhib_competitive", "inhib_uncompetitive", "inhib_noncompetitive", "inhib_mixed", "morrison"):
        m = curvefit.MODELS[model_id]
        known = {"L": 5, "T0": 10, "I": 2, "KdL": 1, "S": 10, "Km": 4, "E": 1}
        m = curvefit.constrain_model(m, {c: known[c] for c in m.constants})
        assert np.all(np.isfinite(m.func(x, *([1.5] * len(m.params))))), model_id


# ----------------------------------------------------------------------- graphs

ENGINES = ["mpl", "plotly", "ggplot2"]


@pytest.mark.parametrize("engine", ENGINES)
def test_graphs_of_typed_and_global_curves(engine):
    name = {"mpl": "matplotlib"}.get(engine, engine)
    typed = {"x": "t", "y": ["y"], "fit": "custom", "fit_equation": "a*exp(-k*x) + c", "fit_start": "k=0.5"}
    shared = {"x": "Substrate (µM)", "y": ["0 µM", "1 µM", "3 µM", "10 µM"], "fit": "inhib_competitive",
              "fit_global": True, "fit_shared": "auto"}
    for data, options in ((decay_data(), typed), (sample("enzyme_inhibition"), shared)):
        content, meta = render_graph({"type": "xy", "engine": name, "options": options}, data)
        assert content and not meta.get("warnings"), meta.get("warnings")


def test_mcp_tools_run_a_global_fit():
    pytest.importorskip("mcp")
    from analysis_ui import mcp_server
    assert "global_curve_fit" in mcp_server.INSTRUCTIONS
    assert registry.ANALYSES["global_curve_fit"].public()["guide"]["sample"] in {
        e["id"] for e in json.loads((SAMPLES / "index.json").read_text(encoding="utf-8"))}
