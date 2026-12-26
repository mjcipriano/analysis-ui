"""The icon library: every icon of every category file is checked (format,
allowed elements and attributes, colour slots, unique ids, drawing), plus the
loader, the strict validation and the API. New category files are picked up
automatically."""
from __future__ import annotations

import io
import json
import re
from pathlib import Path
from xml.etree import ElementTree as ET

import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageChops

from analysis_ui import icons
from analysis_ui.app import app
from analysis_ui.core.errors import AnalysisError

client = TestClient(app)
FILES = sorted(icons.FOLDER.glob("*.json"))
TOKEN = re.compile(r"\{\{([^{}]*)\}\}")


def _raw():
    """(file name, position, raw icon or the reason the file cannot be read)."""
    out = []
    for path in FILES:
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
            for n, icon in enumerate(doc["icons"]):
                who = icon.get("id", f"#{n + 1}") if isinstance(icon, dict) else f"#{n + 1}"
                out.append(pytest.param(path.name, icon, id=f"{path.stem}:{who}"))
        except Exception as exc:                # a broken file is one failing case
            out.append(pytest.param(path.name, exc, id=f"{path.stem}:FILE"))
    return out


RAW = _raw()


def _png(svg: str, px: int = 96) -> Image.Image:
    cairosvg = pytest.importorskip("cairosvg")
    return Image.open(io.BytesIO(cairosvg.svg2png(bytestring=svg.encode("utf-8"), output_width=px))).convert("RGBA")


def _standalone(icon: dict, colors: dict) -> str:
    inner = TOKEN.sub(lambda m: colors[m.group(1)], icon["svg"])
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{icon["viewBox"]}">{inner}</svg>'


def test_there_are_category_files_and_symbols():
    assert FILES, "no icon category files"
    lib = icons.library()
    assert "symbols" in {c["id"] for c in lib["categories"]}
    assert len(next(c for c in lib["categories"] if c["id"] == "symbols")["icons"]) >= 30


@pytest.mark.parametrize("path", FILES, ids=[p.stem for p in FILES])
def test_category_file_shape(path: Path):
    doc = json.loads(path.read_text(encoding="utf-8"))
    assert isinstance(doc["category"], str) and doc["category"].strip()
    assert isinstance(doc.get("order", 0), (int, float))
    assert isinstance(doc["icons"], list) and doc["icons"]
    assert re.fullmatch(r"[a-z][a-z0-9_]*", path.stem)


@pytest.mark.parametrize("file, icon", RAW)
def test_icon_is_valid_and_draws(file, icon):
    assert not isinstance(icon, Exception), f"{file} is not readable: {icon}"
    clean = icons.validate_icon(icon)                               # schema, elements, attributes, tokens
    assert re.fullmatch(r"[a-z][a-z0-9_]*", icon["id"])
    w, h = (float(v) for v in icon["viewBox"].split()[2:])
    assert icon["viewBox"].startswith("0 0 ") and 0 < w <= 200 and 0 < h <= 200
    assert 1 <= len(icon["colors"]) <= 5
    tokens = set(TOKEN.findall(icon["svg"]))
    assert tokens and tokens <= set(icon["colors"]), f"tokens {tokens} vs colors {set(icon['colors'])}"
    # nothing but tokens and "none" paints
    for attr, value in re.findall(r'\b(fill|stroke)="([^"]*)"', icon["svg"]):
        assert value == "none" or TOKEN.fullmatch(value), f'{attr}="{value}"'
    root = ET.fromstring(_standalone(icon, icon["colors"]))         # well-formed XML
    assert all(el.tag.split("}")[-1] in icons.ELEMENTS | {"svg"} for el in root.iter())
    base = _png(_standalone(clean, clean["colors"]))
    assert base.getchannel("A").getextrema()[1] > 0, "the icon draws nothing"
    assert base.getbbox() is not None
    for slot, value in clean["colors"].items():                     # every colour slot can be seen
        other = "#00FF00" if value.upper() != "#00FF00" and not value.upper().startswith("#00F") else "#FF00FF"
        changed = _png(_standalone(clean, dict(clean["colors"], **{slot: other})))
        assert ImageChops.difference(base.convert("RGB"), changed.convert("RGB")).getbbox() is not None \
            or ImageChops.difference(base.getchannel("A"), changed.getchannel("A")).getbbox() is not None, \
            f"changing the colour slot “{slot}” changes nothing"


def test_ids_are_unique_across_the_library():
    seen: dict[str, str] = {}
    for path in FILES:
        for icon in json.loads(path.read_text(encoding="utf-8"))["icons"]:
            assert icon["id"] not in seen, f"{icon['id']} is in {seen[icon['id']]} and {path.name}"
            seen[icon["id"]] = path.name


def test_library_loads_everything_without_problems():
    lib = icons.library()
    assert lib["problems"] == [], lib["problems"]
    total = sum(len(json.loads(p.read_text(encoding="utf-8"))["icons"]) for p in FILES)
    assert len(lib["icons"]) == total
    orders = [c["order"] for c in lib["categories"]]
    assert orders == sorted(orders)


GOOD = {"id": "t_ok", "name": "Test", "keywords": "a b", "viewBox": "0 0 100 80", "colors": {"fill": "#aabbcc", "outline": "#112233"},
        "svg": '<g transform="translate(2 3) rotate(10 5 5)"><circle cx="50" cy="40" r="30" fill="{{fill}}" stroke="{{outline}}" '
               'stroke-width="3" opacity="0.9"/><path d="M10 10 L20 20 Q30 30 40 20 A5 5 0 0 1 50 30 Z" fill="none" stroke="{{outline}}" '
               'stroke-linecap="round" stroke-dasharray="4 2"/></g>'}


def test_validate_normalises_a_good_icon():
    clean = icons.validate_icon(GOOD)
    assert clean["colors"] == {"fill": "#AABBCC", "outline": "#112233"} and clean["width"] == 100 and clean["height"] == 80
    assert clean["svg"].startswith("<g transform=") and "{{fill}}" in clean["svg"]
    ET.fromstring(f"<g>{clean['svg']}</g>")


@pytest.mark.parametrize("patch, reason", [
    ({"svg": '<script>alert(1)</script><circle r="3" fill="{{fill}}" stroke="{{outline}}"/>'}, "not allowed"),
    ({"svg": '<circle r="3" fill="{{fill}}" stroke="{{outline}}" onclick="alert(1)"/>'}, "not allowed"),
    ({"svg": '<circle r="3" fill="{{fill}}" stroke="{{outline}}" style="fill:red"/>'}, "not allowed"),
    ({"svg": '<circle r="3" fill="{{fill}}" stroke="{{outline}}" id="x"/>'}, "not allowed"),
    ({"svg": '<a href="javascript:alert(1)"><circle r="3" fill="{{fill}}" stroke="{{outline}}"/></a>'}, "not allowed"),
    ({"svg": '<image href="http://x/y.png"/><circle r="3" fill="{{fill}}" stroke="{{outline}}"/>'}, "not allowed"),
    ({"svg": '<text>hi</text><circle r="3" fill="{{fill}}" stroke="{{outline}}"/>'}, "not allowed"),
    ({"svg": '<foreignObject/><circle r="3" fill="{{fill}}" stroke="{{outline}}"/>'}, "not allowed"),
    ({"svg": '<g>words<circle r="3" fill="{{fill}}" stroke="{{outline}}"/></g>'}, "text is not allowed"),
    ({"svg": '<circle r="3" fill="#FF0000" stroke="{{outline}}"/><rect width="2" height="2" fill="{{fill}}"/>'}, "token"),
    ({"svg": '<circle r="3" fill="url(#g)" stroke="{{outline}}"/><rect width="2" height="2" fill="{{fill}}"/>'}, "token"),
    ({"svg": '<circle r="3" fill="{{fill}}" stroke="{{glow}}"/>'}, "not in the icon"),
    ({"svg": '<circle r="3" fill="{{fill}}"/>'}, "never used"),
    ({"svg": '<circle r="3;" fill="{{fill}}" stroke="{{outline}}"/>'}, "must be a number"),
    ({"svg": '<circle r="3" fill="{{fill}}" stroke="{{outline}}" transform="translate(1) url(x)"/>'}, "transform"),
    ({"svg": '<path d="M0 0 L10 10 Q 5,5" fill="{{fill}}" stroke="{{outline}}"/>'}, "path command Q"),
    ({"svg": '<path d="L0 0 10 10" fill="{{fill}}" stroke="{{outline}}"/>'}, "start with M"),
    ({"svg": '<path d="M0 0 expression(1)" fill="{{fill}}" stroke="{{outline}}"/>'}, "path data"),
    ({"svg": '<circle r="3" fill="{{fill}}" stroke="{{outline}}"/><!-- c -->'}, "comments"),
    ({"svg": '<circle r="3" fill="{{fill}}" stroke="{{outline}}"/>&lt;'}, "entities"),
    ({"svg": '<circle r="3" fill="{{fill}}" stroke="{{outline}}">'}, "well-formed"),
    ({"svg": '<circle r="3" fill="{{fill}}" stroke="{{outline}}" opacity="2"/>'}, "0 to 1"),
    ({"svg": '<circle r="3" fill="{{fill}}" stroke="{{outline}}"><rect width="1" height="1" fill="none"/></circle>'}, "must not contain"),
    ({"svg": ""}, "svg is missing"),
    ({"viewBox": "0 0 300 100"}, "at most 200"),
    ({"viewBox": "10 10 100 100"}, "viewBox"),
    ({"id": "Bad-Id"}, "snake_case"),
    ({"colors": {}}, "1 to 5"),
    ({"colors": {"fill": "red", "outline": "#000000"}}, "#RRGGBB"),
    ({"colors": {f"c{i}": "#000000" for i in range(6)}}, "1 to 5"),
    ({"name": ""}, "name"),
])
def test_validation_rejects_anything_outside_the_rules(patch, reason):
    with pytest.raises(icons.IconError, match=reason):
        icons.validate_icon(dict(GOOD, **patch))


def test_bad_files_and_icons_are_left_out_not_fatal(tmp_path):
    (tmp_path / "ok.json").write_text(json.dumps({"category": "OK", "order": 2, "icons": [
        GOOD, dict(GOOD, id="t_evil", svg='<script/>'), dict(GOOD), dict(GOOD, id="t_two")]}), encoding="utf-8")
    (tmp_path / "broken.json").write_text('{"category": "X", "icons": [', encoding="utf-8")
    (tmp_path / "shape.json").write_text('{"icons": []}', encoding="utf-8")
    lib = icons.load_folder(tmp_path)
    assert sorted(lib["icons"]) == ["t_ok", "t_two"]
    reasons = {(p["file"], p["icon"]): p["reason"] for p in lib["problems"]}
    assert "not allowed" in reasons[("ok.json", "t_evil")]
    assert "already used" in reasons[("ok.json", "t_ok")]
    assert ("broken.json", None) in reasons and ("shape.json", None) in reasons


def test_render_svg_colours_and_width():
    svg = icons.render_svg("sym_star")
    root = ET.fromstring(svg)
    assert root.tag.endswith("svg") and root.get("viewBox") == "0 0 100 100" and "{{" not in svg
    default = icons.get("sym_star")["colors"]["fill"]
    assert default in svg
    red = icons.render_svg("sym_star", {"fill": "#ff0000", "nonsense": "#000000", "outline": "javascript:1"}, width=48)
    assert "#FF0000" in red and default not in red and "javascript" not in red and 'width="48"' in red and 'height="48"' in red
    a, b = _png(svg), _png(red)
    assert a.getpixel((48, 52))[:3] != b.getpixel((48, 52))[:3] and b.getpixel((48, 52))[:3] == (255, 0, 0)
    with pytest.raises(AnalysisError, match="no icon"):
        icons.render_svg("no_such_icon")


def test_api_lists_categories_with_cache_headers():
    r = client.get("/api/icons")
    assert r.status_code == 200 and "max-age" in r.headers["cache-control"]
    cats = r.json()["categories"]
    assert cats and all(c["icons"] for c in cats)
    sym = next(c for c in cats if c["id"] == "symbols")
    assert sym["name"] == "Symbols & shapes"
    icon = next(i for i in sym["icons"] if i["id"] == "sym_phosphate")
    assert set(icon) == {"id", "name", "keywords", "viewBox", "colors", "svg"}
    assert "<text" not in icon["svg"] and "{{fill}}" in icon["svg"]
    ids = [i["id"] for c in cats for i in c["icons"]]
    assert len(ids) == len(set(ids)) == len(icons.library()["icons"])


def test_icon_files_ship_with_the_package():
    text = (Path(__file__).resolve().parents[1] / "pyproject.toml").read_text(encoding="utf-8")
    assert '"icons/*.json"' in text
