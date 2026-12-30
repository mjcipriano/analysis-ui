"""Display adjustments of pixel images (micrographs, blots, gels) and colour
composites of single-channel images.

Nothing here changes the stored picture. A panel keeps its original file and
the settings; every preview and every export computes the same pixels from the
two. 16-bit data stay 16-bit until this last step.

    "adjust": {"black": 0.0, "white": 1.0,     display range, as fractions of the full scale of the file
                                               (16-bit: 1.0 = 65535). Absent on a 16-bit file = its own
                                               minimum and maximum
               "brightness": 0.0,              -1 … 1, added (linear)
               "contrast": 1.0,                0.1 … 10, about the middle grey (linear)
               "gamma": 1.0,                   0.1 … 10, output = input^gamma (NOT linear)
               "invert": false, "grayscale": false,
               "color": "" | "#00FF00"}        pseudo-colour: black → this colour

    "channels": [{"src": data URL, "name": "GFP", "color": "#00FF00", "black": 0.0, "white": 1.0,
                  "gamma": 1.0, "visible": true}, …]      a composite: the coloured channels are added

The order is: display range, then brightness and contrast, gamma, inversion,
colour. The same settings act on the whole picture.
"""
from __future__ import annotations

import base64
import binascii
import hashlib
import io
import json
import threading
from collections import OrderedDict

from .core.errors import AnalysisError

MAX_CHANNELS = 7
HIGH_MODES = ("I;16", "I;16B", "I;16L", "I;16N", "I;16S", "I", "F")     # more than 8 bits per sample

#: colour names used in the written note; also the colours the app offers
COLOR_NAMES = {"#FF0000": "red", "#00FF00": "green", "#0000FF": "blue", "#00FFFF": "cyan", "#FF00FF": "magenta",
               "#FFFF00": "yellow", "#FFFFFF": "grey", "#FF8000": "orange"}


def _num(v, default, lo, hi):
    from .figures import _num as num
    return num(v, default, lo, hi)


def _color(v, default):
    from .figures import _color as color
    return color(v, default)


def normalise(adjust) -> dict:
    """The adjustments with every value checked. ``black`` / ``white`` are None
    when not given."""
    a = adjust if isinstance(adjust, dict) else {}
    black = _num(a.get("black"), None, 0.0, 1.0) if a.get("black") is not None else None
    white = _num(a.get("white"), None, 0.0, 1.0) if a.get("white") is not None else None
    return {"black": black, "white": white,
            "brightness": _num(a.get("brightness"), 0.0, -1.0, 1.0),
            "contrast": _num(a.get("contrast"), 1.0, 0.1, 10.0),
            "gamma": _num(a.get("gamma"), 1.0, 0.1, 10.0),
            "invert": a.get("invert") is True, "grayscale": a.get("grayscale") is True,
            "color": _color(a.get("color"), "") if a.get("color") else ""}


def is_identity(a: dict) -> bool:
    """True when the settings leave an 8-bit picture as it is."""
    return (a["black"] in (None, 0.0) and a["white"] in (None, 1.0) and abs(a["brightness"]) < 1e-9
            and abs(a["contrast"] - 1) < 1e-9 and abs(a["gamma"] - 1) < 1e-9 and not a["invert"]
            and not a["grayscale"] and not a["color"])


def curve(n: int, black: float, white: float, brightness=0.0, contrast=1.0, gamma=1.0, invert=False):
    """The lookup table: input levels 0 … n-1 to output intensity 0 … 1."""
    import numpy as np
    v = np.arange(n, dtype=np.float64) / (n - 1)
    v = np.clip((v - black) / max(white - black, 1.0 / (n - 1)), 0.0, 1.0)
    v = np.clip((v - 0.5) * contrast + 0.5 + brightness, 0.0, 1.0)
    if abs(gamma - 1) > 1e-9:
        v = v ** gamma
    if invert:
        v = 1.0 - v
    return v


def _to_u8(v):
    import numpy as np
    return np.floor(v * 255.0 + 0.5).astype(np.uint8)


def samples(im):
    """A PIL image as (array, number of input levels, alpha array or None). The
    array is 2-D for a grey picture and (h, w, 3) for colour."""
    import numpy as np
    if im.mode in HIGH_MODES:
        arr = np.asarray(im)
        if arr.dtype.kind == "f" or arr.min() < 0 or arr.max() > 65535:
            a = arr.astype(np.float64)
            finite = a[np.isfinite(a)]
            lo, hi = (float(finite.min()), float(finite.max())) if finite.size else (0.0, 1.0)
            a = (np.nan_to_num(a, nan=lo, posinf=hi, neginf=lo) - lo) / ((hi - lo) or 1.0) * 65535.0
            arr = np.floor(a + 0.5)
        return arr.astype(np.uint16), 65536, None
    alpha = None
    if im.mode in ("RGBA", "LA", "PA") or (im.mode == "P" and "transparency" in im.info):
        im = im.convert("RGBA")
        band = np.asarray(im.getchannel("A"))
        alpha = band if band.min() < 255 else None
        im = im.convert("RGB")
    if im.mode == "L":
        return np.asarray(im), 256, alpha
    if im.mode in ("1", "P", "CMYK", "YCbCr"):
        im = im.convert("RGB")
    rgb = np.asarray(im.convert("RGB"))
    if np.array_equal(rgb[..., 0], rgb[..., 1]) and np.array_equal(rgb[..., 0], rgb[..., 2]):
        return rgb[..., 0], 256, alpha              # a grey picture saved as colour
    return rgb, 256, alpha


def _grey(arr):
    """Luminance of an (h, w, 3) array (Rec. 601, as PIL's "L")."""
    import numpy as np
    if arr.ndim == 2:
        return arr
    return np.floor(arr[..., 0] * 0.299 + arr[..., 1] * 0.587 + arr[..., 2] * 0.114 + 0.5).astype(np.uint8)


def _range(a: dict, arr, levels: int) -> tuple[float, float]:
    black, white = a["black"], a["white"]
    if levels > 256 and black is None and white is None:       # no range chosen: the data's own minimum and maximum
        lo, hi = float(arr.min()) / (levels - 1), float(arr.max()) / (levels - 1)
        return lo, hi if hi > lo else min(1.0, lo + 1.0 / (levels - 1))
    return (0.0 if black is None else black), (1.0 if white is None else white)


def apply(im, adjust):
    """The adjusted picture as an 8-bit PIL image (L, RGB or RGBA)."""
    import numpy as np
    from PIL import Image
    a = adjust if "grayscale" in (adjust or {}) else normalise(adjust)
    arr, levels, alpha = samples(im)
    if arr.ndim == 3 and (a["grayscale"] or a["color"]):
        arr = _grey(arr)
    black, white = _range(a, arr, levels)
    v = curve(levels, black, white, a["brightness"], a["contrast"], a["gamma"], a["invert"])
    if arr.ndim == 2 and a["color"]:
        rgb = [int(a["color"][i:i + 2], 16) / 255.0 for i in (1, 3, 5)]
        lut = _to_u8(v[:, None] * np.array(rgb)[None, :])
        out = Image.fromarray(lut[arr], "RGB")
    else:
        lut = _to_u8(v)
        out = Image.fromarray(lut[arr], "L" if arr.ndim == 2 else "RGB")
    if alpha is not None:
        out = out.convert("RGB")
        out.putalpha(Image.fromarray(alpha, "L"))
    return out


def channel_settings(ch: dict) -> dict:
    return {"black": _num(ch.get("black"), None, 0.0, 1.0) if ch.get("black") is not None else None,
            "white": _num(ch.get("white"), None, 0.0, 1.0) if ch.get("white") is not None else None,
            "gamma": _num(ch.get("gamma"), 1.0, 0.1, 10.0), "color": _color(ch.get("color"), "#FFFFFF"),
            "visible": ch.get("visible") is not False}


def check_channels(channels) -> list[dict]:
    if not isinstance(channels, list) or not channels or not all(isinstance(c, dict) for c in channels):
        raise AnalysisError("the channels of a composite must be a list of pictures with a colour each.")
    if len(channels) > MAX_CHANNELS:
        raise AnalysisError(f"a composite can hold at most {MAX_CHANNELS} channels.")
    if not any(c.get("visible") is not False for c in channels):
        raise AnalysisError("every channel of the composite is switched off.")
    return channels


def compose(images: list, channels: list[dict]):
    """Additive colour composite: ``images[i]`` (PIL) coloured and levelled by
    ``channels[i]``; hidden channels are left out."""
    import numpy as np
    from PIL import Image
    total, size = None, None
    for i, (im, ch) in enumerate(zip(images, channels)):
        s = channel_settings(ch)
        if not s["visible"]:
            continue
        if size is None:
            size = im.size
        elif im.size != size:
            raise AnalysisError(f"the channels of a composite must have the same pixel size: channel {i + 1} is "
                                f"{im.width} × {im.height} px, another is {size[0]} × {size[1]} px.")
        arr, levels, _alpha = samples(im)
        arr = _grey(arr)
        black, white = _range(s, arr, levels)
        v = curve(levels, black, white, gamma=s["gamma"]).astype(np.float32)[arr]
        if total is None:
            total = np.zeros((*v.shape, 3), dtype=np.float32)
        for k, at in enumerate((1, 3, 5)):
            total[..., k] += v * (int(s["color"][at:at + 2], 16) / 255.0)
    return Image.fromarray(_to_u8(np.clip(total, 0.0, 1.0)), "RGB")


def stats(im) -> dict:
    """The intensity distribution of a picture, for the level sliders: its smallest and largest value and the "auto"
    range (0.35 % of the pixels saturated at each end), all as fractions of full scale, and a 64-bin histogram over
    ``range``. For 8-bit data that is the full scale; data of more bits usually fill only the low end of theirs, so
    the histogram runs from 0 to the largest value."""
    import numpy as np
    arr, levels, _alpha = samples(im)
    arr = _grey(arr)
    step = max(1, int((arr.size / 1_000_000) ** 0.5))
    if arr.ndim == 2:
        arr = arr[::step, ::step]
    counts = np.bincount(arr.ravel(), minlength=levels).astype(np.float64)
    total = counts.sum() or 1.0
    cum = np.cumsum(counts)
    top = levels - 1
    lo = int(np.searchsorted(cum, total * 0.0035, side="right"))
    hi = int(np.searchsorted(cum, total * 0.9965, side="left"))
    used = np.nonzero(counts)[0]
    mn, mx = (int(used[0]), int(used[-1])) if used.size else (0, top)
    if hi <= lo:
        lo, hi = mn, mx if mx > mn else min(top, mn + 1)
    end = levels if levels <= 256 else max(mx + 1, 64)
    edges = np.linspace(0, end, 65).astype(np.int64)
    return {"histogram": [int(v) for v in np.add.reduceat(counts[:end], edges[:-1])], "range": [0.0, min(1.0, end / top)],
            "min": mn / top, "max": mx / top,
            "auto": [lo / top, hi / top], "bit_depth": 16 if levels > 256 else 8}


# -------------------------------------------------------------------- cache
_CACHE: "OrderedDict[str, tuple[bytes, int, int]]" = OrderedDict()
_CACHE_BYTES = 256 * 1024 * 1024
_LOCK = threading.Lock()


def cached_png(sources: list[bytes], settings, make) -> tuple[bytes, int, int]:
    """PNG bytes and size of ``make()`` (a PIL image), remembered for the same
    sources and settings (a figure is drawn many times while it is edited)."""
    h = hashlib.sha256()
    for data in sources:
        h.update(hashlib.sha256(data).digest())
    h.update(json.dumps(settings, sort_keys=True, default=str).encode("utf-8"))
    key = h.hexdigest()
    with _LOCK:
        hit = _CACHE.get(key)
        if hit:
            _CACHE.move_to_end(key)
            return hit
    im = make()
    buf = io.BytesIO()
    im.save(buf, "PNG", compress_level=3)
    out = (buf.getvalue(), im.width, im.height)
    with _LOCK:
        _CACHE[key] = out
        while len(_CACHE) > 1 and sum(len(v[0]) for v in _CACHE.values()) > _CACHE_BYTES:
            _CACHE.popitem(last=False)
    return out


# -------------------------------------------------------------- disclosure
def colour_name(color: str) -> str:
    return COLOR_NAMES.get(str(color).upper(), str(color).upper())


def _level(v: float, value_range, bits: int) -> str:
    """A display-range end in the units of the file."""
    lo, hi = 0.0, float((1 << bits) - 1)
    if isinstance(value_range, (list, tuple)) and len(value_range) == 2:
        lo, hi = _num(value_range[0], lo, -1e300, 1e300), _num(value_range[1], hi, -1e300, 1e300)
    x = lo + v * (hi - lo)
    return f"{x:.0f}" if abs(hi - lo) > 50 else f"{x:.4g}"


def _depth_of(src) -> int:
    """Bits per sample of a PNG data URL, read from its header (8 when it cannot be told)."""
    text = str(src or "")
    if not text.startswith("data:image/png;base64,"):
        return 8
    try:
        head = base64.b64decode(text[22:62])
    except (binascii.Error, ValueError):
        return 8
    return head[24] if len(head) > 24 and head[:4] == b"\x89PNG" else 8


def _range_text(s: dict, info: dict) -> str:
    bits = 16 if _num(info.get("bit_depth") or _depth_of(info.get("src")), 8, 1, 64) > 8 else 8
    black, white = s["black"], s["white"]
    if black is None and white is None:
        return "display range set linearly to the image's own minimum and maximum" if bits > 8 else ""
    black, white = 0.0 if black is None else black, 1.0 if white is None else white
    if black <= 1e-9 and white >= 1 - 1e-9 and bits == 8:
        return ""
    vr = info.get("value_range")
    return (f"display range {_level(black, vr, bits)}–{_level(white, vr, bits)}"
            + (f" of the {bits}-bit data" if bits > 8 else " (of 0–255)") + " mapped linearly")


def describe(image: dict) -> dict | None:
    """What was applied to one image, for the methods text or the legend:
    ``{"text", "linear", "parts"}``, or None when nothing was. ``image`` is the
    ``image`` object of a panel (or an image element); the pictures themselves
    are not needed."""
    if not isinstance(image, dict):
        return None
    channels = image.get("channels")
    if channels:
        items, linear = [], True
        for i, ch in enumerate(c for c in channels if isinstance(c, dict)):
            s = channel_settings(ch)
            if not s["visible"]:
                continue
            bits = [colour_name(s["color"])]
            rng = _range_text(s, ch)
            if rng:
                bits.append(rng)
            if abs(s["gamma"] - 1) > 1e-9:
                bits.append(f"gamma {s['gamma']:g}")
                linear = False
            items.append(f"{str(ch.get('name') or f'channel {i + 1}')[:40]} ({', '.join(bits)})")
        if not items:
            return None
        parts = [f"colour composite of {len(items)} channel{'s' if len(items) != 1 else ''} (added): " + "; ".join(items)]
    else:
        a = normalise(image.get("adjust"))
        parts, linear = [], True
        if isinstance(image.get("import_range"), (list, tuple)) and len(image["import_range"]) == 2:
            lo, hi = (_num(v, 0, 0, 65535) for v in image["import_range"])
            parts.append(f"16-bit colour converted to 8-bit ({lo:g}–{hi:g} mapped linearly to 0–255)")
        rng = _range_text(a, image)
        if rng:
            parts.append(rng)
        if abs(a["brightness"]) > 1e-9:
            parts.append(f"brightness {a['brightness'] * 100:+.0f} %")
        if abs(a["contrast"] - 1) > 1e-9:
            parts.append(f"contrast ×{a['contrast']:.3g}")
        if a["grayscale"]:
            parts.append("converted to grey")
        if a["color"]:
            parts.append(f"shown in pseudo-colour ({colour_name(a['color'])})")
        if a["invert"]:
            parts.append("intensities inverted")
        if abs(a["gamma"] - 1) > 1e-9:
            parts.append(f"non-linear gamma correction (γ = {a['gamma']:g}; output = input^γ)")
            linear = False
        if not parts:
            return None
    text = "; ".join(parts)
    return {"text": text, "linear": linear, "parts": parts}


def figure_notes(spec: dict) -> list[dict]:
    """One entry per adjusted picture of a figure: ``{"panel", "text",
    "linear"}``; ``panel`` is the panel letter, or the name of the picture."""
    from . import figures, layouts
    out = []
    panels = [p for p in (spec.get("panels") or []) if isinstance(p, dict)]
    try:
        letters = layouts.panel_labels(panels, spec.get("labels") or "A")
    except AnalysisError:
        letters = [""] * len(panels)
    for i, p in enumerate(panels):
        if str(p.get("kind") or "graph").lower() != "image":
            continue
        im = p.get("image") if isinstance(p.get("image"), dict) else {}
        d = describe(im)
        if d and not str(im.get("src") or "").startswith(("data:image/svg", "data:application/pdf")):
            out.append({"panel": letters[i] or str(im.get("name") or f"#{i + 1}")[:40], **d})
    for i, e in enumerate(spec.get("elements") or []):
        if isinstance(e, dict) and e.get("kind") == "image":
            d = describe(e)
            if d and figures is not None:
                out.append({"panel": str(e.get("name") or f"image {i + 1}")[:40], **d})
    return out


def methods_paragraph(figures_notes: list[tuple[str, list[dict]]]) -> str:
    """A draft paragraph for the methods section from ``[(figure name, notes)]``."""
    sentences, nonlinear = [], False
    for name, notes in figures_notes:
        for n in notes:
            where = f"{name}, panel {n['panel']}" if len(str(n["panel"])) <= 2 else f"{name}, “{n['panel']}”"
            sentences.append(f"{where}: {n['text']}.")
            nonlinear = nonlinear or not n["linear"]
    if not sentences:
        return ""
    tail = ("Each adjustment was applied to the whole image; the original files were not changed."
            if not nonlinear else
            "Each adjustment was applied to the whole image; the original files were not changed. Note that a gamma "
            "correction is non-linear and must be stated in the figure legend.")
    return " ".join(["Image display settings —", *sentences, tail])
