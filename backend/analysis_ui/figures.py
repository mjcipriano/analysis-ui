"""Complete figures: image panels (micrographs, blots, gels, schematics),
text panels and blank panels of a figure layout, the import of image files,
and the pre-submission figure checks.

A layout panel has a ``kind`` (default ``"graph"``):

    {"kind": "graph", "graph": {...}, "data": {...}}                (unchanged)
    {"kind": "image", "image": {
        "src": "data:image/png;base64,...",       PNG, JPEG, GIF, WebP, TIFF, SVG or PDF (one page; "page": 1)
        "px_width": 2048, "px_height": 1536,      reference pixel size (default: the real size of ``src``);
                                                  crop and calibration are expressed in these pixels, so a
                                                  smaller preview copy of the image lays out identically
        "fit": "contain" | "cover", "zoom": 1.0, "offset_x": 0.0, "offset_y": 0.0,     offsets in -1 … 1
        "border": false, "border_color": "#000000", "border_width": 0.75,              pt
        "background": "none" | "#000000",
        "scale_bar": {"show": true, "length": 50, "unit": "µm", "pixels_per_unit": 3.2,
                      "position": "bottom-right", "color": "#FFFFFF", "thickness": 2.0,
                      "label": true, "label_size": 7},
        "caption": {"text": "DAPI", "position": "bottom-left", "color": "#FFFFFF", "size": 8, "bold": true},
        "annotations": [                          drawn on the picture, clipped to its frame
            {"kind": "arrow" | "line", "x": 0.2, "y": 0.3, "x2": 0.4, "y2": 0.5, "color": "#FFFFFF", "width": 1.5},
            {"kind": "arrowhead", "x": 0.2, "y": 0.3, "x2": 0.4, "y2": 0.5, "color": "#FFFFFF", "size": 8},
            {"kind": "rect" | "ellipse", "x": 0.1, "y": 0.1, "x2": 0.3, "y2": 0.4, "color": "#FFE600", "width": 1},
            {"kind": "text", "x": 0.5, "y": 0.2, "text": "nucleus", "size": 8, "color": "#FFFFFF", "bold": true,
             "align": "left" | "center" | "right"}],
        "markers": {"side": "left" | "right", "labels": [{"text": "250", "y": 0.08}, ...], "unit": "kDa",
                    "size": 7, "color": "#111111", "tick": true},
        "lanes": {"labels": ["Ctrl", "KO", ...], "left": 0.05, "right": 0.95, "rotation": 0 | 45 | 90,
                  "size": 7, "color": "#111111"},
        "adjust": {...},                          display range, brightness, contrast, gamma, invert,
                                                  grayscale, pseudo-colour; see ``adjust``
        "channels": [{...}, ...]}}                a colour composite instead of ``src``; see ``adjust``
    {"kind": "text", "text": {"title": "", "body": "", "size": 8, "title_size": 9, "align": "left",
                              "valign": "top", "color": "#111111", "background": "none"}}
    {"kind": "blank"}

Every panel may also carry ``cell`` (see ``layouts._geometry``), ``label``
(true/false: whether it gets a panel letter; default true for graphs and
images, false for text and blank panels) and ``label_color``. The letter of
an image panel is drawn on the picture (its top-left corner), white on a
dark picture unless ``label_color`` says otherwise.

Coordinates of annotations, marker labels and lane bounds are fractions of
the WHOLE image (0, 0 = its top-left corner, 1, 1 = its bottom-right corner),
not of the visible part: they stay on the same feature of the picture when the
panel is resized, cropped or zoomed, and whatever falls outside the visible
part is cut off (annotations) or left out (marker and lane labels). Line
widths and text sizes are points on the page. An arrow points from (x, y) to
its tip (x2, y2); an arrowhead is only the tip at (x2, y2), aimed away from
(x, y). Marker labels (a column beside the picture) and lane labels (a row
above it) are drawn outside the picture, inside the panel's cell: the picture
is inset to make room.

``plan_panel`` turns one such panel and its rectangle into drawing
primitives in page coordinates (inches from the top-left corner; text sizes
and line widths in points), which ``layouts`` draws as SVG, pixels or PDF and
``exports`` turns into PowerPoint objects.
"""
from __future__ import annotations

import base64
import binascii
import hashlib
import io
import math
import re
import threading
from dataclasses import dataclass, field
from functools import lru_cache

from . import adjust as _adjust
from .core.errors import AnalysisError
from .fonts import text_width as font_width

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
IMAGE_EXTENSIONS = [".png", ".jpg", ".jpeg", ".tif", ".tiff", ".gif", ".webp", ".bmp", ".svg", ".pdf"]
MAX_ANNOTATIONS = 200                    # per image panel
MAX_MARKERS = 40
MAX_LANES = 60
ANNOTATION_KINDS = ("arrow", "arrowhead", "line", "rect", "ellipse", "text")
PDF_RASTER_DPI = 600                     # PDF pages drawn as pixels (SVG output) use this resolution
MAX_PDF_SIDE = 6000                      # px on the long side of a rasterised PDF page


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
    pdf: bool = False                   # a PDF page (``vector`` is True as well)

    def pil(self):
        """An RGB or RGBA PIL image (rasters only)."""
        if self._pil is None:
            self._pil = _to_display(_open_raster(self.data))[0]
        return self._pil

    def data_url(self, scale: float | None = None) -> str:
        """The picture for an ``<image>`` element. A PDF page cannot be shown
        by SVG viewers, so it is drawn as pixels: ``scale`` is its size on the
        page in inches per reference pixel."""
        if self.pdf:
            k = (scale or 1 / 96) * PDF_RASTER_DPI
            buf = io.BytesIO()
            pdf_raster(self, k).save(buf, "PNG")
            return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")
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


def _deep_colour(data: bytes, im):
    """A colour TIFF with 16 bits per channel as ``(8-bit image, largest value)``, else None.

    Pillow reads such a file by keeping only the upper byte of every value, which turns a 12-bit camera image
    almost black. Here both bytes are read and the range 0 … largest value is mapped linearly to 0 … 255, the same
    for the three channels, so their balance is kept."""
    import numpy as np
    from PIL import Image
    if (im.format or "").upper() != "TIFF" or im.mode not in ("RGB", "RGBA", "RGBX"):
        return None
    bits = getattr(im, "tag_v2", {}).get(258)
    if not bits or set(bits) != {16}:
        return None
    try:
        frame = im.tell()
        hi_im, lo_im = Image.open(io.BytesIO(data)), Image.open(io.BytesIO(data))
        hi_im.seek(frame)
        lo_im.seek(frame)
        swap = {"16L": "16B", "16N": "16B", "16B": "16L"}
        tiles = []
        for t in lo_im.tile:
            args = list(t.args) if isinstance(t.args, tuple) else [t.args]
            mode, _, order = str(args[0]).partition(";")
            args[0] = f"{mode};{swap[order]}"
            tiles.append(t._replace(args=tuple(args)))
        lo_im.tile = tiles
        arr = (np.asarray(hi_im.convert("RGB")).astype(np.uint32) << 8) + np.asarray(lo_im.convert("RGB"))
    except (KeyError, ValueError, OSError, AttributeError, SyntaxError):
        return None
    top = int(arr.max()) or 1
    return Image.fromarray((arr * (255.0 / top) + 0.5).astype(np.uint8), "RGB"), top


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


def _processed(data: bytes, settings: dict) -> Picture:
    """A raster with its display settings applied, as a PNG picture."""
    png, w, h = _adjust.cached_png([data], settings, lambda: _adjust.apply(_open_raster(data), settings))
    return Picture(False, png, "image/png", w, h, w, h)


def _composite(channels) -> Picture:
    channels = _adjust.check_channels(channels)
    datas = []
    for i, ch in enumerate(channels):
        try:
            mime, data = _decode_data_url(ch.get("src"))
        except AnalysisError as exc:
            raise AnalysisError(f"channel {i + 1}: {exc}") from None
        if mime in ("image/svg+xml", "application/pdf") or _looks_like_svg(data) or _looks_like_pdf(data):
            raise AnalysisError(f"channel {i + 1}: only pixel images can be merged into a composite.")
        datas.append(data)
    settings = [_adjust.channel_settings(ch) for ch in channels]
    png, w, h = _adjust.cached_png(
        datas, {"composite": settings},
        lambda: _adjust.compose([_open_raster(d) if settings[i]["visible"] else None for i, d in enumerate(datas)],
                                channels))
    return Picture(False, png, "image/png", w, h, w, h)


def load_picture(spec: dict) -> Picture:
    """Decode the ``image`` object of an image panel (raises AnalysisError
    with a user-facing reason; the caller adds the panel number). Display
    settings (``adjust``) and colour composites (``channels``) are applied here,
    so the preview and every export show the same pixels."""
    if not isinstance(spec, dict):
        raise AnalysisError("the image is missing.")
    if spec.get("channels"):
        return _referenced(_composite(spec["channels"]), spec)
    mime, data = _decode_data_url(spec.get("src"))
    if mime == "application/pdf" or _looks_like_pdf(data):
        one, w, h, _n = pdf_page(data, spec.get("page"))
        w, h = w * 96 / 72, h * 96 / 72
        pic = Picture(True, one, "application/pdf", max(1, round(w)), max(1, round(h)), w, h, pdf=True)
    elif mime == "image/svg+xml" or _looks_like_svg(data):
        if len(data) > MAX_SVG_BYTES:
            raise AnalysisError(f"the SVG file is larger than {MAX_SVG_BYTES // (1024 * 1024)} MB.")
        w, h = _svg_size(data)
        pic = Picture(True, data, "image/svg+xml", max(1, round(w)), max(1, round(h)), w, h)
    else:
        im = _open_raster(data, load=False)
        fmt = (im.format or "").upper()
        settings = _adjust.normalise(spec.get("adjust"))
        if im.mode in _adjust.HIGH_MODES or not _adjust.is_identity(settings):
            pic = _processed(data, settings)
        elif fmt not in ("PNG", "JPEG"):             # browsers and PowerPoint cannot show TIFF: re-encode
            im = _open_raster(data)
            deep = _deep_colour(data, im)
            shown = deep[0] if deep else _to_display(im)[0]
            buf = io.BytesIO()
            shown.save(buf, "PNG")
            pic = Picture(False, buf.getvalue(), "image/png", shown.width, shown.height, shown.width, shown.height,
                          shown)
        else:
            pic = Picture(False, data, RASTER_MIME[fmt], im.width, im.height, im.width, im.height)
    return _referenced(pic, spec)


def _referenced(pic: Picture, spec: dict) -> Picture:
    rw, rh = spec.get("px_width"), spec.get("px_height")
    if rw and rh:
        rw, rh = _num(rw, pic.ref_w, 1, 1e7), _num(rh, pic.ref_h, 1, 1e7)
        if abs(rw / rh - pic.w / pic.h) <= 0.02 * (pic.w / pic.h):       # same picture at another resolution
            pic.ref_w, pic.ref_h = rw, rh
    return pic


def _data_url_of(im, fmt: str, **save) -> str:
    buf = io.BytesIO()
    im.save(buf, fmt, **save)
    return f"data:image/{fmt.lower()};base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def _import_high_depth(name: str, fmt: str, im, notes: list[str]) -> dict:
    """A 16- or 32-bit grey picture: kept with 16 bits per pixel (lossless);
    the display range is a setting, not a change of the data."""
    import numpy as np
    from PIL import Image
    arr = np.asarray(im)
    a = arr.astype("float64")
    finite = a[np.isfinite(a)]
    lo, hi = (float(finite.min()), float(finite.max())) if finite.size else (0.0, 1.0)
    bits = 32 if arr.dtype.kind == "f" or arr.dtype.itemsize > 2 else 16
    if arr.dtype.kind in "ui" and lo >= 0 and hi <= 65535:       # integers that fit: stored unchanged
        value_range = [0.0, 65535.0]
        data = arr.astype(np.uint16)
        bits = 16
    else:                                                        # floating point, signed or wider: mapped onto 16 bits
        value_range = [lo, hi if hi > lo else lo + 1.0]
        data = np.floor((np.nan_to_num(a, nan=lo, posinf=hi, neginf=lo) - value_range[0])
                        / (value_range[1] - value_range[0]) * 65535.0 + 0.5).astype(np.uint16)
        notes.append(f"The {bits}-bit values ({lo:g} – {hi:g}) are stored on a 16-bit scale of the same range.")
    span = value_range[1] - value_range[0]
    black = min(max((lo - value_range[0]) / span, 0.0), 1.0)
    white = min(max((hi - value_range[0]) / span, 0.0), 1.0)
    if white <= black:
        black, white = 0.0, 1.0
    oh, ow = data.shape

    def resized(k: float):
        small = Image.fromarray(data.astype("float32")).resize((max(1, round(ow * k)), max(1, round(oh * k))), Image.LANCZOS)
        return Image.fromarray(np.clip(np.asarray(small) + 0.5, 0, 65535).astype(np.uint16))

    downscaled = max(ow, oh) > MAX_IMAGE_SIDE
    full = resized(MAX_IMAGE_SIDE / max(ow, oh)) if downscaled else Image.fromarray(data)
    if downscaled:
        notes.append(f"The image was {ow} × {oh} px and has been reduced to {full.width} × {full.height} px (the "
                     f"largest size kept in a project is {MAX_IMAGE_SIDE} px on the long side). A scale-bar "
                     "calibration is still entered in pixels of the original file.")
    preview = None
    if max(full.size) > PREVIEW_SIDE:
        preview = _data_url_of(resized(PREVIEW_SIDE / max(ow, oh)), "PNG")
    notes.append(f"The {bits}-bit image is kept with its full depth. It is shown with the display range set linearly "
                 f"to its own minimum and maximum ({lo:g} – {hi:g}); change it under “Brightness and colour”. To "
                 "compare images, give them the same range.")
    src = _data_url_of(full, "PNG")
    return {"name": name, "format": (fmt or "image").lower(), "vector": False, "src": src, "preview": preview,
            "width": full.width, "height": full.height, "original_width": ow, "original_height": oh,
            "downscaled": downscaled, "bytes": len(src) * 3 // 4, "bit_depth": bits, "value_range": value_range,
            "levels": {"black": black, "white": white}, "notes": notes}


def displayed_image(spec: dict, max_side: int = PREVIEW_SIDE, stats: bool = False) -> dict:
    """The picture of an ``image`` object as it will be drawn (adjustments and composite applied), for the screen:
    ``{"src", "width", "height"}`` (``width``/``height`` are those of the full picture). With ``stats`` the intensity
    distribution of the unadjusted file (or of each channel) is added."""
    from PIL import Image
    pic = load_picture(spec)
    if pic.pdf:
        out = {"src": pic.data_url(), "width": pic.w, "height": pic.h}
    elif pic.vector:
        out = {"src": "data:image/svg+xml;base64," + base64.b64encode(pic.data).decode("ascii"), "width": pic.w,
               "height": pic.h}
    else:
        data, mime = pic.data, pic.mime
        if max(pic.w, pic.h) > max_side:
            k = max_side / max(pic.w, pic.h)
            im = pic.pil().resize((max(1, round(pic.w * k)), max(1, round(pic.h * k))), Image.LANCZOS)
            buf = io.BytesIO()
            im.save(buf, "PNG", compress_level=3)
            data, mime = buf.getvalue(), "image/png"
        out = {"src": f"data:{mime};base64," + base64.b64encode(data).decode("ascii"), "width": pic.w, "height": pic.h}
    if stats:
        def one(src):
            mime, data = _decode_data_url(src)
            if mime in ("image/svg+xml", "application/pdf") or _looks_like_svg(data) or _looks_like_pdf(data):
                return None
            return _adjust.stats(_open_raster(data))
        if spec.get("channels"):
            out["channels"] = [one(c.get("src")) for c in spec["channels"]]
        else:
            out["stats"] = one(spec.get("src"))
    return out


def import_image(filename: str, content: bytes, page: int | None = None) -> dict:
    """Normalise an uploaded image file for storing in a project: PNG or JPEG
    (or the SVG itself), at most ``MAX_IMAGE_SIDE`` px on the long side, plus
    a small preview copy. Returns what the web app keeps in the panel."""
    from PIL import Image
    name = str(filename or "image")
    if not content:
        raise AnalysisError("The file is empty.")
    if len(content) > MAX_IMAGE_BYTES:
        raise AnalysisError(f"“{name}” is larger than {MAX_IMAGE_BYTES // (1024 * 1024)} MB.")
    if _looks_like_pdf(content) or name.lower().endswith(".pdf"):
        return _import_pdf(name, content, page)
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
    frames, frame = getattr(im, "n_frames", 1), 1
    if frames > 1:
        frame = int(_num(page, 1, 1, frames))
        im.seek(frame - 1)
        notes.append(f"The file holds {frames} frames or pages; number {frame} is used.")
    calibration = _calibration(im)
    ow, oh = im.size
    if im.mode in _adjust.HIGH_MODES:
        first_notes = list(notes)
        out = _import_high_depth(name, fmt, im, first_notes)
        out["calibration"] = calibration
        return _with_frames(out, frame, frames)
    deep = _deep_colour(content, im)
    if deep:
        shown, top = deep
        more = [f"The 16-bit colour image was converted to 8-bit by mapping 0 – {top} linearly to 0 – 255 (the "
                "same for the three channels). Keep your original file."]
    else:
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
            "downscaled": downscaled, "bytes": len(data), "calibration": calibration, "notes": notes,
            **({"import_range": [0, deep[1]]} if deep else {}), **_with_frames({}, frame, frames)}


def _with_frames(out: dict, frame: int, frames: int) -> dict:
    if frames > 1:
        out.update(page=frame, pages=frames)
    return out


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


# --------------------------------------------------------------------- PDF
_PDFIUM_LOCK = threading.Lock()          # pdfium is not thread-safe
_PDF_HELP = "save it as a PNG, TIFF or SVG file and add that instead."


def _looks_like_pdf(data: bytes) -> bool:
    return b"%PDF-" in data[:1024]


def _pdf_modules():
    try:
        import pypdf
        import pypdfium2
    except ImportError:
        raise AnalysisError("PDF image panels need the pypdf and pypdfium2 packages "
                            "(pip install 'analysis-ui[office]'); or " + _PDF_HELP) from None
    return pypdf, pypdfium2


def pdf_page(data: bytes, page=None) -> tuple[bytes, float, float, int]:
    """One page of a PDF as a clean single-page PDF (rotation applied, the
    crop box made the page), its size in points and the number of pages of
    the file. ``page`` counts from 1."""
    try:
        number = int(page) if page not in (None, "") else 1
    except (TypeError, ValueError):
        raise AnalysisError("the PDF page must be a whole number.") from None
    return _pdf_page(hashlib.sha1(data).digest(), number, _Bytes(data))


class _Bytes:
    """Keeps large byte strings out of the lru_cache key (the digest is the key)."""
    def __init__(self, data: bytes):
        self.data = data

    def __hash__(self):
        return 0

    def __eq__(self, other):
        return True


@lru_cache(maxsize=6)
def _pdf_page(_digest: bytes, number: int, holder: _Bytes) -> tuple[bytes, float, float, int]:
    pypdf, _ = _pdf_modules()
    from pypdf.generic import RectangleObject
    data = holder.data
    if len(data) > MAX_IMAGE_BYTES:
        raise AnalysisError(f"the PDF is larger than {MAX_IMAGE_BYTES // (1024 * 1024)} MB.")
    broken = AnalysisError("the file could not be read as a PDF (it may be damaged or incomplete); " + _PDF_HELP)
    try:
        reader = pypdf.PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            try:
                ok = reader.decrypt("")
            except Exception:
                ok = 0
            if not ok:
                raise AnalysisError("the PDF is password-protected. Save a copy without the password (for example "
                                    "print it to a new PDF) and add that, or " + _PDF_HELP)
        n = len(reader.pages)
        if n < 1:
            raise broken
        if not 1 <= number <= n:
            raise AnalysisError(f"the PDF has {n} page{'s' if n != 1 else ''}; there is no page {number}.")
        src = reader.pages[number - 1]
        writer = pypdf.PdfWriter()
        pg = writer.add_page(src)
        if pg.rotation % 360:
            pg.transfer_rotation_to_content()
        box = pg.cropbox
        left, bottom, right, top = (float(v) for v in (box.left, box.bottom, box.right, box.top))
        w, h = right - left, top - bottom
        if not (w > 1 and h > 1 and math.isfinite(w) and math.isfinite(h)):
            raise broken
        for name in ("/CropBox", "/TrimBox", "/BleedBox", "/ArtBox"):
            if name in pg:
                del pg[name]
        pg.mediabox = RectangleObject([left, bottom, right, top])
        out = io.BytesIO()
        writer.write(out)
        return out.getvalue(), w, h, n
    except AnalysisError:
        raise
    except Exception:
        raise broken from None


def pdf_raster(pic: "Picture", k: float):
    """A PDF picture as an RGBA PIL image with a transparent page: ``k``
    pixels per reference pixel (limited to ``MAX_PDF_SIDE`` px on the long side)."""
    _, pdfium = _pdf_modules()
    k = max(min(k, MAX_PDF_SIDE / max(pic.ref_w, pic.ref_h)), 4 / min(pic.ref_w, pic.ref_h))
    try:
        with _PDFIUM_LOCK:
            doc = pdfium.PdfDocument(pic.data)
            try:
                page = doc[0]
                pw, _ph = page.get_size()
                im = page.render(scale=k * pic.ref_w / pw, fill_color=(255, 255, 255, 0)).to_pil()
                im = im.convert("RGBA")
                im.load()
            finally:
                doc.close()
    except AnalysisError:
        raise
    except Exception as exc:
        raise AnalysisError(f"the PDF page could not be drawn ({type(exc).__name__}); " + _PDF_HELP) from None
    return im


def _import_pdf(name: str, content: bytes, page=None) -> dict:
    try:
        one, w, h, n = pdf_page(content, page)
        number = int(page) if page not in (None, "") else 1
        wpx, hpx = w * 96 / 72, h * 96 / 72
        pic = Picture(True, one, "application/pdf", max(1, round(wpx)), max(1, round(hpx)), wpx, hpx, pdf=True)
        small = pdf_raster(pic, PREVIEW_SIDE / max(wpx, hpx))
    except AnalysisError as exc:
        raise AnalysisError(f"“{name}”: {exc}") from None
    buf = io.BytesIO()
    small.save(buf, "PNG")
    notes = ["PDF page: it stays vector artwork in PDF exports and is drawn as pixels "
             f"({PDF_RASTER_DPI} dpi at the panel size, at most {MAX_PDF_SIDE} px) in SVG, PNG/TIFF and PowerPoint "
             "exports."]
    if n > 1:
        notes.append(f"The file has {n} pages; page {number} is used.")
    return {"name": name, "format": "pdf", "vector": True, "pdf": True, "page": number, "pages": n,
            "src": "data:application/pdf;base64," + base64.b64encode(one).decode("ascii"),
            "preview": "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii"),
            "width": round(wpx), "height": round(hpx), "original_width": round(wpx), "original_height": round(hpx),
            "downscaled": False, "bytes": len(one), "calibration": None, "notes": notes}


# ------------------------------------------------------------------- fonts
@lru_cache(maxsize=8)
def font_path(bold: bool) -> str | None:
    try:
        from matplotlib import font_manager
        return font_manager.findfont(font_manager.FontProperties(
            family=["Liberation Sans", "Arial", "Helvetica", "DejaVu Sans"], weight="bold" if bold else "normal"))
    except Exception:       # pragma: no cover
        return None


def text_width(text: str, size: float, bold: bool = False) -> float:
    """Width of one line in points."""
    path = font_path(bold)
    if path:
        try:
            return font_width(path, text, size)
        except Exception:       # pragma: no cover
            pass
    return len(text) * size * 0.55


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
    clip: tuple | None = None          # (x, y, w, h) inches: nothing is drawn outside it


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
    rotate: float = 0.0                 # degrees counter-clockwise about the anchor point
    clip: tuple | None = None


@dataclass
class Line:
    """A straight line from (x1, y1) to (x2, y2), inches. With ``head`` (pt)
    it ends in a filled triangular arrowhead of that length whose tip is
    (x2, y2); without ``shaft`` only the arrowhead is drawn."""
    role: str
    x1: float
    y1: float
    x2: float
    y2: float
    color: str = "#111111"
    width: float = 1.0                  # pt
    head: float = 0.0                   # pt
    shaft: bool = True
    clip: tuple | None = None

    def parts(self):
        """((x1, y1, x2, y2) of the shaft or None, the three corners of the head or None)."""
        if self.head <= 0:
            return (self.x1, self.y1, self.x2, self.y2), None
        dx, dy = self.x2 - self.x1, self.y2 - self.y1
        d = math.hypot(dx, dy)
        ux, uy = (dx / d, dy / d) if d > 1e-9 else (math.sqrt(0.5), math.sqrt(0.5))
        length = self.head / 72
        half = length * HEAD_ASPECT / 2
        bx, by = self.x2 - ux * length, self.y2 - uy * length
        tri = [(self.x2, self.y2), (bx - uy * half, by + ux * half), (bx + uy * half, by - ux * half)]
        if not self.shaft or d <= length * 0.9:
            return None, tri
        return (self.x1, self.y1, self.x2 - ux * length * 0.9, self.y2 - uy * length * 0.9), tri


HEAD_ASPECT = 0.8                       # width of an arrowhead / its length


@dataclass
class Ellipse:
    role: str
    x: float                            # the bounding box, inches
    y: float
    w: float
    h: float
    stroke: str = "#111111"
    stroke_width: float = 1.0           # pt
    clip: tuple | None = None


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
    markers, lanes = _markers(o.get("markers")), _lanes(o.get("lanes"))
    left, right, top = label_insets(markers, lanes)
    for _ in range(4):                              # wide or slanted lane labels may need room at the sides
        inner = (rect[0] + left, rect[1] + top, rect[2] - left - right, rect[3] - top)
        if inner[2] < 0.2 or inner[3] < 0.2:
            raise AnalysisError("the marker and lane labels leave no room for the image; make the panel larger or "
                                "the labels smaller.")
        (fx, fy, fw, fh), s, (sx, sy, sw, sh) = image_frame(o, inner, pic.ref_w, pic.ref_h)
        lo, hi = _lane_reach(lanes, pic, fx, fw, s, sx)
        more_left, more_right = max(0.0, rect[0] - lo), max(0.0, hi - rect[0] - rect[2])
        if more_left < 1e-4 and more_right < 1e-4:
            break
        left, right = left + more_left, right + more_right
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
    frame = (fx, fy, fw, fh)

    def px(u):
        return fx + (u * pic.ref_w - sx) * s

    def py(v):
        return fy + (v * pic.ref_h - sy) * s
    plan.prims += _annotation_prims(o.get("annotations"), px, py, frame)
    plan.prims += _label_prims(markers, lanes, px, py, frame)
    return plan


def _frac(v, default=0.5):
    return _num(v, default, -1.0, 2.0)


def _annotation_prims(items, px, py, frame) -> list:
    """Arrows, lines, regions and text on the picture, clipped to its frame."""
    if not isinstance(items, list):
        return []
    if len(items) > MAX_ANNOTATIONS:
        raise AnalysisError(f"an image panel can hold at most {MAX_ANNOTATIONS} annotations.")
    fx, fy, fw, fh = frame
    out = []
    for a in items:
        if not isinstance(a, dict):
            continue
        kind = str(a.get("kind") or "").lower()
        if kind not in ANNOTATION_KINDS:
            raise AnalysisError(f"unknown annotation kind “{kind}”. Use " + ", ".join(ANNOTATION_KINDS) + ".")
        color = _color(a.get("color"), "#FFFFFF")
        x, y = px(_frac(a.get("x"))), py(_frac(a.get("y")))
        if kind == "text":
            text = str(a.get("text") or "").strip()[:200]
            if not text:
                continue
            size = _num(a.get("size"), 8.0, 3.0, 72.0)
            align = str(a.get("align") or "center").lower()
            align = align if align in ("left", "center", "right") else "center"
            bold = a.get("bold", True) is not False
            tw = text_width(text, size, bold) / 72
            x0 = x - {"left": 0.0, "center": tw / 2, "right": tw}[align]
            box = (x0, y - size * 0.6 / 72, x0 + tw, y + size * 0.6 / 72)
            prim = Text("annotation text", x, y + size * 0.35 / 72, text, size, color, align, bold, clip=frame)
        else:
            x2, y2 = px(_frac(a.get("x2"))), py(_frac(a.get("y2")))
            width = _num(a.get("width"), 1.0, 0.1, 20.0)
            pad = width / 144
            if kind in ("rect", "ellipse"):
                x, x2 = min(x, x2), max(x, x2)
                y, y2 = min(y, y2), max(y, y2)
                if x2 - x < 1e-6 or y2 - y < 1e-6:
                    continue
                if kind == "rect":
                    prim = Rect("annotation rect", x, y, x2 - x, y2 - y, stroke=color, stroke_width=width, clip=frame)
                else:
                    prim = Ellipse("annotation ellipse", x, y, x2 - x, y2 - y, color, width, clip=frame)
                box = (x - pad, y - pad, x2 + pad, y2 + pad)
            else:
                head = 0.0
                if kind == "arrow":
                    head = _num(a.get("size"), 3.5 * width + 2.5, 1.0, 100.0)
                elif kind == "arrowhead":
                    head = _num(a.get("size"), 8.0, 1.0, 100.0)
                elif math.hypot(x2 - x, y2 - y) < 1e-6:
                    continue
                prim = Line(f"annotation {kind}", x, y, x2, y2, color, width, head, kind != "arrowhead", clip=frame)
                shaft, tri = prim.parts()
                pts = list(tri or []) + ([shaft[:2], shaft[2:]] if shaft else [])
                box = (min(p[0] for p in pts) - pad, min(p[1] for p in pts) - pad,
                       max(p[0] for p in pts) + pad, max(p[1] for p in pts) + pad)
        if box[2] < fx or box[0] > fx + fw or box[3] < fy or box[1] > fy + fh:
            continue                                   # entirely in the cropped-away part
        out.append(prim)
    return out


TICK = 4.0          # pt: length of a marker tick
LABEL_GAP = 2.0     # pt: between a label and the picture (or its tick)
LANE_RISE = 3.0     # pt: lane labels sit this far above the picture


def _markers(m) -> dict | None:
    if not isinstance(m, dict) or not isinstance(m.get("labels"), list):
        return None
    raw = m["labels"]
    if len(raw) > MAX_MARKERS:
        raise AnalysisError(f"at most {MAX_MARKERS} marker labels fit on one image panel.")
    items = []
    for i, it in enumerate(raw):
        if isinstance(it, dict):
            text, v = it.get("text"), it.get("y")
        else:
            text, v = it, None
        text = str(text if text is not None else "").strip()[:40]
        if isinstance(it, (int, float)) and not isinstance(it, bool):
            text = f"{it:g}"
        if not text:
            continue
        items.append((text, _frac(v, (i + 1) / (len(raw) + 1))))
    if not items:
        return None
    side = "right" if str(m.get("side") or "left").lower() == "right" else "left"
    return {"side": side, "items": items, "unit": str(m.get("unit") or "").strip()[:20],
            "size": _num(m.get("size"), 7.0, 3.0, 40.0), "color": _color(m.get("color"), "#111111"),
            "tick": m.get("tick", True) is not False}


def _lanes(m) -> dict | None:
    if not isinstance(m, dict) or not isinstance(m.get("labels"), list):
        return None
    labels = [str(t if t is not None else "").strip()[:60] for t in m["labels"]]
    if len(labels) > MAX_LANES:
        raise AnalysisError(f"at most {MAX_LANES} lane labels fit on one image panel.")
    if not any(labels):
        return None
    left, right = _num(m.get("left"), 0.0, 0.0, 1.0), _num(m.get("right"), 1.0, 0.0, 1.0)
    if right < left:
        left, right = right, left
    try:
        rot = int(round(float(m.get("rotation") or 0)))
    except (TypeError, ValueError):
        rot = 0
    rot = min((0, 45, 90), key=lambda r: abs(r - rot))
    return {"labels": labels, "left": left, "right": right, "rotation": rot,
            "size": _num(m.get("size"), 7.0, 3.0, 40.0), "color": _color(m.get("color"), "#111111")}


def lane_centres(n: int, left: float, right: float) -> list[float]:
    """Image-fraction x of the middle of each of ``n`` equal lanes between the two bounds."""
    return [left + (i + 0.5) * (right - left) / n for i in range(n)]


def label_insets(markers: dict | None, lanes: dict | None) -> tuple[float, float, float]:
    """Room (inches) the marker column and the lane row take from the cell: left, right, top."""
    left = right = top = 0.0
    if markers:
        size = markers["size"]
        widest = max(text_width(t, size) for t in [t for t, _ in markers["items"]] + [markers["unit"]])
        col = (widest + LABEL_GAP + (TICK if markers["tick"] else 0.0) + 1.0) / 72
        if markers["side"] == "left":
            left = col
        else:
            right = col
        top = (size * 1.3 + LANE_RISE) / 72 if markers["unit"] else size * 0.45 / 72
    if lanes:
        size = lanes["size"]
        widest = max(text_width(t, size) for t in lanes["labels"])
        rot = lanes["rotation"]
        tall = size * 1.2 if rot == 0 else widest + 1 if rot == 90 else (widest + size * 0.9) * math.sqrt(0.5) + 1
        top = max(top, (tall + LANE_RISE) / 72)
    return left, right, top


def _lane_reach(lanes, pic, fx, fw, s, sx) -> tuple[float, float]:
    """Leftmost and rightmost point (inches) the lane labels reach."""
    lo, hi = fx, fx + fw
    if not lanes or lanes["rotation"] == 90:
        return lo, hi
    for text, u in zip(lanes["labels"], lane_centres(len(lanes["labels"]), lanes["left"], lanes["right"])):
        x = fx + (u * pic.ref_w - sx) * s
        if text and fx - 1e-9 <= x <= fx + fw + 1e-9:
            tw = text_width(text, lanes["size"]) / 72
            if lanes["rotation"] == 0:
                lo, hi = min(lo, x - tw / 2), max(hi, x + tw / 2)
            else:
                hi = max(hi, x + tw * math.sqrt(0.5) + 1 / 72)
    return lo, hi


def _label_prims(markers, lanes, px, py, frame) -> list:
    """Molecular-weight markers beside the picture and lane labels above it."""
    fx, fy, fw, fh = frame
    out = []
    eps = 0.5 / 72
    if markers:
        size, color, left = markers["size"], markers["color"], markers["side"] == "left"
        tick = TICK / 72 if markers["tick"] else 0.0
        edge = fx if left else fx + fw
        sign = -1 if left else 1
        tx = edge + sign * (tick + LABEL_GAP / 72)
        anchor = "right" if left else "left"
        if markers["unit"]:
            out.append(Text("marker unit", tx, fy - LANE_RISE / 72, markers["unit"], size, color, anchor))
        for text, v in markers["items"]:
            y = py(v)
            if not fy - eps <= y <= fy + fh + eps:
                continue                               # in the cropped-away part
            if tick:
                out.append(Line("marker tick", edge + sign * tick, y, edge, y, color, 0.75))
            out.append(Text("marker label", tx, y + size * 0.35 / 72, text, size, color, anchor))
    if lanes:
        size, color, rot = lanes["size"], lanes["color"], lanes["rotation"]
        base = fy - LANE_RISE / 72
        for text, u in zip(lanes["labels"], lane_centres(len(lanes["labels"]), lanes["left"], lanes["right"])):
            x = px(u)
            if not text or not fx - eps <= x <= fx + fw + eps:
                continue
            if rot == 0:
                out.append(Text("lane label", x, base, text, size, color, "center"))
            elif rot == 90:
                out.append(Text("lane label", x + size * 0.35 / 72, base, text, size, color, "left", rotate=90.0))
            else:
                out.append(Text("lane label", x + size * 0.1 / 72, base, text, size, color, "left", rotate=45.0))
    return out


# --- cutting shapes at a rectangle, for outputs that cannot clip (PowerPoint)
def clip_segment(a, b, box):
    """The part of the segment a–b inside ``box`` = (x0, y0, x1, y1), or None (Liang–Barsky)."""
    (ax, ay), (bx, by) = a, b
    dx, dy = bx - ax, by - ay
    t0, t1 = 0.0, 1.0
    for p, q in ((-dx, ax - box[0]), (dx, box[2] - ax), (-dy, ay - box[1]), (dy, box[3] - ay)):
        if abs(p) < 1e-12:
            if q < 0:
                return None
            continue
        t = q / p
        if p < 0:
            t0 = max(t0, t)
        else:
            t1 = min(t1, t)
        if t0 > t1:
            return None
    return (ax + t0 * dx, ay + t0 * dy), (ax + t1 * dx, ay + t1 * dy)


def clip_outline(points, box) -> list[list[tuple[float, float]]]:
    """The visible stretches of a closed outline: a list of open polylines."""
    runs: list[list[tuple[float, float]]] = []
    n = len(points)
    for i in range(n):
        seg = clip_segment(points[i], points[(i + 1) % n], box)
        if not seg or math.hypot(seg[1][0] - seg[0][0], seg[1][1] - seg[0][1]) < 1e-9:
            continue
        if runs and math.hypot(runs[-1][-1][0] - seg[0][0], runs[-1][-1][1] - seg[0][1]) < 1e-7:
            runs[-1].append(seg[1])
        else:
            runs.append([seg[0], seg[1]])
    if len(runs) > 1 and math.hypot(runs[-1][-1][0] - runs[0][0][0], runs[-1][-1][1] - runs[0][0][1]) < 1e-7:
        runs[0] = runs.pop()[:-1] + runs[0]
    return runs


def clip_polygon(points, box) -> list[tuple[float, float]]:
    """A convex or simple polygon cut at ``box`` (Sutherland–Hodgman); [] when nothing is left."""
    out = list(points)
    for axis, bound, keep_less in ((0, box[0], False), (0, box[2], True), (1, box[1], False), (1, box[3], True)):
        src, out = out, []
        for i, cur in enumerate(src):
            prev = src[i - 1]
            cin = cur[axis] <= bound if keep_less else cur[axis] >= bound
            pin = prev[axis] <= bound if keep_less else prev[axis] >= bound
            if cin != pin:
                t = (bound - prev[axis]) / (cur[axis] - prev[axis])
                out.append((prev[0] + t * (cur[0] - prev[0]), prev[1] + t * (cur[1] - prev[1])))
            if cin:
                out.append(cur)
        if not out:
            return []
    return out


def ellipse_points(q: "Ellipse", n: int = 180) -> list[tuple[float, float]]:
    cx, cy = q.x + q.w / 2, q.y + q.h / 2
    return [(cx + q.w / 2 * math.cos(2 * math.pi * i / n), cy + q.h / 2 * math.sin(2 * math.pi * i / n)) for i in range(n)]


def replace_image(image: dict, imported: dict) -> tuple[dict, list[str]]:
    """Swap the file of an image panel (``image``: its ``image`` object;
    ``imported``: what ``import_image`` returned for the new file) and keep
    everything else: fit, crop, border, scale bar, caption, annotations and
    labels. Returns the new ``image`` object and notes for the user.

    Annotations and labels are fractions of the image, so they keep their
    relative positions; when the new picture has another shape the notes say
    so. A scale-bar calibration is in pixels of the original file: it is kept
    when the pixel size is unchanged, replaced when the new file carries its
    own calibration, and otherwise kept with a warning."""
    drop = ("src", "px_width", "px_height", "page", "channels", "bit_depth", "value_range", "import_range")
    out = {k: v for k, v in (image or {}).items() if k not in drop}
    out["src"] = imported["src"]
    for key in ("bit_depth", "value_range", "import_range"):
        if imported.get(key):
            out[key] = imported[key]
    old_bits, new_bits = (image or {}).get("bit_depth") or 8, imported.get("bit_depth") or 8
    if imported.get("levels") or old_bits != new_bits:
        # the display range is in the units of the file: with 16-bit data (or a change of depth) start again from
        # the new file's own range
        adjust = {k: v for k, v in (out.get("adjust") or {}).items() if k not in ("black", "white")}
        adjust.update(imported.get("levels") or {})
        out.pop("adjust", None)
        if adjust:
            out["adjust"] = adjust
    nw, nh = imported.get("original_width") or imported["width"], imported.get("original_height") or imported["height"]
    out["px_width"], out["px_height"] = nw, nh
    notes = []
    ow, oh = (image or {}).get("px_width"), (image or {}).get("px_height")
    if not (ow and oh):
        try:
            old = load_picture(image)
            ow, oh = old.ref_w, old.ref_h
        except AnalysisError:
            ow = oh = None
    same_shape = bool(ow and oh) and abs(nw / nh - ow / oh) <= 0.01 * (ow / oh)
    same_pixels = bool(ow and oh) and round(ow) == round(nw) and round(oh) == round(nh)
    marked = bool(out.get("annotations")) or bool(out.get("markers")) or bool(out.get("lanes"))
    if ow and oh and not same_shape and marked:
        notes.append(f"The new image has a different shape ({nw:g} × {nh:g} px instead of {ow:g} × {oh:g} px): "
                     "annotations and labels kept their relative positions — check them.")
    bar = out.get("scale_bar") if isinstance(out.get("scale_bar"), dict) else None
    cal = imported.get("calibration")
    if bar is not None:
        if cal and cal.get("pixels_per_unit"):
            bar = dict(bar, pixels_per_unit=cal["pixels_per_unit"], unit=cal.get("unit") or bar.get("unit"))
            out["scale_bar"] = bar
            notes.append(f"The scale-bar calibration was read from the new file ({cal['pixels_per_unit']:g} px per "
                         f"{cal.get('unit') or 'unit'}).")
        elif not same_pixels and bar.get("pixels_per_unit"):
            notes.append("The new image has a different pixel size: check the scale-bar calibration.")
    return out, notes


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

    # --- free elements (text, icons, shapes, images above the panels)
    from . import elements as _el
    els, el_rows = [], []
    try:
        els = _el.resolve(spec, width)
    except AnalysisError as exc:
        add("warn", "element_error", f"The free elements could not be read: {exc}")
    W, H = width * 72.0, height * 72.0
    for e in els:
        row = {"n": e["n"], "kind": e["shape"] if e["kind"] == "shape" else e["kind"], "label": e["label"]}
        x0, y0, x1, y1 = _el.outline(e)
        row["outside"] = ("all" if x1 <= 0 or y1 <= 0 or x0 >= W or y0 >= H
                          else "part" if x0 < -0.5 or y0 < -0.5 or x1 > W + 0.5 or y1 > H + 0.5 else "")
        if e["kind"] == "text":
            row["size_pt"], row["font"] = round(e["size"], 2), e["font"]
        elif e["kind"] == "image":
            pic = e["picture"]
            row["vector"] = bool(pic.vector)
            if not pic.vector and e["w"] > 0:
                row["dpi"] = round(pic.w / (e["w"] / 72.0))
        el_rows.append(row)
    el_texts = [r for r in el_rows if "size_pt" in r]

    def el_name(r):
        return f"“{r['label']}”" if r["kind"] == "text" else f"{r['label']} (element {r['n']})"

    # --- text size
    sized = [r for r in rows if "min_pt" in r]
    smallest = min((r["min_pt"] for r in sized), default=None)
    if any(labels):
        smallest = label_size if smallest is None else min(smallest, label_size)
    if el_texts:
        el_min = min(r["size_pt"] for r in el_texts)
        smallest = el_min if smallest is None else min(smallest, el_min)
    if smallest is None:
        add("info", "text_size", "No text was found to check.")
    else:
        small = [r for r in sized if r["min_pt"] < min_pt - 1e-9]
        small_els = [r for r in el_texts if r["size_pt"] < min_pt - 1e-9]
        if small or small_els or smallest < min_pt - 1e-9:
            where = ", ".join([f"{name(r['panel'] - 1)} ({r['min_pt']:g} pt)" for r in small]
                              + [f"text {el_name(r)} ({r['size_pt']:g} pt)" for r in small_els]) \
                or f"panel labels ({label_size:g} pt)"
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
        add("info", "resolution_vector", "Vector (SVG, PDF) image panels have no pixel resolution and were not checked.")

    # --- what was done to the images (journals ask for this to be stated)
    adjusted = _adjust.figure_notes(spec)
    if adjusted:
        listing = " · ".join(f"{a['panel']}: {a['text']}" for a in adjusted)
        if all(a["linear"] for a in adjusted):
            add("info", "image_adjustments", "Images with adjusted display settings (state them in the legend or the "
                f"methods) — {listing}.")
        else:
            add("warn", "image_adjustments", "A non-linear adjustment (gamma) is used: journals require it to be "
                f"stated in the figure legend — {listing}.")

    # --- free elements: fonts, position on the page, resolution of free images
    if el_texts:
        fams: dict[str, list[str]] = {}
        for r in el_texts:
            fams.setdefault(r["font"], []).append("free text")
        for r in rows:
            if r["kind"] == "graph" and r.get("font"):
                fams.setdefault(str(r["font"]), []).append(f"graph {name(r['panel'] - 1)}")
        if any(labels) or title or any(r["kind"] in ("image", "text") and "min_pt" in r for r in rows):
            fams.setdefault(FAMILY.split(",")[0], []).append("panel labels and captions")
        listing = "; ".join(f"{fam} ({', '.join(dict.fromkeys(who))})" for fam, who in fams.items())
        if len(fams) > 2:
            add("warn", "fonts", f"The figure uses {len(fams)} font families — {listing}. Most journals ask for one "
                "sans-serif family (two at most) in a figure.")
        else:
            add("ok", "fonts", f"Font{'s' if len(fams) > 1 else ''} used: {listing}.")
    if el_rows:
        out = [r for r in el_rows if r["outside"]]
        if out:
            add("warn", "elements_outside", "Outside the page: "
                + ", ".join(el_name(r) + (" (completely: it is not in the exported figure)" if r["outside"] == "all"
                                          else " (partly: it is cut off at the edge)") for r in out) + ".")
        else:
            add("ok", "elements_outside", f"All {len(el_rows)} free element{'s are' if len(el_rows) != 1 else ' is'} "
                "inside the page.")
        free_rasters = [r for r in el_rows if "dpi" in r]
        low_free = [r for r in free_rasters if r["dpi"] < min_dpi]
        if low_free:
            add("warn", "element_resolution", f"Free images below {min_dpi:g} dpi at their size on the page: "
                + ", ".join(f"{r['label']} ({r['dpi']} dpi)" for r in low_free) + ". Use a larger original or make them smaller.")
        elif free_rasters:
            add("ok", "element_resolution", f"All free images have at least {min_dpi:g} dpi at their size on the page "
                f"(lowest: {min(r['dpi'] for r in free_rasters)} dpi).")

    # --- page size
    hmm, wmm = height * 25.4, width * 25.4
    if max_height_mm and hmm > max_height_mm + 0.05:
        add("warn", "height", f"The figure is {hmm:.0f} mm tall, more than the {max_height_mm:g} mm that fit on a "
            "typical journal page. Reduce the panel height or split the figure.")
    return {"width_in": round(width, 3), "height_in": round(height, 3), "width_mm": round(wmm, 1),
            "height_mm": round(hmm, 1), "smallest_text_pt": smallest, "label_size_pt": label_size if any(labels) else None,
            "panels": rows, "elements": el_rows, "findings": findings,
            "limits": {"min_pt": min_pt, "min_dpi": min_dpi, "max_height_mm": max_height_mm}}
