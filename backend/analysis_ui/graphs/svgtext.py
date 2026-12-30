"""Finish a drawing that R made with svglite, for the computers where R's own cairo devices cannot do it.

R draws SVG, PDF and EPS with cairo. Two things go wrong on users' computers:

* macOS: R's cairo needs XQuartz, which most Macs do not have; no device opens at all.
* A font that R's cairo cannot find is silently replaced. On Windows that is every font that ships with the app
  (cairo there only sees fonts installed in Windows), on Linux every one that is not installed system-wide.

In both cases the R engine draws with svglite (which needs no cairo and knows the app's fonts) and this module
makes the result self-contained: letters become outlines from the right font file (SVG, EPS), or real text in the
embedded font (PDF).
"""
from __future__ import annotations

import io
import logging
import math
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass

from ..core.errors import AnalysisError

log = logging.getLogger("analysis_ui")

SVG = "http://www.w3.org/2000/svg"
XLINK = "http://www.w3.org/1999/xlink"
ET.register_namespace("", SVG)
ET.register_namespace("xlink", XLINK)

_GENERIC = {"": "Liberation Sans", "sans": "Liberation Sans", "sans-serif": "Liberation Sans",
            "serif": "Liberation Serif", "mono": "Liberation Mono", "monospace": "Liberation Mono"}


# fonts of Windows, macOS and Linux with large character sets, for what the chosen and the shipped fonts lack
# (Chinese, Japanese, Korean, symbols): an outline needs a font that has the letter
_WIDE = ("Microsoft YaHei", "Yu Gothic", "MS Gothic", "Malgun Gothic", "Segoe UI Symbol", "PingFang SC",
         "Hiragino Sans", "Apple SD Gothic Neo", "Arial Unicode MS", "Noto Sans CJK SC", "Noto Sans CJK JP",
         "WenQuanYi Zen Hei", "Droid Sans Fallback")


def _with_wide_fonts(parts: list[tuple[str, str]], bold: bool, italic: bool) -> list[tuple[str, str]]:
    """``parts`` (text, font file) with the characters their font has no glyph for moved to one that does."""
    from .. import elements
    out: list[tuple[str, str]] = []
    for text, path in parts:
        have = elements._coverage(path)
        if not have or all(ch.isspace() or ord(ch) in have for ch in text):
            out.append((text, path))
            continue
        for i, ch in enumerate(text):
            use = path
            if not ch.isspace() and ord(ch) not in have:
                spare = (elements.font_file(name, bold, italic) for name in _WIDE)
                use = next((p for p in spare if ord(ch) in elements._coverage(p)), path)
            if i and out[-1][1] == use:
                out[-1] = (out[-1][0] + ch, use)
            else:
                out.append((ch, use))
    return out


def is_svglite(svg: str) -> bool:
    head = svg[:2000]                      # on the <svg> or, in newer svglite, on a group just inside it
    return "class='svglite'" in head or 'class="svglite"' in head


def can_convert_to_pdf() -> bool:
    try:
        import cairosvg  # noqa: F401
        return True
    except (ImportError, OSError):
        return False


def _cairosvg():
    try:
        import cairosvg
        return cairosvg
    except (ImportError, OSError):
        raise AnalysisError("Saving this ggplot2 graph as PDF or EPS on this computer needs the cairosvg package "
                            "(pip install 'analysis-ui[office]'). Export it as PNG, TIFF or SVG, or switch the "
                            "graph to matplotlib.") from None


def _declarations(text: str) -> dict[str, str]:
    out = {}
    for part in text.split(";"):
        key, sep, value = part.partition(":")
        if sep:
            out[key.strip()] = value.strip()
    return out


def _style(el) -> dict[str, str]:
    return _declarations(el.get("style") or "")


def _inline_sheet(root) -> None:
    """Write the rules of svglite's style sheet onto the shapes and remove the sheet: it would also restyle other
    drawings on the same page."""
    rules: dict[str, dict[str, str]] = {}
    for sheet in root.iter(f"{{{SVG}}}style"):
        css = re.sub(r"/\*.*?\*/", "", "".join(sheet.itertext()), flags=re.S)
        for selectors, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
            for selector in selectors.split(","):
                words = selector.split()
                if len(words) == 2 and words[0] == ".svglite":
                    rules.setdefault(f"{{{SVG}}}{words[1]}", {}).update(_declarations(body))
    for el in root.iter():
        if el.tag in rules and el.tag != f"{{{SVG}}}text":
            st = {**rules[el.tag], **_style(el)}                  # the element's own style comes first
            el.set("style", " ".join(f"{k}: {v};" for k, v in st.items()))
        if el.get("class") == "svglite":
            del el.attrib["class"]
    for parent in list(root.iter()):
        for child in list(parent):
            if child.tag == f"{{{SVG}}}style":
                parent.remove(child)


@dataclass
class _Run:
    """One piece of one line of text, set in one font file."""
    text: str
    path: str
    size: float
    x: float          # from the anchor point, along the baseline
    stretch: float
    width: float


def _runs(el) -> tuple[list[_Run], dict]:
    from .. import elements
    from ..fonts import register, text_width
    register()
    st = _style(el)
    text = "".join(el.itertext())
    size = float(re.sub(r"[a-z]+$", "", st.get("font-size", "12px")) or 12)
    family = st.get("font-family", "").split(",")[0].strip().strip("\"'")
    family = _GENERIC.get(family.lower(), family)
    bold = st.get("font-weight") in ("bold", "700")
    italic = st.get("font-style") == "italic"
    parts = _with_wide_fonts([(t, p) for t, _family, p in elements.split_by_font(text, family, bold, italic)],
                             bold, italic)
    widths = [text_width(p, t, size) for t, p in parts]
    total = sum(widths)
    # svglite says how wide R measured the string; the outlines take exactly that room, so the layout holds
    wanted = re.match(r"[0-9.]+", el.get("textLength") or "")
    stretch = float(wanted.group(0)) / total if wanted and total > 0 else 1.0
    stretch = min(max(stretch, 0.8), 1.25)        # R may have measured a substitute font: keep the letters' shape
    offset = {"middle": -0.5, "end": -1.0}.get(el.get("text-anchor"), 0.0) * total * stretch
    runs = []
    for (t, path), w in zip(parts, widths):
        runs.append(_Run(t, path, size, offset, stretch, w * stretch))
        offset += w * stretch
    return runs, st


def _num(v: float) -> str:
    return f"{v:.2f}"


def _path_data(run: _Run, x: float, y: float) -> str:
    from matplotlib.font_manager import FontProperties
    from matplotlib.path import Path
    from matplotlib.textpath import text_to_path

    from ..core.plotstyle import MPL_LOCK
    with MPL_LOCK:
        verts, codes = text_to_path.get_text_path(FontProperties(fname=run.path), run.text, ismath=False)
        scale = run.size / text_to_path.FONT_SCALE
    out, i = [], 0
    while i < len(codes):
        code = codes[i]
        n = {Path.CURVE3: 2, Path.CURVE4: 3}.get(code, 1)
        if code == Path.CLOSEPOLY:
            out.append("Z")
        elif code != Path.STOP:
            letter = {Path.MOVETO: "M", Path.LINETO: "L", Path.CURVE3: "Q", Path.CURVE4: "C"}[code]
            out.append(letter + " ".join(f"{_num(x + vx * scale * run.stretch)},{_num(y - vy * scale)}"
                                         for vx, vy in verts[i:i + n]))
        i += n
    return "".join(out)


def _texts(root):
    """Every ``<text>`` with its parent and the ``clip-path`` in force."""
    def walk(el, clip):
        clip = el.get("clip-path") or clip
        for child in list(el):
            if child.tag == f"{{{SVG}}}text":
                yield el, child, child.get("clip-path") or clip
            else:
                yield from walk(child, clip)
    yield from walk(root, None)


def _outline_tree(root) -> None:
    for parent, el, _clip in list(_texts(root)):
        runs, st = _runs(el)
        x, y = float(el.get("x") or 0), float(el.get("y") or 0)
        group = ET.Element(f"{{{SVG}}}g")
        if el.get("transform"):
            group.set("transform", el.get("transform"))
        paint = f"stroke: none; fill: {st.get('fill', '#000000')};"
        if st.get("fill-opacity"):
            paint += f" fill-opacity: {st['fill-opacity']};"
        group.set("style", paint)
        for run in runs:
            d = _path_data(run, x + run.x, y)
            if d:
                ET.SubElement(group, f"{{{SVG}}}path", {"d": d})
        group.tail = el.tail
        at = list(parent).index(el)
        parent.remove(el)
        parent.insert(at, group)


def _parse(svg: bytes):
    root = ET.fromstring(svg)
    _inline_sheet(root)
    return root


def _write(root) -> bytes:
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def outline(svg: bytes) -> bytes:
    """A self-contained SVG: no style sheet, and every letter drawn as a shape from its font file."""
    root = _parse(svg)
    _outline_tree(root)
    return _write(root)


def _text_layer(root, width: float, height: float) -> bytes:
    """The texts of the drawing as a transparent PDF page with real text in the embedded fonts."""
    from matplotlib import rc_context
    from matplotlib.colors import to_rgba
    from matplotlib.figure import Figure
    from matplotlib.font_manager import FontProperties
    from matplotlib.transforms import Bbox

    from ..core.plotstyle import MPL_LOCK
    clips = {}
    for cp in root.iter(f"{{{SVG}}}clipPath"):
        r = cp.find(f"{{{SVG}}}rect")
        if r is not None:
            clips[f"url(#{cp.get('id')})"] = [float(r.get(k)) for k in ("x", "y", "width", "height")]
    items = []
    for _parent, el, clip in _texts(root):
        runs, st = _runs(el)
        tx = ty = angle = 0.0
        move = re.search(r"translate\(\s*([-0-9.e]+)[ ,]+([-0-9.e]+)", el.get("transform") or "")
        turn = re.search(r"rotate\(\s*([-0-9.e]+)", el.get("transform") or "")
        if move:
            tx, ty = float(move.group(1)), float(move.group(2))
        if turn:
            angle = float(turn.group(1))
        cos, sin = math.cos(math.radians(angle)), math.sin(math.radians(angle))
        x, y = float(el.get("x") or 0), float(el.get("y") or 0)
        for run in runs:
            lx, ly = x + run.x, y
            items.append((run, tx + lx * cos - ly * sin, ty + lx * sin + ly * cos, angle, st, clips.get(clip)))
    with MPL_LOCK, rc_context(rc={"pdf.fonttype": 42}):
        fig = Figure(figsize=(width / 72.0, height / 72.0), dpi=72)
        for run, x, y, angle, st, clip in items:
            fill = st.get("fill", "#000000")
            if fill == "none" or not run.text.strip():
                continue
            alpha = float(st.get("fill-opacity", 1))
            t = fig.text(x / width, 1 - y / height, run.text, fontproperties=FontProperties(fname=run.path, size=run.size),
                         color=to_rgba(fill), alpha=alpha if alpha < 1 else None, ha="left", va="baseline",
                         rotation=-angle, rotation_mode="anchor", parse_math=False)
            if clip:
                cx, cy, cw, ch = clip
                t.set_clip_box(Bbox.from_bounds(cx, height - cy - ch, cw, ch))
                t.set_clip_on(True)
        buf = io.BytesIO()
        fig.savefig(buf, format="pdf", transparent=True, facecolor="none", edgecolor="none",
                    metadata={"CreationDate": None})
    return buf.getvalue()


def to_pdf(svg: bytes) -> bytes:
    """A PDF of the drawing: the shapes through cairo, the text as text in its embedded font on top."""
    cairosvg = _cairosvg()
    root = _parse(svg)
    try:
        from pypdf import PdfReader, PdfWriter
    except ImportError:          # without pypdf: letters as outlines
        _outline_tree(root)
        return cairosvg.svg2pdf(bytestring=_write(root))
    width, height = (float(re.match(r"[0-9.]+", root.get(k)).group(0)) for k in ("width", "height"))
    text = _text_layer(root, width, height)
    for parent, el, _clip in list(_texts(root)):
        parent.remove(el)
    writer = PdfWriter()
    page = writer.add_page(PdfReader(io.BytesIO(cairosvg.svg2pdf(bytestring=_write(root)))).pages[0])
    page.merge_page(PdfReader(io.BytesIO(text)).pages[0])
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def to_eps(svg: bytes) -> bytes:
    return _cairosvg().svg2eps(bytestring=outline(svg))


def convert(svg: bytes, fmt: str) -> bytes:
    """``svg`` as drawn by svglite, finished as ``fmt`` (svg, pdf or eps)."""
    return {"svg": outline, "pdf": to_pdf, "eps": to_eps}[fmt](svg)


def outline_results(result) -> None:
    """Finish the plots of an analysis that R drew with svglite (in place)."""
    for el in (result or {}).get("elements") or []:
        if isinstance(el, dict) and el.get("type") == "plot" and is_svglite(el.get("svg") or ""):
            try:
                el["svg"] = outline(el["svg"].encode("utf-8")).decode("utf-8")
            except Exception:          # the svglite drawing is still a correct picture
                log.warning("could not outline the text of an R plot", exc_info=True)
