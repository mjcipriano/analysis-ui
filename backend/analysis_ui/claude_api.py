"""HTTP endpoints of the "Connect to Claude" panel. They write into the user's home folder, so they only answer
the app's own page on this computer (:func:`analysis_ui.security.local_app_refusal`)."""
from __future__ import annotations

import logging
from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response

from . import claude_connect, desktop, desktop_api
from .security import DENIED, is_loopback, local_app_refusal

log = logging.getLogger("analysis_ui")
router = APIRouter(prefix="/api/claude")


def _refused(request: Request, write: bool) -> JSONResponse | None:
    client = request.client.host if request.client else None
    why = local_app_refusal(request.headers, client, write)
    if why is None:
        return None
    message = ("Claude can only be connected on the computer that runs Analysis UI (open it there as "
               "http://localhost…).") if why in ("remote", "host") else DENIED
    return JSONResponse({"status": "error", "message": message}, status_code=403)


def _command(request: Request) -> dict:
    server = request.scope.get("server") or (None, None)
    port = server[1] if is_loopback(server[0]) else request.url.port
    return claude_connect.server_command(url=f"http://127.0.0.1:{port or 8765}", desktop=bool(desktop_api.mode()))


def _status(request: Request) -> dict:
    return {"status": "ok", **claude_connect.status(_command(request))}


def _no_store(body: dict) -> JSONResponse:
    return JSONResponse(body, headers={"Cache-Control": "no-store"})


@router.get("/status")
def status(request: Request):
    return _refused(request, write=False) or _no_store(_status(request))


@router.post("/add")
def add(request: Request):
    refused = _refused(request, write=True)
    if refused:
        return refused
    command = _command(request)
    if command["problem"]:
        return _no_store({"status": "error", "message": command["problem"]})
    try:
        done = claude_connect.add_to_claude(command)
    except claude_connect.ConfigError as exc:
        return _no_store({"status": "error", "message": str(exc)})
    log.info("Added to Claude Desktop: %s", done["written"] or "(already there)")
    return _no_store({**_status(request), **done})


@router.post("/remove")
def remove(request: Request):
    refused = _refused(request, write=True)
    if refused:
        return refused
    try:
        done = claude_connect.remove_from_claude()
    except claude_connect.ConfigError as exc:
        return _no_store({"status": "error", "message": str(exc)})
    log.info("Removed from Claude Desktop: %s", done["written"] or "(was not there)")
    return _no_store({**_status(request), **done})


@router.get("/extension")
def extension(request: Request):
    """The desktop extension (.mcpb) that starts this installation."""
    refused = _refused(request, write=False)
    if refused:
        return refused
    command = _command(request)
    if command["problem"]:
        return JSONResponse({"status": "error", "message": command["problem"]}, status_code=409)
    try:
        from .mcp_server import TOOLS
    except ImportError:      # pragma: no cover  (reported as a problem above)
        TOOLS = {}
    icon = desktop.icon_path()
    body = claude_connect.extension_bytes(command, [{"name": n, "description": d} for n, d in TOOLS.items()],
                                          icon=None if icon is None else Path(icon))
    return Response(content=body, media_type="application/zip",
                    headers={"Content-Disposition": 'attachment; filename="analysis-ui.mcpb"', "Cache-Control": "no-store"})
