#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PREFIX="${XDG_DATA_HOME:-$HOME/.local/share}"
BIN="${HOME}/.local/bin"
mkdir -p "$BIN" "$PREFIX/applications" "$PREFIX/icons/hicolor/256x256/apps" "$PREFIX/webcom/extensions"
SRC="$ROOT/build/webcom"; [[ -x "$SRC" ]] || SRC="$ROOT/dist/WebCom/webcom"
[[ -x "$SRC" ]] || { echo "Build WebCom first with ./build.sh" >&2; exit 1; }
install -m 0755 "$SRC" "$BIN/webcom"
install -m 0644 "$ROOT/resources/webcom.desktop" "$PREFIX/applications/webcom.desktop"
[[ -f "$ROOT/resources/webcom-icon.png" ]] && install -m 0644 "$ROOT/resources/webcom-icon.png" "$PREFIX/icons/hicolor/256x256/apps/webcom.png"
cp -a "$ROOT/extensions/webcom-ad-blocker" "$PREFIX/webcom/extensions/"
command -v update-desktop-database >/dev/null && update-desktop-database "$PREFIX/applications" || true
echo "Installed WebCom for the current user. Ensure $BIN is on PATH."
echo "Your default browser was not changed. Use WebCom > Make WebCom default browser... or your desktop Default Applications settings when you choose."
