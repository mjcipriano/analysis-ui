"""Shared machinery of the validation suite.

A *case* runs one analysis through ``run_analysis`` (exactly what the app does)
on a reference problem and records *checks*: a reference value, the app's value
and the agreement required. ``test_validation.py`` runs every case in pytest;
``scripts/validation_report.py`` runs the same cases and writes
``docs/validation.md``, so the report cannot say anything the tests do not.

Kinds of evidence
    certified    values certified by NIST (Statistical Reference Datasets)
    published    reference values printed in a publication or shipped, as the
                 expected output, with an independent statistics library
    independent  the same quantity computed here by other code: R's own
                 functions for an analysis the app runs in Python, Python
                 libraries (or the written-out formula) for one it runs in R
"""
from __future__ import annotations

import json
import math
import subprocess
import tempfile
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Callable

import numpy as np

from analysis_ui.core import rbridge, registry

registry.discover()


def rscript() -> str | None:
    """The same ``Rscript`` the app itself would use."""
    return rbridge.find_rscript()[0]

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"

EVIDENCE = ("certified", "published", "independent")


# ------------------------------------------------------------------- records
@dataclass
class Check:
    quantity: str
    reference: object
    value: object
    digits: float | None = None        # significant digits required
    abs_tol: float | None = None       # or an absolute tolerance
    note: str = ""

    @property
    def agreement(self) -> float | None:
        """Agreeing significant digits (log relative error), at most 15.

        For a reference value of zero this is the log absolute error."""
        r, v = self.reference, self.value
        if isinstance(r, str) or isinstance(v, str) or r is None or v is None:
            return None
        r, v = float(r), float(v)
        if not (math.isfinite(r) and math.isfinite(v)):
            return None
        if r == v:
            return 15.0
        err = abs(v - r) / (abs(r) if r != 0 else 1.0)
        return max(0.0, min(15.0, -math.log10(err)))

    @property
    def passed(self) -> bool:
        r, v = self.reference, self.value
        if isinstance(r, str):
            return r == v
        if r is None or (isinstance(r, float) and math.isnan(r)):
            return v is None or (isinstance(v, float) and math.isnan(v))
        if v is None:
            return False
        r, v = float(r), float(v)
        if math.isinf(r):
            return r == v
        if self.abs_tol is not None:
            return abs(v - r) <= self.abs_tol
        return self.agreement is not None and self.agreement >= self.digits

    @property
    def tolerance(self) -> str:
        if isinstance(self.reference, str):
            return "identical"
        if self.abs_tol is not None:
            return f"±{self.abs_tol:g}"
        return f"{self.digits:g} digits"


@dataclass
class Case:
    id: str
    analyses: tuple[str, ...]
    title: str
    evidence: str
    source: str
    func: Callable[["Recorder"], None]


@dataclass
class Recorder:
    case: Case
    checks: list[Check] = field(default_factory=list)
    declined: str = ""                 # the app's message when it declines the problem
    remarks: list[str] = field(default_factory=list)

    def check(self, quantity: str, reference, value, digits: float = 8, abs_tol: float | None = None,
              note: str = "") -> None:
        if isinstance(reference, np.generic):
            reference = reference.item()
        if isinstance(value, np.generic):
            value = value.item()
        self.checks.append(Check(quantity, reference, value, None if abs_tol is not None else digits, abs_tol, note))

    def each(self, quantity: str, reference, value, digits: float = 8, abs_tol: float | None = None,
             note: str = "") -> None:
        """One check per element of two equally long sequences."""
        reference, value = list(reference), list(value)
        assert len(reference) == len(value), f"{quantity}: {len(reference)} reference values, {len(value)} from the app"
        for i, (r, v) in enumerate(zip(reference, value)):
            self.check(f"{quantity} [{i + 1}]", r, v, digits, abs_tol, note if i == 0 else "")

    def remark(self, text: str) -> None:
        self.remarks.append(text)

    @property
    def failures(self) -> list[Check]:
        return [c for c in self.checks if not c.passed]


CASES: list[Case] = []


def case(analyses, title: str, evidence: str, source: str):
    """Register a validation case. ``analyses``: id (or tuple of ids) it covers."""
    if isinstance(analyses, str):
        analyses = (analyses,)
    assert evidence in EVIDENCE, evidence

    def deco(func):
        cid = f"{analyses[0]}-{func.__name__.lstrip('_')}"
        assert cid not in {c.id for c in CASES}, cid
        CASES.append(Case(cid, tuple(analyses), title, evidence, source, func))
        return func

    return deco


def run_case(c: Case) -> Recorder:
    rec = Recorder(c)
    c.func(rec)
    return rec


def load_cases() -> list[Case]:
    """Import every ``vcases_*.py`` module (each registers its cases)."""
    import importlib
    import sys
    if str(HERE) not in sys.path:
        sys.path.insert(0, str(HERE))
    for path in sorted(HERE.glob("vcases_*.py")):
        importlib.import_module(path.stem)
    return CASES


# ------------------------------------------------------------------- the app
def wire(columns: dict) -> dict:
    """``{name: values}`` → the data format the browser sends."""
    out = []
    for name, values in columns.items():
        values = [None if isinstance(v, float) and math.isnan(v) else (v.item() if isinstance(v, np.generic) else v)
                  for v in values]
        numeric = all(v is None or (isinstance(v, (int, float)) and not isinstance(v, bool)) for v in values)
        out.append({"name": name, "type": "continuous" if numeric else "nominal", "values": values})
    return {"columns": out}


class Output:
    """Tables of one analysis result."""

    def __init__(self, result: dict):
        self.elements = result["elements"]

    def tables(self, title: str) -> list[dict]:
        return [e for e in self.elements if e["type"] == "table" and e["title"].startswith(title)]

    def rows(self, title: str) -> list[dict]:
        found = self.tables(title)
        assert found, f"no table “{title}”; tables: {[e['title'] for e in self.elements if e['type'] == 'table']}"
        return found[0]["rows"]

    def row(self, title: str, **where) -> dict:
        """The first row of a table whose cells start with the given text."""
        rows = self.rows(title)
        for row in rows:
            if all(str(row.get(k, "")).startswith(str(v)) for k, v in where.items()):
                return row
        raise AssertionError(f"no row {where} in “{title}”: {rows[:6]}")


def app(analysis_id: str, data: dict, **options) -> Output:
    """Run an analysis as the app does. Plots are switched off where possible."""
    names = {o["name"] for o in registry.ANALYSES[analysis_id].options}
    for key in ("show_plot", "diag_plots", "show_resid", "show_residuals", "resid_plots", "qq_plot"):
        if key in names:
            options.setdefault(key, False)
    res = registry.run_analysis(analysis_id, wire(data), options)
    assert res["status"] == "ok", f"{analysis_id}: {res.get('message')}"
    return Output(res["results"])


def app_error(analysis_id: str, data: dict, **options) -> str:
    res = registry.run_analysis(analysis_id, wire(data), options)
    assert res["status"] == "error", f"{analysis_id} was expected to decline this problem"
    return res["message"]


# ------------------------------------------------------------------- R
_R_PRELUDE = """
suppressPackageStartupMessages(library(jsonlite))
args <- commandArgs(trailingOnly = TRUE)
inp <- fromJSON(args[1])
out <- list()
"""


def R(code: str, **inputs) -> dict:
    """Run R code in a fresh R process. ``inp$name`` holds the inputs; what the
    code puts in ``out`` comes back."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / "in.json").write_text(json.dumps(inputs or {"none": 0}, default=lambda v: np.asarray(v).tolist()),
                                     encoding="utf-8")
        (tmp / "code.R").write_text(
            _R_PRELUDE + code + "\nwriteLines(toJSON(out, digits = NA, auto_unbox = TRUE, na = 'null'), args[2], "
            "useBytes = TRUE)\n", encoding="utf-8")
        proc = subprocess.run([rscript(), "--vanilla", "code.R", "in.json", "out.json"], cwd=tmp,
                              capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600)
        assert proc.returncode == 0, "R failed:\n" + proc.stderr[-3000:]
        return json.loads((tmp / "out.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=None)
def _rdata(name: str, package: str) -> str:
    return json.dumps(R(f"out$d <- as.data.frame({package}::{name})"))


def rdata(name: str, package: str = "datasets") -> dict[str, list]:
    """A data set that ships with R or one of its packages, as columns."""
    rows = json.loads(_rdata(name, package))["d"]
    cols: dict[str, list] = {}
    for key in dict.fromkeys(k for row in rows for k in row):
        cols[key] = [row.get(key) for row in rows]
    return cols
