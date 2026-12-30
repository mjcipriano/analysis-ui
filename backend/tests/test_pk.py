"""Non-compartmental analysis: the parts not covered by the validation cases
(below-limit samples, terminal window, units, layouts, refusals)."""
import math

import numpy as np
import pytest

from analysis_ui.core import nca as N
from analysis_ui.core import registry
from analysis_ui.core.errors import AnalysisError

registry.discover()
T = [0.0, 0.5, 1, 2, 4, 8, 12]
C = [0.0, 40, 70, 60, 30, 7.5, 1.875]


def test_log_down_is_exact_for_an_exponential_decline():
    t = np.array([0.0, 2.0, 7.0])
    c = 50 * np.exp(-0.4 * t)
    r = N.nca(t, c, method="linlog")
    assert r["auc_last"] == pytest.approx(50 / 0.4 * (1 - math.exp(-0.4 * 7)), rel=1e-12)
    assert N.nca(t, c, method="linear")["auc_last"] > r["auc_last"]


def test_below_limit_samples():
    nan = float("nan")
    t, c, info = N.prepare_profile([0, 1, 2, 3, 4], [nan, 10, 5, nan, 1], [True, False, False, True, False])
    assert t.tolist() == [0, 1, 2, 4] and c.tolist() == [0, 10, 5, 1]
    assert info == {"blq": 2, "excluded": 1}
    t, c, info = N.prepare_profile([0, 1, 2, 3, 4], [nan, 10, 5, nan, 1], [True, False, False, True, False],
                                   after="zero")
    assert c.tolist() == [0, 10, 5, 0, 1] and info["excluded"] == 0


def test_manual_terminal_window_and_missing_slope():
    r = N.nca(T, C, manual=(4, 12))
    assert r["lz_n"] == 3 and r["lz_start"] == 4 and r["lz"] == pytest.approx(math.log(2) / 2)
    r = N.nca([0, 1, 2], [0, 5, 9])
    assert r["lz"] is None and r["auc_inf"] is None and r["auc_last"] > 0 and r["notes"]


def test_refusals():
    with pytest.raises(AnalysisError, match="same time"):
        N.prepare_profile([1, 1], [2, 3])
    with pytest.raises(AnalysisError, match="negative"):
        N.prepare_profile([0, 1], [-1, 3])
    with pytest.raises(AnalysisError, match="infusion time"):
        N.nca(T, C, route="iv_infusion")


def _run(data, **options):
    cols = [{"name": k, "type": "nominal" if any(isinstance(x, str) for x in v) else "continuous", "values": v}
            for k, v in data.items()]
    out = registry.run_analysis("pk_nca", {"columns": cols}, options)
    assert out["status"] == "ok", out.get("message")
    return {e.get("title"): e for e in out["results"]["elements"] if e["type"] == "table"}, out["results"]


def test_wide_and_long_layouts_agree():
    wide, _ = _run({"t": T, "S1": C, "S2": [2 * v for v in C]}, layout="wide", time="t", columns=["S1", "S2"],
                   dose=10.0)
    long, _ = _run({"t": T * 2, "c": C + [2 * v for v in C], "id": ["S1"] * 7 + ["S2"] * 7}, layout="long",
                   time="t", conc="c", subject="id", dose=10.0)
    for a, b in zip(wide["Exposure"]["rows"], long["Exposure"]["rows"]):
        assert a["auc_inf"] == pytest.approx(b["auc_inf"]) and a["subject"] == b["subject"]
    first, second = wide["Elimination and disposition"]["rows"]
    assert first["cl"] == pytest.approx(2 * second["cl"])           # same dose, twice the exposure


def test_units_scale_clearance():
    base = dict(layout="long", time="t", conc="c", dose=10.0)
    ng, _ = _run({"t": T, "c": C}, **base, conc_unit="ng/mL", dose_unit="mg")
    ug, _ = _run({"t": T, "c": C}, **base, conc_unit="µg/mL", dose_unit="mg")
    cl = lambda t: t["Elimination and disposition"]["rows"][0]["cl"]          # noqa: E731
    assert cl(ng) == pytest.approx(1000 * cl(ug))
    molar, _ = _run({"t": T, "c": C}, **base, conc_unit="µM", dose_unit="mg", mol_weight=500.0)
    # 1 µM of a compound of 500 g/mol is 0.5 mg/L
    assert cl(molar) == pytest.approx(cl(ug) / 0.5, rel=1e-9)


def test_pooled_profile_is_announced():
    tables, res = _run({"t": T * 2, "c": C + [v * 1.2 for v in C]}, layout="long", time="t", conc="c")
    assert len(tables["Exposure"]["rows"]) == 1
    assert any("pooled" in str(e.get("content", "")) for e in res["elements"])
