"""Analysis registry.

Python analysis::

    @analysis(id="ttest", name="t test", category="Compare two groups",
              options=[*opt.group_layout(), ...])
    def run(ctx: Context) -> Results: ...

R analysis (schema declared in Python, computation in ``r/analyses/<script>``)::

    r_analysis(id="anova_oneway", name="One-way ANOVA", category="...",
               script="anova_oneway.R", options=[...], prepare=prepare_long,
               requires=["emmeans"])

``prepare(ctx) -> (DataFrame, options)`` lets Python normalise the data
layout before R sees it; see :func:`prepare_long` and friends.
"""
from __future__ import annotations

import importlib
import logging
import pkgutil
import traceback
from dataclasses import dataclass, field
from typing import Any, Callable

import pandas as pd

from . import options as opt
from .context import Context
from .dataset import frame_to_r, jsonable, to_frame
from .errors import AnalysisError
from .results import Results, normalize

log = logging.getLogger("analysis_ui")

# Order in which categories appear in the Analyze menu.
CATEGORIES = [
    "Describe & explore",
    "Compare two groups",
    "Compare three or more groups",
    "Factorial & repeated measures",
    "Correlation & regression",
    "Curve fitting",
    "Categorical data",
    "Survival",
    "Diagnostics & agreement",
    "Multivariate",
    "Drug discovery",
    "Planning",
]


@dataclass
class AnalysisDef:
    id: str
    name: str
    category: str
    engine: str                      # "python" | "r"
    options: list[dict]
    description: str = ""
    func: Callable[[Context], Results] | None = None
    script: str | None = None
    prepare: Callable[[Context], tuple[pd.DataFrame, dict]] | None = None
    requires: list[str] = field(default_factory=list)
    keywords: str = ""

    def public(self) -> dict:
        from .rbridge import r_has, r_info
        available, reason = True, None
        if self.engine == "r":
            if not r_info()["available"]:
                available, reason = False, "R is not installed"
            elif not r_has(*self.requires):
                missing = [p for p in self.requires if not r_has(p)]
                available, reason = False, "Missing R package(s): " + ", ".join(missing)
        from .. import help as _help
        guide = _help.analysis_guide(self.id)
        options = _help.apply_option_help(self.options, _help.common_option_help(), (guide or {}).get("options"))
        return {"id": self.id, "name": self.name, "category": self.category,
                "engine": self.engine, "description": self.description,
                "keywords": self.keywords, "options": options, "guide": _help.public_guide(guide),
                "available": available, "unavailable_reason": reason}


ANALYSES: dict[str, AnalysisDef] = {}


def _register(d: AnalysisDef):
    if d.id in ANALYSES:
        raise ValueError(f"Duplicate analysis id: {d.id}")
    names = [o["name"] for o in d.options]
    if len(names) != len(set(names)):
        raise ValueError(f"Duplicate option names in analysis {d.id}")
    if d.category not in CATEGORIES:
        raise ValueError(f"Unknown category {d.category!r} for analysis {d.id}")
    ANALYSES[d.id] = d


def analysis(*, id: str, name: str, category: str, options: list[dict],
             description: str = "", keywords: str = ""):
    def deco(func):
        _register(AnalysisDef(id=id, name=name, category=category, engine="python",
                              options=options, description=description, func=func,
                              keywords=keywords))
        return func
    return deco


def r_analysis(*, id: str, name: str, category: str, script: str, options: list[dict],
               description: str = "", prepare=None, requires: list[str] | None = None,
               keywords: str = ""):
    _register(AnalysisDef(id=id, name=name, category=category, engine="r",
                          options=options, description=description, script=script,
                          prepare=prepare, requires=list(requires or []),
                          keywords=keywords))


# ---- ready-made prepare functions for R analyses --------------------------

def prepare_long(ctx: Context):
    """Data frame with ``value`` and ``group`` (factor) columns."""
    return ctx.long(), ctx.options


def prepare_long_subject(ctx: Context):
    """``value``, ``group`` and ``subject`` columns (complete subjects only)."""
    wide = ctx.paired(complete=True)
    if len(wide) < 2:
        raise AnalysisError("At least two subjects with values in every condition are needed.")
    long = wide.reset_index().melt(id_vars="subject", var_name="group", value_name="value")
    long["group"] = pd.Categorical(long["group"], categories=list(wide.columns))
    long["subject"] = pd.Categorical(long["subject"].astype(str))
    return long, ctx.options


# ---- running --------------------------------------------------------------

def clean_options(schema: list[dict], given: dict | None) -> dict:
    """Fill defaults, drop unknown keys and coerce simple types."""
    given = given or {}
    out: dict[str, Any] = {}
    for o in schema:
        name, kind = o["name"], o["type"]
        v = given.get(name, o["default"])
        if kind in ("number", "integer"):
            if v in ("", None):
                v = None if o.get("nullable") else o["default"]
            else:
                try:
                    v = float(v)
                    if kind == "integer":
                        v = int(round(v))
                except (TypeError, ValueError):
                    v = o["default"]
                if v is not None and o.get("min") is not None and v < o["min"]:
                    v = o["min"]
                if v is not None and o.get("max") is not None and v > o["max"]:
                    v = o["max"]
        elif kind == "bool":
            v = bool(v)
        elif kind == "choice":
            v = o.get("aliases", {}).get(v, v) if isinstance(v, str) else v
            if v not in [c["value"] for c in o["choices"]]:
                v = o["default"]
        elif kind == "variables":
            v = [x for x in (v or []) if x]
        elif kind in ("text", "level", "color"):
            v = "" if v is None else str(v)
        elif kind == "variable":
            v = v or None
        out[name] = v
    # preserve private keys (used internally, e.g. "_brackets")
    for k, v in given.items():
        if k.startswith("_"):
            out[k] = v
    return out


# Why an analysis cannot work from a table of means, SDs and N.
_RANKS = "it ranks the individual values, and ranks cannot be worked out from means and SDs"
_PAIRS = ("it needs to know which values belong to the same subject, and a summary table only has the mean and "
          "spread of each group")
RAW_ONLY = {"mann_whitney": _RANKS, "kruskal_wallis": _RANKS, "friedman": _RANKS, "wilcoxon_paired": _RANKS,
            "ks_two_sample": "it compares the distributions of the individual values",
            "ttest_paired": _PAIRS, "anova_rm_oneway": _PAIRS, "anova_mixed": _PAIRS}


def _check_summary_support(d: "AnalysisDef", options: dict | None) -> None:
    """A friendly refusal when summary data reach an analysis that needs raw values."""
    if (options or {}).get("layout") != "summary":
        return
    if any(o["name"] == "layout" and any(c["value"] == "summary" for c in o["choices"]) for o in d.options):
        return
    why = RAW_ONLY.get(d.id, "it works on the individual values")
    raise AnalysisError(
        f"This analysis ({d.name}) needs the raw values: {why}. Enter every value (one column per group, or one row per value). "
        "From means, SDs and N you can run unpaired t tests, one-way and two-way ANOVA, multiple t tests "
        "and descriptive statistics, and draw graphs.")


def discover():
    """Import every module in ``analysis_ui.analyses`` (registers analyses)."""
    from .. import analyses
    for mod in pkgutil.iter_modules(analyses.__path__):
        importlib.import_module(f"{analyses.__name__}.{mod.name}")


def run_analysis(analysis_id: str, data: dict | None, options: dict | None) -> dict:
    """Run one analysis. Always returns a dict; never raises for user errors."""
    d = ANALYSES.get(analysis_id)
    if d is None:
        return {"status": "error", "message": f"Unknown analysis: {analysis_id}"}
    try:
        _check_summary_support(d, options)
        opts = clean_options(d.options, options)
        ctx = Context(to_frame(data), opts)
        ctx._labels = {o["name"]: o["label"] for o in d.options}
        if d.engine == "python":
            assert d.func is not None
            from .plotstyle import MPL_LOCK
            with MPL_LOCK:
                try:
                    res = normalize(d.func(ctx))
                finally:
                    # figures an analysis created but never attached must not pile up
                    import matplotlib.pyplot as plt
                    plt.close("all")
        else:
            from .rbridge import pool
            if d.prepare:
                df, opts = d.prepare(ctx)
            else:
                df = ctx.df
            res = normalize(pool().call({
                "kind": "analysis", "script": d.script,
                "data": frame_to_r(df), "options": jsonable(opts)}))
        return {"status": "ok", "results": res}
    except AnalysisError as exc:
        return {"status": "error", "message": str(exc)}
    except Exception as exc:  # unexpected: keep the UI alive, log the trace
        log.error("Analysis %s failed:\n%s", analysis_id, traceback.format_exc())
        return {"status": "error",
                "message": f"{type(exc).__name__}: {exc}"}
