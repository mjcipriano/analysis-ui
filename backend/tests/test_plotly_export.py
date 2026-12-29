"""Static export of interactive graphs: the app window first, then a background browser with a time limit."""
import asyncio
import base64
import sys
import time
import types

import pytest

from analysis_ui.agent_bridge import Bridge, bridge
from analysis_ui.core import AnalysisError
from analysis_ui.graphs.plotly_engine import export

FIG = {"data": [{"type": "bar", "y": [1, 2]}], "layout": {"width": 200, "height": 150}}
SVG = b'<svg xmlns="http://www.w3.org/2000/svg" width="200" height="150"><rect width="50" height="50"/></svg>'


def no_browser(*_a, **_k):
    raise AssertionError("the background browser must not be used while the app window can render")


def window(monkeypatch, reply):
    asked = []
    monkeypatch.setattr(type(bridge), "connected", property(lambda self: 1))
    monkeypatch.setattr(bridge, "call_from_thread", lambda action, args, timeout=30: asked.append((action, args)) or reply(args))
    return asked


def test_the_open_window_makes_the_image(monkeypatch):
    png = b"\x89PNG fake"
    urls = {"svg": "data:image/svg+xml," + SVG.decode().replace("#", "%23"),
            "png": "data:image/png;base64," + base64.b64encode(png).decode()}
    asked = window(monkeypatch, lambda args: {"status": "ok", "result": {"url": urls[args["format"]]}})
    monkeypatch.setattr(export, "_calc", no_browser)
    assert export.to_image(FIG, "svg") == SVG
    assert export._from_window(FIG, {"format": "png", "width": 200, "height": 150, "scale": 2}) == png
    assert asked[0][0] == "render_plotly" and asked[0][1]["width"] == 200
    pytest.importorskip("cairosvg")
    assert export.to_image(FIG, "pdf").startswith(b"%PDF")


def test_a_window_that_fails_falls_back_to_the_browser(monkeypatch):
    window(monkeypatch, lambda args: {"status": "error", "message": "no"})
    monkeypatch.setattr(export, "_calc", lambda fig, opts: b"from the browser")
    assert export.to_image(FIG, "svg") == b"from the browser"


def test_without_a_window_nothing_is_asked():
    assert Bridge().call_from_thread("render_plotly", {}, timeout=1) is None


@pytest.mark.parametrize("behaviour", ["never answers", "crashes"])
def test_a_broken_browser_gives_an_error_instead_of_waiting(monkeypatch, behaviour):
    closed = []

    class Kaleido:
        def __init__(self, **kwargs):
            pass

        async def open(self):
            if behaviour == "crashes":
                raise RuntimeError("browser exited")
            await asyncio.sleep(3600)

        async def close(self):
            closed.append(True)

    monkeypatch.setitem(sys.modules, "kaleido", types.SimpleNamespace(Kaleido=Kaleido))
    monkeypatch.setattr(export, "_browser_args", lambda: {"path": f"/fake/{behaviour}"})
    monkeypatch.setattr(export, "EXPORT_TIMEOUT", 0.5)
    monkeypatch.setattr(export, "_browser", export._Browser())
    started = time.monotonic()
    with pytest.raises(AnalysisError, match="matplotlib or ggplot2"):
        export.to_image(FIG, "svg")
    assert time.monotonic() - started < 10 and closed
    again = time.monotonic()
    with pytest.raises(AnalysisError):                    # the next panel of a figure does not wait again
        export.to_image(FIG, "svg")
    assert time.monotonic() - again < 0.3
