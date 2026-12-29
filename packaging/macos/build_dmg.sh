#!/usr/bin/env bash
# Ad-hoc sign "Analysis UI.app" and pack it into a .dmg.
#   packaging/macos/build_dmg.sh "<dist/Analysis UI.app>" <version> <output folder>
set -euxo pipefail
APP="$1"; VERSION="$2"; OUT="$3"
ARCH="$(uname -m)"                         # arm64 or x86_64
mkdir -p "$OUT"
test -d "$APP"

# Ad-hoc signature: Apple Silicon refuses to run unsigned code. (Not notarized: the first start needs
# right-click > Open, see docs/desktop.md.)
codesign --force --deep --sign - "$APP"
codesign --verify --deep --strict --verbose=2 "$APP"

STAGE="$(mktemp -d)"
cp -R "$APP" "$STAGE/"
ln -s /Applications "$STAGE/Applications"
DMG="$OUT/AnalysisUI-$VERSION-macOS-$ARCH.dmg"
rm -f "$DMG"
for attempt in 1 2 3 4 5; do              # hdiutil sometimes fails with "Resource busy" on CI machines
  if hdiutil create -volname "Analysis UI $VERSION" -srcfolder "$STAGE" -ov -format UDZO -fs HFS+ "$DMG"; then break; fi
  if [ "$attempt" = 5 ]; then echo "hdiutil failed"; exit 1; fi
  sleep 5
done
rm -rf "$STAGE"
hdiutil verify "$DMG"
ls -l "$OUT"
