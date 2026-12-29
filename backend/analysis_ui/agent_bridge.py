"""Bridge between external agents (the MCP server, scripts) and the running
web app.

The project lives in the browser, so an agent action ("create a table", "add
an analysis", "restyle graph 3") is relayed to the connected browser tab,
executed there by the same code the built-in assistant uses, and the result
is passed back:

    agent --POST /api/agent/call--> server --SSE /api/agent/events--> browser
    agent <-------- reply ---------- server <--POST /api/agent/result-- browser
"""
from __future__ import annotations

import asyncio
import itertools
import json
import time
import uuid


class Bridge:
    def __init__(self):
        self.clients: dict[str, asyncio.Queue] = {}      # connection id -> outgoing queue
        self.order: list[str] = []                        # most recent last
        self.pending: dict[str, asyncio.Future] = {}
        self.loop: asyncio.AbstractEventLoop | None = None      # the server's loop, known once a tab connects
        self._ids = itertools.count(1)

    # ---- browser side
    def connect(self) -> tuple[str, asyncio.Queue]:
        cid = uuid.uuid4().hex
        try:
            self.loop = asyncio.get_running_loop()
        except RuntimeError:                            # connected outside the server (tests)
            pass
        self.clients[cid] = asyncio.Queue()
        self.order.append(cid)
        return cid, self.clients[cid]

    def disconnect(self, cid: str):
        self.clients.pop(cid, None)
        if cid in self.order:
            self.order.remove(cid)

    def resolve(self, call_id: str, ok: bool, result=None, error: str | None = None):
        fut = self.pending.pop(call_id, None)
        if fut and not fut.done():
            fut.set_result({"ok": ok, "result": result, "error": error})

    # ---- agent side
    @property
    def connected(self) -> int:
        return len(self.clients)

    async def call(self, action: str, args: dict | None, timeout: float = 60.0) -> dict:
        if not self.order:
            return {"status": "error", "code": "no_app",
                    "message": "The Analysis UI window is not open. Open the app in a browser "
                               "(the start_app tool returns its address) and try again."}
        cid = self.order[-1]
        call_id = f"c{next(self._ids)}-{uuid.uuid4().hex[:6]}"
        fut: asyncio.Future = asyncio.get_running_loop().create_future()
        self.pending[call_id] = fut
        await self.clients[cid].put({"id": call_id, "action": action, "args": args or {}})
        try:
            reply = await asyncio.wait_for(fut, timeout)
        except asyncio.TimeoutError:
            self.pending.pop(call_id, None)
            return {"status": "error", "code": "timeout",
                    "message": f"The app did not answer “{action}” within {int(timeout)} seconds."}
        if reply["ok"]:
            return {"status": "ok", "result": reply["result"]}
        return {"status": "error", "code": "action_failed", "message": reply["error"] or "The action failed."}


    def call_from_thread(self, action: str, args: dict | None, timeout: float = 30.0) -> dict | None:
        """``call`` for code running in a worker thread of the server. ``None`` when there is no window to ask
        (or when called on the server's own loop, where waiting would block the answer)."""
        loop = self.loop
        if not self.order or loop is None or not loop.is_running() or asyncio._get_running_loop() is not None:
            return None
        future = asyncio.run_coroutine_threadsafe(self.call(action, args, timeout), loop)
        try:
            return future.result(timeout + 5)
        except Exception:                               # the server is shutting down or stuck
            future.cancel()
            return None


bridge = Bridge()


async def event_stream(request):
    """Server-sent events for one browser tab."""
    cid, queue = bridge.connect()
    try:
        yield f"event: hello\ndata: {json.dumps({'connection': cid, 'time': time.time()})}\n\n"
        idle = 0.0
        while True:
            if await request.is_disconnected():      # checked every second so a closed tab is noticed quickly
                break
            try:
                msg = await asyncio.wait_for(queue.get(), timeout=1.0)
                idle = 0.0
                yield f"data: {json.dumps(msg)}\n\n"
            except asyncio.TimeoutError:
                idle += 1.0
                if idle >= 15:
                    idle = 0.0
                    yield ": keep-alive\n\n"
    finally:
        bridge.disconnect(cid)
