"""Data export of tables with a kind (the app sends what each column is)."""
import xml.etree.ElementTree as ET

from analysis_ui import exports

NS = "{http://graphpad.com/prism/Prism.htm}"


def col(name, values, type="continuous", **extra):
    return {"name": name, "type": type, "values": values, **extra}


def pzfx(columns, table):
    out = exports.export_data([{"name": "T", "columns": columns, "table": table}], "pzfx")
    return ET.fromstring(out.content).find(f"{NS}Table")


def cells(column):
    return [[d.text for d in sub.findall(f"{NS}d")] for sub in column.findall(f"{NS}Subcolumn")]


def test_xy_replicates_become_subcolumns():
    columns = [col("Dose", [1, 2]), col("A – replicate 1", [3, 4]), col("A – replicate 2", [5, None], excluded=[[1, 9]]),
               col("B", [6, 7])]
    meta = {"kind": "xy", "entry": "replicates",
            "columns": [{"role": "x"}, {"role": "y", "set": "A"}, {"role": "y", "set": "A"}, {"role": "y", "set": "B"}]}
    t = pzfx(columns, meta)
    assert (t.get("TableType"), t.get("XFormat"), t.get("YFormat"), t.get("Replicates")) == ("XY", "numbers", "replicates", "2")
    assert cells(t.find(f"{NS}XColumn")) == [["1", "2"]]
    a, b = t.findall(f"{NS}YColumn")
    assert a.find(f"{NS}Title").text == "A" and cells(a) == [["3", "4"], ["5", "9"]]
    assert a.findall(f"{NS}Subcolumn")[1].findall(f"{NS}d")[1].get("Excluded") == "1"
    assert b.get("Subcolumns") == "2" and cells(b) == [["6", "7"], [None, None]]      # padded to the same number


def test_grouped_contingency_and_survival():
    grouped = pzfx([col("Time", ["0 h"], "nominal"), col("C – replicate 1", [1]), col("C – replicate 2", [2])],
                   {"kind": "grouped", "columns": [{"role": "title"}, {"role": "y", "set": "C"}, {"role": "y", "set": "C"}]})
    assert grouped.get("TableType") == "TwoWay" and cells(grouped.find(f"{NS}RowTitlesColumn")) == [["0 h"]]
    assert cells(grouped.find(f"{NS}YColumn")) == [["1"], ["2"]]
    counts = pzfx([col("Arm", ["a", "b"], "nominal"), col("Yes", [1, 2]), col("No", [3, 4])],
                  {"kind": "contingency", "columns": [{"role": "title"}, {}, {}]})
    assert counts.get("TableType") == "Contingency" and len(counts.findall(f"{NS}YColumn")) == 2
    surv = pzfx([col("Months", [5, 8]), col("Ctl", [1, None]), col("Rx", [None, 0])],
                {"kind": "survival", "columns": [{"role": "x"}, {}, {}]})
    assert surv.get("TableType") == "Survival" and cells(surv.find(f"{NS}XColumn")) == [["5", "8"]]


def test_layouts_the_format_does_not_hold_stay_plain_columns_with_readable_names():
    columns = [col("A – Mean", [1]), col("A – SD", [0.1]), col("A – N", [3])]
    meta = {"kind": "column", "entry": "mean_sd_n", "columns": [{"role": r, "set": "A"} for r in ("mean", "sd", "n")]}
    t = pzfx(columns, meta)
    assert t.get("TableType") == "OneWay"
    assert [c.find(f"{NS}Title").text for c in t.findall(f"{NS}YColumn")] == ["A – Mean", "A – SD", "A – N"]
    csv = exports.export_data([{"name": "T", "columns": columns, "table": meta}], "csv").content.decode("utf-8-sig")
    assert csv.splitlines()[0] == "A – Mean,A – SD,A – N"
