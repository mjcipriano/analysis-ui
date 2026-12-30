"""Complete figures: image, text and blank panels in figure layouts (SVG,
PNG/TIFF, vector PDF, PowerPoint, bundle), image import, figure checks,
annotations on images, blot marker and lane labels, and PDF pages as images."""
from __future__ import annotations

import base64
import io
import re
import zipfile

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from analysis_ui import figures, layouts
from analysis_ui.app import app
from analysis_ui.core.errors import AnalysisError
from analysis_ui.graphs.registry import render_graph

client = TestClient(app)

WIDE = {"columns": [
    {"name": "Control", "type": "continuous", "values": [1, 2, 3, 4, 5.5]},
    {"name": "Drug A", "type": "continuous", "values": [3, 4, 5, 6.5, None]},
]}
BAR = {"type": "column_bar", "options": {"layout": "wide", "columns": ["Control", "Drug A"], "title": "Bars"}}
SMALL = {"type": "column_bar", "options": {"layout": "wide", "columns": ["Control", "Drug A"], "font_size": 4.5,
                                           "font_family": "DejaVu Sans"}}


def data_url(content: bytes, mime: str = "image/png") -> str:
    return f"data:{mime};base64," + base64.b64encode(content).decode("ascii")


def png_bytes(w=400, h=300, fmt="PNG", mode="RGB", **save) -> bytes:
    """A dark-green gradient with a red square in the middle."""
    a = np.zeros((h, w, 3), "uint8")
    a[..., 1] = np.linspace(0, 120, w)[None, :]
    a[h // 3: 2 * h // 3, 3 * w // 8: 5 * w // 8] = (255, 0, 0)
    im = Image.fromarray(a).convert(mode)
    buf = io.BytesIO()
    im.save(buf, fmt, **save)
    return buf.getvalue()


def _white_png() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (60, 40), "#F4F4F4").save(buf, "PNG")
    return buf.getvalue()


PNG = png_bytes()
SVG_FILE = (b'<svg xmlns="http://www.w3.org/2000/svg" width="200" height="100" viewBox="0 0 200 100">'
            b'<rect width="200" height="100" fill="#ffddee"/><circle cx="100" cy="50" r="40" fill="#3366cc"/>'
            b'<text x="100" y="55" text-anchor="middle" font-size="14">Schematic</text></svg>')
BAR_COLOR = "#FF00FF"
IMAGE = {"src": data_url(PNG), "border": True,
         "scale_bar": {"length": 50, "unit": "µm", "pixels_per_unit": 2, "color": BAR_COLOR, "thickness": 3},
         "caption": {"text": "DAPI"}}
FIGURE = {"panels": [
    {"graph": BAR, "data": WIDE},
    {"kind": "image", "image": IMAGE},
    {"kind": "blank"},
    {"kind": "image", "image": {"src": data_url(SVG_FILE, "image/svg+xml"), "background": "#EEEEEE"}},
    {"kind": "text", "text": {"title": "Key", "body": "Bars show mean ± SD.\nScale bar: 50 µm (B).", "size": 8}},
    {"kind": "image", "image": {"src": data_url(PNG), "fit": "cover", "zoom": 2, "offset_x": -1,
                                "caption": {"text": "Merge", "position": "bottom-right"}}},
], "cols": 3, "width": 7.2, "panel_height": 2.2, "title": "Figure 1"}


def geometry(spec=FIGURE):
    panels, width, height, rects, _, _ = layouts._geometry(spec)
    return width, height, rects


def export(spec, fmt, dpi=150, status=200):
    r = client.post("/api/layouts/export", json={"layout": spec, "format": fmt, "dpi": dpi})
    assert r.status_code == status, r.text[:400]
    return r


# ---------------------------------------------------------------- geometry
def test_image_frame_contain_cover_zoom():
    rect = (1.0, 2.0, 3.0, 3.0)
    frame, s, src = figures.image_frame({}, rect, 400, 300)                       # contain: letterboxed, nothing cropped
    assert frame == pytest.approx((1.0, 2.375, 3.0, 2.25)) and s == pytest.approx(3 / 400)
    assert src == pytest.approx((0, 0, 400, 300))
    frame, s, src = figures.image_frame({"fit": "cover"}, rect, 400, 300)         # cover: fills the cell, sides cropped
    assert frame == rect and s == pytest.approx(0.01) and src == pytest.approx((50, 0, 300, 300))
    frame, s, src = figures.image_frame({"zoom": 2, "offset_x": 1, "offset_y": -1}, rect, 400, 300)
    assert frame == pytest.approx((1.0, 2.375, 3.0, 2.25)) and src == pytest.approx((200, 0, 200, 150))
    # out-of-range values are clamped rather than rejected
    assert figures.image_frame({"zoom": 0.1, "offset_x": 9}, rect, 400, 300)[2] == pytest.approx((0, 0, 400, 300))


def test_labels_skip_text_and_blank_panels():
    panels = FIGURE["panels"]
    assert layouts.panel_labels(panels, "A") == ["A", "B", "", "C", "", "D"]
    assert layouts.panel_labels(panels, "none") == [""] * 6
    forced = [dict(panels[4], label=True), dict(panels[1], label=False), panels[0]]
    assert layouts.panel_labels(forced, "a") == ["a", "", "b"]


# --------------------------------------------------------------------- SVG
def test_svg_holds_image_text_and_scale_bar():
    r = client.post("/api/layouts/render", json={"layout": FIGURE}).json()
    assert r["status"] == "ok"
    svg = r["svg"]
    width, height, rects = geometry()
    assert f'width="{width * 72:.2f}pt" height="{height * 72:.2f}pt"' in svg
    assert svg.count('data-role="image"') == 3 and data_url(PNG) in svg and "data:image/svg+xml;base64," in svg
    for text in ("DAPI", "Merge", "50 µm", "Key", "Bars show mean ± SD.", "Scale bar: 50 µm (B)."):
        assert f">{text}</text>" in svg
    # the scale bar: 50 µm × 2 px/µm = 100 px of a 400 px wide picture
    frame, s, _ = figures.image_frame(IMAGE, rects[1], 400, 300)
    bar = re.search(r'<rect data-role="scale bar" x="([\d.]+)" y="([\d.]+)" width="([\d.]+)" height="([\d.]+)" fill="#FF00FF"/>', svg)
    x, y, w, h = (float(v) for v in bar.groups())
    assert w == pytest.approx(100 * s * 72, abs=0.01) and w == pytest.approx(frame[2] * 72 / 4, abs=0.01)
    assert h == pytest.approx(3.0)
    margin = max(4.0, 0.04 * min(frame[2], frame[3]) * 72)
    assert x + w == pytest.approx((frame[0] + frame[2]) * 72 - margin, abs=0.01)           # bottom-right corner
    assert y + h == pytest.approx((frame[1] + frame[3]) * 72 - margin, abs=0.01)
    # the cropped panel (cover, zoom 2, pushed left) shows the left part of the picture
    _, s5, src5 = figures.image_frame(FIGURE["panels"][5]["image"], rects[5], 400, 300)
    assert src5[0] == 0 and src5[2] == pytest.approx(rects[5][2] / s5) and src5[2] < 200
    assert f'viewBox="{src5[0]:.4f} {src5[1]:.4f} {src5[2]:.4f} {src5[3]:.4f}" preserveAspectRatio="none"' in svg
    # labels: A, B, C, D on graph and image panels only; on a dark picture the letter is white and sits on the picture
    labels = re.findall(r'<text x="([\d.]+)" y="([\d.]+)" font-family="[^"]+" font-weight="700" font-size="14\.00" fill="(#\w+)">(\w)</text>', svg)
    assert [(lab, color) for _, _, color, lab in labels] == [("A", "#111111"), ("B", "#FFFFFF"), ("C", "#111111"), ("D", "#FFFFFF")]
    assert (float(labels[1][0]), float(labels[1][1])) == pytest.approx((frame[0] * 72 + 3, frame[1] * 72 + 14 * 0.95), abs=0.01)
    assert float(labels[0][0]) == pytest.approx(rects[0][0] * 72 + 3, abs=0.01)
    # an explicit colour wins, and a light picture keeps the dark letter
    forced = {"panels": [{"kind": "image", "image": {"src": data_url(PNG)}, "label_color": "#00ff00"},
                         {"kind": "image", "image": {"src": data_url(_white_png())}}], "width": 4}
    out = layouts.render_layout(forced, "svg").decode()
    assert 'fill="#00FF00">A</text>' in out and 'fill="#111111">B</text>' in out
    assert "<script" not in svg


def test_graph_only_layout_is_byte_identical_to_the_original_composer():
    """The pre-image-panel implementation, kept here as the reference."""
    def legacy(spec):
        panels, width, height, rects, title, tsize = layouts._geometry(spec)
        style = spec.get("labels") or "A"
        size = min(max(float(spec.get("label_size") or 14), 4.0), 60.0)
        bg = spec.get("background") or "#FFFFFF"
        ink = spec.get("label_color") or "#111111"
        family = "Liberation Sans, Arial, Helvetica, sans-serif"
        parts = []
        for p, rect in zip(panels, rects):
            g = dict(p.get("graph") or {})
            g["options"] = dict(g.get("options") or {}, width=round(rect[2], 4), height=round(rect[3], 4))
            parts.append(render_graph(g, p.get("data"), fmt="svg", dpi=300)[0])
        W, H = width * 72, height * 72
        out = [f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
               f'width="{W:.2f}pt" height="{H:.2f}pt" viewBox="0 0 {W:.2f} {H:.2f}">']
        if not spec.get("transparent"):
            out.append(f'<rect width="100%" height="100%" fill="{bg}"/>')
        if title:
            safe = title.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            out.append(f'<text x="{W / 2:.2f}" y="{tsize * 1.05:.2f}" text-anchor="middle" font-family="{family}" '
                       f'font-weight="700" font-size="{tsize:.2f}" fill="{ink}">{safe}</text>')
        for i, (svg, (rx, ry, rw, rh)) in enumerate(zip(parts, rects)):
            x, y = rx * 72, ry * 72
            out.append(layouts._embed_svg(svg.decode("utf-8"), f"p{i}-", x, y, rw * 72, rh * 72))
            lab = layouts._label(style, i)
            if lab:
                out.append(f'<text x="{x + 3:.2f}" y="{y + size * 0.95:.2f}" font-family="{family}" '
                           f'font-weight="700" font-size="{size:.2f}" fill="{ink}">{lab}</text>')
        out.append("</svg>")
        return "\n".join(out).encode("utf-8")

    old = {"panels": [{"graph": BAR, "data": WIDE}, {"graph": SMALL, "data": WIDE},
                      {"graph": BAR, "data": WIDE, "cell": {"col": 0, "row": 1, "colspan": 2, "rowspan": 1}}],
           "cols": 2, "title": "Fig <1> & more", "labels": "a"}
    assert layouts.render_layout(old, "svg") == legacy(old)
    explicit = dict(old, panels=[dict(p, kind="graph") for p in old["panels"]])
    assert layouts.render_layout(explicit, "svg") == legacy(old)
    plain = {"panels": [{"graph": BAR, "data": WIDE}], "labels": "none", "transparent": True}
    assert layouts.render_layout(plain, "svg") == legacy(plain)


def test_preview_copy_lays_out_like_the_full_image():
    """A smaller copy with the reference size gives the same frame, crop and scale bar."""
    small = png_bytes(100, 75)
    full = {"panels": [{"kind": "image", "image": IMAGE}], "width": 3}
    prev = {"panels": [{"kind": "image", "image": dict(IMAGE, src=data_url(small), px_width=400, px_height=300)}], "width": 3}
    a, b = (layouts.render_layout(s, "svg").decode() for s in (full, prev))
    strip = lambda s: re.sub(r'xlink:href="[^"]+"', "", s)
    assert strip(a) == strip(b) and a != b
    # a reference size with another aspect ratio is ignored
    odd = {"panels": [{"kind": "image", "image": dict(IMAGE, px_width=400, px_height=100)}], "width": 3}
    assert layouts.render_layout(odd, "svg") == layouts.render_layout(full, "svg")


# ------------------------------------------------------------------ raster
def test_png_and_tiff_pixels():
    dpi = 150
    width, height, rects = geometry()
    r = export(FIGURE, "png", dpi)
    page = Image.open(io.BytesIO(r.content)).convert("RGB")
    assert page.size == (round(width * dpi), round(height * dpi))
    a = np.asarray(page).astype(int)
    frame, s, _ = figures.image_frame(IMAGE, rects[1], 400, 300)
    # the red square sits in the middle of the image panel
    cx, cy = round((frame[0] + frame[2] / 2) * dpi), round((frame[1] + frame[3] / 2) * dpi)
    assert tuple(a[cy, cx]) == (255, 0, 0)
    # scale bar: magenta pixels, 100 image px long and 3 pt thick
    mask = (a[..., 0] > 240) & (a[..., 1] < 20) & (a[..., 2] > 240)
    mask[mask.sum(axis=1) < 0.8 * 100 * s * dpi] = False        # drop the (also magenta) label above the bar
    ys, xs = np.nonzero(mask)
    assert xs.max() - xs.min() + 1 == pytest.approx(100 * s * dpi, abs=1.5)
    assert ys.max() - ys.min() + 1 == pytest.approx(3 / 72 * dpi, abs=1.5)
    margin = max(4.0, 0.04 * min(frame[2], frame[3]) * 72) / 72
    assert xs.max() + 1 == pytest.approx((frame[0] + frame[2] - margin) * dpi, abs=1.5)
    # the border is black and the blank panel stays page-coloured
    assert tuple(a[round((frame[1] + frame[3] / 2) * dpi), round(frame[0] * dpi)]) == (0, 0, 0)
    bx, by, bw, bh = rects[2]
    blank = a[round((by + 0.1) * dpi):round((by + bh - 0.1) * dpi), round((bx + 0.1) * dpi):round((bx + bw - 0.1) * dpi)]
    assert (blank == 255).all()
    # the SVG picture was drawn (blue circle) on its grey background
    vx, vy, vw, vh = rects[3]
    assert tuple(a[round((vy + vh / 2 - 0.25) * dpi), round((vx + vw / 2) * dpi)]) == (0x33, 0x66, 0xCC)
    assert tuple(a[round((vy + 0.05) * dpi), round((vx + 0.05) * dpi)]) == (0xEE, 0xEE, 0xEE)
    # text was drawn in the text panel
    tx, ty, tw, th = rects[4]
    text = a[round(ty * dpi):round((ty + th) * dpi), round(tx * dpi):round((tx + tw) * dpi)]
    assert (text.sum(axis=2) < 200).sum() > 100
    # cover + zoom 2 + left: the red square is cut by the right-hand edge of the last panel
    cx0, cy0, cw, ch = rects[5]
    row = a[round((cy0 + ch / 2) * dpi), round(cx0 * dpi):round((cx0 + cw) * dpi)]
    red = (row[:, 0] > 240) & (row[:, 1] < 20) & (row[:, 2] < 20)
    assert red[-3] and not red[: len(red) // 2].any()

    tif = Image.open(io.BytesIO(export(FIGURE, "tiff", 100).content))
    assert tif.format == "TIFF" and tif.size == (round(width * 100), round(height * 100))
    # a transparent PNG keeps transparency outside the panels
    clear = Image.open(io.BytesIO(export(dict(FIGURE, transparent=True), "png", 72).content))
    assert clear.mode == "RGBA" and clear.getpixel((round((bx + bw / 2) * 72), round((by + bh / 2) * 72)))[3] == 0


# --------------------------------------------------------------------- PDF
def test_pdf_is_vector_with_images_and_real_text():
    pypdf = pytest.importorskip("pypdf")
    pytest.importorskip("cairosvg")
    width, height, _ = geometry()
    r = export(FIGURE, "pdf")
    assert r.headers["content-type"] == "application/pdf"
    page = pypdf.PdfReader(io.BytesIO(r.content)).pages[0]
    assert float(page.mediabox.width) == pytest.approx(width * 72, abs=0.01)
    assert float(page.mediabox.height) == pytest.approx(height * 72, abs=0.01)
    sizes = sorted(im.image.size for im in page.images)
    # the two raster panels keep their own pixels: the whole picture, and the visible quarter-width crop
    assert (400, 300) in sizes and len(sizes) == 2
    assert all(w <= 400 and h <= 300 for w, h in sizes)
    text = page.extract_text()
    for t in ("DAPI", "Merge", "50 µm", "Key", "Bars show mean ± SD.", "Scale bar: 50 µm (B).", "Figure 1", "Schematic"):
        assert t in text, t
    assert "Control" in text                                   # the graph panel is still vector text


# -------------------------------------------------------------- PowerPoint
def test_pptx_image_scale_bar_and_text_are_separate_objects():
    pytest.importorskip("pptx")
    from pptx import Presentation
    from pptx.enum.shapes import MSO_SHAPE_TYPE
    r = client.post("/api/export/layout", json={"layout": FIGURE, "format": "pptx", "dpi": 100})
    assert r.status_code == 200, r.text[:300]
    prs = Presentation(io.BytesIO(r.content))
    width, height, rects = geometry()
    assert prs.slide_width == round(width * 914400) and prs.slide_height == round(height * 914400)
    shapes = {s.name: s for s in prs.slides[0].shapes}
    pics = [s for s in prs.slides[0].shapes if s.shape_type == MSO_SHAPE_TYPE.PICTURE]
    assert [p.name for p in pics] == ["Panel A", "Panel B", "Panel C", "Panel D"]
    emu = 914400
    frame, s, _ = figures.image_frame(IMAGE, rects[1], 400, 300)
    b = shapes["Panel B"]
    assert (b.left, b.top, b.width, b.height) == pytest.approx(tuple(v * emu for v in frame), abs=2)
    assert b.image.blob == PNG                                  # the original file, untouched
    assert (b.crop_left, b.crop_right, b.crop_top, b.crop_bottom) == (0, 0, 0, 0)
    d = shapes["Panel D"]                                       # cover + zoom 2, left: three quarters cropped away
    assert (d.left, d.top, d.width, d.height) == pytest.approx(tuple(v * emu for v in rects[5]), abs=2)
    assert d.crop_left == pytest.approx(0, abs=1e-4) and d.crop_right > 0.5 and d.crop_top == pytest.approx(d.crop_bottom, abs=1e-4)
    assert (1 - d.crop_left - d.crop_right) * 400 / ((1 - d.crop_top - d.crop_bottom) * 300) == pytest.approx(rects[5][2] / rects[5][3], rel=1e-3)
    bar = shapes["Scale bar B"]
    assert bar.shape_type == MSO_SHAPE_TYPE.AUTO_SHAPE
    assert bar.width == pytest.approx(100 * s * emu, abs=2) and bar.height == pytest.approx(3 / 72 * emu, abs=2)
    assert str(bar.fill.fore_color.rgb) == "FF00FF"
    assert shapes["Scale bar label B"].text_frame.text == "50 µm"
    assert shapes["Caption B"].text_frame.text == "DAPI" and shapes["Caption D"].text_frame.text == "Merge"
    assert shapes["Border B"].shape_type == MSO_SHAPE_TYPE.AUTO_SHAPE
    assert "Panel C background" in shapes
    key = shapes["Text 5"]
    assert key.shape_type == MSO_SHAPE_TYPE.TEXT_BOX and key.text_frame.word_wrap
    assert [p.text for p in key.text_frame.paragraphs] == ["Key", "Bars show mean ± SD.", "Scale bar: 50 µm (B)."]
    assert key.text_frame.paragraphs[0].runs[0].font.bold and key.text_frame.paragraphs[1].runs[0].font.size.pt == 8
    assert (key.left, key.top, key.width, key.height) == pytest.approx(tuple(v * emu for v in rects[4]), abs=2)
    labels = sorted(s.text_frame.text for n, s in shapes.items() if n.startswith("Label "))
    assert labels == ["A", "B", "C", "D"]
    notes = prs.slides[0].notes_slide.notes_text_frame.text
    assert "Panel B: image" in notes and "Panel 5: text box" in notes


def test_bundle_includes_figures_with_images():
    pytest.importorskip("pptx")
    body = {"name": "Paper", "graphs": [{"name": "Bars", "graph": BAR, "data": WIDE}],
            "layouts": [{"name": "Figure 1", "layout": FIGURE}],
            "options": {"image_format": "png", "dpi": 100}}
    r = client.post("/api/export/bundle", json=body)
    assert r.status_code == 200, r.text[:300]
    z = zipfile.ZipFile(io.BytesIO(r.content))
    names = z.namelist()
    assert "figures/Figure 1.png" in names and "slides/Graphs.pptx" in names
    readme = z.read("README.txt").decode("utf-8-sig")
    assert "SKIPPED" not in readme and "6 panel(s)" in readme
    assert Image.open(io.BytesIO(z.read("figures/Figure 1.png"))).size[0] == 720
    from pptx import Presentation
    prs = Presentation(io.BytesIO(z.read("slides/Graphs.pptx")))
    assert any(s.name == "Scale bar B" for s in prs.slides[1].shapes)


# ------------------------------------------------------------------ errors
@pytest.mark.parametrize("image, message", [
    ({"src": "data:image/png;base64,AAAA"}, "not an image"),
    ({"src": "not a data url"}, "data URL"),
    ({}, "image is missing"),
    ({"src": data_url(b"%PDF-1.4 fake", "application/pdf")}, "could not be read as a PDF"),
    (dict(IMAGE, scale_bar={"length": 500, "unit": "µm", "pixels_per_unit": 2}), "wider than the visible part"),
    (dict(IMAGE, scale_bar={"length": 50, "pixels_per_unit": 0}), "calibration"),
])
def test_bad_image_panels_are_friendly_errors(image, message):
    spec = {"panels": [{"graph": BAR, "data": WIDE}, {"kind": "image", "image": image}]}
    for fmt in ("svg", "png", "pdf"):
        r = export(spec, fmt, 72, status=400).json()
        assert r["status"] == "error" and r["message"].startswith("Panel 2: ") and message in r["message"], r
    r = client.post("/api/layouts/render", json={"layout": spec}).json()
    assert r["status"] == "error" and message in r["message"]
    r = client.post("/api/export/layout", json={"layout": spec, "format": "pptx"})
    assert r.status_code == 400 and message in r.json()["message"]


def test_unknown_kind_and_empty_layout():
    with pytest.raises(AnalysisError, match="Unknown panel kind"):
        layouts.render_layout({"panels": [{"kind": "video"}]}, "svg")
    with pytest.raises(AnalysisError, match="at least one graph"):
        layouts.render_layout({"panels": []}, "svg")
    # a figure without any graph is fine
    svg = layouts.render_layout({"panels": [{"kind": "text", "text": {"body": "a < b & c"}}, {"kind": "blank"}]}, "svg").decode()
    assert "a &lt; b &amp; c" in svg


# ------------------------------------------------------------------ import
def upload(name, content, status=200):
    r = client.post("/api/layouts/image", files={"file": (name, content, "application/octet-stream")})
    assert r.status_code == status, r.text[:300]
    return r.json()


def test_import_keeps_small_png_and_jpeg_untouched():
    out = upload("cells.png", PNG)["image"]
    assert out["src"] == data_url(PNG) and (out["width"], out["height"]) == (400, 300)
    assert not out["downscaled"] and out["preview"] is None and out["notes"] == [] and not out["vector"]
    jpg = png_bytes(fmt="JPEG", quality=90)
    out = upload("cells.jpg", jpg)["image"]
    assert out["src"] == data_url(jpg, "image/jpeg") and out["format"] == "jpeg"


def test_import_downscales_very_large_images():
    big = png_bytes(5000, 2500)
    out = upload("big.png", big)["image"]
    assert out["downscaled"] and (out["width"], out["height"]) == (4000, 2000)
    assert (out["original_width"], out["original_height"]) == (5000, 2500)
    assert "5000 × 2500 px" in out["notes"][0] and "4000 × 2000 px" in out["notes"][0]
    stored = Image.open(io.BytesIO(base64.b64decode(out["src"].split(",", 1)[1])))
    assert stored.size == (4000, 2000) and stored.format == "PNG"
    prev = Image.open(io.BytesIO(base64.b64decode(out["preview"].split(",", 1)[1])))
    assert max(prev.size) == figures.PREVIEW_SIDE and prev.size[0] / prev.size[1] == pytest.approx(2, abs=0.01)
    # a large JPEG stays a JPEG
    out = figures.import_image("big.jpg", png_bytes(4400, 1100, "JPEG"))
    assert out["src"].startswith("data:image/jpeg") and (out["width"], out["height"]) == (4000, 1000)


def test_import_tiff_16_bit_gif_webp_and_svg():
    ramp = (np.linspace(100, 4000, 64 * 48).reshape(48, 64)).astype("uint16")
    buf = io.BytesIO()
    Image.fromarray(ramp).save(buf, "TIFF", description="ImageJ=1.53t\nunit=micron\n", x_resolution=3.25, y_resolution=3.25)
    out = upload("stack.tif", buf.getvalue())["image"]
    assert out["src"].startswith("data:image/png") and out["format"] == "tiff" and (out["width"], out["height"]) == (64, 48)
    assert any("16-bit" in n for n in out["notes"])
    assert out["calibration"] == {"pixels_per_unit": 3.25, "unit": "µm"}
    stored = Image.open(io.BytesIO(base64.b64decode(out["src"].split(",", 1)[1])))
    assert stored.mode == "I;16" and (np.asarray(stored) == ramp).all()          # the original values are kept
    assert out["bit_depth"] == 16
    px = figures.load_picture({"src": out["src"], "adjust": out["levels"]}).pil().convert("L")
    assert px.getpixel((0, 0)) == 0 and px.getpixel((63, 47)) == 255            # shown stretched to the full range
    for fmt in ("GIF", "WEBP", "BMP"):
        out = figures.import_image(f"x.{fmt.lower()}", png_bytes(fmt=fmt))
        assert out["src"].startswith("data:image/png") and any("converted to PNG" in n for n in out["notes"])
    rgba = Image.new("RGBA", (20, 10), (255, 0, 0, 0))
    buf = io.BytesIO()
    rgba.save(buf, "PNG")
    out = figures.import_image("clear.png", buf.getvalue())
    assert out["src"] == data_url(buf.getvalue())                                # transparency is kept
    out = upload("scheme.svg", SVG_FILE)["image"]
    assert out["vector"] and (out["width"], out["height"]) == (200, 100) and out["src"].startswith("data:image/svg+xml")
    assert figures._svg_size(b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 30 10"/>') == (30, 10)
    assert figures._svg_size(b'<svg width="1in" viewBox="0 0 30 10"/>') == pytest.approx((96, 32))
    # API panels may carry formats a browser cannot show: they are converted when drawn
    tif = io.BytesIO()
    Image.open(io.BytesIO(PNG)).save(tif, "TIFF")
    svg = layouts.render_layout({"panels": [{"kind": "image", "image": {"src": data_url(tif.getvalue(), "image/tiff")}}]}, "svg").decode()
    assert "data:image/png;base64," in svg


@pytest.mark.parametrize("name, content, message", [
    ("notes.txt", b"hello, this is not an image", "not an image"),
    ("broken.png", PNG[:200], "not an image"),
    ("paper.pdf", b"%PDF-1.7\n...", "could not be read as a PDF"),
    ("empty.png", b"", "empty"),
    ("bad.svg", b"<svg", "no <svg> element"),
])
def test_import_rejects_bad_files_with_400(name, content, message):
    r = upload(name, content, status=400)
    assert r["status"] == "error" and message in r["message"]


# ------------------------------------------------------------------ checks
def check(spec, **kw):
    r = client.post("/api/layouts/check", json={"layout": spec, **kw}).json()
    assert r["status"] == "ok", r
    return r["report"], {f["code"]: f for f in r["report"]["findings"]}


def test_figure_checks():
    report, f = check(FIGURE)
    assert (report["width_mm"], report["width_in"]) == (182.9, 7.2)
    assert [p["kind"] for p in report["panels"]] == ["graph", "image", "blank", "image", "text", "image"]
    graph = report["panels"][0]
    assert graph["text_checked"] == "rendered" and graph["min_pt"] == pytest.approx(9.9) and graph["font"]
    assert report["smallest_text_pt"] == 7 and f["text_size"]["level"] == "ok"            # the scale-bar label
    # real pixels per inch at print size: 400 px over the contain frame; zooming in halves it
    frame, _, _ = figures.image_frame(IMAGE, geometry()[2][1], 400, 300)
    assert report["panels"][1]["dpi"] == round(400 / frame[2])
    last = geometry()[2][5]
    assert report["panels"][5]["dpi"] == round(1 / (2 * max(last[2] / 400, last[3] / 300)))      # cover, zoom 2
    assert f["resolution"]["level"] == "warn" and "B (" in f["resolution"]["text"] and f["resolution"]["panels"] == [2, 6]
    assert report["panels"][3]["vector"] and "dpi" not in report["panels"][3] and "resolution_vector" in f
    assert f["consistency"]["level"] == "info" and "height" not in f

    # small text and mixed fonts across graph panels
    mixed = {"panels": [{"graph": BAR, "data": WIDE}, {"graph": SMALL, "data": WIDE}], "width": 7}
    report, f = check(mixed)
    assert f["text_size"]["level"] == "warn" and "B (" in f["text_size"]["text"] and report["smallest_text_pt"] < 5
    assert f["consistency"]["level"] == "warn"
    assert "font:" in f["consistency"]["text"] and "tick labels:" in f["consistency"]["text"]
    same = {"panels": [{"graph": BAR, "data": WIDE}, {"graph": dict(BAR, options=dict(BAR["options"], title="Other")), "data": WIDE}]}
    assert check(same)[1]["consistency"]["level"] == "ok"
    # a sharp picture in a small panel passes; page height and custom limits
    sharp = {"panels": [{"kind": "image", "image": {"src": data_url(png_bytes(1200, 900))}}], "width": 3, "panel_height": 2.25}
    report, f = check(sharp)
    assert report["panels"][0]["dpi"] == 400 and f["resolution"]["level"] == "ok"
    assert check(sharp, min_dpi=600)[1]["resolution"]["level"] == "warn"
    tall = {"panels": [{"kind": "blank"}, {"kind": "text", "text": {"body": "x " * 4000, "size": 12}}], "cols": 1, "panel_height": 6}
    report, f = check(tall)
    assert f["height"]["level"] == "warn" and "309 mm" in f["height"]["text"] and f["text_overflow"]["level"] == "warn"
    assert "height" not in check(tall, max_height_mm=400)[1]
    # a broken panel is reported, not raised
    broken = {"panels": [{"kind": "image", "image": {"src": "data:image/png;base64,AAAA"}}, {"graph": BAR, "data": WIDE}]}
    assert "not an image" in check(broken)[1]["panel_error"]["text"]


def test_figure_checks_cover_free_elements():
    text = {"kind": "text", "x": 0.1, "y": 0.1, "text": "Legend^{a}", "font": "DejaVu Serif", "size": 8}
    base = {"panels": [{"graph": BAR, "data": WIDE}], "width": 6, "panel_height": 3}
    # without elements the report is as before: no element findings
    report, f = check(base)
    assert report["elements"] == [] and not {"fonts", "elements_outside", "element_resolution", "element_error"} & set(f)
    # text size and fonts: the graph's family, the free text's and the panel letter's
    report, f = check(dict(base, elements=[text]))
    row, = report["elements"]
    assert row == {"n": 1, "kind": "text", "label": "Legenda", "outside": "", "size_pt": 8.0, "font": "DejaVu Serif"}
    assert report["smallest_text_pt"] == 8 and f["text_size"]["level"] == "ok"
    graph_font = report["panels"][0]["font"]
    assert f["fonts"]["level"] == ("warn" if graph_font not in ("Liberation Sans", "DejaVu Serif") else "ok")
    assert "DejaVu Serif (free text)" in f["fonts"]["text"] and f"{graph_font} (graph A" in f["fonts"]["text"]
    assert f["elements_outside"]["level"] == "ok" and "element_resolution" not in f
    # more than two families are flagged; two are fine
    three = [text, dict(text, font="Liberation Mono", y=0.2), dict(text, font="Inter", y=0.3)]
    report, f = check({"panels": [], "width": 6, "canvas": {"height": 3}, "elements": three})
    assert f["fonts"]["level"] == "warn" and "3 font families" in f["fonts"]["text"]
    assert check({"panels": [], "width": 6, "canvas": {"height": 3}, "elements": three[:2]})[1]["fonts"]["level"] == "ok"
    # the smallest free text counts, and is named
    report, f = check(dict(base, elements=[text, dict(text, text="tiny note", size=4, y=0.3)]))
    assert report["smallest_text_pt"] == 4 and f["text_size"]["level"] == "warn" and "“tiny note” (4 pt)" in f["text_size"]["text"]
    # partly and completely outside the page (6 × 3 in: y runs to 0.5); a turned box is judged as drawn
    rect = {"kind": "shape", "shape": "rect", "x": 0.4, "y": 0.2, "w": 0.2, "h": 0.05}
    els = [dict(rect, x=0.9), dict(rect, y=0.6), rect, dict(rect, y=0.44, rotation=45),
           {"kind": "shape", "shape": "arrow", "x": 0.5, "y": 0.45, "x2": 0.5, "y2": 0.55},
           {"kind": "icon", "icon": "sym_star", "x": -0.05, "y": 0.1, "w": 0.1}, dict(text, x=0.97, text="runs off the page")]
    report, f = check(dict(base, elements=els))
    assert [e["outside"] for e in report["elements"]] == ["part", "all", "", "part", "part", "part", "part"]
    out = f["elements_outside"]
    assert out["level"] == "warn" and "Rectangle (element 2) (completely" in out["text"] and "Star (element 6) (partly" in out["text"]
    assert "“runs off the page” (partly" in out["text"] and "element 3" not in out["text"]
    # free raster images: pixels per inch at their size on the page (400 px over 0.5 × 6 in = 133 dpi; over 0.1 × 6 in = 667)
    img = {"kind": "image", "src": data_url(png_bytes(400, 300)), "x": 0.1, "y": 0.05, "w": 0.5, "name": "Blot"}
    report, f = check(dict(base, elements=[img, dict(img, w=0.1, name="Logo")]))
    assert [e.get("dpi") for e in report["elements"]] == [133, 667]
    assert f["element_resolution"]["level"] == "warn" and "Blot (133 dpi)" in f["element_resolution"]["text"] and "Logo" not in f["element_resolution"]["text"]
    assert check(dict(base, elements=[dict(img, w=0.1)]))[1]["element_resolution"]["level"] == "ok"
    svg_img = dict(img, src=data_url(b'<svg xmlns="http://www.w3.org/2000/svg" width="40" height="20"><rect width="40" height="20"/></svg>', "image/svg+xml"))
    report, f = check(dict(base, elements=[svg_img]))
    assert report["elements"][0]["vector"] is True and "dpi" not in report["elements"][0] and "element_resolution" not in f
    # elements that cannot be read are a finding, not an error
    report, f = check(dict(base, elements=[{"kind": "icon", "icon": "no_such_icon"}]))
    assert "no icon" in f["element_error"]["text"] and report["elements"] == []


def test_svg_text_sizes_parser():
    svg = ('<svg viewBox="0 0 100 50"><text style="font-size: 9.9px; font-family: \'Liberation Sans\', \'DejaVu Sans\'">a</text>'
           "<text style='font-size: 6.00px;fill: #111111; font-family: \"Arial\";'>b</text>"
           '<text style="font: 7px \'Helvetica\'">c</text></svg>')
    sizes, fams = figures.svg_text_sizes(svg)
    assert sizes == [9.9, 6.0, 7.0] and fams == ["Liberation Sans", "Arial", "Helvetica"]
    assert figures.svg_text_sizes(svg, 0.5)[0] == [4.95, 3.0, 3.5]
    assert figures._svg_scale(svg, (0, 0, 100 / 72, 50 / 72)) == pytest.approx(1.0)


def test_text_wrap():
    lines = figures.wrap("alpha beta gamma delta\n\nsecond", 10, 60)
    assert lines[-2:] == ["", "second"] and len(lines) >= 4
    assert all(figures.text_width(line, 10) <= 60 for line in lines if " " in line)
    assert figures.text_width("abc", 20) == pytest.approx(2 * figures.text_width("abc", 10))


# ============================================================= annotations
DARK = (10, 40, 90)


def flat_png(w=400, h=300, color=DARK) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (w, h), color).save(buf, "PNG")
    return buf.getvalue()


ANNOTATIONS = [
    {"kind": "arrow", "x": 0.1, "y": 0.2, "x2": 0.5, "y2": 0.2, "color": "#FFFFFF", "width": 2},
    {"kind": "line", "x": 0.1, "y": 0.9, "x2": 0.9, "y2": 0.9, "color": "#FF0000", "width": 3},
    {"kind": "rect", "x": 0.6, "y": 0.3, "x2": 0.9, "y2": 0.7, "color": "#FFE600", "width": 2},
    {"kind": "ellipse", "x": 0.1, "y": 0.4, "x2": 0.4, "y2": 0.8, "color": "#00FFFF", "width": 2},
    {"kind": "arrowhead", "x": 0.7, "y": 0.05, "x2": 0.7, "y2": 0.15, "color": "#00FF00", "size": 10},
    {"kind": "text", "x": 0.5, "y": 0.08, "text": "nucleus", "size": 9, "color": "#FFFFFF"},
]
ANNOTATED = {"src": data_url(flat_png()), "annotations": ANNOTATIONS}


def one_panel(image, **kw):
    return {"panels": [{"kind": "image", "image": image}], "cols": 1, "width": 4.0, "panel_height": 3.0, **kw}


def attrs(svg: str, role: str) -> list[dict]:
    """Attributes of every element with this data-role (numbers as floats)."""
    out = []
    for m in re.finditer(rf'<(\w+) data-role="{role}"([^>]*)>', svg):
        d = {}
        for k, v in re.findall(r'([\w:-]+)="([^"]*)"', m.group(2)):
            try:
                d[k] = float(v)
            except ValueError:
                d[k] = v
        out.append(d)
    return out


def frame_of(svg: str):
    """(x, y, w, h) in pt and the visible source box of the first picture."""
    m = re.search(r'<svg data-role="image" x="([\d.-]+)" y="([\d.-]+)" width="([\d.]+)" height="([\d.]+)" '
                  r'viewBox="([\d.-]+) ([\d.-]+) ([\d.]+) ([\d.]+)"', svg)
    v = [float(x) for x in m.groups()]
    return v[:4], v[4:]


def test_annotation_geometry_in_svg():
    svg = layouts.render_layout(one_panel(ANNOTATED), "svg").decode()
    (fx, fy, fw, fh), _ = frame_of(svg)
    assert (fx, fy, fw, fh) == pytest.approx((0, 0, 288, 216), abs=0.01)        # 4 × 3 in: the image fills its cell
    clip = re.search(r'<clipPath id="panel0-frame"><rect x="([\d.]+)" y="([\d.]+)" width="([\d.]+)" height="([\d.]+)"/>', svg)
    assert [float(v) for v in clip.groups()] == pytest.approx([fx, fy, fw, fh], abs=0.01)
    group = re.search(r'<g data-role="annotations" clip-path="url\(#panel0-frame\)">(.*?)</g>\n?(?!<line|<polygon)', svg, re.S)
    assert group, "annotations are grouped under the clip path of the picture"
    # arrow: a shaft and a head whose tip is the end point; default head length 3.5 × width + 2.5 pt
    arrow = re.search(r'<g data-role="annotation arrow"><line x1="([\d.]+)" y1="([\d.]+)" x2="([\d.]+)" y2="([\d.]+)" '
                      r'stroke="#FFFFFF" stroke-width="2.00"/><polygon points="([^"]+)" fill="#FFFFFF"/></g>', svg)
    x1, y1, x2, y2 = (float(v) for v in arrow.groups()[:4])
    tip, left, right = [tuple(float(v) for v in pt.split(",")) for pt in arrow.group(5).split()]
    head = 3.5 * 2 + 2.5
    assert (x1, y1) == pytest.approx((0.1 * fw, 0.2 * fh), abs=0.01) and tip == pytest.approx((0.5 * fw, 0.2 * fh), abs=0.01)
    assert x2 == pytest.approx(tip[0] - 0.9 * head, abs=0.01) and y2 == pytest.approx(tip[1], abs=0.01)
    assert left[0] == pytest.approx(tip[0] - head, abs=0.01) and abs(left[1] - right[1]) == pytest.approx(head * figures.HEAD_ASPECT, abs=0.01)
    line, = attrs(svg, "annotation line")
    assert (line["x1"], line["y1"], line["x2"], line["y2"]) == pytest.approx((0.1 * fw, 0.9 * fh, 0.9 * fw, 0.9 * fh), abs=0.01)
    assert line["stroke"] == "#FF0000" and line["stroke-width"] == 3
    rect, = attrs(svg, "annotation rect")
    assert (rect["x"], rect["y"], rect["width"], rect["height"]) == pytest.approx((0.6 * fw, 0.3 * fh, 0.3 * fw, 0.4 * fh), abs=0.01)
    assert rect["fill"] == "none" and rect["stroke"] == "#FFE600"
    ell, = attrs(svg, "annotation ellipse")
    assert (ell["cx"], ell["cy"], ell["rx"], ell["ry"]) == pytest.approx((0.25 * fw, 0.6 * fh, 0.15 * fw, 0.2 * fh), abs=0.01)
    head_only = re.search(r'<polygon data-role="annotation arrowhead" points="([^"]+)" fill="#00FF00"/>', svg)
    pts = [tuple(float(v) for v in pt.split(",")) for pt in head_only.group(1).split()]
    assert pts[0] == pytest.approx((0.7 * fw, 0.15 * fh), abs=0.01) and pts[1][1] == pytest.approx(pts[0][1] - 10, abs=0.01)
    text, = attrs(svg, "annotation text")
    assert text["x"] == pytest.approx(0.5 * fw, abs=0.01) and text["y"] == pytest.approx(0.08 * fh + 9 * 0.35, abs=0.01)
    assert text["text-anchor"] == "middle" and text["font-size"] == 9 and ">nucleus</text>" in svg


def test_annotations_stay_on_the_image_when_cropped_or_resized():
    """Coordinates are fractions of the whole image, not of the visible part."""
    base = layouts.render_layout(one_panel(ANNOTATED), "svg").decode()
    # the same panel in a cell half the size: everything scales with the picture
    small = layouts.render_layout(one_panel(ANNOTATED, width=2.0, panel_height=1.5), "svg").decode()
    (r0,), (r1,) = attrs(base, "annotation rect"), attrs(small, "annotation rect")
    assert (r1["x"], r1["y"], r1["width"], r1["height"]) == pytest.approx(tuple(r0[k] / 2 for k in ("x", "y", "width", "height")), abs=0.01)
    assert r1["stroke-width"] == r0["stroke-width"]                      # line widths are points on the page
    # zoom 2 on the top-left quarter: an image point (u, v) is drawn at 2 × its old place
    zoomed = dict(ANNOTATED, zoom=2, offset_x=-1, offset_y=-1)
    svg = layouts.render_layout(one_panel(zoomed), "svg").decode()
    (fx, fy, fw, fh), (sx, sy, sw, sh) = frame_of(svg)
    assert (sx, sy, sw, sh) == pytest.approx((0, 0, 200, 150), abs=0.01)
    text, = attrs(svg, "annotation text")
    assert text["x"] == pytest.approx(fx + 0.5 * 400 / sw * fw, abs=0.01)
    ell, = attrs(svg, "annotation ellipse")
    assert ell["cx"] == pytest.approx(0.25 * 2 * fw, abs=0.01) and ell["rx"] == pytest.approx(0.15 * 2 * fw, abs=0.01)
    # what lies wholly in the cropped-away part is left out; what straddles the edge is kept and clipped
    assert not attrs(svg, "annotation rect") and not attrs(svg, "annotation line") and "annotation arrowhead" not in svg
    assert 'data-role="annotation arrow"' in svg and 'clip-path="url(#panel0-frame)"' in svg
    # the other corner shows the rectangle instead
    svg = layouts.render_layout(one_panel(dict(ANNOTATED, zoom=2, offset_x=1, offset_y=1)), "svg").decode()
    rect, = attrs(svg, "annotation rect")
    assert rect["x"] == pytest.approx((0.6 * 400 - 200) / 200 * 288, abs=0.01)
    assert not attrs(svg, "annotation text")


def test_image_panels_without_annotations_are_unchanged():
    svg = layouts.render_layout(FIGURE, "svg").decode()
    assert "clipPath" not in svg.split("</svg>")[-2] and 'data-role="annotations"' not in svg and "rotate(" not in svg.split("<text data-role")[-1]
    plain = layouts.render_layout(one_panel({"src": data_url(flat_png())}), "svg")
    for empty in ({"annotations": []}, {"markers": {"labels": []}}, {"lanes": {"labels": ["", ""]}}, {"annotations": None, "markers": None}):
        assert layouts.render_layout(one_panel({"src": data_url(flat_png()), **empty}), "svg") == plain


def test_annotations_in_png_and_tiff_pixels():
    dpi = 200
    spec = one_panel(ANNOTATED, background="#FFFFFF")
    for fmt in ("png", "tiff"):
        im = Image.open(io.BytesIO(export(spec, fmt, dpi).content)).convert("RGB")
        assert im.size == (800, 600)

        def px(u, v):
            return im.getpixel((round(u * 800), round(v * 600)))
        assert px(0.5, 0.9) == (255, 0, 0)                           # the red line
        assert px(0.3, 0.2) == (255, 255, 255)                       # the arrow shaft
        assert px(0.49, 0.2) == (255, 255, 255)                      # inside the arrowhead
        assert px(0.3, 0.2 + 0.03) == DARK                           # beside the shaft: the image
        assert px(0.6, 0.5) == (255, 230, 0) and px(0.9, 0.5) == (255, 230, 0)      # the box outline
        assert px(0.75, 0.5) == DARK                                 # regions are outlines only
        assert px(0.1, 0.6) == (0, 255, 255) and px(0.25, 0.6) == DARK              # the ellipse
        assert px(0.7, 0.13) == (0, 255, 0)                          # the arrowhead
        white = sum(1 for x in range(330, 470) for y in range(30, 70) if im.getpixel((x, y)) == (255, 255, 255))
        assert white > 150                                           # the text label
    # clipping: zoomed in, the red line and the box would run out of the picture; nothing is drawn outside it
    spec = {"panels": [{"kind": "image", "image": dict(ANNOTATED, zoom=1.5)}, {"kind": "blank"}], "cols": 2,
            "width": 4.0, "panel_height": 1.2, "gap": 0.4}
    im = Image.open(io.BytesIO(export(spec, "png", dpi).content)).convert("RGB")
    svg = layouts.render_layout(spec, "svg").decode()
    (fx, fy, fw, fh), _ = frame_of(svg)
    k = dpi / 72
    inside = {im.getpixel((x, y)) for x in range(round(fx * k) + 2, round((fx + fw) * k) - 2) for y in range(round(fy * k) + 2, round((fy + fh) * k) - 2)}
    assert (255, 230, 0) in inside and (0, 255, 255) in inside
    outside = {im.getpixel((x, y)) for x in list(range(0, round(fx * k) - 1)) + list(range(round((fx + fw) * k) + 2, im.width))
               for y in range(0, im.height, 2)}
    assert outside == {(255, 255, 255)}
    # a transparent PNG keeps clean edges: annotation pixels are opaque colour, never a darkened mix
    im = Image.open(io.BytesIO(export(dict(one_panel(ANNOTATED), transparent=True), "png", 100).content))
    assert im.mode == "RGBA" and im.getpixel((200, 270)) == (255, 0, 0, 255)


def test_annotations_in_vector_pdf():
    pypdf = pytest.importorskip("pypdf")
    pdfium = pytest.importorskip("pypdfium2")
    spec = one_panel(dict(ANNOTATED, markers={"labels": [{"text": "250", "y": 0.2}, {"text": "37", "y": 0.8}], "unit": "kDa"},
                          lanes={"labels": ["Ctrl", "KO"], "rotation": 45}))
    pdf = export(spec, "pdf").content
    page = pypdf.PdfReader(io.BytesIO(pdf)).pages[0]
    text = page.extract_text()
    for t in ("nucleus", "250", "37", "kDa", "Ctrl", "KO"):
        assert t in text, t
    assert [im.image.size for im in page.images] == [(400, 300)]       # only the picture is pixels: shapes are vector
    content = page.get_contents().get_data()
    assert content.count(b" re") >= 2 and b" c\n" in content            # a rectangle path and Bézier curves (the ellipse)
    # and they are where the SVG puts them
    svg = layouts.render_layout(spec, "svg").decode()
    (fx, fy, fw, fh), _ = frame_of(svg)
    doc = pdfium.PdfDocument(pdf)
    im = doc[0].render(scale=4).to_pil().convert("RGB")

    def px(u, v):
        return im.getpixel((round((fx + u * fw) * 4), round((fy + v * fh) * 4)))
    assert px(0.5, 0.9) == (255, 0, 0) and px(0.3, 0.2) == (255, 255, 255) and px(0.75, 0.5) == DARK
    assert px(0.6, 0.5) == (255, 230, 0) and px(0.7, 0.13) == (0, 255, 0)
    doc.close()


def test_annotations_are_separate_shapes_in_pptx():
    pytest.importorskip("pptx")
    from pptx import Presentation
    from pptx.enum.shapes import MSO_SHAPE, MSO_SHAPE_TYPE
    spec = one_panel(ANNOTATED)
    r = client.post("/api/export/layout", json={"layout": spec, "format": "pptx", "dpi": 100})
    assert r.status_code == 200, r.text[:300]
    prs = Presentation(io.BytesIO(r.content))
    shapes = {s.name: s for s in prs.slides[0].shapes}
    emu = 914400
    W, H = 4 * emu, 3 * emu
    arrow = shapes["Annotation A-1 (arrow)"]
    assert arrow.shape_type == MSO_SHAPE_TYPE.GROUP
    parts = {s.name: s for s in arrow.shapes}
    shaft, head = parts["Annotation A-1 (arrow) line"], parts["Annotation A-1 (arrow) head"]
    assert shaft.shape_type == MSO_SHAPE_TYPE.LINE and head.shape_type == MSO_SHAPE_TYPE.FREEFORM
    assert shaft.begin_x == pytest.approx(0.1 * W, abs=20) and shaft.begin_y == pytest.approx(0.2 * H, abs=20)
    assert head.left + head.width == pytest.approx(0.5 * W, abs=20)                  # the tip
    assert str(shaft.line.color.rgb) == "FFFFFF" and shaft.line.width.pt == pytest.approx(2, abs=0.01)
    assert str(head.fill.fore_color.rgb) == "FFFFFF"
    line = shapes["Annotation A-2 (line)"]
    assert line.shape_type == MSO_SHAPE_TYPE.LINE and str(line.line.color.rgb) == "FF0000" and line.line.width.pt == 3
    assert (line.begin_x, line.end_x) == pytest.approx((0.1 * W, 0.9 * W), abs=20) and line.begin_y == pytest.approx(0.9 * H, abs=20)
    box = shapes["Annotation A-3 (rect)"]
    assert box.shape_type == MSO_SHAPE_TYPE.AUTO_SHAPE and box.auto_shape_type == MSO_SHAPE.RECTANGLE
    assert (box.left, box.top, box.width, box.height) == pytest.approx((0.6 * W, 0.3 * H, 0.3 * W, 0.4 * H), abs=20)
    assert box.fill.type is None or box.fill.type == 5 and str(box.line.color.rgb) == "FFE600"      # no fill
    oval = shapes["Annotation A-4 (ellipse)"]
    assert oval.auto_shape_type == MSO_SHAPE.OVAL and (oval.left, oval.width) == pytest.approx((0.1 * W, 0.3 * W), abs=20)
    tip = shapes["Annotation A-5 (arrowhead)"]
    assert tip.shape_type == MSO_SHAPE_TYPE.FREEFORM and str(tip.fill.fore_color.rgb) == "00FF00"
    assert tip.top + tip.height == pytest.approx(0.15 * H, abs=20)
    label = shapes["Annotation A-6 (text)"]
    assert label.shape_type == MSO_SHAPE_TYPE.TEXT_BOX and label.text_frame.text == "nucleus"
    assert label.left + label.width / 2 == pytest.approx(0.5 * W, abs=20)
    assert label.text_frame.paragraphs[0].runs[0].font.size.pt == 9
    order = [s.name for s in prs.slides[0].shapes]
    assert order.index("Panel A") < order.index("Annotation A-1 (arrow)") < order.index("Label A")
    assert "separate shapes" in prs.slides[0].notes_slide.notes_text_frame.text
    # no theme shadow on any of them
    xml = prs.slides[0].shapes._spTree.xml
    assert 'effectRef idx="2"' not in xml
    # PowerPoint cannot clip: a shape the crop cuts is drawn as its visible part only
    zoomed = one_panel(dict(ANNOTATED, zoom=2, offset_x=-1, offset_y=1))       # the bottom-left quarter
    prs = Presentation(io.BytesIO(client.post("/api/export/layout", json={"layout": zoomed, "format": "pptx"}).content))
    for s in prs.slides[0].shapes:
        if s.name.startswith("Annotation"):
            assert s.left >= -20 and s.top >= -20 and s.left + s.width <= W + 20 and s.top + s.height <= H + 20, s.name
    names = [s.name for s in prs.slides[0].shapes]
    assert names == ["Panel A", "Annotation A-1 (line)", "Annotation A-2 (ellipse)", "Label A"]
    cut = next(s for s in prs.slides[0].shapes if s.name == "Annotation A-2 (ellipse)")
    assert cut.shape_type == MSO_SHAPE_TYPE.FREEFORM and cut.top == pytest.approx(0, abs=20)      # cut at the top edge
    red = next(s for s in prs.slides[0].shapes if s.name == "Annotation A-1 (line)")
    assert red.end_x == pytest.approx(W, abs=20) and red.begin_x == pytest.approx(0.2 * W, abs=20)


def test_clip_helpers():
    box = (0, 0, 10, 10)
    assert figures.clip_segment((-5, 5), (15, 5), box) == ((0, 5), (10, 5))
    assert figures.clip_segment((2, 2), (4, 4), box) == ((2, 2), (4, 4))
    assert figures.clip_segment((-5, -5), (-1, 20), box) is None
    assert figures.clip_segment((12, 0), (12, 10), box) is None
    square = [(5, 5), (15, 5), (15, 15), (5, 15)]
    assert sorted(figures.clip_polygon(square, box)) == [(5, 5), (5, 10), (10, 5), (10, 10)]
    assert figures.clip_polygon([(20, 20), (30, 20), (30, 30)], box) == []
    runs = figures.clip_outline(square, box)
    assert runs == [[(5, 10), (5, 5), (10, 5)]]                         # one open stretch: the two visible half-edges
    assert figures.clip_outline([(1, 1), (9, 1), (9, 9), (1, 9)], box)[0][0] == (1, 1)


@pytest.mark.parametrize("image, message", [
    (dict(ANNOTATED, annotations=[{"kind": "star", "x": 0.1, "y": 0.1}]), "unknown annotation kind"),
    (dict(ANNOTATED, annotations=[{"kind": "line", "x": 0, "y": 0, "x2": 1, "y2": 1}] * 201), "at most 200 annotations"),
    (dict(ANNOTATED, markers={"labels": ["x"] * 41}), "at most 40 marker labels"),
    (dict(ANNOTATED, lanes={"labels": ["a very long lane label indeed"] * 3, "rotation": 90, "size": 40}), "leave no room"),
])
def test_bad_annotations_are_friendly_errors(image, message):
    r = export(one_panel(image), "svg", status=400).json()
    assert r["message"].startswith("Panel 1: ") and message in r["message"], r
    # odd values are tolerated: missing coordinates, an empty text, a zero-size box
    odd = dict(ANNOTATED, annotations=[{"kind": "text", "x": 0.5, "y": 0.5, "text": "  "}, {"kind": "rect", "x": 0.2, "y": 0.2, "x2": 0.2, "y2": 0.5},
                                       {"kind": "arrow"}, "nonsense", {"kind": "line", "x": "a", "y": None, "x2": float("nan"), "y2": 3}])
    svg = layouts.render_layout(one_panel(odd), "svg").decode()
    assert "annotation text" not in svg and "annotation rect" not in svg


# ============================================================= blot labels
BLOT = {"src": data_url(flat_png(700, 420, (235, 235, 235))),
        "markers": {"side": "left", "labels": [{"text": "250", "y": 0.1}, {"text": "100", "y": 0.5}, {"text": "37", "y": 0.9}],
                    "unit": "kDa", "size": 7, "tick": True},
        "lanes": {"labels": ["Ctrl", "KO1", "KO2", "Rescue"], "left": 0.1, "right": 0.9, "rotation": 0, "size": 7}}


def test_marker_and_lane_label_layout():
    spec = one_panel(BLOT, width=4.0, panel_height=3.0)
    svg = layouts.render_layout(spec, "svg").decode()
    (fx, fy, fw, fh), _ = frame_of(svg)
    markers, lanes = figures._markers(BLOT["markers"]), figures._lanes(BLOT["lanes"])
    left, right, top = figures.label_insets(markers, lanes)
    # the picture is inset: the column of labels on its left, the row of lane labels above it
    widest = max(figures.text_width(t, 7) for t in ("250", "100", "37", "kDa"))
    assert left * 72 == pytest.approx(widest + figures.LABEL_GAP + figures.TICK + 1, abs=0.01) and right == 0
    assert top * 72 == pytest.approx(7 * 1.3 + figures.LANE_RISE, abs=0.01)
    assert fx == pytest.approx(left * 72, abs=0.01) and fw == pytest.approx(288 - left * 72, abs=0.01)
    assert fh == pytest.approx(fw * 420 / 700, abs=0.01) and fy >= top * 72 - 0.01
    assert fy + fh <= 3.0 * 72 + 0.01
    labels = attrs(svg, "marker label")
    texts = re.findall(r'<text data-role="marker label"[^>]*>([^<]*)<', svg)
    assert texts == ["250", "100", "37"]
    for lab, v in zip(labels, (0.1, 0.5, 0.9)):
        assert lab["text-anchor"] == "end" and lab["font-size"] == 7 and lab["font-weight"] == 400
        assert lab["x"] == pytest.approx(fx - figures.TICK - figures.LABEL_GAP, abs=0.02)
        assert lab["y"] == pytest.approx(fy + v * fh + 7 * 0.35, abs=0.02)          # centred on its band
    ticks = attrs(svg, "marker tick")
    assert [t["y1"] for t in ticks] == pytest.approx([fy + v * fh for v in (0.1, 0.5, 0.9)], abs=0.01)
    assert all(t["x1"] == pytest.approx(fx - figures.TICK, abs=0.01) and t["x2"] == pytest.approx(fx, abs=0.01) for t in ticks)
    unit, = attrs(svg, "marker unit")
    assert unit["y"] == pytest.approx(fy - figures.LANE_RISE, abs=0.02) and ">kDa</text>" in svg
    lanes_svg = attrs(svg, "lane label")
    centres = figures.lane_centres(4, 0.1, 0.9)
    assert centres == pytest.approx([0.2, 0.4, 0.6, 0.8])
    assert [t["x"] for t in lanes_svg] == pytest.approx([fx + u * fw for u in centres], abs=0.02)
    assert all(t["text-anchor"] == "middle" and t["y"] == pytest.approx(fy - figures.LANE_RISE, abs=0.02) and "transform" not in t for t in lanes_svg)
    # nothing of this is clipped or drawn on the picture
    assert "clipPath" not in svg

    # right-hand markers without ticks; rotated lane labels take more room above
    for rot in (45, 90):
        image = dict(BLOT, markers=dict(BLOT["markers"], side="right", tick=False), lanes=dict(BLOT["lanes"], rotation=rot))
        svg = layouts.render_layout(one_panel(image, width=4.0, panel_height=3.0), "svg").decode()
        (gx, gy, gw, gh), _ = frame_of(svg)
        assert gx == pytest.approx(0, abs=0.01) and not attrs(svg, "marker tick")
        assert all(t["text-anchor"] == "start" and t["x"] == pytest.approx(gx + gw + figures.LABEL_GAP, abs=0.02) for t in attrs(svg, "marker label"))
        turned = attrs(svg, "lane label")
        assert len(turned) == 4 and all(t["text-anchor"] == "start" and t["transform"].startswith(f"rotate(-{rot} ") for t in turned)
        assert gy > fy                                               # more room above than for horizontal labels
        need = max(figures.text_width(t, 7) for t in BLOT["lanes"]["labels"])
        assert gy >= (need if rot == 90 else need * 0.7) - 0.01
        last = turned[-1]
        reach = last["x"] + (need * 0.7072 if rot == 45 else 0)
        assert reach <= 288 + 0.5                                    # slanted labels stay on the page


def test_labels_follow_the_crop_and_bad_input():
    # zoomed on the upper half: the 37 kDa band is cropped away and so is its label; lanes outside are dropped
    image = dict(BLOT, fit="cover", zoom=2, offset_x=-1, offset_y=-1)
    svg = layouts.render_layout(one_panel(image, width=4.0, panel_height=2.4), "svg").decode()
    (fx, fy, fw, fh), (sx, sy, sw, sh) = frame_of(svg)
    texts = re.findall(r'<text data-role="marker label"[^>]*>([^<]*)<', svg)
    assert "37" not in texts and "250" in texts
    y250 = attrs(svg, "marker label")[0]["y"]
    assert y250 == pytest.approx(fy + (0.1 * 420 - sy) / sh * fh + 7 * 0.35, abs=0.02)
    lane_texts = re.findall(r'<text data-role="lane label"[^>]*>([^<]*)<', svg)
    assert lane_texts and lane_texts[0] == "Ctrl" and "Rescue" not in lane_texts
    for t, u in zip(attrs(svg, "lane label"), figures.lane_centres(4, 0.1, 0.9)):
        assert t["x"] == pytest.approx(fx + (u * 700 - sx) / sw * fw, abs=0.02)
    # plain lists and numbers are accepted; an empty lane keeps its slot; bounds are put in order
    image = {"src": BLOT["src"], "markers": {"labels": [250, "150", {"text": " "}, 75]},
             "lanes": {"labels": ["a", "", "c"], "left": 0.9, "right": 0.3, "rotation": 50}}
    svg = layouts.render_layout(one_panel(image), "svg").decode()
    assert re.findall(r'<text data-role="marker label"[^>]*>([^<]*)<', svg) == ["250", "150", "75"]
    assert 'data-role="marker unit"' not in svg
    (fx, fy, fw, fh), _ = frame_of(svg)
    xs = [t["x"] - 7 * 0.1 for t in attrs(svg, "lane label")]
    assert xs == pytest.approx([fx + (0.3 + 0.1) * fw, fx + (0.3 + 0.5) * fw], abs=0.05)       # lanes 1 and 3 of three, 45°


def test_blot_labels_in_png_pdf_pptx_and_checks():
    pypdf = pytest.importorskip("pypdf")
    pytest.importorskip("pptx")
    from pptx import Presentation
    image = dict(BLOT, lanes=dict(BLOT["lanes"], rotation=90), markers=dict(BLOT["markers"], color="#C00000"))
    spec = one_panel(image, width=4.0, panel_height=2.4)
    svg = layouts.render_layout(spec, "svg").decode()
    (fx, fy, fw, fh), _ = frame_of(svg)
    dpi = 200
    k = dpi / 72
    im = Image.open(io.BytesIO(export(spec, "png", dpi).content)).convert("RGB")
    # ticks: marker-coloured pixels just left of the picture at each band
    for v in (0.1, 0.5, 0.9):
        r, g, b = im.getpixel((round((fx - 2) * k), round((fy + v * fh) * k)))
        assert r > 180 and g < 80 and b < 80                                        # (a thin, anti-aliased line)
    column = [im.getpixel((x, y)) for x in range(0, round((fx - figures.TICK - 1) * k)) for y in range(round(fy * k), im.height)]
    assert sum(1 for c in column if c[0] > 150 and c[1] < 90) > 60                  # red marker text left of the ticks
    above = [im.getpixel((x, y)) for x in range(round(fx * k), im.width) for y in range(0, round((fy - 1) * k))]
    assert sum(1 for c in above if max(c) < 100) > 100                              # dark lane labels above the picture
    assert im.getpixel((round((fx + fw / 2) * k), round((fy + fh / 2) * k))) == (235, 235, 235)    # nothing on the blot
    text = pypdf.PdfReader(io.BytesIO(export(spec, "pdf").content)).pages[0].extract_text()
    for t in ("250", "100", "37", "kDa", "Ctrl", "KO1", "KO2", "Rescue"):
        assert t in text, t
    prs = Presentation(io.BytesIO(client.post("/api/export/layout", json={"layout": spec, "format": "pptx"}).content))
    shapes = list(prs.slides[0].shapes)
    by_name = {s.name: s for s in shapes}
    emu = 914400 / 72
    for t in ("250", "100", "37"):
        box = by_name[f"Marker A {t}"]
        assert box.text_frame.text == t and box.left + box.width == pytest.approx((fx - figures.TICK - figures.LABEL_GAP) * emu, abs=40)
    assert by_name["Marker unit A"].text_frame.text == "kDa"
    assert sum(1 for s in shapes if s.name == "Marker tick A") == 3
    lanes = [by_name[f"Lane A {t}"] for t in BLOT["lanes"]["labels"]]
    assert all(b.rotation == 270 and b.text_frame.text for b in lanes)
    centres = [b.left + b.width / 2 for b in lanes]
    gaps = [b - a for a, b in zip(centres, centres[1:])]
    assert gaps == pytest.approx([0.2 * fw * emu] * 3, abs=40)                      # evenly spaced lanes
    assert all(b.top + b.height / 2 < fy * emu for b in lanes)                      # above the picture
    assert "Marker and lane labels are separate text boxes" in prs.slides[0].notes_slide.notes_text_frame.text
    # the figure check sees their text size
    report, found = check(one_panel(dict(BLOT, markers=dict(BLOT["markers"], size=4))))
    assert report["panels"][0]["min_pt"] == 4 and found["text_size"]["level"] == "warn"


# ============================================================== PDF panels
def make_pdf(pages=3, size=(4, 2)) -> bytes:
    from matplotlib.backends.backend_pdf import PdfPages
    from matplotlib.figure import Figure
    buf = io.BytesIO()
    with PdfPages(buf) as pp:
        for k in range(pages):
            fig = Figure(figsize=size)
            ax = fig.add_axes([0, 0, 1, 1])
            ax.set_axis_off()
            ax.add_patch(__import__("matplotlib").patches.Rectangle((0, 0), 0.5, 1, color="red"))      # left half red
            ax.text(0.75, 0.5, f"PAGE {k + 1}", ha="center", fontsize=14)
            pp.savefig(fig)
    return buf.getvalue()


def test_pdf_page_as_image_panel():
    pypdf = pytest.importorskip("pypdf")
    pdfium = pytest.importorskip("pypdfium2")
    pdf = make_pdf()
    r = client.post("/api/layouts/image", files={"file": ("plots.pdf", pdf, "application/pdf")}, data={"page": "2"})
    assert r.status_code == 200, r.text[:300]
    out = r.json()["image"]
    assert out["format"] == "pdf" and out["vector"] and out["pdf"] and (out["page"], out["pages"]) == (2, 3)
    assert (out["width"], out["height"]) == (384, 192)                     # 4 × 2 in at 96 px per inch
    assert any("3 pages; page 2" in n for n in out["notes"]) and any("vector" in n for n in out["notes"])
    one = base64.b64decode(out["src"].split(",", 1)[1])
    stored = pypdf.PdfReader(io.BytesIO(one))
    assert out["src"].startswith("data:application/pdf;base64,") and len(stored.pages) == 1
    assert "PAGE 2" in stored.pages[0].extract_text()
    prev = Image.open(io.BytesIO(base64.b64decode(out["preview"].split(",", 1)[1])))
    assert prev.format == "PNG" and prev.size == (figures.PREVIEW_SIDE, figures.PREVIEW_SIDE // 2)
    assert prev.convert("RGB").getpixel((100, 300)) == (255, 0, 0)
    assert figures.import_image("plots.pdf", pdf)["page"] == 1              # the first page by default

    image = {"src": out["src"], "px_width": out["width"], "px_height": out["height"],
             "annotations": [{"kind": "rect", "x": 0.6, "y": 0.2, "x2": 0.9, "y2": 0.8, "color": "#0000FF", "width": 2}]}
    spec = {"panels": [{"kind": "image", "image": image}, {"graph": BAR, "data": WIDE}], "cols": 2, "width": 6.0, "panel_height": 2.0}
    _, _, rects = geometry(spec)
    (fx, fy, fw, fh), s, _ = figures.image_frame(image, rects[0], 384, 192)
    # vector in PDF: the page's text is still text, no picture is embedded, and it sits in its frame
    page = pypdf.PdfReader(io.BytesIO(export(spec, "pdf").content)).pages[0]
    assert "PAGE 2" in page.extract_text() and len(page.images) == 0
    doc = pdfium.PdfDocument(export(spec, "pdf").content)
    im = doc[0].render(scale=4).to_pil().convert("RGB")
    doc.close()
    k = 72 * 4
    assert im.getpixel((round((fx + 0.25 * fw) * k), round((fy + 0.5 * fh) * k))) == (255, 0, 0)
    assert im.getpixel((round((fx + 0.6 * fw) * k), round((fy + 0.5 * fh) * k))) == (0, 0, 255)       # the annotation on top
    assert im.getpixel((round((fx + 0.5 * fw) * k) + 8, round((fy + 0.1 * fh) * k))) == (255, 255, 255)
    # pixels elsewhere: SVG embeds a 600-dpi PNG, PNG/TIFF draw it at the export resolution, PowerPoint gets a picture
    svg = layouts.render_layout(spec, "svg").decode()
    m = re.search(r'<svg data-role="image"[^>]*><image width="384.0000" height="192.0000"[^>]*xlink:href="data:image/png;base64,([^"]+)"', svg)
    emb = Image.open(io.BytesIO(base64.b64decode(m.group(1))))
    assert emb.width == pytest.approx(fw * figures.PDF_RASTER_DPI, abs=2) and "application/pdf" not in svg
    png = Image.open(io.BytesIO(export(spec, "png", 200).content)).convert("RGB")
    assert png.getpixel((round((fx + 0.25 * fw) * 200), round((fy + 0.5 * fh) * 200))) == (255, 0, 0)
    assert png.getpixel((round((fx + 0.6 * fw) * 200), round((fy + 0.5 * fh) * 200))) == (0, 0, 255)
    pytest.importorskip("pptx")
    from pptx import Presentation
    from pptx.enum.shapes import MSO_SHAPE_TYPE
    prs = Presentation(io.BytesIO(client.post("/api/export/layout", json={"layout": spec, "format": "pptx"}).content))
    pic = next(s for s in prs.slides[0].shapes if s.name == "Panel A")
    assert pic.shape_type == MSO_SHAPE_TYPE.PICTURE and pic.image.content_type == "image/png"
    # the preview copy (a PNG) lays out exactly like the PDF itself
    preview = dict(image, src=out["preview"])
    a = frame_of(layouts.render_layout(one_panel(preview), "svg").decode())
    b = frame_of(layouts.render_layout(one_panel(image), "svg").decode())
    assert a == b
    # cropping works on the vector page too: zoom 2 on the right half shows no red
    crop = dict(image, zoom=2, offset_x=1, annotations=[])
    doc = pdfium.PdfDocument(export(one_panel(crop, width=4.0, panel_height=2.0), "pdf").content)
    im = doc[0].render(scale=2).to_pil().convert("RGB")
    doc.close()
    assert (255, 0, 0) not in {im.getpixel((x, y)) for x in range(8, im.width, 7) for y in range(0, im.height, 7)}
    assert im.getpixel((im.width // 2, 20)) == (255, 255, 255) and any(im.getpixel((x, im.height // 2 - 10)) == (0, 0, 0) for x in range(im.width))
    report, found = check(spec)
    assert report["panels"][0]["vector"] and "dpi" not in report["panels"][0] and "resolution_vector" in found


def test_pdf_rotation_crop_box_and_a_raw_multi_page_pdf():
    pypdf = pytest.importorskip("pypdf")
    pytest.importorskip("pypdfium2")
    w = pypdf.PdfWriter()
    w.append(io.BytesIO(make_pdf(1)))
    w.pages[0].rotate(90)
    w.pages[0].cropbox = pypdf.generic.RectangleObject([0, 0, 144, 144])           # the red half, 2 × 2 in
    buf = io.BytesIO()
    w.write(buf)
    out = figures.import_image("turned.pdf", buf.getvalue())
    assert (out["width"], out["height"]) == (192, 192)
    prev = Image.open(io.BytesIO(base64.b64decode(out["preview"].split(",", 1)[1]))).convert("RGBA")
    assert prev.getpixel((prev.width // 2, prev.height // 2)) == (255, 0, 0, 255)
    # an API panel may carry a whole multi-page PDF and a page number
    spec = one_panel({"src": data_url(make_pdf(2), "application/pdf"), "page": 2})
    assert "PAGE 2" in pypdf.PdfReader(io.BytesIO(layouts.render_layout(spec, "pdf"))).pages[0].extract_text()
    with pytest.raises(AnalysisError, match="Panel 1: the PDF has 2 pages; there is no page 5"):
        layouts.render_layout(one_panel({"src": data_url(make_pdf(2), "application/pdf"), "page": 5}), "svg")


def test_encrypted_and_broken_pdfs_are_friendly_errors():
    pypdf = pytest.importorskip("pypdf")
    pytest.importorskip("pypdfium2")
    pdf = make_pdf(1)
    w = pypdf.PdfWriter()
    w.append(io.BytesIO(pdf))
    w.encrypt("secret")
    locked = io.BytesIO()
    w.write(locked)
    r = upload("locked.pdf", locked.getvalue(), status=400)
    assert r["status"] == "error" and "“locked.pdf”" in r["message"] and "password-protected" in r["message"]
    for name, content in (("cut.pdf", pdf[: len(pdf) // 3]), ("fake.pdf", b"%PDF-1.7\nnot really"), ("text.pdf", b"hello")):
        r = upload(name, content, status=400)
        assert "could not be read as a PDF" in r["message"] and "PNG, TIFF or SVG" in r["message"], r
    r = client.post("/api/layouts/image", files={"file": ("plots.pdf", pdf, "application/pdf")}, data={"page": "4"})
    assert r.status_code == 400 and "there is no page 4" in r.json()["message"]
    # the same reasons when such a file is already in a panel
    r = export(one_panel({"src": data_url(locked.getvalue(), "application/pdf")}), "png", status=400).json()
    assert r["message"].startswith("Panel 1: the PDF is password-protected")
    # a PDF that only restricts permissions (empty user password) opens normally
    w = pypdf.PdfWriter()
    w.append(io.BytesIO(pdf))
    w.encrypt("", "owner-only")
    owner = io.BytesIO()
    w.write(owner)
    assert figures.import_image("owner.pdf", owner.getvalue())["pages"] == 1


# ================================================================= replace
def test_replace_image_keeps_settings():
    old = {"src": data_url(flat_png(400, 300)), "px_width": 400, "px_height": 300, "fit": "cover", "zoom": 1.5, "offset_x": 0.2,
           "border": True, "background": "#000000",
           "scale_bar": {"length": 20, "unit": "µm", "pixels_per_unit": 2, "color": "#FFFFFF"},
           "caption": {"text": "DAPI"}, "annotations": ANNOTATIONS, "markers": BLOT["markers"], "lanes": BLOT["lanes"]}
    new_file = figures.import_image("other.png", png_bytes(400, 300))
    out, notes = figures.replace_image(old, new_file)
    assert out["src"] == new_file["src"] and out["src"] != old["src"] and notes == []
    for key in ("fit", "zoom", "offset_x", "border", "background", "scale_bar", "caption", "annotations", "markers", "lanes"):
        assert out[key] == old[key], key
    assert (out["px_width"], out["px_height"]) == (400, 300) and "src" in old and old["zoom"] == 1.5      # the input is untouched
    # the annotations are drawn at the same places on the new picture
    a = layouts.render_layout(one_panel(old), "svg").decode()
    b = layouts.render_layout(one_panel(out), "svg").decode()
    strip = lambda svg: re.sub(r'xlink:href="[^"]+"', "", svg)      # noqa: E731
    assert strip(a) == strip(b) and a != b
    # same shape at another resolution: positions hold, but the calibration needs a look
    out, notes = figures.replace_image(old, figures.import_image("big.png", png_bytes(800, 600)))
    assert (out["px_width"], out["px_height"]) == (800, 600) and out["annotations"] == ANNOTATIONS
    assert len(notes) == 1 and "check the scale-bar calibration" in notes[0]
    assert attrs(layouts.render_layout(one_panel(dict(out, scale_bar=None)), "svg").decode(), "annotation rect") == attrs(
        layouts.render_layout(one_panel(dict(old, scale_bar=None)), "svg").decode(), "annotation rect")
    # another shape: a warning about annotations and labels
    out, notes = figures.replace_image(old, figures.import_image("wide.png", png_bytes(800, 300)))
    assert any("different shape" in n and "800 × 300" in n for n in notes) and out["annotations"] == ANNOTATIONS
    # a calibrated file brings its own calibration
    ramp = (np.linspace(100, 4000, 400 * 300).reshape(300, 400)).astype("uint16")
    buf = io.BytesIO()
    Image.fromarray(ramp).save(buf, "TIFF", description="ImageJ=1.53t\nunit=micron\n", x_resolution=3.25, y_resolution=3.25)
    out, notes = figures.replace_image(old, figures.import_image("cal.tif", buf.getvalue()))
    assert out["scale_bar"]["pixels_per_unit"] == 3.25 and out["scale_bar"]["length"] == 20 and old["scale_bar"]["pixels_per_unit"] == 2
    assert any("read from the new file" in n for n in notes)
    # a panel without annotations or a scale bar: nothing to say
    out, notes = figures.replace_image({"src": old["src"], "zoom": 2}, figures.import_image("wide.png", png_bytes(800, 300)))
    assert notes == [] and out["zoom"] == 2
