"""The ggplot2 engine and R's plots where R cannot use cairo (a Mac without XQuartz). AUI_R_NO_CAIRO makes R
behave so on any computer; the same route draws the fonts that cairo cannot find (graphs/svgtext.py)."""
from __future__ import annotations

import io
import re
import xml.etree.ElementTree as ET

import pytest

from analysis_ui.core import rbridge, registry, run_analysis
from analysis_ui.graphs import svgtext
from analysis_ui.graphs.registry import render_graph

pytestmark = pytest.mark.skipif(not rbridge.r_has("ggplot2", "svglite"), reason="R with ggplot2 and svglite is needed")

DATA = {"name": "t", "columns": [{"name": "a", "type": "continuous", "values": [1.0, 2.5, 3.0, 4.2, 5.1, 3.3]},
                                 {"name": "b", "type": "continuous", "values": [2.0, 3.5, 4.4, 5.0, 6.3, 4.1]}]}
GRAPH = {"type": "column_scatter", "engine": "ggplot2",
         "options": {"columns": ["a", "b"], "title": "Sizes in µm (ρ ≥ 0)", "font_family": "IBM Plex Serif"}}


@pytest.fixture(scope="module")
def no_cairo():
    """R workers of their own, started as on a computer without cairo."""
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("AUI_R_NO_CAIRO", "1")
        pool = rbridge.RPool(1)
        mp.setattr(rbridge, "_pool", pool)
        yield
        pool.shutdown()


def test_svg_is_self_contained(no_cairo):
    svg = render_graph(GRAPH, DATA, fmt="svg")[0].decode("utf-8")
    ET.fromstring(svg.encode("utf-8"))
    assert "<path" in svg and "<text" not in svg and "<style" not in svg and not svgtext.is_svglite(svg)


@pytest.mark.skipif(not svgtext.can_convert_to_pdf(), reason="cairosvg is not installed")
def test_pdf_has_real_text_in_the_chosen_font_and_eps(no_cairo):
    pypdf = pytest.importorskip("pypdf")
    pdf = render_graph(GRAPH, DATA, fmt="pdf")[0]
    page = pypdf.PdfReader(io.BytesIO(pdf)).pages[0]
    assert "Sizes in µm" in page.extract_text() and b"IBMPlexSerif" in pdf
    svg = render_graph(GRAPH, DATA, fmt="svg")[0].decode("utf-8")
    width = float(re.search(r'<svg[^>]* width="([0-9.]+)pt"', svg).group(1))
    assert float(page.mediabox.width) == pytest.approx(width, abs=1)
    assert render_graph(GRAPH, DATA, fmt="eps")[0].startswith(b"%!PS")


def test_raster_formats(no_cairo):
    assert render_graph(GRAPH, DATA, fmt="png")[0].startswith(b"\x89PNG")


def test_plots_of_an_r_analysis(no_cairo):
    registry.discover()
    out = run_analysis("anova_oneway", DATA, {"columns": ["a", "b"], "qq_plot": True})
    assert out["status"] == "ok", out.get("message")
    plots = [e for e in out["results"]["elements"] if e["type"] == "plot"]
    assert plots and all("<path" in p["svg"] and "<text" not in p["svg"] for p in plots)


@pytest.mark.parametrize("root, group", [(" class='svglite'", ""), ("", " class='svglite'")])   # older, newer svglite
def test_the_style_sheet_goes_onto_the_shapes(root, group):
    drawn = (f"<svg xmlns='http://www.w3.org/2000/svg'{root} width='100.00pt' height='40.00pt' viewBox='0 0 100 40'>"
             f"<g{group}><defs><style type='text/css'><![CDATA[\n .svglite line, .svglite circle {{ fill: none; stroke: #000000; }}\n"
             " .svglite text { white-space: pre; }\n]]></style></defs>"
             "<circle cx='5' cy='5' r='2' style='fill: #FF0000;' />"
             "<text x='10' y='20' style='font-size: 8.00px; font-family: \"Arial\";'>abc 中</text></g></svg>")
    assert svgtext.is_svglite(drawn)
    out = svgtext.outline(drawn.encode("utf-8")).decode("utf-8")
    assert not svgtext.is_svglite(out) and "<style" not in out and "<text" not in out and "<path" in out
    circle = re.search(r"<circle[^>]*>", out).group(0)
    assert "fill: #FF0000" in circle and "stroke: #000000" in circle
