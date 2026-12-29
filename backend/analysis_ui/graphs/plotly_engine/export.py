"""Static images of Plotly figures through kaleido.

kaleido renders with a headless Chrome. Starting the browser takes 1–2 s, so
one browser is started on first use and kept for the life of the process
(``kaleido.start_sync_server``, kaleido >= 1.0); every later export takes a
few tenths of a second. If the persistent server fails (or kaleido is older),
a one-shot render is tried before giving up with a friendly error.
"""
from __future__ import annotations

import atexit
import io
import logging
import os
import shutil
import sys
import threading
from pathlib import Path

from ...core.errors import AnalysisError

log = logging.getLogger("analysis_ui")

FORMATS = ("svg", "png", "pdf", "tiff", "jpg")
_LOCK = threading.Lock()
_server = {"running": False}
_HELP = ("Static export of Plotly graphs needs the 'kaleido' package and a Chrome / Chromium browser "
         "(pip install kaleido, then run `plotly_get_chrome`), or switch the graph to matplotlib/ggplot2 for export.")
_HELP_DESKTOP = ("Static export of interactive (Plotly) graphs uses a Chrome-family browser that is installed on "
                 "this computer, and none was found: install Chrome or Edge, or switch this graph's engine to "
                 "matplotlib/ggplot2 to export.")


def _help() -> str:
    return _HELP_DESKTOP if os.environ.get("AUI_DESKTOP") else _HELP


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


def _stop():
    if _server["running"]:
        _server["running"] = False
        try:
            import kaleido
            kaleido.stop_sync_server(silence_warnings=True)
        except Exception:                            # interpreter shutdown: nothing to save
            pass


def _start(kaleido, browser: dict | None = None) -> bool:
    if _server["running"]:
        return True
    if not hasattr(kaleido, "start_sync_server"):
        return False
    try:
        # mathjax=False: figures never use LaTeX, and it would be fetched from a CDN
        kaleido.start_sync_server(n=1, timeout=60, mathjax=False, silence_warnings=True, **(browser or {}))
    except Exception as exc:
        log.warning("kaleido server did not start: %s", exc)
        return False
    _server["running"] = True
    atexit.register(_stop)
    return True


def _calc(fig: dict, opts: dict) -> bytes:
    try:
        import kaleido
    except ImportError as exc:
        raise AnalysisError(_help()) from exc
    spec = {"data": fig["data"], "layout": fig["layout"]}
    browser = _browser_args()
    with _LOCK:
        errors = []
        for attempt in (0, 1):
            if not _start(kaleido, browser):
                break
            try:
                return kaleido.calc_fig_sync(spec, opts=opts)
            except Exception as exc:                 # browser died: restart once
                errors.append(exc)
                _stop()
        try:                                         # one-shot: starts and stops its own browser
            _stop()
            if hasattr(kaleido, "calc_fig_sync"):
                return kaleido.calc_fig_sync(spec, opts=opts, kopts={"mathjax": False, **browser})
            import plotly.io as pio                  # kaleido < 1.0 (bundled browser) through Plotly's own wrapper
            return pio.to_image(spec, format=opts["format"], width=opts["width"], height=opts["height"],
                                scale=opts["scale"], validate=False)
        except Exception as exc:
            errors.append(exc)
        log.warning("kaleido export failed: %s", errors[-1])
        raise AnalysisError(f"{_help()} ({type(errors[-1]).__name__}: {str(errors[-1])[:200]})")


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
