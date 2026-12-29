"""Bring-your-own-key AI: a thin proxy to any OpenAI-compatible
``/chat/completions`` endpoint (OpenAI, Azure OpenAI, OpenRouter, Together,
Groq, a local Ollama / LM Studio / vLLM server …), plus the AI-assisted
import planner.

The key is supplied per request by the browser (it is kept in the browser's
local storage) or by the server environment:

    AUI_OPENAI_BASE_URL   default https://api.openai.com/v1
    AUI_OPENAI_API_KEY
    AUI_OPENAI_MODEL      default gpt-4o-mini
"""
from __future__ import annotations

import json
import os
import re

import httpx

from .core.errors import AnalysisError

DEFAULT_BASE = "https://api.openai.com/v1"
DEFAULT_MODEL = "gpt-4o-mini"
TIMEOUT = float(os.environ.get("AUI_AI_TIMEOUT", "120"))


def resolve_config(cfg: dict | None) -> dict:
    cfg = cfg or {}
    def address(url: str) -> str:
        url = url.strip().rstrip("/")
        return url[: -len("/chat/completions")] if url.endswith("/chat/completions") else url

    own = address(os.environ.get("AUI_OPENAI_BASE_URL") or DEFAULT_BASE)
    base = address(cfg.get("base_url") or own)
    # the server's own key goes only to the server's own AI address, never to one a caller names
    key = (cfg.get("api_key") or (os.environ.get("AUI_OPENAI_API_KEY") if base == own else "") or "").strip()
    model = (cfg.get("model") or os.environ.get("AUI_OPENAI_MODEL") or DEFAULT_MODEL).strip()
    if not re.match(r"^https?://", base):
        raise AnalysisError("The AI server address must start with http:// or https://.")
    return {"base_url": base, "api_key": key, "model": model}


def server_config() -> dict:
    """What the server itself is configured with (never returns the key)."""
    return {"configured": bool(os.environ.get("AUI_OPENAI_API_KEY") or os.environ.get("AUI_OPENAI_BASE_URL")),
            "base_url": os.environ.get("AUI_OPENAI_BASE_URL") or DEFAULT_BASE,
            "model": os.environ.get("AUI_OPENAI_MODEL") or DEFAULT_MODEL,
            "has_key": bool(os.environ.get("AUI_OPENAI_API_KEY"))}


def chat(cfg: dict | None, messages: list[dict], tools: list[dict] | None = None,
         temperature: float | None = 0.2, json_mode: bool = False, max_tokens: int | None = None) -> dict:
    """One chat-completion call. Returns the assistant message
    (``{"role", "content", "tool_calls"?}``). Raises AnalysisError with a
    readable message on any failure."""
    c = resolve_config(cfg)
    body: dict = {"model": c["model"], "messages": messages}
    if tools:
        body["tools"] = tools
    if temperature is not None:
        body["temperature"] = temperature
    if json_mode:
        body["response_format"] = {"type": "json_object"}
    if max_tokens:
        body["max_tokens"] = max_tokens
    headers = {"Content-Type": "application/json"}
    if c["api_key"]:
        headers["Authorization"] = f"Bearer {c['api_key']}"
    url = c["base_url"] + "/chat/completions"

    def post(payload):
        try:
            return httpx.post(url, json=payload, headers=headers, timeout=TIMEOUT)
        except httpx.TimeoutException:
            raise AnalysisError(f"The AI server did not answer within {int(TIMEOUT)} seconds.") from None
        except httpx.HTTPError as exc:
            raise AnalysisError(f"Could not reach the AI server at {c['base_url']} ({type(exc).__name__}). "
                                "Check the address in AI settings.") from None

    res = post(body)
    # some servers reject optional parameters; retry once without them
    if res.status_code == 400 and ("temperature" in body or "response_format" in body):
        slim = {k: v for k, v in body.items() if k not in ("temperature", "response_format")}
        retry = post(slim)
        if retry.status_code < 400:
            res = retry
    if res.status_code >= 400:
        detail = ""
        try:
            err = res.json().get("error")
            detail = err.get("message") if isinstance(err, dict) else str(err or "")
        except Exception:
            detail = res.text[:300]
        if res.status_code in (401, 403):
            raise AnalysisError("The AI server rejected the API key. Check it in AI settings."
                                + (f" ({detail})" if detail else ""))
        if res.status_code == 404:
            raise AnalysisError(f"The AI server has no chat endpoint at {url}, or the model “{c['model']}” "
                                "does not exist there." + (f" ({detail})" if detail else ""))
        if res.status_code == 429:
            raise AnalysisError("The AI server is rate-limiting or out of quota." + (f" ({detail})" if detail else ""))
        raise AnalysisError(f"The AI server returned an error ({res.status_code})." + (f" {detail}" if detail else ""))
    try:
        data = res.json()
        msg = data["choices"][0]["message"]
    except Exception:
        raise AnalysisError("The AI server sent an answer that is not in the OpenAI chat format.") from None
    out = {"role": "assistant", "content": msg.get("content") or ""}
    if msg.get("tool_calls"):
        out["tool_calls"] = msg["tool_calls"]
    return {"message": out, "usage": data.get("usage"), "model": data.get("model") or c["model"]}


# ---------------------------------------------------------------- AI import
IMPORT_SYSTEM = """You structure messy spreadsheet data for a statistics program. You are shown the raw cells of one or \
more sheets (rows labelled r0, r1, …; columns c0, c1, …; empty cells shown as nothing between separators). Decide which \
rectangular blocks are real data tables and how to read each one. You never retype data values: you only return a plan \
that names row and column ranges, and the program copies the values itself.

Return ONLY a JSON object:
{"summary": "one or two sentences describing what the file contains",
 "tables": [{
   "name": "short descriptive table name",
   "sheet": 0,                      // index of the sheet shown
   "header_rows": [3],              // rows holding column titles (several rows are joined with a space); [] if none
   "first_row": 4, "last_row": 27,  // first and last DATA row, inclusive (leave out totals, notes, blank and unit rows)
   "first_col": 0, "last_col": 5,   // first and last column, inclusive
   "transpose": false,              // true when each ROW is a variable/group and columns are observations
   "column_names": ["Dose (mg)", ...],   // optional: clean names in order, one per kept column (after transposing)
   "column_types": {"Dose (mg)": "continuous"},  // optional overrides: continuous | nominal | ordinal
   "note": "anything the user should know (e.g. units row skipped, merged header)",
   "suggest_analysis": "analysis id or empty", "suggest_graph": "graph id or empty"
 }]}

Rules: prefer one tidy table per logical data set; a block of replicate columns per group is ONE table (keep it wide, one \
column per group). Skip title lines, comments, blank spacer rows/columns, summary rows (mean, SD, n, total) and footnotes. \
If the last shown row is not the end of the sheet (the sheet has more rows than shown), set last_row to the sheet's final \
row index given in the sheet header unless a footer is visible. Use units from a units row in the column names, e.g. \
"Conc (µM)". ID-like columns (subject, sample, gene) are nominal. Dates are nominal."""


def _preview(raw: list[dict], max_rows: int = 45, tail: int = 6, max_cols: int = 30, max_cell: int = 28) -> str:
    parts = []
    for si, sheet in enumerate(raw):
        rows = sheet["rows"]
        n, width = len(rows), max((len(r) for r in rows), default=0)
        parts.append(f"=== sheet {si}: “{sheet['name']}” — {n} rows (r0–r{max(n - 1, 0)}), {width} columns ===")
        shown = list(range(min(n, max_rows)))
        if n > max_rows:
            shown += list(range(max(n - tail, max_rows), n))
        last = -1
        for i in shown:
            if i != last + 1:
                parts.append(f"… rows r{last + 1}–r{i - 1} not shown (same layout as above) …")
            cells = [("" if c is None else str(c))[:max_cell] for c in rows[i][:max_cols]]
            while cells and cells[-1] == "":
                cells.pop()
            parts.append(f"r{i}: " + " | ".join(cells))
            last = i
        if width > max_cols:
            parts.append(f"(columns c{max_cols}–c{width - 1} not shown)")
    return "\n".join(parts)


def _extract_json(text: str) -> dict:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\s*|\s*```$", "", text)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", text, re.S)
        if m:
            try:
                return json.loads(m.group(0))
            except json.JSONDecodeError:
                pass
    raise AnalysisError("The AI did not return a usable import plan. Try again, or import the file without AI.")


def plan_import(cfg: dict | None, raw: list[dict], hint: str = "", catalog_hint: str = "") -> dict:
    """Ask the model how to read the raw sheets. Returns the plan dict."""
    user = _preview(raw)
    if hint.strip():
        user += f"\n\nThe user says: {hint.strip()}"
    if catalog_hint:
        user += f"\n\nAvailable analysis ids: {catalog_hint}"
    out = chat(cfg, [{"role": "system", "content": IMPORT_SYSTEM}, {"role": "user", "content": user}],
               temperature=0, json_mode=True)
    plan = _extract_json(out["message"]["content"] or "")
    if not isinstance(plan.get("tables"), list) or not plan["tables"]:
        raise AnalysisError("The AI could not find a data table in this file. Import it without AI instead.")
    return plan
