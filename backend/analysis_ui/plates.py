"""Microplate (plate-reader) data: reading instrument exports, applying a plate
layout, blank subtraction, normalisation, quality control and the tables that
go on to dose–response fits and standard curves.

Everything is computed here so that the browser, the HTTP API and the MCP
server give the same numbers.

A *read* is one full plate of numbers::

    {"name": "450 nm", "format": 96, "values": [[float | None, ...12], ...8]}

A *layout* says what is in the wells.  Either per well::

    {"format": 96, "wells": {"B2": {"role": "sample", "name": "Compound A", "conc": 10, "unit": "µM"}}}

or, more compactly, as regions (expanded by :func:`expand_layout`)::

    {"format": 96, "regions": [
        {"wells": "A1:H1", "role": "blank"},
        {"wells": "B2:D11", "role": "sample", "name": "Compound A", "unit": "µM",
         "series": {"start": 30, "factor": 3, "direction": "right"}}]}
"""
from __future__ import annotations

import csv
import io
import math
import os
import re

import numpy as np

from .core.errors import AnalysisError

FORMATS: dict[int, tuple[int, int]] = {24: (4, 6), 48: (6, 8), 96: (8, 12), 384: (16, 24), 1536: (32, 48)}
ROLES = ("blank", "positive", "negative", "standard", "sample", "exclude")
ROLE_NAMES = {"blank": "Blank", "positive": "Positive control", "negative": "Negative control",
              "standard": "Standard", "sample": "Sample", "exclude": "Excluded"}
MAX_READS = 500
MAX_TEXT = 8_000_000

_LETTERS = [chr(65 + i) for i in range(26)] + ["A" + chr(65 + i) for i in range(6)]
_ROW_OF = {s: i for i, s in enumerate(_LETTERS)}
_WELL_RE = re.compile(r"^\s*([A-Za-z]{1,2})\s*0*([1-9]\d?)\s*$")
_OVER_RE = re.compile(r"^(o?ve?r?flow|ovrflw|over|oor|out of range|saturated|sat\.?|>.*|\*+|\++|#+)$", re.I)
_THOUSANDS_RE = re.compile(r"^[+-]?\d{1,3}(,\d{3})+(\.\d+)?$")
_COMMA_DEC_RE = re.compile(r"^[+-]?\d+,\d+([eE][+-]?\d+)?$")
_DOT_DEC_RE = re.compile(r"^[+-]?\d*\.\d+([eE][+-]?\d+)?$")


def row_label(i: int) -> str:
    return _LETTERS[i]


def well_id(r: int, c: int) -> str:
    return f"{_LETTERS[r]}{c + 1}"


def parse_well(text) -> tuple[int, int] | None:
    m = _WELL_RE.match(str(text))
    if not m:
        return None
    r = _ROW_OF.get(m.group(1).upper())
    c = int(m.group(2)) - 1
    if r is None or c >= 48:
        return None
    return r, c


def smallest_format(n_rows: int, n_cols: int) -> int:
    for f, (r, c) in FORMATS.items():
        if n_rows <= r and n_cols <= c:
            return f
    raise AnalysisError(f"A block of {n_rows} rows × {n_cols} columns is larger than a 1536-well plate.")


# ================================================================== parsing
def _text(cell) -> str:
    if cell is None:
        return ""
    if isinstance(cell, float):
        if math.isnan(cell):
            return ""
        return str(int(cell)) if cell.is_integer() and abs(cell) < 1e15 else repr(cell)
    return str(cell).strip()


def _number(cell, decimal_comma: bool) -> tuple[float | None, str | None]:
    """(value, problem). problem is None, "over", "under" or "text"."""
    if cell is None:
        return None, None
    if isinstance(cell, bool):
        return None, "text"
    if isinstance(cell, (int, float)):
        return (float(cell), None) if math.isfinite(float(cell)) else (None, None)
    t = str(cell).strip().replace("\u2212", "-").replace("\u00a0", "")
    if not t or t.lower() in ("na", "n/a", "nan", "-", "--", "nd"):
        return None, None
    if _OVER_RE.match(t):
        return None, "over"
    if t.startswith("<") or t.lower() in ("underflow", "under"):
        return None, "under"
    t = t.replace(" ", "")
    if decimal_comma and t.count(",") == 1:
        t = t.replace(".", "").replace(",", ".")
    elif _THOUSANDS_RE.match(t):
        t = t.replace(",", "")
    try:
        v = float(t)
    except ValueError:
        return None, "text"
    return (v, None) if math.isfinite(v) else (None, "text")


def _decimal_comma(rows: list[list]) -> bool:
    comma = dot = 0
    for row in rows:
        for c in row:
            if isinstance(c, str):
                s = c.strip()
                # "1,234" may be a thousands separator; "0,123" can only be a decimal comma
                if _COMMA_DEC_RE.match(s) and (not _THOUSANDS_RE.match(s) or s.lstrip("+-").startswith("0,")):
                    comma += 1
                elif _DOT_DEC_RE.match(s):
                    dot += 1
    return comma > dot


def _int(cell) -> int | None:
    t = _text(cell)
    if re.fullmatch(r"0*\d{1,2}", t):
        return int(t)
    return None


def _cell(rows, i, j):
    if 0 <= i < len(rows) and 0 <= j < len(rows[i]):
        return rows[i][j]
    return None


def _letter(cell) -> int | None:
    return _ROW_OF.get(_text(cell).upper())


def _title_above(rows, i, j0, j1, used_rows) -> str:
    """A short label found in the few lines above a grid (e.g. "Read 2: 620 nm")."""
    blanks = 0
    for k in range(i - 1, max(-1, i - 5), -1):
        if k in used_rows:
            break
        cells = [_text(c) for c in rows[k]]
        filled = [c for c in cells if c]
        if not filled:
            blanks += 1
            if blanks > 2:
                break
            continue
        if len(filled) <= 3:
            label = " ".join(filled).strip(" :;,")
            if label and label != "<>" and not re.fullmatch(r"[-=_*#]+", label):
                return label[:80]
        break
    return ""


def _grid_reads(rows: list[list], decimal_comma: bool, issues: dict) -> list[dict]:
    """Plate-shaped blocks: a header 1..n over rows labelled A, B, …, or (without
    a header) rows labelled A, B, C … followed by numbers."""
    reads: list[dict] = []
    used: set[tuple[int, int]] = set()          # label cells already belonging to a block
    used_rows: set[int] = set()

    def take(start_row: int, label_col: int, ncol: int, col0: int, title: str):
        groups: list[tuple[int, list[int]]] = []          # (plate row, [sheet rows])
        i = start_row
        blank_lines = 0
        while i < len(rows):
            lab = _text(_cell(rows, i, label_col))
            values = [_cell(rows, i, label_col + 1 + k) for k in range(ncol)]
            numeric = sum(1 for v in values if _number(v, decimal_comma)[0] is not None
                          or _number(v, decimal_comma)[1] in ("over", "under"))
            r = _ROW_OF.get(lab.upper())
            if r is not None and (not groups or r == groups[-1][0] + 1):
                groups.append((r, [i]))
            elif not lab and groups and numeric >= max(1, ncol // 2):
                groups[-1][1].append(i)                    # a further read of the same row
            elif not lab and not groups and numeric == 0 and blank_lines < 1:
                blank_lines += 1
            else:
                break
            used.add((i, label_col))
            used_rows.add(i)
            i += 1
        if not groups:
            return
        depth = min(len(g[1]) for g in groups)
        if any(len(g[1]) != depth for g in groups):
            depth = 1
            issues["uneven"] = True
        nrow_max = groups[-1][0] + 1
        for d in range(depth):
            grid: list[list] = [[None] * (col0 + ncol) for _ in range(nrow_max)]
            suffix = _text(_cell(rows, groups[0][1][d], label_col + 1 + ncol))
            for r, lines in groups:
                for k in range(ncol):
                    cell = _cell(rows, lines[d], label_col + 1 + k)
                    v, problem = _number(cell, decimal_comma)
                    grid[r][col0 + k] = v
                    if problem:
                        issues.setdefault(problem, []).append(well_id(r, col0 + k))
            name = title
            if depth > 1:
                name = f"{title} · {suffix or d + 1}" if title else (suffix or f"Read {d + 1}")
            elif not name:
                name = suffix if suffix and _number(suffix, decimal_comma)[0] is None else ""
            reads.append({"name": name, "grid": grid, "n_cols": col0 + ncol})

    # 1. blocks with a numbered header
    for i, row in enumerate(rows):
        j = 1
        while j < len(row):
            first = _int(row[j])
            if first is None or first < 1:
                j += 1
                continue
            n = 1
            while j + n < len(row) and _int(row[j + n]) == first + n:
                n += 1
            if n >= 3 and first + n - 1 <= 48 and i + 1 < len(rows):
                nxt = i + 1
                if not any(_text(c) for c in rows[nxt]) and nxt + 1 < len(rows):
                    nxt += 1
                if _letter(_cell(rows, nxt, j - 1)) is not None and (nxt, j - 1) not in used:
                    title = _title_above(rows, i, j, j + n, used_rows)
                    corner = _text(row[j - 1])
                    if not title and corner and corner != "<>" and _number(corner, decimal_comma)[0] is None:
                        title = corner
                    used_rows.add(i)
                    take(i + 1, j - 1, n, first - 1, title)
            j += n
    # 2. blocks without a header: A, B, C … down a column
    width = max((len(r) for r in rows), default=0)
    for k in range(width):
        i = 0
        while i < len(rows) - 1:
            if (i, k) in used or _letter(_cell(rows, i, k)) != 0 or _letter(_cell(rows, i + 1, k)) != 1:
                i += 1
                continue
            ncol = 0
            for r in range(i, min(i + 32, len(rows))):
                if _letter(_cell(rows, r, k)) is None:
                    break
                n = 0
                while n < 48:
                    v, problem = _number(_cell(rows, r, k + 1 + n), decimal_comma)
                    if v is None and problem not in ("over", "under"):
                        break
                    n += 1
                ncol = max(ncol, n)
            if ncol >= 2:
                take(i, k, ncol, 0, _title_above(rows, i, k, k + ncol, used_rows))
            i += 2
    return reads


_WELL_HEADERS = {"well", "wells", "wellid", "wellposition", "wellpos", "position", "pos", "wellname",
                 "welllocation", "location"}
_SKIP_COLUMNS = re.compile(r"^(row|col|column|plate|well|sample|content|group|type|name|id|no|number|index|#|"
                           r"time|cycle|temp|temperature|conc|concentration|dilution|replicate)([\s_\-.:(\[].*)?$",
                           re.I)
_SPLIT_COLUMNS = ("plate", "read", "wavelength", "time", "cycle", "measurement", "label", "kinetic")


def _list_reads(rows: list[list], decimal_comma: bool, issues: dict) -> list[dict]:
    """A table with one well per line (a "Well" column and one or more value columns)."""
    for i, row in enumerate(rows[:200]):
        names = [_text(c) for c in row]
        keys = [re.sub(r"[\s_\-.]", "", n.lower()) for n in names]
        where = next((j for j, k in enumerate(keys) if k in _WELL_HEADERS
                      and parse_well(_text(_cell(rows, i + 1, j))) is not None), None)
        if where is None:
            continue
        data = []
        for r in rows[i + 1:]:
            pos = parse_well(_text(r[where] if where < len(r) else None))
            if pos is not None:
                data.append((pos, r))
        if not data:
            continue
        value_cols = []
        for j, n in enumerate(names):
            if j == where or not n or _SKIP_COLUMNS.match(n):
                continue
            got = [_number(r[j] if j < len(r) else None, decimal_comma) for _, r in data]
            n_num = sum(1 for v, p in got if v is not None or p in ("over", "under"))
            if n_num and n_num >= 0.5 * sum(1 for v, p in got if v is not None or p is not None):
                value_cols.append(j)
        if not value_cols:
            continue
        # repeated wells: split by a plate / time / wavelength column
        split = None
        if len({pos for pos, _ in data}) < len(data):
            for j, n in enumerate(names):
                if j != where and any(n.lower().startswith(s) for s in _SPLIT_COLUMNS):
                    pairs = {(pos, _text(r[j] if j < len(r) else None)) for pos, r in data}
                    if len(pairs) == len(data):
                        split = j
                        break
            if split is None:
                issues["repeated"] = True
        blocks: dict[str, list] = {}
        for pos, r in data:
            key = _text(r[split] if split is not None and split < len(r) else None)
            blocks.setdefault(key, []).append((pos, r))
        nr = max(p[0] for p, _ in data) + 1
        nc = max(p[1] for p, _ in data) + 1
        reads = []
        for key, items in blocks.items():
            for j in value_cols:
                if j == split:
                    continue
                grid = [[None] * nc for _ in range(nr)]
                seen = set()
                for pos, r in items:
                    if pos in seen:
                        continue
                    seen.add(pos)
                    v, problem = _number(r[j] if j < len(r) else None, decimal_comma)
                    grid[pos[0]][pos[1]] = v
                    if problem:
                        issues.setdefault(problem, []).append(well_id(*pos))
                name = names[j] if split is None else f"{names[j]} · {names[split]} {key}"
                reads.append({"name": name, "grid": grid, "n_cols": nc, "list": True})
        return reads
    return []


def _wide_reads(rows: list[list], decimal_comma: bool, issues: dict) -> list[dict]:
    """One line per time point (or plate), one column per well: Time, A1, A2, …"""
    for i, row in enumerate(rows[:200]):
        wells = [(j, parse_well(_text(c))) for j, c in enumerate(row)]
        wells = [(j, p) for j, p in wells if p is not None]
        if len(wells) < 6:
            continue
        nr = max(p[0] for _, p in wells) + 1
        nc = max(p[1] for _, p in wells) + 1
        first = wells[0][0]
        reads = []
        for r in rows[i + 1:]:
            got = [_number(r[j] if j < len(r) else None, decimal_comma) for j, _ in wells]
            if sum(v is not None for v, _ in got) < len(wells) * 0.5:
                if reads:
                    break
                continue
            label = next((_text(c) for c in r[:first] if _text(c)), "")
            grid = [[None] * nc for _ in range(nr)]
            for (_, pos), (v, problem) in zip(wells, got):
                grid[pos[0]][pos[1]] = v
                if problem:
                    issues.setdefault(problem, []).append(well_id(*pos))
            head = _text(_cell(rows, i, 0)) if first else ""
            name = f"{head} {label}".strip() if label else f"Line {len(reads) + 1}"
            reads.append({"name": name, "grid": grid, "n_cols": nc, "list": True})
            if len(reads) >= MAX_READS:
                issues["truncated"] = True
                break
        if reads:
            return reads
    return []


def _parse_sheet(rows: list[list]) -> tuple[list[dict], dict]:
    issues: dict = {}
    dc = _decimal_comma(rows)
    reads = _list_reads(rows, dc, issues)
    if not reads:
        issues = {}
        reads = _wide_reads(rows, dc, issues)
    if not reads:
        issues = {}
        reads = _grid_reads(rows, dc, issues)
    return reads, issues


def _score(reads: list[dict]) -> int:
    return sum(v is not None for r in reads for line in r["grid"] for v in line)


def _finish(sheets: list[tuple[str, list[dict], dict]]) -> dict:
    reads, warnings = [], []
    merged: dict = {}
    for sheet, got, issues in sheets:
        for r in got:
            if len(sheets) > 1:
                r["name"] = f"{sheet} · {r['name']}" if r["name"] else sheet
            reads.append(r)
        for k, v in issues.items():
            if isinstance(v, list):
                merged.setdefault(k, []).extend(v)
            else:
                merged[k] = v
    reads = [r for r in reads if _score([r])]
    if not reads:
        raise AnalysisError("No plate was found. The file needs either a grid with row letters (A, B, C …) "
                            "beside the numbers, or a list with a “Well” column (A1, A2 …) and one or more "
                            "value columns.")
    if len(reads) > MAX_READS:
        reads = reads[:MAX_READS]
        merged["truncated"] = True

    def listed(wells):
        w = sorted(set(wells), key=lambda s: parse_well(s))
        return ", ".join(w[:12]) + (f" and {len(w) - 12} more" if len(w) > 12 else "")
    if merged.get("over"):
        warnings.append(f"Over-range (saturated) readings were left empty: {listed(merged['over'])}.")
    if merged.get("under"):
        warnings.append(f"Below-range readings were left empty: {listed(merged['under'])}.")
    if merged.get("text"):
        warnings.append(f"Text that is not a number was left empty in: {listed(merged['text'])}.")
    if merged.get("uneven"):
        warnings.append("Some row letters had more lines than others; only the first line of each was read.")
    if merged.get("repeated"):
        warnings.append("Some wells are listed more than once and no plate, time or wavelength column tells the "
                        "entries apart; only the first entry of each well was read.")
    if merged.get("truncated"):
        warnings.append(f"Only the first {MAX_READS} reads were kept.")

    nr = max(len(r["grid"]) for r in reads)
    nc = max(r["n_cols"] for r in reads)
    fmt = smallest_format(nr, nc)
    if all(r.get("list") for r in reads) and fmt < 96:
        # a partial list: assume the common 96-well plate when it has wells a smaller plate lacks
        fmt = fmt if (nr, nc) == FORMATS[fmt] else 96
    rows, cols = FORMATS[fmt]
    out, seen = [], {}
    for i, r in enumerate(reads):
        grid = [[(r["grid"][a][b] if a < len(r["grid"]) and b < len(r["grid"][a]) else None) for b in range(cols)]
                for a in range(rows)]
        name = r["name"] or f"Read {i + 1}"
        seen[name] = seen.get(name, 0) + 1
        if seen[name] > 1:
            name = f"{name} ({seen[name]})"
        out.append({"name": name, "format": fmt, "values": grid})
    return {"format": fmt, "reads": out, "warnings": warnings}


def parse_text(text: str) -> dict:
    """Reads from pasted or text-file content (tab, semicolon, comma or space separated)."""
    text = (text or "").lstrip("\ufeff")
    if not text.strip():
        raise AnalysisError("There is nothing to import.")
    if len(text) > MAX_TEXT:
        raise AnalysisError("The text is too large for a plate export.")
    lines = text.splitlines()
    best: tuple[int, list[dict], dict] = (0, [], {})
    for delim in ("\t", ";", ",", None):
        if delim is None:
            rows = [line.split() for line in lines]
        else:
            if delim not in text:
                continue
            rows = [list(r) for r in csv.reader(io.StringIO(text), delimiter=delim)]
        reads, issues = _parse_sheet(rows)
        score = _score(reads)
        if score > best[0]:
            best = (score, reads, issues)
    return _finish([("", best[1], best[2])])


def parse_file(filename: str, content: bytes) -> dict:
    """Reads from an uploaded export (CSV, TSV, TXT, XLSX, XLS)."""
    ext = os.path.splitext(filename or "")[1].lower()
    if ext in (".xlsx", ".xlsm", ".xls"):
        from . import importer
        try:
            sheets = importer.read_raw(filename, content)
        except AnalysisError:
            raise
        except Exception as exc:
            raise AnalysisError(f"The workbook could not be opened: {exc}") from exc
        got = []
        for sh in sheets:
            reads, issues = _parse_sheet(sh["rows"])
            if reads:
                got.append((sh["name"], reads, issues))
        return _finish(got)
    for enc in ("utf-8-sig", "utf-16", "latin-1"):
        if enc == "utf-16" and not content.startswith((b"\xff\xfe", b"\xfe\xff")):
            continue
        try:
            return parse_text(content.decode(enc))
        except UnicodeDecodeError:
            continue
    raise AnalysisError("The file encoding could not be detected.")


# =================================================================== layout
def region_wells(spec, fmt: int) -> list[tuple[int, int]]:
    """"B2:D11", "A1, A3", ["A1", "B1"] → (row, column) pairs, row by row."""
    nr, nc = FORMATS[fmt]
    parts = spec if isinstance(spec, (list, tuple)) else re.split(r"[,;\s]+", str(spec or "").strip())
    out: list[tuple[int, int]] = []
    for part in parts:
        if not str(part).strip():
            continue
        ends = str(part).split(":")
        pos = [parse_well(e) for e in ends]
        if len(ends) > 2 or any(p is None for p in pos):
            raise AnalysisError(f"“{part}” is not a well or a block of wells (use e.g. B2 or B2:D11).")
        a, b = pos[0], pos[-1]
        for r in range(min(a[0], b[0]), max(a[0], b[0]) + 1):
            for c in range(min(a[1], b[1]), max(a[1], b[1]) + 1):
                if r >= nr or c >= nc:
                    raise AnalysisError(f"Well {well_id(r, c)} is not on a {fmt}-well plate.")
                out.append((r, c))
    return out


def _conc(v, well: str) -> float | None:
    if v is None or v == "":
        return None
    try:
        x = float(v)
    except (TypeError, ValueError):
        raise AnalysisError(f"The concentration of well {well} is not a number: {v!r}.") from None
    if not math.isfinite(x) or x < 0:
        raise AnalysisError(f"The concentration of well {well} must be zero or positive.")
    return x


def expand_layout(layout: dict | None, fmt: int) -> dict[str, dict]:
    """The layout as ``{well id: {role, name, conc, unit}}``; regions are applied
    in order, then per-well entries."""
    if fmt not in FORMATS:
        raise AnalysisError(f"Unknown plate format: {fmt}. Use 24, 48, 96, 384 or 1536.")
    layout = layout or {}
    out: dict[str, dict] = {}

    def put(r, c, role, name, conc, unit):
        w = well_id(r, c)
        if role not in ROLES:
            raise AnalysisError(f"Unknown well role “{role}”. Use one of: {', '.join(ROLES)}.")
        out[w] = {"role": role, "name": str(name or "").strip(), "conc": _conc(conc, w), "unit": str(unit or "").strip()}

    for reg in layout.get("regions") or []:
        cells = region_wells(reg.get("wells"), fmt)
        if not cells:
            continue
        series = reg.get("series")
        r0, r1 = min(r for r, _ in cells), max(r for r, _ in cells)
        c0, c1 = min(c for _, c in cells), max(c for _, c in cells)
        for r, c in cells:
            conc = reg.get("conc")
            if series:
                direction = series.get("direction", "right")
                steps = {"right": c - c0, "left": c1 - c, "down": r - r0, "up": r1 - r}
                if direction not in steps:
                    raise AnalysisError("A dilution series runs “right”, “left”, “down” or “up”.")
                try:
                    start, factor = float(series["start"]), float(series["factor"])
                except (KeyError, TypeError, ValueError):
                    raise AnalysisError("A dilution series needs a start concentration and a dilution factor.") from None
                if not (start > 0 and factor > 0):
                    raise AnalysisError("The start concentration and the dilution factor must be above zero.")
                conc = float(f"{start / factor ** steps[direction]:.12g}")
            put(r, c, reg.get("role", "sample"), reg.get("name"), conc, reg.get("unit"))
    nr, nc = FORMATS[fmt]
    for w, spec in (layout.get("wells") or {}).items():
        pos = parse_well(w)
        if pos is None or pos[0] >= nr or pos[1] >= nc:
            raise AnalysisError(f"Well {w} is not on a {fmt}-well plate.")
        put(pos[0], pos[1], (spec or {}).get("role", "sample"), (spec or {}).get("name"),
            (spec or {}).get("conc"), (spec or {}).get("unit"))
    return out


# ================================================================= analysis
def _stats(values) -> dict:
    v = np.asarray([x for x in values if x is not None], dtype=float)
    n = len(v)
    if not n:
        return {"n": 0, "mean": None, "sd": None, "cv": None, "median": None, "mad": None}
    mean = float(v.mean())
    sd = float(v.std(ddof=1)) if n > 1 else None
    med = float(np.median(v))
    return {"n": n, "mean": mean, "sd": sd,
            "cv": 100 * sd / abs(mean) if sd is not None and abs(mean) > 1e-12 else None,
            "median": med, "mad": float(np.median(np.abs(v - med))) * 1.4826 if n > 1 else None}


def quality(positive, negative) -> dict:
    """Assay-window statistics from the two sets of control wells.

    Z′ = 1 − 3(SDp + SDn) / |meanp − meann|            (Zhang, Chung & Oldenburg 1999)
    robust Z′: the same with medians and MAD × 1.4826
    signal window = (|meanp − meann| − 3(SDp + SDn)) / SD of the higher control
    S/B = higher mean / lower mean; S/N = (higher − lower) / SD of the lower control
    """
    p, n = _stats(positive), _stats(negative)
    out: dict = {"positive": p, "negative": n, "zprime": None, "zprime_robust": None, "signal_window": None,
                 "signal_background": None, "signal_noise": None, "verdict": None}
    if p["n"] < 2 or n["n"] < 2:
        return out
    hi, lo = (p, n) if p["mean"] >= n["mean"] else (n, p)
    span = hi["mean"] - lo["mean"]
    spread = 3 * (p["sd"] + n["sd"])
    if span > 0:
        out["zprime"] = 1 - spread / span
        out["signal_window"] = (span - spread) / hi["sd"] if hi["sd"] > 0 else None
        out["signal_noise"] = span / lo["sd"] if lo["sd"] > 0 else None
    rspan = abs(p["median"] - n["median"])
    if rspan > 0:
        out["zprime_robust"] = 1 - 3 * (p["mad"] + n["mad"]) / rspan
    if lo["mean"] > 0:
        out["signal_background"] = hi["mean"] / lo["mean"]
    z = out["zprime"]
    if z is None:
        out["verdict"] = "The two controls have the same mean: there is no assay window."
    elif z >= 0.5:
        out["verdict"] = "Z′ ≥ 0.5: the controls are well separated."
    elif z > 0:
        out["verdict"] = "0 < Z′ < 0.5: usable, but the control bands are close; single wells will be noisy."
    else:
        out["verdict"] = "Z′ ≤ 0: the control bands overlap; single wells cannot tell the two apart."
    return out


NORMALISATIONS = {
    "none": "Signal (blank-corrected)",
    "percent_effect": "Effect (%)",
    "percent_of_negative": "% of negative control",
    "fold": "Fold of negative control",
}


def _unit_label(units: set[str]) -> str:
    units = {u for u in units if u}
    return next(iter(units)) if len(units) == 1 else ""


def analyze(read: dict, layout: dict | None, settings: dict | None = None, reference: dict | None = None) -> dict:
    """Blank subtraction, normalisation, replicate statistics, quality control and
    the output tables for one read of a plate.

    settings
      blank       "mean" (default) | "median" | "none"
      normalise   "none" | "percent_effect" | "percent_of_negative" | "fold"
      reference   "subtract" (default) | "ratio" — how a ``reference`` read is applied
      cv_limit    replicate groups with a CV above this (%) are flagged (default 20)
    """
    s = settings or {}
    fmt = int((layout or {}).get("format") or read.get("format") or 96)
    if fmt not in FORMATS:
        raise AnalysisError(f"Unknown plate format: {fmt}.")
    nr, nc = FORMATS[fmt]
    values = read.get("values") or []
    if any(any(v is not None for v in line[nc:]) for line in values) or \
            any(any(v is not None for v in line) for line in values[nr:]):
        raise AnalysisError(f"The read has values outside a {fmt}-well plate. Choose a larger plate format.")
    wells = expand_layout(layout, fmt)
    warnings: list[str] = []

    def grid_value(g, r, c):
        v = g[r][c] if r < len(g) and c < len(g[r]) else None
        return None if v is None else float(v)

    raw: dict[str, float] = {}
    ref_op = s.get("reference", "subtract")
    for r in range(nr):
        for c in range(nc):
            v = grid_value(values, r, c)
            if v is not None and reference:
                ref = grid_value(reference.get("values") or [], r, c)
                if ref is None or (ref_op == "ratio" and ref == 0):
                    v = None
                else:
                    v = v / ref if ref_op == "ratio" else v - ref
            if v is not None:
                raw[well_id(r, c)] = v
    if not raw:
        raise AnalysisError("This read has no values.")

    used = {w: spec for w, spec in wells.items() if spec["role"] != "exclude"}
    if not used:
        warnings.append("No wells are marked yet. Select wells on the plate and give them a role.")
    missing = [w for w in used if w not in raw]
    if missing:
        warnings.append(f"{len(missing)} marked well(s) have no reading and are skipped: "
                        + ", ".join(missing[:10]) + (" …" if len(missing) > 10 else "") + ".")

    method = s.get("blank", "mean")
    if method not in ("mean", "median", "none"):
        raise AnalysisError("Blank subtraction is “mean”, “median” or “none”.")
    blanks = [raw[w] for w, spec in used.items() if spec["role"] == "blank" and w in raw]
    blank = 0.0
    if method != "none" and blanks:
        blank = float(np.mean(blanks) if method == "mean" else np.median(blanks))
    corrected = {w: v - blank for w, v in raw.items()}

    def of_role(role):
        return [corrected[w] for w, spec in used.items() if spec["role"] == role and w in corrected]

    pos, neg = of_role("positive"), of_role("negative")
    norm = s.get("normalise", "none")
    if norm not in NORMALISATIONS:
        raise AnalysisError("Normalisation is “none”, “percent_effect”, “percent_of_negative” or “fold”.")
    normalised: dict[str, float] = {}
    if norm != "none":
        if not neg:
            raise AnalysisError("Normalisation needs negative-control wells (for example vehicle only). "
                                "Mark them on the plate, or switch normalisation off.")
        mn = float(np.mean(neg))
        if norm == "percent_effect":
            if not pos:
                raise AnalysisError("Percent effect needs both negative controls (0 %) and positive controls "
                                    "(100 %). Mark positive-control wells, or use “% of negative control”.")
            mp = float(np.mean(pos))
            if abs(mn - mp) <= 1e-12 * max(abs(mn), abs(mp), 1.0):
                raise AnalysisError("The positive and negative controls have the same mean, so no percent "
                                    "effect can be calculated.")
            normalised = {w: 100 * (mn - v) / (mn - mp) for w, v in corrected.items()}
        else:
            if abs(mn) <= 1e-12:
                raise AnalysisError("The negative controls average zero after blank subtraction, so ratios to "
                                    "them are undefined.")
            k = 100.0 if norm == "percent_of_negative" else 1.0
            normalised = {w: k * v / mn for w, v in corrected.items()}
    shown = normalised if norm != "none" else corrected

    # ---- replicate groups (same role, name and concentration)
    cv_limit = float(s.get("cv_limit") or 20)
    groups: dict[tuple, dict] = {}
    for r in range(nr):
        for c in range(nc):
            w = well_id(r, c)
            spec = used.get(w)
            if not spec or w not in raw:
                continue
            name = spec["name"] or ROLE_NAMES[spec["role"]]
            key = (spec["role"], name, spec["conc"], spec["unit"])
            g = groups.setdefault(key, {"role": spec["role"], "name": name, "conc": spec["conc"],
                                        "unit": spec["unit"], "wells": [], "values": [], "shown": []})
            g["wells"].append(w)
            g["values"].append(corrected[w])
            g["shown"].append(shown[w])
    order = {r: i for i, r in enumerate(("standard", "sample", "positive", "negative", "blank"))}
    group_list = sorted(groups.values(), key=lambda g: (order[g["role"]], g["name"],
                                                         -1 if g["conc"] is None else g["conc"]))
    high_cv = []
    for g in group_list:
        st = _stats(g["values"])
        sh = _stats(g["shown"])
        g.update(n=st["n"], mean=st["mean"], sd=st["sd"], cv=st["cv"],
                 shown_mean=sh["mean"], shown_sd=sh["sd"])
        if st["cv"] is not None and st["cv"] > cv_limit and g["role"] != "blank":
            high_cv.append(f"{g['name']}{'' if g['conc'] is None else ' at %g' % g['conc']} ({st['cv']:.0f} %)")
    if high_cv:
        warnings.append(f"Replicate CV above {cv_limit:g} %: " + "; ".join(high_cv[:8])
                        + (f"; and {len(high_cv) - 8} more" if len(high_cv) > 8 else "") + ".")

    qc = quality(pos, neg)
    if (pos or neg) and (len(pos) < 2 or len(neg) < 2):
        warnings.append("Z′ and the signal window need at least two positive and two negative control wells.")

    return {
        "format": fmt, "read": read.get("name") or "Read", "reference": (reference or {}).get("name"),
        "blank": {"method": method, "value": blank if blanks and method != "none" else None, "n": len(blanks)},
        "normalise": norm, "value_label": NORMALISATIONS[norm],
        "wells": {w: {"raw": raw[w], "corrected": corrected[w],
                      "normalised": normalised.get(w), **(wells.get(w) or {})} for w in raw},
        "groups": [{k: v for k, v in g.items() if k not in ("values", "shown")} for g in group_list],
        "qc": qc,
        "tables": _tables(fmt, read, wells, used, raw, corrected, normalised, norm, group_list),
        "warnings": warnings,
    }


def _column(name, values, kind="continuous"):
    return {"name": name, "type": kind, "values": values}


def _unique_name(name: str, taken: set[str]) -> str:
    out, i = name, 1
    while out in taken:
        i += 1
        out = f"{name} ({i})"
    taken.add(out)
    return out


def _tables(fmt, read, wells, used, raw, corrected, normalised, norm, groups) -> dict:
    nr, nc = FORMATS[fmt]
    shown = normalised if norm != "none" else corrected
    label = NORMALISATIONS[norm]
    title = read.get("name") or "Plate"
    out: dict = {}

    # ---- dose–response: XY table, one data set per compound with replicate subcolumns
    dosed = [g for g in groups if g["role"] == "sample" and g["conc"] is not None]
    if dosed:
        unit = _unit_label({g["unit"] for g in dosed})
        names = list(dict.fromkeys(g["name"] for g in dosed))
        concs = sorted({g["conc"] for g in dosed})
        xname = f"Concentration ({unit})" if unit else "Concentration"
        columns = [_column(xname, concs)]
        info: list[dict] = [{"role": "x"}]
        taken = {xname}
        for name in names:
            by = {g["conc"]: [shown[w] for w in g["wells"]] for g in dosed if g["name"] == name}
            reps = max(len(v) for v in by.values())
            for k in range(reps):
                col = f"{name} – replicate {k + 1}" if reps > 1 else name
                columns.append(_column(_unique_name(col, taken),
                                       [by[x][k] if x in by and k < len(by[x]) else None for x in concs]))
                info.append({"role": "y", "set": name})
        out["dose_response"] = {"name": f"Dose–response – {title}", "columns": columns,
                                "table": {"kind": "xy", "yTitle": label, "columns": info}}
        if len({g["unit"] for g in dosed if g["unit"]}) > 1:
            out["dose_response"]["note"] = "The compounds use different units; convert them before comparing."

    # ---- standard curve: known concentrations, then the unknowns with an empty concentration
    standards = [g for g in groups if g["role"] == "standard" and g["conc"] is not None]
    if standards:
        unit = _unit_label({g["unit"] for g in standards})
        xname = f"Concentration ({unit})" if unit else "Concentration"
        sname, x, y = [], [], []
        for g in standards:
            for w in g["wells"]:
                sname.append(g["name"] if g["name"] != "Standard" else f"Standard {g['conc']:g}")
                x.append(g["conc"])
                y.append(corrected[w])
        unknowns: dict[str, list] = {}
        for g in groups:
            if g["role"] == "sample" and g["conc"] is None:
                unknowns.setdefault(g["name"], []).extend(corrected[w] for w in g["wells"])
        for name, vals in unknowns.items():
            sname.append(name)
            x.append(None)
            y.append(float(np.mean(vals)))
        out["standard_curve"] = {"name": f"Standard curve – {title}",
                                 "columns": [_column("Sample", sname, "nominal"), _column(xname, x),
                                             _column("Signal", y)],
                                 "unknowns": len(unknowns), "x": xname, "y": "Signal", "label": "Sample"}

    # ---- one line per replicate group
    if groups:
        cols = [_column("Sample", [g["name"] for g in groups], "nominal"),
                _column("Role", [ROLE_NAMES[g["role"]] for g in groups], "nominal"),
                _column("Concentration", [g["conc"] for g in groups]),
                _column("n", [g["n"] for g in groups]),
                _column("Mean signal", [g["mean"] for g in groups]),
                _column("SD", [g["sd"] for g in groups]),
                _column("CV (%)", [g["cv"] for g in groups])]
        if norm != "none":
            cols += [_column(f"Mean {label}", [g["shown_mean"] for g in groups]),
                     _column(f"SD of {label}", [g["shown_sd"] for g in groups])]
        out["summary"] = {"name": f"Replicates – {title}", "columns": cols}

    # ---- one line per well
    ids = [well_id(r, c) for r in range(nr) for c in range(nc) if well_id(r, c) in raw]
    spec = [wells.get(w) or {} for w in ids]
    cols = [_column("Well", ids, "nominal"),
            _column("Row", [re.match(r"[A-Z]+", w).group(0) for w in ids], "nominal"),
            _column("Column", [int(re.search(r"\d+", w).group(0)) for w in ids]),
            _column("Role", [ROLE_NAMES.get(p.get("role"), "") or None for p in spec], "nominal"),
            _column("Sample", [p.get("name") or None for p in spec], "nominal"),
            _column("Concentration", [p.get("conc") for p in spec]),
            _column("Raw", [raw[w] for w in ids]),
            _column("Blank-corrected", [corrected[w] for w in ids])]
    if norm != "none":
        cols.append(_column(label, [normalised[w] for w in ids]))
    out["wells"] = {"name": f"Wells – {title}", "columns": cols}

    # ---- the plate as a grid (rows A… × columns 1…), for a heat map graph
    rows = [r for r in range(nr) if any(well_id(r, c) in raw for c in range(nc))]
    cs = [c for c in range(nc) if any(well_id(r, c) in raw for r in range(nr))]
    grid = [_column("Row", [row_label(r) for r in rows], "nominal")]
    for c in cs:
        grid.append(_column(str(c + 1), [shown.get(well_id(r, c)) for r in rows]))
    out["grid"] = {"name": f"Plate – {title}", "columns": grid, "row": "Row",
                   "values": [str(c + 1) for c in cs], "label": label}
    return out
