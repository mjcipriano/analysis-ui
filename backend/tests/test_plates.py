"""Plate-reader import: parsing exports, layouts, normalisation, QC and tables."""
from __future__ import annotations

import io
import math

import numpy as np
import pytest
from fastapi.testclient import TestClient

from analysis_ui import plate_api, plates
from analysis_ui.app import app
from analysis_ui.core.errors import AnalysisError

client = TestClient(app)


def grid(nr, nc, f=lambda r, c: r * 100 + c + 1):
    return [[f(r, c) for c in range(nc)] for r in range(nr)]


def text_block(g, sep="\t", fmt=str, header=True):
    lines = [sep.join([""] + [str(i + 1) for i in range(len(g[0]))])] if header else []
    lines += [sep.join([plates.row_label(r)] + [fmt(v) for v in row]) for r, row in enumerate(g)]
    return "\n".join(lines)


@pytest.mark.parametrize("fmt", [24, 48, 96, 384, 1536])
def test_every_plate_format_as_a_grid(fmt):
    nr, nc = plates.FORMATS[fmt]
    g = grid(nr, nc)
    got = plates.parse_text("Instrument export\nOperator: x\n\n" + text_block(g))
    assert got["format"] == fmt and len(got["reads"]) == 1 and not got["warnings"]
    assert got["reads"][0]["values"] == [[float(v) for v in row] for row in g]


@pytest.mark.parametrize("sep,dec", [(",", "."), (";", ","), ("\t", ","), (" ", ".")])
def test_delimiters_and_decimal_commas(sep, dec):
    g = grid(8, 12, lambda r, c: round(0.05 + r / 7 + c / 130, 3))
    got = plates.parse_text(text_block(g, sep, lambda v: f"{v:.3f}".replace(".", dec), header=sep != " "))
    assert got["format"] == 96
    assert np.allclose(got["reads"][0]["values"], g)


def test_several_blocks_titles_header_junk_and_overflow():
    a, b = grid(8, 12), grid(8, 12, lambda r, c: r + c)
    a_text = text_block(a).replace("\t101\t", "\tOVRFLW\t", 1)
    text = f"Run 7\nDate\t2026-01-02\n\nRead 1: 450 nm\n{a_text}\n\nResults\n\nRead 2: 620 nm\n{text_block(b)}\n"
    got = plates.parse_text(text)
    assert [r["name"] for r in got["reads"]] == ["Read 1: 450 nm", "Read 2: 620 nm"]
    assert got["reads"][0]["values"][1][0] is None            # B1 was over range
    assert any("B1" in w for w in got["warnings"])
    assert got["reads"][1]["values"][7][11] == 18


def test_interleaved_wavelengths_and_a_partial_plate():
    lines = ["<>,1,2,3,4,5,6"]
    for r, letter in enumerate("CD"):
        lines.append(f"{letter}," + ",".join(f"{r + k / 10}" for k in range(6)) + ",450")
        lines.append("," + ",".join(f"{100 + r + k}" for k in range(6)) + ",620")
    got = plates.parse_text("\n".join(lines))
    assert got["format"] == 24                                 # six columns, rows C and D
    assert [r["name"] for r in got["reads"]] == ["450", "620"]
    assert got["reads"][0]["values"][0][0] is None and got["reads"][0]["values"][2][1] == 0.1
    assert got["reads"][1]["values"][3][5] == 106


def test_grid_without_a_header_row():
    text = "\n".join(f"{plates.row_label(r)},{r},{r + 1},{r + 2}" for r in range(4))
    got = plates.parse_text(text)
    assert got["reads"][0]["values"][3][:3] == [3.0, 4.0, 5.0]


def test_well_list_with_several_value_columns():
    lines = ["Plate report", "Well\tSample\tOD450\tOD620"]
    lines += [f"{plates.row_label(r)}{c + 1:02d}\tx\t{r + c}\t0.04" for r in range(8) for c in range(12)]
    got = plates.parse_text("\n".join(lines))
    assert got["format"] == 96 and [r["name"] for r in got["reads"]] == ["OD450", "OD620"]
    assert got["reads"][0]["values"][7][11] == 18


def test_long_list_split_by_time_and_wide_kinetic_table():
    long = ["Well,Time,Value"] + [f"A{c},{t},{t * 10 + c}" for t in (0, 5) for c in range(1, 13)]
    got = plates.parse_text("\n".join(long))
    assert len(got["reads"]) == 2 and got["reads"][1]["values"][0][0] == 51
    wide = ["Time,T°,A1,A2,A3,B1,B2,B3", "00:00,37,1,2,3,4,5,6", "00:05,37,7,8,9,10,11,12"]
    got = plates.parse_text("\n".join(wide))
    assert [r["name"] for r in got["reads"]] == ["Time 00:00", "Time 00:05"]
    assert got["reads"][1]["values"][1][2] == 12


def test_xlsx_with_two_sheets_and_upload_route():
    import openpyxl
    book = openpyxl.Workbook()
    for i, title in enumerate(["First", "Second"]):
        ws = book.active if i == 0 else book.create_sheet()
        ws.title = title
        ws.append(["Plate reader export"])
        ws.append([None, *range(1, 13)])
        for r in range(8):
            ws.append([plates.row_label(r), *[r * 12 + c + i * 1000 for c in range(12)]])
    buf = io.BytesIO()
    book.save(buf)
    r = client.post("/api/plate/parse-file", files={"file": ("p.xlsx", buf.getvalue())}).json()
    assert r["status"] == "ok" and len(r["reads"]) == 2
    assert r["reads"][1]["name"].startswith("Second") and r["reads"][1]["values"][0][1] == 1001


def test_a_file_without_a_plate_is_refused_with_advice():
    with pytest.raises(AnalysisError, match="Well"):
        plates.parse_text("name,score\nann,1\nbob,2\n")
    assert client.post("/api/plate/parse-text", json={"text": "  "}).json()["status"] == "error"


def test_layout_regions_series_and_errors():
    wells = plates.expand_layout({"regions": [
        {"wells": "B2:C4", "role": "sample", "name": "X", "series": {"start": 9, "factor": 3, "direction": "right"}},
        {"wells": "D1:F1", "role": "sample", "name": "Y", "series": {"start": 8, "factor": 2, "direction": "up"}},
    ], "wells": {"A1": {"role": "blank"}}}, 96)
    assert [wells[w]["conc"] for w in ("B2", "B3", "B4", "C2")] == [9, 3, 1, 9]
    assert [wells[w]["conc"] for w in ("F1", "E1", "D1")] == [8, 4, 2]
    assert wells["A1"]["role"] == "blank"
    for bad in ({"wells": {"Z99": {"role": "blank"}}}, {"wells": {"A1": {"role": "nope"}}},
                {"regions": [{"wells": "A1:Q3", "role": "blank"}]},
                {"regions": [{"wells": "A1", "series": {"start": 0, "factor": 3}}]}):
        with pytest.raises(AnalysisError):
            plates.expand_layout(bad, 96)


# ------------------------------------------------------------------ analysis
CONTROLS = {"regions": [{"wells": "A1:A4", "role": "blank"}, {"wells": "B1:B4", "role": "negative"},
                        {"wells": "C1:C4", "role": "positive"},
                        {"wells": "D1:D3", "role": "sample", "name": "S", "conc": 2, "unit": "µM"},
                        {"wells": "E1:E3", "role": "sample", "name": "S", "conc": 1, "unit": "µM"}]}
VALUES = {"A": [10, 12, 8, 10], "B": [110, 118, 102, 110], "C": [30, 34, 26, 30], "D": [60, 70, 80], "E": [90, 95, 85]}


def read_of(values):
    g = [[None] * 12 for _ in range(8)]
    for letter, vals in values.items():
        r = "ABCDEFGH".index(letter)
        g[r][:len(vals)] = vals
    return {"name": "R", "format": 96, "values": g}


def test_blank_normalisation_and_qc_against_formulas():
    res = plates.analyze(read_of(VALUES), CONTROLS, {"normalise": "percent_effect"})
    assert res["blank"]["value"] == 10
    neg, pos = np.array(VALUES["B"]) - 10, np.array(VALUES["C"]) - 10
    assert res["wells"]["D1"]["corrected"] == 50
    assert res["wells"]["D1"]["normalised"] == pytest.approx(100 * (neg.mean() - 50) / (neg.mean() - pos.mean()))
    sdp, sdn = pos.std(ddof=1), neg.std(ddof=1)
    span = neg.mean() - pos.mean()
    q = res["qc"]
    assert q["zprime"] == pytest.approx(1 - 3 * (sdp + sdn) / span)
    assert q["signal_window"] == pytest.approx((span - 3 * (sdp + sdn)) / sdn)
    assert q["signal_background"] == pytest.approx(neg.mean() / pos.mean())
    assert q["signal_noise"] == pytest.approx(span / sdp)
    mad = lambda v: 1.4826 * np.median(np.abs(v - np.median(v)))
    assert q["zprime_robust"] == pytest.approx(1 - 3 * (mad(pos) + mad(neg)) / abs(np.median(pos) - np.median(neg)))
    g = next(g for g in res["groups"] if g["name"] == "S" and g["conc"] == 2)
    d = np.array(VALUES["D"]) - 10
    assert g["cv"] == pytest.approx(100 * d.std(ddof=1) / d.mean()) and g["wells"] == ["D1", "D2", "D3"]
    xy = res["tables"]["dose_response"]
    assert xy["table"]["kind"] == "xy"
    assert [c["name"] for c in xy["columns"]] == ["Concentration (µM)", "S – replicate 1", "S – replicate 2",
                                                  "S – replicate 3"]
    assert xy["columns"][0]["values"] == [1, 2]
    assert xy["columns"][1]["values"][1] == res["wells"]["D1"]["normalised"]


@pytest.mark.parametrize("norm,expected", [("none", 50), ("percent_of_negative", 50.0), ("fold", 0.5)])
def test_other_normalisations(norm, expected):
    res = plates.analyze(read_of(VALUES), CONTROLS, {"normalise": norm})
    w = res["wells"]["D1"]
    assert (w["corrected"] if norm == "none" else w["normalised"]) == pytest.approx(expected)


def test_reference_read_ratio_and_subtraction():
    main, ref = read_of({"A": [10, 20]}), read_of({"A": [2, 5]})
    assert plates.analyze(main, {}, {"reference": "ratio"}, ref)["wells"]["A1"]["raw"] == 5
    assert plates.analyze(main, {}, {}, ref)["wells"]["A2"]["raw"] == 15


def test_normalisation_needs_its_controls_and_format_must_fit():
    with pytest.raises(AnalysisError, match="negative"):
        plates.analyze(read_of(VALUES), {}, {"normalise": "percent_effect"})
    with pytest.raises(AnalysisError, match="larger plate"):
        plates.analyze(read_of(VALUES), {"format": 24, "wells": {}}, {}) if False else plates.analyze(
            {"name": "R", "values": grid(8, 12)}, {"format": 24}, {})


def test_standard_curve_table_has_unknowns_without_concentration():
    examples = client.get("/api/plate/examples").json()
    elisa = next(e for e in examples if e["id"] == "elisa_96")
    res = client.post("/api/plate/analyze", json={"reads": elisa["reads"], "layout": elisa["layout"],
                                                  "settings": elisa["settings"]}).json()["result"]
    t = res["tables"]["standard_curve"]
    conc, signal = t["columns"][1]["values"], t["columns"][2]["values"]
    assert sum(v is not None for v in conc) == 14 and t["unknowns"] == 16
    assert all(v is not None for v in signal)
    # the table goes straight into the standard-curve analysis
    from analysis_ui.core import registry
    out = registry.run_analysis("interpolate_standard_curve",
                                {"columns": t["columns"]},
                                {"x": t["x"], "y": t["y"], "label": t["label"], "model": "4pl"})
    assert out["status"] == "ok", out.get("message")


def test_example_plates_and_guide():
    examples = client.get("/api/plate/examples").json()
    assert {e["id"] for e in examples} == {"dose_response_96", "elisa_96", "screen_384"}
    for e in examples:
        res = plate_api.analyze_reads(e["reads"], e["layout"], e["settings"])
        assert res["tables"]["wells"]["columns"]
    screen = next(e for e in examples if e["id"] == "screen_384")
    assert plate_api.analyze_reads(screen["reads"], screen["layout"], screen["settings"])["qc"]["zprime"] > 0.5
    guide = client.get("/api/plate/guide").json()
    assert guide["sections"] and all(s["title"] and s["text"] for s in guide["sections"])
    assert client.post("/api/plate/analyze", json={"reads": []}).json()["status"] == "error"
