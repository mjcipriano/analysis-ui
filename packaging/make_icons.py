"""Render the application icon (icon.svg) to the formats the installers need:
icon.png (512 px), icon.ico (Windows), icon.icns (macOS), linux/analysis-ui.png (256 px).

    python packaging/make_icons.py          # needs cairosvg and Pillow
"""
from __future__ import annotations

import io
from pathlib import Path

import cairosvg
from PIL import Image

HERE = Path(__file__).resolve().parent


def png(size: int) -> Image.Image:
    data = cairosvg.svg2png(url=str(HERE / "icon.svg"), output_width=size, output_height=size)
    return Image.open(io.BytesIO(data)).convert("RGBA")


def main():
    big = png(1024)
    png(512).save(HERE / "icon.png", optimize=True)
    (HERE / "linux").mkdir(exist_ok=True)
    png(256).save(HERE / "linux" / "analysis-ui.png", optimize=True)
    png(256).save(HERE / "icon.ico", sizes=[(s, s) for s in (16, 20, 24, 32, 40, 48, 64, 128, 256)])
    big.save(HERE / "icon.icns", sizes=[(s, s) for s in (16, 32, 64, 128, 256, 512, 1024)])
    for f in ("icon.png", "icon.ico", "icon.icns", "linux/analysis-ui.png"):
        print(f, (HERE / f).stat().st_size, "bytes")


if __name__ == "__main__":
    main()
