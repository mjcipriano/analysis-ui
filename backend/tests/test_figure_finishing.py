"""Figure finishing: display settings and colour composites of microscopy / blot
images, attached connectors, polygons and freehand paths, imported "My icons"
(sanitised SVG) and the schematic templates."""
from __future__ import annotations

import base64
import io
import re
import struct
import zipfile
import zlib

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from analysis_ui import adjust, elements, figure_templates, figures, layouts, my_icons
from analysis_ui.app import app
from analysis_ui.core.errors import AnalysisError

client = TestClient(app)
W = 6.0                                 # canvas width in inches
U = W * 72                              # … in points


def data_url(im: Image.Image, mime="image/png", fmt="PNG") -> str:
    buf = io.BytesIO()
    im.save(buf, fmt)
    return f"data:{mime};base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def decode(url: str) -> Image.Image:
    return Image.open(io.BytesIO(base64.b64decode(url.split(",", 1)[1])))


def deep(values) -> str:
    return data_url(Image.fromarray(np.array(values, dtype=np.uint16)))


def shown(spec) -> np.ndarray:
    pic = figures.load_picture(spec)
    return np.asarray(Image.open(io.BytesIO(pic.data)).convert("RGB")).astype(int)


def canvas(els, height=3.0, **more) -> dict:
    return {"panels": [], "width": W, "canvas": {"height": height}, "labels": "none", "elements": els, **more}


def render(spec, fmt="svg", dpi=72):
    return layouts.render_layout(spec, fmt, dpi)


def box(eid, x, y, w=0.1, h=0.1, **more):
    return {"id": eid, "kind": "shape", "shape": "rect", "x": x, "y": y, "w": w, "h": h, "fill": "#DDEEFF", **more}


def arrow(a, b, **more):
    return {"id": "a1", "kind": "shape", "shape": "arrow", "x": 0.5, "y": 0.4, "x2": 0.6, "y2": 0.4,
            "from": a, "to": b, **more}


# ---------------------------------------------------------------- images
def test_sixteen_bit_tiff_keeps_its_depth_and_is_adjusted_from_the_original():
    values = np.linspace(100, 4100, 40 * 30).reshape(30, 40).astype(np.uint16)
    buf = io.BytesIO()
    Image.fromarray(values).save(buf, "TIFF")
    out = figures.import_image("nuclei.tif", buf.getvalue())
    assert out["bit_depth"] == 16
    assert np.array_equal(np.asarray(decode(out["src"])), values)                # stored losslessly
    assert out["levels"]["black"] == pytest.approx(100 / 65535) and out["levels"]["white"] == pytest.approx(4100 / 65535)
    rgb = shown({"src": out["src"], "adjust": out["levels"]})
    assert rgb.min() == 0 and rgb.max() == 255
    # a narrower range than the data clips; the levels are linear in between
    rgb = shown({"src": out["src"], "adjust": {"black": 1100 / 65535, "white": 3100 / 65535}})
    expected = np.clip((values.astype(float) - 1100) / 2000, 0, 1) * 255
    assert np.abs(rgb[..., 0] - expected).max() <= 1


def test_brightness_contrast_gamma_invert_grayscale_and_pseudocolour():
    src = data_url(Image.fromarray(np.full((4, 4), 100, np.uint8)))
    v = 100 / 255
    for settings, want in (({"brightness": 0.2}, v + 0.2), ({"contrast": 2}, (v - 0.5) * 2 + 0.5),
                           ({"gamma": 2}, v ** 2), ({"invert": True}, 1 - v)):
        got = shown({"src": src, "adjust": settings})[0, 0, 0]
        assert got == pytest.approx(np.clip(want, 0, 1) * 255, abs=1), settings
    assert list(shown({"src": src, "adjust": {"color": "#00FF00"}})[0, 0]) == [0, 100, 0]
    red = data_url(Image.new("RGB", (4, 4), (255, 0, 0)))
    r, g, b = shown({"src": red, "adjust": {"grayscale": True}})[0, 0]
    assert r == g == b and 40 < r < 120
    # nothing set: the file is passed on as it is
    assert figures.load_picture({"src": src, "adjust": {}}).data == base64.b64decode(src.split(",", 1)[1])


def test_composite_adds_the_channels_and_checks_their_size():
    left = np.zeros((10, 20), np.uint16)
    right = left.copy()
    left[:, :12] = 1000
    right[:, 8:] = 2000
    channels = [{"src": deep(left), "color": "#00FF00", "black": 0, "white": 1000 / 65535, "name": "GFP"},
                {"src": deep(right), "color": "#FF00FF", "black": 0, "white": 2000 / 65535, "name": "RFP"}]
    rgb = shown({"channels": channels})
    assert list(rgb[0, 0]) == [0, 255, 0] and list(rgb[0, 10]) == [255, 255, 255] and list(rgb[0, 19]) == [255, 0, 255]
    channels[1]["visible"] = False
    assert list(shown({"channels": channels})[0, 19]) == [0, 0, 0]
    with pytest.raises(AnalysisError, match="size|pixel"):
        figures.load_picture({"channels": [channels[0], {"src": deep(np.zeros((5, 5))), "color": "#FF0000"}]})
    with pytest.raises(AnalysisError, match="switched off"):
        figures.load_picture({"channels": [{**channels[0], "visible": False}]})


def _tiff16_rgb(values: np.ndarray, big: bool) -> bytes:
    """A minimal uncompressed 16-bit RGB TIFF (Pillow cannot write one)."""
    e = ">" if big else "<"
    h, w, _ = values.shape
    pixels = values.astype(e + "u2").tobytes()
    bits_at = 8 + len(pixels)
    tags = [(256, 3, 1, w), (257, 3, 1, h), (258, 3, 3, bits_at), (259, 3, 1, 1), (262, 3, 1, 2), (273, 4, 1, 8),
            (277, 3, 1, 3), (278, 3, 1, h), (279, 4, 1, len(pixels)), (284, 3, 1, 1)]
    ifd = struct.pack(e + "H", len(tags))
    for tag, kind, count, value in tags:
        inline = struct.pack(e + "HH", value, 0) if kind == 3 and count == 1 else struct.pack(e + "I", value)
        ifd += struct.pack(e + "HHI", tag, kind, count) + inline
    return ((b"MM\0*" if big else b"II*\0") + struct.pack(e + "I", bits_at + 6) + pixels
            + struct.pack(e + "HHH", 16, 16, 16) + ifd + b"\0\0\0\0")


@pytest.mark.parametrize("big", [False, True])
def test_sixteen_bit_colour_tiff_is_not_read_from_the_wrong_bytes(big):
    values = np.zeros((6, 8, 3), np.uint16)
    values[..., 0], values[..., 1], values[:, 4:, 2] = 4000, 2000, 1000
    out = figures.import_image("colour.tif", _tiff16_rgb(values, big))
    im = decode(out["src"]).convert("RGB")
    assert im.getpixel((0, 0)) == (255, 128, 0) and im.getpixel((7, 0)) == (255, 128, 64)
    assert out["import_range"] == [0, 4000]


def test_what_was_applied_is_written_down():
    spec = {"panels": [
        {"kind": "image", "image": {"src": deep([[0, 900]]), "adjust": {"black": 0, "white": 900 / 65535}}},
        {"kind": "image", "image": {"src": data_url(Image.new("L", (2, 2), 9)), "adjust": {"gamma": 0.5}}},
        {"kind": "image", "image": {"src": data_url(Image.new("L", (2, 2), 9))}},
    ], "labels": "A"}
    notes = adjust.figure_notes(spec)
    assert [n["panel"] for n in notes] == ["A", "B"]
    assert "0–900" in notes[0]["text"] and notes[0]["linear"]
    assert "non-linear" in notes[1]["text"] and not notes[1]["linear"]
    res = client.post("/api/layouts/notes", json={"figures": [{"name": "Figure 2", "layout": spec}]}).json()
    assert res["status"] == "ok" and "Figure 2, panel A" in res["paragraph"] and "gamma" in res["paragraph"]
    checked = figures.check_layout({**spec, "width": W, "panel_height": 2, "cols": 3})
    assert any(f.get("code") == "image_adjustments" and f["level"] == "warn" for f in checked["findings"])


def test_every_export_shows_the_adjusted_pixels():
    src = data_url(Image.fromarray(np.full((60, 90), 50, np.uint8)))
    spec = {"panels": [{"kind": "image", "image": {"src": src, "adjust": {"invert": True, "color": "#FF0000"}}}],
            "cols": 1, "width": 3, "panel_height": 2, "labels": "none"}
    png = Image.open(io.BytesIO(render(spec, "png", 100))).convert("RGB")
    assert png.getpixel((150, 100)) == (205, 0, 0)
    svg = render(spec).decode()
    inner = re.search(r'href="(data:image/png;base64,[^"]+)"', svg).group(1)
    assert decode(inner).convert("RGB").getpixel((1, 1)) == (205, 0, 0)
    z = zipfile.ZipFile(io.BytesIO(client.post("/api/export/layout", json={"layout": spec, "format": "pptx"}).content))
    media = [n for n in z.namelist() if n.startswith("ppt/media/")]
    assert Image.open(io.BytesIO(z.read(media[0]))).convert("RGB").getpixel((1, 1)) == (205, 0, 0)
    res = client.post("/api/images/render", json={"image": {"src": src, "adjust": {"invert": True}}, "stats": True}).json()
    assert res["status"] == "ok" and decode(res["image"]["src"]).convert("L").getpixel((0, 0)) == 205
    assert res["image"]["stats"]["bit_depth"] == 8 and sum(res["image"]["stats"]["histogram"]) > 0


# ---------------------------------------------------------------- connectors
def ends(items, **more):
    e = next(x for x in elements.resolve(canvas(items, **more), W) if x["n"] == len(items))
    return (e["x"] / U, e["y"] / U), (e["x2"] / U, e["y2"] / U), e


def test_connector_follows_its_targets_and_stops_at_the_gap():
    a, b = box("a", 0.1, 0.1), box("b", 0.6, 0.1)
    p, q, e = ends([a, b, arrow({"element": "a"}, {"element": "b"}, gap=3.6)])
    assert p == pytest.approx((0.2 + 3.6 / U, 0.15), abs=1e-6) and q == pytest.approx((0.6 - 3.6 / U, 0.15), abs=1e-6)
    assert [x["side"] for x in e["bind"]] == ["right", "left"]
    moved = box("b", 0.1, 0.5)
    p, q, _ = ends([a, moved, arrow({"element": "a"}, {"element": "b"}, gap=0)])
    assert p == pytest.approx((0.15, 0.2)) and q == pytest.approx((0.15, 0.5))
    p, _, _ = ends([a, b, arrow({"element": "a", "side": "top"}, {"element": "b"}, gap=0)])
    assert p == pytest.approx((0.15, 0.1))
    # the target is gone: the stored point stays
    p, q, _ = ends([a, arrow({"element": "a"}, {"element": "nothing"}, gap=0)])
    assert q == pytest.approx((0.6, 0.4)) and p != pytest.approx((0.5, 0.4))


def test_connector_to_a_panel():
    img = {"kind": "image", "image": {"src": data_url(Image.new("RGB", (100, 100), "red"))}}
    spec = {"panels": [img, img], "cols": 2, "width": W, "panel_height": 3, "gap": 0.0, "labels": "A",
            "elements": [arrow({"panel": "A"}, {"panel": "B"}, gap=0)]}
    e = elements.resolve(spec, W)[0]
    assert e["x"] == pytest.approx(U / 2, abs=1) and e["x2"] == pytest.approx(U / 2, abs=1)       # the facing edges
    assert [x["panel"] for x in e["bind"]] == [0, 1] or [x["panel"] for x in e["bind"]] == [1, 2]


def test_powerpoint_connectors_are_glued_to_their_shapes():
    spec = canvas([box("a", 0.1, 0.1), box("b", 0.6, 0.1), arrow({"element": "a"}, {"element": "b"})])
    res = client.post("/api/export/layout", json={"layout": spec, "format": "pptx"})
    assert res.status_code == 200
    slide = zipfile.ZipFile(io.BytesIO(res.content)).read("ppt/slides/slide1.xml").decode()
    glue = re.findall(r'<a:(stCxn|endCxn) id="(\d+)" idx="(\d+)"', slide)
    assert [g[0] for g in glue] == ["stCxn", "endCxn"] and [g[2] for g in glue] == ["3", "1"]
    ids = set(re.findall(r'<p:cNvPr id="(\d+)"', slide))
    assert {g[1] for g in glue} <= ids


# ---------------------------------------------------------------- paths
def path(points, **more):
    return {"kind": "shape", "shape": "path", "x": 0.2, "y": 0.1, "w": 0.4, "h": 0.2, "points": points, **more}


def test_polygon_curve_and_drawing_are_drawn_in_every_format():
    square = path([[0, 0], [1, 0], [1, 1], [0, 1]], closed=True, fill="#FF0000", stroke="#000000")
    png = Image.open(io.BytesIO(render(canvas([square]), "png", 100))).convert("RGB")
    assert png.getpixel((round(0.4 * W * 100), round(0.2 * W * 100))) == (255, 0, 0)
    curve = path([[0, 1], [0.5, 0], [1, 1]], smooth=True, head="triangle", stroke="#0000FF")
    svg = render(canvas([curve])).decode()
    assert re.search(r'd="M[^"]*C', svg)
    assert render(canvas([square, curve]), "pdf").startswith(b"%PDF")
    res = client.post("/api/export/layout", json={"layout": canvas([square, curve]), "format": "pptx"})
    slide = zipfile.ZipFile(io.BytesIO(res.content)).read("ppt/slides/slide1.xml").decode()
    assert "<a:custGeom>" in slide and "<a:cubicBezTo>" in slide and "<a:close/>" in slide


@pytest.mark.parametrize("bad", [{"points": []}, {"points": [[0, 0]]}, {"points": [[0, 0], ["x", 1]]},
                                 {"points": [[0, 0]] * 2001}])
def test_a_path_without_usable_points_is_refused(bad):
    with pytest.raises(AnalysisError, match="Element 1"):
        render(canvas([path(bad["points"])]))


# ---------------------------------------------------------------- my icons
HOSTILE = b"""<?xml version="1.0"?>
<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 100 50" onload="alert(1)">
 <script>alert(2)</script><style>@import url(http://evil.example/a.css); .k{fill:#336699}</style>
 <image href="http://evil.example/p.png" width="9" height="9"/><a xlink:href="javascript:alert(3)"><rect class="k" width="60" height="40"/></a>
 <foreignObject><iframe xmlns="http://www.w3.org/1999/xhtml" src="http://evil.example"/></foreignObject>
 <use href="http://evil.example/x.svg#a"/><rect style="fill:url(http://evil.example/g)" x="60" width="9" height="9"/>
 <circle cx="70" cy="20" r="9" fill="red" onclick="alert(4)"><animate attributeName="r" to="99"/></circle>
 <text x="1" y="9">words</text>
</svg>"""


def test_imported_svg_is_rebuilt_from_shapes_and_colours_only():
    out = my_icons.import_svg("my drawing.svg", HOSTILE)
    icon = out["icon"]
    for word in ("script", "alert", "http", "javascript", "onload", "onclick", "url(", "image", "foreignObject",
                 "iframe", "animate", "<use", "<text", "href", "<style"):
        assert word not in icon["svg"], word
    assert icon["id"].startswith("my_") and icon["name"] == "my drawing"
    assert set(icon["colors"].values()) >= {"#336699", "#FF0000"}
    assert out["notes"]
    assert set(re.findall(r"<(\w+)", icon["svg"])) <= {"rect", "circle", "ellipse", "line", "polyline", "polygon", "path", "g"}


@pytest.mark.parametrize("content", [
    b'<!DOCTYPE svg [<!ENTITY a "aaaaaaaaaa"><!ENTITY b "&a;&a;&a;&a;">]><svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 9 9">&b;</svg>',
    b"<html><body/></html>", b"not xml at all", b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 9 9"/>',
    b"<svg" + b" " * (my_icons.MAX_FILE + 10),
])
def test_unusable_or_dangerous_files_are_refused(content):
    with pytest.raises(AnalysisError):
        my_icons.import_svg("x.svg", content)
    res = client.post("/api/icons/import", files={"file": ("x.svg", content, "image/svg+xml")})
    assert res.status_code == 400 and res.json()["status"] == "error"


def test_a_project_icon_is_checked_again_drawn_and_recoloured():
    res = client.post("/api/icons/import", files={"file": ("ring.svg", b'<svg xmlns="http://www.w3.org/2000/svg" '
                      b'viewBox="0 0 10 10"><circle cx="5" cy="5" r="5" fill="#112233"/></svg>', "image/svg+xml")})
    icon = res.json()["icon"]
    element = {"kind": "icon", "icon": icon["id"], "x": 0.1, "y": 0.05, "w": 0.2, "colors": {"color1": "#00FF00"}}
    png = Image.open(io.BytesIO(render(canvas([element], icons=[icon]), "png", 100))).convert("RGB")
    assert png.getpixel((round(0.2 * W * 100), round(0.15 * W * 100))) == (0, 255, 0)
    assert render(canvas([element], icons=[icon]), "pdf").startswith(b"%PDF")
    # a project file is input like any other: a tampered drawing never reaches the output
    bad = {**icon, "svg": '<script>alert(1)</script><circle cx="5" cy="5" r="5" fill="{{color1}}"/>'}
    try:
        out = render(canvas([element], icons=[bad])).decode()
    except AnalysisError:
        out = ""
    assert "script" not in out


# ---------------------------------------------------------------- templates
def test_templates_are_clean_editable_figures():
    listed = figure_templates.catalog()
    assert {t["id"] for t in listed} == {"timeline", "animal_study", "cell_assay", "signalling", "bispecific"}
    for t in listed:
        spec = figure_templates.layout_of(t)
        ids = [e["id"] for e in t["elements"]]
        assert len(ids) == len(set(ids))
        for e in t["elements"]:
            for key in ("from", "to"):
                if e.get(key):
                    assert e[key]["element"] in ids, (t["id"], key)
        report = figures.check_layout(spec)
        assert not [f for f in report["findings"] if f["level"] == "warn"], (t["id"], report["findings"])
        assert render(spec, "png", 72)[:4] == b"\x89PNG"
        # the stored end points of attached lines are already where they are drawn
        drawn = {e["n"]: e for e in elements.resolve(spec, spec["width"])}
        for n, e in enumerate(t["elements"], 1):
            if e.get("from"):
                assert e["x"] == pytest.approx(drawn[n]["x"] / (spec["width"] * 72), abs=1e-4)
    res = client.get("/api/figure-templates").json()
    assert res["status"] == "ok" and all(t["preview"].lstrip().startswith(("<svg", "<?xml")) for t in res["templates"])
    with pytest.raises(AnalysisError):
        figure_templates.get("nope")


def test_the_catalog_carries_the_figure_guide():
    guide = client.get("/api/catalog").json()["figure_guide"]
    assert guide["topics"] and all(t["title"] and (t.get("text") or t.get("points")) for t in guide["topics"])
