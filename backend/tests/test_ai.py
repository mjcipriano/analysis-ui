"""AI proxy, AI-assisted import and the agent bridge, against a fake
OpenAI-compatible server."""
import asyncio
import io
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from analysis_ui import ai, importer
from analysis_ui.agent_bridge import Bridge
from analysis_ui.app import app
from analysis_ui.core import AnalysisError

client = TestClient(app)


class FakeOpenAI(BaseHTTPRequestHandler):
    replies: list = []          # queue of assistant messages (dict) or (status, body) tuples
    seen: list = []

    def log_message(self, *a):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        FakeOpenAI.seen.append({"path": self.path, "auth": self.headers.get("Authorization"), "body": body})
        reply = FakeOpenAI.replies.pop(0) if FakeOpenAI.replies else {"role": "assistant", "content": "ready"}
        if isinstance(reply, tuple):
            status, payload = reply
        else:
            status, payload = 200, {"model": body["model"], "choices": [{"message": reply}], "usage": {"total_tokens": 5}}
        data = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


@pytest.fixture(scope="module")
def fake():
    server = HTTPServer(("127.0.0.1", 0), FakeOpenAI)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield {"base_url": f"http://127.0.0.1:{server.server_port}/v1", "api_key": "sk-test", "model": "test-model"}
    server.shutdown()


@pytest.fixture(autouse=True)
def _reset():
    FakeOpenAI.replies, FakeOpenAI.seen = [], []


def test_chat_passes_key_model_and_tools(fake):
    FakeOpenAI.replies = [{"role": "assistant", "content": None, "tool_calls": [
        {"id": "c1", "type": "function", "function": {"name": "get_table", "arguments": "{\"table\": \"A\"}"}}]}]
    out = ai.chat(fake, [{"role": "user", "content": "hi"}], tools=[{"type": "function", "function": {"name": "get_table"}}])
    assert out["message"]["tool_calls"][0]["function"]["name"] == "get_table" and out["message"]["content"] == ""
    seen = FakeOpenAI.seen[0]
    assert seen["path"] == "/v1/chat/completions" and seen["auth"] == "Bearer sk-test"
    assert seen["body"]["model"] == "test-model" and seen["body"]["tools"]


def test_chat_errors_are_readable(fake):
    FakeOpenAI.replies = [(401, {"error": {"message": "Incorrect API key"}})]
    with pytest.raises(AnalysisError, match="API key"):
        ai.chat(fake, [{"role": "user", "content": "x"}])
    FakeOpenAI.replies = [(200, {"unexpected": True})]
    with pytest.raises(AnalysisError, match="OpenAI chat format"):
        ai.chat(fake, [{"role": "user", "content": "x"}])
    with pytest.raises(AnalysisError, match="Could not reach"):
        ai.chat({"base_url": "http://127.0.0.1:9/v1", "api_key": "k"}, [{"role": "user", "content": "x"}])
    with pytest.raises(AnalysisError, match="http"):
        ai.chat({"base_url": "ftp://x"}, [])


def test_chat_retries_without_optional_parameters(fake):
    FakeOpenAI.replies = [(400, {"error": {"message": "temperature not supported"}}), {"role": "assistant", "content": "ok"}]
    assert ai.chat(fake, [{"role": "user", "content": "x"}])["message"]["content"] == "ok"
    assert "temperature" not in FakeOpenAI.seen[1]["body"]


def test_chat_endpoint_and_server_config(fake):
    r = client.post("/api/ai/chat", json={"config": fake, "messages": [{"role": "user", "content": "x"}]}).json()
    assert r["status"] == "ok" and r["message"]["content"] == "ready"
    r = client.post("/api/ai/chat", json={"config": {"base_url": "http://127.0.0.1:9/v1"}, "messages": []}).json()
    assert r["status"] == "error"
    cfg = client.get("/api/catalog").json()["ai"]
    assert set(cfg) == {"configured", "base_url", "model", "has_key"} and "api_key" not in cfg


MESSY = """Experiment 12 - plate reader,,,,
Date: 2024-03-02,,,,
,,,,
Sample,Control,Drug A,Drug B,
units,AU,AU,AU,
s1,1.5,2.5,3.5,
s2,1.7,2.9,3.1,
s3,1.6,2.2,3.9,
Mean,1.6,2.53,3.5,
note: s2 repeated,,,,
"""


def test_plan_is_applied_to_raw_cells_without_retyping_values():
    raw = importer.read_raw_text(MESSY, "plate")
    assert raw[0]["rows"][3][:4] == ["Sample", "Control", "Drug A", "Drug B"]
    plan = {"tables": [{"name": "Plate", "sheet": 0, "header_rows": [3], "first_row": 5, "last_row": 7,
                        "first_col": 0, "last_col": 3, "column_types": {"Sample": "nominal"}, "note": "units row skipped"}]}
    t = importer.apply_plan(raw, plan)[0]
    assert t["name"] == "Plate" and [c["name"] for c in t["columns"]] == ["Sample", "Control", "Drug A", "Drug B"]
    assert t["columns"][1]["values"] == [1.5, 1.7, 1.6] and t["columns"][1]["type"] == "continuous"
    assert t["columns"][0]["type"] == "nominal" and t["note"] == "units row skipped"


def test_plan_transpose_names_and_bad_ranges():
    raw = [{"name": "s", "rows": [["Control", 1, 2, 3], ["Treated", 4, 5, None], ["junk"]]}]
    t = importer.apply_plan(raw, {"tables": [{"sheet": 0, "header_rows": [], "first_row": 0, "last_row": 1, "first_col": 0,
                                              "last_col": 3, "transpose": True}]})[0]
    assert [c["name"] for c in t["columns"]] == ["Control", "Treated"] and t["columns"][1]["values"] == [4, 5, None]
    # out-of-range numbers are clamped, wrong sheet indexes are skipped
    t = importer.apply_plan(raw, {"tables": [{"sheet": 9}, {"sheet": 0, "first_row": -5, "last_row": 999, "first_col": 1,
                                                            "last_col": 99, "column_names": ["a", "b", "c"]}]})
    assert len(t) == 1 and [c["name"] for c in t[0]["columns"]] == ["a", "b", "c"]
    with pytest.raises(AnalysisError):
        importer.apply_plan(raw, {"tables": [{"sheet": 5}]})


def test_ai_import_endpoints(fake):
    plan = {"summary": "One plate.", "tables": [{"name": "Plate", "sheet": 0, "header_rows": [3], "first_row": 5, "last_row": 7,
                                                "first_col": 0, "last_col": 3, "suggest_analysis": "anova_oneway", "suggest_graph": "column_bar"}]}
    FakeOpenAI.replies = [{"role": "assistant", "content": "```json\n" + json.dumps(plan) + "\n```"}]
    r = client.post("/api/ai/import/text", json={"config": fake, "text": MESSY, "hint": "three groups"}).json()
    assert r["status"] == "ok" and r["summary"] == "One plate." and r["sheets"][0]["suggest_graph"] == "column_bar"
    prompt = FakeOpenAI.seen[0]["body"]["messages"][1]["content"]
    assert "r3: Sample | Control" in prompt and "three groups" in prompt and "column_bar" in prompt
    # an Excel file through the multipart endpoint
    buf = io.BytesIO()
    pd.DataFrame([["Title"], [None], ["g", "v"], ["a", 1], ["b", 2]]).to_excel(buf, header=False, index=False)
    FakeOpenAI.replies = [{"role": "assistant", "content": json.dumps({"tables": [
        {"name": "T", "sheet": 0, "header_rows": [2], "first_row": 3, "last_row": 4, "first_col": 0, "last_col": 1}]})}]
    r = client.post("/api/ai/import/file", files={"file": ("x.xlsx", buf.getvalue())}, data={"config": json.dumps(fake)}).json()
    assert r["status"] == "ok" and r["sheets"][0]["columns"][1]["values"] == [1, 2]
    FakeOpenAI.replies = [{"role": "assistant", "content": "I cannot help"}]
    r = client.post("/api/ai/import/text", json={"config": fake, "text": MESSY}).json()
    assert r["status"] == "error" and "without AI" in r["message"]


def test_preview_truncates_long_sheets():
    raw = [{"name": "big", "rows": [[i, i * 2] for i in range(500)]}]
    text = ai._preview(raw)
    assert "500 rows" in text and "r499: 499 | 998" in text and "not shown" in text and len(text) < 6000


def test_bridge_roundtrip_timeout_and_no_app():
    async def go():
        b = Bridge()
        assert (await b.call("get_state", {}))["code"] == "no_app"
        cid, queue = b.connect()

        async def browser():
            msg = await queue.get()
            b.resolve(msg["id"], True, {"echo": msg["args"], "action": msg["action"]})
            msg = await queue.get()
            b.resolve(msg["id"], False, error="There is no table “X”.")
        task = asyncio.create_task(browser())
        ok = await b.call("add_graph", {"table": "T"})
        assert ok == {"status": "ok", "result": {"echo": {"table": "T"}, "action": "add_graph"}}
        bad = await b.call("get_table", {"table": "X"})
        assert bad["status"] == "error" and bad["code"] == "action_failed" and "X" in bad["message"]
        await task
        assert (await b.call("slow", {}, timeout=0.05))["code"] == "timeout" and not b.pending
        b.disconnect(cid)
        assert b.connected == 0
    asyncio.run(go())


def test_agent_endpoints_without_app():
    # other test files may leave a simulated browser attached to the shared bridge
    from analysis_ui.agent_bridge import bridge
    bridge.clients.clear()
    bridge.order.clear()
    assert client.get("/api/agent/status").json() == {"status": "ok", "connected": 0}
    r = client.post("/api/agent/call", json={"action": "get_state"}).json()
    assert r["status"] == "error" and r["code"] == "no_app"
    assert client.post("/api/agent/result", json={"id": "nope", "ok": True}).json()["status"] == "ok"


def test_layout_cells_and_title():
    from analysis_ui import layouts
    wide = {"columns": [{"name": "A", "type": "continuous", "values": [1, 2, 3]}, {"name": "B", "type": "continuous", "values": [2, 4, 5]}]}
    panel = {"graph": {"type": "column_bar", "engine": "matplotlib", "options": {"layout": "wide", "columns": ["A", "B"]}}, "data": wide}
    spec = {"cols": 2, "width": 6, "panel_height": 2, "gap": 0.2, "title": "Fig <1>",
            "panels": [dict(panel, cell={"col": 0, "row": 0, "colspan": 2, "rowspan": 1}),
                       dict(panel, cell={"col": 0, "row": 1, "colspan": 1, "rowspan": 1}),
                       dict(panel, cell={"col": 1, "row": 1, "colspan": 1, "rowspan": 1})]}
    _, width, height, rects, title, _ = layouts._geometry(spec)
    assert rects[0][2] == pytest.approx(6) and rects[1][2] == pytest.approx(2.9) and rects[2][0] == pytest.approx(3.1)
    assert height == pytest.approx(rects[2][1] + 2)
    svg = layouts.render_layout(spec, "svg").decode()
    assert "Fig &lt;1&gt;" in svg and svg.count("<svg ") == 4
    assert layouts.render_layout(spec, "png", dpi=60)[:4] == b"\x89PNG"


def test_stylesets_only_use_known_options():
    from analysis_ui.graphs import GRAPHS, style
    known = {o["name"] for g in GRAPHS.values() for o in g.options}
    themes = {t["id"] for t in style.themes()}
    palettes = {p["id"] for p in style.palettes()["palettes"]}
    ids = set()
    for s in style.stylesets():
        assert s["id"] not in ids and s["label"] and s["description"]
        ids.add(s["id"])
        assert set(s["options"]) <= known, (s["id"], set(s["options"]) - known)
        assert s["options"]["theme"] in themes and s["options"]["palette"] in palettes
