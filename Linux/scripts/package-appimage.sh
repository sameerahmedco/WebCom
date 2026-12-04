#!/usr/bin/env bash
# AppImage build with fail-closed WebEngine payload verification.
# A package is NOT approved for public distribution by this script.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
APPDIR="$ROOT/AppDir"
MODE="${1:---qa}"
case "$MODE" in
  --qa) NAME=WebCom-v3-Linux-x86_64-QA.AppImage; PIN_FLAGS=();;
  --release-candidate) NAME=WebCom-v3-Linux-x86_64.AppImage
    PIN_FLAGS=(--require-production-config --cmake-cache "$ROOT/build/CMakeCache.txt");;
  *) echo 'Usage: package-appimage.sh [--qa | --release-candidate]' >&2; exit 2;;
esac
mkdir -p "$ROOT/dist"
OUTPUT="$ROOT/dist/$NAME"
REPORT="$ROOT/dist/${NAME%.AppImage}-audit.json"
# Never leave a stale 'successful' package visible if this attempt fails.
rm -f "$OUTPUT" "$REPORT" "$OUTPUT.sha256"
trap 'rm -f "$OUTPUT" "$REPORT" "$OUTPUT.sha256"' ERR
if [[ ! -x "$ROOT/build/webcom" ]]; then echo 'Build native WebCom first with ./build.sh' >&2; exit 1; fi
for file in "$ROOT/resources/webcom.desktop" "$ROOT/resources/webcom-icon.png" "$ROOT/extensions/webcom-ad-blocker/manifest.json"; do
  [[ -f "$file" ]] || { echo "Missing resource: $file" >&2; exit 1; }
done
for tool in linuxdeploy appimagetool; do command -v "$tool" >/dev/null || { echo "$tool is required" >&2; exit 1; }; done
rm -rf "$APPDIR"
mkdir -p "$APPDIR/usr/bin" "$APPDIR/usr/share/applications" "$APPDIR/usr/share/icons/hicolor/256x256/apps" "$APPDIR/usr/share/webcom/extensions"
install -m 0755 "$ROOT/build/webcom" "$APPDIR/usr/bin/webcom"
install -m 0644 "$ROOT/resources/webcom.desktop" "$APPDIR/usr/share/applications/webcom.desktop"
install -m 0644 "$ROOT/resources/webcom-icon.png" "$APPDIR/usr/share/icons/hicolor/256x256/apps/webcom.png"
cp -a "$ROOT/extensions/webcom-ad-blocker" "$APPDIR/usr/share/webcom/extensions/"
linuxdeploy --appdir "$APPDIR" --executable "$APPDIR/usr/bin/webcom" --desktop-file "$APPDIR/usr/share/applications/webcom.desktop" --icon-file "$APPDIR/usr/share/icons/hicolor/256x256/apps/webcom.png" --plugin qt
# Some shared build roots inherit setgid directory bits. Normalize the staged
# tree before both audits without changing executable bits or following links.
find "$APPDIR" -type d -exec chmod 0755 {} +
find "$APPDIR" -type f -exec chmod go-w,u-s,g-s {} +
# Both staged and *extracted final* payloads must pass. Never leave an
# unverified file in dist if packaging, extraction or any audit fails.
python3 "$ROOT/scripts/audit-appimage.py" --appdir "$APPDIR" \
  --expected-binary "$ROOT/build/webcom" --source-root "$ROOT" "${PIN_FLAGS[@]}" >/dev/null
ARCH=x86_64 appimagetool "$APPDIR" "$OUTPUT"
chmod 0755 "$OUTPUT"
python3 "$ROOT/scripts/audit-appimage.py" --appimage "$OUTPUT" \
  --expected-binary "$ROOT/build/webcom" --source-root "$ROOT" "${PIN_FLAGS[@]}" --report "$REPORT"
sha256sum "$OUTPUT" > "$OUTPUT.sha256"
echo "Created audited but UNAPPROVED $MODE AppImage: $OUTPUT"
echo "Native X11/Wayland, installer, update, memory and manual release gates remain mandatory."
