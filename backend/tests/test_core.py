"""Tests for the framework itself: data conversion, layouts, options, API."""
import io
import json
import math

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from analysis_ui import importer, transforms
from analysis_ui.app import app
from analysis_ui.core import AnalysisError, Context, opt, registry
from analysis_ui.core.curvefit import MODELS, compare_fits, fit_model, constrain_model
from analysis_ui.core.dataset import frame_to_wire, jsonable, to_frame
from analysis_ui.graphs import GRAPHS, build_payload
from analysis_ui.graphs import compute

client = TestClient(app)

WIDE = {"columns": [
    {"name": "Control", "type": "continuous", "values": [1, 2, 3, 4, None]},
    {"name": "Drug A", "type": "continuous", "values": [2, 4, 6, 8, 10]},
]}
LONG = {"columns": [
    {"name": "y", "type": "continuous", "values": [1, 2, 3, 4, 2, 4, 6, 8, 10, None]},
    {"name": "g", "type": "nominal", "values": ["b", "b", "b", "b", "a", "a", "a", "a", "a", "a"], "levels": ["b", "a"]},
    {"name": "id", "type": "nominal", "values": ["s1", "s2", "s3", "s4", "s1", "s2", "s3", "s4", "s5", "s6"]},
]}


def test_to_frame_types_and_levels():
    df = to_frame({"columns": [
        {"name": "x", "type": "continuous", "values": [1, "2.5", "abc", None, "1,000"]},
        {"name": "g", "type": "nominal", "values": ["b", "a", None, "", 3.0]},
        {"name": "o", "type": "ordinal", "values": ["lo", "hi", "lo", "hi", "lo"], "levels": ["lo", "hi"]},
    ]})
    assert df["x"].tolist()[:2] == [1.0, 2.5] and math.isnan(df["x"][2]) and df["x"][4] == 1000
    assert list(df["g"].cat.categories) == ["b", "a", "3"]          # order of appearance, 3.0 -> "3"
    assert df["g"].isna().sum() == 2
    assert df["o"].cat.ordered and list(df["o"].cat.categories) == ["lo", "hi"]


def test_numeric_levels_sort_numerically():
    df = to_frame({"columns": [{"name": "dose", "type": "nominal", "values": [10, 2, 1, 10]}]})
    assert list(df["dose"].cat.categories) == ["1", "2", "10"]


def test_duplicate_column_names_rejected():
    with pytest.raises(AnalysisError):
        to_frame({"columns": [{"name": "a", "type": "continuous", "values": [1]},
                              {"name": "a", "type": "continuous", "values": [2]}]})


def test_groups_wide_and_long_agree():
    w = Context(to_frame(WIDE), {"layout": "wide", "columns": ["Control", "Drug A"]}).groups()
    l = Context(to_frame(LONG), {"layout": "long", "dep": "y", "group": "g"}).groups()
    assert list(w) == ["Control", "Drug A"] and list(l) == ["b", "a"]     # UI level order kept
    assert w["Control"].tolist() == l["b"].tolist() == [1, 2, 3, 4]
    assert w["Drug A"].tolist() == l["a"].tolist() == [2, 4, 6, 8, 10]


def test_paired_layouts():
    w = Context(to_frame(WIDE), {"layout": "wide", "columns": ["Control", "Drug A"]}).paired()
    assert len(w) == 4 and list(w.columns) == ["Control", "Drug A"]
    l = Context(to_frame(LONG), {"layout": "long", "dep": "y", "group": "g", "subject": "id"}).paired()
    assert len(l) == 4 and l.loc["s2", "a"] == 4 and l.loc["s2", "b"] == 2
    with pytest.raises(AnalysisError):
        dup = json.loads(json.dumps(LONG))
        dup["columns"][2]["values"][1] = "s1"
        Context(to_frame(dup), {"layout": "long", "dep": "y", "group": "g", "subject": "id"}).paired()


def test_missing_variable_is_a_friendly_error():
    ctx = Context(to_frame(LONG), {"layout": "long", "dep": None, "group": "g"})
    ctx._labels = {"dep": "Values"}
    with pytest.raises(AnalysisError, match="Values"):
        ctx.long()


def test_clean_options_coerces_and_clamps():
    schema = [opt.number("a", "A", 0.05, min=0, max=1), opt.integer("n", "N", None, min=2),
              opt.choice("c", "C", [("x", "X"), ("y", "Y")]), opt.boolean("b", "B", True),
              opt.variables("v", "V"), opt.text("t", "T")]
    out = registry.clean_options(schema, {"a": "5", "n": "", "c": "zzz", "b": 0, "v": None, "t": None,
                                          "junk": 1, "_private": 2})
    assert out == {"a": 1, "n": None, "c": "x", "b": False, "v": [], "t": "", "_private": 2}


def test_jsonable_handles_numpy_and_nan():
    out = jsonable({"a": np.float64("nan"), "b": np.int64(3), "c": np.array([1.5, np.inf]), "d": pd.NA})
    assert out == {"a": None, "b": 3, "c": [1.5, None], "d": None}
    json.dumps(out, allow_nan=False)


def test_every_registered_schema_is_well_formed():
    registry.discover()
    kinds = {"variable", "variables", "choice", "bool", "number", "integer", "text", "level", "color", "group_colors", "series_styles",
             "annotations"}
    for d in list(registry.ANALYSES.values()) + list(GRAPHS.values()):
        names = {o["name"] for o in d.options}
        for o in d.options:
            assert o["type"] in kinds, (d.id, o)
            assert o["label"], (d.id, o)
            for dep in (o.get("visible") or {}):
                assert dep in names, f"{d.id}.{o['name']}: visible refers to unknown option {dep}"
            if o["type"] == "choice":
                assert o["default"] in [c["value"] for c in o["choices"]], (d.id, o["name"])
            if o["type"] == "level":
                assert all(s in names for s in o["sources"]), (d.id, o["name"])
        json.dumps(d.public())


# ------------------------------------------------------------- curve fitting
def test_4pl_recovers_parameters():
    x = np.repeat([0.001, 0.003, 0.01, 0.03, 0.1, 0.3, 1, 3, 10, 30], 3)
    rng = np.random.default_rng(1)
    y = 5 + 95 / (1 + (0.2 / x) ** 1.3) + rng.normal(0, 1.5, len(x))
    fit = fit_model("4pl", x, y)
    assert fit.params["EC50"] == pytest.approx(0.2, rel=0.12)
    assert fit.params["HillSlope"] == pytest.approx(1.3, rel=0.12)
    assert fit.ci["EC50"][0] < 0.2 < fit.ci["EC50"][1]
    assert fit.r2 > 0.99
    assert fit.solve_x(52.5) == pytest.approx(0.2, rel=0.15)
    lo, hi = fit.band([0.2])
    assert lo[0] < fit.predict([0.2])[0] < hi[0]


def test_linear_fit_matches_ols_and_f_test():
    x = np.arange(20.0)
    y = 3 + 2 * x + np.random.default_rng(2).normal(0, 1, 20)
    fit = fit_model("linear", x, y)
    slope, intercept = np.polyfit(x, y, 1)
    assert fit.params["Slope"] == pytest.approx(slope) and fit.params["Intercept"] == pytest.approx(intercept)
    cmp = compare_fits(fit, fit_model("quadratic", x, y))
    assert cmp["df1"] == 1 and 0 <= cmp["p"] <= 1


@pytest.mark.parametrize("model", list(MODELS))
def test_every_model_fits_its_own_curve(model):
    m = MODELS[model]
    x = np.linspace(0.5, 12, 40)
    truth = {"linear": [1, 2], "quadratic": [1, 2, .3], "cubic": [1, 2, .3, .02], "4pl": [2, 90, 3, 1.5],
             "3pl": [2, 90, 3], "5pl": [2, 90, 3, 1.5, 1.2], "4pl_log": [2, 90, 5, .8], "michaelis_menten": [100, 4],
             "hill": [100, 1.6, 4], "one_site_total": [80, 3, 1.5, 4], "exp_decay": [100, 10, .4],
             "exp_decay2": [5, 60, 1.5, 40, .15], "exp_assoc": [3, 90, .35], "exp_growth": [2, .3],
             "logistic_growth": [100, 3, .9], "gompertz": [100, 3, .5], "gaussian": [50, 6, 1.5],
             "power": [3, 1.4], "log_line": [4, 7], "assoc_kinetics": [.05, .1, 100], "dissoc_kinetics": [90, .35, 5],
             "assoc_dissoc": [.05, .2, 100], "competitive_ki": [5, 90, 2], "ki_enzyme": [5, 90, 2],
             "inhib_competitive": [100, 3, 2], "inhib_uncompetitive": [100, 3, 2], "inhib_noncompetitive": [100, 3, 2],
             "inhib_mixed": [100, 3, 2, 3], "morrison": [100, 1.5]}[model]
    if m.constants:       # known experimental values are held, not fitted
        known = {"L": 5, "T0": 6, "KdL": 1, "S": 10, "Km": 4, "E": 3, "I": 2}
        model = m = constrain_model(m, {c: known[c] for c in m.constants})
    y = m.func(x, *truth)
    fit = fit_model(model, x, y + np.random.default_rng(3).normal(0, 0.01 * np.ptp(y), len(x)))
    assert fit.r2 > 0.98, (model, fit.params)


def test_fit_needs_enough_points():
    with pytest.raises(AnalysisError, match="at least"):
        fit_model("4pl", [1, 2, 3], [1, 2, 3])


# ------------------------------------------------------------ graph compute
def test_summarize_variants():
    v = [2, 4, 4, 4, 5, 5, 7, 9]
    s = compute.summarize(v, "mean", "sd")
    assert s["center"] == 5 and s["hi"] - s["center"] == pytest.approx(np.std(v, ddof=1))
    s = compute.summarize(v, "median", "iqr")
    assert s["center"] == 4.5 and (s["lo"], s["hi"]) == tuple(np.percentile(v, [25, 75]))
    assert compute.summarize([3], "mean", "sem") == {"n": 1, "center": 3.0, "lo": None, "hi": None}
    assert compute.summarize([], "mean", "sd")["n"] == 0


def test_brackets_and_adjustment():
    rng = np.random.default_rng(4)
    groups = {"a": rng.normal(0, 1, 12), "b": rng.normal(3, 1, 12), "c": rng.normal(0.2, 1, 12)}
    raw = compute.pairwise_brackets(groups, "welch", adjust="none")
    adj = compute.pairwise_brackets(groups, "welch", adjust="bonferroni")
    assert len(raw) == 3 and all(a["p"] >= r["p"] for a, r in zip(adj, raw))
    assert [(b["g1"], b["g2"]) for b in compute.pairwise_brackets(groups, "t", "control", control="b")] == [("b", "a"), ("b", "c")]
    assert [(b["g1"], b["g2"]) for b in compute.pairwise_brackets(groups, "t", "custom", custom="a vs c; B - A")] == [("a", "c"), ("b", "a")]
    assert all(b["label"] != "ns" for b in compute.pairwise_brackets(groups, "t", hide_ns=True))
    assert compute.pairwise_brackets(groups, "none") == []


def test_km_curve_against_lifelines():
    from lifelines import KaplanMeierFitter
    rng = np.random.default_rng(5)
    t, e = rng.exponential(10, 60).round(1), rng.random(60) < 0.7
    km = compute.km_curve(t, e)
    ref = KaplanMeierFitter().fit(t, e)
    for tt, ss in list(zip(km["time"], km["surv"]))[1:]:      # [0] is the artificial start (0, 1)
        assert ss == pytest.approx(float(ref.predict(tt)), abs=1e-9)
    assert km["median"] == pytest.approx(ref.median_survival_time_)
    assert km["events"] == int(e.sum())


def test_every_graph_type_prepares_a_json_safe_payload():
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
    import render_gallery as rg
    for case in rg.CASES:
        gid, sname, options = case[0], case[1], case[2]
        if options is None:
            continue
        payload, meta = build_payload({"type": gid, "options": options}, rg.sample(sname))
        json.dumps(jsonable(payload["computed"]), allow_nan=False)
        json.dumps(jsonable(payload["options"]), allow_nan=False)
        assert payload["frames"], gid
        assert payload["options"]["_theme"]["bg"] and payload["options"]["_fonts"]["family"]


def test_group_colors_override_palette():
    payload, meta = build_payload({"type": "column_bar", "options": {
        "layout": "wide", "columns": ["Control", "Drug A"], "group_colors": {"Drug A": "#123456"}, "palette": "npg"}}, WIDE)
    assert meta["groups"] == [{"name": "Control", "color": "#E64B35"}, {"name": "Drug A", "color": "#123456"}]


# ------------------------------------------------------------------ import
def test_read_text_detects_header_separator_and_types():
    sheet = importer.read_text("Group\tDose (mg)\tResp\nA\t1\t3.5\nB\t2\t\nA\t3\t5,5\n")[0]
    cols = {c["name"]: c for c in sheet["columns"]}
    assert cols["Group"]["type"] == "nominal" and cols["Dose (mg)"]["type"] == "continuous"
    assert cols["Dose (mg)"]["values"] == [1, 2, 3] and cols["Resp"]["values"][1] is None


def test_read_text_without_header():
    sheet = importer.read_text("1,2\n3,4\n")[0]
    assert [c["name"] for c in sheet["columns"]] == ["Column 1", "Column 2"]
    assert sheet["columns"][0]["values"] == [1, 3]


def test_read_excel_roundtrip():
    buf = io.BytesIO()
    with pd.ExcelWriter(buf) as xl:
        pd.DataFrame({"a": [1, 2], "b": ["x", "y"]}).to_excel(xl, sheet_name="One", index=False)
        pd.DataFrame({"c": [1.5]}).to_excel(xl, sheet_name="Two", index=False)
    sheets = importer.read_file("book.xlsx", buf.getvalue())
    assert [s["name"] for s in sheets] == ["One", "Two"] and sheets[0]["columns"][1]["type"] == "nominal"


def test_unsupported_file_type():
    with pytest.raises(AnalysisError, match="not supported"):
        importer.read_file("x.docx", b"")


# -------------------------------------------------------------- transforms
def test_transforms():
    out = transforms.transform(WIDE, "log10", ["Drug A"])["columns"][0]
    assert out["name"] == "Drug A (log10)" and out["values"][4] == pytest.approx(1.0)
    out = transforms.transform(WIDE, "formula", [], formula="`Drug A` / Control", name="Ratio")["columns"][0]
    assert out["name"] == "Ratio" and out["values"][:4] == [2, 2, 2, 2] and out["values"][4] is None
    with pytest.raises(AnalysisError):
        transforms.transform(WIDE, "formula", [], formula="nonsense +")
    long = transforms.reshape(WIDE, "stack", ["Control", "Drug A"])
    assert [c["name"] for c in long["columns"]] == ["Group", "Value"] and len(long["columns"][1]["values"]) == 9
    wide = transforms.reshape(LONG, "unstack", [], id_column="g", value_column="y")
    assert [c["name"] for c in wide["columns"]] == ["b", "a"]


# --------------------------------------------------------------------- API
def test_api_catalog_and_samples():
    cat = client.get("/api/catalog").json()
    assert cat["engines"]["python"] is True and len(cat["graphs"]) >= 30 and cat["themes"] and cat["palettes"]
    samples = client.get("/api/samples").json()
    assert len(samples) >= 10
    for s in samples:
        got = client.get(f"/api/samples/{s['id']}").json()
        assert got["status"] == "ok" and got["sheets"][0]["columns"], s["id"]
    assert client.get("/api/samples/nope").status_code == 404


def test_api_errors_are_reported_not_raised():
    r = client.post("/api/analyses/run", json={"analysis": "does_not_exist", "options": {}, "data": WIDE}).json()
    assert r["status"] == "error"
    r = client.post("/api/graphs/render", json={"graph": {"type": "column_bar", "options": {"layout": "wide", "columns": []}}, "data": WIDE}).json()
    assert r["status"] == "error" and "Groups" in r["message"]
    r = client.post("/api/graphs/export", json={"graph": {"type": "nope"}, "data": WIDE, "format": "png"})
    assert r.status_code == 400
    r = client.post("/api/import/text", json={"text": "  "}).json()
    assert r["status"] == "error"
    r = client.post("/api/transform", json={"data": WIDE, "op": "zscore", "columns": ["Control"]}).json()
    assert r["status"] == "ok" and r["columns"][0]["name"] == "Control (z)"


# ------------------------------------------------------------------ layouts
def test_layout_composes_panels_with_unique_ids():
    import re
    from analysis_ui import layouts
    panel = {"graph": {"type": "column_bar", "engine": "matplotlib",
                       "options": {"layout": "wide", "columns": ["Control", "Drug A"]}}, "data": WIDE}
    spec = {"panels": [panel, panel, panel], "cols": 2, "width": 6, "panel_height": 2.5, "gap": 0.2, "labels": "A"}
    svg = layouts.render_layout(spec, "svg").decode()
    assert 'width="432.00pt"' in svg and 'height="374.40pt"' in svg       # 6 in × (2 × 2.5 + 0.2) in
    ids = re.findall(r'\bid="([^"]+)"', svg)
    assert len(ids) == len(set(ids)) and any(i.startswith("p2-") for i in ids)
    assert ">A</text>" in svg and ">C</text>" in svg
    from PIL import Image
    png = Image.open(io.BytesIO(layouts.render_layout(spec, "png", dpi=100)))
    assert png.size == (600, 520)
    assert layouts.render_layout(spec, "pdf", dpi=100)[:4] == b"%PDF"
    with pytest.raises(AnalysisError):
        layouts.render_layout({"panels": []})
    r = client.post("/api/layouts/render", json={"layout": spec}).json()
    assert r["status"] == "ok" and r["svg"].startswith("<svg")
    bad = dict(spec, panels=[{"graph": {"type": "column_bar", "options": {"layout": "wide", "columns": []}}, "data": WIDE}])
    r = client.post("/api/layouts/render", json={"layout": bad}).json()
    assert r["status"] == "error" and r["message"].startswith("Panel 1")


def test_median_with_sd_or_sem_bars_draws_the_iqr_and_says_so():
    spec = {"type": "column_bar", "options": {"layout": "wide", "columns": ["Control", "Drug A"], "center": "median", "error": "sem"}}
    payload, meta = build_payload(spec, WIDE)
    row = payload["frames"]["summary"].iloc[1]
    assert (row["lo"], row["hi"]) == tuple(np.percentile([2, 4, 6, 8, 10], [25, 75]))
    assert payload["computed"]["error"] == "iqr" and any("interquartile" in w for w in meta["warnings"])
    _, meta = build_payload({"type": "column_bar", "options": {"layout": "wide", "columns": ["Control", "Drug A"]}}, WIDE)
    assert not meta["warnings"]


def test_family_tests_for_brackets_match_reference_procedures():
    from scipy import stats
    rng = np.random.default_rng(11)
    groups = {"ctrl": rng.normal(0, 1, 9), "a": rng.normal(1.2, 1, 8), "b": rng.normal(0.3, 3, 10), "c": rng.normal(2.5, 1, 9)}
    names = list(groups)
    tk = {(b["g1"], b["g2"]): b["p"] for b in compute.pairwise_brackets(groups, "tukey", adjust="bonferroni")}
    ref = stats.tukey_hsd(*groups.values()).pvalue
    assert len(tk) == 6 and tk[("ctrl", "c")] == pytest.approx(ref[0, 3])        # the correction option is not applied on top
    dn = compute.pairwise_brackets(groups, "dunnett", comparisons="all", control="ctrl")
    refd = stats.dunnett(groups["a"], groups["b"], groups["c"], control=groups["ctrl"]).pvalue
    assert [(b["g1"], b["g2"]) for b in dn] == [("ctrl", "a"), ("ctrl", "b"), ("ctrl", "c")]
    assert [b["p"] for b in dn] == pytest.approx(list(refd), rel=2e-2)             # scipy's Dunnett integrates numerically
    gh = compute.pairwise_brackets(groups, "games_howell")
    assert all(0 <= b["p"] <= 1 for b in gh) and len(gh) == 6
    x, y = groups["ctrl"], groups["c"]
    se = np.sqrt(x.var(ddof=1) / len(x) + y.var(ddof=1) / len(y))
    df = se ** 4 / ((x.var(ddof=1) / len(x)) ** 2 / (len(x) - 1) + (y.var(ddof=1) / len(y)) ** 2 / (len(y) - 1))
    assert next(b["p"] for b in gh if (b["g1"], b["g2"]) == ("ctrl", "c")) == pytest.approx(
        stats.studentized_range.sf(abs(x.mean() - y.mean()) / se * np.sqrt(2), 4, df))
    import scikit_posthocs as sp
    du = compute.pairwise_brackets(groups, "dunn", adjust="holm")
    assert [b["p"] for b in du] == pytest.approx(
        [sp.posthoc_dunn(list(groups.values()), p_adjust="holm").to_numpy()[names.index(b["g1"]), names.index(b["g2"])] for b in du])
    payload, _ = build_payload({"type": "column_bar", "options": {"layout": "wide", "columns": ["Control", "Drug A"], "stat_test": "tukey"}}, WIDE)
    assert len(payload["computed"]["brackets"]) == 1


def test_summaries_write_p_bounds_as_inequalities():
    from analysis_ui.core.results import normalize, tidy_p
    assert tidy_p("F(3, 44) = 10.64, P = <0.0001; R² = 0.42") == "F(3, 44) = 10.64, P < 0.0001; R² = 0.42"
    assert tidy_p("p = >0.9999 and P value = <0.0001") == "p > 0.9999 and P value < 0.0001"
    assert tidy_p("P = 0.0312, n = 12") == "P = 0.0312, n = 12"
    out = normalize({"elements": [{"type": "text", "content": "t = 9, P = <0.0001", "kind": "summary"},
                                  {"type": "table", "columns": [], "rows": [], "footnotes": "P = <0.0001 by Tukey"}],
                     "warnings": "P = <0.0001"})
    assert out["elements"][0]["content"] == "t = 9, P < 0.0001"
    assert out["elements"][1]["footnotes"] == ["P < 0.0001 by Tukey"] and out["warnings"] == ["P < 0.0001"]
    wide = {"columns": [{"name": "a", "type": "continuous", "values": [1, 2, 3, 2, 1, 2, 3, 2]},
                        {"name": "b", "type": "continuous", "values": [101, 102, 103, 102, 101, 102, 103, 102]}]}
    res = registry.run_analysis("ttest_unpaired", wide, {"layout": "wide", "columns": ["a", "b"]})
    text = " ".join(e.get("content") or "" for e in res["results"]["elements"] if e["type"] == "text")
    assert "P < 0.0001" in text and "= <" not in text


def test_pooled_sd_bracket_tests_match_textbook_formulas():
    from scipy import stats
    from statsmodels.stats.multitest import multipletests
    rng = np.random.default_rng(5)
    groups = {"a": rng.normal(0, 1, 7), "b": rng.normal(1, 1, 9), "c": rng.normal(2, 1.5, 8)}
    arrays = list(groups.values())
    df = sum(map(len, arrays)) - 3
    mse = sum(((v - v.mean()) ** 2).sum() for v in arrays) / df
    raw = []
    for x, y in ((arrays[0], arrays[1]), (arrays[0], arrays[2]), (arrays[1], arrays[2])):
        raw.append(2 * stats.t.sf(abs(x.mean() - y.mean()) / np.sqrt(mse * (1 / len(x) + 1 / len(y))), df))
    for adjust, name in (("none", None), ("bonferroni", "bonferroni"), ("sidak", "sidak"), ("holm_sidak", "holm-sidak")):
        got = [b["p"] for b in compute.pairwise_brackets(groups, "anova_t", adjust=adjust)]
        want = raw if name is None else list(multipletests(raw, method=name)[1])
        assert got == pytest.approx(want)
    ctrl = compute.pairwise_brackets(groups, "anova_t", comparisons="control", control="a", adjust="bonferroni")
    assert [b["p"] for b in ctrl] == pytest.approx([min(1, 2 * p) for p in raw[:2]])   # corrected over the two comparisons shown


@pytest.mark.parametrize("formula", [
    'Control.to_csv("x.csv")', '__import__("os").system("true")', '`Drug A`.__class__', 'Control[0]',
    '(lambda: 1)()', '@pd', 'open("x")', 'log10(Control, out=Control)', '"a" * 3', 'Control if 1 else 0'])
def test_formulas_can_do_arithmetic_and_nothing_else(formula, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    with pytest.raises(AnalysisError, match="formula could not be evaluated"):
        transforms.transform(WIDE, "formula", [], formula=formula, name="x")
    assert not list(tmp_path.iterdir())


def test_formula_values():
    def run(f):
        return transforms.transform(WIDE, "formula", [], formula=f, name="out")["columns"][0]["values"]
    base = run("Control")
    assert run("-Control * 2 + 1")[0] == pytest.approx(1 - 2 * base[0])
    assert run("log10(`Drug A`) ** 2")[0] == pytest.approx(np.log10(run("`Drug A`")[0]) ** 2)
    assert run("(Control > 0) & (Control < 1e9)")[0] == 1
    assert run("sqrt(4)")[:2] == [2, 2]
    assert run("9 ** 9 ** 9")[0] is None


def test_the_server_ai_key_is_not_sent_to_another_address(monkeypatch):
    from analysis_ui import ai
    monkeypatch.setenv("AUI_OPENAI_API_KEY", "server-key")
    monkeypatch.setenv("AUI_OPENAI_BASE_URL", "https://ai.example.org/v1")
    assert ai.resolve_config({})["api_key"] == "server-key"
    assert ai.resolve_config({"base_url": "https://ai.example.org/v1/chat/completions"})["api_key"] == "server-key"
    assert ai.resolve_config({"base_url": "https://elsewhere.example/v1"})["api_key"] == ""
    assert ai.resolve_config({"base_url": "https://elsewhere.example/v1", "api_key": "mine"})["api_key"] == "mine"
