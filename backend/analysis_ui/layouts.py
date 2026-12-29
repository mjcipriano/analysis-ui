"""Figure layouts: graphs, images, text and blank panels arranged in a grid
with panel labels (A, B, C …), exported as one figure.

    spec = {"panels": [{"graph": {...}, "data": {...}}, ...],
            "cols": 2, "width": 7.0, "panel_height": 2.8, "gap": 0.15,
            "labels": "A" | "a" | "1" | "none", "label_size": 14,
            "background": "#FFFFFF"}

A panel has a ``kind``: "graph" (the default, as above), "image", "text" or
"blank"; see ``figures`` for the image and text panel options. Text and blank
panels get no panel letter unless they carry ``"label": true``.

``spec["elements"]`` is an optional list of free elements (text boxes, icons,
shapes, small images) drawn above all panels anywhere on the page; see
``elements``.

A figure without panels is a free canvas for such elements (a schematic):
``{"panels": [], "width": 7.0, "canvas": {"height": 4.0}, "elements": [...]}``
is a page of 7 × 4 in; ``background`` (a colour) and ``transparent`` apply as
for every figure.

Every graph panel is re-rendered at the size of its cell, so fonts and line
widths are identical across panels. SVG and PDF output are vector compositions (PDF
needs ``pypdf``; without it the page is a raster image inside a PDF); raster
formats are composed at the requested dpi.
"""
from __future__ import annotations

import io
import math
import re
from concurrent.futures import ThreadPoolExecutor

from . import elements, figures
from .core.errors import AnalysisError
from .graphs.registry import render_graph

MAX_PANELS = 24


def _geometry(spec: dict):
    """Resolve the page grid. Each panel may carry ``cell`` =
    ``{"col", "row", "colspan", "rowspan"}`` (grid units); panels without one
    flow left-to-right, top-to-bottom, one cell each. Returns the panels, the
    page size and one rectangle (x, y, w, h in inches) per panel."""
    panels = spec.get("panels") or []
    canvas = spec.get("canvas") if isinstance(spec.get("canvas"), dict) else None
    if not panels and canvas:           # a free canvas: a page of a given size for free elements, without a grid
        try:
            width = min(max(float(spec.get("width") or 7.0), 0.5), 40.0)
            height = min(max(float(canvas.get("height") or 4.0), 0.4), 40.0)
        except (TypeError, ValueError):
            raise AnalysisError("The size of the canvas is not a number.") from None
        return [], width, height, [], "", 16.0
    if not panels:
        raise AnalysisError("Add at least one graph to the layout.")
    if len(panels) > MAX_PANELS:
        raise AnalysisError(f"A layout can hold at most {MAX_PANELS} graphs.")
    cols = max(1, min(int(spec.get("cols") or 2), 12))
    width = min(max(float(spec.get("width") or 7.0), 2.0), 40.0)
    gap = min(max(float(spec.get("gap") if spec.get("gap") is not None else 0.15), 0.0), 2.0)
    ph = min(max(float(spec.get("panel_height") or 2.8), 0.8), 20.0)
    cells, flow = [], 0
    for i, p in enumerate(panels):
        if not isinstance(p, dict):
            raise AnalysisError(f"Panel {i + 1} is not a panel description.")
        figures.panel_kind(p)
        c = p.get("cell") if isinstance(p.get("cell"), dict) else None
        if c:
            col = min(max(int(c.get("col") or 0), 0), cols - 1)
            row = max(int(c.get("row") or 0), 0)
            cs = min(max(int(c.get("colspan") or 1), 1), cols - col)
            rs = min(max(int(c.get("rowspan") or 1), 1), 12)
        else:
            col, row, cs, rs = flow % cols, flow // cols, 1, 1
            flow += 1
        cells.append((col, row, cs, rs))
    if all(not isinstance(p.get("cell"), dict) for p in panels):
        cols = min(cols, len(panels))
    rows = max(r + rs for _, r, _, rs in cells)
    cw = (width - gap * (cols - 1)) / cols
    if cw < 0.8:
        raise AnalysisError("The page is too narrow for this many columns.")
    title = str(spec.get("title") or "").strip()
    tsize = min(max(float(spec.get("title_size") or 16), 6.0), 60.0)
    top = (tsize * 1.6 / 72) if title else 0.0
    height = top + rows * ph + gap * (rows - 1)
    rects = [(col * (cw + gap), top + row * (ph + gap), cs * cw + (cs - 1) * gap, rs * ph + (rs - 1) * gap)
             for col, row, cs, rs in cells]
    return panels, width, height, rects, title, tsize


def _label(style: str, i: int) -> str:
    if style == "A":
        return chr(65 + i % 26)
    if style == "a":
        return chr(97 + i % 26)
    if style == "1":
        return str(i + 1)
    return ""


def panel_labels(panels, style: str) -> list[str]:
    """The label of every panel ("" for none). Panels without a label (text
    and blank panels by default) do not use up a letter."""
    out, n = [], 0
    for p in panels:
        if figures.has_label(p):
            out.append(_label(style, n))
            n += 1
        else:
            out.append("")
    return out


def label_spots(panels, plans, rects, size: float, ink: str) -> list[tuple[float, float, str]]:
    """Top-left corner (inches) and colour of every panel's letter."""
    return [figures.label_spot(p, plan, rect, size, ink) for p, plan, rect in zip(panels, plans, rects)]


def _render_panels(panels, rects, fmt, dpi):
    """The rendered image of every graph panel (None for other kinds)."""
    def one(p, rect):
        if figures.panel_kind(p) != "graph":
            return None
        g = dict(p.get("graph") or {})
        g["options"] = dict(g.get("options") or {}, width=round(rect[2], 4), height=round(rect[3], 4))
        return render_graph(g, p.get("data"), fmt=fmt, dpi=dpi)[0]
    # matplotlib renders are serialised by a lock; ggplot2 panels use the R pool
    with ThreadPoolExecutor(max_workers=2) as ex:
        futures = [ex.submit(one, p, r) for p, r in zip(panels, rects)]
        out = []
        for i, f in enumerate(futures):
            try:
                out.append(f.result())
            except AnalysisError as exc:
                raise AnalysisError(f"Panel {i + 1}: {exc}") from None
        return out


_ID = re.compile(r'\bid="([^"]+)"')


def _embed_svg(svg: str, prefix: str, x: float, y: float, w: float, h: float) -> str:
    """Nest one SVG document at (x, y) pt with size (w, h) pt, giving its ids a
    unique prefix so clip paths and glyph definitions of different panels do
    not collide."""
    svg = re.sub(r"<\?xml[^>]*\?>|<!DOCTYPE[^>]*>", "", svg).strip()
    ids = set(_ID.findall(svg))
    if ids:
        svg = _ID.sub(lambda m: f'id="{prefix}{m.group(1)}"', svg)
        svg = re.sub(r'url\(#([^)]+)\)', lambda m: f"url(#{prefix}{m.group(1)})" if m.group(1) in ids else m.group(0), svg)
        svg = re.sub(r'href="#([^"]+)"', lambda m: f'href="#{prefix}{m.group(1)}"' if m.group(1) in ids else m.group(0), svg)
    m = re.match(r"<svg\b([^>]*)>", svg)
    if not m:
        raise AnalysisError("A panel could not be composed (unexpected SVG).")
    attrs = m.group(1)
    vb = re.search(r'viewBox="([^"]+)"', attrs)
    keep = " ".join(re.findall(r'xmlns(?::\w+)?="[^"]+"', attrs))
    view = f' viewBox="{vb.group(1)}"' if vb else ""
    head = f'<svg {keep}{view} x="{x:.3f}" y="{y:.3f}" width="{w:.3f}" height="{h:.3f}" preserveAspectRatio="xMidYMid meet">'
    return head + svg[m.end():]


def _text_overlay_pdf(width, height, texts, background=None) -> bytes:
    """A one-page PDF of the figure size holding only real (selectable) text:
    ``texts`` = [(x_pt, y_pt_from_top, text, size_pt, colour, anchor)]. With
    ``background`` the page is filled with that colour instead of transparent."""
    from matplotlib import font_manager, rc_context
    from matplotlib.figure import Figure

    from .core.plotstyle import MPL_LOCK
    have = {f.name for f in font_manager.fontManager.ttflist}
    family = [f for f in ("Liberation Sans", "Arial", "Helvetica") if f in have] + ["DejaVu Sans"]
    with MPL_LOCK, rc_context(rc={"pdf.fonttype": 42, "font.family": family}):
        fig = Figure(figsize=(width, height))
        for x, y, text, size, color, anchor in texts:
            fig.text(x / (width * 72), 1 - y / (height * 72), text, fontsize=size, fontweight="bold", color=color,
                     ha=anchor, va="baseline", parse_math=False)
        buf = io.BytesIO()
        fig.savefig(buf, format="pdf", transparent=background is None,
                    facecolor=background or "none", edgecolor="none", metadata={"CreationDate": None})
    return buf.getvalue()


def _esc(text: str) -> str:
    return str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _svg_prims(plan, index: int = 0) -> list[str]:
    """SVG elements (page coordinates in pt) of an image or text panel.
    Clipped elements (annotations on a picture) are grouped under one clip path."""
    out = []
    clipped = False
    for q in plan.prims:
        clip = getattr(q, "clip", None)
        if clip and not clipped:
            cid = f"panel{index}-frame"
            out.append(f'<clipPath id="{cid}"><rect x="{clip[0] * 72:.3f}" y="{clip[1] * 72:.3f}" '
                       f'width="{clip[2] * 72:.3f}" height="{clip[3] * 72:.3f}"/></clipPath>')
            out.append(f'<g data-role="annotations" clip-path="url(#{cid})">')
            clipped = True
        elif clipped and not clip:
            out.append("</g>")
            clipped = False
        if isinstance(q, figures.Rect):
            paint = f'fill="{q.fill}"' if q.fill else 'fill="none"'
            if q.stroke:
                paint += f' stroke="{q.stroke}" stroke-width="{q.stroke_width:.2f}"'
            out.append(f'<rect data-role="{q.role}" x="{q.x * 72:.3f}" y="{q.y * 72:.3f}" width="{q.w * 72:.3f}" '
                       f'height="{q.h * 72:.3f}" {paint}/>')
        elif isinstance(q, figures.Image):
            pic = q.picture
            out.append(f'<svg data-role="image" x="{q.x * 72:.3f}" y="{q.y * 72:.3f}" width="{q.w * 72:.3f}" '
                       f'height="{q.h * 72:.3f}" viewBox="{q.sx:.4f} {q.sy:.4f} {q.sw:.4f} {q.sh:.4f}" '
                       f'preserveAspectRatio="none" overflow="hidden">'
                       f'<image width="{pic.ref_w:.4f}" height="{pic.ref_h:.4f}" preserveAspectRatio="none" '
                       f'xlink:href="{pic.data_url(q.w / q.sw)}"/></svg>')
        elif isinstance(q, figures.Line):
            shaft, tri = q.parts()
            parts = []
            if shaft:
                parts.append(f'<line x1="{shaft[0] * 72:.3f}" y1="{shaft[1] * 72:.3f}" x2="{shaft[2] * 72:.3f}" '
                             f'y2="{shaft[3] * 72:.3f}" stroke="{q.color}" stroke-width="{q.width:.2f}"/>')
            if tri:
                pts = " ".join(f"{x * 72:.3f},{y * 72:.3f}" for x, y in tri)
                parts.append(f'<polygon points="{pts}" fill="{q.color}"/>')
            if len(parts) == 1:
                out.append(parts[0].replace(" ", f' data-role="{q.role}" ', 1))
            else:
                out.append(f'<g data-role="{q.role}">' + "".join(parts) + "</g>")
        elif isinstance(q, figures.Ellipse):
            out.append(f'<ellipse data-role="{q.role}" cx="{(q.x + q.w / 2) * 72:.3f}" cy="{(q.y + q.h / 2) * 72:.3f}" '
                       f'rx="{q.w * 36:.3f}" ry="{q.h * 36:.3f}" fill="none" stroke="{q.stroke}" '
                       f'stroke-width="{q.stroke_width:.2f}"/>')
        else:
            anchor = {"left": "start", "center": "middle", "right": "end"}[q.anchor]
            turn = f' transform="rotate({-q.rotate:g} {q.x * 72:.2f} {q.y * 72:.2f})"' if q.rotate else ""
            out.append(f'<text data-role="{q.role}" x="{q.x * 72:.2f}" y="{q.y * 72:.2f}" text-anchor="{anchor}" '
                       f'font-family="{figures.FAMILY}" font-weight="{700 if q.bold else 400}" '
                       f'font-size="{q.size:.2f}" fill="{q.color}"{turn}>{_esc(q.text)}</text>')
    if clipped:
        out.append("</g>")
    return out


def _svg_raster(pic, scale: float, dpi: float):
    """An SVG picture as pixels: ``scale`` inches per reference pixel."""
    from PIL import Image
    try:
        import cairosvg
    except (ImportError, OSError):
        raise AnalysisError("SVG image panels need the cairosvg package for this format "
                            "(pip install 'analysis-ui[office]'); export the figure as SVG instead.") from None
    k = min(scale * dpi, 12000 / max(pic.ref_w, pic.ref_h))
    try:
        png = cairosvg.svg2png(bytestring=pic.data, output_width=max(1, round(pic.ref_w * k)),
                               output_height=max(1, round(pic.ref_h * k)))
        return Image.open(io.BytesIO(png)).convert("RGBA")
    except Exception as exc:
        raise AnalysisError(f"An SVG image panel could not be drawn ({type(exc).__name__}).") from None


def _visible_pixels(q, dpi: float, size: tuple[int, int] | None = None, cap: float | None = None):
    """The visible part of a panel picture as a PIL image. With ``size`` it is
    resampled to exactly that many pixels; otherwise it keeps the picture's own
    pixels (at most ``cap`` per inch)."""
    from PIL import Image
    pic = q.picture
    if pic.pdf:
        im = figures.pdf_raster(pic, min(q.w / q.sw * dpi, 12000 / max(pic.ref_w, pic.ref_h)))
    else:
        im = _svg_raster(pic, q.w / q.sw, dpi) if pic.vector else pic.pil()
    kx, ky = im.width / pic.ref_w, im.height / pic.ref_h
    box = (q.sx * kx, q.sy * ky, (q.sx + q.sw) * kx, (q.sy + q.sh) * ky)
    if size is None:
        w, h = max(1, round(box[2] - box[0])), max(1, round(box[3] - box[1]))
        if cap and w / q.w > cap:
            w, h = max(1, round(q.w * cap)), max(1, round(q.h * cap))
        size = (w, h)
    up = size[0] > box[2] - box[0]
    return im.resize(size, Image.BICUBIC if up else Image.LANCZOS, box=box)


def _pil_font(pt: float, dpi: float, bold: bool):
    from PIL import ImageFont
    try:
        return ImageFont.truetype(figures.font_path(bold), max(4, round(pt * dpi / 72)))
    except Exception:       # pragma: no cover
        return ImageFont.load_default()


def _stamp(page, mask, x0: int, y0: int, color: str) -> None:
    """Paint ``color`` through a greyscale mask whose top-left corner is at (x0, y0) px."""
    from PIL import Image
    if x0 < 0 or y0 < 0:
        mask = mask.crop((max(0, -x0), max(0, -y0), mask.width, mask.height))
        x0, y0 = max(0, x0), max(0, y0)
    if mask.width < 1 or mask.height < 1:
        return
    if page.mode == "RGBA":
        layer = Image.new("RGBA", mask.size, color)
        layer.putalpha(mask)
        w, h = min(mask.width, page.width - x0), min(mask.height, page.height - y0)
        if w > 0 and h > 0:
            page.alpha_composite(layer.crop((0, 0, w, h)), (x0, y0))
    else:
        page.paste(Image.new(page.mode, mask.size, color), (x0, y0), mask)


def _clip_px(clip, dpi):
    if not clip:
        return None
    return (round(clip[0] * dpi), round(clip[1] * dpi), round((clip[0] + clip[2]) * dpi), round((clip[1] + clip[3]) * dpi))


def _draw_shape(page, q, dpi: int) -> None:
    """A line, arrow, outlined rectangle or ellipse: anti-aliased (drawn
    4× larger, then reduced) and cut off at the element's clip rectangle."""
    from PIL import Image, ImageDraw
    if isinstance(q, figures.Line):
        shaft, tri = q.parts()
        pts = list(tri or []) + ([shaft[:2], shaft[2:]] if shaft else [])
        half = q.width / 144
    else:
        pts = [(q.x, q.y), (q.x + q.w, q.y + q.h)]
        half = q.stroke_width / 144
    box = [math.floor((min(p[0] for p in pts) - half) * dpi) - 1, math.floor((min(p[1] for p in pts) - half) * dpi) - 1,
           math.ceil((max(p[0] for p in pts) + half) * dpi) + 1, math.ceil((max(p[1] for p in pts) + half) * dpi) + 1]
    clip = _clip_px(q.clip, dpi) or (0, 0, page.width, page.height)
    box = [max(box[0], clip[0], 0), max(box[1], clip[1], 0), min(box[2], clip[2], page.width), min(box[3], clip[3], page.height)]
    w, h = box[2] - box[0], box[3] - box[1]
    if w < 1 or h < 1:
        return
    ss = 4 if w * h <= 4_000_000 else 2 if w * h <= 16_000_000 else 1
    mask = Image.new("L", (w * ss, h * ss), 0)
    d = ImageDraw.Draw(mask)
    k = dpi * ss

    def at(x, y):
        return (x * k - box[0] * ss, y * k - box[1] * ss)
    if isinstance(q, figures.Line):
        if shaft:
            (ax, ay), (bx, by) = at(*shaft[:2]), at(*shaft[2:])
            n = math.hypot(bx - ax, by - ay) or 1.0
            ox, oy = -(by - ay) / n * half * k, (bx - ax) / n * half * k
            d.polygon([(ax + ox, ay + oy), (bx + ox, by + oy), (bx - ox, by - oy), (ax - ox, ay - oy)], fill=255)
        if tri:
            d.polygon([at(*p) for p in tri], fill=255)
    else:
        (ax, ay), (bx, by) = at(q.x, q.y), at(q.x + q.w, q.y + q.h)
        hw = half * k
        line = max(1, round(2 * hw))
        outer = [ax - hw, ay - hw, bx + hw, by + hw]
        if isinstance(q, figures.Ellipse):
            d.ellipse(outer, outline=255, width=line)
        else:
            d.rectangle(outer, outline=255, width=line)
    if ss > 1:
        mask = mask.resize((w, h), Image.BOX)             # an exact area average: no ringing inside thick lines
    _stamp(page, mask, box[0], box[1], q.color if isinstance(q, figures.Line) else q.stroke)


def _draw_text(page, q, dpi: int) -> None:
    """A rotated and/or clipped line of text."""
    from PIL import Image, ImageDraw
    font = _pil_font(q.size, dpi, q.bold)
    tw = font.getlength(q.text)
    try:
        asc, desc = font.getmetrics()
    except Exception:       # pragma: no cover
        asc, desc = round(q.size * dpi / 72), round(q.size * dpi / 288)
    pad = 2
    tile = Image.new("L", (math.ceil(tw) + 2 * pad, asc + desc + 2 * pad), 0)
    ImageDraw.Draw(tile).text((pad, pad + asc), q.text, font=font, fill=255, anchor="ls")
    ax, ay = pad + {"left": 0.0, "center": tw / 2, "right": tw}[q.anchor], pad + asc
    if q.rotate:
        cx, cy = tile.width / 2, tile.height / 2
        tile = tile.rotate(q.rotate, resample=Image.BICUBIC, expand=True)
        t = math.radians(q.rotate)
        dx, dy = ax - cx, ay - cy
        ax = tile.width / 2 + dx * math.cos(t) + dy * math.sin(t)
        ay = tile.height / 2 - dx * math.sin(t) + dy * math.cos(t)
    x0, y0 = round(q.x * dpi - ax), round(q.y * dpi - ay)
    clip = _clip_px(q.clip, dpi)
    if clip:
        l, t, r, b = max(x0, clip[0]), max(y0, clip[1]), min(x0 + tile.width, clip[2]), min(y0 + tile.height, clip[3])
        if r <= l or b <= t:
            return
        tile = tile.crop((l - x0, t - y0, r - x0, b - y0))
        x0, y0 = l, t
    _stamp(page, tile, x0, y0, q.color)


def _draw_prims(page, draw, plan, dpi: int) -> None:
    """Draw an image or text panel onto the raster page."""
    for q in plan.prims:
        if isinstance(q, (figures.Line, figures.Ellipse)) or (isinstance(q, figures.Rect) and q.clip):
            _draw_shape(page, q, dpi)
        elif isinstance(q, figures.Text) and (q.rotate or q.clip):
            _draw_text(page, q, dpi)
        elif isinstance(q, figures.Rect):
            x0, y0, x1, y1 = round(q.x * dpi), round(q.y * dpi), round((q.x + q.w) * dpi), round((q.y + q.h) * dpi)
            x1, y1 = max(x1, x0 + 1), max(y1, y0 + 1)
            if q.fill:
                draw.rectangle([x0, y0, x1 - 1, y1 - 1], fill=q.fill)
            if q.stroke:
                draw.rectangle([x0, y0, x1 - 1, y1 - 1], outline=q.stroke, width=max(1, round(q.stroke_width * dpi / 72)))
        elif isinstance(q, figures.Image):
            x0, y0 = round(q.x * dpi), round(q.y * dpi)
            size = (max(1, round((q.x + q.w) * dpi) - x0), max(1, round((q.y + q.h) * dpi) - y0))
            im = _visible_pixels(q, dpi, size)
            if im.mode == "RGBA":
                if page.mode == "RGBA":
                    page.alpha_composite(im, (x0, y0))
                else:
                    page.paste(im, (x0, y0), im)
            else:
                page.paste(im.convert(page.mode), (x0, y0))
        else:
            draw.text((q.x * dpi, q.y * dpi), q.text, font=_pil_font(q.size, dpi, q.bold), fill=q.color,
                      anchor={"left": "ls", "center": "ms", "right": "rs"}[q.anchor])


def _prims_pdf(width, height, prims, dpi: int) -> bytes:
    """A transparent one-page PDF of the figure size with rectangles, raster
    pictures (kept at their own resolution, at most ``dpi``) and real text."""
    import numpy as np
    from matplotlib import font_manager, rc_context
    from matplotlib.figure import Figure
    from matplotlib.lines import Line2D
    from matplotlib.patches import Ellipse, Polygon, Rectangle
    from matplotlib.transforms import Bbox, TransformedBbox

    from .core.plotstyle import MPL_LOCK
    have = {f.name for f in font_manager.fontManager.ttflist}
    family = [f for f in ("Liberation Sans", "Arial", "Helvetica") if f in have] + ["DejaVu Sans"]
    with MPL_LOCK, rc_context(rc={"pdf.fonttype": 42, "font.family": family, "image.composite_image": False}):
        fig = Figure(figsize=(width, height))

        def put(artist, q):
            fig.add_artist(artist)
            clip = getattr(q, "clip", None)
            if clip:
                artist.set_clip_box(TransformedBbox(Bbox.from_bounds(
                    clip[0] / width, 1 - (clip[1] + clip[3]) / height, clip[2] / width, clip[3] / height), fig.transFigure))
                artist.set_clip_on(True)
            return artist
        for q in prims:
            if isinstance(q, figures.Rect):
                put(Rectangle((q.x / width, 1 - (q.y + q.h) / height), q.w / width, q.h / height,
                              transform=fig.transFigure, facecolor=q.fill or "none",
                              edgecolor=q.stroke or "none", linewidth=q.stroke_width if q.stroke else 0,
                              joinstyle="miter"), q)
            elif isinstance(q, figures.Line):
                shaft, tri = q.parts()
                if shaft:
                    put(Line2D([shaft[0] / width, shaft[2] / width], [1 - shaft[1] / height, 1 - shaft[3] / height],
                               transform=fig.transFigure, color=q.color, linewidth=q.width, solid_capstyle="butt"), q)
                if tri:
                    put(Polygon([(x / width, 1 - y / height) for x, y in tri], closed=True, transform=fig.transFigure,
                                facecolor=q.color, edgecolor="none", linewidth=0), q)
            elif isinstance(q, figures.Ellipse):
                put(Ellipse(((q.x + q.w / 2) / width, 1 - (q.y + q.h / 2) / height), q.w / width, q.h / height,
                            transform=fig.transFigure, facecolor="none", edgecolor=q.stroke, linewidth=q.stroke_width), q)
            elif isinstance(q, figures.Image):
                ax = fig.add_axes([q.x / width, 1 - (q.y + q.h) / height, q.w / width, q.h / height])
                ax.set_axis_off()
                ax.imshow(np.asarray(_visible_pixels(q, dpi, cap=dpi)), extent=(0, 1, 0, 1), interpolation="none",
                          aspect="auto")
                ax.set_xlim(0, 1)
                ax.set_ylim(0, 1)
            else:
                t = fig.text(q.x / width, 1 - q.y / height, q.text, fontsize=q.size,
                             fontweight="bold" if q.bold else "normal", color=q.color, ha=q.anchor, va="baseline",
                             parse_math=False, rotation=q.rotate, rotation_mode="anchor")
                if q.clip:
                    t.set_clip_box(TransformedBbox(Bbox.from_bounds(
                        q.clip[0] / width, 1 - (q.clip[1] + q.clip[3]) / height, q.clip[2] / width, q.clip[3] / height),
                        fig.transFigure))
                    t.set_clip_on(True)
        buf = io.BytesIO()
        fig.savefig(buf, format="pdf", transparent=True, facecolor="none", edgecolor="none", dpi=dpi,
                    metadata={"CreationDate": None})
    return buf.getvalue()


def _merge_svg_picture(page, q, H: float) -> None:
    """Place an SVG picture or a PDF page on the PDF page as vector artwork, clipped to its frame."""
    from pypdf import PdfReader, Transformation
    from pypdf.generic import RectangleObject
    if q.picture.pdf:
        src = PdfReader(io.BytesIO(q.picture.data)).pages[0]
    else:
        import cairosvg
        src = PdfReader(io.BytesIO(cairosvg.svg2pdf(bytestring=q.picture.data))).pages[0]
    box = src.mediabox
    left, bottom, pw, ph = float(box.left), float(box.bottom), float(box.width), float(box.height)
    ux, uy = pw / q.picture.ref_w, ph / q.picture.ref_h
    cl, cb = left + q.sx * ux, bottom + (q.picture.ref_h - q.sy - q.sh) * uy
    crop = RectangleObject([cl, cb, cl + q.sw * ux, cb + q.sh * uy])
    src.cropbox = crop
    src.trimbox = crop
    kx, ky = q.w * 72 / (q.sw * ux), q.h * 72 / (q.sh * uy)
    page.merge_transformed_page(src, Transformation().scale(kx, ky).translate(
        q.x * 72 - cl * kx, H - (q.y + q.h) * 72 - cb * ky))


def _vector_pdf(panels, width, height, rects, title, tsize, style, size, bg, ink, transparent, dpi, els=()) -> bytes:
    """Every panel is rendered as its own PDF and placed on one page, so lines
    and text stay vector; the title and panel labels are real text on top."""
    from pypdf import PdfReader, PdfWriter, Transformation
    plans = figures.plan_panels(panels, rects)
    labels = panel_labels(panels, style)
    spots = label_spots(panels, plans, rects, size, ink)
    parts = _render_panels(panels, rects, "pdf", dpi)
    W, H = width * 72, height * 72
    writer = PdfWriter()
    if transparent:
        page = writer.add_blank_page(width=W, height=H)
    else:
        base = PdfReader(io.BytesIO(_text_overlay_pdf(width, height, [], background=bg))).pages[0]
        page = writer.add_page(base)
    texts = []
    if title:
        texts.append((W / 2, tsize * 1.05, title, tsize, ink, "center"))
    # image and text panels: backgrounds first, then vector (SVG) pictures, then everything else
    prims = [q for plan in plans if plan for q in plan.prims]
    under = [q for q in prims if isinstance(q, figures.Rect) and q.role == "background"]
    vectors = [q for q in prims if isinstance(q, figures.Image) and q.picture.vector]
    over = [q for q in prims if q not in under and q not in vectors]
    if under:
        page.merge_page(PdfReader(io.BytesIO(_prims_pdf(width, height, under, dpi))).pages[0])
    for i, (pdf, (rx, ry, rw, rh)) in enumerate(zip(parts, rects)):
        if pdf is not None:
            src = PdfReader(io.BytesIO(pdf)).pages[0]
            box = src.mediabox
            pw, ph = float(box.width), float(box.height)
            if pw <= 0 or ph <= 0:
                raise ValueError("empty panel page")
            scale = min(rw * 72 / pw, rh * 72 / ph)
            tx = rx * 72 + (rw * 72 - pw * scale) / 2 - float(box.left) * scale
            ty = H - (ry + rh) * 72 + (rh * 72 - ph * scale) / 2 - float(box.bottom) * scale
            page.merge_transformed_page(src, Transformation().scale(scale, scale).translate(tx, ty))
        lab = labels[i]
        if lab:
            lx, ly, color = spots[i]
            texts.append((lx * 72 + 3, ly * 72 + size * 0.95, lab, size, color, "left"))
    failed = []
    for q in vectors:
        if q.picture.pdf:               # an unusual PDF that cannot be merged is placed as pixels instead
            try:
                _merge_svg_picture(page, q, H)
            except Exception:
                failed.append(q)
        else:
            _merge_svg_picture(page, q, H)
    if failed:
        page.merge_page(PdfReader(io.BytesIO(_prims_pdf(width, height, failed, max(dpi, 600)))).pages[0])
    if over:
        page.merge_page(PdfReader(io.BytesIO(_prims_pdf(width, height, over, max(dpi, 600)))).pages[0])
    if texts:
        page.merge_page(PdfReader(io.BytesIO(_text_overlay_pdf(width, height, texts))).pages[0])
    if els:                                 # free elements: above everything, in their own order
        elements.merge_pdf(page, els, width, height)
    page.mediabox.upper_right = (W, H)
    writer.add_metadata({"/Producer": "Analysis UI"})
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def render_layout(spec: dict, fmt: str = "svg", dpi: int = 300) -> bytes:
    panels, width, height, rects, title, tsize = _geometry(spec)
    style = spec.get("labels") or "A"
    size = min(max(float(spec.get("label_size") or 14), 4.0), 60.0)
    bg = spec.get("background") or "#FFFFFF"
    ink = spec.get("label_color") or "#111111"
    transparent = bool(spec.get("transparent"))
    family = "Liberation Sans, Arial, Helvetica, sans-serif"

    if fmt not in ("svg", "png", "pdf", "tiff", "jpg"):
        raise AnalysisError(f"Unsupported image format: {fmt}")
    plans = figures.plan_panels(panels, rects)          # reads the images: fails early with a clear reason
    labels = panel_labels(panels, style)
    spots = label_spots(panels, plans, rects, size, ink)
    els = elements.resolve(spec, width)                 # free text, icons, shapes and images above the panels
    if fmt == "svg":
        parts = _render_panels(panels, rects, "svg", dpi)
        W, H = width * 72, height * 72
        out = [f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
               f'width="{W:.2f}pt" height="{H:.2f}pt" viewBox="0 0 {W:.2f} {H:.2f}">']
        if not transparent:
            out.append(f'<rect width="100%" height="100%" fill="{bg}"/>')
        if title:
            safe = title.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            out.append(f'<text x="{W / 2:.2f}" y="{tsize * 1.05:.2f}" text-anchor="middle" font-family="{family}" '
                       f'font-weight="700" font-size="{tsize:.2f}" fill="{ink}">{safe}</text>')
        for i, (svg, (rx, ry, rw, rh)) in enumerate(zip(parts, rects)):
            x, y = rx * 72, ry * 72
            if svg is None:
                out.extend(_svg_prims(plans[i], i))
            else:
                out.append(_embed_svg(svg.decode("utf-8"), f"p{i}-", x, y, rw * 72, rh * 72))
            lab = labels[i]
            if lab:
                x, y, color = spots[i][0] * 72, spots[i][1] * 72, spots[i][2]
                out.append(f'<text x="{x + 3:.2f}" y="{y + size * 0.95:.2f}" font-family="{family}" '
                           f'font-weight="700" font-size="{size:.2f}" fill="{color}">{lab}</text>')
        out.extend(elements.svg(els))
        out.append("</svg>")
        return "\n".join(out).encode("utf-8")

    if fmt == "pdf":
        # true vector PDF; any problem (pypdf missing, an engine without PDF
        # output ...) falls back to the raster page below
        try:
            return _vector_pdf(panels, width, height, rects, title, tsize, style, size, bg, ink, transparent,
                               int(min(max(dpi, 50), 1200)), els)
        except Exception:
            pass
    from matplotlib import font_manager
    from PIL import Image, ImageDraw, ImageFont
    dpi = int(min(max(dpi, 50), 1200))
    W, H = round(width * dpi), round(height * dpi)
    if W * H > 250_000_000:
        raise AnalysisError("This layout is too large at the chosen resolution; lower the dpi.")
    parts = _render_panels(panels, rects, "png", dpi)
    rgba = fmt == "png" and transparent
    page = Image.new("RGBA" if rgba else "RGB", (W, H), (0, 0, 0, 0) if rgba else bg)
    draw = ImageDraw.Draw(page)

    def font(pt):
        try:
            return ImageFont.truetype(font_manager.findfont(font_manager.FontProperties(
                family=["Liberation Sans", "Arial", "DejaVu Sans"], weight="bold")), max(6, round(pt * dpi / 72)))
        except Exception:
            return ImageFont.load_default()
    if title:
        f = font(tsize)
        tw = draw.textlength(title, font=f)
        draw.text(((W - tw) / 2, round(tsize * 0.2 * dpi / 72)), title, font=f, fill=ink)
    lf = font(size)
    for i, (png, (rx, ry, rw, rh)) in enumerate(zip(parts, rects)):
        x, y = round(rx * dpi), round(ry * dpi)
        if png is None:
            _draw_prims(page, draw, plans[i], dpi)
        else:
            im = Image.open(io.BytesIO(png)).convert("RGBA")
            pw, phh = round(rw * dpi), round(rh * dpi)
            if im.size != (pw, phh):
                im = im.resize((pw, phh), Image.LANCZOS)
            page.paste(im, (x, y), im)
        lab = labels[i]
        if lab:
            x, y = round(spots[i][0] * dpi), round(spots[i][1] * dpi)
            draw.text((x + round(3 * dpi / 72), y + round(1 * dpi / 72)), lab, font=lf, fill=spots[i][2])
    if els:
        elements.draw(page, els, dpi)
    buf = io.BytesIO()
    if fmt == "png":
        page.save(buf, "PNG", dpi=(dpi, dpi))
    elif fmt == "jpg":
        page.convert("RGB").save(buf, "JPEG", dpi=(dpi, dpi), quality=95)
    elif fmt == "tiff":
        page.convert("RGB").save(buf, "TIFF", dpi=(dpi, dpi), compression="tiff_lzw")
    else:
        page.convert("RGB").save(buf, "PDF", resolution=float(dpi))
    return buf.getvalue()
