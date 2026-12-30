"""``analysis-ui-mcp``: a Model Context Protocol server for Analysis UI.

It lets an MCP client (Claude Desktop, Claude Code, …) start the app, load
data into it, run analyses, make and restyle graphs, build multi-panel figures
and look at the results.

The server speaks MCP over stdio and talks to the Analysis UI HTTP server:
``AUI_URL`` when set, else the running desktop application (found through its
lock file), else ``http://127.0.0.1:8765``.

* catalog and "headless" tools call the HTTP API directly;
* app-control tools are relayed to the open browser window through
  ``POST /api/agent/call`` (see ``docs/agent-actions.md``).

Nothing is ever printed to stdout except the MCP protocol itself.
"""
from __future__ import annotations

import difflib
import json
import math
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import httpx

from . import desktop

try:                                    # mcp 1.x
    from mcp.server.fastmcp import FastMCP, Image
except ImportError:                     # mcp 2.x renamed FastMCP to MCPServer
    from mcp.server.mcpserver import Image, MCPServer as FastMCP

DEFAULT_URL = "http://127.0.0.1:8765"
MAX_TEXT = 14000            # characters returned by one tool call
MAX_ROWS = 40               # rows shown per result table
FORMATS = ("png", "svg", "pdf", "tiff", "jpg")
DESKTOP_WAIT = 45.0         # seconds start_app waits for the desktop application and its window

INSTRUCTIONS = """\
Analysis UI is a point-and-click statistics and graphing app (Python + R). \
These tools let you operate the app that the user sees on their screen.

Typical workflow:
1. start_app - starts the app if needed and opens its window. App-control tools need that window \
to be open; if a tool says it is closed, call start_app again or ask the user to open Analysis UI.
2. Load data: import_file (a local CSV/Excel/SPSS/... file), create_table (values you have), import_text, \
or load_sample (list_samples). Give create_table a `kind` (column, grouped, xy, contingency, survival, parts, \
variables, nested): analyses and graphs of such a table fill in their data columns by themselves.
3. get_state - see tables (with column names and types), analyses, graphs, layouts and styles.
4. list_analyses / list_graph_types to pick one, then describe_analysis / describe_graph_type to learn its \
options BEFORE add_analysis / add_graph. Options you omit are filled in automatically.
5. get_graph_image to look at a graph; set_options to change titles, colours, axes, error bars, …
6. apply_style for a consistent look across graphs (list_styles), create_layout for multi-panel figures, \
get_layout_image to check them.
7. export_graph / export_layout to save PNG, SVG, PDF, TIFF or JPG files.

Schematics and figure finishing: create_schematic (empty, or from a template), search_icons, \
add_figure_elements (text, icons, arrows that stay attached to objects, shapes, own polygons and curves), \
set_image_display (brightness and colour of microscopy or blot images; report what was applied).

Curve fitting: nonlinear_regression fits built-in or typed equations to each data set; global_curve_fit fits \
several data sets together with shared parameters (binding kinetics, enzyme inhibition, Ki).

Drug discovery: analyze_plate reads a plate-reader export, takes the plate layout and returns blank-corrected, \
normalised values, Z′ and (with `create`) dose-response or standard-curve tables; read_plate shows what is in a file. \
Analyses drug_synergy (Bliss, HSA, Loewe, ZIP, combination index) and pk_nca (pharmacokinetics); graph types \
synergy_map, synergy_surface, spider and swimmer.

Tables, analyses, graphs and layouts can be referred to by id or by name everywhere. \
run_analysis_on_data and render_graph_from_data work without an app window (nothing is added to the project).
"""

mcp = FastMCP("analysis-ui", instructions=INSTRUCTIONS)

import logging  # noqa: E402

logging.getLogger("httpx").setLevel(logging.WARNING)      # no per-request log lines on stderr

_started: subprocess.Popen | None = None      # the server process started by start_app
_catalog_cache: dict[str, tuple[float, dict]] = {}


TOOLS: dict[str, str] = {}              # name -> first line of its description, filled by @tool


def _tool(fn):
    """Register a tool without a structured-output schema (text / image only)."""
    TOOLS[fn.__name__] = " ".join((fn.__doc__ or "").split("\n\n")[0].split())
    try:
        mcp.tool(structured_output=False)(fn)
    except TypeError:                   # older SDKs have no structured_output switch
        mcp.tool()(fn)
    return fn


# --------------------------------------------------------------------- HTTP
class ToolError(Exception):
    """A foreseeable failure; its text is returned to the model as the tool result."""


def base_url() -> str:
    """``AUI_URL`` if set; else the running desktop application (its lock file names the port); else the
    address of ``analysis-ui``."""
    url = os.environ.get("AUI_URL")
    if url:
        return url.rstrip("/")
    lock = _desktop_instance()
    return f"http://{desktop.HOST}:{lock['port']}" if lock else DEFAULT_URL


def _desktop_instance() -> dict | None:
    """The lock of the running desktop application, if one answers."""
    return desktop.running_instance(desktop.user_data_dir(), timeout=1.0)


def _desktop_install() -> bool:
    """Is it the desktop application that start_app should open (and not ``analysis-ui`` in a browser)?"""
    if getattr(sys, "frozen", False) or os.environ.get("AUI_MCP_APP") == "desktop":
        return True
    return not os.environ.get("AUI_URL") and _desktop_instance() is not None


def _not_running() -> str:
    if _desktop_install() and not os.environ.get("AUI_URL"):
        return ("Analysis UI is not running (its window was closed, or it has not been opened yet). Call start_app "
                "to open it, then try again.")
    return (f"Analysis UI is not running at {base_url()}. Call start_app first "
            "(or set the AUI_URL environment variable if it runs elsewhere).")


def _request(method: str, path: str, timeout: float = 60.0, **kw) -> httpx.Response:
    try:
        with httpx.Client(timeout=timeout, trust_env=False) as client:
            return client.request(method, base_url() + path, **kw)
    except httpx.TimeoutException:
        raise ToolError(f"Analysis UI did not answer {path} within {int(timeout)} seconds.") from None
    except httpx.TransportError:
        raise ToolError(_not_running()) from None


def _json(method: str, path: str, timeout: float = 60.0, **kw) -> Any:
    resp = _request(method, path, timeout, **kw)
    try:
        return resp.json()
    except ValueError:
        raise ToolError(f"Unexpected answer from Analysis UI ({path}: HTTP {resp.status_code}). "
                        f"Is {base_url()} really an Analysis UI server?") from None


def _healthy(timeout: float = 2.0) -> bool:
    try:
        with httpx.Client(timeout=timeout, trust_env=False) as client:
            resp = client.get(base_url() + "/api/health")
            return resp.status_code == 200 and resp.json().get("status") == "ok"
    except Exception:
        return False


def _connected() -> int:
    try:
        return int(_json("GET", "/api/agent/status", 5).get("connected") or 0)
    except Exception:
        return 0


def _catalog() -> dict:
    url = base_url()
    hit = _catalog_cache.get(url)
    if hit and time.monotonic() - hit[0] < 60:
        return hit[1]
    cat = _json("GET", "/api/catalog", 60)
    if not isinstance(cat, dict) or "analyses" not in cat:
        raise ToolError(f"Unexpected catalog from {url}.")
    _catalog_cache[url] = (time.monotonic(), cat)
    return cat


def _call(action: str, args: dict | None = None, timeout: float = 90.0) -> Any:
    """Run one action in the open app window and return its result."""
    args = {k: v for k, v in (args or {}).items() if v is not None}
    reply = _json("POST", "/api/agent/call", timeout + 15,
                  json={"action": action, "args": args, "timeout": timeout})
    if not isinstance(reply, dict):
        raise ToolError(f"Unexpected answer from the app for “{action}”.")
    if reply.get("status") == "ok":
        return reply.get("result")
    code, message = reply.get("code"), reply.get("message") or reply.get("detail") or "The action failed."
    if code == "no_app":
        where = ("The Analysis UI window must be open — call start_app, or ask the user to open Analysis UI"
                 if _desktop_install() else
                 f"The app must be open in a browser at {base_url()} — call start_app, or ask the user to open "
                 "that address")
        raise ToolError(f"No Analysis UI window is open, so “{action}” cannot run. {where}, then try again. "
                        "(run_analysis_on_data and render_graph_from_data work without it.)")
    if code == "timeout":
        raise ToolError(f"{message} The app window may be in a background tab or busy; try again.")
    raise ToolError(str(message))


def _guard(fn):
    """Turn foreseeable failures into a plain-text tool result."""
    import functools

    @functools.wraps(fn)
    def wrapper(*a, **kw):
        try:
            return fn(*a, **kw)
        except ToolError as exc:
            return str(exc)
        except OSError as exc:
            return f"File error: {exc}"
    return wrapper


def tool(fn):
    return _tool(_guard(fn))


# ---------------------------------------------------------------- rendering
def _clip(text: str, limit: int = MAX_TEXT) -> str:
    if len(text) <= limit:
        return text
    return text[:limit].rstrip() + f"\n… [truncated: {len(text) - limit} more characters]"


def _dump(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, separators=(", ", ": "), default=str)


def _num(v: Any) -> str:
    if v is None:
        return ""
    if isinstance(v, bool):
        return "Yes" if v else "No"
    if isinstance(v, (int, float)):
        f = float(v)
        if math.isnan(f):
            return "n/a"
        if math.isinf(f):
            return "∞" if f > 0 else "-∞"
        if f == int(f) and abs(f) < 1e15:
            return str(int(f))
        return f"{f:.4g}" if abs(f) < 1000 or abs(f) >= 1e15 else f"{f:.1f}"
    return str(v)


def _stars(p: float) -> str:
    return "****" if p < 0.0001 else "***" if p < 0.001 else "**" if p < 0.01 else "*" if p < 0.05 else "ns"


def _cell(v: Any, fmt: str = "num") -> str:
    if v is None or v == "":
        return ""
    numeric = isinstance(v, (int, float)) and not isinstance(v, bool)
    if numeric and math.isnan(float(v)):
        return "n/a"
    if fmt == "p" and numeric:
        return "<0.0001" if v < 0.0001 else f"{v:.4f}"
    if fmt == "stars" and numeric:
        return _stars(v)
    if fmt == "pct" and numeric:
        return f"{100 * v:.4g}%"
    if fmt == "int" and numeric:
        return str(int(round(v)))
    return _num(v) if numeric or isinstance(v, bool) else str(v)


def _grid(header: list[str], rows: list[list[str]], right: list[bool] | None = None) -> str:
    cells = [[str(c).replace("\n", " ") for c in r] for r in [header] + rows]
    widths = [min(max(len(r[i]) for r in cells), 40) for i in range(len(header))]
    right = right or [False] * len(header)
    out = []
    for n, r in enumerate(cells):
        parts = []
        for i, c in enumerate(r):
            c = c if len(c) <= 40 else c[:39] + "…"
            parts.append(c.rjust(widths[i]) if right[i] else c.ljust(widths[i]))
        out.append("  ".join(parts).rstrip())
        if n == 0:
            out.append("  ".join("-" * w for w in widths))
    return "\n".join(out)


def _render_results(results: dict | None) -> str:
    """Plain-text rendering of an analysis result (``{elements, warnings}``)."""
    results = results or {}
    out: list[str] = []
    plots = 0
    for el in results.get("elements") or []:
        kind = el.get("type")
        if kind == "heading":
            out.append(f"## {el.get('text', '')}")
        elif kind == "table":
            cols = el.get("columns") or []
            rows = el.get("rows") or []
            body = [[_cell(r.get(c.get("key")), c.get("format") or "num") for c in cols] for r in rows[:MAX_ROWS]]
            right = [(c.get("format") or "num") in ("num", "int", "p", "pct") for c in cols]
            block = [f"### {el['title']}"] if el.get("title") else []
            block.append(_grid([str(c.get("label") or c.get("key")) for c in cols], body, right))
            if len(rows) > MAX_ROWS:
                block.append(f"… {len(rows) - MAX_ROWS} more rows not shown ({len(rows)} in total)")
            block += [f"Note: {n}" for n in el.get("footnotes") or []]
            out.append("\n".join(block))
        elif kind == "text":
            label = {"summary": "Summary", "warning": "Warning"}.get(el.get("kind"), "")
            head = " — ".join(x for x in (label, el.get("title")) if x)
            out.append((f"{head}: " if head else "") + str(el.get("content") or ""))
        elif kind == "plot":
            plots += 1
    for w in results.get("warnings") or []:
        out.append(f"Warning: {w}")
    if plots:
        out.append(f"[{plots} diagnostic plot{'s' if plots > 1 else ''} omitted from this text rendering.]")
    return "\n\n".join(out) if out else "(the analysis returned no results)"


def _render_item(item: Any) -> str:
    """An analysis / graph result from the app: status line, then details."""
    if not isinstance(item, dict):
        return _clip(_dump(item))
    head = f"{item.get('kind') or 'item'} “{item.get('name', '')}” (id {item.get('id', '?')}) — status: {item.get('status', '?')}"
    out = [head]
    if item.get("message"):
        out.append(f"Message: {item['message']}")
    for w in item.get("warnings") or []:
        out.append(f"Warning: {w}")
    if item.get("status") == "incomplete":
        out.append("Required columns are still missing — set them with set_options "
                   "(describe_analysis / describe_graph_type lists the options).")
    if item.get("options") is not None:
        out.append("Options: " + _dump(item["options"]))
    res = item.get("results")
    if res:
        out.append("")
        out.append(res if isinstance(res, str) else _render_results(res) if isinstance(res, dict) else _dump(res))
    rest = {k: v for k, v in item.items()
            if k not in ("id", "name", "kind", "status", "message", "warnings", "options", "results")}
    if rest:
        out.append(_dump(rest))
    return _clip("\n".join(out))


def _kind_text(t: dict) -> str:
    """What kind of data table this is, and the columns analyses and graphs see."""
    if not t.get("kind"):
        return ""
    bits = [f"{t['kind']} table"]
    if t.get("entry") and t["entry"] != "replicates":
        bits.append({"mean_sd_n": "mean, SD and N", "mean_sem_n": "mean, SEM and N"}.get(t["entry"], t["entry"]))
    if t.get("paired"):
        bits.append("matched rows")
    if t.get("row_factor"):
        bits.append(f"factors: {t['row_factor']} (rows), {t.get('column_factor')} (columns)")
    if t.get("y_title"):
        bits.append(f"Y: {t['y_title']}")
    if t.get("data_sets"):
        bits.append("data sets: " + ", ".join(map(str, t["data_sets"])))
    text = "\nKind: " + "; ".join(bits)
    if t.get("analysis_columns"):
        text += "\nAnalyses and graphs see the columns: " + ", ".join(map(str, t["analysis_columns"]))
    return text


def _render_state(st: Any) -> str:
    if not isinstance(st, dict):
        return _clip(_dump(st))
    out = [f"Project: {st.get('project') or '(untitled)'}"]
    tables = st.get("tables") or []
    out.append(f"\nTables ({len(tables)}):")
    for t in tables:
        out.append(f"- “{t.get('name')}” (id {t.get('id')}), {t.get('rows', '?')} rows"
                   + _kind_text(t).replace("\n", "\n    "))
        cols = t.get("columns") or []
        for c in cols[:60]:
            lv = c.get("levels")
            extra = ""
            if lv:
                extra = ": " + ", ".join(map(str, lv[:12])) + (f", … ({len(lv)} levels)" if len(lv) > 12 else "")
            out.append(f"    {c.get('name')} [{c.get('type')}]{extra}")
        if len(cols) > 60:
            out.append(f"    … {len(cols) - 60} more columns")
    for key, title, what in (("analyses", "Analyses", "analysis"), ("graphs", "Graphs", "graph_type")):
        items = st.get(key) or []
        out.append(f"\n{title} ({len(items)}):")
        for it in items:
            line = f"- “{it.get('name')}” (id {it.get('id')}): {it.get(what)}"
            if it.get("engine"):
                line += f", {it['engine']}"
            line += f", table {it.get('table')}, status {it.get('status')}"
            if it.get("message"):
                line += f" — {it['message']}"
            out.append(line)
    layouts = st.get("layouts") or []
    out.append(f"\nLayouts ({len(layouts)}):")
    for lay in layouts:
        out.append(f"- “{lay.get('name')}” (id {lay.get('id')}): graphs {_dump(lay.get('graphs'))}")
    styles = st.get("styles") or []
    if styles:
        out.append("\nStyles: " + ", ".join(f"{s.get('id')}" + ("" if s.get("builtin") else " (saved)") for s in styles))
    if st.get("default_style"):
        out.append(f"Default style for new graphs: {st['default_style']}")
    if st.get("selection"):
        out.append(f"Selected: {_dump(st['selection'])}")
    return _clip("\n".join(out))


def _find(entries: list[dict], key: str, what: str) -> dict:
    k = str(key or "").strip().lower()
    for e in entries:
        if e["id"].lower() == k:
            return e
    for e in entries:
        if str(e.get("name", "")).lower() == k:
            return e
    names = [e["id"] for e in entries]
    close = difflib.get_close_matches(k, names, n=5, cutoff=0.5) or \
        [e["id"] for e in entries if k and k in (e["id"] + " " + str(e.get("name", ""))).lower()][:5]
    hint = f" Did you mean: {', '.join(close)}?" if close else ""
    lister = "list_analyses" if what == "analysis" else "list_graph_types"
    raise ToolError(f"Unknown {what} “{key}”.{hint} Use {lister} to see what is available.")


def _matches(entry: dict, search: str) -> bool:
    words = search.lower().split()
    hay = " ".join(str(entry.get(k, "")) for k in ("id", "name", "category", "description", "keywords")).lower()
    return all(w in hay for w in words)


def _option_line(o: dict, detail: bool = True) -> str:
    kind = o.get("type", "")
    bits = [kind]
    if kind in ("variable", "variables"):
        bits = ["column name" if kind == "variable" else "list of column names"]
        if o.get("permitted"):
            bits.append("/".join(o["permitted"]))
        if kind == "variables":
            lo, hi = o.get("min"), o.get("max")
            if lo:
                bits.append(f"at least {lo}")
            if hi:
                bits.append(f"at most {hi}")
    elif kind in ("number", "integer"):
        lo, hi = o.get("min"), o.get("max")
        if lo is not None or hi is not None:
            bits.append(f"{'' if lo is None else _num(lo)}…{'' if hi is None else _num(hi)}")
        if o.get("nullable"):
            bits.append("null = automatic")
    required = bool(o.get("required")) or (kind == "variables" and (o.get("min") or 0) > 0)
    line = f"- {o['name']}{' (REQUIRED)' if required else ''}: {o.get('label', '')} [{', '.join(bits)}]"
    if not (kind in ("variable", "variables") and not o.get("default")):
        line += f" default={_dump(o.get('default'))}"
    if kind == "choice":
        ch = o.get("choices") or []
        if detail and len(ch) <= 12:
            line += "; choices: " + "; ".join(
                f"{_dump(c.get('value'))}" + (f" ({c['label']})" if str(c.get("label", "")).lower()
                                            != str(c.get("value")).lower() else "") for c in ch)
        else:
            line += "; choices: " + ", ".join(str(c.get("value")) for c in ch)
    if o.get("visible"):
        line += "; only used when " + " and ".join(f"{k}={_dump(v)}" for k, v in o["visible"].items())
    if detail and o.get("help"):
        line += f" — {o['help']}"
    return line


def _options_text(options: list[dict], detail: bool = True) -> str:
    out, section = [], object()
    for o in options:
        if o.get("section") != section:
            section = o.get("section")
            out.append(f"\n[{section or 'General'}]")
        out.append(_option_line(o, detail))
    return "\n".join(out).strip()


def _shared_graph_options(cat: dict) -> set[str]:
    graphs = cat.get("graphs") or []
    counts: dict[str, int] = {}
    for g in graphs:
        for o in g.get("options") or []:
            counts[o["name"]] = counts.get(o["name"], 0) + 1
    return {n for n, c in counts.items() if c >= 0.8 * len(graphs)}


def _columns(columns: Any) -> list[dict]:
    """Validate the wire format ``[{"name", "type"?, "values"}]``."""
    if isinstance(columns, dict) and isinstance(columns.get("columns"), list):
        columns = columns["columns"]
    if isinstance(columns, dict):         # {"name": [values]} shorthand
        columns = [{"name": k, "values": v} for k, v in columns.items()]
    if not isinstance(columns, list) or not columns:
        raise ToolError('`columns` must be a non-empty list like [{"name": "Control", "type": "continuous", '
                        '"values": [1.2, 3.4]}].')
    out = []
    for c in columns:
        if not isinstance(c, dict) or "name" not in c or not isinstance(c.get("values"), list):
            raise ToolError('Every column needs a "name" and a "values" list, e.g. '
                            '{"name": "Control", "values": [1.2, 3.4]}.')
        col = {"name": str(c["name"]), "values": c["values"]}
        kind = c.get("type")
        if not kind:
            vals = [v for v in c["values"] if v is not None and v != ""]
            kind = "continuous" if all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in vals) else "nominal"
        if kind not in ("continuous", "nominal", "ordinal"):
            raise ToolError(f"Column “{c['name']}”: type must be continuous, nominal or ordinal (got {kind!r}).")
        col["type"] = kind
        if c.get("levels"):
            col["levels"] = c["levels"]
        for key in ("role", "set", "subgroup"):          # the structure of a table with a kind
            if c.get(key) is not None:
                col[key] = c[key]
        out.append(col)
    return out


def _image_bytes(path: str, payload: dict, timeout: float = 180.0) -> bytes:
    resp = _request("POST", path, timeout, json=payload)
    if resp.status_code != 200 or resp.headers.get("content-type", "").startswith("application/json"):
        try:
            message = resp.json().get("message") or resp.text
        except ValueError:
            message = resp.text[:300]
        raise ToolError(f"The image could not be drawn: {message}")
    return resp.content


def _check_format(fmt: str, path: str = "") -> str:
    fmt = (fmt or "").lower().lstrip(".")
    fmt = {"jpeg": "jpg", "tif": "tiff"}.get(fmt, fmt)
    if fmt not in FORMATS:
        raise ToolError(f"Unsupported format “{fmt}”. Use one of: {', '.join(FORMATS)}.")
    return fmt


def _save(path: str, data: bytes) -> str:
    target = Path(path).expanduser().resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    size = len(data)
    human = f"{size / 1024:.0f} kB" if size < 1024 * 1024 else f"{size / 1024 / 1024:.1f} MB"
    return f"Saved {target} ({human})."


def _dpi(dpi: Any, lo: int, hi: int) -> int:
    try:
        return int(min(max(int(dpi), lo), hi))
    except (TypeError, ValueError):
        raise ToolError("dpi must be a number.") from None


# ------------------------------------------------------------- app lifecycle
def _status_text() -> str:
    cat = _catalog()
    eng = cat.get("engines") or {}
    r = f"R {eng.get('r_version') or ''}".strip() if eng.get("r") else "R not available (R analyses and ggplot2 graphs are disabled)"
    n = _connected()
    how = "Open Analysis UI (or call start_app)" if _desktop_install() else f"Open {base_url()} in a browser"
    window = (f"{n} app window{'s' if n != 1 else ''} connected — app-control tools are ready." if n else
              f"No app window is connected. {how} to use the app-control tools "
              "(catalog tools, run_analysis_on_data and render_graph_from_data work without it).")
    return (f"Analysis UI {cat.get('version', '')} is running at {base_url()}\n"
            f"Engines: Python, {r}\n"
            f"Catalog: {len(cat.get('analyses') or [])} analyses, {len(cat.get('graphs') or [])} graph types\n"
            f"{window}")


def _open_browser(url: str) -> bool:
    """Open the default browser from a child process, so that nothing it
    prints can reach our stdout (the MCP channel)."""
    if os.environ.get("AUI_MCP_NO_BROWSER"):
        return False
    try:
        proc = subprocess.Popen(
            [sys.executable, "-c", "import sys, webbrowser; sys.exit(0 if webbrowser.open(sys.argv[1]) else 1)", url],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        try:
            return proc.wait(timeout=8) == 0
        except subprocess.TimeoutExpired:
            return True                 # a browser that stays in the foreground: assume it opened
    except Exception:
        return False


# ------------------------------------------------------- the desktop application
def _desktop_command() -> list[str]:
    """The program that opens the desktop application that belongs to this MCP server."""
    if not getattr(sys, "frozen", False):
        python = sys.executable
        if os.name == "nt" and Path(python).with_name("pythonw.exe").is_file():
            python = str(Path(python).with_name("pythonw.exe"))
        return [python, "-m", "analysis_ui.desktop"]
    if sys.platform.startswith("linux") and os.environ.get("APPIMAGE"):
        return [os.environ["APPIMAGE"]]
    exe = Path(sys.executable).with_name("analysis-ui.exe" if os.name == "nt" else "analysis-ui")
    bundle = exe.parent.parent.parent                       # "Analysis UI.app"/Contents/MacOS/analysis-ui
    if sys.platform == "darwin" and bundle.suffix == ".app" and not os.environ.get("AUI_DATA_DIR"):
        return ["open", "-a", str(bundle)]                  # as from the Finder: a window, its own process
    return [str(exe)]


def _launch_desktop(port: int | None = None) -> None:
    """Start the application with its window, independent of this process (and of the client that started us):
    it must stay open when the conversation or Claude Desktop ends."""
    cmd = _desktop_command()
    env = {**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1"}      # a new program, not a part of this one
    quiet: dict[str, Any] = dict(stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env)
    if port:
        cmd += ["--port", str(port)]
    elif os.name == "nt" and getattr(sys, "frozen", False) and not os.environ.get("AUI_DATA_DIR"):
        # Through Explorer, as a double click would: not inside the sandbox or process group of an MSIX-packaged
        # client, and with the user's own environment (R is found, settings land in the real AppData)
        explorer = Path(os.environ.get("SYSTEMROOT") or r"C:\Windows") / "explorer.exe"
        if explorer.is_file():
            subprocess.Popen([str(explorer), *cmd], **quiet)
            return
    if os.name == "nt":
        flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        breakaway = getattr(subprocess, "CREATE_BREAKAWAY_FROM_JOB", 0)
        try:
            subprocess.Popen(cmd, creationflags=flags | breakaway, **quiet)
        except OSError:                                     # the job does not allow to leave it
            subprocess.Popen(cmd, creationflags=flags, **quiet)
    else:
        subprocess.Popen(cmd, start_new_session=True, **quiet)


def _start_desktop(show: bool) -> str:
    """start_app for the desktop application: open it (with its window) or bring it forward."""
    configured = os.environ.get("AUI_URL")
    deadline = time.monotonic() + DESKTOP_WAIT
    lock = _desktop_instance()
    if lock is None and not (configured and _healthy()):
        port = None
        if configured:
            parsed = urlparse(base_url())
            if (parsed.hostname or "") not in ("127.0.0.1", "localhost", "::1"):
                return (f"Nothing answers at {base_url()}, and it is not a local address, so it cannot be started "
                        "from here.")
            port = parsed.port
        try:
            _launch_desktop(port)
        except OSError as exc:
            return f"Could not open Analysis UI ({exc}). Ask the user to open it."
        while time.monotonic() < deadline and not (_desktop_instance() or (configured and _healthy(1.0))):
            time.sleep(0.3)
        if not (_desktop_instance() or (configured and _healthy())):
            return ("Analysis UI is being opened but is not ready yet (the first start can take a minute). Wait a "
                    "little and call app_status; if no window appeared, ask the user to open Analysis UI.")
        note = "Opened Analysis UI."
    else:
        note = "Analysis UI was already running."
        if show and lock and not _connected():
            desktop.activate_running(lock, [])              # show the window (or the browser) again
    # the window connects a moment after the server answers
    while time.monotonic() < deadline and not _connected():
        time.sleep(0.3)
    if not _connected():
        note += (" Its window has not connected yet: wait a moment and call app_status, or ask the user to look at "
                 "the Analysis UI window.")
    return note + "\n" + _status_text()


@tool
def start_app(open_browser: bool = True) -> str:
    """Start Analysis UI (if it is not already running) and open its window.

    With the installed desktop application this opens the application window
    (or brings it forward). With `analysis-ui` installed by pip it starts the
    local server in the background and, with open_browser=true, opens the app in
    the default browser. Returns the address, the available engines (Python, R
    version) and whether an app window is connected. App-control tools
    (create_table, add_analysis, add_graph, …) need a connected window; in a
    remote or headless environment the user has to open the returned address
    themselves. Safe to call repeatedly.
    """
    if _desktop_install():
        return _start_desktop(open_browser)
    global _started
    url = base_url()
    notes = []
    if not _healthy():
        parsed = urlparse(url)
        host = parsed.hostname or "127.0.0.1"
        if host not in ("127.0.0.1", "localhost", "::1", "0.0.0.0"):
            return (f"Nothing answers at {url}, and it is not a local address, so it cannot be started from here. "
                    "Start Analysis UI on that machine or fix the AUI_URL environment variable.")
        port = parsed.port or 80
        cmd = [sys.executable, "-m", "analysis_ui.cli", "--no-browser", "--port", str(port)]
        if host != "localhost":
            cmd += ["--host", host]
        kwargs: dict[str, Any] = dict(stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if os.name == "nt":
            kwargs["creationflags"] = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) | \
                getattr(subprocess, "DETACHED_PROCESS", 0)
        else:
            kwargs["start_new_session"] = True
        try:
            _started = subprocess.Popen(cmd, **kwargs)
        except OSError as exc:
            return f"Could not start Analysis UI ({exc})."
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline and not _healthy(1.0):
            if _started.poll() is not None:
                return (f"Analysis UI exited right after starting (exit code {_started.returncode}). "
                        f"Is port {port} in use by another program? Try `analysis-ui --port {port}` in a terminal "
                        "to see the error.")
            time.sleep(0.25)
        if not _healthy():
            return f"Analysis UI was started but did not answer at {url} within 60 seconds."
        notes.append("Started the Analysis UI server.")
    else:
        notes.append("Analysis UI was already running.")

    if open_browser and not _connected():
        opened = _open_browser(url)
        deadline = time.monotonic() + (8 if opened else 2)
        while time.monotonic() < deadline and not _connected():
            time.sleep(0.3)
        if not _connected():
            notes.append(("A browser was asked to open the app, but no window has connected yet."
                          if opened else "A browser could not be opened from here (remote or headless environment?).")
                         + f" Ask the user to open {url} — app-control tools need that window.")
    return "\n".join(notes) + "\n" + _status_text()


@tool
def app_status() -> str:
    """Report whether Analysis UI is running, its URL, the available engines
    (Python, R version) and how many app windows are connected. Does not start
    anything — use start_app for that."""
    return _status_text()


# ------------------------------------------------------------------ catalog
@tool
def list_analyses(search: str = "", category: str = "") -> str:
    """List the statistical analyses the app can run (no app window needed).

    One line per analysis: id, name, engine (python / r) and a short
    description, grouped by category. `search` filters by words found in the
    id, name, description or keywords (e.g. "anova", "survival", "nonlinear");
    `category` filters by category name (substring). Use describe_analysis(id)
    for the options of one analysis.
    """
    cat = _catalog()
    r_ok = (cat.get("engines") or {}).get("r")
    items = [a for a in cat["analyses"] if _matches(a, search) and category.lower() in str(a.get("category", "")).lower()]
    if not items:
        cats = ", ".join(dict.fromkeys(str(a.get("category")) for a in cat["analyses"]))
        return f"No analysis matches. Categories: {cats}."
    out, current = [], None
    for a in sorted(items, key=lambda a: _cat_order(cat.get("analysis_categories"), a)):
        if a.get("category") != current:
            current = a.get("category")
            out.append(f"\n{current}")
        engine = a.get("engine", "python")
        flag = " (needs R — not available)" if engine == "r" and not r_ok else f" [{engine}]"
        out.append(f"- {a['id']}: {a['name']}{flag} — {_first_sentence(a.get('description'))}")
    return _clip(f"{len(items)} analyses" + "\n".join(out))


def _cat_order(order: Any, entry: dict) -> int:
    names = [c if isinstance(c, str) else str((c or {}).get("name") or (c or {}).get("id")) for c in (order or [])]
    try:
        return names.index(entry.get("category"))
    except ValueError:
        return len(names)


def _first_sentence(text: Any, limit: int = 140) -> str:
    text = " ".join(str(text or "").split())
    return text if len(text) <= limit else text[:limit - 1].rstrip() + "…"


@tool
def describe_analysis(analysis: str) -> str:
    """Describe one analysis and all of its options (no app window needed).

    `analysis` is an id from list_analyses (or its name). Returns, per option:
    the name to use in `options`, its label, type, default, allowed choices,
    whether it is REQUIRED and when it is used. "column name" options take the
    name of a table column; "list of column names" options take a list. Call
    this before add_analysis / run_analysis_on_data.
    """
    cat = _catalog()
    a = _find(cat["analyses"], analysis, "analysis")
    head = f"{a['id']} — {a['name']} [{a.get('category')}; engine: {a.get('engine', 'python')}]\n{a.get('description', '')}"
    if a.get("engine") == "r" and not (cat.get("engines") or {}).get("r"):
        head += "\nNOTE: this analysis needs R, which is not available on this machine."
    return _clip(head + "\n\nOptions:\n" + _options_text(a.get("options") or []), 20000)


@tool
def list_graph_types(search: str = "") -> str:
    """List the graph types the app can draw (no app window needed).

    One line per graph type: id, name and a short description, grouped by
    category (Column, Grouped, XY, …). `search` filters by words. Every type
    can be drawn with the "matplotlib" or the "ggplot2" (R) engine. Use
    describe_graph_type(id) for its options.
    """
    cat = _catalog()
    items = [g for g in cat["graphs"] if _matches(g, search)]
    if not items:
        return "No graph type matches. Call list_graph_types() without a search to see all of them."
    out, current = [], None
    for g in sorted(items, key=lambda g: _cat_order(cat.get("graph_categories"), g)):
        if g.get("category") != current:
            current = g.get("category")
            out.append(f"\n{current}")
        out.append(f"- {g['id']}: {g['name']} — {_first_sentence(g.get('description'))}")
    return _clip(f"{len(items)} graph types" + "\n".join(out))


@tool
def describe_graph_type(graph_type: str, include_shared: bool = False) -> str:
    """Describe one graph type and its options (no app window needed).

    `graph_type` is an id from list_graph_types (or its name). Options specific
    to this graph type (data columns, error bars, points, lines, …) are listed
    in full: name, label, type, default, choices, REQUIRED, when it is used.
    The look-and-feel options shared by all graph types (titles, axis labels
    and ranges, theme, palette, fonts, legend, size, annotations, …) are listed
    compactly by name; pass include_shared=true to get them in full. Call this
    before add_graph / set_options / render_graph_from_data.
    """
    cat = _catalog()
    g = _find(cat["graphs"], graph_type, "graph type")
    shared = _shared_graph_options(cat)
    opts = g.get("options") or []
    own = [o for o in opts if o["name"] not in shared]
    common = [o for o in opts if o["name"] in shared]
    out = [f"{g['id']} — {g['name']} [{g.get('category')}]\n{g.get('description', '')}",
           "Engines: matplotlib (default) or ggplot2" + ("" if (cat.get("engines") or {}).get("r") else " (ggplot2 needs R — not available here)"),
           "\nOptions of this graph type:\n" + (_options_text(own) or "(none)")]
    if include_shared:
        out.append("\nLook-and-feel options (shared by all graph types):\n" + _options_text(common))
    else:
        by_section: dict[str, list[str]] = {}
        for o in common:
            kind = o.get("type")
            if kind == "choice":
                vals = [str(c.get("value")) for c in o.get("choices") or []]
                kind = "|".join(vals) if len(vals) <= 6 else f"choice of {len(vals)}"
            by_section.setdefault(o.get("section") or "General", []).append(f"{o['name']} ({kind})")
        out.append("\nLook-and-feel options shared by all graph types (include_shared=true for defaults and choices):")
        out += [f"[{sec}] " + ", ".join(names) for sec, names in by_section.items()]
        pal = [p.get("id", p) if isinstance(p, dict) else p for p in cat.get("palettes") or []]
        themes = [t.get("id", t) if isinstance(t, dict) else t for t in cat.get("themes") or []]
        if themes:
            out.append("Themes: " + ", ".join(map(str, themes)))
        if pal:
            out.append("Palettes: " + ", ".join(map(str, pal[:40])) + (" …" if len(pal) > 40 else ""))
    return _clip("\n".join(out), 24000)


@tool
def list_samples() -> str:
    """List the bundled example datasets (no app window needed): id, name and
    what each is good for. Load one into the app with load_sample(id)."""
    samples = _json("GET", "/api/samples", 30)
    if not samples:
        return "No sample datasets are bundled with this installation."
    return "\n".join(f"- {s.get('id')}: {s.get('name')} — {s.get('description', '')}" for s in samples)


@tool
def list_styles() -> str:
    """List the graph styles ("theme sets") that make graphs look alike.

    Returns the built-in styles (id, label, description) and — when an app
    window is connected — the user's saved styles and the default style for
    new graphs. Use a style with apply_style, or add_graph(style=...).
    """
    cat = _catalog()
    seen, out = set(), ["Built-in styles:"]
    for s in cat.get("stylesets") or []:
        seen.add(s.get("id"))
        out.append(f"- {s.get('id')}: {s.get('label')} — {s.get('description', '')}")
    if _connected():
        try:
            res = _call("list_styles", {}, 30) or {}
        except ToolError as exc:
            out.append(f"(Saved styles could not be read from the app: {exc})")
        else:
            saved = [s for s in res.get("styles") or [] if not s.get("builtin") and s.get("id") not in seen]
            out.append("\nSaved by the user:" if saved else "\nNo styles saved by the user yet (save_style creates one).")
            out += [f"- {s.get('id')}: {s.get('label')}" + (f" — {s['description']}" if s.get("description") else "")
                    for s in saved]
            if res.get("default_style"):
                out.append(f"\nDefault style for new graphs: {res['default_style']}")
    else:
        out.append("\n(No app window is connected, so styles saved by the user are not shown.)")
    return _clip("\n".join(out))


# -------------------------------------------------------------- app control
@tool
def get_state() -> str:
    """Overview of the project open in the app: tables (id, name, rows, column
    names with types and factor levels), analyses and graphs (id, name, type,
    table, status), layouts, styles and the current selection. Call this to
    learn the ids / names and column names to use in other tools."""
    return _render_state(_call("get_state"))


@tool
def get_table(table: str, max_rows: int = 50) -> str:
    """Show the contents of a data table: its columns (name, type) and the
    first `max_rows` rows. `table` is a table id or name (case-insensitive)."""
    res = _call("get_table", {"table": table, "max_rows": max_rows})
    if not isinstance(res, dict) or "rows" not in res:
        return _clip(_dump(res))
    cols = res.get("columns") or []
    rows = res.get("rows") or []
    header = [f"{c.get('name')} [{str(c.get('type', ''))[:4]}]" for c in cols]
    body = [[_cell(v) for v in r] for r in rows]
    text = (f"Table “{res.get('name')}” (id {res.get('id')}): {res.get('total_rows', len(rows))} rows × {len(cols)} columns"
            + _kind_text(res)
            + f"\n\n{_grid(['row'] + header, [[str(i)] + r for i, r in enumerate(body)])}")
    if res.get("total_rows", len(rows)) > len(rows):
        text += f"\n… showing the first {len(rows)} of {res['total_rows']} rows (rows are numbered from 0)"
    return _clip(text)


TABLE_KINDS = ("column", "grouped", "xy", "contingency", "survival", "parts", "variables", "nested")
ENTRIES = ("replicates", "mean_sd_n", "mean_sem_n")


@tool
def create_table(name: str, columns: list[dict] | None = None, kind: str = "", entry: str = "",
                 paired: bool = False, row_factor: str = "", column_factor: str = "", y_title: str = "",
                 data_sets: list[str] | None = None, replicates: int = 0) -> str:
    """Create a new data table in the app.

    `columns` is a list of {"name": str, "type": "continuous" | "nominal" |
    "ordinal" (optional; guessed from the values), "values": [...]}. Use null
    for missing values; columns may have different lengths.

    Give `kind` so that the table has the layout that suits the experiment (the
    app then offers the right analyses and graphs and fills in their columns).
    The columns of each kind:
    - "column": one column per group (one factor). paired=true when each row is
      one subject.
    - "grouped": first the row labels (levels of one factor, `row_factor`),
      then "Group – replicate 1", "Group – replicate 2", … for every level of
      the other factor (`column_factor`).
    - "xy": first X (numbers), then "Set – replicate 1", … for every Y data
      set; `y_title` says what Y is.
    - "contingency": row labels, then one column of whole counts per outcome.
    - "survival": time, then one column per group holding 1 (event) or 0
      (censored); each row is one subject.
    - "parts": category, then its count or fraction.
    - "variables": one column per variable, one row per observation.
    - "nested": "Group – Animal 1", "Group – Animal 2", … (subgroups of each
      group, their repeated measurements down the rows).
    column, grouped and xy tables can also take summaries: set `entry` to
    "mean_sd_n" or "mean_sem_n" and give columns "Group – Mean", "Group – SD"
    (or "– SEM") and "Group – N". Instead of these header names a column may
    carry "set" (data set name), "role" (x, title, y, mean, sd, sem, n) and
    "subgroup". With `kind` and no `columns` an empty table is made, with the
    group names in `data_sets` and `replicates` subcolumns each.

    Without `kind` the table is a general one: columns are used as they are.
    Returns the new table's id and name.
    """
    if kind and kind not in TABLE_KINDS:
        raise ToolError(f"Unknown table kind {kind!r}. Use one of: {', '.join(TABLE_KINDS)}.")
    if entry and entry not in ENTRIES:
        raise ToolError(f"Unknown entry {entry!r}. Use one of: {', '.join(ENTRIES)}.")
    args: dict[str, Any] = {"name": name}
    if columns is not None or not kind:
        args["columns"] = _columns(columns)
    if kind:
        args.update(kind=kind, entry=entry or None, paired=paired or None, row_factor=row_factor or None,
                    column_factor=column_factor or None, y_title=y_title or None, data_sets=data_sets,
                    replicates=replicates or None)
    res = _call("create_table", args)
    if not isinstance(res, dict):
        return _dump(res)
    what = f"{res['kind']} table" if res.get("kind") else "table"
    return f"Created {what} “{res.get('name')}” (id {res.get('id')})."


def _tables_text(res: Any, verb: str) -> str:
    tables = (res or {}).get("tables") if isinstance(res, dict) else None
    if not tables:
        return _dump(res)
    return f"{verb} " + ", ".join(f"“{t.get('name')}” (id {t.get('id')})" for t in tables) + \
        ". Call get_state to see the columns."


@tool
def import_text(text: str, name: str = "") -> str:
    """Create a table in the app from CSV or TSV text (for example data pasted
    from a spreadsheet). The first row holds the column names; column types are
    detected automatically. Returns the id and name of the new table(s)."""
    return _tables_text(_call("import_text", {"text": text, "name": name or None}), "Imported")


@tool
def import_file(path: str, name: str = "") -> str:
    """Import a data file from this computer into the app.

    `path` is a local file: CSV, TSV/TXT, Excel (.xlsx/.xls, one table per
    sheet), SPSS (.sav), Stata (.dta), SAS, R (.rds/.RData), JSON or Parquet.
    Column types are detected automatically. `name` optionally names the table
    (for a multi-sheet file it is used as a prefix). Returns the id, name, size
    and columns of each table created.
    """
    src = Path(path).expanduser()
    if not src.is_file():
        return f"File not found: {src}"
    content = src.read_bytes()
    reply = _json("POST", "/api/import/file", 180, files={"file": (src.name, content, "application/octet-stream")})
    if reply.get("status") != "ok":
        return f"The file could not be read: {reply.get('message') or reply.get('detail') or 'unknown error'}"
    sheets = reply.get("sheets") or []
    if not sheets:
        return "The file contains no data."
    out = []
    for i, sh in enumerate(sheets):
        title = (name if len(sheets) == 1 else f"{name} – {sh.get('name')}") if name else (sh.get("name") or src.stem)
        cols = sh.get("columns") or []
        try:
            res = _call("create_table", {"name": title, "columns": cols}, 120)
        except ToolError as exc:
            done = f" ({i} of {len(sheets)} tables were created before this.)" if i else ""
            return "\n".join(out + [f"The file was read, but the table could not be created in the app: {exc}{done}"])
        rows = max((len(c.get("values") or []) for c in cols), default=0)
        desc = ", ".join(f"{c.get('name')} [{c.get('type')}]" for c in cols[:40]) + (" …" if len(cols) > 40 else "")
        out.append(f"Created table “{res.get('name', title)}” (id {res.get('id')}): {rows} rows × {len(cols)} columns — {desc}")
    return _clip("\n".join(out))


@tool
def load_sample(sample: str) -> str:
    """Load one of the bundled example datasets into the app as a new table.
    `sample` is an id from list_samples. Returns the id and name of the table."""
    return _tables_text(_call("load_sample", {"sample": sample}), "Loaded")


@tool
def update_table(table: str, name: str = "", rename: dict | None = None, types: dict | None = None,
                 delete_columns: list[str] | None = None, add_columns: list[dict] | None = None,
                 set_cells: list[dict] | None = None) -> str:
    """Edit a data table in the app. `table` is its id or name; give any of:

    - name: new table name
    - rename: {"old column name": "new name"}
    - types: {"column": "continuous" | "nominal" | "ordinal"}
    - delete_columns: ["column", ...]
    - add_columns: [{"name", "type" (optional), "values": [...]}]
    - set_cells: [{"column": "name", "row": 0, "value": 1.5}] (row is 0-based;
      a row past the end extends the table)

    Analyses and graphs that use the table are recalculated. Returns the
    table's id, name, row count and columns.
    """
    args = {"table": table, "name": name or None, "rename": rename or None, "types": types or None,
            "delete_columns": delete_columns or None, "set_cells": set_cells or None,
            "add_columns": _columns(add_columns) if add_columns else None}
    if len([v for v in args.values() if v is not None]) < 2:
        return "Nothing to change: give at least one of name, rename, types, delete_columns, add_columns, set_cells."
    res = _call("update_table", args)
    if not isinstance(res, dict):
        return _dump(res)
    cols = ", ".join(f"{c.get('name')} [{c.get('type')}]" if isinstance(c, dict) else str(c) for c in res.get("columns") or [])
    return _clip(f"Updated table “{res.get('name')}” (id {res.get('id')}): {res.get('rows')} rows; columns: {cols}")


@tool
def delete_table(table: str) -> str:
    """Delete a data table (id or name) from the app, together with the
    analyses and graphs that depend on it. The user can undo this in the app."""
    return f"Deleted: {_dump((_call('delete_table', {'table': table}) or {}).get('deleted', table))}"


@tool
def add_analysis(table: str, analysis: str, options: dict | None = None, name: str = "") -> str:
    """Run a statistical analysis on a table and add it to the project.

    `table`: table id or name. `analysis`: an id from list_analyses (e.g.
    "ttest_unpaired", "anova_oneway", "descriptives"). `options`: a partial
    options object — see describe_analysis; column options take column names
    from the table; anything omitted is filled in automatically. Waits for the
    analysis to finish and returns its id, status ("ok", "error" or
    "incomplete" = required columns missing) and the results as text (tables,
    P values, conclusions). Change it later with set_options.
    """
    return _render_item(_call("add_analysis", {"table": table, "analysis": analysis, "options": options or None,
                                               "name": name or None}, 180))


@tool
def add_graph(table: str, graph_type: str, options: dict | None = None, engine: str = "", style: str = "",
              name: str = "") -> str:
    """Create a graph from a table and add it to the project.

    `table`: table id or name. `graph_type`: an id from list_graph_types (e.g.
    "column_scatter", "column_bar", "xy_scatter"). `options`: a partial options
    object — see describe_graph_type; anything omitted is filled in
    automatically. `engine`: "matplotlib" (default) or "ggplot2" (needs R).
    `style`: a style id from list_styles to apply. Waits until the graph is
    drawn and returns its id and status. Look at it with get_graph_image and
    restyle it with set_options or apply_style.
    """
    return _render_item(_call("add_graph", {"table": table, "graph_type": graph_type, "options": options or None,
                                            "engine": engine or None, "style": style or None, "name": name or None}, 180))


@tool
def set_options(item: str, options: dict | None = None, engine: str = "", name: str = "") -> str:
    """Change an existing analysis or graph. `item` is its id or name.

    `options` is a partial patch: only the options given are changed (e.g.
    {"title": "Dose response", "y_label": "Response (%)", "palette": "npg",
    "y_min": 0}); see describe_graph_type / describe_analysis for the names.
    `engine` switches a graph between "matplotlib" and "ggplot2"; `name`
    renames the item. Waits for the recalculation / redraw and returns the new
    status (and, for analyses, the updated results).
    """
    if not options and not engine and not name:
        return "Nothing to change: give options, engine or name."
    return _render_item(_call("set_options", {"item": item, "options": options or {}, "engine": engine or None,
                                              "name": name or None}, 180))


@tool
def get_item(item: str) -> str:
    """Show one analysis or graph (id or name): status, messages, its current
    options and — for an analysis — the results as text."""
    return _render_item(_call("get_item", {"item": item}, 120))


@tool
def exclude_values(table: str, cells: list[dict], include: bool = False) -> str:
    """Leave values out of every analysis and graph of a table without deleting
    them (for example outliers found by the "outliers" analysis). They stay in
    the table, greyed out, and graphs can show them as crosses with the option
    show_excluded. `cells` is a list of {"column": "name", "row": 0} with
    0-based rows; `include=True` puts the values back. Analyses and graphs
    that use the table are recalculated. Returns the values now excluded."""
    res = _call("exclude_values", {"table": table, "cells": cells, "include": bool(include)})
    if not isinstance(res, dict):
        return _dump(res)
    rows = res.get("excluded") or []
    listed = "; ".join(f"{e.get('column')} row {e.get('row')} = {_num(e.get('value'))}" for e in rows[:40])
    return (f"{res.get('changed', 0)} value(s) {'included again' if include else 'excluded'} in {_dump(res.get('table', table))}. "
            + (f"Excluded now ({len(rows)}): {listed}" if rows else "No values are excluded now."))


@tool
def graph_from_analysis(item: str) -> str:
    """Create the graph that matches an analysis (id or name): the same columns
    and, where a graph can reproduce it, the same test for the significance
    brackets (for example Tukey brackets for a one-way ANOVA with Tukey).
    Returns the new graph's id, status and options; look at it with
    get_graph_image."""
    res = _call("graph_from_analysis", {"item": item}, 120)
    note = res.get("note") if isinstance(res, dict) else None
    return _render_item(res) + (f"\n{note}" if note else "")


@tool
def delete_item(item: str) -> str:
    """Delete an analysis or a graph (id or name) from the project. The user
    can undo this in the app."""
    return f"Deleted: {_dump((_call('delete_item', {'item': item}) or {}).get('deleted', item))}"


@tool
def apply_style(style: str, graphs: list[str] | None = None, set_default: bool = False) -> str:
    """Apply a style (theme set: theme, palette, fonts, sizes, line widths) so
    that graphs look alike.

    `style` is a style id or label from list_styles (built-in such as "prism"
    or "nature", or saved by the user). `graphs` lists graph ids / names;
    omit it to restyle every graph in the project. set_default=true also makes
    it the style of graphs created from now on. Returns how many graphs changed.
    """
    res = _call("apply_style", {"style": style, "graphs": graphs or None, "set_default": set_default or None}, 180)
    n = (res or {}).get("applied") if isinstance(res, dict) else None
    if n is None:
        return _dump(res)
    return f"Applied style “{style}” to {n} graph{'s' if n != 1 else ''}." + \
        (" It is now the default for new graphs." if set_default else "")


@tool
def save_style(name: str, from_graph: str) -> str:
    """Save the look of one graph (`from_graph`: id or name) as a reusable
    style called `name`, so it can be applied to other graphs with apply_style.
    Returns the new style's id."""
    res = _call("save_style", {"name": name, "from_graph": from_graph})
    return f"Saved style “{res.get('label')}” (id {res.get('id')})." if isinstance(res, dict) else _dump(res)


def _layout_args(graphs, template, name, title, width, panel_height, labels, cols) -> dict:
    return {"graphs": graphs or None, "template": template or None, "name": name or None, "title": title or None,
            "width": width or None, "panel_height": panel_height or None, "labels": labels or None,
            "cols": cols or None}


def _layout_text(res: Any, verb: str) -> str:
    if not isinstance(res, dict):
        return _dump(res)
    text = f"{verb} layout “{res.get('name')}” (id {res.get('id')}) — status: {res.get('status', 'ok')}"
    return text + (f"\nMessage: {res['message']}" if res.get("message") else "")


@tool
def create_layout(graphs: list[str] | None = None, template: str = "", name: str = "", title: str = "", width: float = 0,
                  panel_height: float = 0, labels: str = "", cols: int = 0, blank_panels: int = 0) -> str:
    """Combine several graphs into one multi-panel figure (a layout).

    `graphs`: graph ids / names in panel order. `template`: "grid" (uniform;
    `cols` columns), "row" (side by side), "column" (stacked), "1+2" (one wide
    on top, two below), "2+1", "1|2" (one tall on the left, two stacked on the
    right), "2|1", "1+3", "3+1", "hero+grid" (first panel wide on top, the rest
    in a grid). `title`: figure title. `width`: page width in inches;
    `panel_height`: height of one row in inches. `labels`: panel labels "A",
    "a", "1" or "none". `blank_panels`: number of empty panels appended after
    the graphs — a canvas to draw a schematic on with add_figure_elements
    (`graphs` may then be empty). Returns the layout's id; look at it with
    get_layout_image and save it with export_layout.
    """
    if not graphs and not blank_panels:
        return "Give at least one graph id or name in `graphs`, or `blank_panels` for an empty canvas."
    args = _layout_args(graphs, template, name, title, width, panel_height, labels, cols)
    if blank_panels:
        args["blank_panels"] = int(blank_panels)
    return _layout_text(_call("create_layout", args, 180), "Created")


@tool
def update_layout(layout: str, graphs: list[str] | None = None, template: str = "", name: str = "", title: str = "",
                  width: float = 0, panel_height: float = 0, labels: str = "", cols: int = 0) -> str:
    """Change a multi-panel layout (`layout`: id or name). Give any of the
    create_layout fields — graphs (replaces the panels, in order), template,
    name, title, width, panel_height, labels, cols; the rest stays as it is."""
    args = _layout_args(graphs, template, name, title, width, panel_height, labels, cols)
    if all(v is None for v in args.values()):
        return "Nothing to change: give at least one of graphs, template, name, title, width, panel_height, labels, cols."
    return _layout_text(_call("update_layout", {"layout": layout, **args}, 180), "Updated")


def _figure_text(res: Any) -> str:
    if not isinstance(res, dict):
        return _dump(res)
    page = res.get("page") or {}
    lines = [f"Figure {res.get('name')} ({res.get('id')}): page width 1, height {page.get('height') if page.get('height') is not None else 'unknown until drawn'} "
             f"(element units = fractions of the figure width; {res.get('width_in')} in wide)."]
    if res.get("panels"):
        lines.append("Panels: " + ", ".join(f"{p.get('label') or p.get('number')} = {p.get('kind')}" + (f" “{p.get('name')}”" if p.get("name") else "")
                                            for p in res["panels"]))
    els = res.get("elements") or []
    lines.append(f"{len(els)} free element(s):" if els else "No free elements.")
    for e in els[:200]:
        what = e.get("text", "")[:40] if e.get("kind") == "text" else e.get("icon") or e.get("shape") or e.get("name")
        size = f" w={e.get('w')}" if e.get("w") is not None else ""
        end = f" → ({e.get('x2')}, {e.get('y2')})" if e.get("x2") is not None else ""
        for key, word in (("from", "starts on"), ("to", "ends on")):
            at = e.get(key)
            if at:
                end += f", {word} " + (f"element {at.get('element')}" if at.get("element") else f"panel {at.get('panel')}")
        lines.append(f"  [{e.get('index')}] {e.get('kind')} {what!r} (id {e.get('id')}) at ({e.get('x')}, {e.get('y')}){end}{size}")
    return _clip("\n".join(lines))


@tool
def create_schematic(width_mm: float = 0, height_mm: float = 0, name: str = "", background: str = "white",
                     template: str = "") -> str:
    """Create a schematic canvas — a figure with no panels — to draw on with
    add_figure_elements (icons from search_icons, text, arrows, shapes).
    Sizes are in millimetres (default 183 × 100, or the template's); typical
    journal widths are 89 (one column) and 183 (two columns). `background`:
    "white", "transparent" or "#RRGGBB". `template` starts from an editable
    drawing instead of an empty page: "timeline" (experimental timeline),
    "animal_study" (treatment scheme of an animal study), "cell_assay"
    (cell-assay workflow), "signalling" (signalling pathway) or "bispecific"
    (mechanism of a bispecific antibody) — read it with get_figure and change
    its words and icons to the user's with update_figure_elements. Returns the
    figure's id and its page height in element units (fractions of the figure
    width). Look at the result with get_layout_image."""
    args = {"width_mm": width_mm or None, "height_mm": height_mm or None, "name": name or None, "background": background}
    if template:
        args["template"] = template
    res = _call("create_schematic", args)
    if not isinstance(res, dict):
        return _dump(res)
    return (f"Created schematic {_dump(res.get('name'))} ({res.get('id')}): {res.get('width_mm')} × {res.get('height_mm')} mm; "
            f"page width 1, height {(res.get('page') or {}).get('height')} in element units (fractions of the figure width).")


@tool
def search_icons(query: str, category: str = "", limit: int = 20) -> str:
    """Search the app's built-in library of biology icons (original SVG
    drawings: cells, organelles, molecules, antibodies and bispecific formats,
    therapeutic modalities, signalling, microbes, lab equipment, organisms,
    plants, organs, clinical, techniques, symbols). Returns icon ids to use
    with add_figure_elements, each with its colour slots (which can be
    recoloured) and height/width ratio. An empty query lists a category."""
    res = _call("search_icons", {"query": query, "category": category or None, "limit": limit})
    if not isinstance(res, dict):
        return _dump(res)
    icons = res.get("icons") or []
    if not icons:
        cats = ", ".join(f"{c['name']} ({c['icons']})" for c in res.get("categories") or [])
        return f"No icon matches {query!r}. Categories: {cats}"
    rows = [f"  {i['id']} — {i['name']} [{i['category']}]; slots: "
            + ", ".join(f"{k}={v}" for k, v in (i.get('colors') or {}).items()) + f"; height/width {i.get('height_per_width')}" for i in icons]
    return f"{res.get('total')} icon(s) match; showing {len(icons)}:\n" + "\n".join(rows)


@tool
def get_figure(layout: str) -> str:
    """Describe a figure layout (id or name) for drawing on it: the page size
    in element units and the free elements already on it, with their indices.
    Positions and sizes of free elements are fractions of the figure WIDTH
    from the top-left corner, so y runs from 0 to the page height given here."""
    return _figure_text(_call("get_figure", {"layout": layout}))


@tool
def add_figure_elements(layout: str, elements: list[dict]) -> str:
    """Draw on a figure layout: add free text, icons, arrows and shapes above
    its panels — for example a schematic on a blank panel next to graphs.
    Call get_figure first for the page height, and search_icons for icon ids.

    All positions and sizes (x, y, x2, y2, w, h) are fractions of the figure
    WIDTH from the top-left corner. Elements (later ones are drawn on top):

    - text: {"kind": "text", "x", "y", "text", "size" (pt, default 9), "font",
      "bold", "italic", "color", "align": "left"|"center"|"right", "w" (wrap
      width, optional), "rotation"}; ^{…} and _{…} make super/subscript.
    - icon: {"kind": "icon", "icon": id, "x", "y" (top-left corner), "w",
      "rotation", "flip_h", "colors": {slot: "#RRGGBB"}}; height follows the
      icon's height/width ratio.
    - line: {"kind": "shape", "shape": "arrow"|"line"|"curve", "x", "y" (tail),
      "x2", "y2" (tip), "head": "triangle"|"open"|"tbar"|"circle"|"none"
      ("tbar" = inhibition), "tail", "bend", "stroke", "width" (pt), "dash":
      "solid"|"dashed"|"dotted"}.
    - box: {"kind": "shape", "shape": "rect"|"roundrect"|"ellipse"|"bracket"|
      "brace", "x", "y", "w", "h", "stroke", "fill", "fill_opacity", "rotation"}.
    - own shape: {"kind": "shape", "shape": "path", "points": [[x, y], …]
      (figure units), "smooth": true for a curve, "closed": true for a filled
      outline, "fill", "stroke", "width", "head", "tail"}.

    Attached arrows: give an element an "id" (e.g. "tumour"; any element may
    have one) and give a line "from": {"element": "tumour"} and/or "to":
    {"element": …} — or {"panel": "B"} for a panel — optionally with "side":
    "auto" (default)|"top"|"bottom"|"left"|"right"|"center", and "gap" (pt).
    The attached ends need no coordinates and follow the object when it moves.
    The id may be that of an element added in the same call.

    Returns the figure's elements with indices; look at the result with
    get_layout_image."""
    return _figure_text(_call("add_figure_elements", {"layout": layout, "elements": elements}))


@tool
def update_figure_elements(layout: str, updates: list[dict] | None = None, remove: list[int] | None = None) -> str:
    """Change or remove free elements of a figure. `updates` is a list of
    {"index": n, "set": {field: value}} using the fields of
    add_figure_elements; `remove` is a list of indices (as listed by
    get_figure before this call). Images already in the figure can be moved
    and resized (x, y, w, rotation, flips, opacity). The user can undo in the
    app."""
    if not updates and not remove:
        return "Nothing to change: give updates and/or remove."
    return _figure_text(_call("update_figure_elements", {"layout": layout, "updates": updates or [], "remove": remove or []}))


@tool
def set_image_display(layout: str, image: str, settings: dict | None = None, channels: list[dict] | None = None,
                      reset: bool = False) -> str:
    """Change how a microscopy, blot or gel image of a figure is displayed.
    The file is never changed, and preview and exports look the same.

    `image`: panel letter, image name or element index. `settings` (any of):
    "black", "white" (values of the file shown as black and as full
    brightness: 0–255, or 0–65535 for 16-bit data — a linear change),
    "brightness" (-1…1), "contrast" (0.1…10, 1 = unchanged), "gamma" (1 =
    linear; anything else is non-linear and journals require it to be stated),
    "invert", "grayscale", "color" ("#00FF00" pseudo-colour, "" none).
    For a colour composite give `channels`: [{"index", "color", "black",
    "white", "gamma", "visible"}]. `reset` drops the earlier settings first.

    Images compared with each other must be displayed with the same settings.
    Returns what is now applied, worded for the methods section: tell the user,
    and do not clip away real signal or background to improve a result."""
    res = _call("set_image_display", {"layout": layout, "image": image, "settings": settings or {},
                                      "channels": channels or [], "reset": reset})
    if not isinstance(res, dict):
        return _dump(res)
    text = f"Display of {_dump(res.get('image'))} ({res.get('bit_depth')}-bit) updated."
    for c in res.get("channels") or []:
        text += f"\n  channel [{c.get('index')}] {_dump(c.get('name'))} {c.get('color')}" + ("" if c.get("visible") else " (hidden)")
    return _clip(text + "\n" + (res.get("applied") or "Nothing is applied to the images of this figure."))


@tool
def select(id: str) -> str:
    """Show a table, analysis, graph or layout (id or name) in the app window,
    so the user sees what you are working on."""
    res = _call("select", {"id": id}, 30)
    return f"Now showing: {_dump((res or {}).get('selected', id) if isinstance(res, dict) else res)}"


# ------------------------------------------------------------------- images
def _graph_export(item: str, fmt: str, dpi: int, editable_text: bool = False) -> bytes:
    spec = _call("get_graph_export", {"item": item}, 60)
    if not isinstance(spec, dict) or "graph" not in spec:
        raise ToolError(f"“{item}” is not a graph that can be exported.")
    data = spec.get("data") if isinstance(spec.get("data"), dict) else {"columns": spec.get("columns") or []}
    return _image_bytes("/api/graphs/export", {"graph": spec["graph"], "data": data, "format": fmt, "dpi": dpi,
                                               "editable_text": editable_text})


def _layout_export(layout: str, fmt: str, dpi: int) -> bytes:
    spec = _call("get_layout_export", {"layout": layout}, 60)
    if not isinstance(spec, dict) or not isinstance(spec.get("layout"), dict):
        raise ToolError(f"“{layout}” is not a layout that can be exported.")
    return _image_bytes("/api/layouts/export", {"layout": spec["layout"], "format": fmt, "dpi": dpi}, 300)


@tool
def get_graph_image(item: str, dpi: int = 110):
    """Look at a graph: returns it as a PNG image, exactly as it is styled in
    the app. `item` is the graph's id or name. Use this after add_graph /
    set_options / apply_style to check the result. `dpi` (40–300) controls the
    resolution; the default is enough to read labels."""
    return Image(data=_graph_export(item, "png", _dpi(dpi, 40, 300)), format="png")


@tool
def get_layout_image(layout: str, dpi: int = 90):
    """Look at a multi-panel layout: returns the whole figure as a PNG image.
    `layout` is the layout's id or name. `dpi` (40–300) controls the
    resolution."""
    return Image(data=_layout_export(layout, "png", _dpi(dpi, 40, 300)), format="png")


@tool
def export_graph(item: str, path: str, format: str = "png", dpi: int = 300, editable_text: bool = False) -> str:
    """Save a graph (id or name) to a file on this computer.

    `path`: where to write it (folders are created). `format`: "png", "svg",
    "pdf", "tiff" or "jpg". `dpi` applies to raster formats (300 for print,
    600 for line art). editable_text=true keeps text as text in SVG / PDF so it
    can be edited in Illustrator / Inkscape. Returns the path and file size.
    """
    fmt = _check_format(format)
    return _save(path, _graph_export(item, fmt, _dpi(dpi, 30, 1200), editable_text))


@tool
def export_layout(layout: str, path: str, format: str = "png", dpi: int = 300) -> str:
    """Save a multi-panel layout (id or name) to a file on this computer.
    `format`: "png", "svg", "pdf", "tiff" or "jpg"; `dpi` applies to raster
    formats. Returns the path and file size."""
    fmt = _check_format(format)
    return _save(path, _layout_export(layout, fmt, _dpi(dpi, 30, 1200)))


# ----------------------------------------------------------------- headless
@tool
def run_analysis_on_data(analysis: str, columns: list[dict], options: dict | None = None) -> str:
    """Run an analysis directly on data you pass in — no app window needed and
    nothing is added to the user's project.

    `analysis`: id from list_analyses. `columns`: the data as [{"name": str,
    "type": "continuous" | "nominal" | "ordinal" (optional), "values": [...]}].
    `options`: see describe_analysis; here nothing is filled in automatically,
    so give the REQUIRED column options (e.g. {"columns": ["Control",
    "Treated"]} for a t test on two columns). Returns the result tables as
    text (P values like "<0.0001"), summaries and warnings; diagnostic plots
    are omitted.
    """
    cat = _catalog()
    a = _find(cat["analyses"], analysis, "analysis")
    reply = _json("POST", "/api/analyses/run", 300,
                  json={"analysis": a["id"], "options": options or {}, "data": {"columns": _columns(columns)}})
    if reply.get("status") != "ok":
        return (f"{a['name']} could not be run: {reply.get('message') or reply.get('detail') or 'unknown error'}\n"
                f"(describe_analysis(\"{a['id']}\") lists the options.)")
    return _clip(f"{a['name']}\n\n{_render_results(reply.get('results'))}")


@tool
def render_graph_from_data(graph_type: str, columns: list[dict], options: dict | None = None,
                           engine: str = "matplotlib", dpi: int = 110):
    """Draw a graph directly from data you pass in and return it as a PNG
    image — no app window needed and nothing is added to the user's project.

    `graph_type`: id from list_graph_types. `columns`: the data as [{"name",
    "type" (optional), "values": [...]}]. `options`: see describe_graph_type;
    nothing is filled in automatically, so give the REQUIRED column options
    (e.g. {"columns": ["Control", "Treated"]}). `engine`: "matplotlib" or
    "ggplot2" (needs R). `dpi`: 40–300.
    """
    cat = _catalog()
    g = _find(cat["graphs"], graph_type, "graph type")
    engine = engine or "matplotlib"
    if engine not in ("matplotlib", "ggplot2"):
        return 'engine must be "matplotlib" or "ggplot2".'
    if engine == "ggplot2" and not (cat.get("engines") or {}).get("r"):
        return 'R is not available on this machine, so the "ggplot2" engine cannot be used; use "matplotlib".'
    png = _image_bytes("/api/graphs/export", {
        "graph": {"type": g["id"], "engine": engine, "options": options or {}},
        "data": {"columns": _columns(columns)}, "format": "png", "dpi": _dpi(dpi, 40, 300)})
    return Image(data=png, format="png")


# ------------------------------------------------------------- plate reader
PLATE_TABLES = ("dose_response", "standard_curve", "summary", "wells", "grid")


def _plate_reads(path: str, text: str) -> dict:
    if bool(path) == bool(text):
        raise ToolError("Give either `path` (a plate-reader export on this computer) or `text` (its contents).")
    if path:
        src = Path(path).expanduser()
        if not src.is_file():
            raise ToolError(f"File not found: {src}")
        reply = _json("POST", "/api/plate/parse-file", 120,
                      files={"file": (src.name, src.read_bytes(), "application/octet-stream")})
    else:
        reply = _json("POST", "/api/plate/parse-text", 120, json={"text": text})
    if reply.get("status") != "ok":
        raise ToolError(f"The plate could not be read: {reply.get('message') or reply.get('detail') or 'unknown error'}")
    return reply


def _reads_text(reply: dict) -> str:
    lines = [f"{reply['format']}-well plate, {len(reply['reads'])} read(s):"]
    for i, r in enumerate(reply["reads"][:40]):
        values = [v for row in r["values"] for v in row if v is not None]
        span = f"{len(values)} wells, {min(values):g} to {max(values):g}" if values else "no values"
        lines.append(f"  {i}: “{r['name']}” ({span})")
    lines += [f"Warning: {w}" for w in reply.get("warnings") or []]
    return "\n".join(lines)


@tool
def read_plate(path: str = "", text: str = "") -> str:
    """Read a plate-reader export and say what is in it (plate format, reads,
    value ranges). Nothing is added to the project.

    Give `path` (CSV, TSV, TXT or XLSX on this computer) or `text` (pasted
    contents). Grid-shaped blocks (row letters × column numbers), several reads
    in one file and well lists (Well, value) are recognised.
    """
    return _clip(_reads_text(_plate_reads(path, text)))


@tool
def analyze_plate(layout: dict, path: str = "", text: str = "", blank: str = "mean", normalise: str = "none",
                  read: str = "", reference_read: str = "", reference: str = "subtract", cv_limit: float = 20,
                  create: list[str] | None = None) -> str:
    """Analyse a plate read with a layout: blank subtraction, normalisation,
    replicate statistics, Z′ and signal window, and optionally create tables.

    `layout`: {"format": 96, "regions": [...]} and/or {"wells": {"B2": {...}}}.
    A region is {"wells": "A1:A12,H1:H12", "role": "blank" | "positive" |
    "negative" | "standard" | "sample" | "exclude", "name", "conc", "unit",
    "series": {"start": 30, "factor": 3, "direction": "right" | "left" |
    "down" | "up"}}. A series dilutes from `start` across the region in that
    direction; wells with the same role, name and concentration are replicates.
    "positive" controls are 100 % effect, "negative" (vehicle) 0 %.
    `blank`: mean | median | none. `normalise`: none | percent_effect |
    percent_of_negative | fold. `read` / `reference_read`: read name or number
    from read_plate; the reference is subtracted or divided ("ratio").
    `create`: tables to make in the open app, any of "dose_response" (XY table
    for nonlinear_regression), "standard_curve" (for
    interpolate_standard_curve), "summary", "wells", "grid" (plate shaped, for
    a heatmap graph). Without `create` nothing is added and no window is needed.
    """
    wanted = list(create or [])
    bad = [k for k in wanted if k not in PLATE_TABLES]
    if bad:
        raise ToolError(f"Unknown table {bad[0]!r}. Use any of: {', '.join(PLATE_TABLES)}.")
    parsed = _plate_reads(path, text)
    settings: dict[str, Any] = {"blank": blank, "normalise": normalise, "reference": reference, "cv_limit": cv_limit}
    if read != "":
        settings["read"] = read
    if reference_read != "":
        settings["reference_read"] = reference_read
    reply = _json("POST", "/api/plate/analyze", 120,
                  json={"reads": parsed["reads"], "layout": layout, "settings": settings})
    if reply.get("status") != "ok":
        raise ToolError(f"The plate could not be analysed: {reply.get('message') or reply.get('detail') or 'unknown error'}")
    r = reply["result"]
    q = r["qc"]
    out = [f"Read “{r['read']}”" + (f", reference “{r['reference']}”" if r.get("reference") else "")
           + f"; {r['format']}-well plate. Values: {r['value_label']}."]
    if r["blank"]["value"] is not None:
        out.append(f"Blank ({r['blank']['method']} of {r['blank']['n']} wells): {_num(r['blank']['value'])}")
    if q["zprime"] is not None:
        out.append(f"Z′ {q['zprime']:.3f} (robust {_num(q['zprime_robust'])}), signal window {_num(q['signal_window'])}, "
                   f"S/B {_num(q['signal_background'])}, S/N {_num(q['signal_noise'])}. {q['verdict']}")
    groups = r["groups"]
    if groups:
        rows = [[g["role"], g["name"], "" if g["conc"] is None else f"{g['conc']:.4g} {g['unit']}".strip(),
                 str(g["n"]), _num(g["mean"]), _num(g["cv"]), _num(g["shown_mean"])] for g in groups[:MAX_ROWS]]
        out.append(_grid(["Role", "Name", "Concentration", "n", "Mean signal", "CV %", r["value_label"]], rows,
                         [False, False, True, True, True, True, True]))
        if len(groups) > MAX_ROWS:
            out.append(f"… {len(groups) - MAX_ROWS} more replicate groups (create the “summary” table to see all).")
    out += [f"Warning: {w}" for w in r.get("warnings") or []]
    for key in wanted:
        t = r["tables"].get(key)
        if not t:
            out.append(f"No {key} table: it needs "
                       + {"dose_response": "sample wells with concentrations.",
                          "standard_curve": "standard wells with concentrations.",
                          "summary": "marked wells."}.get(key, "values."))
            continue
        args: dict[str, Any] = {"name": t["name"], "columns": t["columns"]}
        kind = (t.get("table") or {}).get("kind")
        if kind:
            info = t["table"]["columns"]
            args = {"name": t["name"], "kind": kind, "y_title": t["table"].get("yTitle"),
                    "columns": [{**c, **i} for c, i in zip(t["columns"], info)]}
        res = _call("create_table", args, 120)
        out.append(f"Created table “{res.get('name', t['name'])}” (id {res.get('id')}).")
    return _clip("\n".join(out))


def main():
    """Entry point of the ``analysis-ui-mcp`` console script (stdio transport)."""
    mcp.run()


if __name__ == "__main__":
    main()
