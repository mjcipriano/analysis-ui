"""Free elements of a figure layout (text, icons, shapes, small images above
the panels): geometry, fonts, rotation, drawing order and recoloured icons in
SVG, PNG/TIFF, vector PDF and PowerPoint; bundle and API."""
from __future__ import annotations

import base64
import io
import math
import re
import zipfile

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from analysis_ui import elements, icons, layouts
from analysis_ui.app import app
from analysis_ui.core.errors import AnalysisError

client = TestClient(app)
WIDE = {"columns": [
    {"name": "Control", "type": "continuous", "values": [1, 2, 3, 4, 5.5]},
    {"name": "Drug A", "type": "continuous", "values": [3, 4, 5, 6.5, None]},
]}
BAR = {"type": "column_bar", "options": {"layout": "wide", "columns": ["Control", "Drug A"], "title": "Bars"}}
W, PH = 6.0, 3.0                       # one row of two cells: the page is 6 × 3 in = 432 × 216 pt
U = W * 72


def figure(els, panels=None, **more):
    return {"panels": panels or [{"kind": "blank"}, {"kind": "blank"}], "cols": 2, "width": W, "panel_height": PH,
            "gap": 0.0, "elements": els, **more}


def render(els, fmt="svg", dpi=100, **more) -> bytes:
    return layouts.render_layout(figure(els, **more), fmt, dpi)


def pixel(im, x_pt, y_pt, dpi=100):
    return im.convert("RGB").getpixel((round(x_pt * dpi / 72), round(y_pt * dpi / 72)))


def close(a, b, tol=40):
    return all(abs(x - y) <= tol for x, y in zip(a, b))


def _png_url(color="#00AA00", size=(40, 20)) -> str:
    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, "PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


RECT = {"kind": "shape", "shape": "rect", "x": 0.25, "y": 0.125, "w": 0.25, "h": 0.125, "fill": "#FF0000", "stroke": "#0000FF", "width": 2}
TEXTS = [
    {"kind": "text", "x": 0.5, "y": 0.05, "text": "IFN-γ → Ca^{2+} in H_{2}O\nsecond line", "font": "Inter", "size": 10, "align": "center"},
    {"kind": "text", "x": 0.1, "y": 0.3, "text": "Serif label", "font": "DejaVu Serif", "size": 12, "italic": True, "color": "#AA0000"},
    {"kind": "text", "x": 0.8, "y": 0.3, "text": "Mono", "font": "Liberation Mono", "size": 9, "bold": True, "rotation": 90,
     "background": "#FFFFCC", "border": "#333333"},
]


# ----------------------------------------------------------------- old layouts
def test_layouts_without_elements_are_unchanged():
    plain = {"panels": [{"graph": BAR, "data": WIDE}, {"kind": "text", "text": {"body": "Note"}}], "cols": 2, "width": W, "panel_height": PH}
    a = layouts.render_layout(plain, "svg")
    assert layouts.render_layout(dict(plain, elements=[]), "svg") == a
    assert layouts.render_layout(dict(plain, elements=None), "svg") == a
    assert b"data-role=\"element\"" not in a
    with_one = layouts.render_layout(dict(plain, elements=[RECT]), "svg")
    # the elements are appended after everything else: the rest of the document is the same
    assert with_one.startswith(a[:-len(b"</svg>")]) and with_one.endswith(b"</svg>")


# -------------------------------------------------------------------- geometry
def test_units_are_fractions_of_the_page_width_and_shape_geometry_in_svg():
    svg = render([RECT, {"kind": "shape", "shape": "ellipse", "x": 0.5, "y": 0.25, "w": 0.1, "h": 0.05, "rotation": 30},
                  {"kind": "shape", "shape": "roundrect", "x": 0, "y": 0, "w": 0.1, "h": 0.1, "radius": 8, "dash": "dashed"},
                  {"kind": "shape", "shape": "bracket", "x": 0.6, "y": 0.1, "w": 0.02, "h": 0.2, "flip_h": True},
                  {"kind": "shape", "shape": "brace", "x": 0.7, "y": 0.1, "w": 0.02, "h": 0.2}]).decode()
    assert '<rect x="108.000" y="54.000" width="108.000" height="54.000" fill="#FF0000" stroke="#0000FF" stroke-width="2.00"/>' in svg
    assert '<ellipse cx="237.600" cy="118.800" rx="21.600" ry="10.800" fill="none"' in svg
    assert 'transform="rotate(30.000 237.600 118.800)"' in svg
    assert 'rx="8.00"' in svg and 'stroke-dasharray="4.00 3.00"' in svg
    assert svg.count('data-role="element"') == 5
    assert 'data-kind="bracket"' in svg and "scale(-1 1)" in svg and 'data-kind="brace"' in svg
    # y is measured in the same unit as x (the page width), not as a fraction of the height
    im = Image.open(io.BytesIO(render([RECT], "png")))
    assert im.size == (600, 300)
    assert close(pixel(im, 162, 81), (255, 0, 0)) and close(pixel(im, 100, 81), (255, 255, 255))
    assert close(pixel(im, 162, 115), (255, 255, 255))


def test_lines_arrows_heads_and_curves():
    arrow = {"kind": "shape", "shape": "arrow", "x": 0.1, "y": 0.1, "x2": 0.3, "y2": 0.1, "width": 2, "stroke": "#112233"}
    e, = elements.resolve(figure([arrow]), W)
    g = elements.line_geometry(e)
    hs = e["head_size"]
    assert hs == pytest.approx(10.0) and e["head"] == "triangle" and e["tail"] == "none"
    (kind, tri), = g["ends"]
    assert kind == "polygon" and tri[0] == pytest.approx((129.6, 43.2))                     # the tip is the end point
    assert tri[1][0] == pytest.approx(129.6 - hs) and abs(tri[1][1] - tri[2][1]) == pytest.approx(0.8 * hs)
    assert g["path"][0] == pytest.approx((43.2, 43.2)) and g["path"][2][0] == pytest.approx(129.6 - 0.9 * hs)
    tbar, = elements.resolve(figure([dict(arrow, head="tbar")]), W)
    (kind, bar), = elements.line_geometry(tbar)["ends"]
    assert kind == "polyline" and bar[0][0] == pytest.approx(129.6) and bar[1][0] == pytest.approx(129.6)
    assert abs(bar[0][1] - bar[1][1]) == pytest.approx(1.2 * hs)                            # across the line, at its end
    assert tbar["label"] == "Inhibition arrow"
    both, = elements.resolve(figure([dict(arrow, head="circle", tail="open")]), W)
    assert [k for k, _ in elements.line_geometry(both)["ends"]] == ["circle", "polyline"]
    curve, = elements.resolve(figure([dict(arrow, shape="curve", bend=0.25, head="none")]), W)
    a, c, b = elements.line_geometry(curve)["path"]
    assert c == pytest.approx((86.4, 43.2 + 2 * 0.25 * 86.4))                               # the middle moves by bend × length
    pts = elements.curve_points((a, c, b), 4)
    assert pts[2] == pytest.approx((86.4, 43.2 + 0.25 * 86.4))
    svg = render([arrow, dict(arrow, head="tbar", y=0.2, y2=0.2), dict(arrow, shape="curve", bend=0.25, y=0.3, y2=0.3, dash="dotted")]).decode()
    assert svg.count("<polygon") == 2 and "<polyline" in svg and re.search(r'<path d="M[\d. ]+Q[\d. ]+" fill="none"', svg)
    assert 'data-name="Inhibition arrow"' in svg and 'data-name="Curved arrow"' in svg
    im = Image.open(io.BytesIO(render([dict(arrow, head="tbar", width=3, stroke="#FF0000")], "png")))
    assert close(pixel(im, 80, 43.2), (255, 0, 0)) and close(pixel(im, 129.6, 43.2 + 5), (255, 0, 0))    # shaft and bar
    assert close(pixel(im, 100, 43.2 + 5), (255, 255, 255))


# ------------------------------------------------------------------------ text
def test_markup_and_text_layout():
    assert elements.parse_markup("Ca^{2+} and H_{2}O") == [("Ca", 0), ("2+", 1), (" and H", 0), ("2", -1), ("O", 0)]
    assert elements.parse_markup("a^b {c}") == [("a^b {c}", 0)]
    e, = elements.resolve(figure([TEXTS[0]]), W)
    assert e["font"] == "Inter" and len(e["lines"]) == 2 and e["label"] == "IFN-γ → Ca2+ in H2O second line"
    first = e["lines"][0]
    assert [r["script"] for r in first["runs"]] == [0, 1, 0, -1, 0]
    assert first["runs"][1]["size"] == pytest.approx(6.5) and first["runs"][1]["dy"] < 0 < first["runs"][3]["dy"]
    assert first["x"] == pytest.approx(216 - first["w"] / 2)                               # centred on x
    assert e["lines"][1]["baseline"] - first["baseline"] == pytest.approx(12.0)             # size × line spacing
    assert e["pivot"] == pytest.approx((216, 0.05 * U + 12))
    unknown, = elements.resolve(figure([dict(TEXTS[0], font="No Such Font")]), W)
    assert unknown["font"] == elements.families()[0]
    assert elements.resolve(figure([{"kind": "text", "text": "  "}]), W) == []              # empty text draws nothing


def test_characters_a_font_lacks_are_set_in_a_similar_font():
    from matplotlib.ft2font import FT2Font
    lacking = next((f for f in elements.families() if ord("γ") not in FT2Font(elements.font_file(f)).get_charmap()), None)
    if lacking is None:
        pytest.skip("every installed family has Greek letters")
    assert elements.split_by_font("no greek", lacking, False, False) == [("no greek", lacking, elements.font_file(lacking))]
    parts = elements.split_by_font("IFN-γ and α", lacking, False, False)
    assert [p[0] for p in parts] == ["IFN-", "γ", " and ", "α"] and parts[1][1] != lacking and parts[0][1] == lacking
    assert ord("γ") in FT2Font(parts[1][2]).get_charmap()
    el = {"kind": "text", "x": 0.1, "y": 0.1, "text": "IFN-γ", "font": lacking, "size": 12}
    svg = render([el]).decode()
    assert f'<text font-family="{lacking}, ' in svg and re.search(rf'IFN-<tspan font-family="{parts[1][1]}, [a-z-]+">γ</tspan>', svg)
    pypdf = pytest.importorskip("pypdf")
    page = pypdf.PdfReader(io.BytesIO(render([el], "pdf"))).pages[0]
    names = " ".join(str(f.get_object().get("/BaseFont")) for f in page["/Resources"]["/Font"].values())
    assert "LastResort" not in names and parts[1][1].replace(" ", "") in names and "γ" in page.extract_text()
    pptx = pytest.importorskip("pptx")
    r = client.post("/api/export/layout", json={"layout": figure([el]), "format": "pptx", "dpi": 100})
    run, = pptx.Presentation(io.BytesIO(r.content)).slides[0].shapes[0].text_frame.paragraphs[0].runs
    assert run.text == "IFN-γ" and run.font.name == lacking                                 # one run, the chosen font


def test_text_is_real_text_with_its_font_in_svg():
    svg = render(TEXTS).decode()
    assert '<text font-family="Inter, sans-serif" font-size="10.00" fill="#111111" text-anchor="middle"' in svg
    assert 'font-family="DejaVu Serif, serif" font-size="12.00" font-style="italic" fill="#AA0000" text-anchor="start"' in svg
    assert 'font-family="Liberation Mono, monospace" font-size="9.00" font-weight="700"' in svg
    assert re.search(r'<tspan x="216.000" y="[\d.]+">IFN-γ → Ca<tspan dy="-3.60" font-size="6.50">2\+</tspan><tspan dy="3.60"> in H</tspan>'
                     r'<tspan dy="1.40" font-size="6.50">2</tspan><tspan dy="-1.40">O</tspan></tspan>', svg)
    assert "second line" in svg
    assert re.search(r'data-kind="text" data-name="Mono" transform="rotate\(90.000 345.600 [\d.]+\)"><rect [^>]*fill="#FFFFCC" stroke="#333333"', svg)
    escaped = render([{"kind": "text", "x": 0.1, "y": 0.1, "text": 'a < b & "c"'}]).decode()
    assert "a &lt; b &amp; \"c\"" in escaped and 'data-name="a &lt; b &amp; &quot;c&quot;"' in escaped


def test_text_fonts_in_pdf_and_text_can_be_extracted():
    pypdf = pytest.importorskip("pypdf")
    pdf = render(TEXTS, "pdf")
    page = pypdf.PdfReader(io.BytesIO(pdf)).pages[0]
    assert float(page.mediabox.width) == pytest.approx(432, abs=0.01) and float(page.mediabox.height) == pytest.approx(216, abs=0.01)
    text = page.extract_text()
    for t in ("IFN-γ → Ca", "second line", "Serif label", "Mono"):
        assert t in text, (t, text)
    fonts = {str(f.get_object().get("/BaseFont")) for f in page["/Resources"]["/Font"].values()}
    joined = " ".join(fonts)
    assert "Inter" in joined and "DejaVuSerif-Italic" in joined and "LiberationMono-Bold" in joined, fonts
    assert not list(page.images)                                                             # nothing was rasterised


def test_text_in_pixels_rotation_and_background():
    big = {"kind": "text", "x": 0.5, "y": 0.2, "text": "MMMM", "font": "Liberation Sans", "size": 30, "bold": True, "align": "center",
           "color": "#0000FF", "background": "#FFFF00", "padding": 4}
    im = np.asarray(Image.open(io.BytesIO(render([big], "png"))).convert("RGB")).astype(int)
    blue = (im[..., 2] > 200) & (im[..., 0] < 80) & (im[..., 1] < 80)
    yellow = (im[..., 0] > 200) & (im[..., 1] > 200) & (im[..., 2] < 80)
    ys, xs = np.nonzero(blue | yellow)
    assert blue.sum() > 500 and yellow.sum() > 500
    wide, tall = xs.max() - xs.min(), ys.max() - ys.min()
    assert wide > 2 * tall and abs((xs.min() + xs.max()) / 2 - 300) < 3                     # centred on x = 0.5
    turned = np.asarray(Image.open(io.BytesIO(render([dict(big, rotation=90)], "png"))).convert("RGB")).astype(int)
    tb = ((turned[..., 2] > 200) & (turned[..., 0] < 80)) | ((turned[..., 0] > 200) & (turned[..., 1] > 200) & (turned[..., 2] < 80))
    ys2, xs2 = np.nonzero(tb)
    assert ys2.max() - ys2.min() == pytest.approx(wide, abs=3) and xs2.max() - xs2.min() == pytest.approx(tall, abs=3)
    assert (xs2.min() + xs2.max()) / 2 == pytest.approx(300, abs=3)                         # turned about its middle
    tiff = Image.open(io.BytesIO(render([big], "tiff")))
    assert tiff.size == (600, 300) and tiff.convert("RGB").getpixel((300, 140)) != (255, 255, 255)


# ----------------------------------------------------------------------- icons
STAR = {"kind": "icon", "icon": "sym_star", "x": 0.25, "y": 0.125, "w": 0.125}              # 54 pt wide at (108, 54)


def test_icon_is_inlined_as_vector_and_recoloured_in_svg():
    default = icons.get("sym_star")["colors"]["fill"]
    svg = render([STAR]).decode()
    assert f'data-kind="icon" data-name="Star" data-icon="sym_star" transform="translate(135.000 81.000) scale(0.54000 0.54000) translate(-50.000 -50.000)"' in svg
    assert "<polygon points=" in svg and default in svg and "<image" not in svg and "{{" not in svg
    red = render([dict(STAR, colors={"fill": "#ff0000", "bogus": "#00FF00"}, rotation=45, flip_h=True, opacity=0.5)]).decode()
    assert "#FF0000" in red and default not in red and "#00FF00" not in red
    assert "rotate(45.000) scale(-0.54000 0.54000)" in red and 'opacity="0.5"' in red


def test_icon_colours_in_png_and_pdf():
    pytest.importorskip("cairosvg")
    plain = Image.open(io.BytesIO(render([STAR], "png")))
    red = Image.open(io.BytesIO(render([dict(STAR, colors={"fill": "#FF0000"})], "png")))
    centre = (135, 83)
    assert close(pixel(red, *centre), (255, 0, 0)) and not close(pixel(plain, *centre), (255, 0, 0))
    assert close(pixel(red, 105, 60), (255, 255, 255))                                      # outside the star
    pypdf = pytest.importorskip("pypdf")
    pdf = render([dict(STAR, colors={"fill": "#FF0000"})], "pdf")
    page = pypdf.PdfReader(io.BytesIO(pdf)).pages[0]
    assert not list(page.images)                                                             # vector, not a picture
    pdfium = pytest.importorskip("pypdfium2")
    shown = pdfium.PdfDocument(pdf)[0].render(scale=100 / 72).to_pil()
    assert shown.size == (600, 300) and close(pixel(shown, *centre), (255, 0, 0))


def test_free_image_element():
    img = {"kind": "image", "src": _png_url("#00AA00"), "x": 0.5, "y": 0.25, "w": 0.2, "name": "Logo"}        # 86.4 × 43.2 pt
    svg = render([img]).decode()
    assert 'data-kind="image" data-name="Logo"' in svg and '<image width="86.400" height="43.200"' in svg and "data:image/png;base64," in svg
    im = Image.open(io.BytesIO(render([img], "png")))
    assert close(pixel(im, 259, 129), (0, 170, 0)) and close(pixel(im, 259, 165), (255, 255, 255))
    with pytest.raises(AnalysisError, match="Element 1: .*data URL"):
        render([dict(img, src="nope")])
    # a JPEG, and a PNG that cairo's own reader refuses although the image import accepted it
    buf = io.BytesIO()
    Image.new("RGB", (40, 20), "#00AA00").save(buf, "JPEG", quality=95)
    jpeg = dict(img, src="data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("ascii"))
    assert "data:image/jpeg;base64," in render([jpeg]).decode()
    odd = dict(img, src="data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAABAAAAAICAIAAAB/FOjAAAAAHElEQVR4nGNkYPjPQApgIkn1qIZRDUNKAwMDAwBvjAEPOCEpWQAAAABJRU5ErkJggg==")
    for el, colour in ((jpeg, (0, 170, 0)), (odd, (0, 0, 255))):
        assert close(pixel(Image.open(io.BytesIO(render([el], "png"))), 259, 129), colour)
        pytest.importorskip("pypdf")
        shown = pytest.importorskip("pypdfium2").PdfDocument(render([el], "pdf"))[0].render(scale=100 / 72).to_pil()
        assert close(pixel(shown, 259, 129), colour)


# --------------------------------------------------------------------- z-order
def test_elements_are_drawn_in_order_above_panels_and_labels():
    under = dict(RECT, fill="#FF0000", stroke="#FF0000")
    over = dict(RECT, x=0.3, fill="#0000FF", stroke="#0000FF")
    svg = render([under, over], panels=[{"graph": BAR, "data": WIDE}, {"kind": "blank"}]).decode()
    first, second = svg.index('fill="#FF0000" stroke="#FF0000"'), svg.index('fill="#0000FF" stroke="#0000FF"')
    assert second > first > svg.rindex(">A</text>") > svg.index("<svg")                     # after the panel and its letter
    for fmt in ("png", "pdf"):
        data = render([under, over], fmt)
        im = Image.open(io.BytesIO(data)) if fmt == "png" else pytest.importorskip("pypdfium2").PdfDocument(data)[0].render(scale=100 / 72).to_pil()
        assert close(pixel(im, 170, 81), (0, 0, 255)) and close(pixel(im, 115, 81), (255, 0, 0)), fmt
        flipped = render([over, under], fmt)
        im = Image.open(io.BytesIO(flipped)) if fmt == "png" else pytest.importorskip("pypdfium2").PdfDocument(flipped)[0].render(scale=100 / 72).to_pil()
        assert close(pixel(im, 170, 81), (255, 0, 0)), fmt
    # text between two shapes keeps its place in the order
    label = {"kind": "text", "x": 0.3, "y": 0.13, "text": "█████", "size": 30, "color": "#00FF00", "font": "DejaVu Sans"}
    a = Image.open(io.BytesIO(render([under, label, dict(over, x=0.45)], "png")))
    assert close(pixel(a, 150, 81), (0, 255, 0)) and close(pixel(a, 200, 81), (0, 0, 255))
    b = Image.open(io.BytesIO(render([label, under], "png")))
    assert close(pixel(b, 150, 81), (255, 0, 0))


def test_opacity_and_fill_opacity():
    im = Image.open(io.BytesIO(render([dict(RECT, stroke="#FF0000", fill_opacity=0.5)], "png")))
    assert close(pixel(im, 162, 81), (255, 128, 128), 12)
    im = Image.open(io.BytesIO(render([dict(RECT, stroke="#FF0000", opacity=0.5)], "png", transparent=True)))
    assert im.mode == "RGBA" and 110 < im.getpixel((225, 112))[3] < 145 and im.getpixel((10, 10))[3] == 0


# ------------------------------------------------------------------ PowerPoint
def test_pptx_objects_are_separate_named_and_editable():
    pptx = pytest.importorskip("pptx")
    from pptx.enum.shapes import MSO_SHAPE_TYPE
    els = [RECT, dict(STAR, colors={"fill": "#FF0000"}, rotation=30),
           {"kind": "shape", "shape": "arrow", "x": 0.1, "y": 0.4, "x2": 0.3, "y2": 0.4},
           {"kind": "shape", "shape": "arrow", "x": 0.1, "y": 0.45, "x2": 0.3, "y2": 0.45, "head": "tbar"},
           {"kind": "shape", "shape": "curve", "x": 0.5, "y": 0.4, "x2": 0.7, "y2": 0.4, "bend": 0.2, "head": "triangle", "tail": "circle", "dash": "dashed"},
           {"kind": "shape", "shape": "ellipse", "x": 0.6, "y": 0.1, "w": 0.1, "h": 0.05, "fill": "#00FF00", "fill_opacity": 0.4, "rotation": 15},
           {"kind": "shape", "shape": "brace", "x": 0.9, "y": 0.1, "w": 0.02, "h": 0.2, "flip_h": True},
           {"kind": "image", "src": _png_url(), "x": 0.8, "y": 0.4, "w": 0.1, "name": "Logo"}, *TEXTS]
    r = client.post("/api/export/layout", json={"layout": figure(els), "format": "pptx", "dpi": 100, "name": "Fig", "options": {"slide": "figure"}})
    assert r.status_code == 200, r.text[:300]
    prs = pptx.Presentation(io.BytesIO(r.content))
    shapes = {s.name: s for s in prs.slides[0].shapes}
    assert list(shapes) == ["Rectangle 1", "Icon 2: Star", "Arrow 3", "Inhibition arrow 4", "Curved arrow 5", "Ellipse 6", "Brace 7", "Image 8: Logo",
                            "Text 9: IFN-γ → Ca2+ in H2O second line", "Text 10: Serif label", "Text 11: Mono"]
    emu = 914400
    rect = shapes["Rectangle 1"]
    assert rect.shape_type == MSO_SHAPE_TYPE.AUTO_SHAPE and str(rect.fill.fore_color.rgb) == "FF0000" and str(rect.line.color.rgb) == "0000FF"
    assert (rect.left / emu, rect.top / emu, rect.width / emu, rect.height / emu) == pytest.approx((1.5, 0.75, 1.5, 0.75), abs=0.01)
    icon = shapes["Icon 2: Star"]
    assert icon.shape_type == MSO_SHAPE_TYPE.PICTURE and icon.rotation == pytest.approx(30)
    assert icon.width / emu == pytest.approx(0.75, abs=0.01)
    png = Image.open(io.BytesIO(icon.image.blob)).convert("RGBA")
    assert close(png.getpixel((png.width // 2, png.height // 2))[:3], (255, 0, 0)) and png.getpixel((2, 2))[3] == 0
    xml = icon._element.xml
    assert "svgBlip" in xml                                                                  # the drawing itself travels along
    z = zipfile.ZipFile(io.BytesIO(r.content))
    svgs = [n for n in z.namelist() if n.endswith(".svg")]
    assert len(svgs) == 1 and b"#FF0000" in z.read(svgs[0]) and b"<polygon" in z.read(svgs[0])
    assert b'image/svg+xml' in z.read("[Content_Types].xml")
    arrow = shapes["Arrow 3"]
    assert arrow.shape_type == MSO_SHAPE_TYPE.LINE and 'tailEnd type="triangle"' in arrow._element.xml
    inhibit = shapes["Inhibition arrow 4"]
    assert inhibit.shape_type == MSO_SHAPE_TYPE.GROUP and [s.name for s in inhibit.shapes] == ["Inhibition arrow 4 line", "Inhibition arrow 4 bar"]
    curve = shapes["Curved arrow 5"]._element.xml
    assert "custGeom" in curve and 'headEnd type="oval"' in curve and 'tailEnd type="triangle"' in curve and "prstDash" in curve
    ell = shapes["Ellipse 6"]
    assert ell.rotation == pytest.approx(15) and '<a:alpha val="40000"/>' in ell._element.xml
    assert 'prst="leftBrace"' in shapes["Brace 7"]._element.xml and 'flipH="1"' in shapes["Brace 7"]._element.xml
    assert shapes["Image 8: Logo"].shape_type == MSO_SHAPE_TYPE.PICTURE
    t = shapes["Text 9: IFN-γ → Ca2+ in H2O second line"]
    assert t.has_text_frame and [p.text for p in t.text_frame.paragraphs] == ["IFN-γ → Ca2+ in H2O", "second line"]
    runs = t.text_frame.paragraphs[0].runs
    assert {r.font.name for r in runs} == {"Inter"} and runs[0].font.size.pt == pytest.approx(10)
    assert [r._r.get_or_add_rPr().get("baseline") for r in runs] == [None, "30000", None, "-25000", None]
    serif = shapes["Text 10: Serif label"].text_frame.paragraphs[0].runs[0]
    assert serif.font.name == "DejaVu Serif" and serif.font.italic and str(serif.font.color.rgb) == "AA0000"
    mono = shapes["Text 11: Mono"]
    assert mono.rotation == pytest.approx(90) and mono.text_frame.paragraphs[0].runs[0].font.name == "Liberation Mono"
    assert str(mono.fill.fore_color.rgb) == "FFFFCC"
    assert "Free elements" in prs.slides[0].notes_slide.notes_text_frame.text


# ----------------------------------------------------------------- API, bundle
def test_api_export_and_bundle_carry_elements():
    spec = figure([dict(STAR, colors={"fill": "#FF0000"}), TEXTS[1]])
    r = client.post("/api/layouts/render", json={"layout": spec})
    assert r.json()["status"] == "ok" and 'data-icon="sym_star"' in r.json()["svg"] and "Serif label" in r.json()["svg"]
    r = client.post("/api/layouts/export", json={"layout": spec, "format": "png", "dpi": 100})
    assert r.status_code == 200 and close(pixel(Image.open(io.BytesIO(r.content)), 135, 83), (255, 0, 0))
    body = {"name": "Paper", "layouts": [{"name": "Figure 1", "layout": spec}], "options": {"image_format": "svg", "dpi": 100}}
    r = client.post("/api/export/bundle", json=body)
    assert r.status_code == 200, r.text[:300]
    z = zipfile.ZipFile(io.BytesIO(r.content))
    assert b'data-icon="sym_star"' in z.read("figures/Figure 1.svg")
    check = client.post("/api/layouts/check", json={"layout": spec})
    assert check.json()["status"] == "ok" and [e["kind"] for e in check.json()["report"]["elements"]] == ["icon", "text"]


def test_fonts_api():
    fonts = client.get("/api/fonts").json()["fonts"]
    ids = [f["id"] for f in fonts]
    assert ids == elements.families() and "DejaVu Sans" in ids and all(f["label"] for f in fonts)
    r = client.get("/api/fonts/file", params={"family": ids[0], "bold": "true"})
    assert r.status_code == 200 and r.headers["content-type"].startswith("font/") and len(r.content) > 10000
    assert client.get("/api/fonts/file", params={"family": "../../etc/passwd"}).status_code == 404


@pytest.mark.parametrize("els, message", [
    ([{"kind": "icon", "icon": "no_such_icon"}], "Element 1: There is no icon"),
    ([RECT, {"kind": "sticker"}], "Element 2: unknown kind"),
    ([{"kind": "shape", "shape": "blob"}], "Element 1: unknown shape"),
    (["text"], "Element 1: it is not an element"),
    ({"kind": "text"}, "must be a list"),
    ([RECT] * 401, "at most 400"),
])
def test_bad_elements_are_friendly_errors(els, message):
    r = client.post("/api/layouts/render", json={"layout": figure(els)})
    assert r.json()["status"] == "error" and message in r.json()["message"], r.json()
    assert client.post("/api/layouts/export", json={"layout": figure(els), "format": "png"}).status_code == 400


def test_numbers_are_clamped_not_fatal():
    e, = elements.resolve(figure([{"kind": "shape", "shape": "rect", "x": "abc", "y": float("nan"), "w": 1e9, "h": -5, "width": 9999,
                                   "stroke": "url(#x)", "fill": "<script>", "rotation": 725, "opacity": 7}]), W)
    assert e["stroke"] == "#111111" and e["fill"] is None and e["width"] == 40 and e["rotation"] == 5 and e["opacity"] == 1
    assert math.isfinite(e["x"]) and math.isfinite(e["y"]) and e["w"] == 10 * U
    assert b"script" not in render([{"kind": "shape", "shape": "rect", "fill": "<script>", "stroke": '"><script>'}])


# ------------------------------------------------------------ wrapping to a width
PARA = ("Interferon-γ binds its receptor and activates JAK1 and JAK2, which phosphorylate STAT1^{P} so that it "
        "moves into the nucleus.\nSecond paragraph: Ca^{2+} in H_{2}O.")
WRAP_CASES = [("Inter", 9, False, False, 0.30), ("DejaVu Serif", 10, False, True, 0.42), ("Liberation Mono", 8, True, False, 0.25),
              ("Liberation Sans", 12, True, True, 0.5), ("DejaVu Sans", 7, False, False, 0.2)]


def _wrapped(font, size, bold, italic, w, **more):
    return {"kind": "text", "x": 0.05, "y": 0.05, "text": PARA, "font": font, "size": size, "bold": bold, "italic": italic, "w": w, **more}


def _plain(raw: str) -> str:
    return re.sub(r"[\^_]\{([^{}]*)\}", r"\1", raw)


def _svg_lines(svg: str) -> list[str]:
    body = re.search(r'<g data-role="element" data-kind="text".*?</text></g>', svg, re.S).group(0)
    lines = re.findall(r'<tspan x="[^"]+" y="[^"]+">(.*?)</tspan>(?=<tspan x=|</text>)', body, re.S)
    return [re.sub(r"<[^>]+>", "", ln).replace("&amp;", "&") for ln in lines]


def _pdf_lines(pdf: bytes) -> list[str]:
    """The text of a PDF page grouped into lines by its baseline (the runs of a line are placed one by one)."""
    from pypdf import PdfReader
    rows: dict[float, list[tuple[float, str]]] = {}

    def visit(text, cm, tm, font, size):
        if text.strip():
            x, y = tm[4] * cm[0] + tm[5] * cm[2] + cm[4], tm[4] * cm[1] + tm[5] * cm[3] + cm[5]
            key = next((k for k in rows if abs(k - y) < 4.5), y)        # super- and subscripts sit a little off the baseline
            rows.setdefault(key, []).append((x, text))
    PdfReader(io.BytesIO(pdf)).pages[0].extract_text(visitor_text=visit)
    return ["".join(t for _, t in sorted(parts)).strip() for _y, parts in sorted(rows.items(), reverse=True)]


@pytest.mark.parametrize("font, size, bold, italic, w", WRAP_CASES)
def test_wrapped_text_breaks_at_the_same_words_everywhere(font, size, bold, italic, w):
    pytest.importorskip("pypdf")
    el = _wrapped(font, size, bold, italic, w)
    e, = elements.resolve(figure([el]), W)
    raws = [ln["raw"] for ln in e["lines"]]
    want = [_plain(r) for r in raws]
    assert len(raws) > 3 and e["wrap"] == pytest.approx(w * U, abs=0.01)
    # every line fits, and the next word would not have fitted
    assert all(ln["w"] <= e["wrap"] + 0.02 for ln in e["lines"])
    for a, b in zip(e["lines"], e["lines"][1:]):
        if b["soft"]:
            longer = a["raw"] + " " + b["raw"].split(" ")[0]
            assert elements._line_runs(longer, e["font"], e["size"], bold, italic)[1] > e["wrap"]
    assert [ln["soft"] for ln in e["lines"]].count(False) == 2 and " ".join(raws).replace("nucleus. Second", "nucleus.\nSecond") == PARA
    # the block is as wide as asked and as tall as its lines
    assert e["box"][2] == pytest.approx(w * U, abs=0.01) and e["box"][3] == pytest.approx(len(raws) * size * 1.2)
    # the preview asks the server for exactly these lines
    r = client.post("/api/elements/wrap", json={"items": [{"text": PARA, "font": font, "size": size, "bold": bold, "italic": italic, "w": w, "page_width": W}]})
    assert r.json() == {"status": "ok", "lines": [raws]}
    # SVG, PDF: one line per line, the same words
    assert _svg_lines(render([el]).decode()) == want
    assert [re.sub(r"\s+", " ", ln) for ln in _pdf_lines(render([el], "pdf"))] == want
    # pixels: ink in every line's band and none below the last line
    im = np.asarray(Image.open(io.BytesIO(render([el], "png", 200))).convert("L"))
    k = 200 / 72
    for ln in e["lines"]:
        assert im[round((ln["baseline"] - size * 0.75) * k):round((ln["baseline"] + size * 0.25) * k)].min() < 128
    assert im[round((e["box"][1] + e["box"][3] + 2) * k):].min() > 200
    assert im[:, round((e["box"][0] + e["box"][2] + 1.5) * k):].min() > 200                 # nothing right of the block


def test_wrapped_text_in_powerpoint_is_one_wrapping_box_of_that_width():
    pptx = pytest.importorskip("pptx")
    from pptx.enum.text import MSO_ANCHOR
    el = _wrapped("Inter", 9, False, False, 0.3)
    spec = figure([el, dict(el, y=0.3, w=None)])
    r = client.post("/api/export/layout", json={"layout": spec, "format": "pptx", "dpi": 100, "name": "Fig", "options": {"slide": "figure"}})
    assert r.status_code == 200, r.text[:300]
    prs = pptx.Presentation(io.BytesIO(r.content))
    wrapped, typed = [s for s in prs.slides[0].shapes if s.has_text_frame]
    e, plain = elements.resolve(spec, W)
    # the paragraphs are the typed ones (PowerPoint re-flows them), in a box of the element's width, anchored at the top
    assert [p.text for p in wrapped.text_frame.paragraphs] == [_plain(p) for p in PARA.split("\n")]
    assert wrapped.text_frame.word_wrap is True and wrapped.text_frame.vertical_anchor == MSO_ANCHOR.TOP
    assert wrapped.width / 914400 == pytest.approx(0.3 * W, abs=0.01) and wrapped.height / 914400 == pytest.approx(e["box"][3] / 72, abs=0.01)
    assert wrapped.left / 914400 == pytest.approx(0.05 * W, abs=0.01) and wrapped.top / 914400 == pytest.approx(0.05 * W, abs=0.01)
    assert [r._r.get_or_add_rPr().get("baseline") for r in wrapped.text_frame.paragraphs[0].runs].count("30000") == 1
    # without a width nothing changed: no wrapping, one paragraph per typed line
    assert typed.text_frame.word_wrap is False and len(typed.text_frame.paragraphs) == 2 and plain["wrap"] is None
    assert "wrapping text box" in prs.slides[0].notes_slide.notes_text_frame.text


def test_text_without_a_width_is_unchanged_and_wrapping_details():
    base = {"kind": "text", "x": 0.1, "y": 0.1, "text": "one two   three\nfour", "font": "Inter", "size": 10}
    plain = render([base])
    for nothing in (None, 0, "", -1, "x", float("nan")):
        assert render([dict(base, w=nothing)]) == plain
    e, = elements.resolve(figure([base]), W)
    assert [ln["raw"] for ln in e["lines"]] == ["one two   three", "four"] and e["wrap"] is None
    # explicit new lines still break; spaces inside a line are kept, the ones at a break are dropped
    wide, = elements.resolve(figure([dict(base, w=0.9)]), W)
    assert [ln["raw"] for ln in wide["lines"]] == ["one two   three", "four"]
    narrow, = elements.resolve(figure([dict(base, w=0.1)]), W)
    assert [ln["raw"] for ln in narrow["lines"]] == ["one two", "three", "four"] and [ln["soft"] for ln in narrow["lines"]] == [False, True, False]
    # a word wider than the block is not cut, and a ^{…} group is never split
    tiny, = elements.resolve(figure([dict(base, text="Supercalifragilistic x^{a b c} y", w=0.02)]), W)
    assert [ln["raw"] for ln in tiny["lines"]] == ["Supercalifragilistic", "x^{a b c}", "y"]
    # alignment: the block keeps its width; lines are set inside it
    for align, left in (("left", 0.5), ("center", 0.4), ("right", 0.3)):
        a, = elements.resolve(figure([dict(base, x=0.5, w=0.2, align=align)]), W)
        assert a["box"][0] == pytest.approx(left * U) and a["box"][2] == pytest.approx(0.2 * U)
        assert all(a["box"][0] - 0.01 <= ln["x"] and ln["x"] + ln["w"] <= a["box"][0] + a["box"][2] + 0.01 for ln in a["lines"])
    # vertical alignment stays at the top: more lines grow downwards
    assert narrow["lines"][0]["baseline"] == e["lines"][0]["baseline"]
    assert client.post("/api/elements/wrap", json={"items": [{"text": "a b", "font": "Inter", "size": 10}]}).json()["lines"] == [["a b"]]
    assert client.post("/api/elements/wrap", json={"items": ["x"]}).status_code == 422
    assert client.post("/api/elements/wrap", json={"items": [{"text": "a"}] * 401}).json()["status"] == "error"


# -------------------------------------------------------- a canvas without panels
def canvas(els, width=183 / 25.4, height=100 / 25.4, **more):
    return {"panels": [], "width": width, "canvas": {"height": height}, "labels": "none", "elements": els, **more}


def test_schematic_canvas_exports_in_every_format_at_its_size():
    pytest.importorskip("pypdf")
    from pypdf import PdfReader
    spec = canvas([RECT, STAR, TEXTS[1], _wrapped("Inter", 9, False, False, 0.3)])
    wpt, hpt = 183 / 25.4 * 72, 100 / 25.4 * 72
    svg = layouts.render_layout(spec, "svg").decode()
    assert f'width="{wpt:.2f}pt" height="{hpt:.2f}pt"' in svg and '<rect width="100%" height="100%" fill="#FFFFFF"/>' in svg
    assert svg.count('data-role="element"') == 4 and "<text x=" not in svg                 # no panel letters, no title
    for fmt in ("png", "tiff"):
        im = Image.open(io.BytesIO(layouts.render_layout(spec, fmt, 150)))
        assert im.size == (round(183 / 25.4 * 150), round(100 / 25.4 * 150)) and im.info["dpi"][0] == pytest.approx(150, abs=0.5)
        assert close(pixel(im, 0.375 * wpt, 0.19 * wpt, 150), (255, 0, 0))                  # the red rectangle, in units of the width
    page = PdfReader(io.BytesIO(layouts.render_layout(spec, "pdf"))).pages[0]
    assert (float(page.mediabox.width), float(page.mediabox.height)) == pytest.approx((wpt, hpt), abs=0.05)
    assert "Serif label" in page.extract_text()
    # an empty canvas is a page too; a figure without panels and without a canvas is still refused
    assert Image.open(io.BytesIO(layouts.render_layout(canvas([]), "png", 72))).size == (round(183 / 25.4 * 72), round(100 / 25.4 * 72))
    with pytest.raises(AnalysisError, match="at least one graph"):
        layouts.render_layout({"panels": [], "width": 7})
    assert client.post("/api/layouts/render", json={"layout": canvas([], height="tall")}).json()["status"] == "error"
    # sizes are clamped, not fatal
    assert 'height="28.80pt"' in layouts.render_layout(canvas([], height=0.01), "svg").decode()


def test_schematic_canvas_background_pptx_bundle_and_check():
    pptx = pytest.importorskip("pptx")
    els = [RECT, TEXTS[1]]
    assert b'fill="#EEF2FF"' in layouts.render_layout(canvas(els, background="#EEF2FF"), "svg")
    clear = canvas(els, transparent=True)
    assert b'<rect width="100%"' not in layouts.render_layout(clear, "svg")
    im = Image.open(io.BytesIO(layouts.render_layout(clear, "png", 100)))
    assert im.mode == "RGBA" and im.getpixel((3, 3))[3] == 0 and im.getpixel((round(0.375 * im.width), round(0.19 * im.width)))[3] == 255
    assert Image.open(io.BytesIO(layouts.render_layout(clear, "tiff", 100))).convert("RGB").getpixel((3, 3)) == (255, 255, 255)
    tinted = Image.open(io.BytesIO(layouts.render_layout(canvas(els, background="#EEF2FF"), "png", 100))).convert("RGB")
    assert tinted.getpixel((3, 3)) == (0xEE, 0xF2, 0xFF)
    spec = canvas(els)
    r = client.post("/api/export/layout", json={"layout": spec, "format": "pptx", "dpi": 100, "name": "Scheme", "options": {"slide": "figure"}})
    assert r.status_code == 200, r.text[:300]
    prs = pptx.Presentation(io.BytesIO(r.content))
    assert (prs.slide_width / 914400, prs.slide_height / 914400) == pytest.approx((183 / 25.4, 100 / 25.4), abs=0.01)
    assert [s.name for s in prs.slides[0].shapes] == ["Rectangle 1", "Text 2: Serif label"]
    body = {"name": "Paper", "layouts": [{"name": "Scheme", "layout": spec}], "options": {"image_format": "png", "dpi": 100}}
    r = client.post("/api/export/bundle", json=body)
    assert r.status_code == 200, r.text[:300]
    z = zipfile.ZipFile(io.BytesIO(r.content))
    assert Image.open(io.BytesIO(z.read("figures/Scheme.png"))).size == (round(183 / 25.4 * 100), round(100 / 25.4 * 100))
    rep = client.post("/api/layouts/check", json={"layout": spec}).json()["report"]
    assert rep["panels"] == [] and (rep["width_mm"], rep["height_mm"]) == (183.0, 100.0) and rep["smallest_text_pt"] == 12
