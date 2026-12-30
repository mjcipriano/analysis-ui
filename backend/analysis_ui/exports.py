"""Native-format exports: take data, results and graphs into Excel,
PowerPoint, Word, Prism, SPSS, Stata and R and keep editing there.

Every public ``export_*`` function returns an :class:`Exported` (file bytes,
a safe file name and the media type) or raises ``AnalysisError`` with a
message meant for the user. The HTTP layer is ``export_api.py``.

Wherever the target program has a native object for something, that object is
written instead of a picture: Excel tables and number formats, Word tables,
PowerPoint / Excel charts (with custom error bars) and text boxes. See
``docs/exporting.md`` for what is native and what is a picture in each file.

The Office writers (python-pptx, python-docx, pypdf, cairosvg) are optional:
``pip install "analysis-ui[office]"``.
"""
from __future__ import annotations

import datetime as _dt
import html as _html
import importlib
import io
import json
import math
import os
import re
import subprocess
import tempfile
import zipfile
from dataclasses import dataclass, field
from typing import Any, NamedTuple
from xml.etree import ElementTree as ET

import numpy as np
import pandas as pd

from . import adjust as _adjust
from . import figures as _figures
from . import elements as _elements
from . import layouts as _layouts
from .core.dataset import frame_to_wire, to_frame
from .core.errors import AnalysisError
from .core.results import normalize as _normalize
from .graphs import compute as _compute
from .graphs.registry import FORMATS as IMAGE_FORMATS
from .graphs.registry import GRAPHS, build_payload, render_graph
from .importer import MAX_ROWS

MAX_TABLES = 200
MAX_XLSX_CELLS = 5_000_000
MAX_ITEMS = 500              # result items / graphs / layouts in one export
MAX_PIXELS = 250_000_000     # one rendered picture (same limit as figure layouts)
DOCX_MAX_ROWS = 1000         # rows of one result table written to Word

MIME = {
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "csv": "text/csv; charset=utf-8", "tsv": "text/tab-separated-values; charset=utf-8",
    "zip": "application/zip", "json": "application/json", "pzfx": "application/xml",
    "sav": "application/octet-stream", "dta": "application/octet-stream",
    "rds": "application/octet-stream", "parquet": "application/octet-stream",
    "md": "text/markdown; charset=utf-8", "html": "text/html; charset=utf-8",
}
DATA_FORMATS = ("xlsx", "csv", "tsv", "pzfx", "sav", "dta", "rds", "parquet", "json")
RESULT_FORMATS = ("docx", "xlsx", "md", "html")
GRAPH_FORMATS = ("pptx", "xlsx")
LAYOUT_FORMATS = ("pptx",)
#: render types that become a native, editable chart in PowerPoint and Excel
NATIVE_CHART_TYPES = ("column_bar", "grouped_bar", "count_bar", "waterfall", "xy", "pie", "interaction_line")

_PACKAGES = {"pptx": "python-pptx", "docx": "python-docx", "pypdf": "pypdf", "cairosvg": "cairosvg"}


class Exported(NamedTuple):
    content: bytes
    filename: str
    media_type: str


# ------------------------------------------------------------------ helpers
def _require(module: str, purpose: str):
    """Import an optional package or explain how to get it."""
    try:
        return importlib.import_module(module)
    except (ImportError, OSError):                   # OSError: cairosvg without the native cairo library
        pkg = _PACKAGES.get(module.split(".")[0], module)
        raise AnalysisError(f"{purpose} needs the optional package “{pkg}”, which is not installed. "
                            f"Install it with:  pip install \"analysis-ui[office]\"") from None


def safe_name(text: Any, default: str = "export", maxlen: int = 80) -> str:
    """A file-system friendly name (no path separators, control or reserved characters)."""
    s = re.sub(r"[^\w\-. ()]+", "_", str(text or ""), flags=re.UNICODE)
    s = re.sub(r"\s+", " ", s).strip(" ._")
    s = s[:maxlen].strip(" ._")
    return s or default


def _unique(name: str, used: set[str]) -> str:
    """``name`` or ``name (2)`` … so that it is new in ``used`` (case-insensitive)."""
    out, i = name, 2
    while out.lower() in used:
        out = f"{name} ({i})"
        i += 1
    used.add(out.lower())
    return out


def _hex(color: Any, default: str = "333333") -> str:
    """Any colour the app uses -> ``RRGGBB``."""
    try:
        from matplotlib.colors import to_hex
        return to_hex(color, keep_alpha=False)[1:].upper()
    except Exception:
        return default


def _num(v: Any) -> float | None:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


def _dpi(dpi: Any, default: int = 300) -> int:
    try:
        return int(min(max(int(dpi or default), 50), 1200))
    except (TypeError, ValueError):
        return default


# ---- number display, mirroring frontend/src/format.ts ---------------------
def fmt_num(v: Any) -> str:
    if v is None or v == "":
        return ""
    if isinstance(v, str):
        return v
    if isinstance(v, bool):
        return "Yes" if v else "No"
    x = _num(v)
    if x is None:
        return ""
    if x == 0:
        return "0"
    a = abs(x)
    if float(x).is_integer() and a < 1e9:
        return f"{int(x):,}"
    if a >= 1e7 or a < 1e-4:
        return f"{x:.3e}".replace("e+", "e")
    if a >= 1000:
        s = f"{x:,.1f}"
        return s[:-2] if s.endswith(".0") else s
    if a >= 100:
        return f"{x:.1f}"
    if a >= 10:
        return f"{x:.2f}"
    if a >= 1:
        return f"{x:.3f}"
    return f"{x:.4g}"


def fmt_p(v: Any) -> str:
    if v is None or v == "":
        return ""
    if isinstance(v, str):
        return v
    p = _num(v)
    if p is None:
        return ""
    if p < 0.0001:
        return "<0.0001"
    if p > 0.9999:
        return ">0.9999"
    return f"{p:.4f}"


def fmt_stars(v: Any) -> str:
    if isinstance(v, str):
        return v
    p = _num(v)
    if p is None:
        return ""
    return "****" if p < 0.0001 else "***" if p < 0.001 else "**" if p < 0.01 else "*" if p < 0.05 else "ns"


def fmt_cell(v: Any, fmt: str) -> str:
    """The text the app shows for one result-table cell."""
    if fmt == "p":
        return fmt_p(v)
    if fmt == "stars":
        return fmt_stars(v)
    if fmt in ("int", "pct"):
        if v is None or v == "":
            return ""
        if isinstance(v, str):
            return v
        x = _num(v)
        if x is None:
            return ""
        if fmt == "int":
            return f"{int(math.floor(x + 0.5)):,}"
        return f"{x * 100:.{2 if abs(x) < 0.1 else 1}f}%"
    if fmt == "text":
        if v is None:
            return ""
        return fmt_num(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else str(v)
    return fmt_num(v)


def _is_numeric_format(fmt: str) -> bool:
    return fmt not in ("text", "stars")


# Excel number formats that show a number the way the app does
XL_P = '[<0.0001]"<0.0001";[>0.9999]">0.9999";0.0000'
XL_INT = "#,##0"


def _xl_num_format(x: float) -> str:
    a = abs(x)
    if x == 0 or (float(x).is_integer() and a < 1e9):
        return XL_INT
    if a >= 1e7 or a < 1e-4:
        return "0.000E+00"
    if a >= 1000:
        return "#,##0.0"
    if a >= 100:
        return "0.0"
    if a >= 10:
        return "0.00"
    if a >= 1:
        return "0.000"
    return "0." + "0" * max(1, 3 - int(math.floor(math.log10(a))))      # four significant digits


def _xl_value(v: Any, fmt: str) -> tuple[Any, str | None]:
    """(cell value, number format) for a result-table cell: numbers stay numbers."""
    if v is None or v == "":
        return None, None
    if fmt == "stars":
        return fmt_stars(v) or None, None
    if isinstance(v, bool):
        return ("Yes" if v else "No"), None
    if isinstance(v, str):
        return v, None
    x = _num(v)
    if x is None:
        return None, None
    if fmt == "p":
        return x, XL_P
    if fmt == "int":
        return int(math.floor(x + 0.5)), XL_INT
    if fmt == "pct":
        return x, ("0.00%" if abs(x) < 0.1 else "0.0%")
    return (int(x) if float(x).is_integer() and abs(x) < 1e15 else x), _xl_num_format(x)


# ===================================================================== DATA
def _tables(tables: Any) -> list[tuple[str, pd.DataFrame]]:
    if not isinstance(tables, list) or not tables:
        raise AnalysisError("There is no data table to export.")
    if len(tables) > MAX_TABLES:
        raise AnalysisError(f"At most {MAX_TABLES} tables can be exported at once.")
    out, used = [], set()
    for i, t in enumerate(tables):
        if not isinstance(t, dict):
            raise AnalysisError("Each table must be an object with a name and columns.")
        name = _unique(str(t.get("name") or f"Table {i + 1}").strip() or f"Table {i + 1}", used)
        df = to_frame({"columns": t.get("columns") or []})
        if df.shape[1] == 0:
            raise AnalysisError(f"Table “{name}” has no columns to export.")
        if len(df) > MAX_ROWS:
            raise AnalysisError(f"Table “{name}” has {len(df):,} rows; the limit is {MAX_ROWS:,}.")
        df.attrs["excluded"] = _excluded_cells(t.get("columns") or [], df)
        # a table with a layout (app: data table kinds) says what each column is
        df.attrs["table"] = t.get("table") if isinstance(t.get("table"), dict) else None
        out.append((name, df))
    return out


def _excluded_cells(columns: list, df: pd.DataFrame) -> dict[str, dict[int, float]]:
    """Values the user excluded in the app: ``{column: {row: value}}``. They arrive as nulls plus a side list."""
    out: dict[str, dict[int, float]] = {}
    for c in columns:
        if not isinstance(c, dict) or c.get("name") not in df.columns:
            continue
        cells = {}
        for entry in c.get("excluded") or []:
            try:
                row, value = int(entry[0]), float(entry[1])
            except (TypeError, ValueError, IndexError):
                continue
            if 0 <= row < len(df) and math.isfinite(value) and pd.isna(df[c["name"]].iloc[row]):
                cells[row] = value
        if cells:
            out[str(c["name"])] = cells
    return out


def _is_cat(s: pd.Series) -> bool:
    return isinstance(s.dtype, pd.CategoricalDtype)


def _is_number_col(s: pd.Series) -> bool:
    return pd.api.types.is_numeric_dtype(s) and not pd.api.types.is_bool_dtype(s)


def _text_col(s: pd.Series, missing: Any = None) -> list:
    return [missing if pd.isna(v) else str(v) for v in s.astype(object).tolist()]


def _number_col(s: pd.Series) -> list:
    """Python numbers (whole values as ints), None for missing."""
    out = []
    for v in s.tolist():
        x = _num(v)
        out.append(None if x is None else int(x) if x.is_integer() and abs(x) < 1e15 else x)
    return out


def _sheet_title(name: str, used: set[str]) -> str:
    s = re.sub(r"[\[\]:*?/\\\x00-\x1f]", "_", str(name)).strip().strip("'") or "Sheet"
    if s.lower() == "history":
        s = "History_"
    s = s[:31].strip() or "Sheet"
    out, i = s, 2
    while out.lower() in used:
        suffix = f" ({i})"
        out = s[:31 - len(suffix)].rstrip() + suffix
        i += 1
    used.add(out.lower())
    return out


def _frame_to_sheet(ws, df: pd.DataFrame, table_name: str | None = None, row0: int = 1) -> None:
    """Write a data frame: bold frozen header, real numbers, text for
    categories, column widths, and (with ``table_name``) an Excel table."""
    from openpyxl.styles import Alignment, Font
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.table import Table, TableStyleInfo
    headers, used = [], set()
    for c in df.columns:
        headers.append(_unique(str(c).strip() or "Column", used))
    cols = [_number_col(df[c]) if _is_number_col(df[c]) else _text_col(df[c]) for c in df.columns]
    bold = Font(bold=True)
    for j, h in enumerate(headers, start=1):
        cell = ws.cell(row=row0, column=j, value=h)
        cell.font = bold
        cell.alignment = Alignment(horizontal="right" if _is_number_col(df.iloc[:, j - 1]) else "left")
    for j, values in enumerate(cols, start=1):
        for i, v in enumerate(values, start=row0 + 1):
            if v is not None:
                ws.cell(row=i, column=j, value=v)
        sample = [len(fmt_num(v) if not isinstance(v, str) else v) for v in values[:300] if v is not None]
        width = max([len(headers[j - 1]) + 2] + sample) + 2
        ws.column_dimensions[get_column_letter(j)].width = min(max(width, 8), 50)
    if row0 == 1:
        ws.freeze_panes = "A2"
    if table_name and len(df) > 0:
        ref = f"A{row0}:{get_column_letter(len(headers))}{row0 + len(df)}"
        tab = Table(displayName=table_name, ref=ref)
        tab.tableStyleInfo = TableStyleInfo(name="TableStyleLight1", showFirstColumn=False, showLastColumn=False,
                                            showRowStripes=False, showColumnStripes=False)
        ws.add_table(tab)


def _save_workbook(wb) -> bytes:
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _data_xlsx(tables: list[tuple[str, pd.DataFrame]]) -> bytes:
    from openpyxl import Workbook
    if sum(df.shape[0] * df.shape[1] for _, df in tables) > MAX_XLSX_CELLS:
        raise AnalysisError("These tables are too large for one Excel workbook; export them as CSV instead.")
    wb = Workbook()
    wb.remove(wb.active)
    used: set[str] = set()
    for i, (name, df) in enumerate(tables, start=1):
        ws = wb.create_sheet(_sheet_title(name, used))
        _frame_to_sheet(ws, df, table_name=f"Table{i}")
        excluded = df.attrs.get("excluded") or {}
        if excluded:       # keep the excluded values in the file, visibly marked, so nothing the user typed is lost
            from openpyxl.comments import Comment
            from openpyxl.styles import Font
            for j, col in enumerate(df.columns, start=1):
                for row, value in (excluded.get(str(col)) or {}).items():
                    cell = ws.cell(row=row + 2, column=j, value=value)
                    cell.font = Font(color="9CA3AF", strike=True)
                    cell.comment = Comment("Excluded in Analysis UI: not used in analyses or graphs.", "Analysis UI")
    return _save_workbook(wb)


def _delimited(df: pd.DataFrame, sep: str, bom: bool) -> bytes:
    out = pd.DataFrame({str(c): (_number_col(df[c]) if _is_number_col(df[c]) else _text_col(df[c])) for c in df.columns},
                       dtype=object)
    for c in df.columns:
        if _is_number_col(df[c]):
            out[str(c)] = ["" if v is None else (str(v) if isinstance(v, int) else format(v, ".15g"))
                           for v in out[str(c)]]
    text = out.to_csv(index=False, sep=sep, lineterminator="\r\n", na_rep="")
    return text.encode("utf-8-sig" if bom else "utf-8")


def _pzfx_number(x: float) -> str:
    return str(int(x)) if x.is_integer() and abs(x) < 1e15 else format(x, ".15g")


def _pzfx_decimals(values: list) -> int:
    d = 0
    for v in values:
        if v is None:
            continue
        s = format(float(v), ".10g")
        if "e" in s or "." not in s:
            continue
        d = max(d, len(s.split(".")[1]))
    return min(d, 9)


def _pzfx_layout(df: pd.DataFrame) -> dict | None:
    """The layout of a data table in the terms of the .pzfx format, when the format can hold it as it is:
    XY and grouped tables of replicates (subcolumns), contingency tables and survival tables. Everything else
    (column tables, means with errors, parts of a whole, variables, nested) is written as plain columns."""
    meta = df.attrs.get("table") or {}
    kind, cols = meta.get("kind"), meta.get("columns")
    if kind not in ("xy", "grouped", "contingency", "survival") or meta.get("entry") not in (None, "replicates"):
        return None
    if not isinstance(cols, list) or len(cols) != df.shape[1] or not all(isinstance(c, dict) for c in cols):
        return None
    x = title = None
    sets: dict[str, list[str]] = {}
    for name, c in zip(df.columns, cols):
        if c.get("role") == "x":
            x = name
        elif c.get("role") == "title":
            title = name
        else:
            sets.setdefault(str(c.get("set") or name), []).append(name)
    values = [n for names in sets.values() for n in names] + ([x] if x is not None else [])
    if not sets or not all(_is_number_col(df[n]) or df[n].isna().all() for n in values):
        return None
    if (kind in ("xy", "survival")) != (x is not None):
        return None
    return {"kind": kind, "x": x, "title": title, "sets": sets}


def _pzfx_column(parent, tag: str, title: str | None, df: pd.DataFrame, names: list, width: int = 89, pad: int = 0):
    """One column of a .pzfx table with a subcolumn per name (``pad``: subcolumns in all)."""
    left = df.attrs.get("excluded") or {}
    every = [v for n in names for v in [_num(v) for v in df[n].tolist()] + list((left.get(str(n)) or {}).values())]
    count = max(len(names), pad)
    column = ET.SubElement(parent, tag, {"Width": str(width), "Decimals": str(_pzfx_decimals(every)), "Subcolumns": str(count)})
    if title is not None:
        ET.SubElement(column, "Title").text = title
    for i in range(count):
        sub = ET.SubElement(column, "Subcolumn")
        if i >= len(names):
            for _ in range(len(df)):
                ET.SubElement(sub, "d")
            continue
        out = left.get(str(names[i])) or {}
        for row, v in enumerate(_num(v) for v in df[names[i]].tolist()):
            d = ET.SubElement(sub, "d")
            if v is not None:
                d.text = _pzfx_number(v)
            elif row in out:                    # the format's own marker for an excluded value
                d.set("Excluded", "1")
                d.text = _pzfx_number(out[row])


def _pzfx_structured(root, ref: str, name: str, df: pd.DataFrame, layout: dict) -> None:
    kind, sets = layout["kind"], layout["sets"]
    reps = max(len(names) for names in sets.values())
    attrs = {"ID": ref, "XFormat": "numbers" if layout["x"] is not None else "none",
             "TableType": {"xy": "XY", "grouped": "TwoWay", "contingency": "Contingency", "survival": "Survival"}[kind]}
    if kind in ("xy", "grouped") and reps > 1:
        attrs.update(YFormat="replicates", Replicates=str(reps))
    attrs["EVFormat"] = "AsteriskAfterNumber"
    table = ET.SubElement(root, "Table", attrs)
    ET.SubElement(table, "Title").text = name
    if layout["title"] is not None:
        rows = ET.SubElement(table, "RowTitlesColumn", {"Width": "81"})
        sub = ET.SubElement(rows, "Subcolumn")
        for v in _text_col(df[layout["title"]]):
            d = ET.SubElement(sub, "d")
            if v is not None:
                d.text = v
    if layout["x"] is not None:
        _pzfx_column(table, "XColumn", str(layout["x"]), df, [layout["x"]], width=81)
    for set_name, names in sets.items():
        _pzfx_column(table, "YColumn", set_name, df, names, pad=reps if kind in ("xy", "grouped") else 0)


def _data_pzfx(tables: list[tuple[str, pd.DataFrame]]) -> bytes:
    """GraphPad Prism XML (.pzfx), following the structure the R package
    ``pzfx`` writes. Tables with a layout keep it where the format can
    (:func:`_pzfx_layout`); otherwise numeric columns become Y columns of a
    Column ("OneWay") table and the first text column, if any, the row titles."""
    root = ET.Element("GraphPadPrismFile", {"xmlns": "http://graphpad.com/prism/Prism.htm", "PrismXMLVersion": "5.00"})
    created = ET.SubElement(root, "Created")
    ET.SubElement(created, "OriginalVersion", {
        "CreatedByProgram": "GraphPad Prism", "CreatedByVersion": "6.0f.254", "Login": "",
        "DateTime": _dt.datetime.now().astimezone().replace(microsecond=0).isoformat()})
    seq = ET.SubElement(root, "InfoSequence")
    ET.SubElement(seq, "Ref", {"ID": "Info0", "Selected": "1"})
    info = ET.SubElement(root, "Info", {"ID": "Info0"})
    ET.SubElement(info, "Title").text = "Project info 1"
    ET.SubElement(info, "Notes")
    for const in ("Experiment Date", "Experiment ID", "Notebook ID", "Project", "Experimenter", "Protocol"):
        c = ET.SubElement(info, "Constant")
        ET.SubElement(c, "Name").text = const
        ET.SubElement(c, "Value")
    tseq = ET.SubElement(root, "TableSequence")
    for i in range(len(tables)):
        ET.SubElement(tseq, "Ref", {"ID": f"Table{i}", "Selected": "1"} if i == 0 else {"ID": f"Table{i}"})
    for i, (name, df) in enumerate(tables):
        layout = _pzfx_layout(df)
        if layout:
            _pzfx_structured(root, f"Table{i}", name, df, layout)
            continue
        numeric = [c for c in df.columns if _is_number_col(df[c])]
        text = [c for c in df.columns if not _is_number_col(df[c])]
        if not numeric:
            raise AnalysisError(f"Table “{name}” has no numeric columns; a Prism data table needs at least one.")
        table = ET.SubElement(root, "Table", {"ID": f"Table{i}", "XFormat": "none", "TableType": "OneWay",
                                              "EVFormat": "AsteriskAfterNumber"})
        ET.SubElement(table, "Title").text = name
        if text:
            rt = ET.SubElement(table, "RowTitlesColumn", {"Width": "81"})
            sub = ET.SubElement(rt, "Subcolumn")
            for v in _text_col(df[text[0]]):
                d = ET.SubElement(sub, "d")
                if v is not None:
                    d.text = v
        for c in numeric:
            values = [_num(v) for v in df[c].tolist()]
            y = ET.SubElement(table, "YColumn", {"Width": "89", "Decimals": str(_pzfx_decimals(values + list(((df.attrs.get("excluded") or {}).get(str(c)) or {}).values()))), "Subcolumns": "1"})
            ET.SubElement(y, "Title").text = str(c)
            sub = ET.SubElement(y, "Subcolumn")
            left_out = (df.attrs.get("excluded") or {}).get(str(c)) or {}
            for row, v in enumerate(values):
                d = ET.SubElement(sub, "d")
                if v is not None:
                    d.text = _pzfx_number(v)
                elif row in left_out:          # Prism's own marker for an excluded value
                    d.set("Excluded", "1")
                    d.text = _pzfx_number(left_out[row])
    ET.indent(root, space="  ")
    return b'<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding="utf-8") + b"\n"


_SPSS_RESERVED = {"all", "and", "by", "eq", "ge", "gt", "le", "lt", "ne", "not", "or", "to", "with"}
_STATA_RESERVED = {"_all", "_b", "byte", "_coef", "_cons", "double", "float", "if", "in", "int", "long", "_n", "_N",
                   "_pi", "_pred", "_rc", "_skip", "using", "with", "strl", "str"}


def variable_names(columns: list, maxlen: int, reserved: set[str]) -> list[str]:
    """Valid, unique variable names for statistics packages: letters, digits
    and ``_`` only, starting with a letter."""
    out, used = [], set()
    low = {r.lower() for r in reserved}
    for i, c in enumerate(columns):
        s = re.sub(r"[^A-Za-z0-9_]+", "_", str(c)).strip("_")
        s = re.sub(r"_+", "_", s)
        if not s:
            s = f"var{i + 1}"
        if not s[0].isalpha():
            s = "v" + s
        if s.lower() in low or re.fullmatch(r"str\d+", s.lower()):
            s += "_"
        s = base = s[:maxlen]
        k = 2
        while s.lower() in used:
            suffix = f"_{k}"
            s = base[:maxlen - len(suffix)] + suffix
            k += 1
        used.add(s.lower())
        out.append(s)
    return out


def _stat_frame(df: pd.DataFrame, names: list[str]) -> pd.DataFrame:
    """Numbers as float64, everything else as plain strings ("" = missing)."""
    out = {}
    for new, c in zip(names, df.columns):
        out[new] = df[c].astype(float).to_numpy() if _is_number_col(df[c]) else np.array(_text_col(df[c], ""), dtype=object)
    return pd.DataFrame(out)


def _via_tempfile(suffix: str, write) -> bytes:
    fd, path = tempfile.mkstemp(suffix=suffix, prefix="aui-export-")
    os.close(fd)
    try:
        write(path)
        with open(path, "rb") as fh:
            return fh.read()
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass


def _data_sav(df: pd.DataFrame) -> bytes:
    import pyreadstat
    names = variable_names(list(df.columns), 64, _SPSS_RESERVED)
    frame = _stat_frame(df, names)
    labels = [str(c)[:255] for c in df.columns]
    return _via_tempfile(".sav", lambda p: pyreadstat.write_sav(frame, p, column_labels=labels))


def _data_dta(df: pd.DataFrame) -> bytes:
    names = variable_names(list(df.columns), 32, _STATA_RESERVED)
    frame = _stat_frame(df, names)
    labels = {n: str(c)[:80] for n, c in zip(names, df.columns)}
    buf = io.BytesIO()
    try:
        frame.to_stata(buf, write_index=False, variable_labels=labels, version=118)
    except (ValueError, TypeError) as exc:
        raise AnalysisError(f"This table could not be written as a Stata file: {exc}") from None
    return buf.getvalue()


def _r_string(s: str) -> str:
    out = []
    for ch in s:
        if ch == "\\":
            out.append("\\\\")
        elif ch == '"':
            out.append('\\"')
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\r":
            out.append("\\r")
        elif ch == "\t":
            out.append("\\t")
        elif ord(ch) < 32:
            continue
        elif ord(ch) > 126:
            out.append(f"\\U{ord(ch):08X}")
        else:
            out.append(ch)
    return '"' + "".join(out) + '"'


def _data_rds(df: pd.DataFrame) -> bytes:
    """An R data frame (``readRDS``) with factors that keep their level order.
    Written by R itself: the values travel as CSV, the column classes and
    factor levels as generated R code."""
    from .core.rbridge import rscript_path
    exe = rscript_path()
    if not exe:
        raise AnalysisError("R is not installed (Rscript was not found), so an .rds file cannot be written. "
                            "Export CSV instead and read it with read.csv().")
    with tempfile.TemporaryDirectory(prefix="aui-rds-") as tmp:
        csv_path, out_path, script = (os.path.join(tmp, n) for n in ("data.csv", "data.rds", "write.R"))
        with open(csv_path, "wb") as fh:
            fh.write(_delimited(df, ",", bom=False))
        lines = [f"df <- utils::read.csv({_r_string(csv_path)}, check.names = FALSE, stringsAsFactors = FALSE, "
                 f"na.strings = \"\", encoding = \"UTF-8\", fileEncoding = \"UTF-8\", colClasses = c("
                 + ", ".join('"numeric"' if _is_number_col(df[c]) else '"character"' for c in df.columns) + "))",
                 "names(df) <- c(" + ", ".join(_r_string(str(c)) for c in df.columns) + ")"]
        for j, c in enumerate(df.columns, start=1):
            if _is_cat(df[c]):
                levels = ", ".join(_r_string(str(l)) for l in df[c].cat.categories)
                lines.append(f"df[[{j}]] <- factor(df[[{j}]], levels = c({levels}), "
                             f"ordered = {'TRUE' if df[c].cat.ordered else 'FALSE'})")
        lines.append(f"saveRDS(df, {_r_string(out_path)})")
        with open(script, "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
        from .core.rbridge import NO_WINDOW, r_environment
        env = r_environment()
        if os.name != "nt" and "UTF-8" not in (env.get("LC_ALL") or env.get("LC_CTYPE") or env.get("LANG") or "").upper().replace("UTF8", "UTF-8"):
            env["LC_ALL"] = "C.UTF-8"
        try:
            proc = subprocess.run([exe, "--vanilla", script], capture_output=True, text=True, timeout=180, env=env,
                                  encoding="utf-8", errors="replace", creationflags=NO_WINDOW)   # Windows: not cp1252
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise AnalysisError(f"R could not write the .rds file: {exc}") from None
        if proc.returncode != 0 or not os.path.exists(out_path):
            tail = (proc.stderr or "").strip().splitlines()[-3:]
            raise AnalysisError("R could not write the .rds file: " + " ".join(tail))
        with open(out_path, "rb") as fh:
            return fh.read()


def _data_parquet(df: pd.DataFrame) -> bytes:
    frame = pd.DataFrame({str(c): df[c] for c in df.columns})
    buf = io.BytesIO()
    try:
        frame.to_parquet(buf, index=False)
    except ImportError:
        raise AnalysisError("Parquet export needs the optional package “pyarrow”, which is not installed. "
                            "Install it with:  pip install pyarrow") from None
    return buf.getvalue()


def export_data(tables: Any, fmt: str, name: str | None = None) -> Exported:
    fmt = str(fmt or "").lower()
    if fmt not in DATA_FORMATS:
        raise AnalysisError(f"Unsupported data format: {fmt or '(none)'}. Choose one of: {', '.join(DATA_FORMATS)}.")
    frames = _tables(tables)
    base = safe_name(name or (frames[0][0] if len(frames) == 1 else "Data"), "Data")
    if fmt in ("sav", "dta", "rds", "parquet") and len(frames) != 1:
        raise AnalysisError(f"A .{fmt} file holds exactly one table; export the tables one at a time.")
    if fmt == "xlsx":
        content = _data_xlsx(frames)
    elif fmt in ("csv", "tsv"):
        sep = "," if fmt == "csv" else "\t"
        if len(frames) == 1:
            content = _delimited(frames[0][1], sep, bom=fmt == "csv")
        else:
            buf, used = io.BytesIO(), set()
            with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
                for tname, df in frames:
                    z.writestr(_unique(safe_name(tname, "Table"), used) + "." + fmt, _delimited(df, sep, bom=fmt == "csv"))
            return Exported(buf.getvalue(), base + ".zip", MIME["zip"])
    elif fmt == "pzfx":
        content = _data_pzfx(frames)
    elif fmt == "sav":
        content = _data_sav(frames[0][1])
    elif fmt == "dta":
        content = _data_dta(frames[0][1])
    elif fmt == "rds":
        content = _data_rds(frames[0][1])
    elif fmt == "parquet":
        content = _data_parquet(frames[0][1])
    else:
        wire = [{"name": n, **frame_to_wire(df)} for n, df in frames]
        content = json.dumps(wire[0] if len(wire) == 1 else {"tables": wire}, ensure_ascii=False, indent=1).encode("utf-8")
    return Exported(content, f"{base}.{fmt}", MIME[fmt])


# ================================================================== RESULTS
def _items(items: Any) -> list[dict]:
    if not isinstance(items, list) or not items:
        raise AnalysisError("There are no results to export.")
    if len(items) > MAX_ITEMS:
        raise AnalysisError(f"At most {MAX_ITEMS} analyses can be exported at once.")
    out = []
    for i, it in enumerate(items):
        if not isinstance(it, dict):
            raise AnalysisError("Each result must be an object with a name and results.")
        res = _normalize(it.get("results") if isinstance(it.get("results"), dict) else {})
        els = [e for e in res["elements"] if isinstance(e, dict)]
        # the plain-language conclusion goes first, like in the app
        summary = [e for e in els if e.get("type") == "text" and e.get("kind") == "summary"]
        rest = [e for e in els if not (e.get("type") == "text" and e.get("kind") == "summary")]
        out.append({"name": str(it.get("name") or f"Analysis {i + 1}"), "subtitle": str(it.get("subtitle") or ""),
                    "elements": summary + rest, "warnings": [str(w) for w in res.get("warnings") or []]})
    return out


def _table_parts(el: dict) -> tuple[list[dict], list[dict], list[str]]:
    cols = [{"key": str(c.get("key")), "label": str(c.get("label") if c.get("label") is not None else c.get("key")),
             "format": str(c.get("format") or "num")} for c in el.get("columns") or [] if isinstance(c, dict)]
    rows = [r for r in el.get("rows") or [] if isinstance(r, dict)]
    return cols, rows, [str(f) for f in el.get("footnotes") or []]


def svg_to_png(svg: str | bytes, dpi: int = 220) -> tuple[bytes, float, float]:
    """(PNG bytes, width in inches, height in inches) of an SVG drawing."""
    cairosvg = _require("cairosvg", "Embedding plots")
    from PIL import Image
    data = svg.encode("utf-8") if isinstance(svg, str) else svg
    png = cairosvg.svg2png(bytestring=data, dpi=dpi, background_color="white")
    w, h = Image.open(io.BytesIO(png)).size
    return png, w / dpi, h / dpi


def _plot_png(el: dict) -> tuple[bytes, float, float] | None:
    try:
        return svg_to_png(el.get("svg") or "")
    except AnalysisError:
        raise
    except Exception:
        return None


# ---- Word -----------------------------------------------------------------
def _results_docx(title: str, items: list[dict]) -> bytes:
    docx = _require("docx", "Word export")
    from docx.enum.table import WD_TABLE_ALIGNMENT
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Cm, Inches, Pt, RGBColor
    _require("cairosvg", "Embedding plots in a Word document") if any(
        e.get("type") == "plot" for it in items for e in it["elements"]) else None

    doc = docx.Document()
    for section in doc.sections:
        section.left_margin = section.right_margin = section.top_margin = section.bottom_margin = Cm(2)
    content_width = (doc.sections[0].page_width - doc.sections[0].left_margin - doc.sections[0].right_margin) / 914400
    ink, grey = RGBColor(0x1F, 0x29, 0x37), RGBColor(0x6B, 0x72, 0x80)

    def set_font(style, size, bold=None, color=None):
        style.font.name = "Calibri"
        rpr = style.element.get_or_add_rPr()
        fonts = rpr.find(qn("w:rFonts"))
        if fonts is None:
            fonts = OxmlElement("w:rFonts")
            rpr.insert(0, fonts)
        for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
            fonts.set(qn(attr), "Calibri")
        for attr in ("w:asciiTheme", "w:hAnsiTheme", "w:cstheme", "w:eastAsiaTheme"):
            if fonts.get(qn(attr)) is not None:
                del fonts.attrib[qn(attr)]
        style.font.size = Pt(size)
        if bold is not None:
            style.font.bold = bold
        if color is not None:
            style.font.color.rgb = color
    set_font(doc.styles["Normal"], 10.5)
    for sname, size in (("Title", 20), ("Heading 1", 15), ("Heading 2", 12)):
        set_font(doc.styles[sname], size, bold=True, color=ink)

    _PPR_AFTER = ("w:tabs", "w:suppressAutoHyphens", "w:kinsoku", "w:wordWrap", "w:overflowPunct", "w:topLinePunct",
                  "w:autoSpaceDE", "w:autoSpaceDN", "w:bidi", "w:adjustRightInd", "w:snapToGrid", "w:spacing", "w:ind",
                  "w:contextualSpacing", "w:mirrorIndents", "w:suppressOverlap", "w:jc", "w:textDirection",
                  "w:textAlignment", "w:textboxTightWrap", "w:outlineLvl", "w:divId", "w:cnfStyle", "w:rPr",
                  "w:sectPr", "w:pPrChange")

    def boxed(par, fill: str, bar: str):
        """Shaded, indented paragraph with a coloured bar on the left."""
        par.paragraph_format.left_indent = Cm(0.35)
        par.paragraph_format.right_indent = Cm(0.2)
        par.paragraph_format.space_before = Pt(4)
        par.paragraph_format.space_after = Pt(6)
        ppr = par._p.get_or_add_pPr()
        bdr = OxmlElement("w:pBdr")
        left = OxmlElement("w:left")
        for k, v in (("w:val", "single"), ("w:sz", "18"), ("w:space", "8"), ("w:color", bar)):
            left.set(qn(k), v)
        bdr.append(left)
        shd = OxmlElement("w:shd")
        for k, v in (("w:val", "clear"), ("w:color", "auto"), ("w:fill", fill)):
            shd.set(qn(k), v)
        ppr.insert_element_before(bdr, "w:shd", *_PPR_AFTER)
        ppr.insert_element_before(shd, *_PPR_AFTER)

    def text_par(content: str, heading: str | None = None, color=None, size=None, italic=False):
        par = doc.add_paragraph()
        if heading:
            run = par.add_run(heading)
            run.bold = True
            run.add_break()
        lines = str(content).split("\n")
        for k, line in enumerate(lines):
            run = par.add_run(line)
            run.italic = italic
            if color is not None:
                run.font.color.rgb = color
            if size:
                run.font.size = Pt(size)
            if k < len(lines) - 1:
                run.add_break()
        return par

    def border(cell, **edges):
        tcpr = cell._tc.get_or_add_tcPr()
        borders = OxmlElement("w:tcBorders")
        for edge in ("top", "bottom"):
            if edge in edges:
                el = OxmlElement(f"w:{edge}")
                for k, v in (("w:val", "single"), ("w:sz", str(edges[edge])), ("w:space", "0"), ("w:color", "111111")):
                    el.set(qn(k), v)
                borders.append(el)
        tcpr.append(borders)

    def add_table(el: dict):
        cols, rows, notes = _table_parts(el)
        if el.get("title"):
            cap = doc.add_paragraph()
            run = cap.add_run(str(el["title"]))
            run.bold = True
            cap.paragraph_format.space_before = Pt(10)
            cap.paragraph_format.space_after = Pt(3)
            cap.paragraph_format.keep_with_next = True
        if cols:
            more = max(0, len(rows) - DOCX_MAX_ROWS)
            rows = rows[:DOCX_MAX_ROWS]
            table = doc.add_table(rows=len(rows) + 1, cols=len(cols))
            table.alignment = WD_TABLE_ALIGNMENT.LEFT
            table.autofit = True
            trs = table.rows
            trpr = trs[0]._tr.get_or_add_trPr()
            rep = OxmlElement("w:tblHeader")
            rep.set(qn("w:val"), "true")
            trpr.append(rep)
            last = len(rows)
            for r, tr in enumerate(trs):
                for c, cell in zip(cols, tr.cells):
                    numeric = _is_numeric_format(c["format"])
                    text = c["label"] if r == 0 else fmt_cell(rows[r - 1].get(c["key"]), c["format"])
                    par = cell.paragraphs[0]
                    par.paragraph_format.space_after = Pt(0)
                    par.alignment = (WD_ALIGN_PARAGRAPH.CENTER if c["format"] == "stars" else
                                     WD_ALIGN_PARAGRAPH.RIGHT if numeric else WD_ALIGN_PARAGRAPH.LEFT)
                    run = par.add_run(text)
                    run.font.size = Pt(9.5)
                    run.bold = r == 0
                    if r == 0:
                        border(cell, top=12, bottom=6)
                    elif r == last:
                        border(cell, bottom=12)
            if more:
                notes = notes + [f"{more:,} more rows are not shown here; the Excel export holds the complete table."]
        for k, note in enumerate(notes):
            par = text_par(note, color=grey, size=8.5)
            par.paragraph_format.space_before = Pt(3 if k == 0 else 0)
            par.paragraph_format.space_after = Pt(1)

    def add_plot(el: dict):
        img = _plot_png(el)
        if el.get("title"):
            cap = doc.add_paragraph()
            cap.add_run(str(el["title"])).bold = True
            cap.paragraph_format.space_before = Pt(10)
            cap.paragraph_format.keep_with_next = True
        if img is None:
            text_par("(This plot could not be converted to an image and was left out.)", color=grey, italic=True)
            return
        png, w, _h = img
        doc.add_picture(io.BytesIO(png), width=Inches(min(w, content_width)))

    doc.add_heading(title, level=0)
    for it in items:
        doc.add_heading(it["name"], level=1)
        if it["subtitle"]:
            text_par(it["subtitle"], color=grey, italic=True)
        for el in it["elements"]:
            kind = el.get("type")
            if kind == "heading":
                doc.add_heading(str(el.get("text") or ""), level=2)
            elif kind == "text":
                k = el.get("kind") or "note"
                if k == "summary":
                    boxed(text_par(el.get("content") or "", el.get("title")), "EEF2FF", "4F46E5")
                elif k == "warning":
                    boxed(text_par(el.get("content") or "", el.get("title")), "FFFBEB", "D97706")
                else:
                    text_par(el.get("content") or "", el.get("title"), color=RGBColor(0x4B, 0x55, 0x63))
            elif kind == "table":
                add_table(el)
            elif kind == "plot":
                add_plot(el)
        for w in it["warnings"]:
            boxed(text_par(w), "FFFBEB", "D97706")
    doc.core_properties.title = title
    doc.core_properties.author = "Analysis UI"
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


# ---- Excel ----------------------------------------------------------------
def _results_xlsx(title: str, items: list[dict]) -> bytes:
    from openpyxl import Workbook
    from openpyxl.drawing.image import Image as XLImage
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.hyperlink import Hyperlink
    wb = Workbook()
    index = wb.active
    index.title = "Index"
    used = {"index"}
    bold, grey = Font(bold=True), Font(color="6B7280", italic=True, size=9)
    thick, thin = Side(style="medium", color="111111"), Side(style="thin", color="111111")
    index["A1"] = title
    index["A1"].font = Font(bold=True, size=14)
    for j, h in enumerate(("Analysis", "Sheet", "Details"), start=1):
        cell = index.cell(row=3, column=j, value=h)
        cell.font = bold
        cell.border = Border(bottom=thin)
    index.freeze_panes = "A4"
    for col, w in (("A", 44), ("B", 32), ("C", 60)):
        index.column_dimensions[col].width = w
    span = 8                                             # columns a text block is merged across

    for n, it in enumerate(items):
        ws = wb.create_sheet(_sheet_title(it["name"], used))
        r = 4 + n
        index.cell(row=r, column=1, value=it["name"])
        link = index.cell(row=r, column=2, value=ws.title)
        link.hyperlink = Hyperlink(ref=link.coordinate, location=f"'{ws.title.replace(chr(39), chr(39) * 2)}'!A1")
        link.font = Font(color="1D4ED8", underline="single")
        index.cell(row=r, column=3, value=it["subtitle"] or None)
        widths: dict[int, int] = {}
        row = 1
        ws.cell(row=row, column=1, value=it["name"]).font = Font(bold=True, size=14)
        row += 1
        if it["subtitle"]:
            ws.cell(row=row, column=1, value=it["subtitle"]).font = grey
            row += 1
        row += 1

        def block(text: str, fill: str | None = None, font=None):
            nonlocal row
            ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=span)
            cell = ws.cell(row=row, column=1, value=text)
            cell.alignment = Alignment(wrap_text=True, vertical="top")
            if fill:
                cell.fill = PatternFill("solid", start_color=fill)
            if font is not None:
                cell.font = font
            lines = sum(max(1, math.ceil(len(line) / 95)) for line in text.split("\n"))
            ws.row_dimensions[row].height = max(15, 14.5 * lines + 3)
            row += 2

        images = []
        for el in it["elements"]:
            kind = el.get("type")
            if kind == "heading":
                ws.cell(row=row, column=1, value=str(el.get("text") or "")).font = Font(bold=True, size=12)
                row += 2
            elif kind == "text":
                text = (f"{el['title']}\n" if el.get("title") else "") + str(el.get("content") or "")
                k = el.get("kind") or "note"
                block(text, "EEF2FF" if k == "summary" else "FFFBEB" if k == "warning" else None)
            elif kind == "table":
                cols, rows, notes = _table_parts(el)
                ws.cell(row=row, column=1, value=str(el.get("title") or "Table")).font = bold
                row += 1
                for j, c in enumerate(cols, start=1):
                    cell = ws.cell(row=row, column=j, value=c["label"])
                    cell.font = bold
                    cell.border = Border(top=thick, bottom=thin)
                    cell.alignment = Alignment(horizontal="center" if c["format"] == "stars" else
                                               "right" if _is_numeric_format(c["format"]) else "left", wrap_text=False)
                    widths[j] = max(widths.get(j, 0), len(c["label"]))
                row += 1
                for i, rec in enumerate(rows):
                    for j, c in enumerate(cols, start=1):
                        value, number_format = _xl_value(rec.get(c["key"]), c["format"])
                        cell = ws.cell(row=row, column=j, value=value)
                        if number_format:
                            cell.number_format = number_format
                        if c["format"] == "stars":
                            cell.alignment = Alignment(horizontal="center")
                        elif isinstance(value, str) and _is_numeric_format(c["format"]):
                            cell.alignment = Alignment(horizontal="right")
                        if i == len(rows) - 1:
                            cell.border = Border(bottom=thick)
                        if value is not None:
                            widths[j] = max(widths.get(j, 0), len(fmt_cell(rec.get(c["key"]), c["format"])))
                    row += 1
                for note in notes:
                    ws.cell(row=row, column=1, value=note).font = grey
                    row += 1
                row += 1
            elif kind == "plot":
                images.append(el)
        for w in it["warnings"]:
            block(w, "FFFBEB")
        for el in images:                                 # plots go below the tables
            ws.cell(row=row, column=1, value=str(el.get("title") or "Plot")).font = bold
            row += 1
            img = _plot_png(el)
            if img is None:
                ws.cell(row=row, column=1, value="(This plot could not be converted to an image and was left out.)").font = grey
                row += 2
                continue
            png, w_in, h_in = img
            pic = XLImage(io.BytesIO(png))
            pic.width, pic.height = round(w_in * 96), round(h_in * 96)
            ws.add_image(pic, f"A{row}")
            row += math.ceil(pic.height / 20) + 2
        for j, w in widths.items():
            ws.column_dimensions[get_column_letter(j)].width = min(max(w + 3, 10), 60)
    return _save_workbook(wb)


# ---- Markdown / HTML --------------------------------------------------------
def _md_escape(text: str) -> str:
    return str(text).replace("\\", "\\\\").replace("|", "\\|").replace("\n", "<br>")


def _results_md(title: str, items: list[dict]) -> bytes:
    out = [f"# {title}", ""]
    for it in items:
        out += [f"## {it['name']}", ""]
        if it["subtitle"]:
            out += [f"_{it['subtitle']}_", ""]
        for el in it["elements"]:
            kind = el.get("type")
            if kind == "heading":
                out += [f"### {el.get('text') or ''}", ""]
            elif kind == "text":
                k = el.get("kind") or "note"
                body = str(el.get("content") or "")
                head = f"**{el['title']}**  \n" if el.get("title") else ""
                if k in ("summary", "warning"):
                    lead = "**Conclusion.** " if k == "summary" else "**Warning.** "
                    out += ["> " + lead + head.replace("\n", "\n> ") + body.replace("\n", "  \n> "), ""]
                else:
                    out += [head + body.replace("\n", "  \n"), ""]
            elif kind == "table":
                cols, rows, notes = _table_parts(el)
                if el.get("title"):
                    out += [f"**{el['title']}**", ""]
                if cols:
                    out.append("| " + " | ".join(_md_escape(c["label"]) for c in cols) + " |")
                    out.append("| " + " | ".join(":---:" if c["format"] == "stars" else "---:" if _is_numeric_format(c["format"])
                                                 else ":---" for c in cols) + " |")
                    for r in rows:
                        out.append("| " + " | ".join(_md_escape(fmt_cell(r.get(c["key"]), c["format"])) for c in cols) + " |")
                    out.append("")
                for note in notes:
                    out.append(f"<sub>{_md_escape(note)}</sub>  ")
                if notes:
                    out.append("")
            elif kind == "plot":
                out += [f"_Plot “{el.get('title') or 'plot'}” is not included in Markdown; "
                        f"use the Word, Excel or HTML export to keep it._", ""]
        for w in it["warnings"]:
            out += [f"> **Warning.** {w}", ""]
    return "\n".join(out).rstrip("\n").encode("utf-8") + b"\n"


_HTML_CSS = """
body{font:14px/1.5 -apple-system,Segoe UI,Helvetica,Arial,sans-serif;color:#1f2937;max-width:900px;margin:32px auto;padding:0 20px}
h1{font-size:22px}h2{font-size:18px;margin-top:36px;padding-top:14px;border-top:1px solid #e5e7eb}h3{font-size:15px;margin-top:24px}
table{border-collapse:collapse;margin:18px 0 4px}caption{text-align:left;font-weight:600;padding-bottom:6px}
th,td{padding:4px 12px;text-align:left}th{border-top:2px solid #111;border-bottom:1px solid #111;font-weight:600}tbody tr:last-child td{border-bottom:2px solid #111}
td.num,th.num{text-align:right;font-variant-numeric:tabular-nums}.fn{font-size:12px;color:#6b7280;margin:2px 0}.sub{color:#6b7280;font-style:italic;margin-top:-6px}
.summary{background:#eef2ff;border-left:3px solid #4f46e5;padding:10px 14px;margin:16px 0}
.warning{background:#fffbeb;border-left:3px solid #d97706;padding:10px 14px;margin:16px 0}.note{color:#4b5563;margin:10px 0}
figure{margin:18px 0}figcaption{font-weight:600;margin-bottom:6px}figure svg{max-width:100%;height:auto}
""".strip()


def _results_html(title: str, items: list[dict]) -> bytes:
    esc = lambda s: _html.escape(str(s), quote=True)          # noqa: E731
    parts = []
    for it in items:
        parts.append(f"<section><h2>{esc(it['name'])}</h2>")
        if it["subtitle"]:
            parts.append(f'<p class="sub">{esc(it["subtitle"])}</p>')
        for el in it["elements"]:
            kind = el.get("type")
            if kind == "heading":
                parts.append(f"<h3>{esc(el.get('text') or '')}</h3>")
            elif kind == "text":
                k = el.get("kind") if el.get("kind") in ("summary", "warning", "note") else "note"
                head = f"<b>{esc(el['title'])}</b><br>" if el.get("title") else ""
                parts.append(f'<div class="{k}">{head}{esc(el.get("content") or "").replace(chr(10), "<br>")}</div>')
            elif kind == "plot":
                svg = re.sub(r"<\?xml[^>]*>|<!DOCTYPE[^>]*>", "", str(el.get("svg") or ""))
                svg = re.sub(r"<script\b.*?</script\s*>", "", svg, flags=re.S | re.I)
                parts.append(f"<figure><figcaption>{esc(el.get('title') or '')}</figcaption>{svg}</figure>")
            elif kind == "table":
                cols, rows, notes = _table_parts(el)
                cls = lambda c: ' class="num"' if _is_numeric_format(c["format"]) else ""      # noqa: E731
                head = "".join(f"<th{cls(c)}>{esc(c['label'])}</th>" for c in cols)
                body = "".join("<tr>" + "".join(f"<td{cls(c)}>{esc(fmt_cell(r.get(c['key']), c['format']))}</td>"
                                                for c in cols) + "</tr>" for r in rows)
                parts.append(f"<table><caption>{esc(el.get('title') or '')}</caption><thead><tr>{head}</tr></thead>"
                             f"<tbody>{body}</tbody></table>" + "".join(f'<p class="fn">{esc(n)}</p>' for n in notes))
        parts += [f'<div class="warning">{esc(w)}</div>' for w in it["warnings"]]
        parts.append("</section>")
    doc = (f'<!doctype html><html><head><meta charset="utf-8"><title>{esc(title)}</title><style>\n{_HTML_CSS}\n</style></head>'
           f"<body><h1>{esc(title)}</h1>\n" + "\n".join(parts) + "\n</body></html>\n")
    return doc.encode("utf-8")


def export_results(title: str | None, items: Any, fmt: str, name: str | None = None) -> Exported:
    fmt = str(fmt or "").lower()
    if fmt not in RESULT_FORMATS:
        raise AnalysisError(f"Unsupported results format: {fmt or '(none)'}. Choose one of: {', '.join(RESULT_FORMATS)}.")
    title = str(title or "").strip() or "Results"
    parsed = _items(items)
    writer = {"docx": _results_docx, "xlsx": _results_xlsx, "md": _results_md, "html": _results_html}[fmt]
    return Exported(writer(title, parsed), f"{safe_name(name or title, 'Results')}.{fmt}", MIME[fmt])


# ============================================================ NATIVE CHARTS
@dataclass
class SeriesModel:
    name: str
    values: list                       # Y values (None = missing)
    x: list | None = None              # scatter charts only
    plus: list | None = None           # error-bar distances above / below (None = no bar at that point)
    minus: list | None = None
    color: str = "3B6FE0"
    point_colors: list | None = None   # one colour per category (single-series bars, pies)
    markers: bool = True
    line: bool = False
    smooth: bool = False


@dataclass
class ChartModel:
    """What a native chart shows, independent of PowerPoint / Excel."""
    kind: str                          # bar | line | scatter | pie
    series: list[SeriesModel]
    categories: list[str] = field(default_factory=list)
    title: str = ""
    x_title: str = ""
    y_title: str = ""
    legend: str | None = None          # None | r | t | b | l
    stacked: str | None = None         # None | "stacked" | "percent"
    horizontal: bool = False
    overlap: int | None = None
    hole: float = 0.0
    log_x: int | None = None           # logarithm base
    log_y: int | None = None
    x_range: tuple = (None, None)
    y_range: tuple = (None, None)
    grid_y: bool = False
    font: str = ""
    category_label: str = "Category"
    error_label: str = ""              # "SD", "SEM" … ("" = no error bars)
    center_label: str = "Value"

    @property
    def has_error_bars(self) -> bool:
        return any(s.plus or s.minus for s in self.series)


def _colors(o: dict) -> dict[str, str]:
    return {str(n): _hex(c) for n, c in zip(o.get("_color_names") or [], o.get("_color_values") or [])}


def _err(center: Any, lo: Any, hi: Any) -> tuple[float | None, float | None]:
    c, l, h = _num(center), _num(lo), _num(hi)
    if c is None:
        return None, None
    return (max(h - c, 0.0) if h is not None else None), (max(c - l, 0.0) if l is not None else None)


def _clean_err(s: SeriesModel) -> SeriesModel:
    if s.plus is not None and not any(v is not None for v in (s.plus or []) + (s.minus or [])):
        s.plus = s.minus = None
    return s


def _log_base(scale: Any) -> int | None:
    return {"log10": 10, "log2": 2}.get(str(scale))


def _base_model(kind: str, payload: dict, **kw) -> ChartModel:
    o, c = payload["options"], payload["computed"]
    labels = o.get("_labels") or {}
    pos = str(o.get("legend_position") or "auto")
    legend = None if pos == "none" else {"top": "t", "bottom": "b", "left": "l"}.get(pos, "r")
    theme = o.get("_theme") or {}
    error = str(c.get("error") or "none")
    return ChartModel(kind=kind, series=[], title=labels.get("title") or "", x_title=labels.get("x") or "",
                      y_title=labels.get("y") or "", legend=legend, grid_y=theme.get("grid") in ("y", "both"),
                      font=str((o.get("_fonts") or {}).get("family") or ""),
                      y_range=(_num(o.get("y_min")), _num(o.get("y_max"))),
                      log_y=_log_base(o.get("y_scale")),
                      error_label=_compute.ERROR_LABEL.get(error, "") if error != "none" else "",
                      center_label=_compute.CENTER_LABEL.get(str(c.get("center") or ""), "Value"), **kw)


def _model_column_bar(p: dict) -> ChartModel:
    o, sm = p["options"], p["frames"]["summary"]
    m = _base_model("bar", p, horizontal=bool(o.get("flip")), category_label=(o.get("_labels") or {}).get("x") or "Group")
    col = _colors(o)
    m.categories = [str(g) for g in sm["group"]]
    errs = [_err(c, l, h) for c, l, h in zip(sm["center"], sm["lo"], sm["hi"])]
    m.series = [_clean_err(SeriesModel(name=m.center_label, values=[_num(v) for v in sm["center"]],
                                       plus=[e[0] for e in errs], minus=[e[1] for e in errs],
                                       color=col.get(m.categories[0], "3B6FE0") if m.categories else "3B6FE0",
                                       point_colors=[col.get(g, "3B6FE0") for g in m.categories]))]
    m.legend = None
    return m


def _grid_series(m: ChartModel, sm: pd.DataFrame, xs: list[str], gs: list[str], col: dict, value: str = "center",
                 errors: bool = True, **kw) -> None:
    cell = {(str(r.x), str(r.group)): r for r in sm.itertuples(index=False)}
    m.categories = xs
    for g in gs:
        recs = [cell.get((x, g)) for x in xs]
        vals = [None if r is None else _num(getattr(r, value)) for r in recs]
        s = SeriesModel(name=g, values=vals, color=col.get(g, "3B6FE0"), **kw)
        if errors:
            errs = [(None, None) if r is None else _err(r.center, r.lo, r.hi) for r in recs]
            s.plus, s.minus = [e[0] for e in errs], [e[1] for e in errs]
            _clean_err(s)
        m.series.append(s)
    if len(gs) < 2:
        m.legend = None


def _model_grouped_bar(p: dict) -> ChartModel:
    o, c = p["options"], p["computed"]
    stacked = "stacked" if o.get("position") == "stack" else None
    m = _base_model("bar", p, horizontal=bool(o.get("flip")), stacked=stacked,
                    category_label=(o.get("_labels") or {}).get("x") or "Category")
    _grid_series(m, p["frames"]["summary"], list(c["x_levels"]), list(c["groups"]), _colors(o))
    return m


def _model_interaction_line(p: dict) -> ChartModel:
    o, c = p["options"], p["computed"]
    m = _base_model("line", p, category_label=(o.get("_labels") or {}).get("x") or "Category")
    _grid_series(m, p["frames"]["summary"], list(c["x_levels"]), list(c["groups"]), _colors(o), line=True)
    return m


def _model_count_bar(p: dict) -> ChartModel:
    o, c, tab = p["options"], p["computed"], p["frames"]["counts"]
    pos = c.get("position")
    value = "pct" if c.get("value") == "pct" else "count"
    m = _base_model("bar", p, horizontal=bool(o.get("flip")),
                    stacked={"stack": "stacked", "fill": "percent"}.get(pos),
                    category_label=(o.get("_labels") or {}).get("x") or "Category")
    m.error_label, m.center_label = "", "Percent" if value == "pct" else "Count"
    col = _colors(o)
    if c.get("has_group"):
        _grid_series(m, tab, list(c["x_levels"]), list(c["groups"]), col, value=value, errors=False)
    else:
        by = {str(r.x): _num(getattr(r, value)) for r in tab.itertuples(index=False)}
        m.categories = list(c["x_levels"])
        m.series = [SeriesModel(name=m.center_label, values=[by.get(x) for x in m.categories],
                                color=col.get(m.categories[0], "3B6FE0") if m.categories else "3B6FE0",
                                point_colors=[col.get(x, "3B6FE0") for x in m.categories])]
        m.legend = None
    return m


def _model_waterfall(p: dict) -> ChartModel:
    o, c, df = p["options"], p["computed"], p["frames"]["main"]
    m = _base_model("bar", p, category_label="Label")
    m.error_label, m.center_label = "", (o.get("_labels") or {}).get("y") or "Value"
    col = _colors(o)
    m.categories = [str(l) for l in df["label"]]
    values, groups = [_num(v) for v in df["value"]], [str(g) for g in df["group"]]
    if c.get("has_group"):
        for g in c["groups"]:
            m.series.append(SeriesModel(name=str(g), values=[v if gg == str(g) else None for v, gg in zip(values, groups)],
                                        color=col.get(str(g), "3B6FE0")))
        m.overlap = 100
    else:
        m.series = [SeriesModel(name=m.center_label, values=values, color=col.get(groups[0], "3B6FE0") if groups else "3B6FE0")]
        m.legend = None
    return m


def _model_pie(p: dict) -> ChartModel:
    o, df = p["options"], p["frames"]["slices"]
    m = _base_model("pie", p, hole=float(o.get("hole") or 0), category_label="Slice")
    m.error_label, m.center_label = "", "Value"
    col = _colors(o)
    m.categories = [str(l) for l in df["label"]]
    m.series = [SeriesModel(name="Value", values=[_num(v) for v in df["value"]],
                            point_colors=[col.get(l, "3B6FE0") for l in m.categories])]
    return m


def _model_xy(p: dict) -> ChartModel:
    o, c, f = p["options"], p["computed"], p["frames"]
    m = _base_model("scatter", p, category_label=(o.get("_labels") or {}).get("x") or "X")
    m.log_x = _log_base(o.get("x_scale"))
    m.x_range = (_num(o.get("x_min")), _num(o.get("x_max")))
    col = _colors(o)
    mode = c.get("mode") or "points"
    connect = o.get("connect") in ("line", "step")
    show_points = o.get("show_points", True) is not False
    series = [str(s) for s in c.get("series") or []]
    main, sm, fit = f["main"], f.get("summary"), f.get("fit")
    if mode not in ("summary", "both") or sm is None:
        m.error_label = ""
    for g in series:
        color = col.get(g, "3B6FE0")
        if mode in ("points", "both") or sm is None:
            sub = main[main["group"].astype(str) == g].sort_values("x", kind="stable")
            m.series.append(SeriesModel(name=g if mode != "both" else f"{g} (points)", x=[_num(v) for v in sub["x"]],
                                        values=[_num(v) for v in sub["y"]], color=color,
                                        markers=show_points or not connect, line=connect and mode == "points"))
        if mode in ("summary", "both") and sm is not None:
            sub = sm[sm["group"].astype(str) == g].sort_values("x", kind="stable")
            errs = [_err(cc, l, h) for cc, l, h in zip(sub["center"], sub["lo"], sub["hi"])]
            m.series.append(_clean_err(SeriesModel(
                name=g if mode == "summary" else f"{g} ({m.center_label.lower()})", x=[_num(v) for v in sub["x"]],
                values=[_num(v) for v in sub["center"]], plus=[e[0] for e in errs], minus=[e[1] for e in errs],
                color=color, markers=True, line=connect)))
        if fit is not None:
            sub = fit[fit["group"].astype(str) == g].sort_values("x", kind="stable")
            if len(sub):
                m.series.append(SeriesModel(name=f"{g} (fit)", x=[_num(v) for v in sub["x"]],
                                            values=[_num(v) for v in sub["y"]], color=color, markers=False,
                                            line=True, smooth=True))
    # Longest series first (stable): fitted curves end up underneath the points, and LibreOffice
    # Impress drops a scatter series that comes before a longer one.
    m.series.sort(key=lambda s: -len(s.values))
    if len(m.series) < 2:
        m.legend = None
    return m


_MODELS = {"column_bar": _model_column_bar, "grouped_bar": _model_grouped_bar, "count_bar": _model_count_bar,
           "waterfall": _model_waterfall, "xy": _model_xy, "pie": _model_pie, "interaction_line": _model_interaction_line}


def chart_model(payload: dict) -> tuple[ChartModel | None, str]:
    """The native-chart description of a graph, or ``(None, reason)``."""
    build = _MODELS.get(payload.get("type"))
    if build is None:
        return None, "this graph type has no native chart equivalent, so it is included as a picture"
    if payload["computed"].get("facets"):
        return None, "graphs split into panels are included as a picture (a native chart cannot be split into panels)"
    try:
        m = build(payload)
    except Exception as exc:                    # a picture is always available; never fail the export for this
        return None, f"the native chart could not be built ({type(exc).__name__}: {exc})"
    if not m.series or not any(v is not None for s in m.series for v in s.values):
        return None, "there are no values for a native chart"
    if m.kind != "scatter" and len(m.categories) * len(m.series) > 20000:
        return None, "there are too many values for a native chart"
    return m, ""


def _graph_notes(spec: dict, payload: dict, meta: dict) -> list[str]:
    """Plain-language description of a graph for speaker notes / README."""
    d = GRAPHS.get(spec.get("type", ""))
    o, c, frames = payload["options"], payload["computed"], payload["frames"]
    lines = [f"{d.name if d else payload['type']} ({spec.get('type')}), drawn with the "
             f"{spec.get('engine') or 'matplotlib'} engine."]
    used = []
    for od in (d.options if d else []):
        if od.get("type") in ("variable", "variables"):
            v = o.get(od["name"])
            v = [v] if isinstance(v, str) else list(v or [])
            if v and _option_visible(od, o):
                used.append(f"{od.get('label') or od['name']}: {', '.join(str(x) for x in v)}")
    if used:
        lines.append("Table columns used — " + "; ".join(used) + ".")
    center, error = str(c.get("center") or ""), str(c.get("error") or "")
    sm = frames.get("summary")
    if center in _compute.CENTER_LABEL and sm is not None:
        lab = _compute.ERROR_LABEL.get(error, "")
        lines.append(f"Summary shown: {_compute.CENTER_LABEL[center].lower()}"
                     + (f"; error bars show the {lab}." if lab else "; no error bars."))
    if sm is not None and "n" in sm.columns and len(sm) <= 60:
        keys = [k for k in ("x", "group") if k in sm.columns]
        if keys:
            parts = [" / ".join(fmt_num(r[k]) if isinstance(r[k], float) else str(r[k]) for k in keys) + f" = {int(r['n'])}"
                     for _, r in sm.iterrows() if _num(r["n"]) is not None]
            lines.append("n per group: " + ", ".join(parts) + ".")
    for b in (c.get("brackets") or [])[:20]:
        if b.get("p") is not None:
            where = f" (at {b['x']})" if b.get("x") is not None else ""
            lines.append(f"Comparison {b.get('g1')} vs {b.get('g2')}{where}: P {fmt_p(b['p']) if fmt_p(b['p'])[0] in '<>' else '= ' + fmt_p(b['p'])}.")
    for ft in c.get("fits") or []:
        if isinstance(ft, dict) and ft.get("label"):
            lines.append(f"Fitted curve, {ft.get('group')}: {ft['label']}.")
    lines += [f"Note: {w}" for w in meta.get("warnings") or []]
    return lines


def _option_visible(od: dict, o: dict) -> bool:
    vis = od.get("visible")
    if not isinstance(vis, dict):
        return True
    for k, want in vis.items():
        have = o.get(k)
        if (have not in want) if isinstance(want, (list, tuple)) else (have != want):
            return False
    return True


# ---- PowerPoint -------------------------------------------------------------
_EMU = 914400
SLIDE_SIZES = {"16:9": (13.333, 7.5), "4:3": (10.0, 7.5), "16:10": (10.0, 6.25)}


def _png_size(png: bytes) -> tuple[int, int]:
    from PIL import Image
    return Image.open(io.BytesIO(png)).size


class _Deck:
    """A PowerPoint file built slide by slide (python-pptx)."""

    def __init__(self, slide: str | tuple = "16:9"):
        self.pptx = _require("pptx", "PowerPoint export")
        self.W, self.H = slide if isinstance(slide, tuple) else SLIDE_SIZES.get(str(slide or "16:9"), SLIDE_SIZES["16:9"])
        self.prs = self.pptx.Presentation()
        self.prs.slide_width, self.prs.slide_height = self._emu(self.W), self._emu(self.H)
        self.prs.core_properties.author = "Analysis UI"

    @staticmethod
    def _emu(inches: float) -> int:
        return int(round(inches * _EMU))

    def _rgb(self, color: str):
        from pptx.dml.color import RGBColor
        return RGBColor.from_string(_hex("#" + color if re.fullmatch(r"[0-9A-Fa-f]{6}", str(color)) else color))

    def _notes(self, slide, lines: list[str]) -> None:
        if lines:
            slide.notes_slide.notes_text_frame.text = "\n".join(lines)

    def _title_slide(self, title: str):
        """A "Title Only" slide; the placeholder is positioned for this slide size."""
        slide = self.prs.slides.add_slide(self.prs.slide_layouts[5])
        ph = slide.shapes.title
        ph.left, ph.top, ph.width, ph.height = (self._emu(v) for v in (0.5, 0.25, self.W - 1.0, 0.9))
        if title:
            ph.text_frame.text = title
            from pptx.util import Pt
            for par in ph.text_frame.paragraphs:
                for run in par.runs:
                    run.font.size = Pt(28)
        return slide

    def picture_slide(self, png: bytes, title: str = "", notes: list[str] | None = None, name: str = "Graph"):
        """The graph as a picture, centred and scaled to fit under the title."""
        slide = self._title_slide(title)
        left, top, right, bottom = 0.4, 1.25, self.W - 0.4, self.H - 0.35
        pw, ph = _png_size(png)
        scale = min((right - left) / pw, (bottom - top) / ph)
        w, h = pw * scale, ph * scale
        pic = slide.shapes.add_picture(io.BytesIO(png), self._emu(left + (right - left - w) / 2),
                                       self._emu(top + (bottom - top - h) / 2), self._emu(w), self._emu(h))
        pic.name = name
        self._notes(slide, notes or [])
        return slide

    def picture_area(self) -> tuple[float, float]:
        return self.W - 0.8, self.H - 1.6

    # -- native chart
    def chart_slide(self, m: ChartModel, notes: list[str] | None = None):
        from pptx.chart.data import CategoryChartData, XyChartData
        from pptx.enum.chart import XL_CHART_TYPE as T
        from pptx.enum.chart import XL_LEGEND_POSITION, XL_MARKER_STYLE
        from pptx.util import Pt
        slide = self.prs.slides.add_slide(self.prs.slide_layouts[6])
        if m.kind == "scatter":
            data = XyChartData()
            for s in m.series:
                ser = data.add_series(s.name)
                for x, y in zip(s.x or [], s.values):
                    if x is not None and y is not None:
                        ser.add_data_point(x, y)
            ctype = T.XY_SCATTER_LINES
        else:
            data = CategoryChartData()
            data.categories = m.categories
            for s in m.series:
                data.add_series(s.name, s.values)
            if m.kind == "pie":
                ctype = T.DOUGHNUT if m.hole > 0 else T.PIE
            elif m.kind == "line":
                ctype = T.LINE_MARKERS
            else:
                ctype = {(False, None): T.COLUMN_CLUSTERED, (False, "stacked"): T.COLUMN_STACKED,
                         (False, "percent"): T.COLUMN_STACKED_100, (True, None): T.BAR_CLUSTERED,
                         (True, "stacked"): T.BAR_STACKED, (True, "percent"): T.BAR_STACKED_100}[(m.horizontal, m.stacked)]
        mx, my = 0.6, 0.45
        frame = slide.shapes.add_chart(ctype, self._emu(mx), self._emu(my), self._emu(self.W - 2 * mx),
                                       self._emu(self.H - 2 * my), data)
        frame.name = "Editable chart"
        chart = frame.chart
        chart.font.size = Pt(14)
        if m.font:
            chart.font.name = m.font
        chart.has_title = bool(m.title)
        if m.title:
            chart.chart_title.text_frame.text = m.title
        chart.has_legend = m.legend is not None
        if m.legend is not None:
            chart.legend.position = {"r": XL_LEGEND_POSITION.RIGHT, "t": XL_LEGEND_POSITION.TOP,
                                     "b": XL_LEGEND_POSITION.BOTTOM, "l": XL_LEGEND_POSITION.LEFT}[m.legend]
            chart.legend.include_in_layout = False
        plot = chart.plots[0]
        if m.kind in ("bar", "pie"):
            plot.vary_by_categories = m.kind == "pie"        # a pie's legend lists its slices
        if m.kind == "bar":
            plot.gap_width = 60
            if m.overlap is not None and not m.stacked:
                plot.overlap = m.overlap
        if m.kind == "pie" and m.hole > 0:
            self._hole(plot, m.hole)
        if m.kind != "pie":
            if m.kind == "bar" and m.horizontal:
                # a horizontal bar chart lists categories bottom-up; keep the graph's top-down order
                from pptx.enum.chart import XL_AXIS_CROSSES
                chart.category_axis.reverse_order = True
                chart.category_axis.crosses = XL_AXIS_CROSSES.MAXIMUM      # keeps the value axis at the bottom
            if m.kind != "scatter":
                from pptx.enum.chart import XL_TICK_LABEL_POSITION
                chart.category_axis.tick_label_position = XL_TICK_LABEL_POSITION.LOW      # below negative bars
            for axis, text in ((chart.category_axis, m.x_title), (chart.value_axis, m.y_title)):
                axis.has_title = bool(text)
                if text:
                    axis.axis_title.text_frame.text = text
                axis.format.line.color.rgb = self._rgb("222222")
            chart.value_axis.has_major_gridlines = m.grid_y
            lo, hi = m.y_range
            if lo is not None:
                chart.value_axis.minimum_scale = lo
            if hi is not None:
                chart.value_axis.maximum_scale = hi
            if m.kind == "scatter":
                chart.category_axis.has_major_gridlines = False
                lo, hi = m.x_range
                if lo is not None:
                    chart.category_axis.minimum_scale = lo
                if hi is not None:
                    chart.category_axis.maximum_scale = hi
                self._log_axis(chart.category_axis, m.log_x)
            self._log_axis(chart.value_axis, m.log_y)
        for s, ser in zip(m.series, plot.series):
            color = self._rgb(s.color)
            if m.kind in ("bar", "pie"):
                if s.point_colors:
                    for i, pc in enumerate(s.point_colors):
                        fill = ser.points[i].format.fill
                        fill.solid()
                        fill.fore_color.rgb = self._rgb(pc)
                else:
                    ser.format.fill.solid()
                    ser.format.fill.fore_color.rgb = color
            else:
                if s.line:
                    ser.format.line.color.rgb = color
                    ser.format.line.width = Pt(2)
                else:
                    ser.format.line.fill.background()
                self._smooth(ser, s.smooth)
                if s.markers:
                    ser.marker.style = XL_MARKER_STYLE.CIRCLE
                    ser.marker.size = 7
                    ser.marker.format.fill.solid()
                    ser.marker.format.fill.fore_color.rgb = color
                    ser.marker.format.line.color.rgb = color
                else:
                    ser.marker.style = XL_MARKER_STYLE.NONE
            if s.plus is not None or s.minus is not None:
                points = [i for i, (x, y) in enumerate(zip(s.x, s.values)) if x is not None and y is not None] \
                    if m.kind == "scatter" else list(range(len(s.values)))
                self._error_bars(ser, [(s.plus or [None] * len(s.values))[i] for i in points],
                                 [(s.minus or [None] * len(s.values))[i] for i in points],
                                 direction="y" if m.kind in ("scatter", "line") else None)
        self._notes(slide, notes or [])
        return slide

    @staticmethod
    def _smooth(series, smooth: bool) -> None:
        from pptx.oxml import parse_xml
        from pptx.oxml.ns import nsdecls, qn
        ser = series._element
        el = ser.find(qn("c:smooth"))
        if el is None:
            el = parse_xml(f'<c:smooth {nsdecls("c")}/>')
            ext = ser.find(qn("c:extLst"))
            ext.addprevious(el) if ext is not None else ser.append(el)
        el.set("val", "1" if smooth else "0")

    @staticmethod
    def _hole(plot, hole: float) -> None:
        from pptx.oxml.ns import qn
        el = plot._element.find(qn("c:holeSize"))
        if el is not None:
            el.set("val", str(int(min(max(round(hole * 100), 10), 90))))

    @staticmethod
    def _log_axis(axis, base: int | None) -> None:
        if not base:
            return
        from pptx.oxml import parse_xml
        from pptx.oxml.ns import nsdecls, qn
        scaling = axis._element.find(qn("c:scaling"))
        if scaling is not None and scaling.find(qn("c:logBase")) is None:
            scaling.insert(0, parse_xml(f'<c:logBase {nsdecls("c")} val="{int(base)}"/>'))

    @staticmethod
    def _error_bars(series, plus: list, minus: list, direction: str | None) -> None:
        """Custom error bars (``c:errBars`` with literal plus / minus distances).
        python-pptx has no API for these, so the element is built by hand and
        placed where the chart schema wants it: after any ``c:dPt`` /
        ``c:dLbls`` / ``c:trendline`` and before the category / value data."""
        from pptx.oxml import parse_xml
        from pptx.oxml.ns import nsdecls, qn

        def lit(values: list) -> str:
            pts = "".join(f'<c:pt idx="{i}"><c:v>{float(v)!r}</c:v></c:pt>' for i, v in enumerate(values) if v is not None)
            return f'<c:numLit><c:formatCode>General</c:formatCode><c:ptCount val="{len(values)}"/>{pts}</c:numLit>'
        xml = (f'<c:errBars {nsdecls("c", "a")}>'
               + (f'<c:errDir val="{direction}"/>' if direction else "")
               + '<c:errBarType val="both"/><c:errValType val="cust"/><c:noEndCap val="0"/>'
               + f"<c:plus>{lit(plus)}</c:plus><c:minus>{lit(minus)}</c:minus>"
               + '<c:spPr><a:ln w="12700" cap="flat"><a:solidFill><a:srgbClr val="222222"/></a:solidFill>'
                 '<a:round/></a:ln></c:spPr></c:errBars>')
        ser = series._element
        for old in ser.findall(qn("c:errBars")):
            ser.remove(old)
        el = parse_xml(xml)
        for tag in ("c:cat", "c:xVal", "c:val", "c:yVal", "c:shape", "c:smooth", "c:bubbleSize", "c:extLst"):
            anchor = ser.find(qn(tag))
            if anchor is not None:
                anchor.addprevious(el)
                return
        ser.append(el)

    # -- figure layout: every panel its own picture, labels and title as text boxes
    def layout_slide(self, spec: dict, dpi: int, fit: bool, notes: list[str] | None = None):
        from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
        from pptx.util import Pt
        panels, width, height, rects, title, tsize = _layouts._geometry(spec)
        if round(width * dpi) * round(height * dpi) > MAX_PIXELS:
            raise AnalysisError("This layout is too large at the chosen resolution; lower the dpi.")
        if fit:
            margin = 0.4
            scale = min((self.W - 2 * margin) / width, (self.H - 2 * margin) / height)
            ox, oy = (self.W - width * scale) / 2, (self.H - height * scale) / 2
        else:
            scale, ox, oy = self.W / width, 0.0, 0.0
        plans = _figures.plan_panels(panels, rects)
        names = _layouts.panel_labels(panels, spec.get("labels") or "A")
        pngs = _layouts._render_panels(panels, rects, "png", dpi)
        slide = self.prs.slides.add_slide(self.prs.slide_layouts[6])
        bg = spec.get("background") or "#FFFFFF"
        if not spec.get("transparent") and _hex(bg) != "FFFFFF":
            fill = slide.background.fill
            fill.solid()
            fill.fore_color.rgb = self._rgb(bg)
        ink = self._rgb(spec.get("label_color") or "#111111")
        style = spec.get("labels") or "A"
        size = min(max(float(spec.get("label_size") or 14), 4.0), 60.0)
        spots = _layouts.label_spots(panels, plans, rects, size, spec.get("label_color") or "#111111")

        def textbox(x, y, w, h, text, pt, align, name):
            box = slide.shapes.add_textbox(self._emu(x), self._emu(y), self._emu(w), self._emu(h))
            box.name = name
            tf = box.text_frame
            tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
            tf.word_wrap = False
            tf.auto_size = MSO_AUTO_SIZE.NONE
            tf.vertical_anchor = MSO_ANCHOR.TOP
            par = tf.paragraphs[0]
            par.alignment = align
            run = par.add_run()
            run.text = text
            run.font.size, run.font.bold, run.font.name = Pt(round(pt * scale, 1)), True, "Arial"
            run.font.color.rgb = ink
            return box
        def place(x, y, w, h):
            return (self._emu(ox + x * scale), self._emu(oy + y * scale), self._emu(w * scale), self._emu(h * scale))

        def flat(shp):
            """No shadow: an empty effect list, and no theme effect either (not every program honours the former)."""
            from pptx.oxml.ns import qn
            shp.shadow.inherit = False
            for ref in shp._element.iter(qn("a:effectRef")):
                ref.set("idx", "0")

        def rectangle(q, name):
            from pptx.enum.shapes import MSO_SHAPE
            shp = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, *place(q.x, q.y, q.w, q.h))
            shp.name = name
            flat(shp)
            if q.fill:
                shp.fill.solid()
                shp.fill.fore_color.rgb = self._rgb(q.fill)
            else:
                shp.fill.background()
            if q.stroke:
                shp.line.color.rgb = self._rgb(q.stroke)
                shp.line.width = Pt(q.stroke_width * scale)
            else:
                shp.line.fill.background()
            return shp

        def box_of(q):
            c = q.clip
            return (c[0], c[1], c[0] + c[2], c[1] + c[3]) if c else None

        def within(q, x0, y0, x1, y1):
            b = box_of(q)
            return b is None or (x0 >= b[0] - 1e-6 and y0 >= b[1] - 1e-6 and x1 <= b[2] + 1e-6 and y1 <= b[3] + 1e-6)

        def emu(pt):
            return (self._emu(ox + pt[0] * scale), self._emu(oy + pt[1] * scale))

        def polyline(shapes, pts, color, width):
            fb = shapes.build_freeform(*emu(pts[0]))
            fb.add_line_segments([emu(pt) for pt in pts[1:]], close=False)
            shp = fb.convert_to_shape()
            flat(shp)
            shp.fill.background()
            shp.line.color.rgb = self._rgb(color)
            shp.line.width = Pt(width * scale)
            return shp

        def outline(q, name, points):
            """The visible part of an outline that the crop cuts: PowerPoint cannot clip shapes."""
            runs = _figures.clip_outline(points, box_of(q))
            if not runs:
                return
            group = slide.shapes.add_group_shape() if len(runs) > 1 else None
            for k, run in enumerate(runs):
                shp = polyline(group.shapes if group is not None else slide.shapes, run, q.stroke, q.stroke_width)
                shp.name = f"{name} part {k + 1}" if group is not None else name
            if group is not None:
                group.name = name

        def ellipse(q, name):
            from pptx.enum.shapes import MSO_SHAPE
            if not within(q, q.x, q.y, q.x + q.w, q.y + q.h):
                return outline(q, name, _figures.ellipse_points(q))
            shp = slide.shapes.add_shape(MSO_SHAPE.OVAL, *place(q.x, q.y, q.w, q.h))
            shp.name = name
            flat(shp)
            shp.fill.background()
            shp.line.color.rgb = self._rgb(q.stroke)
            shp.line.width = Pt(q.stroke_width * scale)
            return shp

        def region(q, name):
            if not within(q, q.x, q.y, q.x + q.w, q.y + q.h):
                return outline(q, name, [(q.x, q.y), (q.x + q.w, q.y), (q.x + q.w, q.y + q.h), (q.x, q.y + q.h)])
            return rectangle(q, name)

        def line(q, name):
            """A line, an arrow (line and head grouped) or an arrowhead as editable shapes,
            cut at the picture's frame where the crop cuts them."""
            from pptx.enum.shapes import MSO_CONNECTOR
            shaft, tri = q.parts()
            b = box_of(q)
            if b and shaft:
                cut = _figures.clip_segment(shaft[:2], shaft[2:], b)
                shaft = (*cut[0], *cut[1]) if cut else None
            if b and tri:
                tri = _figures.clip_polygon(tri, b) or None
            group = slide.shapes.add_group_shape() if shaft and tri else None
            shapes = group.shapes if group is not None else slide.shapes
            made = []
            if shaft:
                con = shapes.add_connector(MSO_CONNECTOR.STRAIGHT, *emu(shaft[:2]), *emu(shaft[2:]))
                con.line.color.rgb = self._rgb(q.color)
                con.line.width = Pt(q.width * scale)
                flat(con)
                made.append(con)
            if tri:
                pts = [emu(pt) for pt in tri]
                fb = shapes.build_freeform(pts[0][0], pts[0][1])
                fb.add_line_segments(pts[1:], close=True)
                head = fb.convert_to_shape()
                head.fill.solid()
                head.fill.fore_color.rgb = self._rgb(q.color)
                head.line.fill.background()
                flat(head)
                made.append(head)
            if group is not None:
                made[0].name, made[1].name, group.name = f"{name} line", f"{name} head", name
            elif made:
                made[0].name = name

        def line_box(q, name):
            """One line of text as its own text box; the anchor point and baseline are kept."""
            w = (_figures.text_width(q.text, q.size, q.bold) * 1.12 + 4) / 72
            x = q.x - {"left": 0.0, "center": w / 2, "right": w}[q.anchor]
            top, h = q.y - q.size * 0.95 / 72, q.size * 1.3 / 72
            if q.rotate:                               # PowerPoint turns a box about its centre: keep the anchor in place
                t = math.radians(q.rotate)
                dx, dy = x + w / 2 - q.x, top + h / 2 - q.y
                cx, cy = q.x + dx * math.cos(t) + dy * math.sin(t), q.y - dx * math.sin(t) + dy * math.cos(t)
                x, top = cx - w / 2, cy - h / 2
            box = slide.shapes.add_textbox(*place(x, top, w, h))
            if q.rotate:
                box.rotation = -q.rotate
            box.name = name
            tf = box.text_frame
            tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
            tf.word_wrap = False
            tf.auto_size = MSO_AUTO_SIZE.NONE
            tf.vertical_anchor = MSO_ANCHOR.TOP
            par = tf.paragraphs[0]
            par.alignment = {"left": PP_ALIGN.LEFT, "center": PP_ALIGN.CENTER, "right": PP_ALIGN.RIGHT}[q.anchor]
            run = par.add_run()
            run.text = q.text
            run.font.size, run.font.bold, run.font.name = Pt(round(q.size * scale, 1)), bool(q.bold), "Arial"
            run.font.color.rgb = self._rgb(q.color)
            return box

        def text_panel(plan, name):
            """A text panel as one wrapping text box that can be edited as a whole."""
            t = plan.text
            rx, ry, rw, rh = plan.rect
            box = slide.shapes.add_textbox(*place(rx, ry, rw, rh))
            box.name = name
            tf = box.text_frame
            tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = self._emu(t["padding"] * scale)
            tf.word_wrap = True
            tf.auto_size = MSO_AUTO_SIZE.NONE
            tf.vertical_anchor = MSO_ANCHOR.MIDDLE if t["valign"] == "middle" else MSO_ANCHOR.TOP
            align = {"left": PP_ALIGN.LEFT, "center": PP_ALIGN.CENTER, "right": PP_ALIGN.RIGHT}[t["align"]]
            first = True
            for text, pt, bold in ([(t["title"], t["title_size"], True)] if t["title"] else []) + \
                    [(line, t["size"], False) for line in (t["body"].split("\n") if t["body"] else [])]:
                par = tf.paragraphs[0] if first else tf.add_paragraph()
                first = False
                par.alignment = align
                if bold and t["body"]:
                    par.space_after = Pt(round(t["size"] * 0.35 * scale, 1))
                run = par.add_run()
                run.text = text
                run.font.size, run.font.bold, run.font.name = Pt(round(pt * scale, 1)), bold, "Arial"
                run.font.color.rgb = self._rgb(t["color"])
            return box

        labels = []
        panel_shapes: dict[int, Any] = {}             # what a connector attached to a panel can be glued to
        for i, (png, (rx, ry, rw, rh)) in enumerate(zip(pngs, rects)):
            lab = names[i]
            who = lab or i + 1
            plan = plans[i]
            if plan is None:
                pic = slide.shapes.add_picture(io.BytesIO(png), self._emu(ox + rx * scale), self._emu(oy + ry * scale),
                                               self._emu(rw * scale), self._emu(rh * scale))
                pic.name = f"Panel {who}"
                panel_shapes[i] = pic
            elif plan.kind == "text":
                for q in plan.prims:
                    if isinstance(q, _figures.Rect):
                        rectangle(q, f"Text {who} background")
                if plan.text["title"] or plan.text["body"]:
                    panel_shapes[i] = text_panel(plan, f"Text {who}")
            elif plan.kind == "image":
                count = 0
                for q in plan.prims:
                    if q.role.startswith("annotation "):
                        count += 1
                        name = f"Annotation {who}-{count} ({q.role[11:]})"
                        if isinstance(q, _figures.Line):
                            line(q, name)
                        elif isinstance(q, _figures.Ellipse):
                            ellipse(q, name)
                        elif isinstance(q, _figures.Rect):
                            region(q, name)
                        else:
                            line_box(q, name)
                    elif isinstance(q, _figures.Line):
                        line(q, f"Marker tick {who}")
                    elif isinstance(q, _figures.Image):
                        if q.picture.vector:           # PowerPoint has no SVG pictures here: the visible part as pixels
                            buf = io.BytesIO()
                            _layouts._visible_pixels(q, max(dpi, 300)).save(buf, "PNG")
                            pic = slide.shapes.add_picture(io.BytesIO(buf.getvalue()), *place(q.x, q.y, q.w, q.h))
                        else:                          # the whole original picture, cropped the PowerPoint way
                            pic = slide.shapes.add_picture(io.BytesIO(q.picture.data), *place(q.x, q.y, q.w, q.h))
                            pic.crop_left, pic.crop_top, pic.crop_right, pic.crop_bottom = q.crop_fractions()
                            pic.left, pic.top, pic.width, pic.height = place(q.x, q.y, q.w, q.h)
                        pic.name = f"Panel {who}"
                        panel_shapes[i] = pic
                    elif isinstance(q, _figures.Rect):
                        rectangle(q, {"background": f"Panel {who} background", "border": f"Border {who}",
                                      "scale bar": f"Scale bar {who}"}.get(q.role, f"{q.role} {who}"))
                    else:
                        line_box(q, {"scale bar label": f"Scale bar label {who}", "caption": f"Caption {who}",
                                     "marker label": f"Marker {who} {q.text}", "marker unit": f"Marker unit {who}",
                                     "lane label": f"Lane {who} {q.text}"}.get(q.role, f"{q.role} {who}"))
            labels.append((lab, *spots[i]))
        for lab, rx, ry, color in labels:          # after the pictures, so the labels stay on top
            if lab:
                box = textbox(ox + (rx + 3 / 72) * scale, oy + (ry + 1 / 72) * scale, size * 1.6 / 72 * scale,
                              size * 1.3 / 72 * scale, lab, size, PP_ALIGN.LEFT, f"Label {lab}")
                box.text_frame.paragraphs[0].runs[0].font.color.rgb = self._rgb(color)
        if title:
            textbox(ox, oy + tsize * 0.15 / 72 * scale, width * scale, tsize * 1.35 / 72 * scale, title, tsize,
                    PP_ALIGN.CENTER, "Figure title")
        els = _elements.resolve(spec, width)
        if els:
            self._free_elements(slide, els, lambda x, y: (self._emu(ox + x / 72 * scale), self._emu(oy + y / 72 * scale)),
                                scale, dpi, panel_shapes)
        self._notes(slide, notes or [])
        return slide

    # -- free elements of a figure: every one its own object, above the panels
    def _free_elements(self, slide, els: list[dict], at, scale: float, dpi: int, panel_shapes: dict | None = None) -> None:
        """``at(x, y)`` turns page points into slide EMU; ``scale`` is the enlargement of the figure on the slide.
        Straight connectors are glued to the objects they are attached to, so that they follow them in PowerPoint."""
        from pptx.enum.dml import MSO_LINE
        from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
        from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
        from pptx.oxml.ns import qn
        from pptx.util import Pt
        from lxml import etree

        def length(v):
            return self._emu(v / 72 * scale)

        def flat(shp):
            shp.shadow.inherit = False
            for ref in shp._element.iter(qn("a:effectRef")):
                ref.set("idx", "0")

        def alpha(fill_owner, value):
            """Transparency of a solid fill or line colour."""
            if value >= 1:
                return
            for clr in fill_owner.iter(qn("a:srgbClr")):
                for old in clr.findall(qn("a:alpha")):
                    clr.remove(old)
                etree.SubElement(clr, qn("a:alpha")).set("val", str(int(round(value * 100000))))

        def stroke(shp, e, opacity=1.0):
            shp.line.color.rgb = self._rgb(e["stroke"])
            shp.line.width = Pt(e["width"] * scale)
            if e["dash"] != "solid":
                shp.line.dash_style = MSO_LINE.DASH if e["dash"] == "dashed" else MSO_LINE.ROUND_DOT
            ln = shp._element.find(".//" + qn("a:ln"))
            if ln is not None:
                alpha(ln, opacity)
            return ln

        def line_end(ln, where, style):
            """A native line end: ``where`` is headEnd (start of the line) or tailEnd (its end)."""
            kind = {"triangle": "triangle", "open": "arrow", "circle": "oval"}.get(style)
            if ln is None or kind is None:
                return
            for old in ln.findall(qn(f"a:{where}")):
                ln.remove(old)
            end = etree.SubElement(ln, qn(f"a:{where}"))
            end.set("type", kind)
            end.set("w", "med")
            end.set("len", "med")
            # the schema wants headEnd before tailEnd, both after the dash and join
            for name in ("headEnd", "tailEnd"):
                el = ln.find(qn(f"a:{name}"))
                if el is not None:
                    ln.remove(el)
                    ln.append(el)

        def turn(shp, e):
            if e["rotation"]:
                shp.rotation = e["rotation"]

        def flip(shp, e):
            xfrm = shp._element.find(".//" + qn("a:xfrm"))
            if xfrm is not None:
                if e.get("flip_h"):
                    xfrm.set("flipH", "1")
                if e.get("flip_v"):
                    xfrm.set("flipV", "1")

        made: dict[int, Any] = {}                       # element number -> its shape
        glue: list[tuple[Any, list]] = []               # (connector, what its ends are attached to)

        def custom(shapes, segments, turned):
            """A freeform with real curves (PowerPoint's "Edit Points" works on it). ``turned`` maps page points."""
            pts = [[turned(p) for p in seg[1:]] for seg in segments]
            pts = [[at(*p) for p in group] for group in pts]
            xs = [p[0] for group in pts for p in group]
            ys = [p[1] for group in pts for p in group]
            left, top, right, bottom = min(xs), min(ys), max(xs), max(ys)
            fb = shapes.build_freeform(left, top)
            fb.add_line_segments([(right, bottom)], close=False)
            shp = fb.convert_to_shape()
            geom = shp._element.spPr.find(qn("a:custGeom"))
            path = geom.find(qn("a:pathLst")).find(qn("a:path"))
            for child in list(path):
                path.remove(child)
            path.set("w", str(max(right - left, 1)))
            path.set("h", str(max(bottom - top, 1)))
            for seg, group in zip(segments, pts):
                tag = {"M": "a:moveTo", "L": "a:lnTo", "C": "a:cubicBezTo", "Z": "a:close"}[seg[0]]
                step = etree.SubElement(path, qn(tag))
                for x, y in group:
                    pt = etree.SubElement(step, qn("a:pt"))
                    pt.set("x", str(int(x - left)))
                    pt.set("y", str(int(y - top)))
            return shp, geom, max(right - left, 1), max(bottom - top, 1)

        def connection_sites(geom, w, h):
            """Four places a connector can hold on to, in the order a rectangle has them: top, left, bottom, right."""
            lst = geom.find(qn("a:cxnLst"))
            if lst is None:
                lst = etree.Element(qn("a:cxnLst"))
                at_index = next((i for i, c in enumerate(geom) if c.tag in (qn("a:rect"), qn("a:pathLst"))), len(geom))
                geom.insert(at_index, lst)
            for x, y, ang in ((w // 2, 0, 16200000), (0, h // 2, 10800000), (w // 2, h, 5400000), (w, h // 2, 0)):
                site = etree.SubElement(lst, qn("a:cxn"))
                site.set("ang", str(ang))
                pos = etree.SubElement(site, qn("a:pos"))
                pos.set("x", str(int(x)))
                pos.set("y", str(int(y)))

        def bars_of(shapes, e, ends, name, turned=lambda p: p):
            bars = [v for what, v in ends if what == "polyline" and len(v) == 2]
            for k, bar in enumerate(bars):
                con = shapes.add_connector(MSO_CONNECTOR.STRAIGHT, *at(*turned(bar[0])), *at(*turned(bar[1])))
                flat(con)
                stroke(con, dict(e, dash="solid"), e["opacity"])
                con.name = f"{name} bar" + (f" {k + 1}" if len(bars) > 1 else "")

        for e in els:
            who = e["n"]
            if e["kind"] == "text":
                x, y, w, h = e["box"]
                wrapped = e.get("wrap") is not None
                if not wrapped and not (e["background"] or e["border"]):     # a little room, so that PowerPoint does not wrap or clip
                    extra = e["size"] * 0.25
                    x, w = x - {"left": 0.0, "center": extra / 2, "right": extra}[e["align"]], w + extra
                cx, cy = _elements._rot((x + w / 2, y + h / 2), e["pivot"], e["rotation"])
                left, top = at(cx - w / 2, cy - h / 2)
                box = slide.shapes.add_textbox(left, top, length(w), length(h))
                made[who] = box
                box.name = f"Text {who}: {e['label']}"
                turn(box, e)
                if e["background"]:
                    box.fill.solid()
                    box.fill.fore_color.rgb = self._rgb(e["background"])
                    alpha(box._element.spPr, e["opacity"])
                if e["border"]:
                    box.line.color.rgb = self._rgb(e["border"])
                    box.line.width = Pt(e["border_width"] * scale)
                tf = box.text_frame
                tf.margin_left = tf.margin_right = length(e["padding"])
                tf.margin_top = tf.margin_bottom = length(e["padding"])
                # a text with a width is a wrapping text box of that width: PowerPoint re-flows it when it is edited
                tf.word_wrap = wrapped
                tf.auto_size = MSO_AUTO_SIZE.NONE
                tf.vertical_anchor = MSO_ANCHOR.TOP if wrapped else MSO_ANCHOR.MIDDLE
                pars: list[list[dict]] = []                      # one paragraph per typed line; wrapped lines are joined again
                for ln in e["lines"]:
                    if ln.get("soft") and pars:
                        pars[-1].append({"text": " ", "script": 0})
                        pars[-1].extend(ln["runs"])
                    else:
                        pars.append(list(ln["runs"]))
                for i, runs in enumerate(pars):
                    par = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
                    par.alignment = {"left": PP_ALIGN.LEFT, "center": PP_ALIGN.CENTER, "right": PP_ALIGN.RIGHT}[e["align"]]
                    par.line_spacing = Pt(round(e["size"] * e["spacing"] * scale, 2))
                    merged: list[dict] = []                      # PowerPoint substitutes missing glyphs itself
                    for r in runs:
                        if merged and merged[-1]["script"] == r["script"]:
                            merged[-1]["text"] += r["text"]
                        else:
                            merged.append({"text": r["text"], "script": r["script"]})
                    for r in merged or [{"text": "", "script": 0}]:
                        run = par.add_run()
                        run.text = r["text"]
                        f = run.font
                        f.size, f.bold, f.italic, f.name = Pt(round(e["size"] * scale, 1)), e["bold"], e["italic"], e["font"]
                        f.underline = True if e["underline"] else None
                        f.color.rgb = self._rgb(e["color"])
                        rpr = run._r.get_or_add_rPr()
                        if r["script"]:
                            rpr.set("baseline", "30000" if r["script"] > 0 else "-25000")
                        for tag in ("a:ea", "a:cs"):             # the same typeface for every script
                            el = etree.SubElement(rpr, qn(tag))
                            el.set("typeface", e["font"])
                        alpha(rpr, e["opacity"])
            elif e["kind"] == "icon":
                png = _elements.icon_png(e, max(dpi, 600))
                cx, cy = e["x"] + e["w"] / 2, e["y"] + e["h"] / 2
                left, top = at(cx - e["w"] / 2, cy - e["h"] / 2)
                pic = slide.shapes.add_picture(io.BytesIO(png), left, top, length(e["w"]), length(e["h"]))
                pic.name = f"Icon {who}: {e['label']}"
                made[who] = pic
                turn(pic, e)
                self._svg_blip(slide, pic, _elements.icon_svg(e))
            elif e["kind"] == "image":
                q = e["picture"]
                left, top = at(e["x"], e["y"])
                if q.vector:
                    from PIL import Image as _PIL
                    k = max(dpi, 300) * e["w"] / 72 / q.ref_w
                    im = _figures.pdf_raster(q, min(k, 12000 / max(q.ref_w, q.ref_h))) if q.pdf \
                        else _layouts._svg_raster(q, e["w"] / 72 / q.ref_w, max(dpi, 300))
                    buf = io.BytesIO()
                    im.save(buf, "PNG")
                    data = buf.getvalue()
                else:
                    data = q.data
                pic = slide.shapes.add_picture(io.BytesIO(data), left, top, length(e["w"]), length(e["h"]))
                pic.name = f"Image {who}: {e['label']}"
                made[who] = pic
                turn(pic, e)
                flip(pic, e)
                if e["opacity"] < 1:
                    blip = pic._element.find(".//" + qn("a:blip"))
                    etree.SubElement(blip, qn("a:alphaModFix")).set("amt", str(int(round(e["opacity"] * 100000))))
            elif e["shape"] in _elements.LINES:
                g = _elements.line_geometry(e)
                name = f"{e['label']} {who}"
                bars = [v for what, v in g["ends"] if what == "polyline" and len(v) == 2]       # T-bars
                group = slide.shapes.add_group_shape() if bars else None
                shapes = group.shapes if group is not None else slide.shapes
                # the full line: PowerPoint's own line ends sit on its end points
                full = dict(e, head="none", tail="none")
                pts = _elements.curve_points(_elements.line_geometry(full)["path"])
                if len(pts) == 2:
                    shp = shapes.add_connector(MSO_CONNECTOR.STRAIGHT, *at(*pts[0]), *at(*pts[1]))
                    if e.get("bind"):
                        glue.append((shp, e["bind"]))
                else:
                    fb = shapes.build_freeform(*at(*pts[0]))
                    fb.add_line_segments([at(*pt) for pt in pts[1:]], close=False)
                    shp = fb.convert_to_shape()
                    shp.fill.background()
                flat(shp)
                ln = stroke(shp, e, e["opacity"])
                line_end(ln, "tailEnd", e["head"])
                line_end(ln, "headEnd", e["tail"])
                shp.name = f"{name} line" if group is not None else name
                for k, bar in enumerate(bars):
                    con = shapes.add_connector(MSO_CONNECTOR.STRAIGHT, *at(*bar[0]), *at(*bar[1]))
                    flat(con)
                    stroke(con, dict(e, dash="solid"), e["opacity"])
                    con.name = f"{name} bar" + (f" {k + 1}" if len(bars) > 1 else "")
                if group is not None:
                    group.name = name
            elif e["shape"] == _elements.PATH:
                centre = (e["x"] + e["w"] / 2, e["y"] + e["h"] / 2)

                def turned(p, c=centre, deg=e["rotation"]):
                    return _elements._rot(p, c, deg)
                name = f"{e['label']} {who}"
                g = _elements.path_geometry(e, trim=False)
                bars = any(what == "polyline" and len(v) == 2 for what, v in g["ends"])
                group = slide.shapes.add_group_shape() if bars else None
                shapes = group.shapes if group is not None else slide.shapes
                shp, geom, w, h = custom(shapes, g["segments"], turned)
                flat(shp)
                if e["fill"]:
                    shp.fill.solid()
                    shp.fill.fore_color.rgb = self._rgb(e["fill"])
                    fill = shp._element.spPr.find(qn("a:solidFill"))
                    if fill is not None:
                        alpha(fill, e["fill_opacity"] * e["opacity"])
                else:
                    shp.fill.background()
                ln = stroke(shp, e, e["opacity"])
                line_end(ln, "tailEnd", e["head"])
                line_end(ln, "headEnd", e["tail"])
                shp.name = f"{name} line" if group is not None else name
                connection_sites(geom, w, h)
                bars_of(shapes, e, g["ends"], name, turned)
                if group is not None:
                    group.name = name
                made[who] = shp
            else:
                auto = {"rect": MSO_SHAPE.RECTANGLE, "roundrect": MSO_SHAPE.ROUNDED_RECTANGLE, "ellipse": MSO_SHAPE.OVAL,
                        "bracket": MSO_SHAPE.LEFT_BRACKET, "brace": MSO_SHAPE.LEFT_BRACE}[e["shape"]]
                left, top = at(e["x"], e["y"])
                shp = slide.shapes.add_shape(auto, left, top, length(e["w"]), length(e["h"]))
                shp.name = f"{e['label']} {who}"
                flat(shp)
                if e["shape"] == "roundrect":
                    short = min(e["w"], e["h"])
                    shp.adjustments[0] = min(0.5, e["radius"] / short) if short > 0 else 0.0
                if e["fill"]:
                    shp.fill.solid()
                    shp.fill.fore_color.rgb = self._rgb(e["fill"])
                    fill = shp._element.spPr.find(qn("a:solidFill"))
                    if fill is not None:
                        alpha(fill, e["fill_opacity"] * e["opacity"])
                else:
                    shp.fill.background()
                stroke(shp, e, e["opacity"])
                turn(shp, e)
                flip(shp, e)
                if e["shape"] not in ("bracket", "brace"):
                    made[who] = shp

        for con, bind in glue:
            for tag, end in zip(("a:stCxn", "a:endCxn"), bind):
                if not end or end["side"] == "center":
                    continue
                shp = made.get(end["n"]) if "n" in end else (panel_shapes or {}).get(end["panel"])
                if shp is None:
                    continue
                side, target = end["side"], end["target"]
                if target["flip_h"]:
                    side = {"left": "right", "right": "left"}.get(side, side)
                if target["flip_v"]:
                    side = {"top": "bottom", "bottom": "top"}.get(side, side)
                site = {"top": 0, "left": 1, "bottom": 2, "right": 3}[side] * (2 if target["ellipse"] else 1)
                holder = con._element.find(qn("p:nvCxnSpPr")).find(qn("p:cNvCxnSpPr"))
                link = etree.SubElement(holder, qn(tag))
                link.set("id", str(shp.shape_id))
                link.set("idx", str(site))

    def _svg_blip(self, slide, pic, svg: bytes) -> None:
        """Attach the SVG original to a PNG picture (PowerPoint 2016 and later show the SVG, which can be
        converted to shapes there; other programs use the PNG)."""
        try:
            from lxml import etree
            from pptx.opc.constants import RELATIONSHIP_TYPE as RT
            from pptx.opc.package import Part
            from pptx.opc.packuri import PackURI
            from pptx.oxml.ns import qn
            n = self._svg_count = getattr(self, "_svg_count", 0) + 1
            part = Part(PackURI(f"/ppt/media/icon{n}.svg"), "image/svg+xml", slide.part.package, svg)
            rid = slide.part.relate_to(part, RT.IMAGE)
            blip = pic._element.find(".//" + qn("a:blip"))
            ext_lst = etree.SubElement(blip, qn("a:extLst"))
            ext = etree.SubElement(ext_lst, qn("a:ext"))
            ext.set("uri", "{96DAC541-7B7A-43D3-8B79-37D633B846F1}")
            ns = "http://schemas.microsoft.com/office/drawing/2016/SVG/main"
            svg_blip = etree.SubElement(ext, f"{{{ns}}}svgBlip", nsmap={"asvg": ns})
            svg_blip.set(qn("r:embed"), rid)
        except Exception:       # the PNG alone is a complete picture
            pass

    def save(self) -> bytes:
        buf = io.BytesIO()
        self.prs.save(buf)
        return buf.getvalue()


def _graph_png(spec: dict, data: dict | None, dpi: int, area: tuple[float, float] | None = None) -> tuple[bytes, dict]:
    """PNG of a graph. With ``area`` (inches available on a slide) the
    resolution is raised when the picture will be enlarged, so that it stays
    sharp at its size on the slide."""
    payload, _ = build_payload(spec, data)
    o = payload["options"]
    w, h = float(o.get("width") or 5), float(o.get("height") or 4)
    if area:
        scale = min(area[0] / w, area[1] / h)
        if scale > 1:
            dpi = int(min(dpi * scale, max(dpi, 600)))
    while w * dpi * h * dpi > MAX_PIXELS and dpi > 72:
        dpi = max(72, dpi // 2)
    return render_graph(spec, data, fmt="png", dpi=dpi)


def _layout_notes(spec: dict) -> list[str]:
    panels = spec.get("panels") or []
    style = spec.get("labels") or "A"
    lines = ["Figure layout: every panel is a separate picture; the panel labels and the title are text boxes, "
             "so panels can be moved, resized or replaced."]
    try:
        names = _layouts.panel_labels(panels, style)
    except AnalysisError:
        return lines
    for i, p in enumerate(panels):
        kind = _figures.panel_kind(p)
        who = names[i] or i + 1
        if kind == "graph":
            g = p.get("graph") or {}
            d = GRAPHS.get(g.get("type", ""))
            lines.append(f"Panel {who}: {d.name if d else g.get('type')} "
                         f"({g.get('engine') or 'matplotlib'} engine).")
        elif kind == "image":
            lines.append(f"Panel {who}: image. The picture is cropped with PowerPoint's own crop (Picture Format → "
                         "Crop shows the rest); scale bar, its label and the caption are separate shapes — keep the "
                         "scale bar grouped with the picture when you resize it."
                         + (" Arrows, lines, regions and text on the image are separate shapes too (an arrow is a "
                            "group of a line and its head). Where the crop cuts a shape, only its visible part "
                            "is drawn (as a freeform line); text is never cut."
                            if (p.get("image") or {}).get("annotations") else "")
                         + (" Marker and lane labels are separate text boxes."
                            if (p.get("image") or {}).get("markers") or (p.get("image") or {}).get("lanes") else ""))
        elif kind == "text":
            lines.append(f"Panel {who}: text box.")
    for n in _adjust.figure_notes(spec):
        lines.append(f"Display settings of {n['panel']}: {n['text']}.")
    if spec.get("elements"):
        if any(isinstance(e, dict) and e.get("kind") == "text" and e.get("w") for e in spec["elements"]):
            lines.append("Text with a set width is a wrapping text box of that width. PowerPoint breaks the lines itself, "
                         "with the fonts of the computer it runs on, so a line can end one word earlier or later than in "
                         "the PDF, SVG and image exports.")
        lines.append("Free elements: every text is an editable text box in its own font; lines, arrows, rectangles, "
                     "ellipses, brackets and braces are PowerPoint shapes (an inhibition arrow is a group of a line "
                     "and its bar), polygons, curves and drawings are freeform shapes (Edit Points); icons are pictures that carry their SVG drawing (PowerPoint 2016 or later: "
                     "Graphics Format → Convert to Shape makes them editable).")
        if any(isinstance(e, dict) and (e.get("from") or e.get("to")) for e in spec["elements"]):
            lines.append("Straight attached lines and arrows are PowerPoint connectors glued to their shapes, so they "
                         "follow when a shape is moved there. Curved attached arrows are drawn shapes: move them by hand.")
    return lines


def _graph_pptx(spec: dict, data: dict | None, dpi: int, options: dict) -> bytes:
    deck = _Deck(options.get("slide") or "16:9")
    payload, meta = build_payload(spec, data)
    title = (payload["options"].get("_labels") or {}).get("title") or ""
    notes = _graph_notes(spec, payload, meta)
    png, _ = _graph_png(spec, data, dpi, deck.picture_area())
    want_native = options.get("native_chart", True) is not False
    model, reason = chart_model(payload) if want_native else (None, "")
    extra = []
    if want_native:
        extra = (["The next slide holds the same graph as a native PowerPoint chart: right-click it and choose "
                  "“Edit Data” to change the numbers, or restyle it like any chart."] if model
                 else [f"No editable chart slide: {reason}."])
    deck.picture_slide(png, title, ["Picture of the graph (" + notes[0] + ")", *notes[1:], *extra])
    if model:
        deck.chart_slide(model, _chart_notes(model, notes))
    return deck.save()


def _chart_notes(m: ChartModel, notes: list[str]) -> list[str]:
    out = ["Native, editable chart built from the plotted numbers (right-click → Edit Data).", *notes]
    if m.has_error_bars:
        out.append(f"Error bars are custom values ({m.error_label or 'error'}) stored in the chart: "
                   f"Format Error Bars → Custom → Specify Value to change them.")
    elif m.error_label:
        out.append("This chart has no error bars.")
    out.append("Significance brackets, individual data points on bar charts, confidence bands and annotations "
               "are not part of the native chart; see the picture slide.")
    return out


# ---- Excel workbook with a native chart --------------------------------------
_FRAME_SHEETS = {"main": "Data", "summary": "Summary", "fit": "Fit curve", "counts": "Counts", "slices": "Slices",
                 "bins": "Bins", "density": "Density", "curve": "Survival curve", "censor": "Censored",
                 "risk": "Numbers at risk", "cells": "Cells"}


def _tidy_frame(key: str, df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    if key == "summary":
        out = out.rename(columns={"lo": "lower", "hi": "upper"})
    return out


def _chart_data_sheet(ws, m: ChartModel) -> list[dict]:
    """Write the numbers the chart plots in chart-friendly (wide) form and
    return, per series, the cell positions: ``{"x": col, "y": col, "plus":
    col, "minus": col, "n": rows}`` (1-based columns; header in row 1)."""
    from openpyxl.styles import Font
    from openpyxl.utils import get_column_letter
    bold = Font(bold=True)
    layout, col = [], 1

    def write(header: str, values: list) -> int:
        nonlocal col
        ws.cell(row=1, column=col, value=header).font = bold
        for i, v in enumerate(values, start=2):
            if v is not None:
                ws.cell(row=i, column=col, value=v)
        ws.column_dimensions[get_column_letter(col)].width = min(max(len(header) + 3, 11), 40)
        col += 1
        return col - 1
    err = m.error_label or "error"
    if m.kind != "scatter":
        cat = write(m.category_label or "Category", m.categories)
    for s in m.series:
        pos: dict = {"n": len(s.values)}
        if m.kind == "scatter":
            pos["x"] = write(f"{s.name}: X" if len(m.series) > 1 else (m.x_title or "X"), s.x or [])
        else:
            pos["x"] = cat
        pos["y"] = write(s.name, s.values)
        if s.plus is not None or s.minus is not None:
            pos["plus"] = write(f"{s.name}: +{err}", [0 if v is None else v for v in (s.plus or [None] * len(s.values))])
            pos["minus"] = write(f"{s.name}: −{err}", [0 if v is None else v for v in (s.minus or [None] * len(s.values))])
        layout.append(pos)
    ws.freeze_panes = "A2"
    return layout


def _xlsx_chart(ws_chart, ws_data, m: ChartModel, layout: list[dict]):
    """A native Excel chart on ``ws_chart`` whose series reference ``ws_data``."""
    from openpyxl.chart import BarChart, DoughnutChart, LineChart, PieChart, Reference, ScatterChart, Series
    from openpyxl.chart.data_source import NumDataSource, NumRef
    from openpyxl.chart.error_bar import ErrorBars
    from openpyxl.chart.marker import DataPoint, Marker
    from openpyxl.chart.shapes import GraphicalProperties
    from openpyxl.utils import get_column_letter, quote_sheetname

    class _ErrorBars(ErrorBars):
        # openpyxl writes <minus> before <plus>; the schema (and Excel) want plus first
        tagname = "errBars"
        __attrs__ = ErrorBars.__attrs__
        __nested__ = ErrorBars.__nested__
        __elements__ = ("errDir", "errBarType", "errValType", "noEndCap", "plus", "minus", "val", "spPr")

    def cells(col: int, n: int) -> str:
        letter = get_column_letter(col)
        return f"{quote_sheetname(ws_data.title)}!${letter}$2:${letter}${n + 1}"
    if m.kind == "scatter":
        chart = ScatterChart()
        chart.scatterStyle = "lineMarker"
    elif m.kind == "line":
        chart = LineChart()
    elif m.kind == "pie":
        chart = DoughnutChart(holeSize=int(min(max(round(m.hole * 100), 10), 90))) if m.hole > 0 else PieChart()
    else:
        chart = BarChart()
        chart.type = "bar" if m.horizontal else "col"
        chart.gapWidth = 60
        if m.stacked:
            chart.grouping = "percentStacked" if m.stacked == "percent" else "stacked"
            chart.overlap = 100
        elif m.overlap is not None:
            chart.overlap = m.overlap
    if m.kind in ("bar", "pie"):
        chart.varyColors = m.kind == "pie"
    for s, pos in zip(m.series, layout):
        n = max(pos["n"], 1)
        values = Reference(ws_data, min_col=pos["y"], min_row=1, max_row=n + 1)
        if m.kind == "scatter":
            ser = Series(values, Reference(ws_data, min_col=pos["x"], min_row=2, max_row=n + 1), title_from_data=True)
        else:
            ser = Series(values, title_from_data=True)
        gp = ser.graphicalProperties = GraphicalProperties()
        if m.kind in ("bar", "pie"):
            gp.solidFill = s.color
            for i, pc in enumerate(s.point_colors or []):
                pt = DataPoint(idx=i)
                pt.graphicalProperties = GraphicalProperties(solidFill=pc)
                ser.dPt.append(pt)
        else:
            if s.line:
                gp.line.solidFill = s.color
                gp.line.width = 25400
            else:
                gp.line.noFill = True
            ser.smooth = bool(s.smooth)
            if s.markers:
                ser.marker = Marker(symbol="circle", size=7)
                ser.marker.graphicalProperties = GraphicalProperties(solidFill=s.color)
                ser.marker.graphicalProperties.line.solidFill = s.color
            else:
                ser.marker = Marker(symbol="none")
        if "plus" in pos:
            bars = _ErrorBars(errBarType="both", errValType="cust", noEndCap=False,
                              errDir="y" if m.kind in ("scatter", "line") else None,
                              plus=NumDataSource(numRef=NumRef(f=cells(pos["plus"], n))),
                              minus=NumDataSource(numRef=NumRef(f=cells(pos["minus"], n))))
            bars.spPr = GraphicalProperties()
            bars.spPr.line.solidFill = "222222"
            bars.spPr.line.width = 12700
            ser.errBars = bars
        chart.series.append(ser)
    if m.kind != "scatter" and layout:
        chart.set_categories(Reference(ws_data, min_col=layout[0]["x"], min_row=2, max_row=len(m.categories) + 1))
    chart.title = m.title or None
    if m.legend is None:
        chart.legend = None
    else:
        chart.legend.position = m.legend
    if m.kind != "pie":
        chart.x_axis.title = m.x_title or None
        chart.y_axis.title = m.y_title or None
        chart.x_axis.delete = False
        chart.y_axis.delete = False
        if m.kind != "scatter":
            chart.x_axis.tickLblPos = "low"
        if not m.grid_y:
            chart.y_axis.majorGridlines = None
        if m.kind == "scatter":
            chart.x_axis.majorGridlines = None
            if m.log_x:
                chart.x_axis.scaling.logBase = m.log_x
            chart.x_axis.scaling.min, chart.x_axis.scaling.max = m.x_range
        if m.kind == "bar" and m.horizontal:
            chart.x_axis.scaling.orientation = "maxMin"
            chart.y_axis.crosses = "max"                   # keeps the value axis at the bottom
        if m.log_y:
            chart.y_axis.scaling.logBase = m.log_y
        chart.y_axis.scaling.min, chart.y_axis.scaling.max = m.y_range
    chart.width, chart.height = 20, 12.5              # cm
    ws_chart.add_chart(chart, "B2")
    return chart


def _graph_xlsx(spec: dict, data: dict | None, dpi: int, options: dict) -> bytes:
    from openpyxl import Workbook
    from openpyxl.drawing.image import Image as XLImage
    from openpyxl.styles import Alignment, Font
    payload, meta = build_payload(spec, data)
    notes = _graph_notes(spec, payload, meta)
    want_native = options.get("native_chart", True) is not False
    model, reason = chart_model(payload) if want_native else (None, "a picture was requested")
    wb = Workbook()
    ws_chart = wb.active
    ws_chart.title = "Chart"
    used = {"chart", "chart data", "about"}
    grey = Font(color="6B7280", italic=True, size=9)
    if model:
        ws_cd = wb.create_sheet("Chart data")
        layout = _chart_data_sheet(ws_cd, model)
        _xlsx_chart(ws_chart, ws_cd, model, layout)
        ws_chart["B28"] = ("This is a native Excel chart. It plots the cells of the “Chart data” sheet: change a number "
                           "there (or the error-bar distances next to it) and the chart follows.")
        ws_chart["B28"].font = grey
    else:
        png, _ = _graph_png(spec, data, min(dpi, 220))
        w, h = _png_size(png)
        pic = XLImage(io.BytesIO(png))
        scale = min(1.0, 900 / max(w * 96 / min(dpi, 220), 1))
        pic.width, pic.height = round(w * 96 / min(dpi, 220) * scale), round(h * 96 / min(dpi, 220) * scale)
        ws_chart["B2"] = f"Picture of the graph — {reason}. The numbers behind it are on the other sheets."
        ws_chart["B2"].font = grey
        ws_chart.add_image(pic, "B4")
    frames = payload["frames"]
    order = [k for k in ("main", "summary") if k in frames] + [k for k in frames if k not in ("main", "summary")]
    for i, key in enumerate(order):
        df = frames[key]
        if not isinstance(df, pd.DataFrame) or df.shape[1] == 0:
            continue
        if df.shape[0] * df.shape[1] > MAX_XLSX_CELLS:
            raise AnalysisError("This graph has too much data for an Excel workbook.")
        title = _FRAME_SHEETS.get(key) or key.replace("_", " ").capitalize()
        if key == order[0] and "main" not in frames:
            title = "Data"
        ws = wb.create_sheet(_sheet_title(title, used))
        _frame_to_sheet(ws, _tidy_frame(key, df), table_name=f"Frame{i + 1}")
    about = wb.create_sheet("About")
    about.column_dimensions["A"].width = 120
    for r, line in enumerate(notes + ([] if model else [f"No native chart: {reason}."]), start=1):
        about.cell(row=r, column=1, value=line).alignment = Alignment(wrap_text=True, vertical="top")
    return _save_workbook(wb)


def export_graph(graph: dict, data: dict | None, fmt: str, dpi: Any = 300, name: str | None = None,
                 options: dict | None = None) -> Exported:
    fmt = str(fmt or "").lower()
    if fmt not in GRAPH_FORMATS:
        hint = " Image formats are exported by /api/graphs/export." if fmt in IMAGE_FORMATS else ""
        raise AnalysisError(f"Unsupported graph export format: {fmt or '(none)'}. Choose pptx or xlsx.{hint}")
    if not isinstance(graph, dict) or not graph.get("type"):
        raise AnalysisError("There is no graph to export.")
    options = options if isinstance(options, dict) else {}
    if fmt == "pptx":
        _require("pptx", "PowerPoint export")
        content = _graph_pptx(graph, data, _dpi(dpi), options)
    else:
        content = _graph_xlsx(graph, data, _dpi(dpi), options)
    d = GRAPHS.get(graph.get("type"))
    title = ((graph.get("options") or {}).get("title") or "").strip()
    return Exported(content, f"{safe_name(name or title or (d.name if d else 'Graph'), 'Graph')}.{fmt}", MIME[fmt])


# ================================================================== LAYOUTS
def export_layout(layout: dict, fmt: str, dpi: Any = 300, name: str | None = None, options: dict | None = None) -> Exported:
    fmt = str(fmt or "").lower()
    if fmt not in LAYOUT_FORMATS:
        hint = " Image formats are exported by /api/layouts/export." if fmt in IMAGE_FORMATS else ""
        raise AnalysisError(f"Unsupported figure export format: {fmt or '(none)'}. Choose pptx.{hint}")
    if not isinstance(layout, dict):
        raise AnalysisError("There is no figure layout to export.")
    options = options if isinstance(options, dict) else {}
    _require("pptx", "PowerPoint export")
    _panels, width, height, _rects, title, _ts = _layouts._geometry(layout)
    slide = str(options.get("slide") or "figure")
    if slide in SLIDE_SIZES:
        deck, fit = _Deck(slide), True
    else:                                               # the slide is the figure, at its true size
        if not (1.0 <= width <= 56.0 and 1.0 <= height <= 56.0):
            raise AnalysisError("PowerPoint slides must be between 1 and 56 inches; change the figure size "
                                "or fit it onto a 16:9 slide.")
        deck, fit = _Deck((width, height)), False
    deck.layout_slide(layout, _dpi(dpi), fit, _layout_notes(layout))
    return Exported(deck.save(), f"{safe_name(name or title or 'Figure', 'Figure')}.pptx", MIME["pptx"])


# =================================================================== BUNDLE
def export_bundle(name: str | None = None, tables: Any = None, results: Any = None, graphs: Any = None,
                  layouts: Any = None, options: dict | None = None) -> Exported:
    """Everything for a paper in one zip; see the module docstring of
    ``export_api`` for the request. A graph or figure that cannot be rendered
    is skipped and explained in README.txt instead of failing the export."""
    options = options if isinstance(options, dict) else {}
    tables, results = list(tables or []), list(results or [])
    graphs, figs = list(graphs or []), list(layouts or [])
    if not (tables or results or graphs or figs):
        raise AnalysisError("There is nothing to export yet.")
    if max(len(results), len(graphs), len(figs)) > MAX_ITEMS:
        raise AnalysisError(f"At most {MAX_ITEMS} results, graphs or figures can be bundled at once.")
    image_format = str(options.get("image_format") or "png").lower()
    if image_format not in ("png", "pdf", "svg", "tiff", "eps"):
        raise AnalysisError(f"Unsupported image format for the bundle: {image_format}.")
    data_format = str(options.get("data_format") or "xlsx").lower()
    if data_format not in ("xlsx", "csv"):
        raise AnalysisError(f"Unsupported data format for the bundle: {data_format}.")
    dpi = _dpi(options.get("dpi"))
    include = options.get("include") if isinstance(options.get("include"), dict) else {}
    want_pptx, want_docx = include.get("pptx", True) is not False, include.get("docx", True) is not False
    editable = options.get("editable_text", True) is not False
    title = str(name or "").strip() or "Analysis UI export"
    files: dict[str, bytes] = {}
    readme: list[str] = []
    skipped: list[str] = []

    def section(head: str):
        readme.extend(["", head, "-" * len(head)])

    if tables:
        section("data/")
        try:
            if data_format == "xlsx":
                files["data/Data.xlsx"] = export_data(tables, "xlsx").content
                readme.append(f"Data.xlsx — {len(tables)} table(s), one worksheet each; real numbers, Excel tables with filters.")
            else:
                used: set[str] = set()
                for tname, df in _tables(tables):
                    fname = _unique(safe_name(tname, "Table"), used) + ".csv"
                    files[f"data/{fname}"] = _delimited(df, ",", bom=True)
                    readme.append(f"{fname} — table “{tname}”, UTF-8 CSV ({len(df):,} rows).")
        except AnalysisError as exc:
            skipped.append(f"data: {exc}")
    if results:
        section("results/")
        for fmt, wanted, what in (("docx", want_docx, "Word document with real tables (editable), plots as images"),
                                  ("xlsx", True, "one worksheet per analysis; numbers are real numbers with number formats")):
            if not wanted:
                continue
            try:
                files[f"results/Results.{fmt}"] = export_results(title, results, fmt).content
                readme.append(f"Results.{fmt} — {len(results)} analysis result(s): {what}.")
            except Exception as exc:
                skipped.append(f"results/Results.{fmt}: {_reason(exc)}")
    deck = None
    if want_pptx and (graphs or figs):
        try:
            deck = _Deck(options.get("slide") or "16:9")
        except AnalysisError as exc:
            skipped.append(f"slides/Graphs.pptx: {exc}")
    slides = 0
    if graphs:
        section("graphs/")
        used = set()
        for i, g in enumerate(graphs):
            g = g if isinstance(g, dict) else {}
            spec = g.get("graph") if isinstance(g.get("graph"), dict) else {}
            gname = str(g.get("name") or (spec.get("options") or {}).get("title") or f"Graph {i + 1}")
            fname = _unique(safe_name(gname, "Graph"), used) + "." + image_format
            try:
                img, meta = render_graph(spec, g.get("data"), fmt=image_format, dpi=dpi,
                                         editable_text=editable and image_format in ("svg", "pdf"))
                files[f"graphs/{fname}"] = img
                vector = image_format in ("svg", "pdf", "eps")
                readme.append(f"{fname} — “{gname}”: {spec.get('type')}, {meta.get('engine')} engine, "
                              + ("vector" + (", text stays editable text" if editable and image_format != "eps" else "")
                                 if vector else f"{dpi} dpi") + ".")
            except Exception as exc:
                skipped.append(f"graphs/{fname} (“{gname}”): {_reason(exc)}")
                continue
            if deck is not None:
                try:
                    payload, meta = build_payload(spec, g.get("data"))
                    png = img if image_format == "png" and dpi >= 200 else _graph_png(spec, g.get("data"), min(dpi, 300), deck.picture_area())[0]
                    deck.picture_slide(png, (payload["options"].get("_labels") or {}).get("title") or "",
                                       [gname, *_graph_notes(spec, payload, meta)], name=gname)
                    slides += 1
                except Exception as exc:
                    skipped.append(f"slide for “{gname}”: {_reason(exc)}")
    if figs:
        section("figures/")
        used = set()
        fig_format = "pdf" if image_format == "eps" else image_format
        for i, f in enumerate(figs):
            f = f if isinstance(f, dict) else {}
            spec = f.get("layout") if isinstance(f.get("layout"), dict) else {}
            fname_base = str(f.get("name") or spec.get("title") or f"Figure {i + 1}")
            fname = _unique(safe_name(fname_base, "Figure"), used) + "." + fig_format
            try:
                files[f"figures/{fname}"] = _layouts.render_layout(spec, fig_format, dpi)
                readme.append(f"{fname} — figure “{fname_base}” with {len(spec.get('panels') or [])} panel(s), "
                              + ("vector" if fig_format in ("svg", "pdf") else f"{dpi} dpi")
                              + (" (EPS is not available for multi-panel figures; PDF is used instead)" if image_format == "eps" else "")
                              + ".")
            except Exception as exc:
                skipped.append(f"figures/{fname} (“{fname_base}”): {_reason(exc)}")
                continue
            if deck is not None:
                try:
                    deck.layout_slide(spec, min(dpi, 300), True, [fname_base, *_layout_notes(spec)])
                    slides += 1
                except Exception as exc:
                    skipped.append(f"slide for figure “{fname_base}”: {_reason(exc)}")
    if deck is not None and slides:
        files["slides/Graphs.pptx"] = deck.save()
        section("slides/")
        readme.append(f"Graphs.pptx — {slides} slide(s): one picture per graph, and one slide per figure where every "
                      f"panel is its own picture with editable label text boxes. Speaker notes describe each graph.")
    if skipped:
        section("Skipped")
        readme.extend(f"SKIPPED {s}" for s in skipped)
    head = [title, "=" * len(title), f"Exported from Analysis UI on {_dt.datetime.now():%Y-%m-%d %H:%M}.",
            f"Settings: images as {image_format.upper()}, {dpi} dpi; data as {data_format.upper()}."]
    files["README.txt"] = ("\n".join(head + readme) + "\n").replace("\n", "\r\n").encode("utf-8-sig")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for path in ["README.txt"] + sorted(p for p in files if p != "README.txt"):
            z.writestr(path, files[path])
    return Exported(buf.getvalue(), f"{safe_name(name, 'Analysis UI export')}.zip", MIME["zip"])


def _reason(exc: Exception) -> str:
    return str(exc) if isinstance(exc, AnalysisError) else f"{type(exc).__name__}: {exc}"
