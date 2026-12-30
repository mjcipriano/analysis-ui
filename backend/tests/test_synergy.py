"""Synergy models: properties that follow from the definitions, input layouts
and the refusals."""
import math

import numpy as np
import pytest

from analysis_ui.core import registry
from analysis_ui.core import synergy as S
from analysis_ui.core.errors import AnalysisError

registry.discover()
DOSES = [0.0, 0.1, 0.3, 1.0, 3.0, 10.0]


def hill(d, ec50, h=1.5, top=100.0):
    return 0.0 if d == 0 else top * d ** h / (d ** h + ec50 ** h)


def long_table(effect, a=DOSES, b=DOSES):
    rows = [(x, y, effect(x, y)) for x in a for y in b]
    return [r[0] for r in rows], [r[1] for r in rows], [r[2] for r in rows]


def test_a_drug_combined_with_itself_is_loewe_additive():
    # "drug B" is the same compound: the combination is just a higher dose
    m = S.build_matrix(*long_table(lambda a, b: hill(a + b, 1.0)))
    res = S.synergy(m, models=("loewe", "hsa", "bliss"))
    assert np.nanmax(np.abs(res.models["loewe"].excess)) < 1e-4
    # ... although HSA calls it synergy, which is why the models are kept apart
    assert res.score("hsa")["score"] > 3


def test_bliss_and_hsa_on_a_matrix_worked_by_hand():
    m = S.build_matrix([0, 0, 1, 1], [0, 1, 0, 1], [0, 30, 40, 70])
    res = S.synergy(m, models=("hsa", "bliss"))
    assert res.models["hsa"].excess[1, 1] == pytest.approx(70 - 40)
    assert res.models["bliss"].excess[1, 1] == pytest.approx(70 - (40 + 30 - 40 * 30 / 100))
    assert res.score("bliss")["n"] == 1


def test_viability_is_the_complement_of_inhibition():
    a, b, y = long_table(lambda a, b: hill(a, 1.0) + hill(b, 2.0) * (1 - hill(a, 1.0) / 100))
    one = S.build_matrix(a, b, y).mean
    two = S.build_matrix(a, b, [100 - v for v in y], response_type="viability").mean
    np.testing.assert_allclose(one, two)


def test_matrix_without_single_agents_is_refused():
    with pytest.raises(AnalysisError, match="no dose 0"):
        S.build_matrix([1, 1, 2, 2], [1, 2, 1, 2], [10, 20, 30, 40])
    with pytest.raises(AnalysisError, match="alone"):
        S.build_matrix([0, 0, 1], [0, 1, 1], [0, 20, 40])
    with pytest.raises(AnalysisError, match="negative"):
        S.build_matrix([-1, 0], [0, 1], [1, 2])


def test_two_doses_give_hsa_and_bliss_but_no_curve_models():
    m = S.build_matrix(*long_table(lambda a, b: hill(a + b, 1.0), a=[0, 1, 3], b=[0, 1, 3]))
    res = S.synergy(m)
    assert set(res.models) == {"hsa", "bliss"}
    assert any("three doses" in w for w in res.warnings)


def test_combination_index_of_an_additive_pair_is_one():
    # mutually exclusive drugs obeying the median-effect equation: CI = 1 at every dose
    def effect(a, b):
        x = a / 1.0 + b / 2.0
        return 100 * x / (1 + x)
    m = S.build_matrix(*long_table(effect))
    ci = S.combination_index(m.a, m.b, m.mean)
    values = [p["ci"] for p in ci.points if p["ci"] is not None]
    assert values and max(abs(v - 1) for v in values) < 1e-9
    assert ci.a.dm == pytest.approx(1.0) and ci.b.dm == pytest.approx(2.0)
    assert all(math.isclose(v, 1.0, abs_tol=1e-9) for r in ci.ratios for v in r["ci"].values())


def test_dose_headers():
    assert S.parse_dose_header("0.3") == 0.3
    assert S.parse_dose_header("B = 1e-2 µM – replicate 2") == 0.01
    assert S.parse_dose_header("Vehicle") is None


def test_matrix_layout_and_blocks_run_through_the_analysis():
    header = [f"{d:g}" for d in DOSES]
    cols = [{"name": "Dose A", "type": "continuous", "values": DOSES}]
    cols += [{"name": h, "type": "continuous", "values": [hill(a, 1) + hill(b, 2) * (1 - hill(a, 1) / 100)
                                                          for a in DOSES]} for h, b in zip(header, DOSES)]
    out = registry.run_analysis("drug_synergy", {"columns": cols},
                                {"layout": "matrix", "row_dose": "Dose A", "columns": header})
    assert out["status"] == "ok", out.get("message")
    scores = next(e for e in out["results"]["elements"] if e.get("title") == "Synergy scores")["rows"]
    bliss = next(r for r in scores if r["model"].startswith("Bliss"))
    assert bliss["score"] == pytest.approx(0, abs=1e-9)

    a, b, y = long_table(lambda a, b: hill(a + b, 1.0))
    cols = [{"name": "A", "type": "continuous", "values": a * 2}, {"name": "B", "type": "continuous", "values": b * 2},
            {"name": "E", "type": "continuous", "values": y * 2},
            {"name": "Line", "type": "nominal", "values": ["first"] * len(a) + ["second"] * len(a)}]
    out = registry.run_analysis("drug_synergy", {"columns": cols},
                                {"layout": "long", "dose_a": "A", "dose_b": "B", "response": "E", "block": "Line"})
    assert out["status"] == "ok", out.get("message")
    titles = [e.get("title") for e in out["results"]["elements"]]
    assert "first: Synergy scores" in titles and "second: Synergy scores" in titles
