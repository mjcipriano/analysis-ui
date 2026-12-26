"""Complete figures: image panels (micrographs, blots, gels, schematics),
text panels and blank panels of a figure layout, the import of image files,
and the pre-submission figure checks.

A layout panel has a ``kind`` (default ``"graph"``):

    {"kind": "graph", "graph": {...}, "data": {...}}                (unchanged)
    {"kind": "image", "image": {
        "src": "data:image/png;base64,...",       PNG, JPEG, GIF, WebP, TIFF or SVG
        "px_width": 2048, "px_height": 1536,      reference pixel size (default: the real size of ``src``);
                                                  crop and calibration are expressed in these pixels, so a
                                                  smaller preview copy of the image lays out identically
        "fit": "contain" | "cover", "zoom": 1.0, "offset_x": 0.0, "offset_y": 0.0,     offsets in -1 … 1
        "border": false, "border_color": "#000000", "border_width": 0.75,              pt
        "background": "none" | "#000000",
        "scale_bar": {"show": true, "length": 50, "unit": "µm", "pixels_per_unit": 3.2,
                      "position": "bottom-right", "color": "#FFFFFF", "thickness": 2.0,
                      "label": true, "label_size": 7},
        "caption": {"text": "DAPI", "position": "bottom-left", "color": "#FFFFFF", "size": 8, "bold": true}}}
    {"kind": "text", "text": {"title": "", "body": "", "size": 8, "title_size": 9, "align": "left",
                              "valign": "top", "color": "#111111", "background": "none"}}
    {"kind": "blank"}

Every panel may also carry ``cell`` (see ``layouts._geometry``), ``label``
(true/false: whether it gets a panel letter; default true for graphs and
images, false for text and blank panels) and ``label_color``. The letter of
an image panel is drawn on the picture (its top-left corner), white on a
dark picture unless ``label_color`` says otherwise.

``plan_panel`` turns one such panel and its rectangle into drawing
primitives in page coordinates (inches from the top-left corner; text sizes
and line widths in points), which ``layouts`` draws as SVG, pixels or PDF and
``exports`` turns into PowerPoint objects.
"""
from __future__ import annotations

import base64
import binascii
import io
import math
import re
from dataclasses import dataclass, field
from functools import lru_cache

from .core.errors import AnalysisError

KINDS = ("graph", "image", "text", "blank")
MAX_IMAGE_BYTES = 64 * 1024 * 1024       # one image file / data URL
MAX_IMAGE_SIDE = 4000                    # px on the long side kept at import
PREVIEW_SIDE = 1400                      # px on the long side of the on-screen copy
MAX_SOURCE_PIXELS = 300_000_000          # refuse to decode anything larger
MAX_SVG_BYTES = 8 * 1024 * 1024
POSITIONS = ("top-left", "top-right", "bottom-left", "bottom-right")
FAMILY = "Liberation Sans, Arial, Helvetica, sans-serif"
RASTER_MIME = {"PNG": "image/png", "JPEG": "image/jpeg", "GIF": "image/gif", "WEBP": "image/webp",
               "TIFF": "image/tiff", "BMP": "image/bmp", "MPO": "image/jpeg"}
IMAGE_EXTENSIONS = [".png", ".jpg", ".jpeg", ".tif", ".tiff", ".gif", ".webp", ".bmp", ".svg"]


def panel_kind(p: dict) -> str:
    k = str(p.get("kind") or "graph").lower()
    if k not in KINDS:
        raise AnalysisError(f"Unknown panel kind “{k}”. Use graph, image, text or blank.")
    return k


def has_label(p: dict) -> bool:
    if isinstance(p.get("label"), bool):
        return p["label"]
    return panel_kind(p) in ("graph", "image")


# ------------------------------------------------------------------ numbers
def _num(v, default, lo, hi):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return default
    if not math.isfinite(f):
        return default
    return min(max(f, lo), hi)


_COLOR = re.compile(r"#[0-9A-Fa-f]{6}\Z")


def _color(v, default):
    v = str(v or "").strip()
    if re.fullmatch(r"#[0-9A-Fa-f]{3}", v):
        v = "#" + "".join(c * 2 for c in v[1:])
    return v.upper() if _COLOR.match(v) else default


def _fill(v):
    """A background colour or None for "none"/empty."""
    return _color(v, None)


# ------------------------------------------------------------------- images
@dataclass
class Picture:
    """A decoded panel image. ``w``/``h`` are its real pixels (for SVG: its
    nominal size in CSS px); ``ref_w``/``ref_h`` the reference pixel grid in
    which crop and calibration are expressed."""
    vector: bool
    data: bytes
    mime: str
    w: int
    h: int
    ref_w: float
    ref_h: float
    _pil: object = field(default=None, repr=False)

    def pil(self):
        """An RGB or RGBA PIL image (rasters only)."""
        if self._pil is None:
            self._pil = _to_display(_open_raster(self.data))[0]
        return self._pil

    def data_url(self) -> str:
        return f"data:{self.mime};base64," + base64.b64encode(self.data).decode("ascii")


def _decode_data_url(src) -> tuple[str, bytes]:
    if not isinstance(src, str) or not src.strip():
        raise AnalysisError("the image is missing (no “src”).")
    src = src.strip()
    m = re.match(r"data:([\w.+/-]*)((?:;[\w=.+-]+)*?)(;base64)?,", src, re.I)
    if not m:
        raise AnalysisError("the image must be a data URL (data:image/png;base64,…).")
    if len(src) > MAX_IMAGE_BYTES * 4 // 3 + 200:
        raise AnalysisError(f"the image is larger than {MAX_IMAGE_BYTES // (1024 * 1024)} MB.")
    body = src[m.end():]
    try:
        if m.group(3):
            data = base64.b64decode(body, validate=False)
        else:
            from urllib.parse import unquote_to_bytes
            data = unquote_to_bytes(body)
    except (binascii.Error, ValueError):
        raise AnalysisError("the image data is not valid base64.") from None
    if not data:
        raise AnalysisError("the image is empty.")
    return (m.group(1) or "").lower(), data


def _looks_like_svg(data: bytes) -> bool:
    head = data[:4096].lstrip(b"\xef\xbb\xbf \t\r\n").lower()
    return head.startswith(b"<svg") or (head.startswith((b"<?xml", b"<!--", b"<!doctype")) and b"<svg" in head)


_UNIT = {"": 1.0, "px": 1.0, "pt": 96 / 72, "pc": 16.0, "mm": 96 / 25.4, "cm": 96 / 2.54, "in": 96.0}


def _svg_size(data: bytes) -> tuple[float, float]:
    """Nominal size of an SVG document in CSS px (96 per inch)."""
    try:
        text = data.decode("utf-8", errors="replace")
    except Exception:       # pragma: no cover
        raise AnalysisError("the SVG file could not be read.") from None
    m = re.search(r"<svg\b[^>]*>", text, re.S)
    if not m:
        raise AnalysisError("the SVG file has no <svg> element.")
    tag = m.group(0)

    def length(name):
        a = re.search(rf'\b{name}\s*=\s*["\']\s*([\d.eE+-]+)\s*([a-z%]*)\s*["\']', tag)
        if not a or a.group(2) not in _UNIT:
            return None
        try:
            return float(a.group(1)) * _UNIT[a.group(2)]
        except ValueError:
            return None
    w, h = length("width"), length("height")
    vb = re.search(r'\bviewBox\s*=\s*["\']([^"\']+)["\']', tag)
    box = None
    if vb:
        try:
            parts = [float(v) for v in re.split(r"[\s,]+", vb.group(1).strip())]
            if len(parts) == 4 and parts[2] > 0 and parts[3] > 0:
                box = parts
        except ValueError:
            box = None
    if w and h:
        pass
    elif box and w:
        h = w * box[3] / box[2]
    elif box and h:
        w = h * box[2] / box[3]
    elif box:
        w, h = box[2], box[3]
    else:
        w, h = 300.0, 150.0            # the CSS default size of a replaced element
    if not (w > 0 and h > 0 and math.isfinite(w) and math.isfinite(h)):
        raise AnalysisError("the SVG file has no usable size.")
    return float(w), float(h)


def _open_raster(data: bytes, load: bool = True):
    from PIL import Image, UnidentifiedImageError
    try:
        im = Image.open(io.BytesIO(data))
        if im.width * im.height > MAX_SOURCE_PIXELS:
            raise AnalysisError(f"the image is too large ({im.width} × {im.height} px).")
        if load:
            im.load()
    except AnalysisError:
        raise
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError, SyntaxError, EOFError,
            MemoryError) as exc:
        if isinstance(exc, Image.DecompressionBombError):
            raise AnalysisError("the image is too large to open.") from None
        raise AnalysisError("the file is not an image this app can read (PNG, JPEG, TIFF, GIF, WebP, BMP or "
                            "SVG).") from None
    return im


def _to_display(im):
    """Convert any PIL mode to 8-bit RGB / RGBA. Returns (image, notes)."""
    import numpy as np
    from PIL import Image
    notes = []
    mode = im.mode
    if mode in ("I;16", "I;16B", "I;16L", "I", "F"):
        arr = np.asarray(im).astype("float64")
        finite = arr[np.isfinite(arr)]
        lo, hi = (float(finite.min()), float(finite.max())) if finite.size else (0.0, 1.0)
        if hi <= lo:
            hi = lo + 1.0
        arr = np.clip((np.nan_to_num(arr, nan=lo) - lo) / (hi - lo) * 255.0 + 0.5, 0, 255).astype("uint8")
        im = Image.fromarray(arr, "L").convert("RGB")
        notes.append(f"The {'32-bit' if mode in ('I', 'F') else '16-bit'} image was converted to 8-bit for display "
                     f"by stretching its intensity range ({lo:g} – {hi:g}) linearly to 0 – 255.")
    elif mode == "CMYK":
        im = im.convert("RGB")
        notes.append("The CMYK image was converted to RGB.")
    elif mode in ("RGBA", "LA", "PA") or (mode == "P" and "transparency" in im.info):
        im = im.convert("RGBA")
        if im.getextrema()[3][0] == 255:
            im = im.convert("RGB")
    elif mode != "RGB":
        im = im.convert("RGB")
    return im, notes


def load_picture(spec: dict) -> Picture:
    """Decode the ``image`` object of an image panel (raises AnalysisError
    with a user-facing reason; the caller adds the panel number)."""
    if not isinstance(spec, dict):
        raise AnalysisError("the image is missing.")
    mime, data = _decode_data_url(spec.get("src"))
    if mime == "application/pdf" or data[:5] == b"%PDF-":
        raise AnalysisError("PDF files cannot be used as image panels; export the page as PNG, TIFF or SVG first.")
    if mime == "image/svg+xml" or _looks_like_svg(data):
        if len(data) > MAX_SVG_BYTES:
            raise AnalysisError(f"the SVG file is larger than {MAX_SVG_BYTES // (1024 * 1024)} MB.")
        w, h = _svg_size(data)
        pic = Picture(True, data, "image/svg+xml", max(1, round(w)), max(1, round(h)), w, h)
    else:
        im = _open_raster(data, load=False)
        fmt = (im.format or "").upper()
        if fmt not in ("PNG", "JPEG"):               # browsers and PowerPoint cannot show TIFF: re-encode
            im = _open_raster(data)
            shown, _ = _to_display(im)
            buf = io.BytesIO()
            shown.save(buf, "PNG")
            pic = Picture(False, buf.getvalue(), "image/png", shown.width, shown.height, shown.width, shown.height,
                          shown)
        else:
            pic = Picture(False, data, RASTER_MIME[fmt], im.width, im.height, im.width, im.height)
    rw, rh = spec.get("px_width"), spec.get("px_height")
    if rw and rh:
        rw, rh = _num(rw, pic.ref_w, 1, 1e7), _num(rh, pic.ref_h, 1, 1e7)
        if abs(rw / rh - pic.w / pic.h) <= 0.02 * (pic.w / pic.h):       # same picture at another resolution
            pic.ref_w, pic.ref_h = rw, rh
    return pic


def import_image(filename: str, content: bytes) -> dict:
    """Normalise an uploaded image file for storing in a project: PNG or JPEG
    (or the SVG itself), at most ``MAX_IMAGE_SIDE`` px on the long side, plus
    a small preview copy. Returns what the web app keeps in the panel."""
    from PIL import Image
    name = str(filename or "image")
    if not content:
        raise AnalysisError("The file is empty.")
    if len(content) > MAX_IMAGE_BYTES:
        raise AnalysisError(f"“{name}” is larger than {MAX_IMAGE_BYTES // (1024 * 1024)} MB.")
    if content[:5] == b"%PDF-" or name.lower().endswith(".pdf"):
        raise AnalysisError("PDF files cannot be used as image panels yet; export the page as PNG, TIFF or SVG "
                            "and add that file.")
    notes: list[str] = []
    if name.lower().endswith((".svg", ".svgz")) or _looks_like_svg(content):
        if content[:2] == b"\x1f\x8b":
            import gzip
            try:
                content = gzip.decompress(content)
            except OSError:
                raise AnalysisError(f"“{name}” could not be read.") from None
        if len(content) > MAX_SVG_BYTES:
            raise AnalysisError(f"“{name}” is larger than {MAX_SVG_BYTES // (1024 * 1024)} MB.")
        try:
            w, h = _svg_size(content)
        except AnalysisError as exc:
            raise AnalysisError(f"“{name}”: {exc}") from None
        return {"name": name, "format": "svg", "vector": True,
                "src": "data:image/svg+xml;base64," + base64.b64encode(content).decode("ascii"), "preview": None,
                "width": round(w), "height": round(h), "original_width": round(w), "original_height": round(h),
                "downscaled": False, "bytes": len(content), "calibration": None,
                "notes": ["Vector image: it stays sharp at any size (it is drawn as pixels only in PNG/TIFF "
                          "and PowerPoint exports)."]}
    try:
        im = _open_raster(content)
    except AnalysisError as exc:
        raise AnalysisError(f"“{name}”: {exc}") from None
    fmt = (im.format or "").upper()
    if getattr(im, "n_frames", 1) > 1:
        notes.append(f"The file holds {im.n_frames} frames or pages; the first one is used.")
        im.seek(0)
    calibration = _calibration(im)
    ow, oh = im.size
    shown, more = _to_display(im)
    notes += more
    keep_bytes = fmt in ("PNG", "JPEG") and not more and getattr(im, "n_frames", 1) == 1
    downscaled = max(ow, oh) > MAX_IMAGE_SIDE
    if downscaled:
        k = MAX_IMAGE_SIDE / max(ow, oh)
        shown = shown.resize((max(1, round(ow * k)), max(1, round(oh * k))), Image.LANCZOS)
        keep_bytes = False
        notes.append(f"The image was {ow} × {oh} px and has been reduced to {shown.width} × {shown.height} px "
                     f"(the largest size kept in a project is {MAX_IMAGE_SIDE} px on the long side). "
                     "A scale-bar calibration is still entered in pixels of the original file.")
    if keep_bytes:
        data, mime = content, RASTER_MIME[fmt]
    else:
        buf = io.BytesIO()
        if fmt in ("JPEG", "MPO") and shown.mode == "RGB":
            shown.save(buf, "JPEG", quality=95, subsampling=0)
            mime = "image/jpeg"
        else:
            shown.save(buf, "PNG")
            mime = "image/png"
        data = buf.getvalue()
        if fmt not in ("PNG", "JPEG", "MPO") and not downscaled:
            notes.append(f"The {fmt or 'image'} file was converted to PNG (lossless).")
    preview = None
    if max(shown.size) > PREVIEW_SIDE or len(data) > 700_000:
        k = min(1.0, PREVIEW_SIDE / max(shown.size))
        small = shown.resize((max(1, round(shown.width * k)), max(1, round(shown.height * k))), Image.LANCZOS) if k < 1 else shown
        buf = io.BytesIO()
        if small.mode == "RGBA":
            small.save(buf, "PNG")
            pm = "image/png"
        else:
            small.save(buf, "JPEG", quality=85)
            pm = "image/jpeg"
        if len(buf.getvalue()) < len(data):
            preview = f"data:{pm};base64," + base64.b64encode(buf.getvalue()).decode("ascii")
    return {"name": name, "format": (fmt or "image").lower(), "vector": False,
            "src": f"data:{mime};base64," + base64.b64encode(data).decode("ascii"), "preview": preview,
            "width": shown.width, "height": shown.height, "original_width": ow, "original_height": oh,
            "downscaled": downscaled, "bytes": len(data), "calibration": calibration, "notes": notes}


def _calibration(im) -> dict | None:
    """Pixel size stored by ImageJ / Fiji in a TIFF (pixels per unit), if any."""
    try:
        if (im.format or "").upper() != "TIFF":
            return None
        tags = im.tag_v2
        desc = str(tags.get(270) or "")
        m = re.search(r"\bunit=(\S+)", desc)
        xres = tags.get(282)
        if not m or not xres or "ImageJ" not in desc:
            return None
        ppu = float(xres)
        unit = m.group(1)
        if unit in ("micron", "microns", "um", "\\u00B5m", "µm"):
            unit = "µm"
        if not (ppu > 0 and math.isfinite(ppu)) or unit in ("pixel", "pixels"):
            return None
        return {"pixels_per_unit": round(ppu, 6), "unit": unit}
    except Exception:
        return None


# ------------------------------------------------------------------- fonts
@lru_cache(maxsize=8)
def font_path(bold: bool) -> str | None:
    try:
        from matplotlib import font_manager
        return font_manager.findfont(font_manager.FontProperties(
            family=["Liberation Sans", "Arial", "Helvetica", "DejaVu Sans"], weight="bold" if bold else "normal"))
    except Exception:       # pragma: no cover
        return None


@lru_cache(maxsize=8)
def _measure_font(bold: bool):
    from PIL import ImageFont
    path = font_path(bold)
    try:
        return ImageFont.truetype(path, 200) if path else None
    except Exception:       # pragma: no cover
        return None


def text_width(text: str, size: float, bold: bool = False) -> float:
    """Width of one line in points."""
    f = _measure_font(bold)
    if f is None:       # pragma: no cover
        return len(text) * size * 0.55
    return f.getlength(text) * size / 200.0


def wrap(text: str, size: float, width: float, bold: bool = False) -> list[str]:
    """Greedy word wrap to ``width`` points; "\\n" starts a new paragraph."""
    out: list[str] = []
    for para in str(text).replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        words = para.split()
        if not words:
            out.append("")
            continue
        line = words[0]
        for w in words[1:]:
            if text_width(line + " " + w, size, bold) <= width:
                line += " " + w
            else:
                out.append(line)
                line = w
        out.append(line)
    return out


# -------------------------------------------------------------- primitives
@dataclass
class Rect:
    role: str
    x: float
    y: float
    w: float
    h: float
    fill: str | None = None
    stroke: str | None = None
    stroke_width: float = 0.0          # pt


@dataclass
class Text:
    role: str
    x: float                            # inches; the anchor point
    y: float                            # inches; the baseline
    text: str
    size: float                         # pt
    color: str = "#111111"
    anchor: str = "left"                # left | center | right
    bold: bool = False


@dataclass
class Image:
    role: str
    picture: Picture
    x: float                            # the frame on the page, inches
    y: float
    w: float
    h: float
    sx: float                           # the visible part of the picture, reference pixels
    sy: float
    sw: float
    sh: float

    def crop_fractions(self) -> tuple[float, float, float, float]:
        """left, top, right, bottom parts of the picture that are hidden (0 … 1)."""
        p = self.picture
        return (max(0.0, self.sx / p.ref_w), max(0.0, self.sy / p.ref_h),
                max(0.0, 1 - (self.sx + self.sw) / p.ref_w), max(0.0, 1 - (self.sy + self.sh) / p.ref_h))

    def effective_dpi(self) -> float:
        """Real pixels per inch of the picture at its size on the page."""
        return self.sw * self.picture.w / self.picture.ref_w / self.w


@dataclass
class Plan:
    kind: str
    rect: tuple[float, float, float, float]
    prims: list = field(default_factory=list)
    text: dict | None = None            # text panels: the resolved content, for editable exports
    notes: list[str] = field(default_factory=list)


def image_frame(o: dict, rect, ref_w: float, ref_h: float):
    """Where the picture goes: the frame on the page (inches), the scale
    (inches per reference pixel) and the visible source box (reference px)."""
    rx, ry, rw, rh = rect
    cover = str(o.get("fit") or "contain") == "cover"
    zoom = _num(o.get("zoom"), 1.0, 1.0, 20.0)
    offx, offy = _num(o.get("offset_x"), 0.0, -1.0, 1.0), _num(o.get("offset_y"), 0.0, -1.0, 1.0)
    s0 = max(rw / ref_w, rh / ref_h) if cover else min(rw / ref_w, rh / ref_h)
    if cover:
        fx, fy, fw, fh = rx, ry, rw, rh
    else:
        fw, fh = ref_w * s0, ref_h * s0
        fx, fy = rx + (rw - fw) / 2, ry + (rh - fh) / 2
    s = s0 * zoom
    sw, sh = min(ref_w, fw / s), min(ref_h, fh / s)
    sx, sy = (ref_w - sw) * (0.5 + offx / 2), (ref_h - sh) * (0.5 + offy / 2)
    return (fx, fy, fw, fh), s, (sx, sy, sw, sh)


def _corner(pos, default="bottom-right"):
    pos = str(pos or default).lower()
    return pos if pos in POSITIONS else default


def scale_bar_text(length: float, unit: str) -> str:
    return f"{length:g} {unit}".strip()


def plan_image(o: dict, rect) -> Plan:
    pic = load_picture(o)
    plan = Plan("image", rect)
    (fx, fy, fw, fh), s, (sx, sy, sw, sh) = image_frame(o, rect, pic.ref_w, pic.ref_h)
    bg = _fill(o.get("background"))
    if bg:
        plan.prims.append(Rect("background", *rect, fill=bg))
    plan.prims.append(Image("image", pic, fx, fy, fw, fh, sx, sy, sw, sh))
    if o.get("border"):
        plan.prims.append(Rect("border", fx, fy, fw, fh, stroke=_color(o.get("border_color"), "#000000"),
                               stroke_width=_num(o.get("border_width"), 0.75, 0.1, 10.0)))
    margin = max(4.0, 0.04 * min(fw, fh) * 72) / 72
    bar = o.get("scale_bar") if isinstance(o.get("scale_bar"), dict) else None
    if bar and bar.get("show", True) is not False:
        length = _num(bar.get("length"), 0.0, 0.0, 1e12)
        ppu = _num(bar.get("pixels_per_unit"), 0.0, 0.0, 1e12)
        unit = str(bar.get("unit") if bar.get("unit") is not None else "µm").strip()[:20]
        if length <= 0 or ppu <= 0:
            raise AnalysisError("the scale bar needs a length and a calibration (pixels per unit), both above 0.")
        bw = length * ppu * s
        if bw > fw - 2 * margin + 1e-9:
            raise AnalysisError(f"the scale bar ({scale_bar_text(length, unit)} = {length * ppu:,.0f} px) is wider "
                                "than the visible part of the image; shorten it or check the calibration.")
        color = _color(bar.get("color"), "#FFFFFF")
        thick = _num(bar.get("thickness"), 2.0, 0.25, 20.0) / 72
        pos = _corner(bar.get("position"))
        bx = fx + margin if pos.endswith("left") else fx + fw - margin - bw
        by = fy + margin if pos.startswith("top") else fy + fh - margin - thick
        plan.prims.append(Rect("scale bar", bx, by, bw, thick, fill=color))
        if bar.get("label", True) is not False:
            size = _num(bar.get("label_size"), 7.0, 3.0, 40.0)
            ty = by + thick + (size * 0.95 + 1.5) / 72 if pos.startswith("top") else by - (size * 0.3 + 1.0) / 72
            text = scale_bar_text(length, unit)
            tw = text_width(text, size, True) / 72
            cx = min(max(bx + bw / 2, fx + margin / 2 + tw / 2), fx + fw - margin / 2 - tw / 2) if tw < fw else bx + bw / 2
            plan.prims.append(Text("scale bar label", cx, ty, text, size, color, "center", True))
    cap = o.get("caption") if isinstance(o.get("caption"), dict) else None
    text = str((cap or {}).get("text") or "").strip()
    if cap and text:
        size = _num(cap.get("size"), 8.0, 3.0, 60.0)
        pos = _corner(cap.get("position"), "bottom-left")
        x = fx + margin if pos.endswith("left") else fx + fw - margin
        y = fy + margin + size * 0.78 / 72 if pos.startswith("top") else fy + fh - margin - size * 0.22 / 72
        plan.prims.append(Text("caption", x, y, text[:200], size, _color(cap.get("color"), "#FFFFFF"),
                               "left" if pos.endswith("left") else "right", cap.get("bold", True) is not False))
    return plan


def plan_text(o: dict, rect) -> Plan:
    o = o if isinstance(o, dict) else {}
    rx, ry, rw, rh = rect
    size = _num(o.get("size"), 8.0, 3.0, 60.0)
    tsize = _num(o.get("title_size"), round(size + 1, 2), 3.0, 72.0)
    align = str(o.get("align") or "left").lower()
    align = align if align in ("left", "center", "right") else "left"
    color = _color(o.get("color"), "#111111")
    title, body = str(o.get("title") or "").strip()[:500], str(o.get("body") or "").strip()[:8000]
    pad = _num(o.get("padding"), 4.0, 0.0, 40.0) / 72
    plan = Plan("text", rect, text={"title": title, "body": body, "size": size, "title_size": tsize, "align": align,
                                    "color": color, "padding": pad,
                                    "valign": "middle" if str(o.get("valign") or "top") == "middle" else "top"})
    bg = _fill(o.get("background"))
    if bg:
        plan.prims.append(Rect("background", *rect, fill=bg))
    width = max(rw - 2 * pad, 0.1) * 72
    lines: list[tuple[str, float, bool]] = []         # text, size, bold
    if title:
        lines += [(t, tsize, True) for t in wrap(title, tsize, width, True)]
    if body:
        lines += [(t, size, False) for t in wrap(body, size, width, False)]
    lead = 1.25
    total = sum(sz * lead for _, sz, _ in lines) / 72
    if title and body:
        total += size * 0.35 / 72
    y = ry + pad
    if plan.text["valign"] == "middle":
        y = max(ry + pad, ry + (rh - total) / 2)
    x = {"left": rx + pad, "center": rx + rw / 2, "right": rx + rw - pad}[align]
    was_title = False
    for text, sz, bold in lines:
        if was_title and not bold:
            y += size * 0.35 / 72
        was_title = bold
        if text:
            plan.prims.append(Text("title" if bold else "body", x, y + sz * 0.95 / 72, text, sz, color, align, bold))
        y += sz * lead / 72
    if total > rh - pad + 1e-6:
        plan.notes.append("The text is taller than its panel and runs past the bottom edge.")
    plan.text["height"] = total
    return plan


def plan_panel(p: dict, rect) -> Plan | None:
    """Drawing plan of a non-graph panel (None for graphs)."""
    kind = panel_kind(p)
    if kind == "graph":
        return None
    if kind == "blank":
        return Plan("blank", rect)
    if kind == "text":
        return plan_text(p.get("text"), rect)
    return plan_image(p.get("image") if isinstance(p.get("image"), dict) else {}, rect)


def plan_panels(panels, rects) -> list[Plan | None]:
    out = []
    for i, (p, r) in enumerate(zip(panels, rects)):
        try:
            out.append(plan_panel(p, r))
        except AnalysisError as exc:
            raise AnalysisError(f"Panel {i + 1}: {exc}") from None
    return out


def label_spot(p: dict, plan: Plan | None, rect, size: float, ink: str) -> tuple[float, float, str]:
    """Where the panel letter goes (top-left corner in inches) and its colour.
    On an image panel the letter sits on the picture itself, white on a dark
    picture; ``label_color`` on the panel overrides the colour."""
    x, y = rect[0], rect[1]
    color = _color(p.get("label_color"), None)
    im = next((q for q in plan.prims if isinstance(q, Image)), None) if plan is not None else None
    if im is None:
        return x, y, color or ink
    x, y = im.x, im.y
    if color is None and not im.picture.vector:
        try:
            pic = im.picture
            src = pic.pil()
            k = (im.sw / im.w) * (pic.w / pic.ref_w)                      # real pixels per inch on the page
            ox, oy = im.sx * pic.w / pic.ref_w, im.sy * pic.h / pic.ref_h
            box = (int(ox + 3 / 72 * k), int(oy + 1 / 72 * k),
                   math.ceil(ox + (3 + size * 0.8) / 72 * k), math.ceil(oy + (1 + size) / 72 * k))
            box = (max(0, box[0]), max(0, box[1]), min(src.width, max(box[2], box[0] + 1)), min(src.height, max(box[3], box[1] + 1)))
            patch = src.crop(box)
            if patch.mode == "RGBA":
                from PIL import Image as _PIL
                under = _PIL.new("RGBA", patch.size, _fill(p.get("image", {}).get("background")) or "#FFFFFF")
                patch = _PIL.alpha_composite(under, patch)
            from PIL import ImageStat
            if ImageStat.Stat(patch.convert("L")).mean[0] < 128:
                color = "#FFFFFF"
        except Exception:
            color = None
    return x, y, color or ink


# ------------------------------------------------------------ figure checks
_SIZE = re.compile(r"font-size:\s*([\d.]+)\s*(px|pt)?|font:\s*[^;\"'<>]*?([\d.]+)\s*(px|pt)\b")
_FAMILY = re.compile(r"font-family:\s*(?:&quot;|['\"])?([^;'\"<>,&]+)|font:[^;<>]*?[\d.]+(?:px|pt)\s+(?:&quot;|['\"])?([^;'\"<>,&]+)")


def svg_text_sizes(svg: str, scale: float = 1.0) -> tuple[list[float], list[str]]:
    """Font sizes (pt at ``scale``) and first-choice font families of the text
    in an SVG whose text is real text (not outlines)."""
    sizes = []
    for m in _SIZE.finditer(svg):
        v = m.group(1) or m.group(3)
        try:
            sizes.append(round(float(v) * scale, 2))
        except (TypeError, ValueError):
            continue
    fams = []
    for m in _FAMILY.finditer(svg):
        fam = (m.group(1) or m.group(2) or "").strip()
        if fam and fam not in fams:
            fams.append(fam)
    return [s for s in sizes if s > 0], fams


def _svg_scale(svg: str, rect) -> float:
    m = re.search(r"<svg\b[^>]*>", svg)
    vb = re.search(r"viewBox=[\"']([^\"']+)[\"']", m.group(0)) if m else None
    try:
        _, _, vw, vh = (float(v) for v in re.split(r"[\s,]+", vb.group(1).strip()))
        return min(rect[2] * 72 / vw, rect[3] * 72 / vh)
    except Exception:
        return 1.0


ELEMENTS = [("axis_title", "axis titles"), ("tick", "tick labels"), ("legend", "legends"), ("title", "graph titles")]


def check_layout(spec: dict, min_pt: float = 5.0, min_dpi: float = 300.0, max_height_mm: float | None = 247.0) -> dict:
    """Pre-submission checks of a figure at its final size. See the user guide
    ("Figures") for what each finding covers."""
    from . import layouts
    from .graphs.registry import build_payload, render_graph
    panels, width, height, rects, title, tsize = layouts._geometry(spec)
    labels = layouts.panel_labels(panels, spec.get("labels") or "A")
    label_size = min(max(float(spec.get("label_size") or 14), 4.0), 60.0)
    findings: list[dict] = []
    rows: list[dict] = []

    def name(i):
        return f"{labels[i]}" if labels[i] else f"#{i + 1}"

    def add(level, code, text, where=None):
        findings.append({"level": level, "code": code, "text": text, "panels": where or []})

    declared: list[tuple[int, dict]] = []
    for i, (p, rect) in enumerate(zip(panels, rects)):
        kind = panel_kind(p)
        row = {"panel": i + 1, "label": labels[i], "kind": kind, "width_mm": round(rect[2] * 25.4, 1),
               "height_mm": round(rect[3] * 25.4, 1)}
        rows.append(row)
        if kind == "graph":
            g = dict(p.get("graph") or {})
            g["options"] = dict(g.get("options") or {}, width=round(rect[2], 4), height=round(rect[3], 4))
            row["engine"] = g.get("engine") or "matplotlib"
            try:
                payload, _ = build_payload(g, p.get("data"))
                fonts = payload["options"].get("_fonts") or {}
                row["font"] = fonts.get("family")
                row["declared"] = {k: fonts.get(k) for k, _ in ELEMENTS}
                declared.append((i, fonts))
            except Exception as exc:
                row["error"] = str(exc)
                add("warn", "panel_error", f"Panel {name(i)} could not be drawn: {exc}", [i + 1])
                continue
            try:
                svg = render_graph(g, p.get("data"), fmt="svg", editable_text=True)[0].decode("utf-8", "replace")
                sizes, fams = svg_text_sizes(svg, _svg_scale(svg, rect))
                if sizes:
                    row.update(min_pt=min(sizes), max_pt=max(sizes), fonts=fams, text_checked="rendered")
            except Exception:
                sizes = []
            if "min_pt" not in row:
                used = [v for k, v in fonts.items() if k in ("axis_title", "tick") and isinstance(v, (int, float))]
                if used:
                    row.update(min_pt=min(used), max_pt=max(used), fonts=[fonts.get("family")], text_checked="declared")
        elif kind == "image":
            try:
                plan = plan_image(p.get("image") if isinstance(p.get("image"), dict) else {}, rect)
            except AnalysisError as exc:
                row["error"] = str(exc)
                add("warn", "panel_error", f"Panel {name(i)}: {exc}", [i + 1])
                continue
            im = next(q for q in plan.prims if isinstance(q, Image))
            texts = [q for q in plan.prims if isinstance(q, Text)]
            if texts:
                row.update(min_pt=min(t.size for t in texts), max_pt=max(t.size for t in texts), text_checked="declared")
            row["vector"] = im.picture.vector
            row["pixels"] = [im.picture.w, im.picture.h]
            row["has_scale_bar"] = any(isinstance(q, Rect) and q.role == "scale bar" for q in plan.prims)
            if not im.picture.vector:
                row["dpi"] = round(im.effective_dpi())
        elif kind == "text":
            plan = plan_text(p.get("text"), rect)
            texts = [q for q in plan.prims if isinstance(q, Text)]
            if texts:
                row.update(min_pt=min(t.size for t in texts), max_pt=max(t.size for t in texts), text_checked="declared")
            if plan.notes:
                add("warn", "text_overflow", f"Text panel #{i + 1}: {plan.notes[0]}", [i + 1])

    # --- text size
    sized = [r for r in rows if "min_pt" in r]
    smallest = min((r["min_pt"] for r in sized), default=None)
    if any(labels):
        smallest = label_size if smallest is None else min(smallest, label_size)
    if smallest is None:
        add("info", "text_size", "No text was found to check.")
    else:
        small = [r for r in sized if r["min_pt"] < min_pt - 1e-9]
        if small or smallest < min_pt - 1e-9:
            where = ", ".join(f"{name(r['panel'] - 1)} ({r['min_pt']:g} pt)" for r in small) or f"panel labels ({label_size:g} pt)"
            add("warn", "text_size", f"The smallest text is {smallest:g} pt, below {min_pt:g} pt: {where}. Journals "
                "typically ask for at least 5–7 pt at final size.", [r["panel"] for r in small])
        else:
            add("ok", "text_size", f"The smallest text is {smallest:g} pt (at least {min_pt:g} pt). Journals typically "
                "ask for at least 5–7 pt at final size.")
    unchecked = [r for r in rows if r["kind"] == "graph" and r.get("text_checked") != "rendered" and "error" not in r]
    if unchecked:
        add("info", "text_unchecked", "Text sizes of " + ", ".join(name(r["panel"] - 1) for r in unchecked)
            + " come from the graph's font settings because the drawn text could not be measured "
            "(for example the interactive engine).", [r["panel"] for r in unchecked])

    # --- consistent styling across graph panels
    if len(declared) > 1:
        diffs = []
        fams = {}
        for i, f in declared:
            fams.setdefault(str(f.get("family")), []).append(name(i))
        if len(fams) > 1:
            diffs.append("font: " + "; ".join(f"{k} in {', '.join(v)}" for k, v in fams.items()))
        for key, what in ELEMENTS:
            vals = {}
            for i, f in declared:
                v = f.get(key)
                if isinstance(v, (int, float)):
                    vals.setdefault(round(float(v), 2), []).append(name(i))
            if len(vals) > 1:
                diffs.append(f"{what}: " + "; ".join(f"{k:g} pt in {', '.join(v)}" for k, v in sorted(vals.items())))
        if diffs:
            add("warn", "consistency", "Graph panels are styled differently — " + " · ".join(diffs)
                + ". Use “Style panels” to make them match.", [i + 1 for i, _ in declared])
        else:
            add("ok", "consistency", "All graph panels use the same font and the same sizes for axis titles, tick "
                "labels, legends and graph titles.")
    elif len(declared) == 1:
        add("info", "consistency", "Only one graph panel, so there is nothing to compare for consistent styling.")

    # --- image resolution
    rasters = [r for r in rows if r["kind"] == "image" and "dpi" in r]
    low = [r for r in rasters if r["dpi"] < min_dpi]
    if low:
        add("warn", "resolution", "Image resolution at print size is below "
            f"{min_dpi:g} dpi: " + ", ".join(f"{name(r['panel'] - 1)} ({r['dpi']} dpi)" for r in low)
            + ". Use a larger original, crop less, or make the panel smaller.", [r["panel"] for r in low])
    elif rasters:
        add("ok", "resolution", "All image panels have at least "
            f"{min_dpi:g} dpi at print size (lowest: {min(r['dpi'] for r in rasters)} dpi).")
    if any(r["kind"] == "image" and r.get("vector") for r in rows):
        add("info", "resolution_vector", "Vector (SVG) image panels have no pixel resolution and were not checked.")

    # --- page size
    hmm, wmm = height * 25.4, width * 25.4
    if max_height_mm and hmm > max_height_mm + 0.05:
        add("warn", "height", f"The figure is {hmm:.0f} mm tall, more than the {max_height_mm:g} mm that fit on a "
            "typical journal page. Reduce the panel height or split the figure.")
    return {"width_in": round(width, 3), "height_in": round(height, 3), "width_mm": round(wmm, 1),
            "height_mm": round(hmm, 1), "smallest_text_pt": smallest, "label_size_pt": label_size if any(labels) else None,
            "panels": rows, "findings": findings,
            "limits": {"min_pt": min_pt, "min_dpi": min_dpi, "max_height_mm": max_height_mm}}
