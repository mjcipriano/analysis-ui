"""``analysis-ui-desktop``: Analysis UI as a desktop application.

Starts the server on a free port of this computer only (127.0.0.1), waits until it answers and shows the app
in a native window (pywebview). Where a native window is not possible (pywebview or its platform backend is
missing, no WebView2 runtime on Windows, a Linux build without GTK/Qt) the default browser shows the app and a
small launcher window (or the terminal) keeps it running until it is closed.

Starting the application again while it runs shows the running one (and opens the file it was given) instead
of starting a second server. This module imports without pywebview.

``--mcp`` runs the MCP server on stdin/stdout instead (``mcp_server``; the installed application also has the
console program ``analysis-ui-mcp`` for that, which Windows needs).
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import re
import signal
import socket
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Callable

APP_NAME = "Analysis UI"
HOST = "127.0.0.1"
#: The web view keeps the auto-saved session and the recent projects per address, so the port must be the same
#: at every start whenever possible.
PORT_BASE = 18765
PORT_TRIES = 10
LOCK_NAME = "instance.json"
log = logging.getLogger("analysis_ui.desktop")


# ------------------------------------------------------------------ folders
def user_data_dir(env: dict | None = None, platform: str | None = None) -> Path:
    """The per-user folder of the application (web view profile, lock file, log, caches)."""
    env = os.environ if env is None else env
    platform = platform or sys.platform
    if env.get("AUI_DATA_DIR"):
        return Path(env["AUI_DATA_DIR"])
    home = Path(env.get("HOME") or env.get("USERPROFILE") or os.path.expanduser("~"))
    if platform.startswith("win"):
        return Path(env.get("LOCALAPPDATA") or home / "AppData" / "Local") / "AnalysisUI"
    if platform == "darwin":
        return home / "Library" / "Application Support" / APP_NAME
    return Path(env.get("XDG_DATA_HOME") or home / ".local" / "share") / "analysis-ui"


def bundle_dir() -> Path | None:
    """The folder with the files of a frozen application (PyInstaller's ``_internal``)."""
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
    return None


# -------------------------------------------------------------------- ports
def port_is_free(port: int, host: str = HOST) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.bind((host, port))
        except OSError:
            return False
    return True


def bind_socket(preferred: int | None = None, host: str = HOST, base: int = PORT_BASE, tries: int = PORT_TRIES) -> socket.socket:
    """A listening socket on this computer only: the wanted port, else the first free one of the usual range,
    else any free port."""
    candidates = ([preferred] if preferred else []) + [base + i for i in range(tries)] + [0]
    last: OSError | None = None
    for port in candidates:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        if os.name != "nt":                            # on Windows SO_REUSEADDR would allow two servers on one port
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind((host, port))
            s.listen(128)
            return s
        except OSError as exc:
            last = exc
            s.close()
    raise OSError(f"No free port on {host}: {last}")


def choose_port(preferred: int | None = None, host: str = HOST, base: int = PORT_BASE, tries: int = PORT_TRIES) -> int:
    s = bind_socket(preferred, host, base, tries)
    try:
        return s.getsockname()[1]
    finally:
        s.close()


# ---------------------------------------------------------- single instance
def _http_json(url: str, payload: dict | None = None, timeout: float = 2.0) -> dict:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"} if data else {})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))      # never through a proxy
    with opener.open(req, timeout=timeout) as res:
        return json.loads(res.read().decode("utf-8"))


def read_lock(data_dir: Path) -> dict | None:
    try:
        lock = json.loads((data_dir / LOCK_NAME).read_text(encoding="utf-8"))
        return lock if isinstance(lock, dict) and isinstance(lock.get("port"), int) else None
    except (OSError, ValueError):
        return None


def write_lock(data_dir: Path, port: int, token: str) -> Path:
    data_dir.mkdir(parents=True, exist_ok=True)
    path = data_dir / LOCK_NAME
    tmp = path.with_suffix(f".{os.getpid()}.tmp")
    tmp.write_text(json.dumps({"pid": os.getpid(), "port": port, "token": token, "started": time.time()}), encoding="utf-8")
    try:
        os.chmod(tmp, 0o600)
    except OSError:      # pragma: no cover
        pass
    os.replace(tmp, path)
    return path


def remove_lock(data_dir: Path) -> None:
    lock = read_lock(data_dir)
    if lock and lock.get("pid") == os.getpid():
        try:
            (data_dir / LOCK_NAME).unlink()
        except OSError:      # pragma: no cover
            pass


def running_instance(data_dir: Path, timeout: float = 1.5) -> dict | None:
    """The lock of an instance that is really running (it answers on its port), else None."""
    lock = read_lock(data_dir)
    if not lock or lock.get("pid") == os.getpid():
        return None
    try:
        reply = _http_json(f"http://{HOST}:{lock['port']}/api/desktop/ping", timeout=timeout)
    except (OSError, ValueError, urllib.error.URLError):
        return None
    return lock if reply.get("app") == "analysis-ui" else None


def activate_running(lock: dict, files: list[str]) -> bool:
    try:
        reply = _http_json(f"http://{HOST}:{lock['port']}/api/desktop/activate",
                           {"token": lock.get("token", ""), "open": [str(Path(f).expanduser().resolve()) for f in files]}, timeout=10)
    except (OSError, ValueError, urllib.error.URLError):
        return False
    return reply.get("status") == "ok"


# ------------------------------------------------------------ process setup
def _dispatch_helper_process() -> None:
    """kaleido starts its browser through ``<python> <wrapper.py> <browser> …`` on Linux and macOS. In a frozen
    application "<python>" is this executable, so that call arrives here and must run the wrapper."""
    if len(sys.argv) > 2 and os.path.basename(sys.argv[1]) == "_unix_pipe_chromium_wrapper.py":
        restore_library_env()
        sys.argv = sys.argv[1:]
        import runpy
        runpy.run_module("choreographer.browsers._unix_pipe_chromium_wrapper", run_name="__main__")
        sys.exit(0)


def restore_library_env() -> None:
    """PyInstaller points the library search path at its own folder; programs started from here (R, the browser)
    must get the path the user had."""
    if not getattr(sys, "frozen", False):
        return
    for var in ("LD_LIBRARY_PATH", "DYLD_LIBRARY_PATH"):
        orig = os.environ.get(var + "_ORIG")
        if orig is not None:
            os.environ[var] = orig
        else:
            os.environ.pop(var, None)


def _fix_stdio() -> None:
    """A windowed Windows program has no stdout/stderr at all: give libraries that print something to write to."""
    for name in ("stdout", "stderr"):
        if getattr(sys, name) is None:
            setattr(sys, name, open(os.devnull, "w", encoding="utf-8"))      # noqa: SIM115
    if sys.stdin is None:
        sys.stdin = open(os.devnull, encoding="utf-8")      # noqa: SIM115
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")      # type: ignore[union-attr]
        except Exception:
            pass


def _cairo_dirs() -> list[Path]:
    base = bundle_dir()
    if base is None:
        return []
    return [d for d in (base / "cairo", base, Path(sys.executable).resolve().parent) if d.is_dir()]


def setup_native_libraries() -> str | None:
    """Make the cairo library that ships with a frozen application the one cairocffi (cairosvg) loads; returns
    its path. Without a bundled cairo the system's is used as usual (and a missing one is a friendly error)."""
    names = {"win32": ("libcairo-2.dll", "cairo-2.dll", "cairo.dll"), "darwin": ("libcairo.2.dylib",)}.get(sys.platform, ("libcairo.so.2",))
    found = next((d / n for d in _cairo_dirs() for n in names if (d / n).is_file()), None)
    if found is None:
        return None
    if sys.platform == "win32":
        folder = str(found.parent)
        os.environ["PATH"] = folder + os.pathsep + os.environ.get("PATH", "")
        os.environ["CAIROCFFI_DLL_DIRECTORIES"] = folder
        try:
            os.add_dll_directory(folder)      # type: ignore[attr-defined]
        except (OSError, AttributeError):      # pragma: no cover
            pass
    import ctypes.util
    original = ctypes.util.find_library

    def find_library(name):
        if name in ("cairo", "cairo-2", "libcairo-2"):
            return str(found)
        return original(name)

    ctypes.util.find_library = find_library
    return str(found)


def setup_environment(data_dir: Path) -> None:
    """Settings of the process that must be in place before the scientific packages are imported."""
    os.environ.setdefault("AUI_DESKTOP", "native")
    if getattr(sys, "frozen", False):
        os.environ.setdefault("AUI_APP_DIR", str(Path(sys.executable).resolve().parent))
    # matplotlib's font list is slow to build: keep it between starts (PyInstaller would use a new temporary
    # folder every time). numba (UMAP) needs no setting: in a frozen program it keeps its compiled code in the
    # user's cache folder (~/.cache/numba, %LOCALAPPDATA%/numba), never next to the executable.
    frozen = bool(getattr(sys, "frozen", False))
    if frozen or not os.environ.get("MPLCONFIGDIR"):
        try:
            (data_dir / "cache" / "matplotlib").mkdir(parents=True, exist_ok=True)
            os.environ["MPLCONFIGDIR"] = str(data_dir / "cache" / "matplotlib")
        except OSError:      # pragma: no cover
            pass
    if getattr(sys, "frozen", False):
        os.environ.setdefault("JOBLIB_MULTIPROCESSING", "0")      # never start copies of the application as workers
        restore_library_env()
    setup_native_libraries()


def setup_logging(data_dir: Path, verbose: bool = False) -> Path | None:
    handlers: list[logging.Handler] = [logging.StreamHandler()]
    path: Path | None = None
    try:
        (data_dir / "logs").mkdir(parents=True, exist_ok=True)
        path = data_dir / "logs" / "analysis-ui.log"
        if path.exists() and path.stat().st_size > 2_000_000:
            path.replace(path.with_suffix(".log.1"))
        handlers.append(logging.FileHandler(path, encoding="utf-8"))
    except OSError:
        path = None
    logging.basicConfig(level=logging.DEBUG if verbose else logging.INFO, handlers=handlers, force=True,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    _quiet_libraries()
    return path


def _quiet_libraries() -> None:
    for noisy in ("matplotlib", "PIL", "fontTools", "numba", "asyncio", "choreographer", "kaleido", "urllib3", "logistro"):
        logging.getLogger(noisy).setLevel(logging.WARNING)


# ------------------------------------------------------------------- server
class Server:
    """The web server in a background thread, on this computer only."""

    def __init__(self, sock: socket.socket):
        import uvicorn

        from .app import app
        self.sock = sock
        self.port = sock.getsockname()[1]
        self.url = f"http://{HOST}:{self.port}"
        self._server = uvicorn.Server(uvicorn.Config(app, host=HOST, port=self.port, log_level="warning", access_log=False))
        self._thread = threading.Thread(target=self._run, name="aui-server", daemon=True)
        self.error: BaseException | None = None

    def _run(self):
        try:
            self._server.run(sockets=[self.sock])
        except BaseException as exc:      # pragma: no cover
            self.error = exc
            log.exception("The server stopped")

    def start(self, timeout: float = 90.0) -> None:
        self._thread.start()
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if self.error is not None or not self._thread.is_alive():
                raise RuntimeError(f"The server did not start: {self.error}")
            try:
                if _http_json(self.url + "/api/health", timeout=2).get("status") == "ok":
                    return
            except (OSError, ValueError, urllib.error.URLError):
                time.sleep(0.1)
        raise RuntimeError("The server did not answer in time.")

    def stop(self) -> None:
        self._server.should_exit = True
        self._thread.join(timeout=8)
        try:
            from .core import rbridge
            if rbridge._pool is not None:
                rbridge._pool.shutdown()
        except Exception:      # pragma: no cover
            pass
        try:
            from .graphs.plotly_engine import export
            export._stop()
        except Exception:      # pragma: no cover
            pass


# -------------------------------------------------------------------- zoom
#: The steps of Ctrl+plus / Ctrl+minus in the app's window (those of Edge and Chrome).
ZOOM_STEPS = (0.25, 1 / 3, 0.5, 2 / 3, 0.75, 0.8, 0.9, 1.0, 1.1, 1.25, 1.5, 1.75, 2.0, 2.5, 3.0, 4.0, 5.0)


def next_zoom(current: float, action: str) -> float:
    """The zoom factor after ``action`` (``in``, ``out``, ``reset`` or ``get``) at the factor ``current``. Zooming
    with the mouse wheel leaves factors between two steps: "in" and "out" then go to the neighbouring step."""
    if action == "reset":
        return 1.0
    if action == "in":
        return next((z for z in ZOOM_STEPS if z > current * 1.01), max(current, ZOOM_STEPS[-1]))
    if action == "out":
        return next((z for z in reversed(ZOOM_STEPS) if z < current / 1.01), min(current, ZOOM_STEPS[0]))
    if action == "get":
        return current
    raise ValueError(f"unknown zoom action {action!r}")


def _winforms_zoom(window) -> Callable[[str], float]:
    """Windows: the zoom factor of the WebView2 control, read and set on the thread of the window."""

    def zoom(action: str) -> float:
        import System

        form = window.native
        control = form.browser.webview
        out: dict = {}

        def apply():
            try:
                current = float(control.ZoomFactor)
                target = next_zoom(current, action)
                if abs(target - current) > 1e-6:
                    control.ZoomFactor = float(target)
                out["zoom"] = float(control.ZoomFactor)
            except Exception as exc:
                out["error"] = f"{type(exc).__name__}: {exc}"
            return None

        form.Invoke(System.Func[System.Object](apply))
        if "zoom" not in out:
            raise RuntimeError(out.get("error") or "the window did not answer")
        return out["zoom"]

    return zoom


def _cocoa_zoom(window) -> Callable[[str], float]:      # pragma: no cover  (macOS only)
    """macOS: the page zoom of the WKWebView (macOS 11 and later), on the main thread."""

    def zoom(action: str) -> float:
        from PyObjCTools import AppHelper
        from webview.platforms.cocoa import BrowserView

        view = BrowserView.instances[window.uid].webview
        out: dict = {}
        done = threading.Event()

        def apply():
            try:
                current = float(view.pageZoom())
                target = next_zoom(current, action)
                if abs(target - current) > 1e-6:
                    view.setPageZoom_(target)
                out["zoom"] = float(view.pageZoom())
            except Exception as exc:
                out["error"] = f"{type(exc).__name__}: {exc}"
            finally:
                done.set()

        AppHelper.callAfter(apply)
        if not done.wait(5) or "zoom" not in out:
            raise RuntimeError(out.get("error") or "the window did not answer")
        return out["zoom"]

    return zoom


def window_zoom(window, platform: str | None = None) -> Callable[[str], float] | None:
    """How to read and change the zoom of the app's own window, or None where the app cannot (Linux)."""
    platform = platform or sys.platform
    if platform == "win32":
        return _winforms_zoom(window)
    if platform == "darwin":
        return _cocoa_zoom(window)
    return None


# ---------------------------------------------------------- bring to front
def _winforms_activate(window) -> Callable[[], None]:
    """Windows: show the window again, on its own thread and without waiting for it. Setting ``TopMost`` from
    another thread (what ``window.on_top`` does there) can deadlock the whole program: the caller holds Python's
    lock while Windows waits for the window's thread, which needs that lock to run its event handlers."""

    def activate() -> None:
        import System
        from System.Windows.Forms import FormWindowState

        form = window.native

        def bring():
            try:
                if form.WindowState == FormWindowState.Minimized:
                    form.WindowState = FormWindowState.Normal
                form.Show()
                form.Activate()
                form.TopMost = True
                form.TopMost = False
            except Exception:      # pragma: no cover
                log.exception("The window could not be brought to the front")
            return None

        form.BeginInvoke(System.Func[System.Object](bring))

    return activate


def window_activate(window, platform: str | None = None) -> Callable[[], None]:
    """Bring the app's own window to the front (a second start of the application)."""
    if (platform or sys.platform) == "win32":
        return _winforms_activate(window)

    def activate() -> None:      # on macOS and Linux the window library does these on the right thread
        for step in (window.restore, window.show, lambda: setattr(window, "on_top", True),
                     lambda: setattr(window, "on_top", False)):
            try:
                step()
            except Exception:      # pragma: no cover
                pass

    return activate


# ---------------------------------------------- settings of the web view
def debug_port(env: dict | None = None) -> int | None:
    """``AUI_DEBUG_PORT``: open the Chrome DevTools protocol of the app's window on this port of this computer, so
    that automated tests can drive the real window (Windows). Off unless the variable is set; anything that can
    reach the port controls the app, so it is for testing only."""
    env = os.environ if env is None else env
    raw = (env.get("AUI_DEBUG_PORT") or "").strip()
    if not raw:
        return None
    if raw.isdigit() and 1024 <= int(raw) <= 65535:
        return int(raw)
    log.warning("AUI_DEBUG_PORT=%r is not a port number between 1024 and 65535: ignored", raw)
    return None


#: Virtual key codes that open the window's menu in Windows when they are tapped on their own: Alt and F10.
MENU_KEYS = (0x12, 0x79)


def keep_menu_closed(sender, e) -> None:
    """A key event of the web view (WinForms ``KeyDown`` / ``KeyUp``). A tap of Alt or F10 makes Windows enter the
    window's menu, in a loop of its own that runs while the web view is waiting for the application, and the app
    stops answering. The app has no such menu: the key is marked as dealt with. Combinations (Alt+F4, AltGr,
    Shift+F10) are left alone."""
    if e.KeyValue in MENU_KEYS and not e.Control and not e.Shift:
        e.Handled = True


def configure_webview2() -> None:
    """Windows: what pywebview does not offer. Pinch zoom (touch screens, touchpads) is switched off: unlike the
    ordinary zoom it cannot be undone by the app, so a stray gesture would leave the interface magnified. The View
    controls (Ctrl+plus, Ctrl+minus, Ctrl+0) and Ctrl+wheel stay. A tap of Alt or F10 no longer opens the
    window's menu (:func:`keep_menu_closed`)."""
    try:
        from webview.platforms import edgechromium
    except Exception as exc:
        log.debug("no WebView2 backend to configure: %s", exc)
        return
    original = edgechromium.EdgeChrome.on_webview_ready
    if getattr(original, "_aui_patched", False):
        return

    def on_webview_ready(self, sender, args):
        original(self, sender, args)          # applies pywebview's settings and starts loading the page
        try:
            if args.IsSuccess:
                sender.CoreWebView2.Settings.IsPinchZoomEnabled = False
                log.info("pinch zoom is off")
        except Exception as exc:              # an old WebView2 runtime without the setting
            log.warning("pinch zoom stays on: %s", exc)
        try:
            if args.IsSuccess:
                sender.KeyDown += keep_menu_closed
                sender.KeyUp += keep_menu_closed
                log.info("Alt and F10 do not open the window's menu")
        except Exception as exc:
            log.warning("Alt and F10 still open the window's menu: %s", exc)

    on_webview_ready._aui_patched = True
    edgechromium.EdgeChrome.on_webview_ready = on_webview_ready


# ------------------------------------------------------------ native window
def webview2_available() -> bool:
    """Windows: is the Edge WebView2 runtime installed? (Without it pywebview would fall back to the Internet
    Explorer engine, which cannot show the app.)"""
    if sys.platform != "win32":
        return True
    try:      # pragma: no cover  (Windows only)
        import winreg
        keys = ("{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}", "{2CD8A007-E189-409D-A2C8-9AF4EF3C72AA}",
                "{0D50BFEC-CD6A-4F9A-964C-C7416E3ACB10}", "{65C35B14-6C1D-4122-AC46-7148CC9D6497}")
        for root, base in ((winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\EdgeUpdate\Clients"),
                           (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients"),
                           (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\EdgeUpdate\Clients")):
            for key in keys:
                try:
                    with winreg.OpenKey(root, base + "\\" + key) as k:
                        version = str(winreg.QueryValueEx(k, "pv")[0])
                    if version and version != "0.0.0.0":
                        return True
                except OSError:
                    continue
        return False
    except Exception:      # pragma: no cover
        return False


def native_window_problem() -> str | None:
    """Why a native window cannot be used here, or None when it can."""
    if os.environ.get("AUI_DESKTOP_BROWSER"):
        return "the browser was asked for (AUI_DESKTOP_BROWSER)"
    try:
        import webview
    except Exception as exc:
        return f"pywebview is not available ({type(exc).__name__}: {exc})"
    if not webview2_available():
        return "the Microsoft Edge WebView2 runtime is not installed"
    if sys.platform.startswith("linux") and not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        return "there is no display"
    try:
        import importlib
        importlib.import_module("webview.guilib").initialize()      # (webview.guilib itself is a variable of the package)
    except Exception as exc:
        return f"no window toolkit for pywebview ({type(exc).__name__}: {exc})"
    return None


def icon_path() -> str | None:
    for base in (bundle_dir(), Path(__file__).resolve().parents[2] / "packaging"):
        if base and (base / "icon.png").is_file():
            return str(base / "icon.png")
    return None


def run_native(server: Server, data_dir: Path, state) -> bool:
    """Show the app in a native window and block until it is closed. False when the window could not be made
    (the caller then uses the browser)."""
    import webview
    last_dir = {"path": str(Path.home() / "Documents") if (Path.home() / "Documents").is_dir() else str(Path.home())}
    shown = threading.Event()

    def save_dialog(name: str) -> str | None:
        kind = webview.FileDialog.SAVE if hasattr(webview, "FileDialog") else 30
        ext = name.rsplit(".", 1)[-1] if "." in name else ""
        types = (f"{ext.upper()} file (*.{ext})", "All files (*.*)") if re.fullmatch(r"[A-Za-z0-9]+", ext) else ()
        try:
            res = window.create_file_dialog(kind, directory=last_dir["path"], save_filename=name, file_types=types)
        except (ValueError, TypeError):
            res = window.create_file_dialog(kind, directory=last_dir["path"], save_filename=name)
        if not res:
            return None
        path = res if isinstance(res, str) else res[0]
        if ext and "." not in os.path.basename(path):
            path += "." + ext
        last_dir["path"] = os.path.dirname(path)
        return path

    def pending():
        try:
            window.evaluate_js("window.dispatchEvent(new Event('aui-desktop-open'))")
        except Exception:      # pragma: no cover
            pass

    try:
        webview.settings["ALLOW_DOWNLOADS"] = True
        webview.settings["OPEN_EXTERNAL_LINKS_IN_BROWSER"] = True
        if sys.platform == "win32":
            configure_webview2()
        port = debug_port()
        if port:
            webview.settings["REMOTE_DEBUGGING_PORT"] = port
            log.warning("AUI_DEBUG_PORT is set: the window can be controlled through port %d of this computer", port)
        window = webview.create_window(APP_NAME, server.url + "/?desktop=1", width=1360, height=880, min_size=(960, 620),
                                       text_select=True, zoomable=True)
        window.events.shown += lambda *a: shown.set()
        window.events.closed += lambda *a: None
        state.save_dialog, state.on_activate, state.on_pending = save_dialog, window_activate(window), pending
        state.zoom = window_zoom(window)
        state.on_quit = lambda: window.destroy()
        (data_dir / "webview").mkdir(parents=True, exist_ok=True)
        kwargs = {"private_mode": False, "storage_path": str(data_dir / "webview")}
        icon = icon_path()
        if icon and sys.platform.startswith("linux"):      # Windows and macOS take the icon of the executable
            kwargs["icon"] = icon
        webview.start(**kwargs)
    except Exception as exc:
        log.exception("The native window failed")
        state.save_dialog = state.on_activate = state.on_pending = state.on_quit = state.zoom = None
        if shown.is_set():                            # it was there and broke: do not pop up a browser as well
            return True
        log.warning("Using the browser instead: %s", exc)
        return False
    state.save_dialog = state.on_activate = state.on_pending = state.on_quit = state.zoom = None
    return True


# ---------------------------------------------------------- browser fallback
def open_browser(url: str) -> bool:
    import webbrowser
    try:
        return bool(webbrowser.open(url))
    except Exception:      # pragma: no cover
        return False


def _tk_launcher(url: str, stop: threading.Event, note: str) -> bool:
    """A small window that keeps the application running: "Open in browser" and "Quit". False without Tk."""
    try:
        import tkinter as tk
        root = tk.Tk()
    except Exception as exc:
        log.info("No launcher window (%s)", exc)
        return False
    root.title(APP_NAME)
    root.resizable(False, False)
    try:
        icon = icon_path()
        if icon:
            root._aui_icon = tk.PhotoImage(file=icon)      # keep a reference
            root.iconphoto(True, root._aui_icon)
    except Exception:
        pass
    frame = tk.Frame(root, padx=22, pady=18)
    frame.pack()
    tk.Label(frame, text=f"{APP_NAME} is running in your web browser.", font=("", 12, "bold")).pack(anchor="w")
    tk.Label(frame, text=url, fg="#4F46E5").pack(anchor="w", pady=(4, 0))
    tk.Label(frame, text=note + "\nClosing this window stops Analysis UI.", justify="left", wraplength=400, fg="#555555").pack(anchor="w", pady=(8, 14))
    row = tk.Frame(frame)
    row.pack(anchor="e")
    tk.Button(row, text="Open in browser", width=16, command=lambda: open_browser(url)).pack(side="left", padx=(0, 8))
    tk.Button(row, text="Quit", width=10, command=stop.set).pack(side="left")
    root.protocol("WM_DELETE_WINDOW", stop.set)

    def poll():
        if stop.is_set():
            root.destroy()
        else:
            root.after(250, poll)

    poll()
    root.mainloop()
    stop.set()
    return True


def run_browser(server: Server, state, reason: str, open_it: bool = True, window: bool = True) -> None:
    """Show the app in the default browser and keep running until the launcher window is closed, Ctrl+C is
    pressed or the application is told to quit."""
    os.environ["AUI_DESKTOP"] = "browser"
    stop = threading.Event()
    state.on_quit = stop.set
    state.on_activate = lambda: open_browser(server.url)
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            signal.signal(sig, lambda *a: stop.set())
        except (ValueError, OSError):      # pragma: no cover
            pass
    if open_it:
        open_browser(server.url)
    note = f"A window of its own is not available here ({reason})."
    print(f"{APP_NAME} is running at {server.url}", flush=True)
    console = False
    try:
        console = bool(sys.stdin and sys.stdin.isatty())
    except Exception:
        pass
    if console or not window:
        print("Press Ctrl+C to quit." if console else "Stop this process to quit.", flush=True)
    elif _tk_launcher(server.url, stop, note):
        return
    try:
        while not stop.wait(0.5):
            pass
    except KeyboardInterrupt:
        pass


# --------------------------------------------------------------- smoke test
def check_mcp_stdio(command: list[str], url: str, expected: set[str], timeout: float = 90.0) -> str:
    """Start an MCP server the way Claude Desktop does and talk to it: initialize, tools/list (the names must be
    ``expected``) and one call that reaches the server at ``url``. Anything on stdout that is not the protocol
    is an error. Returns a short description; raises AssertionError."""
    import queue
    import subprocess

    env = {**os.environ, "AUI_URL": url, "PYINSTALLER_RESET_ENVIRONMENT": "1"}
    if not getattr(sys, "frozen", False):
        env["PYTHONPATH"] = os.pathsep.join(filter(None, [str(Path(__file__).resolve().parents[1]), env.get("PYTHONPATH")]))
    proc = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
    lines: queue.Queue = queue.Queue()
    errors: list[bytes] = []

    def pump(stream, keep) -> None:
        for line in iter(stream.readline, b""):
            keep(line)

    for stream, keep in ((proc.stdout, lines.put), (proc.stderr, errors.append)):
        threading.Thread(target=pump, args=(stream, keep), daemon=True).start()
    deadline = time.monotonic() + timeout

    def stderr_tail() -> str:
        return b"".join(errors[-12:]).decode("utf-8", "replace").strip()

    def send(message: dict) -> None:
        proc.stdin.write(json.dumps({"jsonrpc": "2.0", **message}).encode("utf-8") + b"\n")
        proc.stdin.flush()

    def answer(request: int) -> dict:
        while True:
            try:
                line = lines.get(timeout=0.2)
            except queue.Empty:
                if proc.poll() is not None and lines.empty():
                    raise AssertionError(f"the server exited with code {proc.returncode}: {stderr_tail()}") from None
                if time.monotonic() > deadline:
                    raise AssertionError(f"no answer within {int(timeout)} s: {stderr_tail()}") from None
                continue
            try:
                message = json.loads(line.decode("utf-8"))
                assert message.get("jsonrpc") == "2.0"
            except (ValueError, AssertionError, AttributeError):
                raise AssertionError(f"something that is not the protocol on stdout: {line[:200]!r}") from None
            if message.get("id") == request and "method" not in message:
                if "error" in message:
                    raise AssertionError(f"the server answered with an error: {message['error']}")
                return message["result"]

    try:
        send({"id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                                                         "clientInfo": {"name": "analysis-ui-smoke-test", "version": "1"}}})
        server = answer(1).get("serverInfo", {}).get("name")
        assert server == "analysis-ui", f"unexpected server {server!r}"
        send({"method": "notifications/initialized"})
        send({"id": 2, "method": "tools/list", "params": {}})
        names = {t["name"] for t in answer(2)["tools"]}
        assert expected and names == expected, (f"{len(names)} tools instead of {len(expected)}; missing "
                                                f"{sorted(expected - names)}, unexpected {sorted(names - expected)}")
        send({"id": 3, "method": "tools/call", "params": {"name": "app_status", "arguments": {}}})
        text = " ".join(str(c.get("text", "")) for c in answer(3).get("content", []))
        assert f"is running at {url}" in text, f"app_status said: {text[:300]}"
        proc.stdin.close()
        assert proc.wait(timeout=20) == 0, f"the server ended with code {proc.returncode}: {stderr_tail()}"
        return f"{len(names)} tools"
    finally:
        if proc.poll() is None:
            proc.kill()


def smoke_test(base: str, expect_r: bool = False, expect_umap: bool = False, expect_plotly_export: bool = False,
               require_frontend: bool = True, skip: tuple[str, ...] = ()) -> dict:
    """Exercise a running server the way the app does and report what works: ``{"ok": bool, "checks": [...]}``.
    ``skip`` names checks to leave out (the unit test leaves out the slow first UMAP run)."""
    import platform

    checks: list[dict] = []
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def call(path: str, payload: dict | None = None, timeout: float = 240.0):
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        req = urllib.request.Request(base + path, data=data, headers={"Content-Type": "application/json"} if data else {})
        try:
            with opener.open(req, timeout=timeout) as res:
                return res.status, res.read()
        except urllib.error.HTTPError as exc:
            return exc.code, exc.read()

    def js(path: str, payload: dict | None = None, timeout: float = 240.0) -> dict:
        _status, body = call(path, payload, timeout)
        return json.loads(body.decode("utf-8"))

    def message(body: bytes) -> str:
        try:
            return str(json.loads(body.decode("utf-8")).get("message"))
        except Exception:
            return body[:300].decode("utf-8", "replace")

    def check(name: str, fn, required: bool = True):
        if name in skip:
            return None
        t = time.monotonic()
        entry = {"name": name, "status": "ok"}
        try:
            out = fn()
            if isinstance(out, tuple):
                entry["status"], entry["detail"] = out
            elif out is not None:
                entry["detail"] = out
        except Exception as exc:
            entry["status"], entry["detail"] = "failed", f"{type(exc).__name__}: {exc}"
        if entry["status"] not in ("ok", "failed") and required and entry["status"].startswith("skipped"):
            entry["status"], entry["detail"] = "failed", f"required here, but: {entry.get('detail') or entry['status']}"
        entry["seconds"] = round(time.monotonic() - t, 2)
        checks.append(entry)
        return entry

    def need(cond, what):
        if not cond:
            raise AssertionError(what)

    wide = {"columns": [{"name": "Control", "type": "continuous", "values": [1, 2, 3, 4, 5.5, 4.2]},
                        {"name": "Drug A", "type": "continuous", "values": [3, 4, 5, 6.5, 7.1, 5.9]},
                        {"name": "Drug B", "type": "continuous", "values": [5, 6.2, 7, 8.5, 9.1, 7.7]}]}
    cols = ["Control", "Drug A", "Drug B"]
    bar = {"type": "column_bar", "options": {"layout": "wide", "columns": cols, "title": "Smoke test"}}
    catalog: dict = {}

    def c_health():
        return js("/api/health")["version"]

    def c_frontend():
        status, body = call("/")
        need(status == 200 and b"<html" in body.lower() and b"/assets/" in body, "the web app is not in the package")
        return f"{len(body)} bytes"

    def c_catalog():
        catalog.update(js("/api/catalog"))
        need(len(catalog["analyses"]) > 30 and len(catalog["graphs"]) > 20, "analyses or graphs are missing")
        need(len(catalog["themes"]) > 5 and catalog["glossary"], "themes or help are missing")
        return {"analyses": len(catalog["analyses"]), "graphs": len(catalog["graphs"]), "engines": catalog["engines"],
                "desktop": catalog.get("desktop")}

    def c_imports():
        import importlib
        missing = []
        for mod in ("scipy.stats", "statsmodels.api", "sklearn.manifold", "lifelines", "scikit_posthocs", "seaborn",
                    "openpyxl", "pyreadstat", "pyarrow.parquet", "pptx", "docx", "pypdf", "pypdfium2", "PIL.Image"):
            try:
                importlib.import_module(mod)
            except Exception as exc:
                missing.append(f"{mod} ({type(exc).__name__}: {exc})")
        need(not missing, "; ".join(missing))
        import io

        import pandas as pd
        buf = io.BytesIO()
        pd.DataFrame({"a": [1.0, 2.0], "b": ["x", "y"]}).to_parquet(buf, index=False)
        need(pd.read_parquet(io.BytesIO(buf.getvalue())).shape == (2, 2), "Parquet round trip")

    def c_samples():
        samples = js("/api/samples")
        need(len(samples) > 5, "sample data are missing")
        for s in samples:
            need(js(f"/api/samples/{s['id']}")["status"] == "ok", f"sample {s['id']} could not be read")
        return f"{len(samples)} samples"

    def c_icons_help():
        icons = js("/api/icons")
        n = sum(len(c.get("icons", [])) for c in icons.get("categories", [])) if isinstance(icons, dict) else 0
        need(n > 100, "the icon library is missing")
        return f"{n} icons"

    def c_fonts():
        have = {f["id"] for f in js("/api/fonts")["fonts"]}
        missing = [f for f in ("Liberation Sans", "Inter", "IBM Plex Sans", "IBM Plex Serif", "Montserrat") if f not in have]
        need(not missing, "fonts missing: " + ", ".join(missing))
        status, body = call("/api/fonts/file?family=Inter")
        need(status == 200 and len(body) > 10000, "the Inter font file is not served")
        return sorted(have)

    def c_python_analysis():
        res = js("/api/analyses/run", {"analysis": "ttest_unpaired", "options": {"columns": cols[:2]}, "data": wide})
        need(res.get("status") == "ok", res.get("message"))

    def c_mpl():
        res = js("/api/graphs/render", {"graph": dict(bar, engine="matplotlib"), "data": wide})
        need(res.get("status") == "ok" and "<svg" in res["svg"], res.get("message"))
        for fmt, magic in (("png", b"\x89PNG"), ("pdf", b"%PDF"), ("tiff", b"II")):
            status, body = call("/api/graphs/export", {"graph": dict(bar, engine="matplotlib"), "data": wide, "format": fmt, "dpi": 150})
            need(status == 200 and body.startswith(magic), f"{fmt}: {message(body)}")
        themed = dict(bar, options=dict(bar["options"], font_family="Inter"))
        need(js("/api/graphs/render", {"graph": dict(themed, engine="matplotlib"), "data": wide}).get("status") == "ok", "Inter graph")

    def c_figure():
        layout = {"panels": [{"graph": dict(bar, engine="matplotlib"), "data": wide}, {"kind": "blank"}], "cols": 2, "width": 6,
                  "panel_height": 3, "gap": 0.1, "labels": "A",
                  "elements": [{"kind": "icon", "icon": "sym_star", "x": 0.75, "y": 0.2, "w": 0.12},
                               {"kind": "text", "text": "Icon and text", "x": 0.62, "y": 0.6, "font": "Inter", "size": 10}]}
        res = js("/api/layouts/render", {"layout": layout})
        need(res.get("status") == "ok" and 'data-icon="sym_star"' in res["svg"], res.get("message"))
        for fmt, magic in (("png", b"\x89PNG"), ("pdf", b"%PDF")):      # drawn with cairo
            status, body = call("/api/layouts/export", {"layout": layout, "format": fmt, "dpi": 150})
            need(status == 200 and body.startswith(magic), f"{fmt}: {message(body)}")
        return "PNG and PDF with an icon (cairo)"

    def c_office():
        import cairosvg
        need(cairosvg.svg2png(bytestring=b'<svg xmlns="http://www.w3.org/2000/svg" width="8" height="8"><rect width="8" height="8"/></svg>')[:4] == b"\x89PNG", "cairosvg")
        import cairocffi
        return f"cairo {cairocffi.cairo_version_string()}"

    panel = {"sample": None}

    def biomarkers():
        if panel["sample"] is None:
            sheets = js("/api/samples/biomarker_panel")["sheets"]
            panel["sample"] = {"columns": sheets[0]["columns"]}
        data = panel["sample"]
        numeric = [c["name"] for c in data["columns"] if c["type"] == "continuous"][:6]
        return data, numeric

    def c_office_files():
        # the templates these libraries read were once missing from the frozen application (macOS, Linux)
        res = js("/api/analyses/run", {"analysis": "ttest_unpaired", "options": {"columns": cols[:2]}, "data": wide})
        layout = {"panels": [{"graph": dict(bar, engine="matplotlib"), "data": wide}], "cols": 1, "width": 4, "panel_height": 3}
        for path, payload in (
                ("/api/export/graph", {"graph": dict(bar, engine="matplotlib"), "data": wide, "format": "pptx", "dpi": 100}),
                ("/api/export/layout", {"layout": layout, "format": "pptx", "dpi": 100}),
                ("/api/export/results", {"title": "Smoke test", "format": "docx",
                                         "items": [{"name": "t test", "results": res.get("results")}]})):
            status, body = call(path, payload)
            need(status == 200 and body.startswith(b"PK"), f"{path} {payload['format']}: {message(body)}")
        return "PowerPoint (graph, figure) and Word"

    def c_tsne():
        data, numeric = biomarkers()
        res = js("/api/analyses/run", {"analysis": "tsne", "options": {"variables": numeric, "perplexity": 10, "seed": 1}, "data": data})
        need(res.get("status") == "ok", res.get("message"))

    def c_umap():
        data, numeric = biomarkers()
        res = js("/api/analyses/run", {"analysis": "tsne", "options": {"variables": numeric, "method": "umap", "seed": 1}, "data": data})
        if res.get("status") == "ok":
            return "ok", "UMAP embedding computed"
        msg = str(res.get("message"))
        if "umap-learn" in msg and "not installed" in msg:
            return "skipped-not-bundled", msg
        raise AssertionError(msg)

    def c_plotly():
        graph = dict(bar, engine="plotly")
        res = js("/api/graphs/render", {"graph": graph, "data": wide})
        need(res.get("status") == "ok" and res.get("figure", {}).get("data"), res.get("message"))
        status, body = call("/api/graphs/export", {"graph": graph, "data": wide, "format": "png", "dpi": 100})
        if status == 200 and body.startswith(b"\x89PNG"):
            from .graphs.plotly_engine.export import find_browser
            return "ok", f"browser: {find_browser() or 'found by kaleido'}"
        msg = message(body)
        need("browser" in msg.lower(), f"unexpected answer {status}: {msg}")      # the friendly message, not a crash
        return "skipped-no-browser", msg

    def r_ready() -> bool:
        return bool(catalog.get("engines", {}).get("r"))

    def c_r():
        from .core import rbridge
        if not r_ready():
            return "skipped-no-r", catalog.get("engines", {}).get("r_hint") or rbridge.r_info().get("error") or "R was not found"
        info = rbridge.r_info()
        unavailable = [f"{a['id']}: {a.get('unavailable_reason')}" for a in catalog["analyses"] if a.get("engine") == "r" and a.get("available") is False]
        need(not unavailable, "R analyses that cannot run: " + "; ".join(unavailable))
        return {"version": info.get("version"), "found": rbridge.r_source(), "rscript": rbridge.rscript_path(),
                "packages_missing": sorted(p for p, ok in info.get("packages", {}).items() if not ok)}

    def c_r_analysis():
        if not r_ready():
            return "skipped-no-r", ""
        res = js("/api/analyses/run", {"analysis": "anova_oneway", "options": {"columns": cols}, "data": wide})
        need(res.get("status") == "ok", res.get("message"))

    def c_ggplot():
        if not r_ready():
            return "skipped-no-r", ""
        graph = dict(bar, engine="ggplot2", options=dict(bar["options"], font_family="Inter"))
        res = js("/api/graphs/render", {"graph": graph, "data": wide})
        need(res.get("status") == "ok" and "<svg" in res["svg"], res.get("message"))
        for fmt, magic in (("png", b"\x89PNG"), ("pdf", b"%PDF")):
            status, body = call("/api/graphs/export", {"graph": graph, "data": wide, "format": fmt, "dpi": 150})
            need(status == 200 and body.startswith(magic), f"{fmt}: {message(body)}")

    def c_mcp():
        import importlib.util
        frozen = bool(getattr(sys, "frozen", False))
        if not frozen and importlib.util.find_spec("mcp") is None:
            return "skipped-no-mcp", "the mcp package is not installed"
        from . import claude_connect
        from .mcp_server import TOOLS
        if frozen:                                     # the console program that Claude Desktop starts …
            commands = [[str(claude_connect.mcp_executable(sys.executable))]]
            if sys.platform != "win32":                # … and, for the AppImage, the application with --mcp
                commands.append([sys.executable, "--mcp"])
        else:
            commands = [[sys.executable, "-m", "analysis_ui.mcp_server"]]
        return "; ".join(f"{Path(c[0]).name}{' --mcp' if '--mcp' in c else ''}: {check_mcp_stdio(c, base, set(TOOLS))}"
                         for c in commands)

    check("server", c_health)
    check("frontend", c_frontend) if require_frontend else None
    check("catalog", c_catalog)
    check("python packages", c_imports)
    check("sample data", c_samples)
    check("icon library", c_icons_help)
    check("fonts", c_fonts)
    check("python analysis", c_python_analysis)
    check("matplotlib graph and export", c_mpl)
    check("cairo", c_office)
    check("figure with icon to PNG and PDF", c_figure)
    check("PowerPoint and Word export", c_office_files)
    check("t-SNE", c_tsne)
    check("UMAP", c_umap, required=expect_umap)
    check("Plotly graph and static export", c_plotly, required=expect_plotly_export)
    check("R", c_r, required=expect_r)
    check("R analysis", c_r_analysis, required=expect_r)
    check("ggplot2 graph and export", c_ggplot, required=expect_r)
    check("MCP server for Claude (stdio)", c_mcp, required=bool(getattr(sys, "frozen", False)))

    from . import __version__
    return {"ok": all(c["status"] != "failed" for c in checks), "version": __version__, "frozen": bool(getattr(sys, "frozen", False)),
            "python": platform.python_version(), "platform": platform.platform(), "machine": platform.machine(),
            "executable": sys.executable, "expected": {"r": expect_r, "umap": expect_umap, "plotly_export": expect_plotly_export},
            "checks": checks}


def run_smoke_test(args) -> int:
    import tempfile
    tmp = Path(tempfile.mkdtemp(prefix="aui-smoke-"))
    os.environ.setdefault("AUI_DATA_DIR", str(tmp))
    os.environ["AUI_DESKTOP"] = "browser"
    setup_environment(Path(os.environ["AUI_DATA_DIR"]))
    logging.basicConfig(level=logging.INFO, stream=sys.stderr, format="%(levelname)s %(name)s: %(message)s")
    _quiet_libraries()
    report: dict
    try:
        server = Server(bind_socket(args.port or None, base=0, tries=1))
        server.start(timeout=180)
        try:
            report = smoke_test(server.url, expect_r=args.expect_r, expect_umap=args.expect_umap,
                                expect_plotly_export=args.expect_plotly_export or sys.platform == "win32")
        finally:
            server.stop()
    except BaseException as exc:
        import traceback
        report = {"ok": False, "error": f"{type(exc).__name__}: {exc}", "traceback": traceback.format_exc()}
    text = json.dumps(report, indent=1, ensure_ascii=False, default=str)
    if args.report:
        Path(args.report).write_text(text, encoding="utf-8")
    print(text, flush=True)
    import shutil
    shutil.rmtree(tmp, ignore_errors=True)
    return 0 if report.get("ok") else 1


# ------------------------------------------------------------ R packages
def install_r_packages() -> int:
    """Install the R packages the app uses into the user's R library, with the R found on this computer."""
    import subprocess

    from .core import rbridge
    exe, where = rbridge.find_rscript(None)            # the system's R: a bundled one is complete already
    if not exe:
        print("R was not found. Install R from https://cran.r-project.org first, then run this again.")
        return 2
    script = next((p for p in ((bundle_dir() or Path("/nonexistent")) / "install_r_packages.R",
                               Path(__file__).resolve().parents[2] / "scripts" / "install_r_packages.R") if p.is_file()), None)
    if script is None:
        print("The package list (install_r_packages.R) is missing from this installation.")
        return 2
    print(f"Using {exe} ({where}). Installing the R packages Analysis UI uses; this can take several minutes…", flush=True)
    code = subprocess.call([exe, "--vanilla", str(script)], env=rbridge.r_environment())
    print("Done. Restart Analysis UI to use R." if code == 0 else f"R ended with an error (code {code}).")
    return code


# --------------------------------------------------------------------- main
def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(prog="analysis-ui-desktop", description="Analysis UI as a desktop application.")
    ap.add_argument("files", nargs="*", help="project (.aui.json) or data files to open")
    ap.add_argument("--open", dest="open", action="append", default=[], metavar="FILE", help="a project or data file to open")
    ap.add_argument("--browser", action="store_true", help="show the app in the default browser instead of a window of its own")
    ap.add_argument("--no-window", action="store_true", help="only run the server (no window, no browser)")
    ap.add_argument("--port", type=int, default=0, help=f"port to use (default: {PORT_BASE}, or the next free one)")
    ap.add_argument("--smoke-test", action="store_true", help="start, test the main functions without a window, print a JSON report and exit")
    ap.add_argument("--expect-r", action="store_true", help="smoke test: fail when R (with its packages) does not work")
    ap.add_argument("--expect-umap", action="store_true", help="smoke test: fail when UMAP is not included")
    ap.add_argument("--expect-plotly-export", action="store_true", help="smoke test: fail when no browser for the static export of Plotly graphs is found")
    ap.add_argument("--report", metavar="FILE", help="smoke test: also write the report to this file")
    ap.add_argument("--install-r-packages", action="store_true", help="install the R packages the app uses (needs R)")
    ap.add_argument("--mcp", action="store_true", help="run the MCP server for Claude on stdin/stdout instead of the application")
    ap.add_argument("--disconnect-claude", action="store_true", help="remove this installation from Claude Desktop's configuration (used by the uninstaller)")
    ap.add_argument("--verbose", action="store_true")
    ap.add_argument("--version", action="store_true")
    args, unknown = ap.parse_known_args(argv)
    # macOS passes "-psn_…" to applications started from the Finder; other unknown words are files
    args.open = [f for f in [*args.open, *args.files, *(u for u in unknown if not u.startswith("-"))] if f]
    return args


def disconnect_claude() -> int:
    """Take this installation out of Claude Desktop's configuration (an entry of another one stays)."""
    from . import claude_connect
    command = claude_connect.server_command()["command"]
    try:
        done = claude_connect.remove_from_claude(only_command=command)
    except claude_connect.ConfigError as exc:
        print(exc)
        return 1
    print("Removed from: " + ", ".join(done["written"]) if done["written"] else "Claude Desktop had no entry for this installation.")
    return 0


def main(argv: list[str] | None = None) -> int:
    _dispatch_helper_process()
    import multiprocessing
    multiprocessing.freeze_support()
    if "--mcp" in (sys.argv[1:] if argv is None else argv):       # before anything can print to stdout
        restore_library_env()
        from .mcp_server import main as mcp_main
        mcp_main()
        return 0
    _fix_stdio()
    args = parse_args(argv)
    if args.disconnect_claude:
        return disconnect_claude()
    if args.version:
        from . import __version__
        print(__version__)
        return 0
    if args.smoke_test:
        return run_smoke_test(args)
    data_dir = user_data_dir()
    if args.install_r_packages:
        setup_environment(data_dir)
        return install_r_packages()

    # ---- already running? show that one
    try:
        data_dir.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass
    lock = running_instance(data_dir)
    if lock and activate_running(lock, args.open):
        return 0

    log_file = setup_logging(data_dir, args.verbose)
    if args.browser or args.no_window:
        os.environ["AUI_DESKTOP_BROWSER"] = "1"
        os.environ["AUI_DESKTOP"] = "browser"
    setup_environment(data_dir)
    from .desktop_api import state
    try:
        server = Server(bind_socket(args.port or None))
        server.start()
    except Exception as exc:
        log.exception("Start-up failed")
        _fatal(f"Analysis UI could not start.\n\n{type(exc).__name__}: {exc}" + (f"\n\nDetails: {log_file}" if log_file else ""))
        return 1
    log.info("Analysis UI %s at %s (data: %s)", _version(), server.url, data_dir)
    write_lock(data_dir, server.port, state.token)
    for f in args.open:
        err = state.queue_file(f)
        if err:
            log.warning(err)
    try:
        problem = native_window_problem()
        if problem is None and run_native(server, data_dir, state):
            return 0
        log.info("Showing the app in the browser: %s", problem or "the window could not be opened")
        run_browser(server, state, problem or "the window could not be opened", open_it=not args.no_window, window=not args.no_window)
        return 0
    finally:
        remove_lock(data_dir)
        server.stop()


def _version() -> str:
    from . import __version__
    return __version__


def _fatal(text: str) -> None:
    print(text, file=sys.stderr)
    try:
        if sys.platform == "win32":      # pragma: no cover
            import ctypes
            ctypes.windll.user32.MessageBoxW(None, text, APP_NAME, 0x10)
    except Exception:      # pragma: no cover
        pass


if __name__ == "__main__":
    sys.exit(main())
