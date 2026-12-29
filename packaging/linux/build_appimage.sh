#!/usr/bin/env bash
# Pack the PyInstaller folder into an AppImage and a .tar.gz.
#   packaging/linux/build_appimage.sh <dist/analysis-ui> <version> <output folder>
# appimagetool is downloaded from its GitHub releases unless APPIMAGETOOL points to one.
set -euxo pipefail
SRC="$(readlink -f "$1")"; VERSION="$2"; OUT="$(mkdir -p "$3" && readlink -f "$3")"
HERE="$(cd "$(dirname "$0")" && pwd)"
ARCH="${ARCH:-x86_64}"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

test -x "$SRC/analysis-ui"

# ---- .tar.gz of the folder
tar -C "$(dirname "$SRC")" --transform "s,^$(basename "$SRC"),AnalysisUI-$VERSION," -czf "$OUT/AnalysisUI-$VERSION-Linux-$ARCH.tar.gz" "$(basename "$SRC")"

# ---- AppDir
APPDIR="$WORK/AnalysisUI.AppDir"
mkdir -p "$APPDIR/usr/lib" "$APPDIR/usr/share/applications" "$APPDIR/usr/share/icons/hicolor/256x256/apps"
cp -a "$SRC" "$APPDIR/usr/lib/analysis-ui"
install -m 755 "$HERE/AppRun" "$APPDIR/AppRun"
install -m 644 "$HERE/analysis-ui.desktop" "$APPDIR/analysis-ui.desktop"
install -m 644 "$HERE/analysis-ui.desktop" "$APPDIR/usr/share/applications/analysis-ui.desktop"
install -m 644 "$HERE/analysis-ui.png" "$APPDIR/analysis-ui.png"
install -m 644 "$HERE/analysis-ui.png" "$APPDIR/usr/share/icons/hicolor/256x256/apps/analysis-ui.png"
ln -s analysis-ui.png "$APPDIR/.DirIcon"

# ---- appimagetool
TOOL="${APPIMAGETOOL:-}"
if [ -z "$TOOL" ]; then
  TOOL="$WORK/appimagetool"
  curl -fsSL --retry 3 -o "$TOOL" "https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-$ARCH.AppImage"
  chmod +x "$TOOL"
fi
# --appimage-extract-and-run: works without FUSE (containers, CI)
ARCH="$ARCH" VERSION="$VERSION" "$TOOL" --appimage-extract-and-run --no-appstream "$APPDIR" "$OUT/AnalysisUI-$VERSION-Linux-$ARCH.AppImage"
chmod +x "$OUT/AnalysisUI-$VERSION-Linux-$ARCH.AppImage"
ls -l "$OUT"
