"""Fonts that ship with Analysis UI (SIL Open Font License, see ``OFL.txt``), so that themes which name them
look the same on every machine. A family that is installed on the system is left to the system."""
from __future__ import annotations

import threading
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
