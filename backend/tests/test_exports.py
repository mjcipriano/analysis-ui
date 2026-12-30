"""Native-format exports: every endpoint and format returns a real file of
that type (checked by re-opening it), plus the error paths."""
from __future__ import annotations

import io
import json
import os
import re
import subprocess
import sys
import zipfile
from xml.etree import ElementTree as ET

import pandas as pd
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from analysis_ui import exports, layouts
from analysis_ui.core import registry
from analysis_ui.core.rbridge import r_info, rscript_path
from analysis_ui.export_api import router
from analysis_ui.graphs.registry import render_graph

registry.discover()
_app = FastAPI()
_app.include_router(router)
client = TestClient(_app)

WIDE = {"columns": [
    {"name": "Control", "type": "continuous", "values": [1, 2, 3, 4, 5.5]},
    {"name": "Drug A", "type": "continuous", "values": [3, 4, 5, 6.5, None]},
]}
MIXED = {"columns": [
    {"name": "Subject ID", "type": "nominal", "values": ["s1", "s2", "s3", "s4"]},
    {"name": "Dose (mg)", "type": "continuous", "values": [1, 2.5, None, 1e-6]},
    {"name": "Sex", "type": "nominal", "values": ["F", "M", None, "F"], "levels": ["M", "F"]},
    {"name": "Größe µ", "type": "continuous", "values": [1.5, 2, 3, 4]},
]}
LONG = {"columns": [
    {"name": "y", "type": "continuous", "values": [1, 2, 3, 4, 5, 6, 7, 9, 2, 3, 4, 6]},
    {"name": "x", "type": "nominal", "values": ["a", "a", "a", "b", "b", "b", "a", "a", "a", "b", "b", "b"]},
    {"name": "g", "type": "nominal", "values": ["m"] * 6 + ["f"] * 6},
]}
XY = {"columns": [
    {"name": "Dose", "type": "continuous", "values": [1, 1, 2, 2, 3, 3, 4, 4]},
    {"name": "Resp", "type": "continuous", "values": [1.1, 0.9, 2.2, 1.8, 3.1, 2.9, 4.3, 3.9]},
]}
BAR = {"type": "column_bar", "engine": "matplotlib",
       "options": {"layout": "wide", "columns": ["Control", "Drug A"], "error": "sd", "title": "My bars"}}
GROUPED = {"type": "grouped_bar", "engine": "matplotlib", "options": {"layout": "long", "dep": "y", "x": "x", "group": "g"}}
XLSX = exports.MIME["xlsx"]


def post(path: str, body: dict, status: int = 200):
    r = client.post(f"/api/export/{path}", json=body)
    assert r.status_code == status, r.text[:500]
    if status == 200:
        assert "attachment" in r.headers["content-disposition"]
    else:
        assert r.json()["status"] == "error" and r.json()["message"]
    return r


def filename(r) -> str:
    return re.search(r'filename="([^"]+)"', r.headers["content-disposition"]).group(1)


@pytest.fixture(scope="module")
def ttest() -> dict:
    out = registry.run_analysis("ttest_unpaired", WIDE, {"layout": "wide", "columns": ["Control", "Drug A"]})
    assert out["status"] == "ok", out
    return out["results"]


@pytest.fixture(scope="module")
def items(ttest) -> list[dict]:
    return [{"name": "Unpaired t test", "subtitle": "Control vs Drug A", "results": ttest},
            {"name": "Hand-made / [odd] name", "results": {"elements": [
                {"type": "heading", "text": "Section"},
                {"type": "text", "kind": "summary", "content": "All good."},
                {"type": "table", "title": "Numbers", "columns": [
                    {"key": "g", "label": "Group", "format": "text"}, {"key": "n", "label": "n", "format": "int"},
                    {"key": "m", "label": "Mean", "format": "num"}, {"key": "p", "label": "P value", "format": "p"},
                    {"key": "s", "label": "Summary", "format": "stars"}, {"key": "f", "label": "Fraction", "format": "pct"}],
                 "rows": [{"g": "A|B", "n": 12, "m": 3.14159, "p": 0.00001, "s": 0.00001, "f": 0.256},
                          {"g": "C", "n": 1500, "m": 12345.678, "p": 0.0312, "s": 0.0312, "f": 0.031},
                          {"g": "D", "n": None, "m": 0.000012345, "p": 0.99999, "s": 0.99999, "f": None}],
                 "footnotes": ["A footnote."]}], "warnings": ["Careful."]}}]


# =================================================================== format
def test_number_display_mirrors_the_app():
    f = exports.fmt_num
    assert [f(0), f(12), f(1234567), f(1234.56), f(123.456), f(12.3456), f(1.23456), f(0.012344), f(0.5)] == \
        ["0", "12", "1,234,567", "1,234.6", "123.5", "12.35", "1.235", "0.01234", "0.5"]
    assert f(12345678.9) == "1.235e07" and f(0.000012345) == "1.234e-05" and f(None) == "" and f("x") == "x"
    assert f(True) == "Yes" and f(float("nan")) == ""
    c = exports.fmt_cell
    assert c(0.00001, "p") == "<0.0001" and c(0.99999, "p") == ">0.9999" and c(0.0312, "p") == "0.0312"
    assert c(0.0312, "stars") == "*" and c(0.2, "stars") == "ns" and c(0.00001, "stars") == "****"
    assert c(1500.4, "int") == "1,500" and c(0.256, "pct") == "25.6%" and c(0.031, "pct") == "3.10%"
    assert c(3.0, "text") == "3" and c("abc", "num") == "abc" and c(None, "pct") == ""
    assert exports.safe_name('a/b\\c:d*?"<>|.x') == "a_b_c_d_.x" and exports.safe_name("  ") == "export"
    assert exports.safe_name("../../etc/passwd") == "etc_passwd"


# ===================================================================== data
def test_data_xlsx():
    from openpyxl import load_workbook
    r = post("data", {"tables": [{"name": "Raw: data/1", "columns": MIXED["columns"]},
                                 {"name": "raw: data/1", "columns": WIDE["columns"]},
                                 {"name": "x" * 40, "columns": WIDE["columns"]}], "format": "xlsx", "name": "My study"})
    assert r.headers["content-type"] == XLSX and filename(r) == "My study.xlsx"
    wb = load_workbook(io.BytesIO(r.content))
    assert len(wb.sheetnames) == 3 and len({s.lower() for s in wb.sheetnames}) == 3
    assert all(len(s) <= 31 and not re.search(r"[\[\]:*?/\\]", s) for s in wb.sheetnames)
    ws = wb.worksheets[0]
    assert [c.value for c in ws[1]] == ["Subject ID", "Dose (mg)", "Sex", "Größe µ"]
    assert all(c.font.bold for c in ws[1]) and ws.freeze_panes == "A2"
    assert ws["B2"].value == 1 and ws["B2"].data_type == "n" and ws["B3"].value == 2.5 and ws["B4"].value is None
    assert ws["B5"].value == pytest.approx(1e-6)
    assert ws["A2"].value == "s1" and ws["A2"].data_type == "s" and ws["C3"].value == "M" and ws["C4"].value is None
    assert len(ws.tables) == 1 and next(iter(ws.tables.values())).ref == "A1:D5"
    assert ws.column_dimensions["A"].width >= 8


def test_data_csv_tsv_and_zip():
    r = post("data", {"tables": [{"name": "T", "columns": MIXED["columns"]}], "format": "csv"})
    assert r.content[:3] == b"\xef\xbb\xbf" and filename(r) == "T.csv" and r.headers["content-type"].startswith("text/csv")
    df = pd.read_csv(io.BytesIO(r.content), encoding="utf-8-sig")
    assert list(df.columns) == ["Subject ID", "Dose (mg)", "Sex", "Größe µ"]
    assert df["Dose (mg)"].tolist()[:2] == [1, 2.5] and pd.isna(df["Dose (mg)"][2]) and df["Sex"][1] == "M"
    assert b"\r\ns1,1,F,1.5\r\n" in r.content                     # whole numbers without ".0"
    r = post("data", {"tables": [{"name": "T", "columns": MIXED["columns"]}], "format": "tsv"})
    assert r.content[:3] != b"\xef\xbb\xbf" and b"Subject ID\tDose (mg)" in r.content
    r = post("data", {"tables": [{"name": "A/B", "columns": WIDE["columns"]}, {"name": "A/B", "columns": MIXED["columns"]}],
                      "format": "csv"})
    assert r.headers["content-type"] == "application/zip" and filename(r) == "Data.zip"
    z = zipfile.ZipFile(io.BytesIO(r.content))
    assert sorted(z.namelist()) == ["A_B (2).csv", "A_B.csv"]
    assert pd.read_csv(io.BytesIO(z.read("A_B.csv")), encoding="utf-8-sig")["Drug A"].tolist()[:2] == [3, 4]


def read_pzfx(content: bytes) -> list[dict]:
    """A small reader for the Prism XML structure (what R's ``pzfx::read_pzfx`` does)."""
    root = ET.fromstring(content)
    ns = {"p": "http://graphpad.com/prism/Prism.htm"}
    assert root.tag == "{http://graphpad.com/prism/Prism.htm}GraphPadPrismFile" and root.get("PrismXMLVersion") == "5.00"
    refs = [r.get("ID") for r in root.find("p:TableSequence", ns)]
    tables = []
    for t in root.findall("p:Table", ns):
        cols = {}
        for y in t.findall("p:YColumn", ns):
            subs = y.findall("p:Subcolumn", ns)
            assert len(subs) == int(y.get("Subcolumns")) == 1
            cols[y.find("p:Title", ns).text] = [None if d.text is None else float(d.text) for d in subs[0]]
        rows = t.find("p:RowTitlesColumn", ns)
        tables.append({"id": t.get("ID"), "type": t.get("TableType"), "x": t.get("XFormat"),
                       "title": t.find("p:Title", ns).text, "columns": cols,
                       "rows": None if rows is None else [d.text for d in rows.find("p:Subcolumn", ns)]})
    assert refs == [t["id"] for t in tables]
    return tables


def test_data_pzfx():
    r = post("data", {"tables": [{"name": "Wide & <odd>", "columns": WIDE["columns"]},
                                 {"name": "Mixed", "columns": MIXED["columns"]}], "format": "pzfx"})
    assert filename(r).endswith(".pzfx") and r.content.startswith(b"<?xml")
    t1, t2 = read_pzfx(r.content)
    assert t1 == {"id": "Table0", "type": "OneWay", "x": "none", "title": "Wide & <odd>", "rows": None,
                  "columns": {"Control": [1, 2, 3, 4, 5.5], "Drug A": [3, 4, 5, 6.5, None]}}
    assert t2["rows"] == ["s1", "s2", "s3", "s4"] and list(t2["columns"]) == ["Dose (mg)", "Größe µ"]
    assert t2["columns"]["Dose (mg)"] == [1, 2.5, None, 1e-6]
    root = ET.fromstring(r.content)
    ns = "{http://graphpad.com/prism/Prism.htm}"
    assert root.find(f"{ns}Created/{ns}OriginalVersion").get("CreatedByProgram") == "GraphPad Prism"
    assert root.find(f"{ns}TableSequence")[0].get("Selected") == "1" and root.find(f"{ns}Info") is not None
    text_only = {"columns": [{"name": "g", "type": "nominal", "values": ["a", "b"]}]}
    assert "numeric" in post("data", {"tables": [{"name": "T", "columns": text_only["columns"]}], "format": "pzfx"},
                             400).json()["message"]


def test_data_sav_dta_roundtrip(tmp_path):
    import pyreadstat
    r = post("data", {"tables": [{"name": "T", "columns": MIXED["columns"]}], "format": "sav"})
    p = tmp_path / "t.sav"
    p.write_bytes(r.content)
    df, meta = pyreadstat.read_sav(str(p))
    assert list(df.columns) == ["Subject_ID", "Dose_mg", "Sex", "Gr_e"]
    assert meta.column_labels == ["Subject ID", "Dose (mg)", "Sex", "Größe µ"]
    assert df["Dose_mg"].tolist()[:2] == [1, 2.5] and pd.isna(df["Dose_mg"][2]) and df["Sex"].tolist()[:2] == ["F", "M"]
    assert df["Subject_ID"].tolist() == ["s1", "s2", "s3", "s4"]
    r = post("data", {"tables": [{"name": "T", "columns": MIXED["columns"]}], "format": "dta"})
    assert filename(r) == "T.dta"
    with pd.io.stata.StataReader(io.BytesIO(r.content)) as reader:
        df = reader.read()
        labels = reader.variable_labels()
    assert list(df.columns) == ["Subject_ID", "Dose_mg", "Sex", "Gr_e"] and labels["Dose_mg"] == "Dose (mg)"
    assert df["Gr_e"].tolist() == [1.5, 2, 3, 4] and pd.isna(df["Dose_mg"][2]) and df["Sex"].tolist() == ["F", "M", "", "F"]
    names = exports.variable_names(["1st", "if", "a b", "A_B", "", "x" * 50, "str12"], 32, exports._STATA_RESERVED)
    assert names == ["v1st", "if_", "a_b", "A_B_2", "var5", "x" * 32, "str12_"]


@pytest.mark.skipif(not rscript_path(), reason="R is not installed")
def test_data_rds(tmp_path):
    r = post("data", {"tables": [{"name": "T", "columns": MIXED["columns"]}], "format": "rds"})
    p = tmp_path / "t.rds"
    p.write_bytes(r.content)
    # A script file (on Windows "Rscript -e" hands the code to cmd.exe, which reads | as a pipe), and text printed
    # as UTF-8 whatever the locale R runs in.
    script = tmp_path / "read.R"
    script.write_text(
        'd <- readRDS(commandArgs(TRUE)[1])\n'
        'say <- function(...) writeLines(enc2utf8(paste(...)), useBytes = TRUE)\n'
        'say(paste(names(d), collapse="|")); say(class(d$Sex), paste(levels(d$Sex), collapse=" "), '
        'paste(as.character(d$Sex), collapse=" "))\n'
        'say(paste(d[[2]], collapse=" "), class(d[[2]]), nrow(d)); say(class(d[[1]]))\n', encoding="utf-8")
    proc = subprocess.run([rscript_path(), "--vanilla", str(script), str(p)], capture_output=True, text=True,
                          encoding="utf-8", timeout=120)
    assert proc.returncode == 0, proc.stderr
    out = proc.stdout.splitlines()
    assert out[0].strip() == "Subject ID|Dose (mg)|Sex|Größe µ"
    assert out[1].split() == ["factor", "M", "F", "F", "M", "NA", "F"]           # level order kept: M before F
    assert out[2].split() == ["1", "2.5", "NA", "1e-06", "numeric", "4"] and out[3].strip() == "factor"


@pytest.mark.skipif(not rscript_path(), reason="R is not installed")
def test_data_rds_keeps_characters_outside_the_computers_own_encoding(tmp_path):
    """Greek and Chinese names and values arrive unchanged (on Windows, R's own encoding may be cp1252)."""
    name = "Größe ρ ≥ 中"
    table = {"name": "T", "columns": [{"name": name, "type": "continuous", "values": [1, 2]},
                                      {"name": "g", "type": "nominal", "values": ["β cells", "µ"]}]}
    r = post("data", {"tables": [table], "format": "rds"})
    p = tmp_path / "t.rds"
    p.write_bytes(r.content)
    script = tmp_path / "read.R"
    script.write_text('d <- readRDS(commandArgs(TRUE)[1])\n'
                      'for (x in c(names(d), as.character(d$g))) cat(utf8ToInt(enc2utf8(x)), "\\n")\n', encoding="utf-8")
    proc = subprocess.run([rscript_path(), "--vanilla", str(script), str(p)], capture_output=True, text=True,
                          encoding="utf-8", timeout=120)
    assert proc.returncode == 0, proc.stderr
    got = ["".join(chr(int(n)) for n in line.split()) for line in proc.stdout.splitlines()]
    assert got == [name, "g", "β cells", "µ"]


def test_data_rds_without_r(monkeypatch):
    monkeypatch.setenv("AUI_RSCRIPT", "")
    monkeypatch.setenv("AUI_NO_SYSTEM_R", "1")      # R is also looked for in its standard install locations
    monkeypatch.setattr("shutil.which", lambda *_a, **_k: None)
    from analysis_ui.core import rbridge
    rbridge._located.cache_clear()                  # where R is was remembered by earlier tests
    try:
        assert "R is not installed" in post("data", {"tables": [{"name": "T", "columns": WIDE["columns"]}], "format": "rds"},
                                            400).json()["message"]
    finally:
        rbridge._located.cache_clear()


def test_data_parquet_and_json():
    body = {"tables": [{"name": "T", "columns": MIXED["columns"]}], "format": "parquet"}
    try:
        import pyarrow  # noqa: F401
    except ImportError:
        assert "pyarrow" in post("data", body, 400).json()["message"]
    else:
        df = pd.read_parquet(io.BytesIO(post("data", body).content))
        assert list(df.columns) == ["Subject ID", "Dose (mg)", "Sex", "Größe µ"] and list(df["Sex"].cat.categories) == ["M", "F"]
    r = post("data", {"tables": [{"name": "T", "columns": MIXED["columns"]}], "format": "json"})
    one = json.loads(r.content)
    assert one["name"] == "T" and one["columns"][2] == {"name": "Sex", "type": "nominal", "values": ["F", "M", None, "F"],
                                                         "levels": ["M", "F"]}
    assert one["columns"][1]["values"] == [1, 2.5, None, 1e-6]
    two = json.loads(post("data", {"tables": [{"name": "A", "columns": WIDE["columns"]},
                                             {"name": "B", "columns": WIDE["columns"]}], "format": "json"}).content)
    assert [t["name"] for t in two["tables"]] == ["A", "B"]


def test_data_errors():
    one = [{"name": "T", "columns": WIDE["columns"]}]
    assert "Unsupported data format" in post("data", {"tables": one, "format": "xls"}, 400).json()["message"]
    assert "no data table" in post("data", {"tables": [], "format": "xlsx"}, 400).json()["message"]
    assert "no columns" in post("data", {"tables": [{"name": "T", "columns": []}], "format": "csv"}, 400).json()["message"]
    for fmt in ("sav", "dta", "rds", "parquet"):
        assert "exactly one table" in post("data", {"tables": one * 2, "format": fmt}, 400).json()["message"]
    dup = [{"name": "T", "columns": [WIDE["columns"][0], WIDE["columns"][0]]}]
    assert "Duplicate column" in post("data", {"tables": dup, "format": "xlsx"}, 400).json()["message"]
    assert client.post("/api/export/data", json={"tables": "nope"}).status_code == 422


# ================================================================== results
def test_results_docx(items):
    from docx import Document
    from docx.oxml.ns import qn
    r = post("results", {"title": "Study 1 results", "items": items, "format": "docx"})
    assert r.headers["content-type"] == exports.MIME["docx"] and filename(r) == "Study 1 results.docx"
    doc = Document(io.BytesIO(r.content))
    texts = [p.text for p in doc.paragraphs]
    assert texts[0] == "Study 1 results" and "Unpaired t test" in texts and "Control vs Drug A" in texts
    assert "Numbers" in texts and "A footnote." in texts and "Careful." in texts and "Section" in texts
    summary = next(p for p in doc.paragraphs if p.text == "All good.")
    assert summary._p.pPr.find(qn("w:shd")).get(qn("w:fill")) == "EEF2FF" and summary.paragraph_format.left_indent > 0
    assert doc.sections[0].left_margin == pytest.approx(720000, abs=1000)          # 2 cm
    assert doc.styles["Normal"].font.size.pt == 10.5 and doc.styles["Normal"].font.name == "Calibri"
    n_tables = sum(1 for it in items for e in it["results"]["elements"] if e["type"] == "table")
    assert len(doc.tables) == n_tables
    table = doc.tables[-1]
    cells = [[c.text for c in row.cells] for row in table.rows]
    assert cells == [["Group", "n", "Mean", "P value", "Summary", "Fraction"],
                     ["A|B", "12", "3.142", "<0.0001", "****", "25.6%"],
                     ["C", "1,500", "12,345.7", "0.0312", "*", "3.10%"],
                     ["D", "", "1.234e-05", ">0.9999", "ns", ""]]
    head = table.rows[0]
    assert head._tr.trPr.find(qn("w:tblHeader")) is not None and all(c.paragraphs[0].runs[0].bold for c in head.cells)
    assert head.cells[0]._tc.tcPr.find(qn("w:tcBorders")).find(qn("w:top")) is not None
    assert table.rows[-1].cells[0]._tc.tcPr.find(qn("w:tcBorders")).find(qn("w:bottom")) is not None
    assert table.rows[1].cells[2].paragraphs[0].alignment == 2 and table.rows[1].cells[0].paragraphs[0].alignment == 0
    has_plot = any(e["type"] == "plot" for e in items[0]["results"]["elements"])
    assert has_plot and len(doc.inline_shapes) == 1 and doc.inline_shapes[0].width > 0


def test_results_docx_bad_plot_is_skipped():
    from docx import Document
    bad = [{"name": "A", "results": {"elements": [{"type": "plot", "title": "Broken", "svg": "<not svg"}]}}]
    doc = Document(io.BytesIO(post("results", {"title": "T", "items": bad, "format": "docx"}).content))
    assert len(doc.inline_shapes) == 0 and any("could not be converted" in p.text for p in doc.paragraphs)


def test_results_xlsx(items):
    from openpyxl import load_workbook
    r = post("results", {"title": "Study 1", "items": items, "format": "xlsx", "name": "res"})
    assert r.headers["content-type"] == XLSX and filename(r) == "res.xlsx"
    wb = load_workbook(io.BytesIO(r.content))
    assert wb.sheetnames[0] == "Index" and len(wb.sheetnames) == 3 and wb.sheetnames[1] == "Unpaired t test"
    idx = wb["Index"]
    assert idx["A1"].value == "Study 1" and idx["A4"].value == "Unpaired t test" and idx["B5"].value == wb.sheetnames[2]
    assert idx["B4"].hyperlink.location == "'Unpaired t test'!A1" and idx["C4"].value == "Control vs Drug A"
    ws = wb[wb.sheetnames[2]]
    rows = list(ws.iter_rows())
    head = next(i for i, row in enumerate(rows) if row[0].value == "Group")
    assert rows[head - 1][0].value == "Numbers" and rows[head - 1][0].font.bold and all(c.font.bold for c in rows[head][:6])
    r1, r2, r3 = rows[head + 1], rows[head + 2], rows[head + 3]
    assert [c.value for c in r1[:6]] == ["A|B", 12, 3.14159, 0.00001, "****", 0.256]
    assert [c.data_type for c in r1[:6]] == ["s", "n", "n", "n", "s", "n"]
    assert r1[3].number_format == exports.XL_P and '"<0.0001"' in exports.XL_P and r1[2].number_format == "0.000"
    assert r1[1].number_format == "#,##0" and r1[5].number_format == "0.0%" and r2[5].number_format == "0.00%"
    assert r2[2].number_format == "#,##0.0" and r3[2].number_format == "0.000E+00" and r3[1].value is None
    assert rows[head + 4][0].value == "A footnote."
    values = [c.value for row in rows for c in row if isinstance(c.value, str)]
    assert "All good." in values and "Careful." in values and "Section" in values
    assert any(str(m).startswith("A") for m in ws.merged_cells.ranges)
    t = wb["Unpaired t test"]
    assert len(t._images) == 1                                  # the estimation plot, as a PNG below the tables
    pcol = [c for row in t.iter_rows() for c in row if c.number_format == exports.XL_P]
    assert pcol and all(isinstance(c.value, float) for c in pcol)


def test_results_md_html(items):
    r = post("results", {"title": "Study <1>", "items": items, "format": "md"})
    md = r.content.decode()
    assert filename(r) == "Study _1.md" and md.startswith("# Study <1>\n") and "## Unpaired t test" in md
    assert "| Group | n | Mean | P value | Summary | Fraction |" in md and "| :--- | ---: | ---: | ---: | :---: | ---: |" in md
    assert "| A\\|B | 12 | 3.142 | <0.0001 | **** | 25.6% |" in md and "> **Conclusion.** All good." in md
    assert "<sub>A footnote.</sub>" in md and "> **Warning.** Careful." in md and "### Section" in md
    r = post("results", {"title": "Study <1>", "items": items, "format": "html"})
    html = r.content.decode()
    assert html.startswith("<!doctype html>") and "<title>Study &lt;1&gt;</title>" in html and "<svg" in html
    assert '<td class="num">&lt;0.0001</td>' in html and '<div class="summary">All good.</div>' in html
    assert "<caption>Numbers</caption>" in html and '<p class="fn">A footnote.</p>' in html
    assert "border-top:2px solid #111" in html and '<div class="warning">Careful.</div>' in html


@pytest.mark.skipif(not r_info()["available"], reason="R is not available")
def test_results_from_r_analysis():
    from docx import Document
    data = {"columns": WIDE["columns"] + [{"name": "Drug B", "type": "continuous", "values": [6, 7, 8, 9.5, 7]}]}
    out = registry.run_analysis("anova_oneway", data, {"layout": "wide", "columns": ["Control", "Drug A", "Drug B"]})
    if out["status"] != "ok":
        pytest.skip(f"anova_oneway did not run: {out.get('message')}")
    its = [{"name": "One-way ANOVA", "results": out["results"]}]
    doc = Document(io.BytesIO(post("results", {"title": "T", "items": its, "format": "docx"}).content))
    assert len(doc.tables) == sum(1 for e in out["results"]["elements"] if e["type"] == "table") >= 1
    assert post("results", {"title": "T", "items": its, "format": "xlsx"}).content[:2] == b"PK"


def test_results_errors(items, monkeypatch):
    assert "Unsupported results format" in post("results", {"title": "T", "items": items, "format": "pdf"}, 400).json()["message"]
    assert "no results" in post("results", {"title": "T", "items": [], "format": "docx"}, 400).json()["message"]
    monkeypatch.setitem(sys.modules, "docx", None)              # python-docx "not installed"
    msg = post("results", {"title": "T", "items": items, "format": "docx"}, 400).json()["message"]
    assert "python-docx" in msg and "analysis-ui[office]" in msg


# =================================================================== graphs
def chart_xml(chart) -> str:
    from lxml import etree
    return etree.tostring(chart._chartSpace).decode()


def test_graph_pptx_bar_with_native_chart_and_error_bars():
    from pptx import Presentation
    from pptx.enum.shapes import MSO_SHAPE_TYPE
    r = post("graph", {"graph": BAR, "data": WIDE, "format": "pptx", "dpi": 120})
    assert r.headers["content-type"] == exports.MIME["pptx"] and filename(r) == "My bars.pptx"
    prs = Presentation(io.BytesIO(r.content))
    assert len(prs.slides) == 2 and prs.slide_width / prs.slide_height == pytest.approx(16 / 9, abs=0.01)
    s1, s2 = prs.slides
    pics = [s for s in s1.shapes if s.shape_type == MSO_SHAPE_TYPE.PICTURE]
    assert len(pics) == 1 and s1.shapes.title.text_frame.text == "My bars"
    pic = pics[0]
    assert pic.left >= 0 and pic.top >= s1.shapes.title.top + s1.shapes.title.height - 20000
    assert pic.left + pic.width <= prs.slide_width and pic.top + pic.height <= prs.slide_height
    assert abs((pic.left + pic.width / 2) - prs.slide_width / 2) < 20000            # centred
    assert pic.image.size[0] >= 5 * 120                                              # at least the requested dpi
    notes = s1.notes_slide.notes_text_frame.text
    assert "Bar graph" in notes and "Control, Drug A" in notes and "error bars show the SD" in notes
    assert "Control = 5" in notes and "Drug A = 4" in notes and "matplotlib" in notes
    charts = [s for s in s2.shapes if s.has_chart]
    assert len(charts) == 1
    chart = charts[0].chart
    plot = chart.plots[0]
    assert list(plot.categories) == ["Control", "Drug A"] and len(plot.series) == 1
    assert list(plot.series[0].values) == pytest.approx([3.1, 4.625])
    assert chart.has_title and chart.chart_title.text_frame.text == "My bars" and not chart.has_legend
    assert chart.value_axis.axis_title.text_frame.text == "Value"
    fills = [plot.series[0].points[i].format.fill.fore_color.rgb for i in range(2)]
    _, meta = render_graph(BAR, WIDE)
    assert [str(f) for f in fills] == [g["color"].lstrip("#").upper() for g in meta["groups"]]
    xml = chart_xml(chart)
    assert xml.count("<c:errBars>") == 1 and '<c:errValType val="cust"/>' in xml
    assert xml.index("<c:errBars>") < xml.index("<c:cat>") and xml.index("<c:plus>") < xml.index("<c:minus>")
    sd = pd.Series([1, 2, 3, 4, 5.5]).std()
    plus = re.search(r"<c:plus><c:numLit>.*?<c:ptCount val=\"2\"/><c:pt idx=\"0\"><c:v>([^<]+)</c:v>", xml)
    assert float(plus.group(1)) == pytest.approx(sd)
    assert "Edit Data" in s2.notes_slide.notes_text_frame.text and "SD" in s2.notes_slide.notes_text_frame.text
    # the plotted numbers are in the chart's embedded workbook ("Edit Data" in PowerPoint)
    from openpyxl import load_workbook
    wb = load_workbook(io.BytesIO(chart.part.chart_workbook.xlsx_part.blob))
    assert [c.value for c in wb.active["A"]][1:] == ["Control", "Drug A"] and wb.active["B3"].value == pytest.approx(4.625)


def test_graph_pptx_options_and_other_types():
    from pptx import Presentation
    from pptx.enum.chart import XL_CHART_TYPE
    r = post("graph", {"graph": BAR, "data": WIDE, "format": "pptx", "dpi": 80, "options": {"slide": "4:3", "native_chart": False}})
    prs = Presentation(io.BytesIO(r.content))
    assert len(prs.slides) == 1 and prs.slide_width / prs.slide_height == pytest.approx(4 / 3, abs=0.01)
    # grouped bars: categories x series, error bars on both series
    prs = Presentation(io.BytesIO(post("graph", {"graph": GROUPED, "data": LONG, "format": "pptx", "dpi": 80}).content))
    chart = next(s for s in prs.slides[1].shapes if s.has_chart).chart
    assert list(chart.plots[0].categories) == ["a", "b"] and [s.name for s in chart.plots[0].series] == ["m", "f"]
    assert list(chart.plots[0].series[0].values) == pytest.approx([2, 5]) and chart.has_legend
    assert chart_xml(chart).count("<c:errBars>") == 2 and chart.category_axis.axis_title.text_frame.text == "x"
    assert prs.slides[0].shapes.title.text_frame.text == ""                       # no graph title: placeholder left empty
    # XY with replicate means, error bars and a fitted line -> scatter chart
    xy = {"type": "xy", "engine": "matplotlib", "options": {"x": "Dose", "y": ["Resp"], "xy_mode": "summary", "fit": "linear",
                                                             "connect": "line", "x_scale": "log10"}}
    prs = Presentation(io.BytesIO(post("graph", {"graph": xy, "data": XY, "format": "pptx", "dpi": 80}).content))
    chart = next(s for s in prs.slides[1].shapes if s.has_chart).chart
    assert chart.chart_type in (XL_CHART_TYPE.XY_SCATTER_LINES, XL_CHART_TYPE.XY_SCATTER_LINES_NO_MARKERS)
    names = [s.name for s in chart.plots[0].series]
    assert sorted(names) == ["Resp", "Resp (fit)"] and names[0] == "Resp (fit)"       # longest series first
    means = chart.plots[0].series[1]
    assert list(means.values) == pytest.approx([1.0, 2.0, 3.0, 4.1]) and list(means.iter_values()) is not None
    xml = chart_xml(chart)
    assert xml.count("<c:errBars>") == 1 and '<c:errDir val="y"/>' in xml and '<c:logBase val="10"/>' in xml
    assert xml.index("<c:errBars>") < xml.index("<c:xVal>", xml.index("<c:errBars>")) and '<c:smooth val="1"/>' in xml
    # pie -> native pie; box plot -> picture only, with the reason in the notes
    pie = {"type": "donut", "engine": "matplotlib", "options": {"pie_data": "counts", "category": "x"}}
    prs = Presentation(io.BytesIO(post("graph", {"graph": pie, "data": LONG, "format": "pptx", "dpi": 80}).content))
    chart = next(s for s in prs.slides[1].shapes if s.has_chart).chart
    assert chart.chart_type == XL_CHART_TYPE.DOUGHNUT and list(chart.plots[0].series[0].values) == [6, 6]
    box = {"type": "box", "engine": "matplotlib", "options": {"layout": "wide", "columns": ["Control", "Drug A"]}}
    prs = Presentation(io.BytesIO(post("graph", {"graph": box, "data": WIDE, "format": "pptx", "dpi": 80}).content))
    assert len(prs.slides) == 1 and "No editable chart slide" in prs.slides[0].notes_slide.notes_text_frame.text
    facet = dict(GROUPED, options=dict(GROUPED["options"], facet="g"))
    prs = Presentation(io.BytesIO(post("graph", {"graph": facet, "data": LONG, "format": "pptx", "dpi": 80}).content))
    assert len(prs.slides) == 1 and "panels" in prs.slides[0].notes_slide.notes_text_frame.text


@pytest.mark.parametrize("gid,data,options,kind,n_series", [
    ("count_bar", LONG, {"x": "x", "group": "g", "position": "stack"}, "bar", 2),
    ("interaction_line", LONG, {"layout": "long", "dep": "y", "x": "x", "group": "g"}, "line", 2),
    ("waterfall", LONG, {"value": "y", "group": "g"}, "bar", 2),
    ("pie", LONG, {"pie_data": "counts", "category": "x"}, "pie", 1),
])
def test_native_chart_models(gid, data, options, kind, n_series):
    from pptx import Presentation
    spec = {"type": gid, "engine": "matplotlib", "options": options}
    prs = Presentation(io.BytesIO(exports.export_graph(spec, data, "pptx", 72).content))
    chart = next(s for s in prs.slides[1].shapes if s.has_chart).chart
    assert len(chart.plots[0].series) == n_series
    from openpyxl import load_workbook
    wb = load_workbook(io.BytesIO(exports.export_graph(spec, data, "xlsx", 72).content))
    assert len(wb["Chart"]._charts) == 1 and len(wb["Chart"]._charts[0].series) == n_series
    assert {"bar": "barChart", "line": "lineChart", "pie": "pieChart"}[kind] == wb["Chart"]._charts[0].tagname


def test_graph_xlsx_native_chart():
    from openpyxl import load_workbook
    r = post("graph", {"graph": GROUPED, "data": LONG, "format": "xlsx", "name": "grp"})
    assert r.headers["content-type"] == XLSX and filename(r) == "grp.xlsx"
    wb = load_workbook(io.BytesIO(r.content))
    assert wb.sheetnames == ["Chart", "Chart data", "Data", "Summary", "About"]
    data = wb["Data"]
    assert [c.value for c in data[1]] == ["value", "x", "group"] and data.max_row == 13 and data["A2"].data_type == "n"
    summary = wb["Summary"]
    assert [c.value for c in summary[1]] == ["x", "group", "n", "center", "lower", "upper"] and summary.max_row == 5
    assert summary["C2"].value == 3 and isinstance(summary["D2"].value, (int, float)) and len(summary.tables) == 1
    cd = wb["Chart data"]
    assert [c.value for c in cd[1]] == ["x", "m", "m: +SEM", "m: −SEM", "f", "f: +SEM", "f: −SEM"]
    assert [c.value for c in cd["A"]][1:] == ["a", "b"] and cd["B2"].value == 2 and cd["C2"].value == pytest.approx(0.57735, abs=1e-4)
    charts = wb["Chart"]._charts
    assert len(charts) == 1
    chart = charts[0]
    assert chart.tagname == "barChart" and len(chart.series) == 2
    assert chart.series[0].val.numRef.f == "'Chart data'!$B$2:$B$3" and chart.series[0].cat is not None
    assert chart.series[0].tx.strRef.f.replace("$", "") == "'Chart data'!B1"
    for ser, cols in zip(chart.series, (("C", "D"), ("F", "G"))):
        assert ser.errBars is not None and ser.errBars.errValType == "cust" and ser.errBars.errBarType == "both"
        assert ser.errBars.plus.numRef.f == f"'Chart data'!${cols[0]}$2:${cols[0]}$3"
        assert ser.errBars.minus.numRef.f == f"'Chart data'!${cols[1]}$2:${cols[1]}$3"
    _, meta = render_graph(GROUPED, LONG)
    assert [str(s.graphicalProperties.solidFill.srgbClr).upper() for s in chart.series] == \
        [g["color"].lstrip("#").upper() for g in meta["groups"]]
    assert chart.x_axis.title is not None and chart.y_axis.title is not None
    # the chart XML is schema-ordered: plus before minus (openpyxl itself writes them the other way round)
    xml = zipfile.ZipFile(io.BytesIO(r.content)).read("xl/charts/chart1.xml").decode()
    assert xml.count("<errBars>") == 2 and xml.index("<plus>") < xml.index("<minus>")
    assert any("Grouped bar graph" in str(c.value) for c in wb["About"]["A"])


def test_graph_xlsx_scatter_and_picture_fallback():
    from openpyxl import load_workbook
    xy = {"type": "xy", "engine": "matplotlib", "options": {"x": "Dose", "y": ["Resp"], "fit": "linear"}}
    wb = load_workbook(io.BytesIO(post("graph", {"graph": xy, "data": XY, "format": "xlsx"}).content))
    assert "Fit curve" in wb.sheetnames and wb["Data"].max_row == 9
    chart = wb["Chart"]._charts[0]
    assert chart.tagname == "scatterChart" and len(chart.series) == 2
    assert all(s.xVal is not None and s.yVal is not None for s in chart.series)
    box = {"type": "box", "engine": "matplotlib", "options": {"layout": "wide", "columns": ["Control", "Drug A"]}}
    wb = load_workbook(io.BytesIO(post("graph", {"graph": box, "data": WIDE, "format": "xlsx", "dpi": 100}).content))
    assert wb.sheetnames[:3] == ["Chart", "Data", "Summary"] and not wb["Chart"]._charts and len(wb["Chart"]._images) == 1
    assert "Picture of the graph" in wb["Chart"]["B2"].value


def test_graph_errors(monkeypatch):
    assert "Unsupported graph export format" in post("graph", {"graph": BAR, "data": WIDE, "format": "png"}, 400).json()["message"]
    bad = {"type": "column_bar", "engine": "matplotlib", "options": {"layout": "wide", "columns": []}}
    assert post("graph", {"graph": bad, "data": WIDE, "format": "pptx"}, 400).json()["message"]
    assert "Unknown graph type" in post("graph", {"graph": {"type": "nope"}, "data": WIDE, "format": "xlsx"}, 400).json()["message"]
    monkeypatch.setitem(sys.modules, "pptx", None)
    msg = post("graph", {"graph": BAR, "data": WIDE, "format": "pptx"}, 400).json()["message"]
    assert "python-pptx" in msg and "analysis-ui[office]" in msg
    assert "python-pptx" in post("layout", {"layout": {"panels": [{"graph": BAR, "data": WIDE}]}, "format": "pptx"}, 400).json()["message"]


def test_eps_image_export():
    img, _ = render_graph(BAR, WIDE, fmt="eps")
    assert img.startswith(b"%!PS-Adobe") and b"EPSF" in img[:40]


# ================================================================== layouts
LAYOUT = {"panels": [{"graph": BAR, "data": WIDE}, {"graph": GROUPED, "data": LONG}, {"graph": BAR, "data": WIDE}],
          "cols": 2, "width": 7.0, "panel_height": 2.5, "title": "Figure 1", "labels": "A"}


def test_layout_pptx_panels_are_separate_objects():
    from pptx import Presentation
    from pptx.enum.shapes import MSO_SHAPE_TYPE
    r = post("layout", {"layout": LAYOUT, "format": "pptx", "dpi": 100})
    assert filename(r) == "Figure 1.pptx"
    prs = Presentation(io.BytesIO(r.content))
    _, width, height, rects, _, _ = layouts._geometry(LAYOUT)
    assert len(prs.slides) == 1 and prs.slide_width == round(width * 914400) and prs.slide_height == round(height * 914400)
    shapes = list(prs.slides[0].shapes)
    pics = [s for s in shapes if s.shape_type == MSO_SHAPE_TYPE.PICTURE]
    boxes = [s for s in shapes if s.shape_type == MSO_SHAPE_TYPE.TEXT_BOX]
    assert [p.name for p in pics] == ["Panel A", "Panel B", "Panel C"]
    for pic, (x, y, w, h) in zip(pics, rects):
        assert (pic.left, pic.top, pic.width, pic.height) == pytest.approx(tuple(v * 914400 for v in (x, y, w, h)), abs=2)
    assert sorted(b.text_frame.text for b in boxes) == ["A", "B", "C", "Figure 1"]
    label = next(b for b in boxes if b.text_frame.text == "B")
    assert label.left == pytest.approx((rects[1][0] + 3 / 72) * 914400, abs=2)
    assert label.text_frame.paragraphs[0].runs[0].font.bold and label.text_frame.paragraphs[0].runs[0].font.size.pt == 14
    assert "Panel B: Grouped bar graph" in prs.slides[0].notes_slide.notes_text_frame.text
    # fitted onto a 16:9 slide with margins
    prs = Presentation(io.BytesIO(post("layout", {"layout": LAYOUT, "format": "pptx", "dpi": 72, "options": {"slide": "16:9"}}).content))
    assert prs.slide_width / prs.slide_height == pytest.approx(16 / 9, abs=0.01)
    for s in prs.slides[0].shapes:
        assert s.left >= 0 and s.top >= 0 and s.left + s.width <= prs.slide_width and s.top + s.height <= prs.slide_height
    assert "Unsupported figure export format" in post("layout", {"layout": LAYOUT, "format": "docx"}, 400).json()["message"]
    assert "at least one graph" in post("layout", {"layout": {"panels": []}, "format": "pptx"}, 400).json()["message"]


def test_layout_pdf_is_vector():
    from pypdf import PdfReader
    pdf = layouts.render_layout(LAYOUT, "pdf", dpi=100)
    reader = PdfReader(io.BytesIO(pdf))
    _, width, height, *_ = layouts._geometry(LAYOUT)
    assert len(reader.pages) == 1
    page = reader.pages[0]
    assert float(page.mediabox.width) == pytest.approx(width * 72, abs=0.5)
    assert float(page.mediabox.height) == pytest.approx(height * 72, abs=0.5)
    assert len(list(page.images)) == 0                                   # no raster page
    text = page.extract_text()
    assert "Figure 1" in text and re.search(r"\bA\b", text) and re.search(r"\bB\b", text) and re.search(r"\bC\b", text)
    assert len(pdf) < 400_000


def test_layout_pdf_falls_back_to_raster_without_pypdf(monkeypatch):
    monkeypatch.setitem(sys.modules, "pypdf", None)
    pdf = layouts.render_layout(LAYOUT, "pdf", dpi=60)
    assert pdf[:4] == b"%PDF"
    monkeypatch.undo()
    from pypdf import PdfReader
    assert len(list(PdfReader(io.BytesIO(pdf)).pages[0].images)) == 1     # the whole page as one image


# =================================================================== bundle
def test_bundle(items):
    from pptx import Presentation
    broken = {"type": "column_bar", "engine": "matplotlib", "options": {"layout": "wide", "columns": ["Missing column"]}}
    body = {"name": "Paper 1", "tables": [{"name": "Raw", "columns": WIDE["columns"]}, {"name": "Long", "columns": LONG["columns"]}],
            "results": items,
            "graphs": [{"name": "Bars", "graph": BAR, "data": WIDE}, {"name": "Bars", "graph": GROUPED, "data": LONG},
                       {"name": "Broken one", "graph": broken, "data": WIDE}],
            "layouts": [{"name": "Fig 1", "layout": LAYOUT}, {"name": "Empty fig", "layout": {"panels": []}}],
            "options": {"image_format": "pdf", "dpi": 100, "data_format": "xlsx", "include": {"pptx": True, "docx": True}}}
    r = post("bundle", body)
    assert r.headers["content-type"] == "application/zip" and filename(r) == "Paper 1.zip"
    z = zipfile.ZipFile(io.BytesIO(r.content))
    assert sorted(z.namelist()) == ["README.txt", "data/Data.xlsx", "figures/Fig 1.pdf", "graphs/Bars (2).pdf", "graphs/Bars.pdf",
                                    "results/Results.docx", "results/Results.xlsx", "slides/Graphs.pptx"]
    assert z.read("graphs/Bars.pdf")[:4] == b"%PDF" and z.read("figures/Fig 1.pdf")[:4] == b"%PDF"
    readme = z.read("README.txt").decode("utf-8-sig")
    assert "Paper 1" in readme and "matplotlib engine" in readme and "100 dpi" in readme and "Data.xlsx" in readme
    assert re.search(r"SKIPPED graphs/Broken one\.pdf.*Missing column", readme) and "SKIPPED figures/Empty fig.pdf" in readme
    prs = Presentation(io.BytesIO(z.read("slides/Graphs.pptx")))
    assert len(prs.slides) == 3                                           # two graphs + one figure
    assert len([s for s in prs.slides[2].shapes if s.shape_type == 13]) == 3
    # csv data, png images, no slides / Word
    body["options"] = {"image_format": "png", "dpi": 72, "data_format": "csv", "include": {"pptx": False, "docx": False}}
    z = zipfile.ZipFile(io.BytesIO(post("bundle", body).content))
    names = z.namelist()
    assert {"data/Raw.csv", "data/Long.csv", "graphs/Bars.png", "figures/Fig 1.png", "results/Results.xlsx"} <= set(names)
    assert "slides/Graphs.pptx" not in names and "results/Results.docx" not in names
    assert z.read("graphs/Bars.png")[:4] == b"\x89PNG"
    body["options"] = {"image_format": "eps", "dpi": 72, "include": {"pptx": False}}
    z = zipfile.ZipFile(io.BytesIO(post("bundle", dict(body, tables=[], results=[])).content))
    assert z.read("graphs/Bars.eps").startswith(b"%!PS") and "figures/Fig 1.pdf" in z.namelist()
    assert "PDF is used instead" in z.read("README.txt").decode("utf-8-sig")
    assert "nothing to export" in post("bundle", {"name": "x"}, 400).json()["message"]
    assert "Unsupported image format" in post("bundle", dict(body, options={"image_format": "bmp"}), 400).json()["message"]


def test_bundle_without_office_packages(items, monkeypatch):
    monkeypatch.setitem(sys.modules, "pptx", None)
    monkeypatch.setitem(sys.modules, "docx", None)
    z = zipfile.ZipFile(io.BytesIO(post("bundle", {"name": "x", "results": items, "graphs": [{"name": "Bars", "graph": BAR, "data": WIDE}],
                                                   "options": {"dpi": 72}}).content))
    assert sorted(z.namelist()) == ["README.txt", "graphs/Bars.png", "results/Results.xlsx"]
    readme = z.read("README.txt").decode("utf-8-sig")
    assert "SKIPPED slides/Graphs.pptx" in readme and "SKIPPED results/Results.docx" in readme and "analysis-ui[office]" in readme


def test_unicode_filename_header():
    r = post("data", {"tables": [{"name": "Größe µ", "columns": WIDE["columns"]}], "format": "csv"})
    cd = r.headers["content-disposition"]
    assert "filename*=UTF-8''Gr%C3%B6%C3%9Fe%20%C2%B5.csv" in cd and cd.encode("ascii")


def test_excluded_values_survive_data_export_marked():
    import io as _io
    from xml.etree import ElementTree as _ET
    import openpyxl
    from analysis_ui import exports
    tables = [{"name": "T", "columns": [
        {"name": "A", "type": "continuous", "values": [1, 2, None, None], "excluded": [[2, 99.5], [0, 7], [9, 1]]},
        {"name": "B", "type": "continuous", "values": [5, 6, 7, 8]}]}]
    ws = openpyxl.load_workbook(_io.BytesIO(exports.export_data(tables, "xlsx").content)).active
    assert ws["A4"].value == 99.5 and ws["A4"].font.strike and "Excluded" in ws["A4"].comment.text
    assert ws["A2"].value == 1 and not ws["A2"].font.strike          # an entry pointing at a filled cell is ignored
    assert ws["A5"].value is None                                     # a genuinely missing value stays empty
    root = _ET.fromstring(exports.export_data(tables, "pzfx").content)
    ds = [d for d in root.iter() if d.tag.endswith("}d") or d.tag == "d"]
    marked = [d for d in ds if d.get("Excluded") == "1"]
    assert len(marked) == 1 and float(marked[0].text) == 99.5
    csv = exports.export_data(tables, "csv").content.decode("utf-8-sig")
    assert "99.5" not in csv                                          # plain formats treat excluded as missing
    plain = [{"name": "T", "columns": [{"name": "A", "type": "continuous", "values": [1, 2, None]}]}]
    assert openpyxl.load_workbook(_io.BytesIO(exports.export_data(plain, "xlsx").content)).active["A4"].value is None
