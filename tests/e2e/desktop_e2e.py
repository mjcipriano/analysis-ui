#!/usr/bin/env python3
"""End-to-end test of the desktop application: drive the app's REAL window the way a person does.

Windows (what CI does): start the installed ``analysis-ui.exe`` with ``AUI_DEBUG_PORT`` set and attach Playwright
to its WebView2 window over the Chrome DevTools protocol::

    python tests/e2e/desktop_e2e.py --app "C:\\...\\analysis-ui.exe" --out e2e-report --expect-r

Linux / macOS (no WebView2): the same scenarios against the launcher in browser mode, shown by a Chrome that is
started here and attached to in the same way::

    python tests/e2e/desktop_e2e.py --out e2e-report                 # from source, with backend/.venv
    python tests/e2e/desktop_e2e.py --app dist/analysis-ui/analysis-ui --out e2e-report      # a frozen build

Needs only ``pip install playwright`` (no ``playwright install``: it attaches to a browser that is there).
Everything the app writes goes into temporary folders (data, saved files, Claude's configuration).

The report (``report.json``, ``report.md``), screenshots, the app's log, the page's console and the exported
files are in ``--out``. The exit code is 0 when no scenario failed.
"""
from __future__ import annotations

import argparse
import contextlib
import json
import os
import platform
import queue
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import urllib.error
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
IS_WINDOWS = sys.platform == "win32"

# The time limits of what a person waits for. Generous for a slow CI machine; "for ever" is what they catch.
RUN_LIMIT = 90          # an analysis or a graph
COMPOSE_LIMIT = 60      # a figure ("Composing…")
EXPORT_LIMIT = 90       # one exported file
START_LIMIT = 240       # the first start of a frozen application
ACTION_LIMIT = 30       # a click, a wait for something to appear
PAGE_LIMIT = 30         # a call into the page that has no time limit of its own (evaluate: none at all)

#: JavaScript: is a picture really there inside this element? A loaded image, or the drawing as page content
#: (which may sit in a shadow root).
DRAWN = """(selector) => { const box = document.querySelector(selector); if (!box) return false
  const img = box.querySelector('img')
  if (img) return img.complete && img.naturalWidth > 0
  const hosts = [box, ...box.querySelectorAll('*')]
  return hosts.some((h) => { const svg = (h.shadowRoot || h).querySelector('svg')
    return !!svg && svg.getBoundingClientRect().width > 50 && svg.querySelectorAll('path, rect, circle, text').length > 3 }) }"""


def log(text: str) -> None:
    line = f"[{time.strftime('%H:%M:%S')}] {text}"
    try:
        print(line, flush=True)
    except UnicodeEncodeError:      # a console that cannot show “…” or “→”
        print(line.encode("ascii", "replace").decode(), flush=True)


class Skip(Exception):
    pass


class Warn(Exception):
    pass


def need(condition, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def http_json(url: str, payload: dict | None = None, timeout: float = 10.0) -> dict:
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"} if data else {})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(req, timeout=timeout) as res:
        return json.loads(res.read().decode("utf-8"))


def kill_tree(proc: subprocess.Popen | None) -> None:
    if proc is None or proc.poll() is not None:
        return
    if IS_WINDOWS:
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True)
    else:
        with contextlib.suppress(OSError):
            os.killpg(proc.pid, 9)
    with contextlib.suppress(subprocess.TimeoutExpired):
        proc.wait(timeout=15)


# ================================================= nothing may wait for ever
class Guard:
    """Playwright waits for ever for a page that has stopped answering (``evaluate`` has no time limit at all).
    Every call into the page runs under :meth:`limit`: past it the application is killed, which ends the call,
    the step fails with what was waited for, and the run goes on with a fresh start of the application."""

    def __init__(self, app):
        self.app = app
        self.hung = ""                 # set when something was cut off: the application must be started again

    def cut_off(self, why: str) -> None:
        self.hung = why
        log(f"HANG: {why}")
        for line in self.app.diagnose():
            log(f"HANG:   {line}")
        desktop_screenshot(self.app.out / "screenshots" / f"hang-{int(time.time())}.png")
        self.app.kill()

    @contextlib.contextmanager
    def limit(self, seconds: float, what: str):
        done = threading.Event()

        def watch() -> None:
            if done.wait(seconds):
                return
            self.cut_off(f"the window stopped answering: no answer to {what} within {seconds:.0f} s")
            if not done.wait(20) and IS_WINDOWS:          # the web view's processes outlived the application
                subprocess.run(["taskkill", "/T", "/F", "/IM", "msedgewebview2.exe"], capture_output=True)

        threading.Thread(target=watch, daemon=True).start()
        try:
            yield
        except BaseException as exc:
            if self.hung:
                raise AssertionError(f"{self.hung} ({type(exc).__name__})") from None
            raise
        finally:
            done.set()


class Bounded:
    """A Playwright page, locator or keyboard whose calls cannot hang the test (see :class:`Guard`)."""

    #: calls that have a time limit of their own in Playwright
    TIMED = {"click", "fill", "wait_for", "wait_for_selector", "reload", "screenshot", "inner_text",
             "get_attribute", "bounding_box", "goto"}

    def __init__(self, target, guard: Guard, name: str):
        self._target, self._guard, self._name = target, guard, name

    def __getattr__(self, attr: str):
        value = getattr(self._target, attr)
        if attr in ("first", "last", "keyboard", "mouse"):
            return Bounded(value, self._guard, f"{self._name}.{attr}")
        if not callable(value) or attr in ("on", "remove_listener", "set_default_timeout"):
            return value
        if attr in ("locator", "nth"):                                   # nothing is sent to the page yet
            return lambda *a, **k: Bounded(value(*a, **k), self._guard, f"{self._name}.{attr}({str(a[0])[:60]!r})")

        def call(*args, **kwargs):
            seconds = (kwargs.get("timeout") or ACTION_LIMIT * 1000) / 1000 + 10 if attr in self.TIMED else PAGE_LIMIT
            what = f"{self._name}.{attr}({' '.join(str(args[0]).split())[:90] if args else ''})"
            with self._guard.limit(seconds, what):
                return value(*args, **kwargs)

        return call

    def wait_for_function(self, expression: str, *, arg=None, timeout: float = ACTION_LIMIT * 1000):
        """A long wait in short pieces: between them the page must answer, so that a page that has stopped is
        told apart from a slow one within half a minute."""
        from playwright.sync_api import TimeoutError as PlaywrightTimeout
        deadline = time.monotonic() + timeout / 1000
        while True:
            piece = max(0.5, min(10.0, deadline - time.monotonic()))
            try:
                with self._guard.limit(piece + 20, f"a wait for {' '.join(expression.split())[:90]}"):
                    return self._target.wait_for_function(expression, arg=arg, timeout=piece * 1000, polling=100)
            except PlaywrightTimeout:
                with self._guard.limit(20, "a plain question to the page during a long wait"):
                    self._target.evaluate("1")
                if time.monotonic() >= deadline:
                    raise


# ====================================================================== report
class Report:
    def __init__(self, out: Path):
        self.out = out
        self.results: list[dict] = []
        self.info: dict = {"platform": platform.platform(), "python": platform.python_version()}
        (out / "screenshots").mkdir(parents=True, exist_ok=True)

    def add(self, name: str, status: str, seconds: float, detail: str = "", screenshot: str = "") -> None:
        self.results.append({"name": name, "status": status, "seconds": round(seconds, 1), "detail": detail,
                             "screenshot": screenshot})
        log(f"{status.upper():7s} {name} ({seconds:.1f} s){': ' + detail if detail else ''}")
        self.write()

    @property
    def failed(self) -> list[dict]:
        return [r for r in self.results if r["status"] == "failed"]

    def markdown(self) -> str:
        head = f"## Desktop window test: {'FAILED' if self.failed else 'passed'}"
        counts = ", ".join(f"{sum(r['status'] == s for r in self.results)} {s}" for s in ("ok", "failed", "warn", "skipped"))
        lines = [head, "", counts, "", " · ".join(f"{k}: {v}" for k, v in self.info.items()), "",
                 "| result | scenario | s | detail |", "|---|---|---|---|"]
        for r in self.results:
            detail = r["detail"].replace("|", "\\|").replace("\n", " ")[:600]
            lines.append(f"| {r['status']} | {r['name']} | {r['seconds']} | {detail} |")
        return "\n".join(lines) + "\n"

    def write(self) -> None:
        (self.out / "report.json").write_text(
            json.dumps({"ok": not self.failed, "info": self.info, "results": self.results}, indent=1, ensure_ascii=False),
            encoding="utf-8")
        (self.out / "report.md").write_text(self.markdown(), encoding="utf-8")


# ================================================================= the program
class App:
    """The application under test and the window (or the browser standing in for it) that shows it."""

    def __init__(self, args, work: Path, out: Path):
        self.args, self.work, self.out = args, work, out
        self.mode = args.mode
        self.data = work / "data"
        self.saves = work / "saved"
        self.appdata = work / "appdata"
        for d in (self.data, self.saves, self.appdata / "Roaming", self.appdata / "Local", self.appdata / "config"):
            d.mkdir(parents=True, exist_ok=True)
        self.proc: subprocess.Popen | None = None
        self.chrome: subprocess.Popen | None = None
        self.browser = None
        self.page = None
        self.guard = Guard(self)
        self.url = ""
        self.port = None if self.mode == "window" else free_port()
        self.debug_port = free_port()             # the same for every start: the web view keeps its arguments
        self.console: list[str] = []
        self.page_errors: list[str] = []
        self.playwright = None

    # ------------------------------------------------------------ the process
    def command(self, *extra: str) -> list[str]:
        cmd = [self.args.app] if self.args.app else [self.args.python, "-m", "analysis_ui.desktop"]
        if self.mode != "window":
            cmd += ["--no-window"]
        if self.port:
            cmd += ["--port", str(self.port)]
        return cmd + list(extra)

    def env(self) -> dict:
        # as on a user's computer: no settings of this shell or of CI (PYTHONUTF8 would hide encoding bugs)
        env = {k: v for k, v in os.environ.items() if not k.startswith(("AUI_", "PYTHON"))}
        env.update(AUI_DATA_DIR=str(self.data), AUI_DESKTOP_SAVE_DIR=str(self.saves), BROWSER="true" if not IS_WINDOWS else "",
                   APPDATA=str(self.appdata / "Roaming"), XDG_CONFIG_HOME=str(self.appdata / "config"))
        if IS_WINDOWS:
            env["LOCALAPPDATA"] = str(self.appdata / "Local")          # Claude's Store-app folders are looked for here
            env.pop("BROWSER", None)
        if self.mode == "window":
            env["AUI_DEBUG_PORT"] = str(self.debug_port)
        if not self.args.app:
            env["PYTHONPATH"] = self.args.backend
        if self.args.no_system_r:
            env["AUI_NO_SYSTEM_R"] = "1"
        return env

    def app_log(self) -> str:
        try:
            return (self.data / "logs" / "analysis-ui.log").read_text(encoding="utf-8", errors="replace")
        except OSError:
            return ""

    def lock(self) -> dict:
        return json.loads((self.data / "instance.json").read_text(encoding="utf-8"))

    def start(self) -> None:
        cmd = self.command()
        log(f"starting: {' '.join(cmd)}")
        with contextlib.suppress(OSError):
            (self.data / "instance.json").unlink()
        stdout = open(self.out / "app-output.log", "ab")      # noqa: SIM115  (the child keeps it)
        kwargs = {} if IS_WINDOWS else {"start_new_session": True}
        self.proc = subprocess.Popen(cmd, env=self.env(), stdout=stdout, stderr=stdout, stdin=subprocess.DEVNULL, **kwargs)
        began = time.monotonic()
        while True:
            need(self.proc.poll() is None, f"the application ended with code {self.proc.returncode}: {self.app_log()[-1500:]}")
            need(time.monotonic() - began < START_LIMIT, f"no answer after {START_LIMIT} s: {self.app_log()[-1500:]}")
            try:
                port = self.lock()["port"]
                if http_json(f"http://127.0.0.1:{port}/api/desktop/ping", timeout=3).get("app") == "analysis-ui":
                    break
            except (OSError, ValueError, KeyError, urllib.error.URLError):
                pass
            time.sleep(0.5)
        self.url = f"http://127.0.0.1:{self.lock()['port']}"
        log(f"the server answers at {self.url} after {time.monotonic() - began:.1f} s")
        self.attach()

    def attach(self) -> None:
        from playwright.sync_api import sync_playwright
        if self.playwright is None:
            self.playwright = sync_playwright().start()
        if self.mode != "window":
            self._start_chrome()
        endpoint = f"http://127.0.0.1:{self.debug_port}"
        deadline = time.monotonic() + 120
        while True:
            try:
                self.browser = self.playwright.chromium.connect_over_cdp(endpoint, timeout=10_000)
                pages = [p for c in self.browser.contexts for p in c.pages if "desktop=1" in p.url]
                if pages:
                    self.page = pages[0]
                    break
                seen = [p.url for c in self.browser.contexts for p in c.pages]
                self.browser.close()
                problem = f"no page of the app yet (pages: {seen})"
            except Exception as exc:
                problem = f"{type(exc).__name__}: {str(exc)[:300]}"
            fell_back = re.search(r"Showing the app in the browser: .*", self.app_log())
            if self.mode == "window" and fell_back:
                raise AssertionError("the application did not make a window of its own. " + fell_back.group(0))
            need(self.proc.poll() is None, f"the application ended with code {self.proc.returncode}")
            need(time.monotonic() < deadline, f"cannot attach to the window at {endpoint}: {problem}\n{self.app_log()[-1500:]}")
            time.sleep(1)
        self.page = Bounded(self.page, self.guard, "page")
        self.page.set_default_timeout(ACTION_LIMIT * 1000)
        self.page.on("console", lambda m: self.console.append(f"{m.type}: {m.text}"))
        self.page.on("pageerror", lambda e: self.page_errors.append(str(e)))
        # error toasts disappear after a few seconds: keep what they said
        watch = """(() => { if (window.__errToasts) return; window.__errToasts = [];
          new MutationObserver(() => document.querySelectorAll('.toast.error:not([data-seen])').forEach((t) => {
            t.dataset.seen = '1'; window.__errToasts.push(t.textContent) })).observe(document, { childList: true, subtree: true }) })()"""
        self.page.add_init_script(watch)
        self.page.evaluate(watch)
        self.ready()

    def _start_chrome(self) -> None:
        chrome = self.args.chrome or next((p for p in (shutil.which(n) for n in
                                           ("google-chrome", "chromium", "chromium-browser", "microsoft-edge")) if p), None)
        need(chrome, "no Chrome found for the browser mode (--chrome)")
        cmd = [chrome, "--headless=new", f"--remote-debugging-port={self.debug_port}", f"--user-data-dir={self.data / 'browser'}",
               f"--window-size={self.args.window_size}", "--no-first-run", "--no-default-browser-check", "--no-proxy-server"]
        if hasattr(os, "geteuid") and os.geteuid() == 0:
            cmd.append("--no-sandbox")
        self.chrome = subprocess.Popen(cmd + [self.url + "/?desktop=1"], stdout=subprocess.DEVNULL,
                                       stderr=subprocess.DEVNULL, start_new_session=not IS_WINDOWS)

    def ready(self) -> None:
        self.page.wait_for_function("() => window.__aui && window.__aui.getState().catalog && document.querySelector('.topbar')",
                                    timeout=120_000)

    def quit(self) -> str:
        """Close the application the way "quit" does; it must end by itself."""
        lock = self.lock()
        http_json(f"{self.url}/api/desktop/quit", {"token": lock["token"]})
        began = time.monotonic()
        try:
            self.proc.wait(timeout=45)
        except subprocess.TimeoutExpired:
            kill_tree(self.proc)
            raise AssertionError("the application did not end within 45 s after it was told to quit") from None
        finally:
            self.close_browser()
        if self.mode == "window":
            time.sleep(3)                                   # the web view's own processes end after the application
        return f"ended {time.monotonic() - began:.1f} s after quit, code {self.proc.returncode}"

    # ------------------------------------------------- is it still answering?
    def answers(self, seconds: float) -> bool:
        """Does the page answer within ``seconds``? (Nothing is killed when it does not.)"""
        if self.page is None:
            return False
        try:
            with self.guard.limit(seconds + 30, "a plain question to the page"):
                self.page._target.wait_for_function("() => true", timeout=seconds * 1000, polling=100)
            return True
        except Exception:
            return False

    def window_thread_answers(self, seconds: float = 8) -> bool:
        """Does the thread that owns the window still work? (Reading the zoom goes through it.)"""
        try:
            return http_json(f"{self.url}/api/desktop/zoom", {"action": "get"}, timeout=seconds).get("status") == "ok"
        except (OSError, ValueError, urllib.error.URLError):
            return False

    def diagnose(self) -> list[str]:
        """What can be told about the application from outside the page."""
        out = []
        if self.proc is not None:
            out.append(f"application process: {'running' if self.proc.poll() is None else f'ended with code {self.proc.returncode}'}")
        try:
            http_json(f"{self.url}/api/desktop/ping", timeout=5)
            out.append("server: answers")
        except Exception as exc:
            out.append(f"server: does not answer ({type(exc).__name__})")
        if self.mode == "window":
            out.append(f"thread of the window: {'answers' if self.window_thread_answers(5) else 'does not answer'}")
            if IS_WINDOWS:
                with contextlib.suppress(Exception):
                    out.append(f"window: {WindowsInput(self.lock()['pid']).state()}")
        return out

    def kill(self) -> None:
        kill_tree(self.proc)
        kill_tree(self.chrome)

    def close_browser(self) -> None:
        if self.browser is not None:
            if self.mode != "window" and not self.guard.hung:
                with contextlib.suppress(Exception), self.guard.limit(20, "closing the browser"):
                    self.browser.new_browser_cdp_session().send("Browser.close")
            with contextlib.suppress(Exception):
                self.browser.close()
        self.browser = self.page = None
        if self.chrome is not None:
            with contextlib.suppress(subprocess.TimeoutExpired):
                self.chrome.wait(timeout=15)
            kill_tree(self.chrome)
            self.chrome = None

    def stop(self) -> None:
        with contextlib.suppress(Exception):
            self.close_browser()
        kill_tree(self.proc)
        if self.playwright is not None:
            with contextlib.suppress(Exception):
                self.playwright.stop()


# ====================================================== real input on Windows
class WindowsInput:
    """Real keyboard and mouse input (SendInput), which goes through the web view's own handling of keys and the
    wheel — what the DevTools protocol bypasses."""

    VK = {"ctrl": 0x11, "shift": 0x10, "alt": 0x12, "esc": 0x1B, "f10": 0x79, "0": 0x30, "plus": 0xBB, "minus": 0xBD,
          "f24": 0x87}

    def __init__(self, pid: int):
        import ctypes
        from ctypes import wintypes
        self.ctypes, self.wintypes = ctypes, wintypes
        self.user32 = ctypes.WinDLL("user32", use_last_error=True)
        with contextlib.suppress(Exception):
            self.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))      # per monitor: physical pixels
        ulong_ptr = ctypes.c_size_t

        class MOUSEINPUT(ctypes.Structure):
            _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
                        ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ulong_ptr)]

        class KEYBDINPUT(ctypes.Structure):
            _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                        ("time", wintypes.DWORD), ("dwExtraInfo", ulong_ptr)]

        class _U(ctypes.Union):
            _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT)]

        class INPUT(ctypes.Structure):
            _fields_ = [("type", wintypes.DWORD), ("u", _U)]

        self.MOUSEINPUT, self.KEYBDINPUT, self.INPUT = MOUSEINPUT, KEYBDINPUT, INPUT
        self.hwnd = self._find_window(pid)

    def _find_window(self, pid: int):
        ctypes, wintypes, user32 = self.ctypes, self.wintypes, self.user32
        found: list[tuple[bool, int]] = []          # (not the application's process, window)

        @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        def each(hwnd, _):
            owner = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
            title = ctypes.create_unicode_buffer(256)
            user32.GetWindowTextW(hwnd, title, 256)
            if title.value == "Analysis UI" and user32.IsWindowVisible(hwnd):
                found.append((owner.value != pid, hwnd))
            return True

        user32.EnumWindows(each, 0)
        need(found, "there is no visible window titled “Analysis UI”")
        return min(found)[1]

    def _send(self, *items) -> None:
        arr = (self.INPUT * len(items))(*items)
        sent = self.user32.SendInput(len(items), arr, self.ctypes.sizeof(self.INPUT))
        if sent != len(items):
            raise Warn(f"SendInput delivered {sent} of {len(items)} events (error {self.ctypes.get_last_error()}): "
                       "this session accepts no real input")
        time.sleep(0.15)

    def _key(self, name: str, up: bool = False):
        item = self.INPUT(type=1)
        item.u.ki = self.KEYBDINPUT(wVk=self.VK[name], wScan=0, dwFlags=2 if up else 0, time=0, dwExtraInfo=0)
        return item

    def _wheel(self, delta: int):
        item = self.INPUT(type=0)
        item.u.mi = self.MOUSEINPUT(dx=0, dy=0, mouseData=delta & 0xFFFFFFFF, dwFlags=0x0800, time=0, dwExtraInfo=0)
        return item

    def activate(self) -> None:
        """Bring the window to the front the way a person does, with a click on its title bar. No key is pressed:
        a tap of Alt (the usual trick to be allowed to do this) is exactly what may stop the application."""
        ctypes, wintypes, user32 = self.ctypes, self.wintypes, self.user32
        user32.GetForegroundWindow.restype = wintypes.HWND
        flags = 0x0001 | 0x0002 | 0x4000                    # keep size and place; do not wait for the window
        if user32.IsIconic(self.hwnd):
            user32.ShowWindowAsync(self.hwnd, 9)
        user32.SetWindowPos(self.hwnd, ctypes.c_void_p(-1), 0, 0, 0, 0, flags)          # above everything …
        rect = wintypes.RECT()
        user32.GetWindowRect(self.hwnd, ctypes.byref(rect))
        client = wintypes.POINT(0, 0)
        user32.ClientToScreen(self.hwnd, ctypes.byref(client))
        self.click_screen((rect.left + rect.right) // 2, (rect.top + client.y) // 2)    # the title bar
        user32.SetWindowPos(self.hwnd, ctypes.c_void_p(-2), 0, 0, 0, 0, flags)          # … and back to normal
        time.sleep(0.7)                                     # so that the next click is not a double click
        if user32.GetForegroundWindow() != self.hwnd:
            # allowed to change the foreground window when this thread shares the input of the one in front
            mine = ctypes.windll.kernel32.GetCurrentThreadId()
            other = user32.GetWindowThreadProcessId(user32.GetForegroundWindow(), None)
            user32.AttachThreadInput(mine, other, True)
            try:
                user32.SetForegroundWindow(self.hwnd)
                user32.BringWindowToTop(self.hwnd)
            finally:
                user32.AttachThreadInput(mine, other, False)
            time.sleep(0.5)
        if user32.GetForegroundWindow() != self.hwnd:
            log("the application's window could not be brought to the front")

    def state(self) -> str:
        """What Windows says about the window: is it in its menu, has its thread stopped taking messages?"""
        ctypes, wintypes, user32 = self.ctypes, self.wintypes, self.user32

        class GUITHREADINFO(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.DWORD), ("flags", wintypes.DWORD), ("hwndActive", wintypes.HWND),
                        ("hwndFocus", wintypes.HWND), ("hwndCapture", wintypes.HWND), ("hwndMenuOwner", wintypes.HWND),
                        ("hwndMoveSize", wintypes.HWND), ("hwndCaret", wintypes.HWND), ("rcCaret", wintypes.RECT)]

        info = GUITHREADINFO()
        info.cbSize = ctypes.sizeof(info)
        thread = user32.GetWindowThreadProcessId(self.hwnd, None)
        if not user32.GetGUIThreadInfo(thread, ctypes.byref(info)):
            return "state unknown"
        menu = "IN MENU MODE" if info.flags & (0x04 | 0x08 | 0x10) else "not in a menu"
        stuck = "NOT RESPONDING" if user32.IsHungAppWindow(self.hwnd) else "responding"
        return f"{menu}, {stuck} (flags {info.flags:#x})"

    def click_screen(self, x: int, y: int) -> None:
        self.user32.SetCursorPos(int(x), int(y))
        for flag in (0x0002, 0x0004):                                 # left button down, up
            item = self.INPUT(type=0)
            item.u.mi = self.MOUSEINPUT(dx=0, dy=0, mouseData=0, dwFlags=flag, time=0, dwExtraInfo=0)
            self._send(item)

    def click_css(self, x: float, y: float, dpr: float) -> None:
        """A real click at CSS pixel (x, y) of the page."""
        point = self.wintypes.POINT(0, 0)
        self.user32.ClientToScreen(self.hwnd, self.ctypes.byref(point))
        self.click_screen(point.x + x * dpr, point.y + y * dpr)

    def chord(self, *names: str) -> None:
        for n in names:
            self._send(self._key(n))
        for n in reversed(names):
            self._send(self._key(n, up=True))

    def ctrl_wheel(self, notches: int) -> None:
        self._send(self._key("ctrl"))
        for _ in range(abs(notches)):
            self._send(self._wheel(120 if notches > 0 else -120))
        self._send(self._key("ctrl", up=True))


def desktop_screenshot(path: Path) -> None:
    """The whole screen (Windows): shows the window frame and any dialog that is not part of the page."""
    if not IS_WINDOWS:
        return
    script = ("Add-Type -AssemblyName System.Windows.Forms,System.Drawing;"
              "$b=[System.Windows.Forms.SystemInformation]::VirtualScreen;"
              "$bmp=New-Object System.Drawing.Bitmap $b.Width,$b.Height;"
              "[System.Drawing.Graphics]::FromImage($bmp).CopyFromScreen($b.Location,[System.Drawing.Point]::Empty,$b.Size);"
              f"$bmp.Save('{path}')")
    with contextlib.suppress(Exception):
        subprocess.run(["powershell", "-NoProfile", "-Command", script], capture_output=True, timeout=30)


# ================================================================== scenarios
class Suite:
    def __init__(self, app: App, report: Report, args):
        self.app, self.report, self.args = app, report, args
        self.count = 0

    @property
    def page(self):
        need(self.app.page is not None, "there is no window (an earlier step failed)")
        return self.app.page

    def scenario(self, name: str, fn) -> bool:
        if self.args.only and not any(o in name for o in self.args.only.split(",")) and not name.startswith("start"):
            return True
        self.count += 1
        log(f"--- {name}")
        began = time.monotonic()
        status, detail, shot = "ok", "", ""
        errors_before = len(self.app.page_errors)
        with contextlib.suppress(Exception):                          # messages of an earlier step
            if self.app.page is not None:
                self.app.page.evaluate("() => (window.__errToasts || []).splice(0)")
        try:
            out = fn()
            detail = str(out or "")
            toasts = self.page.evaluate("() => (window.__errToasts || []).splice(0)") if self.app.page else []
            need(not toasts, f"error message(s) shown in the app: {toasts}")
            need(len(self.app.page_errors) == errors_before, f"JavaScript error: {self.app.page_errors[errors_before:]}")
        except Skip as exc:
            status, detail = "skipped", str(exc)
        except Warn as exc:
            status, detail = "warn", str(exc)
        except BaseException as exc:
            status, detail = "failed", f"{type(exc).__name__}: {str(exc)[:1500]}"
            log(traceback.format_exc())
        slug = f"{self.count:02d}-{re.sub(r'[^a-z0-9]+', '-', name.lower()).strip('-')}"
        if status == "failed" and self.app.page is not None and not self.app.guard.hung and not self.app.answers(15):
            self.app.guard.cut_off("the window stopped answering during this step")
        if self.app.guard.hung and self.app.guard.hung not in detail:
            status, detail = "failed", f"{self.app.guard.hung}. {detail}"
        if self.app.page is not None and not self.app.guard.hung:
            try:
                self.app.page.screenshot(path=str(self.report.out / "screenshots" / f"{slug}.png"), timeout=20_000)
                shot = f"screenshots/{slug}.png"
            except Exception as exc:
                detail += f" [no screenshot: {type(exc).__name__}]"
        if status == "failed":
            desktop_screenshot(self.report.out / "screenshots" / f"{slug}-screen.png")
            (self.report.out / f"{slug}-app.log").write_text(self.app.app_log()[-20000:], encoding="utf-8")
            # artifacts may be out of reach of whoever reads this: the end of the app's log goes to the job log too
            log(f"the last lines of the app's log:\n" + "\n".join(self.app.app_log().splitlines()[-40:]))
            log(f"the last messages of the page's console: {self.app.console[-15:]}")
            if not self.app.guard.hung:
                self._recover()
        self.report.add(name, status, time.monotonic() - began, detail, shot)
        return status != "failed"

    # ---------------------------------------------------- real keys and clicks
    def _real_window(self) -> tuple["WindowsInput", tuple[float, float, float]]:
        """The window in front with the focus in the page, and an empty spot of the page to click (CSS x, y, dpr)."""
        keys = WindowsInput(self.app.lock()["pid"])
        box = self.page.locator(".sidebar").bounding_box()
        spot = (box["x"] + box["width"] / 2, box["y"] + box["height"] - 12, self.page.evaluate("devicePixelRatio"))
        self.page.evaluate("""() => { window.__keys = []
          if (window.__watching) return
          window.__watching = true
          window.addEventListener('keydown', (e) => window.__keys.push((e.ctrlKey ? 'Ctrl+' : '') + e.key), true) }""")
        keys.activate()
        need(self.app.answers(10), f"the page stopped answering when the window was brought to the front ({keys.state()})")
        keys.click_css(*spot)                                          # empty space: gives the page the focus
        return keys, spot

    def _key_arrives(self, keys: "WindowsInput") -> bool:
        self.page.evaluate("() => { window.__keys = [] }")
        keys.chord("f24")
        time.sleep(0.5)
        return "F24" in self.page.evaluate("window.__keys")

    def alt_key(self):
        """Does a tap of Alt (or F10) stop the application? Windows then wants to open the window's menu, in a
        loop of its own, and the web view may be waiting inside it."""
        if not (IS_WINDOWS and self.app.mode == "window"):
            raise Skip("needs the Windows window")
        self.home()
        keys, spot = self._real_window()
        if not self._key_arrives(keys):
            raise Warn("real keyboard input does not reach the window on this machine: tap Alt by hand")
        guarded = "Alt and F10 do not open the window's menu" in self.app.app_log()
        log(f"the Alt key: this build {'keeps' if guarded else 'does NOT keep'} the window's menu closed")
        notes, frozen, eaten = [], [], []
        for key in ("alt", "f10"):
            name = key.capitalize()
            keys.chord(key)                                            # a tap: down and up
            time.sleep(1)
            window = keys.state()
            page = self.app.answers(8)
            thread = self.app.window_thread_answers()
            log(f"after a tap of {name}: window {window}; page {'answers' if page else 'DOES NOT ANSWER'}; "
                f"thread of the window {'answers' if thread else 'DOES NOT ANSWER'}")
            if page and self._key_arrives(keys):
                notes.append(f"{name}: nothing happens, the next key arrives ({window})")
                continue
            # what helps? a click (what a person tries), then Esc, then the same key again
            ended = ""
            for label, act in (("a click in the page", lambda: keys.click_css(*spot)), ("Esc", lambda: keys.chord("esc")),
                               (f"{name} again", lambda k=key: keys.chord(k))):
                act()
                time.sleep(1)
                ok = self.app.answers(8) and self._key_arrives(keys)
                log(f"  after {label}: {'the app works again' if ok else 'still not'}; window {keys.state()}")
                if ok:
                    ended = label
                    break
            how = f"ended by {ended}" if ended else "and nothing ended it"
            if not page:
                frozen.append(f"{name} FREEZES THE APP ({window}; {how})")
            elif not ended:
                frozen.append(f"{name}: the page answers but no key arrives any more ({window}; {how})")
            else:
                eaten.append(f"{name}: the page keeps answering, but the next key does not reach it ({window}; {how})")
        summary = "; ".join(frozen + eaten + notes) + ("" if guarded else " [build without the menu-key guard]")
        need(not frozen, summary)
        if eaten:
            raise Warn(summary)
        return summary

    def _recover(self) -> None:
        """Close whatever dialog a failed step left open, so that the next one starts from the app."""
        if self.app.page is None:
            return
        with contextlib.suppress(Exception):
            for _ in range(3):
                self.app.page.keyboard.press("Escape")
            self.app.page.evaluate("() => { const s = window.__aui.getState(); s.setUi({ claudeConnect: false, newTable: null, "
                                   "tableType: null, palette: false, help: null }); s.select({ kind: 'welcome' }) }")

    # ---------------------------------------------------------------- helpers
    def state(self) -> dict:
        return self.page.evaluate("""() => { const s = window.__aui.getState(); return {
          name: s.name,
          sheets: s.sheets.map((x) => ({ id: x.id, name: x.name, kind: x.kind || '', columns: x.columns.length, rows: x.nrows })),
          items: s.items.map((i) => ({ id: i.id, kind: i.kind, name: i.name, engine: i.engine || '', status: i.status, message: i.message || '' })),
          layouts: s.layouts.map((l) => ({ id: l.id, name: l.name, status: l.status || '', message: l.message || '', panels: l.graphIds.length, elements: (l.elements || []).length })) } }""")

    def new_project(self) -> None:
        self.page.evaluate("() => window.__aui.getState().newProject()")

    def home(self) -> None:
        self.page.click(".brand")
        self.page.wait_for_selector(".welcome")

    def load_sample(self, sample_id: str) -> str:
        sheet = self.page.evaluate("""async (id) => {
          const res = await (await fetch('/api/samples/' + id, { signal: AbortSignal.timeout(60000) })).json()
          if (res.status !== 'ok') throw new Error(res.message)
          window.__aui.getState().addWireSheets(res.sheets)
          return window.__aui.getState().sheets.slice(-1)[0].id }""", sample_id)
        return sheet

    def wait_item(self, item_id: str, engine: str | None = None, limit: int = RUN_LIMIT) -> None:
        """Wait until an analysis or graph that is on screen has its result (for ``engine``)."""
        self.page.wait_for_function("""([id, engine]) => { const i = window.__aui.getState().items.find((x) => x.id === id)
          if (!i) return false
          if (i.status === 'error' || i.status === 'incomplete') return true
          if (i.status !== 'ok' || !i.ranKey) return false
          return !engine || (JSON.parse(i.ranKey)[1] === engine && (engine === 'plotly' ? !!i.figure : !!i.svg)) }""",
                                    arg=[item_id, engine], timeout=limit * 1000)
        item = next(i for i in self.state()["items"] if i["id"] == item_id)
        need(item["status"] == "ok", f"{item['name']}: {item['status']}: {item['message']}")

    def wait_figure(self, layout_id: str, limit: int = COMPOSE_LIMIT) -> float:
        """Wait for a figure to be composed; "Composing…" for longer than ``limit`` seconds fails."""
        began = time.monotonic()
        try:
            self.page.wait_for_function("""(id) => { const l = window.__aui.getState().layouts.find((x) => x.id === id)
              if (l && l.status === 'error') return true
              return !!l && l.status === 'ok' && !!l.svg && !document.body.innerText.includes('Composing…') }""",
                                        arg=layout_id, timeout=limit * 1000)
            self.page.wait_for_function(DRAWN, arg="[data-testid=figure-paper]", timeout=20_000)
        except Exception as exc:
            raise AssertionError(f"the figure still shows “Composing…” after {limit} s ({type(exc).__name__})") from None
        layout = next(x for x in self.state()["layouts"] if x["id"] == layout_id)
        need(layout["status"] == "ok", f"the figure could not be composed: {layout['message']}")
        return time.monotonic() - began

    def new_file(self, suffix: str, before: set[str], limit: int = EXPORT_LIMIT) -> Path:
        deadline = time.monotonic() + limit
        while time.monotonic() < deadline:
            new = [p for p in self.app.saves.iterdir() if p.name not in before and p.name.lower().endswith(suffix)]
            if new:
                size = -1
                while new[0].stat().st_size != size:
                    size = new[0].stat().st_size
                    time.sleep(0.3)
                return new[0]
            toasts = self.page.evaluate("() => window.__errToasts || []")
            need(not toasts, f"the export failed: {toasts}")
            time.sleep(0.3)
        raise AssertionError(f"no {suffix} file was saved within {limit} s")

    MAGIC = {"png": (b"\x89PNG",), "pdf": (b"%PDF",), "svg": (b"<?xml", b"<svg"), "pptx": (b"PK",), "zip": (b"PK",)}

    def export_dialog(self, button_label: str) -> str:
        """In the open export dialog: choose a format, press Export, and check the file the app saved."""
        ext = {"PowerPoint": "pptx"}.get(button_label, button_label.lower())
        before = {p.name for p in self.app.saves.iterdir()}
        self.page.click(f".modal .export-format:has(b:text-is('{button_label}'))")
        began = time.monotonic()
        self.page.click(".modal-foot .btn.primary")
        path = self.new_file("." + ext, before)
        data = path.read_bytes()
        need(data[:200].lstrip().startswith(self.MAGIC[ext]) and len(data) > 500,
             f"{path.name} is not a {ext} file ({len(data)} bytes, starts {data[:20]!r})")
        self.page.wait_for_selector(".modal", state="detached")
        return f"{ext} {len(data) // 1024} kB in {time.monotonic() - began:.1f} s"

    def open_menu(self, item: str) -> None:
        self.page.click(".topbar-actions button:has-text('File')")
        self.page.click(f".menu [role=menuitem]:has-text('{item}')")

    def engines(self) -> dict:
        return self.page.evaluate("() => window.__aui.getState().catalog.engines")

    # --------------------------------------------------------------- the steps
    def start(self):
        self.app.start()
        info = self.page.evaluate("""() => { const c = window.__aui.getState().catalog; return { version: c.version, desktop: c.desktop,
            engines: c.engines, agent: navigator.userAgent, url: location.href, size: [innerWidth, innerHeight, devicePixelRatio] } }""")
        self.report.info.update(mode=self.app.mode, version=info["version"], browser=info["agent"].split(") ")[-1],
                                r=info["engines"].get("r_version") or "none", window=info["size"])
        need(info["desktop"], "the web app does not know that it runs in the desktop application")
        need(info["desktop"]["save_dialog"], f"saving through the application is off: {info['desktop']}")
        if self.app.mode == "window":
            need(info["desktop"]["native"], f"not the app's own window: {info['desktop']}")
            need(info["desktop"].get("zoom"), "the window has no zoom control")
            need("Edg/" in info["agent"] or not IS_WINDOWS, f"not WebView2: {info['agent']}")
        if self.args.expect_r:
            need(info["engines"]["r"], f"R is expected but not available: {info['engines']}")
        deadline = time.monotonic() + 30
        while not http_json(f"{self.app.url}/api/agent/status")["connected"]:
            need(time.monotonic() < deadline, "the window never connected to the app (it could not render interactive graphs for exports)")
            time.sleep(0.5)
        desktop_screenshot(self.report.out / "screenshots" / "00-screen-at-start.png")
        return f"version {info['version']}, R {info['engines'].get('r_version') or 'none'}, {info['size']}"

    def samples(self):
        samples = http_json(f"{self.app.url}/api/samples")
        self.new_project()
        for s in samples:
            self.home()
            self.page.click(".welcome h2 button.link:has-text('show all')")
            before = len(self.state()["sheets"])
            self.page.click(f"button.sample:has(b:text-is({json.dumps(s['name'], ensure_ascii=False)}))")
            self.page.wait_for_function("(n) => window.__aui.getState().sheets.length > n", arg=before, timeout=60_000)
        state = self.state()
        kinds = sorted({x["kind"] for x in state["sheets"]} - {""})
        need({"column", "grouped", "xy", "contingency", "survival", "parts", "nested"} <= set(kinds),
             f"table types of the examples: {kinds}")
        return f"{len(samples)} example datasets loaded by clicking; table types: {', '.join(kinds)}"

    def table_types(self):
        self.new_project()
        kinds = ["column", "grouped", "xy", "contingency", "survival", "parts", "variables", "nested"]
        for kind in kinds:
            self.page.click(".sidebar button[title='New data table']")
            self.page.click(".menu [role=menuitem]:has-text('New data table')")
            self.page.click(f".kind-card[data-kind={kind}]")
            self.page.click(".kind-actions button:has-text('Create table')")
            self.page.wait_for_selector(".modal", state="detached")
            sheet = self.state()["sheets"][-1]
            need(sheet["kind"] == kind and sheet["columns"] >= 1, f"asked for a {kind} table, got {sheet}")
            self.page.wait_for_selector(".main canvas")               # the grid is drawn
        self.page.click(".sidebar button[title='New data table']")
        self.page.click(".menu [role=menuitem]:has-text('Which table do I need')")
        for _ in range(8):                                             # always the first answer
            if self.page.locator(".table-recommendation").count():
                break
            self.page.click(".table-guide .chooser-options button >> nth=0")
        self.page.click(".table-recommendation button:has-text('Create this table')")
        self.page.wait_for_selector(".modal", state="detached")
        return f"{len(kinds)} table types created, and one through “Which table do I need?”"

    def _analysis(self, analysis: str, sample: str = "treatment_groups") -> str:
        sheet = self.load_sample(sample)
        self.page.evaluate("(id) => window.__aui.getState().select({ kind: 'sheet', id })", sheet)
        self.page.click(".sidebar button[title='New analysis']")
        self.page.click(".picker button.picker-cat:has-text('All analyses')")
        began = time.monotonic()
        self.page.click(f".picker-item[data-id={analysis}]")
        item = self.state()["items"][-1]
        self.wait_item(item["id"])
        self.page.wait_for_selector(".content-body table")
        return f"{item['name']} in {time.monotonic() - began:.1f} s"

    def python_analysis(self):
        self.new_project()
        return self._analysis("ttest_paired", "paired_bp")

    def export_results(self):
        """The results of an analysis as Word and Excel files, through the menu of the results sheet."""
        out = []
        item = next(i for i in self.state()["items"] if i["kind"] == "analysis")
        self.page.evaluate("(id) => window.__aui.getState().select({ kind: 'analysis', id })", item["id"])
        self.wait_item(item["id"])
        for label, suffix in (("Export to Word", ".docx"), ("Export to Excel", ".xlsx")):
            before = {p.name for p in self.app.saves.iterdir()}
            self.page.click(".content-actions button.btn:has(svg):not(:has-text('Graph')):not(:has-text('Exclude'))")
            self.page.click(f".menu [role=menuitem]:has-text('{label}')")
            path = self.new_file(suffix, before)
            need(path.read_bytes().startswith(b"PK") and path.stat().st_size > 2000, f"{path.name} is not a {suffix} file")
            out.append(f"{suffix} {path.stat().st_size // 1024} kB")
        return ", ".join(out)

    def r_analysis(self):
        if not self.engines()["r"]:
            raise Skip("R is not available")
        self.new_project()
        return self._analysis("anova_oneway")

    def graphs(self):
        self.new_project()
        sheet = self.load_sample("treatment_groups")
        self.page.evaluate("(id) => window.__aui.getState().select({ kind: 'sheet', id })", sheet)
        self.page.click(".sidebar button[title='New graph']")
        self.page.click(".gallery-card[data-graph=column_bar]")
        graph = self.state()["items"][-1]
        self.page.evaluate("(id) => window.__aui.getState().select({ kind: 'graph', id })", graph["id"])
        done = []
        for label, engine in (("Matplotlib", "matplotlib"), ("ggplot2", "ggplot2"), ("Interactive", "plotly")):
            if engine == "ggplot2" and not self.engines()["r"]:
                done.append("ggplot2 skipped (no R)")
                continue
            began = time.monotonic()
            self.page.click(f".graph-toolbar .segmented button:text-is('{label}')")
            self.wait_item(graph["id"], engine)
            if engine == "plotly":
                self.page.wait_for_selector(".plotly-host .main-svg")
                self.page.wait_for_selector(".plotly-loading", state="detached")
            else:
                self.page.wait_for_function(DRAWN, arg=".graph-paper")
            self.page.screenshot(path=str(self.report.out / "screenshots" / f"graph-{engine}.png"))
            done.append(f"{engine} {time.monotonic() - began:.1f} s")
        return ", ".join(done)

    def _graph_export(self, engine: str, formats: tuple[str, ...]) -> str:
        graph = next(i for i in self.state()["items"] if i["kind"] == "graph")
        self.page.evaluate("(id) => window.__aui.getState().select({ kind: 'graph', id })", graph["id"])
        self.page.evaluate("([id, engine]) => window.__aui.getState().patchItem(id, { engine })", [graph["id"], engine])
        self.wait_item(graph["id"], engine)
        out = []
        for fmt in formats:
            self.page.click(".content-actions button.btn.primary:has-text('Export')")
            out.append(self.export_dialog(fmt))
        return "; ".join(out)

    def export_matplotlib(self):
        return self._graph_export("matplotlib", ("PNG", "PDF", "SVG", "PowerPoint"))

    def export_ggplot(self):
        if not self.engines()["r"]:
            raise Skip("R is not available")
        return self._graph_export("ggplot2", ("PNG", "PDF"))

    def export_interactive(self):
        out = self._graph_export("plotly", ("PNG", "PDF", "SVG", "PowerPoint"))
        self._window_rendered()
        return out

    def _window_rendered(self) -> None:
        bad = re.findall(r"(?:the app window did not render a graph|rendering in the app window failed).*", self.app.app_log())
        need(not bad, f"the window could not render an interactive graph itself: {bad[-1] if bad else ''}")

    def figure_from_interactive_graph(self):
        """The bug a user hit: a figure from an interactive graph stayed at "Composing…" for ever."""
        self.new_project()
        sheet = self.load_sample("treatment_groups")
        graph = self.page.evaluate("""(sheet) => { const s = window.__aui.getState(); const id = s.addGraph(sheet, 'column_bar')
            s.patchItem(id, { engine: 'plotly' }); s.select({ kind: 'graph', id }); return id }""", sheet)
        self.wait_item(graph, "plotly")
        self.page.click(".sidebar .nav-section:has(.nav-head span:text-is('Graphs')) .nav-row", button="right")
        self.page.click(".menu [role=menuitem]:has-text('Make a figure with this graph')")
        layout = self.state()["layouts"][-1]["id"]
        self.page.evaluate("(id) => window.__aui.getState().select({ kind: 'layout', id })", layout)
        seconds = self.wait_figure(layout)
        self._window_rendered()
        return f"composed in {seconds:.1f} s"

    def figure_from_unseen_graphs(self):
        """Graphs of every engine that were never shown: the window has to draw the interactive one off screen."""
        sheet = self.state()["sheets"][0]["id"]
        engines = ["plotly", "matplotlib"] + (["ggplot2"] if self.engines()["r"] else [])
        layout = self.page.evaluate("""([sheet, engines]) => { const s = window.__aui.getState()
            const ids = engines.map((engine) => { const id = s.addGraph(sheet, 'column_scatter'); window.__aui.getState().patchItem(id, { engine }); return id })
            const lay = window.__aui.getState().addLayout(ids); window.__aui.getState().select({ kind: 'layout', id: lay }); return lay }""",
                                    [sheet, engines])
        seconds = self.wait_figure(layout, COMPOSE_LIMIT + 30)
        self._window_rendered()
        return f"{len(engines)} panels ({', '.join(engines)}) composed in {seconds:.1f} s"

    def figure_export(self):
        layout = self.state()["layouts"][0]["id"]
        self.page.evaluate("(id) => window.__aui.getState().select({ kind: 'layout', id })", layout)
        self.wait_figure(layout)
        out = []
        for fmt in ("PNG", "PDF", "SVG", "PowerPoint"):
            self.page.click(".content-actions button.btn.primary:has-text('Export')")
            out.append(self.export_dialog(fmt))
        self._window_rendered()
        return "; ".join(out)

    def icons_on_figure(self):
        layout = self.state()["layouts"][0]["id"]
        self.page.evaluate("(id) => window.__aui.getState().select({ kind: 'layout', id })", layout)
        self.wait_figure(layout)
        self.page.click("[data-testid=open-icons]")
        self.page.fill("[data-testid=icon-search]", "cell")
        cell = self.page.locator(".icon-picker .icon-cell").first
        icon = cell.get_attribute("data-icon")
        cell.click()
        self.page.wait_for_function("(id) => (window.__aui.getState().layouts.find((l) => l.id === id).elements || []).length > 0", arg=layout)
        self.page.click(".icon-picker button[aria-label='Close icons']")
        self.wait_figure(layout)
        out = []
        for fmt in ("SVG", "PNG", "PDF"):
            self.page.click(".content-actions button.btn.primary:has-text('Export')")
            before = {p.name for p in self.app.saves.iterdir()}
            out.append(self.export_dialog(fmt))
            if fmt == "SVG":
                svg = next(p for p in self.app.saves.iterdir() if p.name not in before).read_text(encoding="utf-8")
                need(f'data-icon="{icon}"' in svg, f"the exported figure has no icon “{icon}”")
        return f"icon {icon}; " + "; ".join(out)

    def save_project_and_export_all(self):
        before = {p.name for p in self.app.saves.iterdir()}
        self.open_menu("Save project")
        project = self.new_file(".aui.json", before)
        saved = json.loads(project.read_text(encoding="utf-8"))
        need(saved.get("format") == "analysis-ui-project" and saved.get("items"), "the saved project is empty")
        self.open_menu("Export everything")
        before = {p.name for p in self.app.saves.iterdir()}
        began = time.monotonic()
        self.page.click(".modal-foot button:has-text('Download zip')")
        bundle = self.new_file(".zip", before, limit=240)
        import zipfile
        names = zipfile.ZipFile(bundle).namelist()
        need(len(names) >= 3, f"the zip has only {names}")
        self.page.wait_for_selector(".modal", state="detached")
        return f"project {project.stat().st_size // 1024} kB; zip with {len(names)} files in {time.monotonic() - began:.1f} s"

    def connect_to_claude(self):
        claude = (self.app.appdata / ("Roaming" if IS_WINDOWS else "config")) / "Claude"
        if sys.platform == "darwin":
            raise Skip("Claude's settings are under the home folder on macOS; not redirected for the test")
        claude.mkdir(parents=True, exist_ok=True)
        config = claude / "claude_desktop_config.json"
        config.write_text(json.dumps({"globalShortcut": "Ctrl+Space", "mcpServers": {"other": {"command": "other.exe"}}}, indent=2),
                          encoding="utf-8")
        self.open_menu("Connect to Claude")
        self.page.click(".claude-connect button:has-text('Add to Claude Desktop')")
        self.page.wait_for_selector("[data-testid=claude-state].ok")
        written = json.loads(config.read_text(encoding="utf-8"))
        entry = written["mcpServers"].get("analysis-ui")
        need(entry, f"no analysis-ui entry in {config}: {written}")
        need(written["mcpServers"]["other"] == {"command": "other.exe"} and written["globalShortcut"] == "Ctrl+Space",
             f"other settings were changed: {written}")
        need(list(claude.glob("claude_desktop_config.backup-*.json")), "no backup of the configuration")
        if self.args.app:
            need(Path(entry["command"]).is_file() and "analysis-ui-mcp" in Path(entry["command"]).name.lower()
                 or os.environ.get("APPIMAGE"), f"the command is not the installed MCP program: {entry}")
        talked = self._talk_mcp(entry)
        self.page.click(".claude-connect button:has-text('Remove')")
        deadline = time.monotonic() + 20
        while "analysis-ui" in json.loads(config.read_text(encoding="utf-8"))["mcpServers"]:
            need(time.monotonic() < deadline, "“Remove” did not take the entry out")
            time.sleep(0.3)
        need("other" in json.loads(config.read_text(encoding="utf-8"))["mcpServers"], "“Remove” took another server out too")
        self.page.click(".modal button[aria-label=Close]")
        return f"added and removed; {entry['command']} {talked}"

    def _talk_mcp(self, entry: dict) -> str:
        """Start the MCP server exactly as configured and use it like Claude Desktop: it must find this window."""
        env = {k: v for k, v in self.app.env().items() if not k.startswith("AUI_")}
        env.update(entry.get("env") or {}, PYINSTALLER_RESET_ENVIRONMENT="1", AUI_MCP_NO_BROWSER="1")
        proc = subprocess.Popen([entry["command"], *entry.get("args", [])], env=env, stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        lines: queue.Queue = queue.Queue()
        errors: list[bytes] = []
        for stream, keep in ((proc.stdout, lines.put), (proc.stderr, errors.append)):
            threading.Thread(target=lambda s=stream, k=keep: [k(line) for line in iter(s.readline, b"")], daemon=True).start()
        ids = iter(range(1, 100))

        def request(method: str, params: dict) -> dict:
            number = next(ids)
            proc.stdin.write(json.dumps({"jsonrpc": "2.0", "id": number, "method": method, "params": params}).encode() + b"\n")
            proc.stdin.flush()
            deadline = time.monotonic() + 90
            while True:
                try:
                    line = lines.get(timeout=0.2)
                except queue.Empty:
                    need(proc.poll() is None and time.monotonic() < deadline,
                         f"no answer to {method}: {b''.join(errors[-10:]).decode(errors='replace')}")
                    continue
                message = json.loads(line)                            # anything else on stdout is an error
                if message.get("id") == number and "method" not in message:
                    need("error" not in message, f"{method}: {message.get('error')}")
                    return message["result"]

        def text(name: str, arguments: dict) -> str:
            result = request("tools/call", {"name": name, "arguments": arguments})
            out = " ".join(str(c.get("text", "")) for c in result.get("content", []))
            need(not result.get("isError"), f"{name}: {out[:500]}")
            return out

        try:
            request("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                   "clientInfo": {"name": "e2e", "version": "1"}})
            proc.stdin.write(b'{"jsonrpc":"2.0","method":"notifications/initialized"}\n')
            tools = [t["name"] for t in request("tools/list", {})["tools"]]
            status = text("app_status", {})
            need("is running at" in status and "window connected" in status.replace("windows connected", "window connected"),
                 f"app_status: {status[:400]}")
            before = len(self.state()["sheets"])
            text("load_sample", {"sample": "survival"})
            need(len(self.state()["sheets"]) == before + 1, "the table Claude loaded did not appear in the window")
            proc.stdin.close()
            proc.wait(timeout=30)
            return f"answered over stdio ({len(tools)} tools) and loaded a table into the window"
        finally:
            if proc.poll() is None:
                proc.kill()

    def reload(self):
        before = self.state()
        time.sleep(2)                                               # the session is saved after 0.8 s
        self.page.reload()
        self.app.ready()
        after = self.state()
        for part in ("sheets", "items", "layouts"):
            need([x["id"] for x in before[part]] == [x["id"] for x in after[part]],
                 f"{part} after reload: {len(after[part])} instead of {len(before[part])}")
        return f"{len(after['sheets'])} tables, {len(after['items'])} results/graphs, {len(after['layouts'])} figures kept"

    def second_instance(self):
        data = self.app.work / "opened by a second start.csv"
        data.write_text("Control,Treated\n1,4\n2,5\n3,6\n", encoding="utf-8")
        lock = self.app.lock()
        before = len(self.state()["sheets"])
        for extra in ([], ["--open", str(data)]):
            began = time.monotonic()
            second = subprocess.Popen(self.app.command(*extra), env=self.app.env(), stdout=subprocess.DEVNULL,
                                      stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL,
                                      **({} if IS_WINDOWS else {"start_new_session": True}))
            try:
                code = second.wait(timeout=90)
            except subprocess.TimeoutExpired:
                kill_tree(second)
                raise AssertionError("a second start kept running instead of handing over to the first") from None
            need(code == 0, f"the second start ended with code {code}")
            seconds = time.monotonic() - began
        if self.app.mode != "window":                               # a browser tab looks when it gets the focus
            self.page.evaluate("() => window.dispatchEvent(new Event('focus'))")
        self.page.wait_for_function("(n) => window.__aui.getState().sheets.length === n + 1", arg=before, timeout=30_000)
        need(self.app.lock()["pid"] == lock["pid"] and self.app.proc.poll() is None, "the first instance was replaced")
        need(len([p for c in self.app.browser.contexts for p in c.pages if "desktop=1" in p.url]) == 1, "a second window was opened")
        return f"handed over in {seconds:.1f} s; the file opened in the first window"

    def bring_forward_repeatedly(self):
        """What a second start asks of the running window, many times over: it froze the app now and then."""
        if not (IS_WINDOWS and self.app.mode == "window"):
            raise Skip("needs the Windows window")
        lock = self.app.lock()
        url = f"http://127.0.0.1:{lock['port']}/api/desktop/"
        window = WindowsInput(lock["pid"])
        for i in range(80):
            window.user32.ShowWindowAsync(window.hwnd, 6)     # minimise: coming back runs the window's own handlers
            time.sleep(0.15)
            try:
                reply = http_json(url + "activate", {"token": lock["token"], "open": []}, timeout=10)
                need(reply.get("status") == "ok", f"activate: {reply}")
                need(http_json(url + "ping", timeout=10).get("app") == "analysis-ui", "ping")
            except OSError as exc:
                why = f"the app stopped answering after it was brought forward {i + 1} times"
                self.app.guard.cut_off(why)                   # the page alone may still answer: restart the app
                raise AssertionError(f"{why}: {exc}") from None
            deadline = time.monotonic() + 8
            while window.user32.IsIconic(window.hwnd):
                need(time.monotonic() < deadline, f"the window stayed minimised (time {i + 1})")
                time.sleep(0.1)
        need(self.page.evaluate("() => document.title.length >= 0"), "the page does not answer")
        return "brought forward 80 times; the app and the page kept answering"

    # ------------------------------------------------------------------- zoom
    def zoom_level(self, action: str = "get") -> float:
        out = self.page.evaluate("""async (action) => (await (await fetch('/api/desktop/zoom', { method: 'POST',
            headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ action }), signal: AbortSignal.timeout(20000) })).json())""", action)
        need(out["status"] == "ok", f"zoom {action}: {out}")
        return out["zoom"]

    def wait_zoom(self, ok, what: str, limit: float = 8.0) -> float:
        deadline = time.monotonic() + limit
        while True:
            zoom = self.zoom_level()
            if ok(zoom):
                return zoom
            need(time.monotonic() < deadline, f"{what}: the zoom stayed at {zoom:.0%}")
            time.sleep(0.3)

    def zoom_controls(self):
        if self.app.mode != "window":
            return self._zoom_controls_simulated()
        self.home()
        self.zoom_level("reset")
        width = self.page.evaluate("innerWidth")
        self.page.keyboard.press("Control+Equal")
        self.wait_zoom(lambda z: z > 1.05, "Ctrl+plus")
        self.page.wait_for_function("(w) => innerWidth < w - 20", arg=width)
        self.page.wait_for_selector("[data-testid=zoom-control]")
        self.page.screenshot(path=str(self.report.out / "screenshots" / "zoomed.png"))
        self.page.keyboard.press("Control+Minus")
        self.wait_zoom(lambda z: abs(z - 1) < 0.01, "Ctrl+minus")
        self.page.keyboard.press("Control+Minus")
        self.wait_zoom(lambda z: z < 0.95, "Ctrl+minus below 100%")
        self.page.keyboard.press("Control+0")
        self.wait_zoom(lambda z: abs(z - 1) < 0.01, "Ctrl+0")
        self.page.wait_for_selector("[data-testid=zoom-control]", state="detached")
        self.open_menu("Zoom in")
        self.wait_zoom(lambda z: z > 1.05, "File > Zoom in")
        for _ in range(3):
            self.page.keyboard.press("Control+Equal")
            time.sleep(0.6)
        self.wait_zoom(lambda z: z > 1.4, "four steps in")
        self.page.click("[data-testid=zoom-reset]")                  # the visible way back
        self.wait_zoom(lambda z: abs(z - 1) < 0.01, "the “Actual size” button")
        need(abs(self.page.evaluate("innerWidth") - width) <= 2, "the window did not get its old width back")
        return "Ctrl+plus, Ctrl+minus, Ctrl+0, the File menu and the “Actual size” button work"

    def _zoom_controls_simulated(self):
        """No window that can zoom here: the page's part (shortcuts, the control) against a pretended one."""
        factor = [1.0]

        def fake_zoom(route):
            action = route.request.post_data_json["action"]
            factor[0] = {"in": factor[0] * 1.25, "out": factor[0] / 1.25, "reset": 1.0, "get": factor[0]}[action]
            route.fulfill(json={"status": "ok", "zoom": factor[0]})

        def fake_catalog(route):
            res = route.fetch()
            body = res.json()
            body["desktop"]["zoom"] = True
            route.fulfill(response=res, json=body)

        self.page.route("**/api/desktop/zoom", fake_zoom)
        self.page.route("**/api/catalog", fake_catalog)
        try:
            self.page.reload()
            self.app.ready()
            self.page.keyboard.press("Control+Equal")
            self.page.wait_for_selector("[data-testid=zoom-control]")
            need(self.page.inner_text("[data-testid=zoom-level]") == "125%", "Ctrl+plus")
            self.page.screenshot(path=str(self.report.out / "screenshots" / "zoomed.png"))
            self.page.keyboard.press("Control+0")
            self.page.wait_for_selector("[data-testid=zoom-control]", state="detached")
            self.open_menu("Zoom out")
            self.page.wait_for_selector("[data-testid=zoom-control]")
            self.page.click("[data-testid=zoom-reset]")
            self.page.wait_for_selector("[data-testid=zoom-control]", state="detached")
            factor[0] = 1.6                                          # as Ctrl+wheel would: noticed on resize
            self.page.evaluate("() => window.dispatchEvent(new Event('resize'))")
            self.page.wait_for_selector("[data-testid=zoom-control]")
            need(self.page.inner_text("[data-testid=zoom-level]") == "160%", "zoom found on resize")
        finally:
            self.page.unroute("**/api/desktop/zoom")
            self.page.unroute("**/api/catalog")
            self.page.reload()
            self.app.ready()
        need(not self.page.evaluate("() => window.__aui.getState().catalog.desktop.zoom"), "a browser needs no zoom control")
        return "shortcuts, menu and control work against a pretended window (the real zoom is tested on Windows)"

    def zoom_real_input(self):
        """The bug a user hit: something zoomed the whole interface and there was no way back. Real input."""
        if not (IS_WINDOWS and self.app.mode == "window"):
            raise Skip("needs the Windows window")
        self.home()
        self.zoom_level("reset")
        keys, _spot = self._real_window()
        if not self._key_arrives(keys):
            desktop_screenshot(self.report.out / "screenshots" / "no-real-input.png")
            raise Warn(f"real keyboard input does not reach the window on this machine: check Ctrl+0 by hand ({keys.state()})")
        notes = []
        keys.ctrl_wheel(3)
        time.sleep(1)
        wheel = self.zoom_level()
        desktop_screenshot(self.report.out / "screenshots" / "ctrl-wheel-screen.png")
        if wheel > 1.05:
            self.page.wait_for_selector("[data-testid=zoom-control]")
            notes.append(f"Ctrl+wheel zoomed to {wheel:.0%}")
        else:
            notes.append("Ctrl+wheel did not zoom")
            self.zoom_level("in")
        keys.chord("ctrl", "0")
        time.sleep(1)
        seen = self.page.evaluate("window.__keys")
        self.wait_zoom(lambda z: abs(z - 1) < 0.01, f"real Ctrl+0 (the page saw {seen[-6:]})")
        keys.chord("ctrl", "plus")
        self.wait_zoom(lambda z: z > 1.05, "real Ctrl+plus")
        keys.chord("ctrl", "minus")
        self.wait_zoom(lambda z: abs(z - 1) < 0.01, "real Ctrl+minus")
        notes.append("real Ctrl+0, Ctrl+plus and Ctrl+minus work")
        need("pinch zoom is off" in self.app.app_log(), "pinch zoom was not switched off")
        if wheel <= 1.05:
            raise Warn("; ".join(notes))
        return "; ".join(notes)

    def restart(self):
        """Quit, start again: the session is there, figures compose again (the window must render afresh)."""
        notes = []
        window = self.app.mode == "window"
        if window:
            self.zoom_level("reset")
            self.zoom_level("in")
            self.zoom_level("in")
        time.sleep(2)
        before = self.state()
        notes.append(self.app.quit())
        need(not (self.app.data / "instance.json").exists(), "the lock file was left behind")
        address = self.app.url
        self.app.start()
        need(self.app.url == address, f"it came back at {self.app.url} instead of {address}: the saved session belongs to the address")
        after = self.state()
        for part in ("sheets", "items", "layouts"):
            need([x["id"] for x in before[part]] == [x["id"] for x in after[part]],
                 f"{part} after a restart: {len(after[part])} instead of {len(before[part])}")
        if window:
            zoom = self.zoom_level()
            notes.append(f"zoom after restart: {zoom:.0%}")
            if abs(zoom - 1) > 0.01:
                self.page.click("[data-testid=zoom-reset]")
                self.wait_zoom(lambda z: abs(z - 1) < 0.01, "“Actual size” after a restart")
        layout = after["layouts"][0]["id"]
        self.page.evaluate("""(id) => { const s = window.__aui.getState(); s.patchLayout(id, { ranKey: undefined, svg: undefined, status: 'idle' })
            s.select({ kind: 'layout', id }) }""", layout)
        notes.append(f"figure recomposed in {self.wait_figure(layout):.1f} s")
        self.page.click(".content-actions button.btn.primary:has-text('Export')")
        notes.append(self.export_dialog("PNG"))
        self._window_rendered()
        return "; ".join(notes)

    def logs(self):
        text = self.app.app_log()
        need(not self.app.page_errors, f"JavaScript errors: {self.app.page_errors[:5]}")
        bad = re.findall(r"Traceback \(most recent call last\):(?:\n.*){1,12}", text)
        if bad:
            raise Warn(f"{len(bad)} traceback(s) in the app's log, last: {bad[-1][-600:]}")
        return "no JavaScript errors and no tracebacks in the app's log"

    def run(self) -> None:
        if not self.scenario("start", self.start):
            return
        # (name, step, needs a fresh start when the window is gone)
        for name, step in (
                ("load every example", self.samples),
                ("every table type", self.table_types),
                ("Python analysis", self.python_analysis),
                ("export results to Word and Excel", self.export_results),
                ("R analysis", self.r_analysis),
                ("graphs: matplotlib, ggplot2, interactive", self.graphs),
                ("export a matplotlib graph", self.export_matplotlib),
                ("export a ggplot2 graph", self.export_ggplot),
                ("export an interactive graph", self.export_interactive),
                ("figure from an interactive graph", self.figure_from_interactive_graph),
                ("figure from graphs never shown", self.figure_from_unseen_graphs),
                ("export a figure", self.figure_export),
                ("icons on a figure", self.icons_on_figure),
                ("save project and export everything", self.save_project_and_export_all),
                ("connect to Claude", self.connect_to_claude),
                ("reload keeps the session", self.reload),
                ("second start of the application", self.second_instance),
                ("bringing the window forward", self.bring_forward_repeatedly),
                ("zoom controls", self.zoom_controls),
                ("zoom with real mouse and keyboard", self.zoom_real_input),
                ("the Alt key", self.alt_key),
                ("quit and start again", self.restart),
                ("logs", self.logs)):
            if self.app.guard.hung or self.app.proc.poll() is not None:
                if not self.app.guard.hung:
                    self.report.add("application still running", "failed", 0, f"it ended with code {self.app.proc.returncode}")
                with contextlib.suppress(Exception):
                    self.app.close_browser()
                self.app.kill()
                self.app.guard.hung = ""
                if not self.scenario("start again", self.start):
                    return
            self.scenario(name, step)
        if self.app.proc.poll() is None and not self.app.guard.hung:
            self.scenario("quit", self.app.quit)


# ======================================================================= main
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--app", help="the installed or frozen program (default: run the source with --python)")
    ap.add_argument("--mode", choices=["window", "browser"], default="window" if IS_WINDOWS else "browser",
                    help="drive the app's own window (WebView2) or a Chrome showing the app in browser mode")
    default_python = REPO / "backend" / ".venv" / ("Scripts/python.exe" if IS_WINDOWS else "bin/python")
    ap.add_argument("--python", default=str(default_python if default_python.is_file() else sys.executable),
                    help="the Python that runs the app from source")
    ap.add_argument("--backend", default=str(REPO / "backend"), help="the backend folder used from source")
    ap.add_argument("--chrome", help="browser mode: the Chrome/Chromium to use")
    ap.add_argument("--window-size", default="1360,880", help="browser mode: width,height of the Chrome window")
    ap.add_argument("--out", default="e2e-report", help="folder for the report, screenshots and logs")
    ap.add_argument("--work", help="folder for the app's data (default: a new temporary one)")
    ap.add_argument("--expect-r", action="store_true", help="fail when R is not available")
    ap.add_argument("--no-system-r", action="store_true", help="do not let the app use an R of this computer")
    ap.add_argument("--only", help="run only scenarios whose name contains one of these words (comma separated)")
    ap.add_argument("--time-limit", type=int, default=25, help="minutes after which the whole test is stopped")
    args = ap.parse_args(argv)
    if args.app:
        args.app = str(Path(args.app).resolve())
    for stream in (sys.stdout, sys.stderr):
        with contextlib.suppress(Exception):
            stream.reconfigure(encoding="utf-8", errors="replace")

    out = Path(args.out).resolve()
    shutil.rmtree(out, ignore_errors=True)
    work = Path(args.work) if args.work else Path(tempfile.mkdtemp(prefix="aui e2e "))     # a space, as in user names
    report = Report(out)
    report.info["app"] = args.app or "from source"
    app = App(args, work.resolve(), out)

    def collect() -> None:
        with contextlib.suppress(Exception):
            (out / "app.log").write_text(app.app_log(), encoding="utf-8")
            (out / "console.log").write_text("\n".join(app.console[-2000:] + app.page_errors), encoding="utf-8")
            if app.saves.is_dir():
                shutil.copytree(app.saves, out / "saved", dirs_exist_ok=True)
        report.write()
        summary = os.environ.get("GITHUB_STEP_SUMMARY")
        if summary:
            with contextlib.suppress(OSError), open(summary, "a", encoding="utf-8") as fh:
                fh.write(report.markdown())

    def out_of_time() -> None:
        report.add("time limit", "failed", args.time_limit * 60,
                   "the whole test took too long: something hangs (see the last lines of the log above)")
        desktop_screenshot(out / "screenshots" / "time-limit-screen.png")
        collect()
        kill_tree(app.proc)
        kill_tree(app.chrome)
        os._exit(3)

    watchdog = threading.Timer(args.time_limit * 60, out_of_time)
    watchdog.daemon = True
    watchdog.start()
    try:
        Suite(app, report, args).run()
    finally:
        app.stop()
        collect()
        watchdog.cancel()

    print()
    print(report.markdown())
    for r in report.failed:
        print(f"::error title=Desktop window test::{r['name']}: {r['detail'].splitlines()[0][:400]}"
              if os.environ.get("GITHUB_ACTIONS") else f"FAILED {r['name']}: {r['detail']}")
    return 1 if report.failed or not report.results else 0


if __name__ == "__main__":
    sys.exit(main())
