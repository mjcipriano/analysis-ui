"""The biology icon library: original SVG drawings with editable colour slots.

Every ``<category_id>.json`` file in this folder holds one category::

    {"category": "Cells", "order": 10, "icons": [
      {"id": "cell_animal", "name": "Animal cell", "keywords": "eukaryote cytoplasm generic",
       "viewBox": "0 0 100 100",
       "colors": {"fill": "#F6D7B0", "accent": "#E07A5F", "detail": "#81B29A", "outline": "#3D405B"},
       "svg": "<ellipse cx=\\"50\\" cy=\\"50\\" rx=\\"44\\" ry=\\"36\\" fill=\\"{{fill}}\\" .../>"}]}

``svg`` is the inner markup only. Colours appear only as ``{{slot}}`` tokens
(keys of the icon's ``colors``) or ``none``, so an icon can be recoloured by
substituting other colours. See ``docs/icons.md`` for the full format.

The files are data, and they are still validated strictly on load: only a
small set of shape elements and presentation attributes is accepted, with
values that match a tight pattern each, so a malformed or hostile icon can
never put scripts, links, styles or other markup into a page or an export.
An icon that fails is left out of the library and listed by ``problems()``.
"""
from __future__ import annotations

import json
import re
import threading
from pathlib import Path
from xml.etree import ElementTree as ET

from ..core.errors import AnalysisError

FOLDER = Path(__file__).resolve().parent
MAX_SIDE = 200
MAX_SLOTS = 5
MAX_SVG_CHARS = 60_000
ELEMENTS = {"g", "path", "circle", "ellipse", "rect", "line", "polyline", "polygon"}

_ID = re.compile(r"[a-z][a-z0-9_]{0,63}\Z")
_SLOT = re.compile(r"[a-z][a-z0-9_]{0,23}\Z")
_HEX = re.compile(r"#[0-9A-Fa-f]{6}\Z")
_TOKEN = re.compile(r"\{\{([^{}]*)\}\}")
_N = r"[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?"
_NUMBER = re.compile(rf"\s*{_N}\s*\Z")
_NUMBERS = re.compile(rf"\s*(?:{_N}[\s,]*)*\Z")
_PATH = re.compile(r"[MmLlHhVvCcSsQqTtAaZz0-9eE\s,.+-]*\Z")
_TRANSFORM = re.compile(r"\s*(?:(?:translate|scale|rotate|skewX|skewY|matrix)\s*\([-+0-9eE.,\s]*\)[\s,]*)*\Z")
_UNIT = re.compile(rf"\s*{_N}\s*\Z")

_GEOMETRY = {
    "path": {"d"},
    "circle": {"cx", "cy", "r"},
    "ellipse": {"cx", "cy", "rx", "ry"},
    "rect": {"x", "y", "width", "height", "rx", "ry"},
    "line": {"x1", "y1", "x2", "y2"},
    "polyline": {"points"},
    "polygon": {"points"},
    "g": set(),
}
_PAINT = {"fill", "stroke"}
_KEYWORDS = {
    "stroke-linecap": {"butt", "round", "square"},
    "stroke-linejoin": {"miter", "round", "bevel"},
    "fill-rule": {"nonzero", "evenodd"},
}
_OPACITY = {"opacity", "fill-opacity", "stroke-opacity"}
_COMMON = _PAINT | set(_KEYWORDS) | _OPACITY | {"stroke-width", "stroke-dasharray", "transform"}


class IconError(ValueError):
    """An icon that breaks the format rules."""


_ARITY = {"M": 2, "L": 2, "H": 1, "V": 1, "C": 6, "S": 4, "Q": 4, "T": 2, "A": 7, "Z": 0}
_PATH_TOKEN = re.compile(rf"([MmLlHhVvCcSsQqTtAaZz])|({_N})")


def _check_path(d: str) -> None:
    """Path data must be complete: browsers stop drawing (and log an error) at a command with too few numbers."""
    if not _PATH.match(d):
        raise IconError("the path data holds characters that are not path commands or numbers")
    command, count, first = None, 0, True

    def close():
        if command is None:
            return
        need = _ARITY[command.upper()]
        if (need == 0 and count) or (need and (count == 0 or count % need)):
            raise IconError(f"path command {command} has {count} numbers (it takes {need} at a time)")
    for m in _PATH_TOKEN.finditer(d):
        if m.group(1):
            close()
            command, count = m.group(1), 0
            if first and command not in "Mm":
                raise IconError("path data must start with M")
            first = False
        else:
            if command is None:
                raise IconError("path data must start with M")
            count += 1
    close()
    if first:
        raise IconError("the path data is empty")


def _check_attr(tag: str, name: str, value: str, slots: set[str]) -> None:
    if name in _PAINT:
        if value == "none":
            return
        m = _TOKEN.fullmatch(value)
        if not m:
            raise IconError(f'{name}="{value[:40]}" must be a {{{{slot}}}} token or "none"')
        if m.group(1) not in slots:
            raise IconError(f"colour slot “{m.group(1)}” is not in the icon's colors")
        return
    if "{" in value or "}" in value:
        raise IconError(f"a colour token may only be the value of fill or stroke (found in {name})")
    if name in _KEYWORDS:
        if value not in _KEYWORDS[name]:
            raise IconError(f'{name}="{value[:40]}" is not allowed')
    elif name in _OPACITY:
        if not _NUMBER.match(value) or not 0 <= float(value) <= 1:
            raise IconError(f'{name}="{value[:40]}" must be a number from 0 to 1')
    elif name == "stroke-width":
        if not _UNIT.match(value) or float(value) < 0:
            raise IconError(f'stroke-width="{value[:40]}" must be a number')
    elif name == "stroke-dasharray":
        if value != "none" and not _NUMBERS.match(value):
            raise IconError(f'stroke-dasharray="{value[:40]}" must be a list of numbers')
    elif name == "transform":
        if not _TRANSFORM.match(value):
            raise IconError("transform holds something other than translate/scale/rotate/skew/matrix")
    elif name == "d":
        _check_path(value)
    elif name == "points":
        if not _NUMBERS.match(value):
            raise IconError("points must be a list of numbers")
    elif name in _GEOMETRY[tag]:
        if not _NUMBER.match(value):
            raise IconError(f'{name}="{value[:40]}" must be a number')
    else:
        raise IconError(f"attribute “{name}” is not allowed on <{tag}>")


def _walk(el: ET.Element, slots: set[str], used: set[str], top: bool = False) -> None:
    if not top:
        tag = el.tag
        if not isinstance(tag, str) or tag not in ELEMENTS:
            raise IconError(f"element <{str(tag)[:40]}> is not allowed")
        for name, value in el.attrib.items():
            if name not in _COMMON and name not in _GEOMETRY[tag]:
                raise IconError(f"attribute “{name[:40]}” is not allowed on <{tag}>")
            _check_attr(tag, name, value, slots)
            m = _TOKEN.fullmatch(value)
            if m:
                used.add(m.group(1))
        if tag != "g" and len(el):
            raise IconError(f"<{tag}> must not contain other elements")
    if (el.text or "").strip() or (not top and (el.tail or "").strip()):
        raise IconError("text is not allowed in an icon")
    for child in el:
        _walk(child, slots, used)


def _serialise(el: ET.Element) -> str:
    """Canonical markup of the validated tree: nothing but what was checked."""
    out = []
    for child in el:
        attrs = "".join(f' {k}="{v.strip()}"' for k, v in child.attrib.items())
        if len(child):
            out.append(f"<{child.tag}{attrs}>{_serialise(child)}</{child.tag}>")
        else:
            out.append(f"<{child.tag}{attrs}/>")
    return "".join(out)


def validate_icon(icon) -> dict:
    """Check one icon description and return its clean form (the ``svg`` is
    re-written from the parsed tree). Raises ``IconError`` with the reason."""
    if not isinstance(icon, dict):
        raise IconError("an icon must be an object")
    iid = icon.get("id")
    if not isinstance(iid, str) or not _ID.match(iid):
        raise IconError("id must be lowercase snake_case (letters, digits, underscores)")
    name = icon.get("name")
    if not isinstance(name, str) or not name.strip() or len(name) > 80:
        raise IconError("name is missing")
    keywords = icon.get("keywords", "")
    if not isinstance(keywords, str) or len(keywords) > 400:
        raise IconError("keywords must be a short string")
    vb = icon.get("viewBox")
    m = re.fullmatch(rf"0 0 ({_N}) ({_N})", vb) if isinstance(vb, str) else None
    if not m:
        raise IconError('viewBox must be "0 0 W H"')
    w, h = float(m.group(1)), float(m.group(2))
    if not (0 < w <= MAX_SIDE and 0 < h <= MAX_SIDE):
        raise IconError(f"viewBox width and height must be above 0 and at most {MAX_SIDE}")
    colors = icon.get("colors")
    if not isinstance(colors, dict) or not 1 <= len(colors) <= MAX_SLOTS:
        raise IconError(f"colors must hold 1 to {MAX_SLOTS} slots")
    clean = {}
    for slot, value in colors.items():
        if not isinstance(slot, str) or not _SLOT.match(slot):
            raise IconError(f"colour slot name “{str(slot)[:40]}” must be lowercase snake_case")
        if not isinstance(value, str) or not _HEX.match(value):
            raise IconError(f"colour of slot “{slot}” must be #RRGGBB")
        clean[slot] = value.upper()
    svg = icon.get("svg")
    if not isinstance(svg, str) or not svg.strip():
        raise IconError("svg is missing")
    if len(svg) > MAX_SVG_CHARS:
        raise IconError(f"svg is longer than {MAX_SVG_CHARS} characters")
    if "<!" in svg or "<?" in svg or "&" in svg:
        raise IconError("svg must not contain comments, declarations, processing instructions or entities")
    try:
        root = ET.fromstring(f"<g>{svg}</g>")
    except ET.ParseError as exc:
        raise IconError(f"svg is not well-formed XML ({exc})") from None
    if not len(root):
        raise IconError("svg holds no shapes")
    used: set[str] = set()
    _walk(root, set(clean), used, top=True)
    if not used:
        raise IconError("svg uses none of its colour slots")
    unused = set(clean) - used
    if unused:
        raise IconError(f"colour slot “{sorted(unused)[0]}” is never used in the svg")
    return {"id": iid, "name": name.strip(), "keywords": " ".join(keywords.split()), "viewBox": f"0 0 {w:g} {h:g}",
            "width": w, "height": h, "colors": clean, "svg": _serialise(root)}


# ------------------------------------------------------------------ library
_LOCK = threading.Lock()
_CACHE: dict = {"stamp": None, "library": None}


def _stamp(folder: Path):
    try:
        return tuple(sorted((p.name, p.stat().st_mtime_ns, p.stat().st_size) for p in folder.glob("*.json")))
    except OSError:
        return ()


def load_folder(folder: Path) -> dict:
    """Read and validate every category file of a folder. Returns
    ``{"categories": [...], "icons": {id: icon}, "problems": [...]}``; each
    problem is ``{"file", "icon", "reason"}`` (``icon`` is None for a problem
    with the file itself)."""
    categories, by_id, problems = [], {}, []
    for path in sorted(folder.glob("*.json")):
        cid = path.stem
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            problems.append({"file": path.name, "icon": None, "reason": f"not readable JSON ({type(exc).__name__})"})
            continue
        if not isinstance(doc, dict) or not isinstance(doc.get("category"), str) or not doc["category"].strip() \
                or not isinstance(doc.get("icons"), list):
            problems.append({"file": path.name, "icon": None, "reason": 'needs "category" (a name) and "icons" (a list)'})
            continue
        if not _ID.match(cid):
            problems.append({"file": path.name, "icon": None, "reason": "the file name must be lowercase snake_case"})
            continue
        order = doc.get("order")
        order = float(order) if isinstance(order, (int, float)) and not isinstance(order, bool) else 1000.0
        icons = []
        for n, raw in enumerate(doc["icons"]):
            who = raw.get("id") if isinstance(raw, dict) and isinstance(raw.get("id"), str) else f"#{n + 1}"
            try:
                icon = validate_icon(raw)
                if icon["id"] in by_id:
                    raise IconError(f"the id is already used in {by_id[icon['id']]['category']}.json")
            except IconError as exc:
                problems.append({"file": path.name, "icon": who, "reason": str(exc)})
                continue
            icon["category"] = cid
            by_id[icon["id"]] = icon
            icons.append(icon)
        categories.append({"id": cid, "name": doc["category"].strip()[:60], "order": order, "icons": icons})
    categories.sort(key=lambda c: (c["order"], c["name"]))
    return {"categories": categories, "icons": by_id, "problems": problems}


def library() -> dict:
    """The validated library (re-read when a file in the folder changes)."""
    stamp = _stamp(FOLDER)
    with _LOCK:
        if _CACHE["stamp"] != stamp or _CACHE["library"] is None:
            _CACHE["library"] = load_folder(FOLDER)
            _CACHE["stamp"] = stamp
        return _CACHE["library"]


def problems() -> list[dict]:
    return library()["problems"]


def get(icon_id) -> dict:
    icon = library()["icons"].get(str(icon_id))
    if icon is None:
        raise AnalysisError(f"There is no icon “{str(icon_id)[:60]}” in the icon library.")
    return icon


def resolve_colors(icon: dict, colors=None) -> dict:
    """The icon's colours with valid overrides applied (unknown slots and
    anything that is not #RRGGBB are ignored)."""
    out = dict(icon["colors"])
    if isinstance(colors, dict):
        for slot, value in colors.items():
            if slot in out and isinstance(value, str) and _HEX.match(value.strip()):
                out[slot] = value.strip().upper()
    return out


def inner_svg(icon: dict, colors=None) -> str:
    """The icon's shapes with its colours filled in."""
    resolved = resolve_colors(icon, colors)
    return _TOKEN.sub(lambda m: resolved[m.group(1)], icon["svg"])


def render_svg(icon_id, colors=None, width=None) -> str:
    """A standalone SVG document of one icon. ``colors`` overrides colour
    slots ({slot: "#RRGGBB"}); ``width`` is the width in px (the height
    follows the icon's shape; default: the viewBox size)."""
    icon = get(icon_id)
    w = float(width) if width else icon["width"]
    if not 0 < w <= 20000:
        raise AnalysisError("The icon width must be above 0.")
    h = w * icon["height"] / icon["width"]
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{icon["viewBox"]}" width="{w:g}" height="{h:g}">'
            f'{inner_svg(icon, colors)}</svg>')


def catalog() -> dict:
    """What ``GET /api/icons`` answers."""
    lib = library()
    return {"categories": [
        {"id": c["id"], "name": c["name"],
         "icons": [{k: i[k] for k in ("id", "name", "keywords", "viewBox", "colors", "svg")} for i in c["icons"]]}
        for c in lib["categories"] if c["icons"]]}
