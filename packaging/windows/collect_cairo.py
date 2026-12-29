"""Collect libcairo-2.dll and every DLL it needs from an MSYS2 environment into one folder, for the Windows
build of the desktop application (cairosvg draws icons, shapes and SVG images of figures with cairo).

    python packaging/windows/collect_cairo.py C:\\msys64\\ucrt64\\bin build\\cairo

Only DLLs that are found in the source folder are copied (Windows' own DLLs stay where they are). The result
is checked by loading it. Needs the ``pefile`` package (installed with PyInstaller on Windows).
"""
from __future__ import annotations

import ctypes
import os
import shutil
import sys
from pathlib import Path


def imports(path: Path) -> list[str]:
    import pefile
    pe = pefile.PE(str(path), fast_load=True)
    pe.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"]])
    names = [entry.dll.decode("ascii", "replace") for entry in getattr(pe, "DIRECTORY_ENTRY_IMPORT", [])]
    pe.close()
    return names


def main(src: str, dest: str, start: str = "libcairo-2.dll") -> int:
    src_dir, dest_dir = Path(src), Path(dest)
    have = {p.name.lower(): p for p in src_dir.glob("*.dll")}
    if start.lower() not in have:
        print(f"ERROR: {start} is not in {src_dir} (install the MSYS2 package mingw-w64-ucrt-x86_64-cairo)")
        return 1
    todo, done = [start.lower()], {}
    while todo:
        name = todo.pop()
        if name in done:
            continue
        done[name] = have[name]
        for dep in imports(have[name]):
            if dep.lower() in have and dep.lower() not in done:
                todo.append(dep.lower())
    dest_dir.mkdir(parents=True, exist_ok=True)
    total = 0
    for name, path in sorted(done.items()):
        shutil.copy2(path, dest_dir / path.name)
        total += path.stat().st_size
        print(f"  {path.name:34s} {path.stat().st_size / 1e6:6.2f} MB")
    print(f"{len(done)} DLLs, {total / 1e6:.1f} MB -> {dest_dir}")
    # check: does it load from that folder alone?
    if os.name == "nt":
        os.add_dll_directory(str(dest_dir.resolve()))
        lib = ctypes.CDLL(str((dest_dir / have[start.lower()].name).resolve()))
        lib.cairo_version_string.restype = ctypes.c_char_p
        print("loads: cairo", lib.cairo_version_string().decode())
    return 0


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print(__doc__)
        sys.exit(2)
    sys.exit(main(*sys.argv[1:4]))
