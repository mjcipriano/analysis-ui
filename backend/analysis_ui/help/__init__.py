"""In-app help: guides that explain and teach.

Everything here is content, kept apart from the code that computes:

``analyses/<analysis id>.json``  a guide for one analysis (see GUIDE_FIELDS)
``graphs/<graph id>.json``       a guide for one graph type
``style_options.json``           help for the look-and-feel options every graph shares
``glossary.json``                statistical terms in plain language
``chooser.json``                 the "Which analysis should I use?" decision tree
``figures.json``                 the guide to making figures (topics with text and points)

A guide may carry an ``options`` section that adds a tooltip (``help``), a
longer explanation (``info``) and a description of every choice (``choices``)
to the options of that analysis or graph; :func:`apply_option_help` merges
them into the option schema that the app receives.
"""
from __future__ import annotations

import copy
import json
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent

#: analysis guide fields (all strings are plain text; short paragraphs)
GUIDE_FIELDS = {
    "summary": "str  – one sentence: the question this analysis answers, in plain language",
    "when": "[str] – use it when … (2–5 bullets)",
    "data": "str  – what the table must look like (both layouts where relevant)",
    "assumptions": "[{text, check}] – each assumption, and how to check it / what to do when it fails",
    "alternatives": "[{analysis, when}] – other analyses (ids) and when to prefer them",
    "interpret": "[str] – how to read the main results, in order",
    "report": "str  – a model sentence for a paper, with placeholders",
    "pitfalls": "[str] – common mistakes",
    "details": "str  – for statisticians: exact method, variants, formulas in words, software equivalents",
    "references": "[str]",
    "options": "{option: {help, info, choices: {value: text}}}",
    "sample": "str  – id of a bundled sample dataset that suits this analysis",
}


def _load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


@lru_cache(maxsize=None)
def analysis_guide(analysis_id: str) -> dict | None:
    p = HERE / "analyses" / f"{analysis_id}.json"
    return _load(p) if p.exists() else None


@lru_cache(maxsize=None)
def graph_guide(graph_id: str) -> dict | None:
    p = HERE / "graphs" / f"{graph_id}.json"
    return _load(p) if p.exists() else None


@lru_cache(maxsize=1)
def style_option_help() -> dict:
    p = HERE / "style_options.json"
    return _load(p) if p.exists() else {}


@lru_cache(maxsize=1)
def common_option_help() -> dict:
    """Help for options that mean the same thing everywhere (data layout, alpha …)."""
    p = HERE / "common_options.json"
    return _load(p) if p.exists() else {}


@lru_cache(maxsize=1)
def glossary() -> list[dict]:
    p = HERE / "glossary.json"
    return _load(p)["terms"] if p.exists() else []


@lru_cache(maxsize=1)
def figure_guide() -> dict:
    p = HERE / "figures.json"
    return _load(p) if p.exists() else {}


@lru_cache(maxsize=1)
def chooser() -> dict:
    p = HERE / "chooser.json"
    return _load(p) if p.exists() else {}


def apply_option_help(options: list[dict], *overlays: dict | None) -> list[dict]:
    """Return a copy of an option schema with ``help`` / ``info`` /
    ``choice_help`` filled in from the overlays (later overlays win; a help
    text written next to the option in code is kept unless an overlay gives one)."""
    out = copy.deepcopy(options)
    for o in out:
        for ov in overlays:
            entry = (ov or {}).get(o["name"])
            if not entry:
                continue
            if entry.get("help"):
                o["help"] = entry["help"]
            if entry.get("info"):
                o["info"] = entry["info"]
            if entry.get("choices") and o.get("choices"):
                o["choice_help"] = {c["value"]: entry["choices"][c["value"]] for c in o["choices"] if c["value"] in entry["choices"]}
    return out


def public_guide(guide: dict | None) -> dict | None:
    """The guide without its option overlay (that part travels with the options)."""
    if not guide:
        return None
    return {k: v for k, v in guide.items() if k != "options"}
