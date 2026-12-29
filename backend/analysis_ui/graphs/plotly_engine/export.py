"""Static images of Plotly figures.

The open app window makes them when there is one: it is a browser engine and it
is already drawing the graph, so nothing else has to be installed or started.
Without a window (scripts, tests, the packaged app's self-test) kaleido drives
a headless Chrome-family browser; it is kept for the life of the process, and
every call has a time limit, so a browser that never answers gives an error
instead of a hang.
"""
from __future__ import annotations

import asyncio
import atexit
import base64
import concurrent.futures
import io
import logging
import os
import shutil
import sys
import threading
import time
from pathlib import Path
from urllib.parse import unquote_to_bytes

from ...core.errors import AnalysisError

log = logging.getLogger("analysis_ui")

FORMATS = ("svg", "png", "pdf", "tiff", "jpg")
_LOCK = threading.Lock()
_HELP = ("Static export of Plotly graphs needs the 'kaleido' package and a Chrome / Chromium browser "
         "(pip install kaleido, then run `plotly_get_chrome`), or switch the graph to matplotlib/ggplot2 for export.")
_HELP_DESKTOP = ("Static export of interactive (Plotly) graphs uses a Chrome-family browser that is installed on "
                 "this computer, and none was found: install Chrome or Edge, or switch this graph's engine to "
                 "matplotlib/ggplot2 to export.")


def _help() -> str:
    return _HELP_DESKTOP if os.environ.get("AUI_DESKTOP") else _HELP


def _failed_help() -> str:
    return ("The static copy of this interactive (Plotly) graph could not be made. Switching the graph's engine "
            "to matplotlib or ggplot2 avoids the background browser.")


#: seconds the open app window / the background browser get before an export gives up
WINDOW_TIMEOUT = 30.0
EXPORT_TIMEOUT = float(os.environ.get("AUI_EXPORT_TIMEOUT") or 45)
RETRY_AFTER = 120.0


# ------------------------------------------------------ the browser to drive
def browser_candidates(platform: str | None = None, env: dict | None = None, root: Path | None = None,
                       which=shutil.which) -> list[str]:
    """Chromium-family browsers that may be installed on this machine, best first (paths are not checked here,
    except the names looked up on the PATH). ``root`` replaces the file system root (tests)."""
    platform = platform or sys.platform
    env = os.environ if env is None else env

    def at(p: str) -> str:
        if root is None:
            return p
        return str(Path(root) / p.replace(":", "").replace("\\", "/").lstrip("/"))

    out: list[str] = []
    if platform.startswith("win"):
        bases = [env.get(k) for k in ("ProgramFiles(x86)", "PROGRAMFILES(X86)", "ProgramFiles", "PROGRAMFILES",
                                      "ProgramW6432", "LOCALAPPDATA")]
        bases = list(dict.fromkeys(b for b in bases if b))
        for suffix in (r"Microsoft\Edge\Application\msedge.exe", r"Google\Chrome\Application\chrome.exe",
                       r"Chromium\Application\chrome.exe", r"BraveSoftware\Brave-Browser\Application\brave.exe"):
            out += [at(b.rstrip("\\/") + "\\" + suffix) for b in bases]
        pw = [str(Path(env["LOCALAPPDATA"]) / "ms-playwright")] if env.get("LOCALAPPDATA") else []
        pw_glob = "chromium-*/chrome-win*/chrome.exe"
    elif platform == "darwin":
        home = env.get("HOME") or ""
        apps = ["/Applications"] + ([home + "/Applications"] if home else [])
        for app, exe in (("Google Chrome", "Google Chrome"), ("Microsoft Edge", "Microsoft Edge"),
                         ("Chromium", "Chromium"), ("Brave Browser", "Brave Browser")):
            out += [at(f"{a}/{app}.app/Contents/MacOS/{exe}") for a in apps]
        pw = [home + "/Library/Caches/ms-playwright"] if home else []
        pw_glob = "chromium-*/chrome-mac*/*.app/Contents/MacOS/*"
    else:
        for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge",
                     "microsoft-edge-stable", "brave-browser"):
            found = which(name)
            if found:
                out.append(found)
        home = env.get("HOME") or ""
        pw = [home + "/.cache/ms-playwright"] if home else []
        pw_glob = "chromium-*/chrome-linux*/chrome"
    if env.get("PLAYWRIGHT_BROWSERS_PATH"):
        pw.insert(0, env["PLAYWRIGHT_BROWSERS_PATH"])
    for base in pw:                                   # the Chromium that Playwright downloaded, newest first
        try:
            out += sorted((str(f) for f in Path(at(base)).glob(pw_glob)), reverse=True)
        except OSError:
            pass
    return out


def find_browser(platform: str | None = None, env: dict | None = None, root: Path | None = None,
                 which=shutil.which) -> str | None:
    """The browser kaleido should drive: the ``AUI_BROWSER_PATH`` setting (or kaleido's own ``BROWSER_PATH``),
    else the first installed Chromium-family browser. ``None`` leaves the search to kaleido (which also knows
    the Chrome that ``plotly_get_chrome`` downloads)."""
    env = os.environ if env is None else env
    for var in ("AUI_BROWSER_PATH", "BROWSER_PATH"):
        if env.get(var):
            return env[var]
    for cand in browser_candidates(platform, env, root, which):
        if os.path.isfile(cand):
            return cand
    return None


def _browser_args() -> dict:
    """``{"path": browser}`` for kaleido. Without any browser kaleido would wait for ever, so that is an error
    here (the friendly one)."""
    path = find_browser()
    if path is None:
        try:                                          # kaleido's own search (incl. the Chrome it can download)
            from choreographer.browsers.chromium import Chromium
            path = Chromium.find_browser(skip_local=False)
        except Exception:                             # another choreographer: leave the search to kaleido
            return {}
        if not path:
            raise AnalysisError(_help())
    if not os.path.isfile(str(path)):
        raise AnalysisError(f"{_help()} (There is no browser at {path}.)")
    return {"path": str(path)}


# ---------------------------------------------------------- the app window
def _from_window(fig: dict, opts: dict) -> bytes | None:
    """Let the open app window make the image: it is a browser engine already, and it is drawing this very graph.
    ``None`` when there is no window, or it could not do it (the background browser is tried then)."""
    fmt = opts["format"]
    if fmt == "pdf":                                   # Plotly in a page writes SVG; cairo turns that into PDF
        try:
            import cairosvg
        except (ImportError, OSError):
            return None
    try:
        from ...agent_bridge import bridge
        from ...core.dataset import jsonable
        if not bridge.connected:
            return None
        reply = bridge.call_from_thread("render_plotly", {
            "figure": jsonable({"data": fig["data"], "layout": fig["layout"]}),
            "format": "svg" if fmt == "pdf" else fmt,
            "width": opts["width"], "height": opts["height"], "scale": opts["scale"]}, timeout=WINDOW_TIMEOUT)
        if not reply or reply.get("status") != "ok":
            if reply:
                log.warning("the app window did not render a graph: %s", reply.get("message"))
            return None
        data = _decode_data_url(reply["result"]["url"])
        return cairosvg.svg2pdf(bytestring=data) if fmt == "pdf" else data
    except Exception as exc:                           # never let the shortcut break an export
        log.warning("rendering in the app window failed: %s", exc)
        return None


def _decode_data_url(url: str) -> bytes:
    head, _, body = url.partition(",")
    if not head.startswith("data:") or not body:
        raise ValueError("not a data URL")
    return base64.b64decode(body) if head.endswith(";base64") else unquote_to_bytes(body)


# ------------------------------------------------- the background browser
class _Browser:
    """One headless browser driven by kaleido on its own event loop. Every call has a time limit: kaleido's own
    synchronous interface waits for ever when the browser never answers."""

    def __init__(self):
        self.loop: asyncio.AbstractEventLoop | None = None
        self.kaleido = None
        self.failed: tuple[float, str, str] | None = None      # (when, browser path, error text)

    def _run(self, coro, seconds: float):
        if self.loop is None:
            self.loop = asyncio.new_event_loop()
            threading.Thread(target=self.loop.run_forever, name="plotly-export", daemon=True).start()
        future = asyncio.run_coroutine_threadsafe(asyncio.wait_for(coro, seconds), self.loop)
        try:
            return future.result(seconds + 10)
        except BaseException:
            future.cancel()
            raise

    async def _render(self, module, spec: dict, opts: dict, browser: dict) -> bytes:
        if self.kaleido is None:
            # mathjax=False: figures never use LaTeX, and it would be fetched from a CDN
            self.kaleido = module.Kaleido(n=1, timeout=EXPORT_TIMEOUT, mathjax=False, **browser)
            await self.kaleido.open()
        return await self.kaleido.calc_fig(spec, opts=opts)

    async def _close(self, instance):
        process = getattr(instance, "subprocess", None)
        try:
            await asyncio.wait_for(instance.close(), 5)
        except BaseException:                          # it is being thrown away either way
            pass
        if process is not None and process.poll() is None:
            try:
                from choreographer.utils._kill import kill
                await asyncio.get_running_loop().run_in_executor(None, kill, process)
            except Exception:
                process.kill()

    def discard(self):
        instance, self.kaleido = self.kaleido, None
        if instance is None or self.loop is None:
            return
        try:
            self._run(self._close(instance), 15)
        except Exception:
            pass

    def render(self, module, spec: dict, opts: dict, browser: dict) -> bytes:
        path = browser.get("path", "")
        if self.failed and self.failed[1] == path and time.monotonic() - self.failed[0] < RETRY_AFTER:
            raise RuntimeError(self.failed[2])         # do not make every panel of a figure wait again
        for attempt in (0, 1):                         # a browser that died between exports is restarted once
            began = time.monotonic()
            try:
                data = self._run(self._render(module, spec, opts, browser), EXPORT_TIMEOUT)
                self.failed = None
                return data
            except Exception as exc:
                self.discard()
                timed_out = isinstance(exc, (TimeoutError, asyncio.TimeoutError, concurrent.futures.TimeoutError))
                if attempt or timed_out or time.monotonic() - began > 5:      # only a quick failure is worth a retry
                    text = (f"the browser did not answer within {EXPORT_TIMEOUT:g} seconds" if timed_out
                            else f"{type(exc).__name__}: {str(exc)[:200]}")
                    self.failed = (time.monotonic(), path, text)
                    raise RuntimeError(text) from exc


_browser = _Browser()
atexit.register(_browser.discard)


def _calc(fig: dict, opts: dict) -> bytes:
    try:
        import kaleido
    except ImportError as exc:
        raise AnalysisError(_help()) from exc
    spec = {"data": fig["data"], "layout": fig["layout"]}
    browser = _browser_args()
    if not _LOCK.acquire(timeout=2 * EXPORT_TIMEOUT + 30):
        raise AnalysisError("Another export of an interactive graph is still running. Please try again in a moment.")
    try:
        if not hasattr(kaleido, "Kaleido"):            # kaleido < 1.0 (bundled browser) through Plotly's own wrapper
            import plotly.io as pio
            return pio.to_image(spec, format=opts["format"], width=opts["width"], height=opts["height"],
                                scale=opts["scale"], validate=False)
        return _browser.render(kaleido, spec, opts, browser)
    except Exception as exc:
        log.warning("kaleido export failed: %s", exc)
        raise AnalysisError(f"{_failed_help()} ({str(exc)[:200]})") from exc
    finally:
        _LOCK.release()


def available() -> bool:
    """True when a static export works on this machine (starts the browser)."""
    try:
        _calc({"data": [], "layout": {"width": 50, "height": 50}}, {"format": "png", "width": 50, "height": 50})
        return True
    except AnalysisError:
        return False


def to_image(fig: dict, fmt: str, dpi: int = 300, opaque: str = "#FFFFFF") -> bytes:
    """Encode a figure dict. The figure is ``inches × 96`` px, so a scale of
    ``dpi / 96`` gives the pixel size the other engines produce."""
    fmt = fmt.lower()
    if fmt not in FORMATS:
        raise AnalysisError(f"Unsupported image format: {fmt}")
    layout = fig["layout"]
    dpi = max(int(dpi or 300), 20)
    if fmt == "jpg" and str(layout.get("paper_bgcolor", "")).startswith("rgba(0,0,0,0"):
        fig = dict(fig, layout=dict(layout, paper_bgcolor=opaque))      # JPEG has no transparency
    vector = fmt in ("svg", "pdf")
    opts = {"format": "png" if fmt == "tiff" else fmt, "width": layout["width"], "height": layout["height"],
            "scale": 1 if vector else dpi / 96.0}
    data = _from_window(fig, opts)
    if data is None:
        data = _calc(fig, opts)
    if fmt in ("png", "tiff"):
        try:
            from PIL import Image
            im = Image.open(io.BytesIO(data))
            buf = io.BytesIO()
            if fmt == "tiff":
                im.save(buf, format="TIFF", compression="tiff_lzw", dpi=(dpi, dpi))
            else:
                im.save(buf, format="PNG", dpi=(dpi, dpi))             # record the resolution in the file
            data = buf.getvalue()
        except ImportError as exc:
            if fmt == "tiff":
                raise AnalysisError("TIFF export of Plotly graphs needs the 'Pillow' package.") from exc
    return data
