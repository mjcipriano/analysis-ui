"""Free elements of a figure layout: text boxes, icons, shapes and small
images drawn above all panels, anywhere on the page.

A layout carries them as an ordered list (first = bottom, last = top)::

    "elements": [
      {"kind": "text", "x": 0.62, "y": 0.10, "text": "IFN-γ → STAT1^{P}\\nline two",
       "font": "Inter", "size": 9, "bold": false, "italic": false, "underline": false,
       "color": "#111111", "align": "left" | "center" | "right", "rotation": 0,
       "background": "" | "#FFFFFF", "border": "" | "#333333", "border_width": 0.75,
       "padding": 3, "line_spacing": 1.2, "opacity": 1, "w": 0.3 (optional: wrap to this width)},
      {"kind": "icon", "icon": "cell_animal", "x": 0.55, "y": 0.2, "w": 0.12, "rotation": 0,
       "flip_h": false, "flip_v": false, "opacity": 1, "colors": {"fill": "#FFD0D0"}},
      {"kind": "shape", "shape": "line" | "arrow" | "curve", "x": 0.1, "y": 0.1, "x2": 0.3, "y2": 0.1,
       "head": "none" | "triangle" | "open" | "tbar" | "circle", "tail": (the same), "head_size": 0 (pt; 0 = automatic),
       "bend": 0.25, "stroke": "#111111", "width": 1.25, "dash": "solid" | "dashed" | "dotted", "opacity": 1},
      {"kind": "shape", "shape": "rect" | "roundrect" | "ellipse" | "bracket" | "brace", "x": 0.1, "y": 0.1,
       "w": 0.2, "h": 0.1, "rotation": 0, "flip_h": false, "radius": 6 (pt, roundrect), "stroke": "#111111",
       "width": 1, "dash": "solid", "fill": "" | "#FFEEAA", "fill_opacity": 1, "opacity": 1},
      {"kind": "image", "src": "data:image/png;base64,…", "x": 0.8, "y": 0.02, "w": 0.1, "rotation": 0,
       "flip_h": false, "flip_v": false, "opacity": 1, "name": "Logo"}]

**Units.** ``x``, ``y``, ``x2``, ``y2``, ``w`` and ``h`` are all fractions of
the figure WIDTH, measured from the top-left corner of the page (so ``y`` runs
from 0 to height / width). One unit for both axes keeps a drawing in shape
when the page is made wider or gets more rows. Text sizes, line widths, corner
radii and paddings are points on the page. ``rotation`` is in degrees,
clockwise, about the centre of the element (text: about the middle of its
block at its anchor ``x``).

* ``text``: ``x`` is the left edge, centre or right edge of the block
  (following ``align``), ``y`` its top. Without ``w`` lines break only at
  "\\n". With ``w`` (the width of the text block, a fraction of the figure
  width like every other length) the text is also wrapped at spaces to that
  width — by ``wrap_text``, with the metrics of the real font files, so the
  line breaks are the same in every export; a word wider than the block is
  not cut. The preview asks for the same breaks (``wrap_lines``). ``^{…}``
  and ``_{…}`` give superscript and subscript. ``font`` is one of the
  installed families that graphs offer; characters it has no glyph for (Greek
  letters or arrows in some families) are set in a similar font that has them.
* ``icon``: an icon of the library (``icons``), or one the user imported (id ``my_…``, carried by the layout as
  ``icons``; see ``my_icons``); its height follows its shape.
* ``line`` / ``arrow`` / ``curve`` run from (x, y) to (x2, y2); ``head`` is
  drawn at (x2, y2), ``tail`` at (x, y). ``bend`` curves the line: its middle
  is moved sideways by that fraction of its length.
* ``bracket`` and ``brace`` open to the right (``flip_h`` turns them).
* ``path``: a polygon, curve or freehand drawing::

      {"kind": "shape", "shape": "path", "x", "y", "w", "h", "points": [[u, v], …], "smooth": false,
       "closed": true, "stroke", "width", "dash", "fill", "fill_opacity", "head", "tail", "rotation"}

  ``points`` are fractions of the box (0, 0 = top left; 1, 1 = bottom right), so the shape is moved, resized and
  turned like a rectangle. ``smooth`` runs a curve through the points; ``closed`` joins the last to the first and
  allows a fill; ``head`` / ``tail`` put arrow ends on an open path.
* **Connectors.** A ``line`` / ``arrow`` / ``curve`` may be attached at either end::

      "from": {"element": "cellA", "side": "auto"}, "to": {"panel": 2, "side": "left"}, "gap": 2

  ``element`` is the ``id`` of another element (not a line); ``panel`` the id, letter or number of a panel. ``side``
  is "auto" (the outline, facing the other end), "top", "bottom", "left", "right" or "center"; ``gap`` is the free
  space in points. The end is computed from the target every time the figure is drawn; ``x``, ``y``, ``x2``,
  ``y2`` are only used when the target no longer exists.

``resolve`` checks the list and turns it into drawing instructions in points;
``svg``, ``draw`` (pixels) and ``pdf_layers`` (vector PDF) draw them, and
``exports`` turns them into PowerPoint objects.
"""
from __future__ import annotations

import base64
import io
import math
import re
from functools import lru_cache

from . import figures, icons, my_icons
from .core.errors import AnalysisError
from .fonts import text_width as font_width

MAX_ELEMENTS = 400
MAX_TEXT = 4000
KINDS = ("text", "icon", "shape", "image")
LINES = ("line", "arrow", "curve")
BOXES = ("rect", "roundrect", "ellipse", "bracket", "brace")
PATH = "path"
ROTATES = BOXES + (PATH,)
SIDES = ("auto", "top", "bottom", "left", "right", "center")
MAX_POINTS = 2000
ENDS = ("none", "triangle", "open", "tbar", "circle")
DASHES = ("solid", "dashed", "dotted")
SCRIPT_SIZE = 0.65           # superscript / subscript size, relative
SUP_RISE = 0.36              # of the font size
SUB_DROP = 0.14


# -------------------------------------------------------------------- fonts
def families() -> list[str]:
    """Font families a text element may use: the ones graphs offer."""
    from .graphs.style import fonts
    return [name for name, _label in fonts()]


def font_list() -> list[dict]:
    from .graphs.style import fonts
    return [{"id": name, "label": label} for name, label in fonts()]


@lru_cache(maxsize=256)
def font_file(family: str, bold: bool = False, italic: bool = False) -> str | None:
    """The font file of a family in the wanted weight and slant (the nearest
    one installed)."""
    try:
        from matplotlib import font_manager
        return font_manager.findfont(font_manager.FontProperties(
            family=[family, "Liberation Sans", "DejaVu Sans"], weight="bold" if bold else "normal",
            style="italic" if italic else "normal"))
    except Exception:       # pragma: no cover
        return None


def _width(text: str, size: float, path: str | None) -> float:
    try:
        if path:
            return font_width(path, text, size)
    except Exception:       # pragma: no cover  (an unreadable font file)
        pass
    return len(text) * size * 0.55


@lru_cache(maxsize=128)
def _coverage(path: str | None) -> frozenset:
    """The characters a font file has glyphs for."""
    try:
        from matplotlib.ft2font import FT2Font
        return frozenset(FT2Font(path).get_charmap())
    except Exception:       # pragma: no cover
        return frozenset()


_FALLBACKS = {"serif": ("DejaVu Serif", "Liberation Serif"), "monospace": ("DejaVu Sans Mono", "Liberation Mono"),
              "sans-serif": ("DejaVu Sans", "Liberation Sans")}


def split_by_font(text: str, family: str, bold: bool, italic: bool) -> list[tuple[str, str, str | None]]:
    """Cut a piece of text into (text, family, font file) parts: characters the chosen font has no glyph for
    (Greek letters or arrows in some families) are set in a similar font that has them."""
    main = font_file(family, bold, italic)
    have = _coverage(main)
    if not have or all(ord(ch) in have or ch.isspace() for ch in text):
        return [(text, family, main)]
    spare = [(name, font_file(name, bold, italic)) for name in (*_FALLBACKS[_generic(family)], "DejaVu Sans") if name != family]
    out: list[list] = []
    for ch in text:
        use = (family, main)
        if ord(ch) not in have and not ch.isspace():
            use = next(((n, p) for n, p in spare if ord(ch) in _coverage(p)), use)
        if out and (out[-1][1], out[-1][2]) == use:
            out[-1][0] += ch
        else:
            out.append([ch, *use])
    return [tuple(part) for part in out]


def _generic(family: str) -> str:
    low = family.lower()
    if "mono" in low or "courier" in low:
        return "monospace"
    if "serif" in low and "sans" not in low:
        return "serif"
    return "sans-serif"


# ------------------------------------------------------------------ resolve
_MARK = re.compile(r"([\^_])\{([^{}]*)\}")
_num, _color, _fill = figures._num, figures._color, figures._fill


def parse_markup(line: str) -> list[tuple[str, int]]:
    """Split a line into runs: (text, 0 normal | 1 superscript | -1 subscript)."""
    out, pos = [], 0
    for m in _MARK.finditer(line):
        if m.start() > pos:
            out.append((line[pos:m.start()], 0))
        if m.group(2):
            out.append((m.group(2), 1 if m.group(1) == "^" else -1))
        pos = m.end()
    if pos < len(line):
        out.append((line[pos:], 0))
    return out


def _clean_text(s) -> str:
    s = str(s if s is not None else "").replace("\r\n", "\n").replace("\r", "\n").replace("\t", "    ")
    return "".join(ch for ch in s if ch == "\n" or ord(ch) >= 32)[:MAX_TEXT]


def _choice(v, options, default):
    v = str(v or "").lower()
    return v if v in options else default


_TOKEN = re.compile(r"(?:[\^_]\{[^{}]*\}|[^ ])+| +")       # words (a ^{…} / _{…} group is never cut) and runs of spaces
WRAP_SLACK = 0.01                                           # pt


def _line_runs(raw: str, font: str, size: float, bold: bool, italic: bool) -> tuple[list[dict], float]:
    """The runs of one line (markup and font substitution resolved) and its width in points."""
    runs, cursor = [], 0.0
    for whole, script in parse_markup(raw):
        sz = size * (SCRIPT_SIZE if script else 1.0)
        for t, family, file in split_by_font(whole, font, bold, italic):
            w = _width(t, sz, file)
            runs.append({"text": t, "script": script, "size": sz, "dx": cursor, "w": w, "font": family, "path": file,
                         "dy": -SUP_RISE * size if script > 0 else SUB_DROP * size if script < 0 else 0.0})
            cursor += w
    return runs, cursor


def wrap_text(text: str, limit: float | None, width_of) -> list[tuple[str, bool]]:
    """Break a text into lines: at every "\\n" and, with ``limit`` (points), greedily at spaces so that no line is
    wider than it (a single word that is wider stays whole). ``width_of(line)`` measures. Returns (line, soft):
    ``soft`` marks a line that continues the paragraph of the line before. The spaces at a soft break are dropped.
    frontend/src/elements.ts (wrapText) is the same algorithm for the instant preview."""
    out: list[tuple[str, bool]] = []
    for para in text.split("\n"):
        if limit is None:
            out.append((para, False))
            continue
        line, sep, soft = "", "", False
        for tok in _TOKEN.findall(para):
            if tok[0] == " ":
                sep += tok
                continue
            cand = line + sep + tok
            if not line.strip() or width_of(cand) <= limit + WRAP_SLACK:
                line = cand
            else:
                out.append((line, soft))
                line, soft = tok, True
            sep = ""
        out.append((line, soft))
    return out


def _font_of(o: dict) -> str:
    fams = families()
    font = str(o.get("font") or "")
    return font if font in fams else fams[0]


def _wrap_width(v, U: float) -> float | None:
    """The wrap width of a text element in points (None = no wrapping)."""
    try:
        w = float(v)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(w) or w <= 0:
        return None
    return round(min(max(w, 0.005), 10.0) * U, 2)


def wrap_lines(items: list) -> list[list[str]]:
    """For the preview: the lines of text elements, exactly as the exports break them. ``items`` =
    [{"text", "font", "size", "bold", "italic", "w" (as in the element), "page_width" (the figure width, inches)}]."""
    if not isinstance(items, list) or len(items) > MAX_ELEMENTS:
        raise AnalysisError("Too many texts to wrap at once.")
    out = []
    for o in items:
        if not isinstance(o, dict):
            raise AnalysisError("A text to wrap is not a description.")
        font, size = _font_of(o), _num(o.get("size"), 9.0, 2.0, 200.0)
        bold, italic = bool(o.get("bold")), bool(o.get("italic"))
        limit = _wrap_width(o.get("w"), _num(o.get("page_width"), 7.0, 0.1, 40.0) * 72.0)
        out.append([ln for ln, _soft in wrap_text(_clean_text(o.get("text")), limit,
                                                  lambda s: _line_runs(s, font, size, bold, italic)[1])])
    return out


def _text(o: dict, U: float) -> dict:
    text = _clean_text(o.get("text"))
    if not text.strip():
        return {}
    font = _font_of(o)
    size = _num(o.get("size"), 9.0, 2.0, 200.0)
    bold, italic = bool(o.get("bold")), bool(o.get("italic"))
    align = _choice(o.get("align"), ("left", "center", "right"), "left")
    spacing = _num(o.get("line_spacing"), 1.2, 0.6, 4.0)
    background, border = _fill(o.get("background")), _fill(o.get("border"))
    pad = _num(o.get("padding"), 3.0, 0.0, 60.0) if (background or border) else 0.0
    path = font_file(font, bold, italic)
    x, y = _num(o.get("x"), 0.5, -5, 5) * U, _num(o.get("y"), 0.1, -5, 50) * U
    lead = size * spacing
    wrap = _wrap_width(o.get("w"), U)
    lines, widest = [], 0.0
    for i, (raw, soft) in enumerate(wrap_text(text, wrap, lambda s: _line_runs(s, font, size, bold, italic)[1])):
        runs, cursor = _line_runs(raw, font, size, bold, italic)
        lines.append({"runs": runs, "w": cursor, "baseline": y + i * lead + (lead - size) / 2 + 0.8 * size, "soft": soft,
                      "raw": raw})
        widest = max(widest, cursor)
    if wrap is not None:
        widest = wrap                       # the block is as wide as asked, whatever the longest line
    for ln in lines:
        ln["x"] = x - {"left": 0.0, "center": ln["w"] / 2, "right": ln["w"]}[align]
    left = x - {"left": 0.0, "center": widest / 2, "right": widest}[align]
    height = len(lines) * lead
    return {"kind": "text", "text": text, "font": font, "path": path, "size": size, "bold": bold, "italic": italic,
            "underline": bool(o.get("underline")), "color": _color(o.get("color"), "#111111"), "align": align,
            "spacing": spacing, "background": background, "border": border, "wrap": wrap,
            "border_width": _num(o.get("border_width"), 0.75, 0.1, 20.0), "padding": pad,
            "x": x, "y": y, "lines": lines, "box": (left - pad, y - pad, widest + 2 * pad, height + 2 * pad),
            "pivot": (x, y + height / 2), "label": " ".join(_MARK.sub(lambda m: m.group(2), text).split())[:40]}


def _icon(o: dict, U: float, mine: dict | None = None) -> dict:
    wanted = str(o.get("icon"))
    if wanted.startswith("my_"):
        icon = (mine or {}).get(wanted)
        if icon is None:
            raise AnalysisError("this imported icon is not part of the figure's project any more. Import the SVG file "
                                "again, or delete the element.")
    else:
        icon = icons.get(wanted)
    w = _num(o.get("w"), 0.1, 0.002, 10) * U
    return {"kind": "icon", "icon": icon, "colors": icons.resolve_colors(icon, o.get("colors")),
            "x": _num(o.get("x"), 0.1, -5, 5) * U, "y": _num(o.get("y"), 0.1, -5, 50) * U, "w": w,
            "h": w * icon["height"] / icon["width"], "flip_h": bool(o.get("flip_h")), "flip_v": bool(o.get("flip_v")),
            "label": icon["name"]}


def _image(o: dict, U: float) -> dict:
    pic = figures.load_picture({k: o.get(k) for k in ("src", "page", "adjust", "channels")})
    w = _num(o.get("w"), 0.1, 0.002, 10) * U
    return {"kind": "image", "picture": pic, "x": _num(o.get("x"), 0.1, -5, 5) * U,
            "y": _num(o.get("y"), 0.1, -5, 50) * U, "w": w, "h": w * pic.ref_h / pic.ref_w,
            "flip_h": bool(o.get("flip_h")), "flip_v": bool(o.get("flip_v")),
            "label": " ".join(str(o.get("name") or "Image").split())[:40]}


def _shape(o: dict, U: float) -> dict:
    shape = str(o.get("shape") or "").lower()
    if shape not in LINES + BOXES + (PATH,):
        raise AnalysisError(f"unknown shape “{shape[:30]}”. Use {', '.join(LINES + BOXES + (PATH,))}.")
    width = _num(o.get("width"), 1.0, 0.1, 40.0)
    e = {"kind": "shape", "shape": shape, "stroke": _color(o.get("stroke"), "#111111"), "width": width,
         "dash": _choice(o.get("dash"), DASHES, "solid"),
         "x": _num(o.get("x"), 0.1, -5, 5) * U, "y": _num(o.get("y"), 0.1, -5, 50) * U}
    if shape in LINES:
        e["x2"], e["y2"] = _num(o.get("x2"), 0.3, -5, 5) * U, _num(o.get("y2"), 0.1, -5, 50) * U
        e["head"] = _choice(o.get("head"), ENDS, "none" if shape == "line" else "triangle")
        e["tail"] = _choice(o.get("tail"), ENDS, "none")
        hs = _num(o.get("head_size"), 0.0, 0.0, 200.0)
        e["head_size"] = hs if hs > 0 else 3.0 * width + 4.0
        e["bend"] = _num(o.get("bend"), 0.25 if shape == "curve" else 0.0, -3.0, 3.0)
        e["label"] = {"line": "Line", "arrow": "Arrow", "curve": "Curved arrow"}[shape] if e["head"] != "tbar" \
            else "Inhibition arrow"
    elif shape == PATH:
        _path(o, e, U, width)
    else:
        e["w"], e["h"] = _num(o.get("w"), 0.1, 0.0005, 10) * U, _num(o.get("h"), 0.1, 0.0005, 10) * U
        e["flip_h"] = bool(o.get("flip_h"))
        e["fill"] = _fill(o.get("fill")) if shape in ("rect", "roundrect", "ellipse") else None
        e["fill_opacity"] = _num(o.get("fill_opacity"), 1.0, 0.0, 1.0)
        e["radius"] = min(_num(o.get("radius"), 6.0, 0.0, 500.0), e["w"] / 2, e["h"] / 2)
        e["label"] = {"rect": "Rectangle", "roundrect": "Rounded rectangle", "ellipse": "Ellipse",
                      "bracket": "Bracket", "brace": "Brace"}[shape]
    return e


def _path(o: dict, e: dict, U: float, width: float) -> None:
    pts = o.get("points")
    if not isinstance(pts, (list, tuple)) or not 2 <= len(pts) <= MAX_POINTS:
        raise AnalysisError(f"a path needs 2 to {MAX_POINTS} points ([[u, v], …], fractions of its box).")
    e["w"], e["h"] = _num(o.get("w"), 0.1, 0.0005, 10) * U, _num(o.get("h"), 0.1, 0.0005, 10) * U
    clean = []
    for p in pts:
        if not isinstance(p, (list, tuple)) or len(p) != 2:
            raise AnalysisError("every point of a path is a pair [u, v].")
        u, v = _num(p[0], None, -2.0, 3.0), _num(p[1], None, -2.0, 3.0)
        if u is None or v is None:
            raise AnalysisError("a point of the path is not a number.")
        clean.append((e["x"] + u * e["w"], e["y"] + v * e["h"]))
    e["points"] = clean
    e["smooth"] = o.get("smooth") is True
    e["closed"] = o.get("closed") is True and len(clean) > 2
    e["fill"] = _fill(o.get("fill")) if e["closed"] else None
    e["fill_opacity"] = _num(o.get("fill_opacity"), 1.0, 0.0, 1.0)
    e["head"] = "none" if e["closed"] else _choice(o.get("head"), ENDS, "none")
    e["tail"] = "none" if e["closed"] else _choice(o.get("tail"), ENDS, "none")
    hs = _num(o.get("head_size"), 0.0, 0.0, 200.0)
    e["head_size"] = hs if hs > 0 else 3.0 * width + 4.0
    e["label"] = ("Closed curve" if e["smooth"] else "Polygon") if e["closed"] else \
        ("Curve" if e["smooth"] else "Polyline")


# ------------------------------------------------------------------ connectors
def _target_of_element(e: dict) -> dict | None:
    """The box of an element a connector can hold on to: centre, size and turn, in points."""
    if e["kind"] == "shape" and e["shape"] in LINES:
        return None
    if e["kind"] == "text":
        x, y, w, h = e["box"]
        cx, cy = _rot((x + w / 2, y + h / 2), e["pivot"], e["rotation"])
    else:
        w, h = e["w"], e["h"]
        cx, cy = e["x"] + w / 2, e["y"] + h / 2
    return {"c": (cx, cy), "w": w, "h": h, "rot": e["rotation"],
            "ellipse": e["kind"] == "shape" and e["shape"] == "ellipse",
            "flip_h": bool(e.get("flip_h")), "flip_v": bool(e.get("flip_v"))}


def panel_targets(spec: dict) -> list[dict]:
    """One box per panel of the figure (for an image panel: the picture itself, not the free space around it)."""
    from . import layouts
    panels, _width, _height, rects, _title, _tsize = layouts._geometry(spec)
    try:
        letters = layouts.panel_labels(panels, spec.get("labels") or "A")
    except AnalysisError:
        letters = [""] * len(panels)
    out = []
    for i, (p, rect) in enumerate(zip(panels, rects)):
        x, y, w, h = rect
        if figures.panel_kind(p) == "image":
            plan = figures.plan_panel(p, rect)
            im = next((q for q in plan.prims if isinstance(q, figures.Image)), None)
            if im is not None:
                x, y, w, h = im.x, im.y, im.w, im.h
        out.append({"index": i, "id": str(p.get("id") or ""), "letter": letters[i], "c": ((x + w / 2) * 72, (y + h / 2) * 72),
                    "w": w * 72, "h": h * 72, "rot": 0.0, "ellipse": False, "flip_h": False, "flip_v": False})
    return out


def _find_panel(panels: list[dict], ref) -> dict | None:
    if isinstance(ref, str):
        for t in panels:
            if t["id"] and t["id"] == ref:
                return t
        for t in panels:
            if t["letter"] and t["letter"].lower() == ref.strip().lower():
                return t
        if not ref.strip().isdigit():
            return None
    try:
        n = int(ref)
    except (TypeError, ValueError):
        return None
    return panels[n - 1] if 1 <= n <= len(panels) else None


def side_point(t: dict, side: str, gap: float) -> tuple[float, float]:
    cx, cy = t["c"]
    dx, dy = {"top": (0.0, -t["h"] / 2 - gap), "bottom": (0.0, t["h"] / 2 + gap), "left": (-t["w"] / 2 - gap, 0.0),
              "right": (t["w"] / 2 + gap, 0.0), "center": (0.0, 0.0)}[side]
    return _rot((cx + dx, cy + dy), t["c"], t["rot"])


def outline_point(t: dict, toward, gap: float) -> tuple[float, float]:
    """Where the line from the middle of the target to ``toward`` leaves its outline, plus the gap."""
    cx, cy = t["c"]
    lx, ly = _rot(toward, t["c"], -t["rot"])
    dx, dy = lx - cx, ly - cy
    d = math.hypot(dx, dy)
    hw, hh = max(t["w"] / 2, 0.01), max(t["h"] / 2, 0.01)
    if d < 1e-6:
        return (cx, cy)
    if t["ellipse"]:
        k = 1.0 / math.hypot(dx / hw, dy / hh)
    else:
        k = min(hw / abs(dx) if abs(dx) > 1e-9 else math.inf, hh / abs(dy) if abs(dy) > 1e-9 else math.inf)
    k += gap / d
    return _rot((cx + dx * k, cy + dy * k), t["c"], t["rot"])


def _facing(t: dict, point) -> str:
    """The side of the target nearest the direction of ``point``."""
    cx, cy = t["c"]
    lx, ly = _rot(point, t["c"], -t["rot"])
    u, v = (lx - cx) / max(t["w"], 0.01), (ly - cy) / max(t["h"], 0.01)
    if abs(u) > abs(v):
        return "right" if u > 0 else "left"
    return "bottom" if v > 0 else "top"


def attach(e: dict, ends: list[tuple[dict, str] | None], gap: float) -> None:
    """Move the ends of a connector onto its targets. ``ends`` = [from, to], each (target, side) or None."""
    refs = [(e["x"], e["y"]), (e["x2"], e["y2"])]
    for i, end in enumerate(ends):
        if end:
            t, side = end
            refs[i] = t["c"] if side == "auto" else side_point(t, side, 0.0 if side == "center" else gap)
    toward = [refs[1], refs[0]]
    if abs(e["bend"]) > 1e-6:
        (ax, ay), (bx, by) = refs
        length = math.hypot(bx - ax, by - ay)
        if length > 1e-6:
            ctrl = ((ax + bx) / 2 - (by - ay) * 2 * e["bend"], (ay + by) / 2 + (bx - ax) * 2 * e["bend"])
            toward = [ctrl, ctrl]
    pts = [outline_point(end[0], toward[i], gap) if end and end[1] == "auto" else refs[i] for i, end in enumerate(ends)]
    (e["x"], e["y"]), (e["x2"], e["y2"]) = pts


def _connect(spec: dict, items: list, out: list[dict]) -> None:
    by_id = {}
    for e in out:
        oid = str(items[e["n"] - 1].get("id") or "")
        if oid:
            by_id.setdefault(oid, e)
    panels = None
    for e in out:
        if e["kind"] != "shape" or e["shape"] not in LINES:
            continue
        o = items[e["n"] - 1]
        ends, bind = [None, None], [None, None]
        for i, key in enumerate(("from", "to")):
            ref = o.get(key)
            if not isinstance(ref, dict):
                continue
            side = _choice(ref.get("side"), SIDES, "auto")
            target, where = None, None
            if ref.get("element") is not None:
                other = by_id.get(str(ref["element"]))
                if other is not None and other is not e:
                    target = _target_of_element(other)
                    where = {"n": other["n"]}
            elif ref.get("panel") is not None:
                if panels is None:
                    panels = panel_targets(spec) if spec.get("panels") else []
                target = _find_panel(panels, ref["panel"])
                where = {"panel": target["index"]} if target else None
            if target is None:
                continue                                  # the target is gone: the stored end point stays
            ends[i] = (target, side)
            bind[i] = dict(where, target=target, side=side)
        if not any(ends):
            continue
        attach(e, ends, _num(o.get("gap"), 2.0, 0.0, 100.0))
        for i, b in enumerate(bind):
            if b:
                point = (e["x"], e["y"]) if i == 0 else (e["x2"], e["y2"])
                if b["side"] == "auto":
                    b["side"] = _facing(b["target"], point)
        e["bind"] = bind


def resolve(spec: dict, width: float) -> list[dict]:
    """The drawing instructions (points on the page) of a layout's elements.
    ``width`` is the figure width in inches. Raises AnalysisError naming the
    element that is wrong."""
    items = spec.get("elements")
    if not items:
        return []
    if not isinstance(items, list):
        raise AnalysisError("The figure's elements must be a list.")
    if len(items) > MAX_ELEMENTS:
        raise AnalysisError(f"A figure can hold at most {MAX_ELEMENTS} free elements.")
    U = width * 72.0
    out = []
    mine = my_icons.of_figure(spec)
    for i, o in enumerate(items):
        try:
            if not isinstance(o, dict):
                raise AnalysisError("it is not an element description.")
            kind = str(o.get("kind") or "").lower()
            if kind not in KINDS:
                raise AnalysisError(f"unknown kind “{kind[:30]}”. Use text, icon, shape or image.")
            e = _icon(o, U, mine) if kind == "icon" else {"text": _text, "shape": _shape, "image": _image}[kind](o, U)
        except AnalysisError as exc:
            raise AnalysisError(f"Element {i + 1}: {exc}") from None
        if not e:
            continue
        e["n"] = i + 1
        e["rotation"] = _num(o.get("rotation"), 0.0, -3600.0, 3600.0) % 360.0 if e["kind"] != "shape" or e["shape"] in ROTATES else 0.0
        e["opacity"] = _num(o.get("opacity"), 1.0, 0.0, 1.0)
        out.append(e)
    _connect(spec, items, out)
    return out


# ----------------------------------------------------------------- geometry
def _rot(p, c, deg):
    t = math.radians(deg)
    dx, dy = p[0] - c[0], p[1] - c[1]
    return (c[0] + dx * math.cos(t) - dy * math.sin(t), c[1] + dx * math.sin(t) + dy * math.cos(t))


def _end_shape(style: str, tip, ux: float, uy: float, hs: float):
    """An arrow end at ``tip``, pointing along (ux, uy): (drawing or None, how much of the stroke it covers)."""
    if style == "triangle":
        bx, by = tip[0] - ux * hs, tip[1] - uy * hs
        return ("polygon", [tip, (bx - uy * hs * 0.4, by + ux * hs * 0.4), (bx + uy * hs * 0.4, by - ux * hs * 0.4)]), hs * 0.9
    if style == "open":
        bx, by = tip[0] - ux * hs, tip[1] - uy * hs
        return ("polyline", [(bx - uy * hs * 0.45, by + ux * hs * 0.45), tip, (bx + uy * hs * 0.45, by - ux * hs * 0.45)]), 0.0
    if style == "tbar":
        return ("polyline", [(tip[0] - uy * hs * 0.6, tip[1] + ux * hs * 0.6), (tip[0] + uy * hs * 0.6, tip[1] - ux * hs * 0.6)]), 0.0
    if style == "circle":
        r = hs * 0.38
        return ("circle", (tip[0] - ux * r, tip[1] - uy * r, r)), r
    return None, 0.0


def path_segments(points, smooth: bool, closed: bool) -> list[tuple]:
    """("M", p), then ("L", p) or ("C", c1, c2, p) for every edge, and ("Z",) for a closed path. A smooth path is
    a Catmull-Rom spline through the points. frontend/src/geometry.ts (pathSegments) is the same."""
    n = len(points)
    out: list[tuple] = [("M", points[0])]
    for i in range(n if closed else n - 1):
        a, b = points[i], points[(i + 1) % n]
        if not smooth:
            if not (closed and i == n - 1):
                out.append(("L", b))
            continue
        before = points[(i - 1) % n] if closed or i > 0 else a
        after = points[(i + 2) % n] if closed or i + 2 < n else b
        out.append(("C", (a[0] + (b[0] - before[0]) / 6, a[1] + (b[1] - before[1]) / 6),
                    (b[0] - (after[0] - a[0]) / 6, b[1] - (after[1] - a[1]) / 6), b))
    if closed:
        out.append(("Z",))
    return out


def path_geometry(e: dict, trim: bool = True) -> dict:
    """The stroke of a path (shortened under filled arrow heads) and its ends, before the rotation."""
    segs = path_segments(e["points"], e["smooth"], e["closed"])
    ends = []
    if e["closed"] or len(segs) < 2:
        return {"segments": segs, "ends": ends}
    for style, last in ((e["head"], True), (e["tail"], False)):
        if style == "none":
            continue
        seg = segs[-1] if last else segs[1]
        start = (segs[-2][-1] if last else segs[0][1])
        tip = seg[-1] if last else segs[0][1]
        # the direction into the tip: from the nearest control point (or point) that is not the tip itself
        near = list(seg[1:-1])[::-1] + [start] if last else list(seg[1:])
        ux, uy = 1.0, 0.0
        for q in near:
            d = math.hypot(tip[0] - q[0], tip[1] - q[1])
            if d > 1e-6:
                ux, uy = (tip[0] - q[0]) / d, (tip[1] - q[1]) / d
                break
        shape, cut = _end_shape(style, tip, ux, uy, e["head_size"])
        if shape:
            ends.append(shape)
        other = seg[-1] if not last else start
        cut = min(cut, 0.45 * math.hypot(other[0] - tip[0], other[1] - tip[1]))
        if not (trim and cut > 0):
            continue
        back = (tip[0] - ux * cut, tip[1] - uy * cut)

        def shift(q):
            return (q[0] - ux * cut, q[1] - uy * cut)
        if last:
            segs[-1] = ("L", back) if seg[0] == "L" else ("C", seg[1], shift(seg[2]), back)
        else:
            segs[0] = ("M", back)
            if seg[0] == "C":
                segs[1] = ("C", shift(seg[1]), seg[2], seg[3])
    return {"segments": segs, "ends": ends}


def flatten(segments, n: int = 16) -> list[tuple[float, float]]:
    """The points of a path (curves sampled)."""
    out: list[tuple[float, float]] = []
    for seg in segments:
        if seg[0] in ("M", "L"):
            out.append(seg[1])
        elif seg[0] == "C":
            a, c1, c2, b = out[-1], *seg[1:]
            for k in range(1, n + 1):
                t = k / n
                out.append(tuple((1 - t) ** 3 * a[j] + 3 * t * (1 - t) ** 2 * c1[j] + 3 * t * t * (1 - t) * c2[j]
                                 + t ** 3 * b[j] for j in (0, 1)))
        elif out:
            out.append(out[0])
    return out


def segments_d(segments) -> str:
    return "".join(seg[0] + " ".join(f"{p[0]:.3f} {p[1]:.3f}" for p in seg[1:]) for seg in segments)


def line_geometry(e: dict) -> dict:
    """The parts of a line / arrow / curve: ``path`` = (start, control or
    None, end) of the stroke after it is shortened under filled heads, and
    ``ends`` = [("polygon", points) | ("polyline", points) | ("circle", (cx, cy, r))]."""
    p0, p1 = (e["x"], e["y"]), (e["x2"], e["y2"])
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    length = math.hypot(dx, dy)
    ctrl = None
    if abs(e["bend"]) > 1e-6 and length > 1e-6:
        nx, ny = -dy / length, dx / length
        ctrl = ((p0[0] + p1[0]) / 2 + nx * 2 * e["bend"] * length, (p0[1] + p1[1]) / 2 + ny * 2 * e["bend"] * length)
    hs = e["head_size"]

    def unit(a, b):
        d = math.hypot(b[0] - a[0], b[1] - a[1])
        return ((b[0] - a[0]) / d, (b[1] - a[1]) / d) if d > 1e-9 else (1.0, 0.0)

    ends, trims = [], []
    for style, tip, other in ((e["head"], p1, ctrl or p0), (e["tail"], p0, ctrl or p1)):
        ux, uy = unit(other, tip)
        shape, trim = _end_shape(style, tip, ux, uy, hs)
        if shape:
            ends.append(shape)
        trims.append(trim)
    reach = length if ctrl is None else (length + math.hypot(ctrl[0] - p0[0], ctrl[1] - p0[1])
                                         + math.hypot(p1[0] - ctrl[0], p1[1] - ctrl[1])) / 2
    t1 = 1.0 - min(trims[0] / reach, 0.45) if reach > 1e-6 else 1.0
    t0 = min(trims[1] / reach, 0.45) if reach > 1e-6 else 0.0
    if ctrl is None:
        a = (p0[0] + dx * t0, p0[1] + dy * t0)
        b = (p0[0] + dx * t1, p0[1] + dy * t1)
        return {"path": (a, None, b), "ends": ends}

    def at(t):
        return tuple((1 - t) ** 2 * p0[k] + 2 * t * (1 - t) * ctrl[k] + t * t * p1[k] for k in (0, 1))
    c = tuple(p0[k] * (1 - t0) * (1 - t1) + ctrl[k] * (t0 * (1 - t1) + t1 * (1 - t0)) + p1[k] * t0 * t1 for k in (0, 1))
    return {"path": (at(t0), c, at(t1)), "ends": ends}


def curve_points(path, n: int = 24) -> list[tuple[float, float]]:
    """The stroke of ``line_geometry`` as a polyline."""
    a, c, b = path
    if c is None:
        return [a, b]
    return [tuple((1 - t) ** 2 * a[k] + 2 * t * (1 - t) * c[k] + t * t * b[k] for k in (0, 1))
            for t in (i / n for i in range(n + 1))]


def dash_array(dash: str, width: float) -> str | None:
    if dash == "dashed":
        return f"{4 * width:.2f} {3 * width:.2f}"
    if dash == "dotted":
        return f"{width:.2f} {2 * width:.2f}"
    return None


def box_path(e: dict) -> str:
    """SVG path of a bracket or brace in its own box (0, 0, w, h), opening to the right."""
    w, h = e["w"], e["h"]
    if e["shape"] == "bracket":
        return f"M{w:.2f} 0H0V{h:.2f}H{w:.2f}"
    m, q = w / 2, min(w / 2, h / 4)
    return (f"M{w:.2f} 0Q{m:.2f} 0 {m:.2f} {q:.2f}L{m:.2f} {h / 2 - q:.2f}Q{m:.2f} {h / 2:.2f} 0 {h / 2:.2f}"
            f"Q{m:.2f} {h / 2:.2f} {m:.2f} {h / 2 + q:.2f}L{m:.2f} {h - q:.2f}Q{m:.2f} {h:.2f} {w:.2f} {h:.2f}")


def bounds(e: dict) -> tuple[float, float, float, float]:
    """A box (x0, y0, x1, y1) in points that holds everything the element draws."""
    if e["kind"] == "text":
        x, y, w, h = e["box"]
        m = e["size"] * 0.6 + e["border_width"]
        pts = [_rot(p, e["pivot"], e["rotation"]) for p in ((x - m, y - m), (x + w + m, y - m), (x + w + m, y + h + m), (x - m, y + h + m))]
    elif e["kind"] == "shape" and e["shape"] in LINES:
        g = line_geometry(e)
        m = e["head_size"] + e["width"] + 1
        pts = [p for p in ((e["x"], e["y"]), (e["x2"], e["y2"]), g["path"][1]) if p]
        pts = [(p[0] + sx * m, p[1] + sy * m) for p in pts for sx in (-1, 1) for sy in (-1, 1)]
    elif e["kind"] == "shape" and e["shape"] == PATH:
        m = e["head_size"] + e["width"] * 2 + 1
        c = (e["x"] + e["w"] / 2, e["y"] + e["h"] / 2)
        pts = [_rot((p[0] + sx * m, p[1] + sy * m), c, e["rotation"])
               for p in flatten(path_geometry(e, trim=False)["segments"], 8) for sx in (-1, 1) for sy in (-1, 1)]
    else:
        m = e.get("width", 0.0) + 1
        c = (e["x"] + e["w"] / 2, e["y"] + e["h"] / 2)
        pts = [_rot(p, c, e["rotation"]) for p in ((e["x"] - m, e["y"] - m), (e["x"] + e["w"] + m, e["y"] - m),
                                                    (e["x"] + e["w"] + m, e["y"] + e["h"] + m), (e["x"] - m, e["y"] + e["h"] + m))]
    return (min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts))


def outline(e: dict) -> tuple[float, float, float, float]:
    """The box (x0, y0, x1, y1) in points of the element as drawn (turned), without the room ``bounds`` leaves
    for line widths: what the figure check compares with the page."""
    if e["kind"] == "text":
        x, y, w, h = e["box"]
        pts = [_rot(p, e["pivot"], e["rotation"]) for p in ((x, y), (x + w, y), (x + w, y + h), (x, y + h))]
    elif e["kind"] == "shape" and e["shape"] in LINES:
        a, c, b = line_geometry(dict(e, head="none", tail="none"))["path"]
        pts = curve_points((a, c, b))
    elif e["kind"] == "shape" and e["shape"] == PATH:
        c = (e["x"] + e["w"] / 2, e["y"] + e["h"] / 2)
        pts = [_rot(p, c, e["rotation"]) for p in flatten(path_geometry(e, trim=False)["segments"])]
    else:
        c = (e["x"] + e["w"] / 2, e["y"] + e["h"] / 2)
        pts = [_rot(p, c, e["rotation"]) for p in ((e["x"], e["y"]), (e["x"] + e["w"], e["y"]),
                                                    (e["x"] + e["w"], e["y"] + e["h"]), (e["x"], e["y"] + e["h"]))]
    return (min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts))


# ---------------------------------------------------------------------- SVG
def _esc(text: str) -> str:
    return str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _attr(text: str) -> str:
    return _esc(text).replace('"', "&quot;")


def _head(e: dict, extra: str = "") -> str:
    op = f' opacity="{e["opacity"]:.3g}"' if e["opacity"] < 1 else ""
    kind = e["shape"] if e["kind"] == "shape" else e["kind"]
    return f'<g data-role="element" data-kind="{kind}" data-name="{_attr(e["label"])}"{extra}{op}>'


def _box_transform(e: dict, w0: float, h0: float) -> str:
    """Place a drawing made in a (w0 × h0) box onto the element's box: turned and flipped about its centre."""
    cx, cy = e["x"] + e["w"] / 2, e["y"] + e["h"] / 2
    sx = e["w"] / w0 * (-1 if e.get("flip_h") else 1)
    sy = e["h"] / h0 * (-1 if e.get("flip_v") else 1)
    turn = f" rotate({e['rotation']:.3f})" if e["rotation"] else ""
    return f'translate({cx:.3f} {cy:.3f}){turn} scale({sx:.5f} {sy:.5f}) translate({-w0 / 2:.3f} {-h0 / 2:.3f})'


def _clean_png_url(pic) -> str:
    """A raster picture decoded and written again as PNG: cairo's own reader is stricter than the one that
    accepted the file, and has no JPEG reader everywhere."""
    buf = io.BytesIO()
    pic.pil().save(buf, "PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def _ends_svg(e: dict, ends: list) -> list[str]:
    out = []
    for what, v in ends:
        if what == "polygon":
            out.append(f'<polygon points="{" ".join(f"{x:.3f},{y:.3f}" for x, y in v)}" fill="{e["stroke"]}"/>')
        elif what == "polyline":
            out.append(f'<polyline points="{" ".join(f"{x:.3f},{y:.3f}" for x, y in v)}" fill="none" '
                       f'stroke="{e["stroke"]}" stroke-width="{e["width"]:.2f}" stroke-linecap="round" stroke-linejoin="round"/>')
        else:
            out.append(f'<circle cx="{v[0]:.3f}" cy="{v[1]:.3f}" r="{v[2]:.3f}" fill="{e["stroke"]}"/>')
    return out


def svg_one(e: dict, for_cairo: bool = False) -> str:
    """One element as an SVG group in page coordinates (points). ``for_cairo``: the markup is going to be
    drawn by cairosvg (pixels, PDF) instead of being the exported file."""
    if e["kind"] == "text":
        px, py = e["pivot"]
        turn = f' transform="rotate({e["rotation"]:.3f} {px:.3f} {py:.3f})"' if e["rotation"] else ""
        out = [_head(e, turn)]
        if e["background"] or e["border"]:
            x, y, w, h = e["box"]
            paint = f'fill="{e["background"] or "none"}"'
            if e["border"]:
                paint += f' stroke="{e["border"]}" stroke-width="{e["border_width"]:.2f}"'
            out.append(f'<rect x="{x:.3f}" y="{y:.3f}" width="{w:.3f}" height="{h:.3f}" {paint}/>')
        anchor = {"left": "start", "center": "middle", "right": "end"}[e["align"]]
        style = (' font-weight="700"' if e["bold"] else "") + (' font-style="italic"' if e["italic"] else "") \
            + (' text-decoration="underline"' if e["underline"] else "")
        out.append(f'<text font-family="{e["font"]}, {_generic(e["font"])}" font-size="{e["size"]:.2f}"{style} '
                   f'fill="{e["color"]}" text-anchor="{anchor}" xml:space="preserve">')
        for ln in e["lines"]:
            parts, level = [], 0.0
            for r in ln["runs"]:
                shift = r["dy"] - level
                level = r["dy"]
                if r["script"] or shift or r["font"] != e["font"]:
                    size = f' font-size="{r["size"]:.2f}"' if r["script"] else ""
                    move = f' dy="{shift:.2f}"' if r["script"] or shift else ""
                    other = f' font-family="{r["font"]}, {_generic(r["font"])}"' if r["font"] != e["font"] else ""
                    parts.append(f'<tspan{move}{size}{other}>{_esc(r["text"])}</tspan>')
                else:
                    parts.append(_esc(r["text"]))
            out.append(f'<tspan x="{e["x"]:.3f}" y="{ln["baseline"]:.3f}">{"".join(parts)}</tspan>')
        out.append("</text></g>")
        return "".join(out)
    if e["kind"] == "icon":
        icon = e["icon"]
        return (_head(e, f' data-icon="{icon["id"]}" transform="{_box_transform(e, icon["width"], icon["height"])}"')
                + icons.inner_svg(icon, e["colors"]) + "</g>")
    if e["kind"] == "image":
        pic = e["picture"]
        return (_head(e, f' transform="{_box_transform(e, e["w"], e["h"])}"')
                + f'<image width="{e["w"]:.3f}" height="{e["h"]:.3f}" preserveAspectRatio="none" '
                  f'xlink:href="{_clean_png_url(pic) if for_cairo and not pic.vector else pic.data_url(e["w"] / 72 / pic.ref_w)}"/></g>')
    dash = dash_array(e["dash"], e["width"])
    stroke = f'stroke="{e["stroke"]}" stroke-width="{e["width"]:.2f}"' + (f' stroke-dasharray="{dash}"' if dash else "")
    if e["shape"] in LINES:
        g = line_geometry(e)
        a, c, b = g["path"]
        d = f"M{a[0]:.3f} {a[1]:.3f}" + (f"Q{c[0]:.3f} {c[1]:.3f} {b[0]:.3f} {b[1]:.3f}" if c else f"L{b[0]:.3f} {b[1]:.3f}")
        return "".join([_head(e), f'<path d="{d}" fill="none" {stroke}/>', *_ends_svg(e, g["ends"])]) + "</g>"
    cx, cy = e["x"] + e["w"] / 2, e["y"] + e["h"] / 2
    turn = f' transform="rotate({e["rotation"]:.3f} {cx:.3f} {cy:.3f})"' if e["rotation"] else ""
    fill = f'fill="{e["fill"]}"' + (f' fill-opacity="{e["fill_opacity"]:.3g}"' if e["fill_opacity"] < 1 else "") \
        if e["fill"] else 'fill="none"'
    if e["shape"] == PATH:
        g = path_geometry(e)
        join = ' stroke-linejoin="round"' + ("" if dash else ' stroke-linecap="round"')
        return "".join([_head(e, turn), f'<path d="{segments_d(g["segments"])}" {fill} {stroke}{join}/>',
                        *_ends_svg(e, g["ends"])]) + "</g>"
    if e["shape"] in ("rect", "roundrect"):
        r = f' rx="{e["radius"]:.2f}"' if e["shape"] == "roundrect" and e["radius"] else ""
        body = f'<rect x="{e["x"]:.3f}" y="{e["y"]:.3f}" width="{e["w"]:.3f}" height="{e["h"]:.3f}"{r} {fill} {stroke}/>'
    elif e["shape"] == "ellipse":
        body = f'<ellipse cx="{cx:.3f}" cy="{cy:.3f}" rx="{e["w"] / 2:.3f}" ry="{e["h"] / 2:.3f}" {fill} {stroke}/>'
    else:
        flip = f" translate({e['w']:.3f} 0) scale(-1 1)" if e["flip_h"] else ""
        body = (f'<path transform="translate({e["x"]:.3f} {e["y"]:.3f}){flip}" d="{box_path(e)}" fill="none" {stroke} '
                f'stroke-linecap="round" stroke-linejoin="round"/>')
    return _head(e, turn) + body + "</g>"


def svg(els: list[dict]) -> list[str]:
    """The elements as SVG, for the composed figure (after all panels)."""
    return [svg_one(e) for e in els]


# ------------------------------------------------------------------- pixels
def _cairosvg():
    try:
        import cairosvg
        return cairosvg
    except (ImportError, OSError):
        raise AnalysisError("Icons, shapes and free images in a figure need the cairosvg package for this format "
                            "(pip install 'analysis-ui[office]'); export the figure as SVG instead.") from None


def _batches(els):
    """Consecutive runs of text / non-text elements, in drawing order."""
    out = []
    for e in els:
        is_text = e["kind"] == "text"
        if out and out[-1][0] == is_text:
            out[-1][1].append(e)
        else:
            out.append((is_text, [e]))
    return out


def _composite(page, tile, x0: int, y0: int) -> None:
    """Draw an RGBA tile on the page with its top-left corner at (x0, y0) px."""
    l, t, r, b = max(x0, 0), max(y0, 0), min(x0 + tile.width, page.width), min(y0 + tile.height, page.height)
    if r <= l or b <= t:
        return
    tile = tile.crop((l - x0, t - y0, r - x0, b - y0))
    if page.mode == "RGBA":
        page.alpha_composite(tile, (l, t))
    else:
        page.paste(tile.convert("RGB"), (l, t), tile.getchannel("A"))


def _kerned_pieces(run: dict, kerns: bool) -> list[tuple[float, str]]:
    """What Pillow has to draw for a run: ``(offset in points, text)``. Where it cannot kern by itself (no fribidi
    library), the letters are placed one by one at the kerned positions, so that they take the measured width."""
    text, path, size = run["text"], run["path"], run["size"]
    if kerns or not path:
        return [(0.0, text)]
    return [(_width(text[:i + 1], size, path) - _width(ch, size, path), ch) for i, ch in enumerate(text)]


def _draw_text(page, e: dict, dpi: float) -> None:
    from PIL import Image, ImageDraw, ImageFont, features
    k = dpi / 72.0
    px, py = e["pivot"]
    x, y, w, h = e["box"]
    reach = max(math.hypot(cx - px, cy - py) for cx, cy in ((x, y), (x + w, y), (x, y + h), (x + w, y + h)))
    side = int(math.ceil(2 * (reach + e["size"]) * k)) + 8
    if side > 16000:
        raise AnalysisError("a text element is too large at the chosen resolution; lower the dpi.")
    tile = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    d = ImageDraw.Draw(tile)

    def at(ax, ay):
        return ((ax - px) * k + side / 2, (ay - py) * k + side / 2)
    if e["background"] or e["border"]:
        (x0, y0), (x1, y1) = at(x, y), at(x + w, y + h)
        d.rectangle([x0, y0, x1, y1], fill=e["background"],
                    outline=e["border"], width=max(1, round(e["border_width"] * k)) if e["border"] else 0)
    fonts, kerns = {}, features.check("raqm")
    for ln in e["lines"]:
        for r in ln["runs"]:
            f = fonts.get((r["path"], r["size"]))
            if f is None:
                try:
                    f = ImageFont.truetype(r["path"], max(1.0, r["size"] * k))
                except Exception:       # pragma: no cover
                    f = ImageFont.load_default()
                fonts[(r["path"], r["size"])] = f
            for off, piece in _kerned_pieces(r, kerns):
                d.text(at(ln["x"] + r["dx"] + off, ln["baseline"] + r["dy"]), piece, font=f, fill=e["color"], anchor="ls")
        if e["underline"] and ln["w"] > 0:
            uy = ln["baseline"] + e["size"] * 0.12
            d.line([at(ln["x"], uy), at(ln["x"] + ln["w"], uy)], fill=e["color"], width=max(1, round(e["size"] * 0.06 * k)))
    if e["rotation"]:
        tile = tile.rotate(-e["rotation"], resample=Image.BICUBIC)
    if e["opacity"] < 1:
        tile.putalpha(tile.getchannel("A").point(lambda v: round(v * e["opacity"])))
    _composite(page, tile, round(px * k - side / 2), round(py * k - side / 2))


def _svg_doc(els, box, width_px=None, height_px=None) -> bytes:
    """A standalone SVG of some elements, showing ``box`` (x0, y0, x1, y1 in points)."""
    w, h = box[2] - box[0], box[3] - box[1]
    size = f'width="{width_px}" height="{height_px}"' if width_px else f'width="{w:.3f}pt" height="{h:.3f}pt"'
    return (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" {size} '
            f'viewBox="{box[0]:.3f} {box[1]:.3f} {w:.3f} {h:.3f}">' + "".join(svg_one(e, True) for e in els)
            + "</svg>").encode("utf-8")


def draw(page, els: list[dict], dpi: float) -> None:
    """Draw the elements on a PIL page (after all panels)."""
    from PIL import Image
    k = dpi / 72.0
    for is_text, group in _batches(els):
        if is_text:
            for e in group:
                _draw_text(page, e, dpi)
            continue
        cairosvg = _cairosvg()
        bs = [bounds(e) for e in group]
        x0 = max(0, math.floor(min(b[0] for b in bs) * k))
        y0 = max(0, math.floor(min(b[1] for b in bs) * k))
        x1 = min(page.width, math.ceil(max(b[2] for b in bs) * k))
        y1 = min(page.height, math.ceil(max(b[3] for b in bs) * k))
        if x1 <= x0 or y1 <= y0:
            continue
        doc = _svg_doc(group, (x0 / k, y0 / k, x1 / k, y1 / k), x1 - x0, y1 - y0)
        try:
            png = cairosvg.svg2png(bytestring=doc, output_width=x1 - x0, output_height=y1 - y0)
            tile = Image.open(io.BytesIO(png)).convert("RGBA")
        except Exception as exc:
            raise AnalysisError(f"The figure's free elements could not be drawn ({type(exc).__name__}).") from None
        _composite(page, tile, x0, y0)


# ---------------------------------------------------------------------- PDF
def _text_pdf(width: float, height: float, els: list[dict]) -> bytes:
    """A transparent one-page PDF with the given text elements as real text in their own fonts."""
    from matplotlib import rc_context
    from matplotlib.figure import Figure
    from matplotlib.font_manager import FontProperties
    from matplotlib.lines import Line2D
    from matplotlib.patches import Polygon

    from .core.plotstyle import MPL_LOCK
    W, H = width * 72.0, height * 72.0

    def fig_xy(p):
        return (p[0] / W, 1 - p[1] / H)
    with MPL_LOCK, rc_context(rc={"pdf.fonttype": 42}):
        fig = Figure(figsize=(width, height))
        for e in els:
            piv, rot, alpha = e["pivot"], e["rotation"], e["opacity"]
            if e["background"] or e["border"]:
                x, y, w, h = e["box"]
                corners = [fig_xy(_rot(p, piv, rot)) for p in ((x, y), (x + w, y), (x + w, y + h), (x, y + h))]
                fig.add_artist(Polygon(corners, closed=True, transform=fig.transFigure, facecolor=e["background"] or "none",
                                       edgecolor=e["border"] or "none", linewidth=e["border_width"] if e["border"] else 0,
                                       joinstyle="miter", alpha=alpha if alpha < 1 else None))
            for ln in e["lines"]:
                for r in ln["runs"]:
                    if not r["text"]:
                        continue
                    prop = FontProperties(fname=r["path"], size=r["size"]) if r["path"] else FontProperties(size=r["size"])
                    fx, fy = fig_xy(_rot((ln["x"] + r["dx"], ln["baseline"] + r["dy"]), piv, rot))
                    fig.text(fx, fy, r["text"], fontproperties=prop, color=e["color"], ha="left", va="baseline",
                             parse_math=False, rotation=-rot, rotation_mode="anchor", alpha=alpha if alpha < 1 else None)
                if e["underline"] and ln["w"] > 0:
                    uy = ln["baseline"] + e["size"] * 0.12
                    a, b = fig_xy(_rot((ln["x"], uy), piv, rot)), fig_xy(_rot((ln["x"] + ln["w"], uy), piv, rot))
                    fig.add_artist(Line2D([a[0], b[0]], [a[1], b[1]], transform=fig.transFigure, color=e["color"],
                                          linewidth=e["size"] * 0.06, solid_capstyle="butt", alpha=alpha if alpha < 1 else None))
        buf = io.BytesIO()
        fig.savefig(buf, format="pdf", transparent=True, facecolor="none", edgecolor="none",
                    metadata={"CreationDate": None})
    return buf.getvalue()


def merge_pdf(page, els: list[dict], width: float, height: float) -> None:
    """Draw the elements on a pypdf page as vector artwork and real text."""
    from pypdf import PdfReader, Transformation
    W, H = width * 72.0, height * 72.0
    for is_text, group in _batches(els):
        if is_text:
            page.merge_page(PdfReader(io.BytesIO(_text_pdf(width, height, group))).pages[0])
            continue
        src = PdfReader(io.BytesIO(_cairosvg().svg2pdf(bytestring=_svg_doc(group, (0, 0, W, H))))).pages[0]
        box = src.mediabox
        kx, ky = W / float(box.width), H / float(box.height)
        page.merge_transformed_page(src, Transformation().scale(kx, ky).translate(-float(box.left) * kx, -float(box.bottom) * ky))


# ------------------------------------------------------------------- raster
def icon_png(e: dict, dpi: float = 600) -> bytes:
    """An icon element as a transparent PNG (unrotated; flips and opacity applied)."""
    icon = e["icon"]
    px = int(min(max(round(e["w"] / 72 * dpi), 64), 4000))
    sx, sy = (-1 if e["flip_h"] else 1), (-1 if e["flip_v"] else 1)
    w, h = icon["width"], icon["height"]
    doc = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w:g} {h:g}">'
           f'<g opacity="{e["opacity"]:.3g}" transform="translate({w / 2:g} {h / 2:g}) scale({sx} {sy}) translate({-w / 2:g} {-h / 2:g})">'
           f'{icons.inner_svg(icon, e["colors"])}</g></svg>')
    return _cairosvg().svg2png(bytestring=doc.encode("utf-8"), output_width=px, output_height=max(1, round(px * h / w)))


def icon_svg(e: dict) -> bytes:
    """The same picture as ``icon_png``, as a standalone SVG document."""
    icon = e["icon"]
    sx, sy = (-1 if e["flip_h"] else 1), (-1 if e["flip_v"] else 1)
    w, h = icon["width"], icon["height"]
    op = f' opacity="{e["opacity"]:.3g}"' if e["opacity"] < 1 else ""
    flip = f' transform="translate({w / 2:g} {h / 2:g}) scale({sx} {sy}) translate({-w / 2:g} {-h / 2:g})"' if sx < 0 or sy < 0 else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w:g} {h:g}" width="{e["w"]:.2f}" height="{e["h"]:.2f}">'
            f'<g{op}{flip}>{icons.inner_svg(icon, e["colors"])}</g></svg>').encode("utf-8")
