#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
APPDIR="$ROOT/AppDir"
mkdir -p "$ROOT/dist"
if [[ ! -x "$ROOT/build/webcom" ]]; then echo "Build WebCom first with ./build.sh" >&2; exit 1; fi
for tool in linuxdeploy appimagetool; do command -v "$tool" >/dev/null || { echo "$tool is required" >&2; exit 1; }; done
rm -rf "$APPDIR"
mkdir -p "$APPDIR/usr/bin" "$APPDIR/usr/share/applications" "$APPDIR/usr/share/icons/hicolor/256x256/apps" "$APPDIR/usr/share/webcom/extensions"
cp "$ROOT/build/webcom" "$APPDIR/usr/bin/webcom"
cp "$ROOT/resources/webcom.desktop" "$APPDIR/usr/share/applications/webcom.desktop"
cp "$ROOT/resources/webcom-icon.png" "$APPDIR/usr/share/icons/hicolor/256x256/apps/webcom.png" 2>/dev/null || true
cp -a "$ROOT/extensions/webcom-ad-blocker" "$APPDIR/usr/share/webcom/extensions/"
linuxdeploy --appdir "$APPDIR" --executable "$APPDIR/usr/bin/webcom" --desktop-file "$APPDIR/usr/share/applications/webcom.desktop" --icon-file "$APPDIR/usr/share/icons/hicolor/256x256/apps/webcom.png" --plugin qt
ARCH=x86_64 appimagetool "$APPDIR" "$ROOT/dist/WebCom-v3-Linux-x86_64.AppImage"
sha256sum "$ROOT/dist/WebCom-v3-Linux-x86_64.AppImage" > "$ROOT/dist/WebCom-v3-Linux-x86_64.AppImage.sha256"
echo "Created dist/WebCom-v3-Linux-x86_64.AppImage"
