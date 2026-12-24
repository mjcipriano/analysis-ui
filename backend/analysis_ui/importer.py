"""Reading data files and pasted text into the wire format."""
from __future__ import annotations

import csv
import io
import os
import tempfile

import pandas as pd

from .core.dataset import frame_to_wire
from .core.errors import AnalysisError

MAX_ROWS = 500_000
EXTENSIONS = [".csv", ".tsv", ".txt", ".tab", ".xlsx", ".xlsm", ".xls", ".json", ".parquet",
              ".sav", ".zsav", ".dta", ".sas7bdat", ".xpt", ".rds", ".rdata", ".rda"]


def _tidy(df: pd.DataFrame) -> pd.DataFrame:
    df = df.dropna(axis=1, how="all").dropna(axis=0, how="all").reset_index(drop=True)
    names, seen = [], {}
    for i, c in enumerate(df.columns):
        n = str(c).strip()
        if not n or n.lower().startswith("unnamed:"):
            n = f"Column {i + 1}"
        if n in seen:
            seen[n] += 1
            n = f"{n} ({seen[n]})"
        else:
            seen[n] = 1
        names.append(n)
    df.columns = names
    if len(df) > MAX_ROWS:
        raise AnalysisError(f"This file has {len(df):,} rows; the limit is {MAX_ROWS:,}.")
    return df


def _sniff(text: str) -> str:
    sample = "\n".join(text.splitlines()[:30])
    if "\t" in sample:
        return "\t"
    try:
        return csv.Sniffer().sniff(sample, delimiters=",;|\t").delimiter
    except csv.Error:
        return ","


def _has_header(rows: list[list[str]]) -> bool:
    """Header if the first row has a text cell above an otherwise numeric column."""
    if len(rows) < 2:
        return False

    def num(s):
        try:
            float(s.replace(",", ""))
            return True
        except ValueError:
            return False
    first, rest = rows[0], rows[1:]
    if all(num(c) for c in first if c.strip()):
        return False
    return True


def read_text(text: str, name: str = "Pasted data") -> list[dict]:
    text = text.lstrip("﻿")
    if not text.strip():
        raise AnalysisError("There is nothing to import.")
    sep = _sniff(text)
    rows = list(csv.reader(io.StringIO(text), delimiter=sep))
    rows = [r for r in rows if any(c.strip() for c in r)]
    header = 0 if _has_header(rows) else None
    df = pd.read_csv(io.StringIO(text), sep=sep, header=header, dtype=object,
                     skip_blank_lines=True, keep_default_na=True, engine="python")
    if header is None:
        df.columns = [f"Column {i + 1}" for i in range(df.shape[1])]
    return [{"name": name, **frame_to_wire(_tidy(df), infer=True)}]


def read_file(filename: str, content: bytes) -> list[dict]:
    """Returns a list of sheets: ``[{"name", "columns": [...]}]``."""
    base = os.path.basename(filename)
    stem, ext = os.path.splitext(base)
    ext = ext.lower()
    if ext in (".csv", ".tsv", ".txt", ".tab", ""):
        for enc in ("utf-8", "utf-16", "latin-1"):
            try:
                return read_text(content.decode(enc), stem)
            except UnicodeDecodeError:
                continue
        raise AnalysisError("The file encoding could not be detected.")
    if ext in (".xlsx", ".xlsm", ".xls"):
        try:
            book = pd.read_excel(io.BytesIO(content), sheet_name=None, dtype=object)
        except ImportError:
            raise AnalysisError("Reading old .xls files needs the 'xlrd' package; save the file as .xlsx instead.") from None
        out = []
        for sheet, df in book.items():
            df = _tidy(df)
            if df.shape[1]:
                out.append({"name": str(sheet) if len(book) > 1 else stem, **frame_to_wire(df, infer=True)})
        if not out:
            raise AnalysisError("The workbook has no data.")
        return out
    if ext == ".json":
        return [{"name": stem, **frame_to_wire(_tidy(pd.read_json(io.BytesIO(content))), infer=True)}]
    if ext == ".parquet":
        return [{"name": stem, **frame_to_wire(_tidy(pd.read_parquet(io.BytesIO(content))), infer=True)}]
    if ext in (".sav", ".zsav", ".dta", ".sas7bdat", ".xpt", ".rds", ".rdata", ".rda"):
        with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as fh:
            fh.write(content)
            path = fh.name
        try:
            if ext in (".rds", ".rdata", ".rda"):
                from .core.rbridge import pool
                return [{"name": stem, **pool().call({"kind": "read", "path": path})}]
            if ext in (".sav", ".zsav"):
                df = pd.read_spss(path)
            elif ext == ".dta":
                df = pd.read_stata(path)
            else:
                df = pd.read_sas(path, encoding="latin-1")
            return [{"name": stem, **frame_to_wire(_tidy(df), infer=True)}]
        finally:
            os.unlink(path)
    raise AnalysisError(f"“{ext}” files are not supported. Supported: {', '.join(EXTENSIONS)}")


# ------------------------------------------------- raw cells and import plans
def read_raw(filename: str, content: bytes) -> list[dict]:
    """The file as raw cell grids without any interpretation:
    ``[{"name", "rows": [[cell, ...], ...]}]`` — used by the AI-assisted import."""
    base = os.path.basename(filename)
    stem, ext = os.path.splitext(base)
    ext = ext.lower()
    if ext in (".xlsx", ".xlsm"):
        import openpyxl
        book = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        out = []
        for ws in book.worksheets:
            rows = [[None if v is None else v for v in row] for row in ws.iter_rows(values_only=True)]
            while rows and all(v is None or str(v).strip() == "" for v in rows[-1]):
                rows.pop()
            if rows:
                out.append({"name": ws.title, "rows": rows[:MAX_ROWS]})
        if not out:
            raise AnalysisError("The workbook has no data.")
        return out
    if ext == ".xls":
        book = pd.read_excel(io.BytesIO(content), sheet_name=None, header=None, dtype=object)
        return [{"name": str(k), "rows": [[None if pd.isna(v) else v for v in r] for r in df.to_numpy().tolist()]}
                for k, df in book.items() if df.shape[0]]
    if ext in (".csv", ".tsv", ".txt", ".tab", ""):
        for enc in ("utf-8", "utf-16", "latin-1"):
            try:
                text = content.decode(enc)
                break
            except UnicodeDecodeError:
                continue
        else:
            raise AnalysisError("The file encoding could not be detected.")
        return read_raw_text(text, stem or "Data")
    # already-structured formats: turn the parsed table back into a grid with its header
    sheets = read_file(filename, content)
    out = []
    for sh in sheets:
        n = max((len(c["values"]) for c in sh["columns"]), default=0)
        rows = [[c["name"] for c in sh["columns"]]]
        rows += [[c["values"][i] if i < len(c["values"]) else None for c in sh["columns"]] for i in range(n)]
        out.append({"name": sh["name"], "rows": rows})
    return out


def read_raw_text(text: str, name: str = "Pasted data") -> list[dict]:
    text = text.lstrip("\ufeff")
    if not text.strip():
        raise AnalysisError("There is nothing to import.")
    rows = [[(c if c.strip() != "" else None) for c in r] for r in csv.reader(io.StringIO(text), delimiter=_sniff(text))]
    while rows and all(c is None for c in rows[-1]):
        rows.pop()
    return [{"name": name, "rows": rows[:MAX_ROWS]}]


def apply_plan(raw: list[dict], plan: dict) -> list[dict]:
    """Build tables from raw cells following an import plan (see ai.IMPORT_SYSTEM).
    The plan only names ranges; every value is copied from ``raw``."""
    out = []
    for t in plan.get("tables") or []:
        try:
            sheet = raw[int(t.get("sheet") or 0)]
        except (IndexError, ValueError, TypeError):
            continue
        rows = sheet["rows"]
        if not rows:
            continue
        width = max(len(r) for r in rows)

        def clamp(v, lo, hi, default):
            try:
                return min(max(int(v), lo), hi)
            except (TypeError, ValueError):
                return default
        r0 = clamp(t.get("first_row"), 0, len(rows) - 1, 0)
        r1 = clamp(t.get("last_row"), r0, len(rows) - 1, len(rows) - 1)
        c0 = clamp(t.get("first_col"), 0, width - 1, 0)
        c1 = clamp(t.get("last_col"), c0, width - 1, width - 1)

        def cell(r, c):
            row = rows[r]
            return row[c] if c < len(row) else None
        headers = [h for h in (t.get("header_rows") or []) if isinstance(h, int) and 0 <= h < len(rows)]
        block = [[cell(r, c) for c in range(c0, c1 + 1)] for r in range(r0, r1 + 1)]
        names = []
        for c in range(c0, c1 + 1):
            parts = [str(cell(h, c)).strip() for h in headers if cell(h, c) is not None and str(cell(h, c)).strip()]
            names.append(" ".join(dict.fromkeys(parts)))
        if t.get("transpose"):
            # each row is a variable: its first cell is the variable name
            names = [("" if r[0] is None else str(r[0]).strip()) for r in block]
            block = [r[1:] for r in block]
            n = max((len(r) for r in block), default=0)
            block = [[(r[i] if i < len(r) else None) for r in block] for i in range(n)]
        given = [str(x).strip() for x in (t.get("column_names") or []) if x is not None]
        if len(given) == len(names):
            names = given
        df = pd.DataFrame(block, columns=[n or f"Column {i + 1}" for i, n in enumerate(names)] if block else None, dtype=object)
        cols, seen = [], {}
        for i, n in enumerate(df.columns):
            n = str(n)
            seen[n] = seen.get(n, 0) + 1
            cols.append(n if seen[n] == 1 else f"{n} ({seen[n]})")
        df.columns = cols
        df = _tidy(df)
        if df.shape[1] == 0 or df.shape[0] == 0:
            continue
        wire = frame_to_wire(df, infer=True)
        types = t.get("column_types") or {}
        for col in wire["columns"]:
            want = types.get(col["name"])
            if want in ("continuous", "nominal", "ordinal") and want != col["type"]:
                if want == "continuous":
                    vals = [None if v is None else _num(v) for v in col["values"]]
                    if sum(v is not None for v in vals) >= 0.6 * max(1, sum(v is not None for v in col["values"])):
                        col["values"], col["type"] = vals, "continuous"
                        col.pop("levels", None)
                else:
                    col["values"] = [None if v is None else (str(int(v)) if isinstance(v, float) and v.is_integer() else str(v))
                                     for v in col["values"]]
                    col["type"] = want
        out.append({"name": str(t.get("name") or sheet["name"])[:80], **wire,
                    "note": str(t.get("note") or ""), "suggest_analysis": str(t.get("suggest_analysis") or ""),
                    "suggest_graph": str(t.get("suggest_graph") or "")})
    if not out:
        raise AnalysisError("The import plan did not produce any table. Import the file without AI instead.")
    return out


def _num(v):
    from .core.dataset import _to_number
    import math
    x = _to_number(v)
    return None if math.isnan(x) else (int(x) if float(x).is_integer() else x)
