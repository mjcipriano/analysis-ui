"""Fonts that ship with Analysis UI (SIL Open Font License, see ``OFL.txt``), so that themes which name them
look the same on every machine. A family that is installed on the system is left to the system."""
from __future__ import annotations

import threading
import warnings
from functools import lru_cache
from pathlib import Path

FONT_DIR = Path(__file__).resolve().parent
#: family name -> file stem
FAMILIES = {
    "Liberation Sans": "LiberationSans", "Liberation Serif": "LiberationSerif", "Liberation Mono": "LiberationMono",
    "Inter": "Inter", "IBM Plex Sans": "IBMPlexSans", "IBM Plex Serif": "IBMPlexSerif", "IBM Plex Mono": "IBMPlexMono",
    "Montserrat": "Montserrat",
}
STYLES = ("Regular", "Italic", "Bold", "BoldItalic")
_lock = threading.Lock()
_done = False


def files(family: str) -> list[Path]:
    stem = FAMILIES[family]
    return [p for style in STYLES for p in FONT_DIR.glob(f"{stem}-{style}.*") if p.suffix.lower() in (".ttf", ".otf")]


def register() -> list[str]:
    """Make the shipped families known to matplotlib (once); returns the families that were added."""
    global _done
    added: list[str] = []
    with _lock:
        if _done:
            return added
        _done = True
        try:
            from matplotlib import font_manager
        except ImportError:      # pragma: no cover
            return added
        have = {f.name for f in font_manager.fontManager.ttflist}
        for family in FAMILIES:
            if family in have:
                continue
            for path in files(family):
                try:
                    font_manager.fontManager.addfont(str(path))
                except Exception:      # pragma: no cover  (a damaged file must not stop the app)
                    continue
            added.append(family)
    return added


_measure_lock = threading.Lock()


@lru_cache(maxsize=64)
def _ft_font(path: str):
    from matplotlib.ft2font import FT2Font
    return FT2Font(path)


@lru_cache(maxsize=50000)
def _advance200(path: str, text: str) -> float:
    from matplotlib.ft2font import LoadFlags
    with _measure_lock, warnings.catch_warnings():
        warnings.simplefilter("ignore")                  # a missing glyph is measured as its placeholder
        font = _ft_font(path)
        font.set_size(200, 72)
        font.set_text(text, 0.0, flags=LoadFlags.NO_HINTING)
        return font.get_width_height()[0] / 64.0


def text_width(path: str, text: str, size: float) -> float:
    """Width of one line set in the font file ``path``, in the unit of ``size``, with kerning.

    Measured with the FreeType layout that ships inside matplotlib, so it is the same on every system. (Pillow
    only kerns where the separate fribidi library is installed, which Windows and most Macs do not have.)"""
    return _advance200(path, text) * size / 200.0 if text else 0.0
