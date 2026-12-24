"""Multi-graph page layouts: several graphs arranged in a grid with panel
labels (A, B, C …), exported as one figure.

    spec = {"panels": [{"graph": {...}, "data": {...}}, ...],
            "cols": 2, "width": 7.0, "panel_height": 2.8, "gap": 0.15,
            "labels": "A" | "a" | "1" | "none", "label_size": 14,
            "background": "#FFFFFF"}

Every panel is re-rendered at the size of its cell, so fonts and line widths
are identical across panels. SVG and PDF output are vector compositions (PDF
needs ``pypdf``; without it the page is a raster image inside a PDF); raster
formats are composed at the requested dpi.
"""
from __future__ import annotations

import io
import re
from concurrent.futures import ThreadPoolExecutor

from .core.errors import AnalysisError
from .graphs.registry import render_graph

MAX_PANELS = 24


def _geometry(spec: dict):
    """Resolve the page grid. Each panel may carry ``cell`` =
    ``{"col", "row", "colspan", "rowspan"}`` (grid units); panels without one
    flow left-to-right, top-to-bottom, one cell each. Returns the panels, the
    page size and one rectangle (x, y, w, h in inches) per panel."""
    panels = spec.get("panels") or []
    if not panels:
        raise AnalysisError("Add at least one graph to the layout.")
    if len(panels) > MAX_PANELS:
        raise AnalysisError(f"A layout can hold at most {MAX_PANELS} graphs.")
    cols = max(1, min(int(spec.get("cols") or 2), 12))
    width = min(max(float(spec.get("width") or 7.0), 2.0), 40.0)
    gap = min(max(float(spec.get("gap") if spec.get("gap") is not None else 0.15), 0.0), 2.0)
    ph = min(max(float(spec.get("panel_height") or 2.8), 0.8), 20.0)
    cells, flow = [], 0
    for p in panels:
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


def _render_panels(panels, rects, fmt, dpi):
    def one(p, rect):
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


def _vector_pdf(panels, width, height, rects, title, tsize, style, size, bg, ink, transparent, dpi) -> bytes:
    """Every panel is rendered as its own PDF and placed on one page, so lines
    and text stay vector; the title and panel labels are real text on top."""
    from pypdf import PdfReader, PdfWriter, Transformation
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
    for i, (pdf, (rx, ry, rw, rh)) in enumerate(zip(parts, rects)):
        src = PdfReader(io.BytesIO(pdf)).pages[0]
        box = src.mediabox
        pw, ph = float(box.width), float(box.height)
        if pw <= 0 or ph <= 0:
            raise ValueError("empty panel page")
        scale = min(rw * 72 / pw, rh * 72 / ph)
        tx = rx * 72 + (rw * 72 - pw * scale) / 2 - float(box.left) * scale
        ty = H - (ry + rh) * 72 + (rh * 72 - ph * scale) / 2 - float(box.bottom) * scale
        page.merge_transformed_page(src, Transformation().scale(scale, scale).translate(tx, ty))
        lab = _label(style, i)
        if lab:
            texts.append((rx * 72 + 3, ry * 72 + size * 0.95, lab, size, ink, "left"))
    if texts:
        page.merge_page(PdfReader(io.BytesIO(_text_overlay_pdf(width, height, texts))).pages[0])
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
            out.append(_embed_svg(svg.decode("utf-8"), f"p{i}-", x, y, rw * 72, rh * 72))
            lab = _label(style, i)
            if lab:
                out.append(f'<text x="{x + 3:.2f}" y="{y + size * 0.95:.2f}" font-family="{family}" '
                           f'font-weight="700" font-size="{size:.2f}" fill="{ink}">{lab}</text>')
        out.append("</svg>")
        return "\n".join(out).encode("utf-8")

    if fmt not in ("png", "pdf", "tiff", "jpg"):
        raise AnalysisError(f"Unsupported image format: {fmt}")
    if fmt == "pdf":
        # true vector PDF; any problem (pypdf missing, an engine without PDF
        # output ...) falls back to the raster page below
        try:
            return _vector_pdf(panels, width, height, rects, title, tsize, style, size, bg, ink, transparent,
                               int(min(max(dpi, 50), 1200)))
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
        im = Image.open(io.BytesIO(png)).convert("RGBA")
        pw, phh = round(rw * dpi), round(rh * dpi)
        if im.size != (pw, phh):
            im = im.resize((pw, phh), Image.LANCZOS)
        x, y = round(rx * dpi), round(ry * dpi)
        page.paste(im, (x, y), im)
        lab = _label(style, i)
        if lab:
            draw.text((x + round(3 * dpi / 72), y + round(1 * dpi / 72)), lab, font=lf, fill=ink)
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
