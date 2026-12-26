"""Complete figures: image, text and blank panels in figure layouts (SVG,
PNG/TIFF, vector PDF, PowerPoint, bundle), image import, and figure checks."""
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
    ({"src": data_url(b"%PDF-1.4 fake", "application/pdf")}, "PDF files cannot be used"),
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
    px = Image.open(io.BytesIO(base64.b64decode(out["src"].split(",", 1)[1]))).convert("L")
    assert px.getpixel((0, 0)) == 0 and px.getpixel((63, 47)) == 255            # stretched to the full range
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
    ("paper.pdf", b"%PDF-1.7\n...", "PDF files cannot be used"),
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
