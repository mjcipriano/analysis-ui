""""My icons": turning an SVG file of the user's into an icon of the same kind as
the built-in ones.

The file is treated as hostile. Nothing of its markup is copied: it is parsed,
the geometry of the drawing shapes is read as numbers, colours are read as
colours, and a new, flat drawing is written from those values only. So an
imported icon cannot hold scripts, event handlers, styles, links, references to
other files, embedded images, fonts, text or animations. The result is then
checked with the same strict rules as the built-in library (``check_icon``),
and it is checked again every time a figure that uses it is drawn, because a
project file can be edited by hand.

What is kept: paths, rectangles, circles, ellipses, lines, polylines and
polygons, their transforms (also through ``<use>`` of a shape in the same
file), fill and stroke (from attributes, ``style`` or simple CSS classes),
widths, dashes, caps, joins and opacity. A gradient becomes the average of its
colours; text must be converted to outlines in the drawing program first.
"""
from __future__ import annotations

import hashlib
import math
import re
from xml.etree import ElementTree as ET

from . import icons
from .core.errors import AnalysisError

MAX_FILE = 2 * 1024 * 1024        # bytes of the SVG file
MAX_NODES = 6000                  # elements visited (including through <use>)
MAX_SHAPES = 3000
MAX_DEPTH = 40
MAX_OUTPUT = 300_000              # characters of the drawing that is kept
MAX_SLOTS = 8                     # colours that can be changed
MAX_ICONS = 60                    # icons one figure may carry
BOX = 100.0                       # the longer side of the stored viewBox

_ID = re.compile(r"my_[0-9a-f]{8,32}\Z")
_HEX = re.compile(r"#[0-9A-Fa-f]{6}\Z")
_NUM = r"[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?"
_NUM_RE = re.compile(_NUM)
_SEP = re.compile(r"[\s,]*")
SHAPES = ("path", "rect", "circle", "ellipse", "line", "polyline", "polygon")
_CONTAINERS = ("svg", "g", "a", "switch")


class _Refused(AnalysisError):
    pass


# ----------------------------------------------------------------- the rules
def check_icon(icon) -> dict:
    """A stored user icon, checked and written again from its parsed form."""
    if not isinstance(icon, dict):
        raise AnalysisError("an imported icon is not an icon description.")
    iid = icon.get("id")
    if not isinstance(iid, str) or not _ID.match(iid):
        raise AnalysisError("an imported icon has no valid id.")
    name = _clean_name(icon.get("name"))
    m = re.fullmatch(rf"0 0 ({_NUM}) ({_NUM})", icon["viewBox"]) if isinstance(icon.get("viewBox"), str) else None
    colors, svg = icon.get("colors"), icon.get("svg")
    try:
        if not m:
            raise icons.IconError('viewBox must be "0 0 W H"')
        w, h = float(m.group(1)), float(m.group(2))
        if not (0 < w <= icons.MAX_SIDE and 0 < h <= icons.MAX_SIDE):
            raise icons.IconError("its size is out of range")
        if not isinstance(colors, dict) or not 1 <= len(colors) <= MAX_SLOTS \
                or not all(isinstance(k, str) and re.fullmatch(r"[a-z][a-z0-9_]{0,23}", k) and isinstance(v, str)
                           and _HEX.match(v) for k, v in colors.items()):
            raise icons.IconError("its colours are not #RRGGBB values")
        if not isinstance(svg, str) or not svg.strip() or len(svg) > MAX_OUTPUT:
            raise icons.IconError("its drawing is missing or too large")
        if "<!" in svg or "<?" in svg or "&" in svg:
            raise icons.IconError("its drawing holds more than shapes")
        root = ET.fromstring(f"<g>{svg}</g>")
        icons._walk(root, set(colors), set(), top=True)            # the built-in library's strict rules
    except (icons.IconError, ET.ParseError, ValueError, RecursionError) as exc:
        raise AnalysisError(f"the imported icon “{name}” cannot be used: {exc}. Import the SVG file again.") from None
    return {"id": iid, "name": name, "keywords": _clean_name(icon.get("keywords"), "", 200), "category": "my_icons",
            "viewBox": f"0 0 {w:g} {h:g}", "width": w, "height": h,
            "colors": {k: v.upper() for k, v in colors.items()}, "svg": icons._serialise(root)}


def of_figure(spec: dict) -> dict[str, dict]:
    """The checked user icons a layout spec carries (``spec["icons"]``), by id."""
    raw = spec.get("icons")
    if not raw:
        return {}
    if not isinstance(raw, list) or len(raw) > MAX_ICONS:
        raise AnalysisError(f"A figure can carry at most {MAX_ICONS} imported icons.")
    wanted = {str(e.get("icon")) for e in (spec.get("elements") or []) if isinstance(e, dict) and e.get("kind") == "icon"}
    return {c["id"]: c for c in (check_icon(i) for i in raw if isinstance(i, dict) and i.get("id") in wanted)}


def _clean_name(v, default="My icon", limit=60) -> str:
    text = "".join(ch for ch in str(v or "") if ch.isprintable() and ch not in "<>&\"'\\{}")
    return " ".join(text.split())[:limit] or default


# ------------------------------------------------------------------ values
def _local(tag) -> str:
    """The name of an element of the SVG namespace ("" for anything else)."""
    if not isinstance(tag, str):
        return ""
    if tag.startswith("{"):
        ns, _, name = tag[1:].partition("}")
        return name if ns == "http://www.w3.org/2000/svg" else ""
    return tag


def _numbers(text: str, limit: int = 20000) -> list[float]:
    out = []
    for m in _NUM_RE.finditer(str(text or "")):
        v = float(m.group(0))
        if not math.isfinite(v) or abs(v) > 1e7:
            raise _Refused("the drawing holds numbers that are out of range.")
        out.append(v)
        if len(out) > limit:
            raise _Refused("a shape of the drawing is too detailed.")
    return out


_UNITS = {"": 1.0, "px": 1.0, "pt": 96 / 72, "pc": 16.0, "mm": 96 / 25.4, "cm": 96 / 2.54, "in": 96.0, "em": 16.0}


def _length(text, default: float | None = 0.0, whole: float = 0.0) -> float | None:
    m = re.fullmatch(rf"\s*({_NUM})\s*(%|[a-z]{{0,2}})\s*", str(text if text is not None else ""))
    if not m:
        return default
    v = float(m.group(1))
    if m.group(2) == "%":
        v = v / 100 * whole
    else:
        v *= _UNITS.get(m.group(2), 1.0)
    return v if math.isfinite(v) and abs(v) <= 1e7 else default


def _f(v: float) -> str:
    text = f"{v:.6g}"
    return "0" if text in ("-0", "0") else text


_ARITY = {"M": 2, "L": 2, "H": 1, "V": 1, "C": 6, "S": 4, "Q": 4, "T": 2, "A": 7, "Z": 0}


def _path_data(d: str) -> str:
    """Path data read command by command and written again; drawing stops at the first fault (as browsers do)."""
    text, i, n = str(d or ""), 0, len(str(d or ""))
    if n > MAX_OUTPUT * 2:
        raise _Refused("a path of the drawing is too detailed.")
    out: list[str] = []
    command = None
    while True:
        i = _SEP.match(text, i).end()
        if i >= n:
            break
        ch = text[i]
        if ch.upper() in _ARITY and ch.isalpha():
            command, i = ch, i + 1
            if not out and command not in "Mm":
                break
            if _ARITY[command.upper()] == 0:
                out.append(command)
                command = None
                continue
        elif command is None:
            break
        values = []
        for k in range(_ARITY[command.upper()]):
            i = _SEP.match(text, i).end()
            if command.upper() == "A" and k in (3, 4):            # the two flags may be written without a space
                if i < n and text[i] in "01":
                    values.append(text[i])
                    i += 1
                    continue
                break
            m = _NUM_RE.match(text, i)
            if not m:
                break
            v = float(m.group(0))
            if not math.isfinite(v) or abs(v) > 1e7:
                raise _Refused("the drawing holds numbers that are out of range.")
            values.append(_f(v))
            i = m.end()
        if len(values) != _ARITY[command.upper()]:
            break
        out.append(command + " ".join(values))
        if command in "Mm":                                       # further pairs after a move are lines
            command = "L" if command == "M" else "l"
    return "".join(out)


IDENTITY = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)


def _mul(m, k):
    a, b, c, d, e, f = m
    g, h, i, j, x, y = k
    return (a * g + c * h, b * g + d * h, a * i + c * j, b * i + d * j, a * x + c * y + e, b * x + d * y + f)


def _transform(text) -> tuple:
    m = IDENTITY
    for name, args in re.findall(r"(matrix|translate|scale|rotate|skewX|skewY)\s*\(([^()]{0,400})\)", str(text or "")[:4000]):
        v = _numbers(args, 6)
        if name == "matrix" and len(v) == 6:
            t = tuple(v)
        elif name == "translate" and v:
            t = (1, 0, 0, 1, v[0], v[1] if len(v) > 1 else 0)
        elif name == "scale" and v:
            t = (v[0], 0, 0, v[1] if len(v) > 1 else v[0], 0, 0)
        elif name == "rotate" and v:
            c, s = math.cos(math.radians(v[0])), math.sin(math.radians(v[0]))
            t = (c, s, -s, c, 0, 0)
            if len(v) == 3:
                t = _mul(_mul((1, 0, 0, 1, v[1], v[2]), t), (1, 0, 0, 1, -v[1], -v[2]))
        elif name in ("skewX", "skewY") and v:
            k = math.tan(math.radians(v[0]))
            t = (1, 0, k, 1, 0, 0) if name == "skewX" else (1, k, 0, 1, 0, 0)
        else:
            continue
        m = _mul(m, t)
        if not all(math.isfinite(x) and abs(x) < 1e9 for x in m):
            raise _Refused("the drawing has a transform that is out of range.")
    return m


_STYLE_KEYS = ("fill", "stroke", "stroke-width", "stroke-linecap", "stroke-linejoin", "stroke-dasharray", "fill-rule",
               "fill-opacity", "stroke-opacity", "opacity", "display", "visibility", "color", "stop-color")
_INHERITED = ("fill", "stroke", "stroke-width", "stroke-linecap", "stroke-linejoin", "stroke-dasharray", "fill-rule",
              "fill-opacity", "stroke-opacity", "visibility", "color")


def _declarations(text: str) -> dict:
    out = {}
    for part in str(text or "")[:4000].split(";"):
        key, sep, value = part.partition(":")
        key = key.strip().lower()
        if sep and key in _STYLE_KEYS:
            out[key] = value.replace("!important", "").strip()
    return out


def _css(root) -> list[tuple[int, str, dict]]:
    """The rules of simple selectors (tag, .class, #id) in the file's style sheets."""
    rules = []
    text = " ".join(el.text or "" for el in root.iter() if _local(el.tag) == "style")[:200_000]
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    text = re.sub(r"@[^;{}]{0,500};", " ", text)                      # @import and the like: never followed
    for selectors, body in re.findall(r"([^{}]+)\{([^{}]*)\}", text):
        decl = _declarations(body)
        if not decl:
            continue
        for sel in selectors.split(","):
            sel = sel.strip()
            m = re.fullmatch(r"([a-zA-Z]*)(?:([.#])([\w-]+))?", sel)
            if not m or not (m.group(1) or m.group(2)):
                continue
            rank = {"#": 2, ".": 1, None: 0}[m.group(2)]
            rules.append((rank, sel, decl))
        if len(rules) > 2000:
            break
    rules.sort(key=lambda r: r[0])
    return rules


def _style_of(el, tag: str, inherited: dict, rules) -> dict:
    style = {k: v for k, v in inherited.items() if k in _INHERITED}
    own = {k: el.get(k) for k in _STYLE_KEYS if el.get(k) is not None}
    classes, eid = str(el.get("class") or "").split(), el.get("id")
    for _rank, sel, decl in rules:
        name, mark, value = sel, "", ""
        for m in (".", "#"):
            if m in sel:
                name, _, value = sel.partition(m)
                mark = m
        if name and name != tag:
            continue
        if (mark == "." and value not in classes) or (mark == "#" and value != eid):
            continue
        own.update(decl)
    own.update(_declarations(el.get("style")))
    for k, v in own.items():
        v = str(v).strip()
        if v and v.lower() != "inherit":
            style[k] = v
    return style


def _colour(text: str) -> tuple[str | None, float]:
    """(#RRGGBB or None for "no paint", the colour's own opacity)."""
    from PIL import ImageColor
    t = str(text or "").strip().lower()
    if t in ("none", "transparent", ""):
        return None, 1.0
    if len(t) > 60:
        return "#000000", 1.0
    m = re.fullmatch(r"rgba?\(\s*([\d.]+%?)[\s,]+([\d.]+%?)[\s,]+([\d.]+%?)(?:[\s,/]+([\d.]+%?))?\s*\)", t)
    try:
        if m:
            def channel(x, top=255.0):
                return float(x[:-1]) / 100 * top if x.endswith("%") else float(x)
            r, g, b = (int(min(max(channel(x), 0), 255) + 0.5) for x in m.groups()[:3])
            a = 1.0 if m.group(4) is None else min(max(channel(m.group(4), 1.0), 0.0), 1.0)
            return f"#{r:02X}{g:02X}{b:02X}", a
        v = ImageColor.getrgb(t)
    except ValueError:
        return "#000000", 1.0
    return f"#{v[0]:02X}{v[1]:02X}{v[2]:02X}", (v[3] / 255 if len(v) > 3 else 1.0)


def _href(el) -> str:
    """A reference to another element of the same file ("" for anything that points elsewhere)."""
    v = str(el.get("href") or el.get("{http://www.w3.org/1999/xlink}href") or "").strip()
    return v[1:] if v.startswith("#") else ""


def _gradient(gid: str, ids: dict, rules, seen: int = 0) -> str | None:
    el = ids.get(gid)
    if el is None or _local(el.tag) not in ("linearGradient", "radialGradient") or seen > 8:
        return None
    colours = []
    for stop in el:
        if _local(stop.tag) == "stop":
            colour = _colour(_style_of(stop, "stop", {}, rules).get("stop-color", "#000000"))[0]
            if colour:
                colours.append([int(colour[i:i + 2], 16) for i in (1, 3, 5)])
    if not colours:
        return _gradient(_href(el), ids, rules, seen + 1)
    return "#" + "".join(f"{round(sum(c[i] for c in colours) / len(colours)):02X}" for i in range(3))


# ------------------------------------------------------------------ reading
def _parse(content: bytes):
    if len(content) > MAX_FILE:
        raise _Refused(f"the SVG file is larger than {MAX_FILE // (1024 * 1024)} MB.")
    try:
        if content[:2] in (b"\xff\xfe", b"\xfe\xff"):
            text = content.decode("utf-16")
        else:
            text = content.decode("utf-8-sig")
    except UnicodeError:
        raise _Refused("the file is not a text SVG file (save it as plain SVG, UTF-8).") from None
    # a plain document type line is common and harmless to drop; declarations of entities are refused
    text = re.sub(r"<!DOCTYPE[^\[>]{0,500}>", " ", text, flags=re.I)
    if re.search(r"<!\s*(DOCTYPE|ENTITY)", text, flags=re.I):
        raise _Refused("the file declares its own entities, which is not accepted. Save it again as a plain SVG.")
    text = re.sub(r"^\s*<\?xml[^>]{0,200}\?>", "", text)
    try:
        root = ET.fromstring(text)
    except (ET.ParseError, ValueError, RecursionError):
        raise _Refused("the file is not a readable SVG drawing.") from None
    if _local(root.tag) != "svg":
        raise _Refused("the file is not an SVG drawing.")
    return root


class _Reader:
    def __init__(self, root, size):
        self.ids = {}
        for el in root.iter():
            if el.get("id"):
                self.ids.setdefault(el.get("id"), el)
        self.rules = _css(root)
        self.size = size
        self.visited = 0
        self.shapes: list[dict] = []
        self.dropped: set[str] = set()

    def walk(self, el, matrix, style, opacity, depth=0, via_use=False):
        self.visited += 1
        if self.visited > MAX_NODES or depth > MAX_DEPTH:
            raise _Refused("the drawing has too many parts; simplify it first.")
        tag = _local(el.tag)
        if any(k.lower().startswith("on") for k in el.attrib):
            self.dropped.add("scripts and event handlers")
        if tag in ("script", "handler"):
            self.dropped.add("scripts and event handlers")
            return
        if tag == "image":
            self.dropped.add("embedded and linked pictures")
            return
        if tag in ("text", "textPath"):
            self.dropped.add("text (turn text into outlines in your drawing program to keep it)")
            return
        if tag == "foreignObject":
            self.dropped.add("embedded web content")
            return
        if tag in ("animate", "animateTransform", "animateMotion", "set"):
            self.dropped.add("animations")
            return
        if tag not in _CONTAINERS + SHAPES + ("use", "symbol"):
            return                                                  # defs, gradients, metadata, filters …
        if tag == "symbol" and not via_use:
            return
        if tag == "a":
            self.dropped.add("links")
        style = _style_of(el, tag, style, self.rules)
        if style.get("display", "").lower() == "none":
            return
        for key in ("filter", "mask", "clip-path"):
            if el.get(key) not in (None, "none"):
                self.dropped.add("filters, masks and clipping")
        matrix = _mul(matrix, _transform(el.get("transform")))
        own = _length(style.get("opacity"), 1.0, 1.0)
        opacity *= min(max(own, 0.0), 1.0)
        if tag == "use":
            target = self.ids.get(_href(el))
            if target is None:
                self.dropped.add("references to other files")
                return
            matrix = _mul(matrix, (1, 0, 0, 1, _length(el.get("x"), 0.0, self.size[0]),
                                   _length(el.get("y"), 0.0, self.size[1])))
            self.walk(target, matrix, style, opacity, depth + 1, True)
        elif tag in SHAPES:
            self.shape(el, tag, matrix, style, opacity)
        else:
            if tag == "svg" and depth:
                matrix = _mul(matrix, (1, 0, 0, 1, _length(el.get("x"), 0.0, self.size[0]),
                                       _length(el.get("y"), 0.0, self.size[1])))
            for child in el:
                self.walk(child, matrix, style, opacity, depth + 1)

    def shape(self, el, tag, matrix, style, opacity):
        if style.get("visibility", "").lower() in ("hidden", "collapse"):
            return
        w, h = self.size
        g: dict = {}
        if tag == "path":
            g["d"] = _path_data(el.get("d"))
            if not g["d"]:
                return
        elif tag == "rect":
            g = {"x": _length(el.get("x"), 0.0, w), "y": _length(el.get("y"), 0.0, h),
                 "width": _length(el.get("width"), 0.0, w), "height": _length(el.get("height"), 0.0, h)}
            if g["width"] <= 0 or g["height"] <= 0:
                return
            rx, ry = _length(el.get("rx"), None, w), _length(el.get("ry"), None, h)
            if rx or ry:
                g["rx"], g["ry"] = max(rx if rx is not None else ry, 0.0), max(ry if ry is not None else rx, 0.0)
        elif tag == "circle":
            g = {"cx": _length(el.get("cx"), 0.0, w), "cy": _length(el.get("cy"), 0.0, h),
                 "r": _length(el.get("r"), 0.0, math.hypot(w, h) / math.sqrt(2))}
            if g["r"] <= 0:
                return
        elif tag == "ellipse":
            g = {"cx": _length(el.get("cx"), 0.0, w), "cy": _length(el.get("cy"), 0.0, h),
                 "rx": _length(el.get("rx"), 0.0, w), "ry": _length(el.get("ry"), 0.0, h)}
            if g["rx"] <= 0 or g["ry"] <= 0:
                return
        elif tag == "line":
            g = {"x1": _length(el.get("x1"), 0.0, w), "y1": _length(el.get("y1"), 0.0, h),
                 "x2": _length(el.get("x2"), 0.0, w), "y2": _length(el.get("y2"), 0.0, h)}
        else:
            v = _numbers(el.get("points"))
            if len(v) < 4:
                return
            g["points"] = " ".join(_f(x) for x in v[:len(v) // 2 * 2])

        def paint(key, default):
            value = style.get(key, default)
            ref = re.match(r"\s*url\(\s*['\"]?#([^)'\"\s]+)", value)
            if ref:
                flat = _gradient(ref.group(1), self.ids, self.rules)
                self.dropped.add("gradients and patterns (replaced by one colour)")
                return (flat or "#888888"), 1.0
            if value.strip().lower().startswith("url("):
                self.dropped.add("references to other files")
                return None, 1.0
            if value.strip().lower() == "currentcolor":
                value = style.get("color", "#000000")
            return _colour(value)

        fill, fill_a = paint("fill", "#000000")
        stroke, stroke_a = paint("stroke", "none")
        if tag == "line":
            fill = None
        width = _length(style.get("stroke-width"), 1.0, math.hypot(w, h) / math.sqrt(2))
        if width <= 0:
            stroke = None
        if not fill and not stroke:
            return
        a: dict = {k: (v if isinstance(v, str) else _f(v)) for k, v in g.items()}
        fo = fill_a * min(max(_length(style.get("fill-opacity"), 1.0, 1.0), 0.0), 1.0)
        so = stroke_a * min(max(_length(style.get("stroke-opacity"), 1.0, 1.0), 0.0), 1.0)
        extra = {}
        if fill and fo < 0.999:
            extra["fill-opacity"] = _f(round(fo, 3))
        if fill and style.get("fill-rule") == "evenodd":
            extra["fill-rule"] = "evenodd"
        if stroke:
            extra["stroke-width"] = _f(width)
            if so < 0.999:
                extra["stroke-opacity"] = _f(round(so, 3))
            if style.get("stroke-linecap") in ("round", "square"):
                extra["stroke-linecap"] = style["stroke-linecap"]
            if style.get("stroke-linejoin") in ("round", "bevel"):
                extra["stroke-linejoin"] = style["stroke-linejoin"]
            dash = style.get("stroke-dasharray", "none")
            if dash != "none":
                v = _numbers(dash, 40)
                if v and any(x > 0 for x in v):
                    extra["stroke-dasharray"] = " ".join(_f(abs(x)) for x in v)
        if opacity < 0.999:
            extra["opacity"] = _f(round(opacity, 3))
        self.shapes.append({"tag": tag, "geometry": a, "fill": fill, "stroke": stroke, "extra": extra, "matrix": matrix})
        if len(self.shapes) > MAX_SHAPES:
            raise _Refused("the drawing has too many shapes; simplify it first.")


def _slots(shapes) -> tuple[dict, dict]:
    """({slot: colour}, {colour used in the file: slot}). The most used colours get their own slot; when there are
    more than ``MAX_SLOTS`` the rest join the nearest of them."""
    count: dict[str, int] = {}
    for s in shapes:
        for colour in (s["fill"], s["stroke"]):
            if colour:
                count[colour] = count.get(colour, 0) + 1
    ranked = sorted(count, key=lambda c: -count[c])
    main = ranked[:MAX_SLOTS]
    order = [c for c in count if c in main]                       # in the order of the drawing
    colors = {f"color{i + 1}": c for i, c in enumerate(order)}
    slot_of = {c: k for k, c in colors.items()}
    for c in ranked[MAX_SLOTS:]:
        rgb = [int(c[i:i + 2], 16) for i in (1, 3, 5)]
        nearest = min(order, key=lambda m: sum((rgb[j] - int(m[1 + 2 * j:3 + 2 * j], 16)) ** 2 for j in range(3)))
        slot_of[c] = slot_of[nearest]
    return colors, slot_of


def import_svg(filename: str, content: bytes, name: str = "") -> dict:
    """``{"icon": {...}, "notes": [...]}`` for an SVG file, or AnalysisError with the reason."""
    root = _parse(content)
    vb = _numbers(root.get("viewBox"), 4) if root.get("viewBox") else []
    if len(vb) == 4 and vb[2] > 0 and vb[3] > 0:
        x0, y0, w, h = vb
    else:
        x0, y0 = 0.0, 0.0
        w, h = _length(root.get("width"), None), _length(root.get("height"), None)
        if not w or not h or w <= 0 or h <= 0:
            raise _Refused("the SVG file says neither its viewBox nor its width and height.")
    k = BOX / max(w, h)
    W, H = max(round(w * k, 3), 0.5), max(round(h * k, 3), 0.5)
    reader = _Reader(root, (w, h))
    try:
        reader.walk(root, (k, 0.0, 0.0, k, -x0 * k, -y0 * k), {}, 1.0)
    except RecursionError:
        raise _Refused("the drawing is nested too deeply.") from None
    if not reader.shapes:
        extra = f" (left out: {', '.join(sorted(reader.dropped))})" if reader.dropped else ""
        raise _Refused(f"the file holds no shapes that can be used{extra}.")
    colors, slot_of = _slots(reader.shapes)
    parts = []
    for s in reader.shapes:
        attrs = dict(s["geometry"])
        attrs["fill"] = "{{%s}}" % slot_of[s["fill"]] if s["fill"] else "none"
        if s["stroke"]:
            attrs["stroke"] = "{{%s}}" % slot_of[s["stroke"]]
        attrs.update(s["extra"])
        if s["matrix"] != IDENTITY:
            attrs["transform"] = "matrix(%s)" % " ".join(_f(v) for v in s["matrix"])
        parts.append(f"<{s['tag']}" + "".join(f' {key}="{value}"' for key, value in attrs.items()) + "/>")
    svg = "".join(parts)
    if len(svg) > MAX_OUTPUT:
        raise _Refused("the drawing is too detailed for an icon; simplify it first.")
    stem = re.sub(r"\.svgz?$", "", str(filename or "").replace("\\", "/").rsplit("/", 1)[-1], flags=re.I)
    label = _clean_name(name or stem.replace("_", " ").replace("-", " "))
    digest = hashlib.sha256((svg + repr(sorted(colors.items()))).encode("utf-8")).hexdigest()[:16]
    icon = check_icon({"id": f"my_{digest}", "name": label, "keywords": "my icons imported", "viewBox": f"0 0 {W:g} {H:g}",
                       "colors": colors, "svg": svg})
    notes = [f"Left out: {', '.join(sorted(reader.dropped))}."] if reader.dropped else []
    return {"icon": icon, "notes": notes}
