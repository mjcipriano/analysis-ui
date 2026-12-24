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
import threading

from ...core.errors import AnalysisError

log = logging.getLogger("analysis_ui")

FORMATS = ("svg", "png", "pdf", "tiff", "jpg")
_LOCK = threading.Lock()
_server = {"running": False}
_HELP = ("Static export of Plotly graphs needs the 'kaleido' package and a Chrome / Chromium browser "
         "(pip install kaleido, then run `plotly_get_chrome`), or switch the graph to matplotlib/ggplot2 for export.")


def _stop():
    if _server["running"]:
        _server["running"] = False
        try:
            import kaleido
            kaleido.stop_sync_server(silence_warnings=True)
        except Exception:                            # interpreter shutdown: nothing to save
            pass


def _start(kaleido) -> bool:
    if _server["running"]:
        return True
    if not hasattr(kaleido, "start_sync_server"):
        return False
    try:
        # mathjax=False: figures never use LaTeX, and it would be fetched from a CDN
        kaleido.start_sync_server(n=1, timeout=60, mathjax=False, silence_warnings=True)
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
        raise AnalysisError(_HELP) from exc
    spec = {"data": fig["data"], "layout": fig["layout"]}
    with _LOCK:
        errors = []
        for attempt in (0, 1):
            if not _start(kaleido):
                break
            try:
                return kaleido.calc_fig_sync(spec, opts=opts)
            except Exception as exc:                 # browser died: restart once
                errors.append(exc)
                _stop()
        try:                                         # one-shot: starts and stops its own browser
            _stop()
            if hasattr(kaleido, "calc_fig_sync"):
                return kaleido.calc_fig_sync(spec, opts=opts, kopts={"mathjax": False})
            import plotly.io as pio                  # kaleido < 1.0 (bundled browser) through Plotly's own wrapper
            return pio.to_image(spec, format=opts["format"], width=opts["width"], height=opts["height"],
                                scale=opts["scale"], validate=False)
        except Exception as exc:
            errors.append(exc)
        log.warning("kaleido export failed: %s", errors[-1])
        raise AnalysisError(f"{_HELP} ({type(errors[-1]).__name__}: {str(errors[-1])[:200]})")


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
