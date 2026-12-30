"""The few HTTP endpoints that only exist in the desktop application (``analysis_ui.desktop`` switches them on
with ``AUI_DESKTOP``): opening a file handed over by the operating system, saving an export through a native
"Save as" dialog, zooming the app's window, and the messages of a second start of the application (single
instance)."""
from __future__ import annotations

import base64
import logging
import os
import re
import secrets
import threading
from pathlib import Path
from typing import Any, Callable, Literal

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from . import __version__

MAX_OPEN_BYTES = 512 * 1024 * 1024
log = logging.getLogger("analysis_ui.desktop")


class State:
    """What the launcher and the endpoints share."""

    def __init__(self):
        self.token = secrets.token_urlsafe(24)       # written to the lock file: only local programs know it
        self.pending: list[dict] = []                # files waiting to be opened by the web app
        self.lock = threading.Lock()
        self.save_dialog: Callable[[str], str | None] | None = None      # native "Save as" (native window only)
        self.save_lock = threading.Lock()            # one dialog at a time
        self.on_activate: Callable[[], None] | None = None               # bring the window to the front
        self.on_quit: Callable[[], None] | None = None
        self.on_pending: Callable[[], None] | None = None                # tell the web app that a file is waiting
        self.zoom: Callable[[str], float] | None = None                  # zoom of the own window (not on Linux)

    # ---- files to open
    def queue_file(self, path: str | os.PathLike) -> str | None:
        """Read a file for the web app to open; returns an error message or None."""
        p = Path(path).expanduser()
        try:
            if not p.is_file():
                return f"“{p}” does not exist."
            if p.stat().st_size > MAX_OPEN_BYTES:
                return f"“{p.name}” is too large to open."
            data = p.read_bytes()
        except OSError as exc:
            return f"“{p}” could not be read: {exc}"
        with self.lock:
            self.pending.append({"name": p.name, "path": str(p), "data": base64.b64encode(data).decode("ascii")})
        if self.on_pending:
            try:
                self.on_pending()
            except Exception:      # pragma: no cover  (the web app also asks when it gets the focus)
                pass
        return None

    def take_pending(self) -> list[dict]:
        with self.lock:
            out, self.pending = self.pending, []
        return out


state = State()
router = APIRouter(prefix="/api/desktop")


def mode() -> str:
    """``native`` (own window), ``browser`` (the default browser shows the app) or ``""`` (not the desktop app)."""
    return os.environ.get("AUI_DESKTOP", "")


def info() -> dict | None:
    """For the catalog: tells the web app that it runs inside the desktop application."""
    if not mode():
        return None
    return {"native": mode() == "native", "save_dialog": state.save_dialog is not None or bool(os.environ.get("AUI_DESKTOP_SAVE_DIR")),
            "zoom": state.zoom is not None}


def _foreign(request: Request) -> bool:
    """True for a request sent by a page of another origin (a web site open in some browser): browsers always
    name the origin of such requests."""
    origin = request.headers.get("origin")
    if not origin or origin == "null":
        return origin == "null"
    host = request.headers.get("host") or ""
    return origin.split("://", 1)[-1] != host


def _denied():
    return JSONResponse({"status": "error", "message": "Not allowed."}, status_code=403)


class Activate(BaseModel):
    token: str
    open: list[str] = []


class Quit(BaseModel):
    token: str


class Zoom(BaseModel):
    action: Literal["get", "in", "out", "reset"]


@router.get("/ping")
def ping():
    return {"app": "analysis-ui", "version": __version__, "pid": os.getpid(), "mode": mode()}


@router.post("/activate")
def activate(req: Activate):
    """A second start of the application: show the running one (and open the files it was given)."""
    if not secrets.compare_digest(req.token, state.token):
        return _denied()
    errors = [e for e in (state.queue_file(p) for p in req.open) if e]
    if state.on_activate:
        try:
            state.on_activate()
        except Exception:      # pragma: no cover
            pass
    return {"status": "ok", "errors": errors}


@router.post("/quit")
def quit_(req: Quit):
    if not secrets.compare_digest(req.token, state.token):
        return _denied()
    if state.on_quit:
        threading.Timer(0.2, state.on_quit).start()
    return {"status": "ok"}


@router.post("/zoom")
def zoom(req: Zoom, request: Request):
    """Read or change the zoom of the app's own window (a page cannot do that itself). ``unavailable`` when the
    app is shown in a browser, which has its own zoom."""
    if _foreign(request):
        return _denied()
    if state.zoom is None:
        return {"status": "unavailable"}
    try:
        factor = state.zoom(req.action)
    except Exception as exc:
        log.warning("zoom failed: %s", exc)
        return {"status": "error", "message": f"The zoom could not be changed ({exc})."}
    return {"status": "ok", "zoom": round(float(factor), 3)}


@router.get("/pending")
def pending(request: Request):
    """The files the application was asked to open (each is handed out once)."""
    if _foreign(request):
        return _denied()
    return JSONResponse({"status": "ok", "files": [{"name": f["name"], "data": f["data"]} for f in state.take_pending()]},
                        headers={"Cache-Control": "no-store"})


def _safe_filename(name: str) -> str:
    name = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "_", os.path.basename(name or "")).strip(" .")
    return name or "export"


def _unique(path: Path) -> Path:
    if not path.exists():
        return path
    stem, suffix = path.name, ""
    for ext in (".aui.json",):
        if path.name.lower().endswith(ext):
            stem, suffix = path.name[:-len(ext)], path.name[-len(ext):]
            break
    else:
        stem, suffix = path.stem, path.suffix
    for i in range(2, 10000):
        cand = path.with_name(f"{stem} ({i}){suffix}")
        if not cand.exists():
            return cand
    return path      # pragma: no cover


def save_bytes(name: str, data: bytes) -> dict[str, Any]:
    """Save an export where the user says. ``AUI_DESKTOP_SAVE_DIR`` (tests, kiosks) saves without asking."""
    name = _safe_filename(name)
    fixed = os.environ.get("AUI_DESKTOP_SAVE_DIR")
    with state.save_lock:
        if fixed:
            target: Path | None = _unique(Path(fixed) / name)
        elif state.save_dialog is not None:
            try:
                chosen = state.save_dialog(name)
            except Exception as exc:
                return {"status": "unavailable", "message": f"{type(exc).__name__}: {exc}"}
            target = Path(chosen) if chosen else None
        else:
            return {"status": "unavailable"}
        if target is None:
            return {"status": "cancelled"}
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        except OSError as exc:
            return {"status": "error", "message": f"The file could not be saved: {exc}"}
    return {"status": "ok", "path": str(target), "name": target.name}


@router.post("/save")
async def save(request: Request, name: str = "export"):
    """Save the request body as a file chosen in a native "Save as" dialog (downloads do not work in every
    embedded web view). ``unavailable`` tells the web app to use an ordinary download instead."""
    if _foreign(request):
        return _denied()
    data = await request.body()
    from starlette.concurrency import run_in_threadpool
    return await run_in_threadpool(save_bytes, name, data)
