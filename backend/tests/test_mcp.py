"""The MCP server: catalog tools, headless tools, bridged app-control tools
(with a simulated browser window) and one end-to-end run over stdio."""
from __future__ import annotations

import asyncio
import json
import os
import socket
import sys
import threading
import time

import httpx
import pytest

pytest.importorskip("mcp")

import uvicorn  # noqa: E402

from analysis_ui import mcp_server as m  # noqa: E402
from analysis_ui.app import app  # noqa: E402

PNG = b"\x89PNG\r\n\x1a\n"
COLS = [{"name": "Control", "type": "continuous", "values": [4.1, 5.2, 4.8, 5.5, 4.4, 5.0]},
        {"name": "Treated", "type": "continuous", "values": [6.3, 7.1, 6.8, 7.7, 6.1, 7.4]}]
GRAPH = {"type": "column_scatter", "engine": "matplotlib", "options": {"columns": ["Control", "Treated"]}}


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def server():
    port = free_port()
    srv = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
    thread = threading.Thread(target=srv.run, daemon=True)
    thread.start()
    url = f"http://127.0.0.1:{port}"
    deadline = time.time() + 30
    while time.time() < deadline:
        try:
            if httpx.get(url + "/api/health", timeout=1, trust_env=False).status_code == 200:
                break
        except httpx.TransportError:
            time.sleep(0.1)
    else:
        pytest.fail("the test server did not start")
    old = os.environ.get("AUI_URL")
    os.environ["AUI_URL"] = url
    yield url
    if old is None:
        os.environ.pop("AUI_URL", None)
    else:
        os.environ["AUI_URL"] = old
    srv.should_exit = True
    thread.join(3)


class FakeBrowser:
    """Plays the browser side of the agent bridge: listens on the SSE stream,
    answers every action from ``answers`` and records what it was asked."""

    def __init__(self, url: str):
        self.url = url
        self.calls: list[tuple[str, dict]] = []
        self.answers: dict = {}
        self.ready = threading.Event()
        self.stop = threading.Event()
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()
        assert self.ready.wait(10), "the fake browser could not connect"

    def _run(self):
        with httpx.Client(timeout=None, trust_env=False) as client:
            with client.stream("GET", self.url + "/api/agent/events") as resp:
                self.response = resp
                event = None
                try:
                    for line in resp.iter_lines():
                        if self.stop.is_set():
                            break
                        if line.startswith("event:"):
                            event = line[6:].strip()
                        elif line.startswith("data:"):
                            msg = json.loads(line[5:])
                            if event == "hello":
                                self.ready.set()
                            else:
                                threading.Thread(target=self._answer, args=(msg,), daemon=True).start()
                            event = None
                except (httpx.TransportError, httpx.StreamError):
                    pass

    def _answer(self, msg):
        action, args = msg["action"], msg["args"]
        self.calls.append((action, args))
        answer = self.answers.get(action, {"echo": action})
        if callable(answer):
            answer = answer(args)
        body = {"id": msg["id"], "ok": True, "result": answer}
        if isinstance(answer, Exception):
            body = {"id": msg["id"], "ok": False, "error": str(answer)}
        httpx.post(self.url + "/api/agent/result", json=body, timeout=10, trust_env=False)

    def last(self, action: str) -> dict:
        return next(args for a, args in reversed(self.calls) if a == action)

    def close(self):
        self.stop.set()
        try:
            self.response.close()
        except Exception:
            pass


@pytest.fixture(scope="module")
def _browser(server):
    # One window for the whole module: the server only notices a closed event
    # stream at its next keep-alive, so the tests that need "no window" run
    # before this fixture is first used (they are defined above it).
    b = FakeBrowser(server)
    yield b
    b.close()


@pytest.fixture()
def browser(_browser):
    _browser.calls.clear()
    _browser.answers.clear()
    return _browser


# ------------------------------------------------------------------ catalog
def test_catalog_tools(server):
    text = m.list_analyses()
    assert "ttest_unpaired" in text and "descriptives" in text
    assert len(text) < 15000
    only = m.list_analyses(search="unpaired t")
    assert "ttest_unpaired" in only and "anova_oneway" not in only
    assert "No analysis matches" in m.list_analyses(search="zzzzqq")

    desc = m.describe_analysis("ttest_unpaired")
    assert "columns" in desc and "REQUIRED" in desc and "welch" in desc and "only used when layout" in desc
    assert m.describe_analysis("Unpaired t test").startswith("ttest_unpaired")
    unknown = m.describe_analysis("ttest_unpaird")
    assert "Unknown analysis" in unknown and "ttest_unpaired" in unknown

    graphs = m.list_graph_types()
    assert "column_scatter" in graphs
    g = m.describe_graph_type("column_scatter")
    assert "Options of this graph type" in g and "palette" in g and "include_shared=true" in g
    full = m.describe_graph_type("column_scatter", include_shared=True)
    assert len(full) > len(g) and "- palette" in full and "- palette" not in g
    assert "Unknown graph type" in m.describe_graph_type("nope")

    assert "treatment_groups" in m.list_samples()
    styles = m.list_styles()
    assert "prism" in styles and "No app window is connected" in styles


def test_status_and_start_when_running(server):
    status = m.app_status()
    assert server in status and "Engines: Python" in status and "No app window" in status
    started = m.start_app(open_browser=False)
    assert "already running" in started and server in started


# ----------------------------------------------------------------- headless
def test_run_analysis_on_data(server):
    text = m.run_analysis_on_data("ttest_unpaired", COLS, {"columns": ["Control", "Treated"]})
    assert "Unpaired t test" in text and "P value" in text and "Control" in text
    assert "0.000" in text or "<0.0001" in text
    # P values are formatted, not dumped as raw floats
    assert "e-0" not in text

    text = m.run_analysis_on_data("descriptives", COLS, {"columns": ["Control", "Treated"]})
    assert "Mean" in text or "mean" in text

    missing = m.run_analysis_on_data("ttest_unpaired", COLS, {})
    assert "could not be run" in missing and "describe_analysis" in missing
    assert "Unknown analysis" in m.run_analysis_on_data("nope", COLS, {})
    assert "`columns` must be" in m.run_analysis_on_data("descriptives", [], {})


def test_render_results_formatting():
    text = m._render_results({"elements": [
        {"type": "heading", "text": "Main"},
        {"type": "table", "title": "T", "columns": [{"key": "g", "label": "Group", "format": "text"},
                                                    {"key": "p", "label": "P value", "format": "p"},
                                                    {"key": "x", "label": "Mean", "format": "num"}],
         "rows": [{"g": f"g{i}", "p": 1e-9, "x": 1234.5678} for i in range(60)], "footnotes": ["a note"]},
        {"type": "text", "kind": "summary", "title": None, "content": "Different."},
        {"type": "plot", "title": "QQ", "svg": "<svg/>"}], "warnings": ["careful"]})
    assert "## Main" in text and "<0.0001" in text and "1234.6" in text
    assert "20 more rows not shown" in text and "Note: a note" in text
    assert "Summary: Different." in text and "Warning: careful" in text and "1 diagnostic plot omitted" in text
    assert "<svg" not in text


def test_render_graph_from_data(server):
    img = m.render_graph_from_data("column_scatter", COLS, {"columns": ["Control", "Treated"]}, dpi=60)
    assert isinstance(img, m.Image) and img.data.startswith(PNG)
    bad = m.render_graph_from_data("column_scatter", COLS, {"columns": ["Nope"]})
    assert isinstance(bad, str) and "could not be drawn" in bad
    assert "engine must be" in m.render_graph_from_data("column_scatter", COLS, {}, engine="plotly")


# -------------------------------------------------------------------- errors
def test_no_app_window(server):
    for text in (m.get_state(), m.create_table("T", COLS), m.get_graph_image("g1"),
                 m.import_text("a,b\n1,2")):
        assert isinstance(text, str) and "No Analysis UI window is open" in text and server in text


def test_server_down(monkeypatch):
    monkeypatch.setenv("AUI_URL", f"http://127.0.0.1:{free_port()}")
    for text in (m.app_status(), m.list_analyses(), m.get_state(), m.run_analysis_on_data("descriptives", COLS, {}),
                 m.render_graph_from_data("column_scatter", COLS, {}), m.export_graph("g", "/nonexistent/x.png")):
        assert isinstance(text, str) and "not running" in text and "start_app" in text


def test_start_app_remote_address(monkeypatch):
    monkeypatch.setenv("AUI_URL", "http://192.0.2.1:9")
    monkeypatch.setattr(m, "_healthy", lambda timeout=2.0: False)
    assert "not a local address" in m.start_app(open_browser=False)


def test_start_app_spawns_server(monkeypatch):
    monkeypatch.setenv("AUI_URL", f"http://127.0.0.1:{free_port()}")
    monkeypatch.setenv("AUI_MCP_NO_BROWSER", "1")
    try:
        text = m.start_app(open_browser=True)
        assert "Started the Analysis UI server" in text
        assert "could not be opened" in text and "No app window is connected" in text
        assert "analyses" in m.app_status()
    finally:
        if m._started is not None:
            m._started.terminate()
            m._started.wait(10)
            m._started = None


# ------------------------------------------------------- bridged app control
def test_bridged_actions(browser):
    browser.answers.update({
        "get_state": {"project": "Demo", "tables": [{"id": "t1", "name": "Trial", "rows": 6, "columns": [
            {"name": "Control", "type": "continuous"}, {"name": "Sex", "type": "nominal", "levels": ["F", "M"]}]}],
            "analyses": [{"id": "a1", "name": "t test", "analysis": "ttest_unpaired", "table": "t1", "status": "ok"}],
            "graphs": [{"id": "g1", "name": "Dots", "graph_type": "column_scatter", "engine": "matplotlib",
                        "table": "t1", "status": "error", "message": "bad column"}],
            "layouts": [{"id": "l1", "name": "Figure 1", "graphs": ["g1"]}],
            "styles": [{"id": "prism", "label": "Classic", "builtin": True}], "default_style": "prism",
            "selection": "t1"},
        "get_table": {"id": "t1", "name": "Trial", "total_rows": 6, "columns": [
            {"name": "Control", "type": "continuous"}, {"name": "Sex", "type": "nominal"}],
            "rows": [[4.1, "F"], [5.2, None]]},
        "create_table": lambda a: {"id": "t9", "name": a["name"]},
        "import_text": {"tables": [{"id": "t3", "name": "Pasted"}]},
        "load_sample": {"tables": [{"id": "t4", "name": "Treatment groups"}]},
        "update_table": {"id": "t1", "name": "Renamed", "rows": 6, "columns": [{"name": "Ctl", "type": "continuous"}]},
        "delete_table": {"deleted": "t1"},
        "add_analysis": {"id": "a2", "name": "Unpaired t test", "kind": "analysis", "status": "ok",
                         "warnings": ["small n"], "results": "t = 2.10, P = 0.0412"},
        "add_graph": {"id": "g2", "name": "Scatter", "kind": "graph", "status": "incomplete",
                      "message": "Choose: Groups (columns)"},
        "set_options": {"id": "g2", "name": "Scatter", "kind": "graph", "status": "ok"},
        "get_item": {"id": "g2", "name": "Scatter", "kind": "graph", "status": "ok", "options": {"title": "Hi"}},
        "delete_item": {"deleted": "g2"},
        "list_styles": {"styles": [{"id": "prism", "label": "Classic", "builtin": True},
                                   {"id": "u1", "label": "My lab", "description": "ours", "builtin": False}],
                        "default_style": "u1"},
        "apply_style": {"applied": 3},
        "save_style": {"id": "u2", "label": "Poster"},
        "create_layout": {"id": "l2", "name": "Figure 2", "status": "ok"},
        "update_layout": {"id": "l2", "name": "Figure 2", "status": "error", "message": "unknown graph"},
        "select": {"selected": "g2"},
    })
    assert "1 app window connected" in m.app_status()

    state = m.get_state()
    for part in ("Project: Demo", "“Trial” (id t1), 6 rows", "Control [continuous]", "Sex [nominal]: F, M",
                 "ttest_unpaired", "bad column", "Figure 1", "Default style for new graphs: prism"):
        assert part in state

    table = m.get_table("Trial", max_rows=2)
    assert browser.last("get_table") == {"table": "Trial", "max_rows": 2}
    assert "6 rows × 2 columns" in table and "4.1" in table and "first 2 of 6 rows" in table

    assert "(id t9)" in m.create_table("New", [{"name": "x", "values": [1, 2]}, {"name": "g", "values": ["a", "b"]}])
    sent = browser.last("create_table")
    assert sent["name"] == "New" and [c["type"] for c in sent["columns"]] == ["continuous", "nominal"]
    assert "Every column needs" in m.create_table("Bad", [{"name": "x"}])

    # a table with a kind: the layout goes to the app, and columns may be left out
    m.create_table("G", [{"name": "Time", "values": ["0 h"]}, {"name": "Ctl – replicate 1", "values": [1]}],
                   kind="grouped", row_factor="Time", column_factor="Drug")
    sent = browser.last("create_table")
    assert (sent["kind"], sent["row_factor"], sent["column_factor"]) == ("grouped", "Time", "Drug") and "entry" not in sent
    m.create_table("Empty", kind="column", entry="mean_sd_n", data_sets=["WT", "KO"])
    assert browser.last("create_table") == {"name": "Empty", "kind": "column", "entry": "mean_sd_n", "data_sets": ["WT", "KO"]}
    m.create_table("M", [{"name": "a", "set": "WT", "role": "mean", "values": [1]}], kind="column", entry="mean_sd_n")
    assert browser.last("create_table")["columns"][0]["role"] == "mean"
    assert "Unknown table kind" in m.create_table("Bad", kind="matrix")
    assert "Unknown entry" in m.create_table("Bad", kind="column", entry="median")

    assert "“Pasted” (id t3)" in m.import_text("a\tb\n1\t2", name="Pasted")
    assert browser.last("import_text") == {"text": "a\tb\n1\t2", "name": "Pasted"}
    assert "t4" in m.load_sample("treatment_groups")
    assert browser.last("load_sample") == {"sample": "treatment_groups"}

    assert "Renamed" in m.update_table("t1", rename={"Control": "Ctl"}, set_cells=[{"column": "Ctl", "row": 0, "value": 1}])
    assert browser.last("update_table") == {"table": "t1", "rename": {"Control": "Ctl"},
                                            "set_cells": [{"column": "Ctl", "row": 0, "value": 1}]}
    assert "Nothing to change" in m.update_table("t1")
    assert "t1" in m.delete_table("t1")

    text = m.add_analysis("Trial", "ttest_unpaired", {"columns": ["Control", "Treated"]})
    assert browser.last("add_analysis") == {"table": "Trial", "analysis": "ttest_unpaired",
                                            "options": {"columns": ["Control", "Treated"]}}
    assert "id a2" in text and "status: ok" in text and "P = 0.0412" in text and "Warning: small n" in text

    text = m.add_graph("Trial", "column_scatter", engine="ggplot2", style="nature", name="Scatter")
    assert browser.last("add_graph") == {"table": "Trial", "graph_type": "column_scatter", "engine": "ggplot2",
                                         "style": "nature", "name": "Scatter"}
    assert "incomplete" in text and "Choose: Groups (columns)" in text and "set_options" in text

    assert "status: ok" in m.set_options("g2", {"title": "Hi"})
    assert browser.last("set_options") == {"item": "g2", "options": {"title": "Hi"}}
    assert "Nothing to change" in m.set_options("g2")
    assert '"title": "Hi"' in m.get_item("Scatter")
    assert "g2" in m.delete_item("g2")

    styles = m.list_styles()
    assert "My lab" in styles and "Default style for new graphs: u1" in styles and "nature" in styles
    assert "3 graphs" in m.apply_style("nature", set_default=True)
    assert browser.last("apply_style") == {"style": "nature", "set_default": True}
    assert "u2" in m.save_style("Poster", "g1")
    assert browser.last("save_style") == {"name": "Poster", "from_graph": "g1"}

    assert "id l2" in m.create_layout(["g1", "g2"], template="1+2", title="Fig", labels="a", width=7.5)
    assert browser.last("create_layout") == {"graphs": ["g1", "g2"], "template": "1+2", "title": "Fig",
                                             "labels": "a", "width": 7.5}
    text = m.update_layout("l2", template="row")
    assert browser.last("update_layout") == {"layout": "l2", "template": "row"}
    assert "status: error" in text and "unknown graph" in text
    assert "g2" in m.select("g2")
    assert browser.last("select") == {"id": "g2"}


def test_action_failed_message(browser):
    browser.answers["add_graph"] = RuntimeError("There is no table called “Nope”.")
    assert m.add_graph("Nope", "column_scatter") == "There is no table called “Nope”."


def test_import_file(browser, tmp_path):
    made = []
    browser.answers["create_table"] = lambda a: made.append(a) or {"id": f"t{len(made)}", "name": a["name"]}
    path = tmp_path / "trial data.csv"
    path.write_text("Group,Score\nA,1.5\nA,2.5\nB,3.5\nB,\n", encoding="utf-8")
    text = m.import_file(str(path))
    assert "Created table" in text and "(id t1)" in text and "4 rows × 2 columns" in text
    assert "Group [nominal]" in text and "Score [continuous]" in text
    cols = {c["name"]: c for c in made[0]["columns"]}
    assert cols["Score"]["values"][:3] == [1.5, 2.5, 3.5] and cols["Group"]["values"] == ["A", "A", "B", "B"]

    assert "(id t2)" in m.import_file(str(path), name="Custom")
    assert made[1]["name"] == "Custom"
    assert "File not found" in m.import_file(str(tmp_path / "missing.csv"))
    bad = tmp_path / "data.xyz"
    bad.write_bytes(b"\x00\x01")
    assert "could not be read" in m.import_file(str(bad))


def test_image_tools(browser, tmp_path):
    browser.answers["get_graph_export"] = {"graph": GRAPH, "columns": COLS}
    browser.answers["get_layout_export"] = {"layout": {"panels": [{"graph": GRAPH, "data": {"columns": COLS}}] * 2,
                                                       "cols": 2, "width": 6, "panel_height": 2.4}}
    img = m.get_graph_image("g1", dpi=60)
    assert isinstance(img, m.Image) and img.data.startswith(PNG)
    assert browser.last("get_graph_export") == {"item": "g1"}
    lay = m.get_layout_image("Figure 1", dpi=50)
    assert isinstance(lay, m.Image) and lay.data.startswith(PNG)
    assert browser.last("get_layout_export") == {"layout": "Figure 1"}

    out = tmp_path / "sub" / "graph.svg"
    text = m.export_graph("g1", str(out), format="svg")
    assert str(out) in text and "kB" in text and b"<svg" in out.read_bytes()[:2000]
    out = tmp_path / "figure.png"
    assert str(out) in m.export_layout("l1", str(out), dpi=60) and out.read_bytes().startswith(PNG)
    assert "Unsupported format" in m.export_graph("g1", str(tmp_path / "x.bmp"), format="bmp")

    browser.answers["get_graph_export"] = {"graph": {**GRAPH, "options": {"columns": ["Missing"]}}, "columns": COLS}
    assert "could not be drawn" in m.get_graph_image("g1")
    browser.answers["get_graph_export"] = RuntimeError("“a1” is an analysis, not a graph.")
    assert "not a graph" in m.get_graph_image("a1")


# ----------------------------------------------------- through the protocol
EXPECTED_TOOLS = {
    "start_app", "app_status", "list_analyses", "describe_analysis", "list_graph_types", "describe_graph_type",
    "list_samples", "list_styles", "get_state", "get_table", "create_table", "import_text", "import_file",
    "load_sample", "update_table", "delete_table", "add_analysis", "add_graph", "set_options", "get_item",
    "delete_item", "exclude_values", "graph_from_analysis", "create_schematic", "search_icons", "get_figure",
    "add_figure_elements", "update_figure_elements", "set_image_display", "apply_style", "save_style", "create_layout", "update_layout", "select", "get_graph_image",
    "get_layout_image", "export_graph", "export_layout", "run_analysis_on_data", "render_graph_from_data",
    "read_plate", "analyze_plate"}


def test_end_to_end_over_stdio(browser):
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    browser.answers["create_table"] = {"id": "t1", "name": "Trial"}
    browser.answers["get_graph_export"] = {"graph": GRAPH, "columns": COLS}

    async def run():
        params = StdioServerParameters(command=sys.executable, args=["-m", "analysis_ui.mcp_server"],
                                       env={**os.environ, "AUI_URL": browser.url})
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                init = await session.initialize()
                tools = (await session.list_tools()).tools
                listing = await session.call_tool("list_analyses", {"search": "t test"})
                created = await session.call_tool("create_table", {"name": "Trial", "columns": COLS})
                headless = await session.call_tool("run_analysis_on_data", {
                    "analysis": "ttest_unpaired", "columns": COLS, "options": {"columns": ["Control", "Treated"]}})
                image = await session.call_tool("get_graph_image", {"item": "g1", "dpi": 60})
                return init, tools, listing, created, headless, image

    init, tools, listing, created, headless, image = asyncio.run(asyncio.wait_for(run(), 60))
    assert "start_app" in (init.instructions or "")
    assert {t.name for t in tools} == EXPECTED_TOOLS
    assert all((t.description or "").strip() for t in tools)
    by_name = {t.name: t for t in tools}
    schema = getattr(by_name["add_graph"], "inputSchema", None) or by_name["add_graph"].input_schema
    assert set(schema["properties"]) == {"table", "graph_type", "options", "engine",
                                                                   "style", "name"}
    assert schema["required"] == ["table", "graph_type"]

    assert "ttest_unpaired" in listing.content[0].text
    assert "(id t1)" in created.content[0].text
    assert browser.last("create_table")["name"] == "Trial"
    assert "P value" in headless.content[0].text
    assert image.content[0].type == "image" and "image/png" in image.content[0].model_dump().values()
    import base64
    assert base64.b64decode(image.content[0].data).startswith(PNG)


def test_table_kind_is_reported():
    from analysis_ui import mcp_server as m
    table = {"kind": "grouped", "entry": "mean_sem_n", "row_factor": "Time", "column_factor": "Drug",
             "data_sets": ["Ctl", "Rx"], "analysis_columns": ["Time", "Drug", "Mean", "SEM", "N"]}
    text = m._kind_text(table)
    for part in ("grouped table", "mean, SEM and N", "Time (rows), Drug (columns)", "Ctl, Rx", "Time, Drug, Mean, SEM, N"):
        assert part in text
    assert m._kind_text({"name": "general"}) == ""
    state = m._render_state({"tables": [{"name": "G", "id": "s1", "rows": 2, "columns": [], **table}]})
    assert "grouped table" in state


# ------------------------------------------------------------------ plate reader
def test_analyze_plate_and_create_tables(browser):
    browser.answers["create_table"] = {"id": "t9", "name": "Dose–response – Read 1"}
    text = "\t1\t2\t3\t4\nA\t0.05\t1.05\t0.55\t0.10\nB\t0.05\t1.07\t0.57\t0.12\n"
    assert "24-well plate, 1 read" in m.read_plate(text=text)       # the smallest plate that holds 2 × 4
    layout = {"format": 96, "regions": [
        {"wells": "A1:B1", "role": "blank"}, {"wells": "A2:B2", "role": "negative"},
        {"wells": "A4:B4", "role": "positive"},
        {"wells": "A3:B3", "role": "sample", "name": "X", "conc": 1, "unit": "µM"}]}
    out = m.analyze_plate(layout, text=text, normalise="percent_effect", create=["dose_response", "standard_curve"])
    assert "Z′" in out and "Created table" in out and "No standard_curve table" in out
    args = browser.last("create_table")
    assert args["kind"] == "xy" and [c.get("role") for c in args["columns"]] == ["x", "y", "y"]
    # effect of the sample: 100 × (mean negative − sample) / (mean negative − mean positive)
    want = [100 * (1.01 - v) / (1.01 - 0.06) for v in (0.50, 0.52)]
    assert [c["values"][0] for c in args["columns"][1:]] == pytest.approx(want)
    assert "Unknown table" in m.analyze_plate(layout, text=text, create=["nope"])
