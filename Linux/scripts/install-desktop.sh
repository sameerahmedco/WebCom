#!/usr/bin/env bash
# User-level developer install. Does not change default browser or remove profile data.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PREFIX="${XDG_DATA_HOME:-$HOME/.local/share}"
BIN="${HOME}/.local/bin"
SRC="$ROOT/build/webcom"; [[ -x "$SRC" ]] || SRC="$ROOT/dist/WebCom/webcom"
[[ -x "$SRC" ]] || { echo "Build WebCom first with ./build.sh" >&2; exit 1; }
for required in "$ROOT/resources/webcom.desktop" "$ROOT/resources/webcom-icon.png" "$ROOT/extensions/webcom-ad-blocker/manifest.json"; do
  [[ -f "$required" ]] || { echo "Missing desktop install resource: $required" >&2; exit 1; }
done
EXTDIR="$PREFIX/webcom/extensions"
# Do not follow a symlinked extension-directory boundary into an unrelated path.
[[ ! -L "$EXTDIR" ]] || { echo "Refusing symlinked extensions directory: $EXTDIR" >&2; exit 1; }
mkdir -p "$BIN" "$PREFIX/applications" "$PREFIX/icons/hicolor/256x256/apps" "$EXTDIR"
[[ ! -L "$EXTDIR" ]] || { echo "Refusing symlinked extensions directory: $EXTDIR" >&2; exit 1; }
# Stage the complete bundled extension; upgrading must not leave retired files behind.
STAGE="$(mktemp -d "$EXTDIR/.webcom-stage.XXXXXXXX")"
BACKUP="$(mktemp -d "$EXTDIR/.webcom-backup.XXXXXXXX")"
trap 'rm -rf -- "$STAGE" "$BACKUP"' EXIT
cp -a -- "$ROOT/extensions/webcom-ad-blocker" "$STAGE/webcom-ad-blocker"
DEST="$EXTDIR/webcom-ad-blocker"
if [[ -e "$DEST" || -L "$DEST" ]]; then
  mv -T -- "$DEST" "$BACKUP/webcom-ad-blocker"
fi
if ! mv -T -- "$STAGE/webcom-ad-blocker" "$DEST"; then
  if [[ -e "$BACKUP/webcom-ad-blocker" || -L "$BACKUP/webcom-ad-blocker" ]]; then
    mv -T -- "$BACKUP/webcom-ad-blocker" "$DEST"
  fi
  echo "WebCom bundled extension installation failed" >&2
  exit 1
fi
install -m 0755 "$SRC" "$BIN/webcom"
install -m 0644 "$ROOT/resources/webcom.desktop" "$PREFIX/applications/webcom.desktop"
install -m 0644 "$ROOT/resources/webcom-icon.png" "$PREFIX/icons/hicolor/256x256/apps/webcom.png"
if command -v update-desktop-database >/dev/null; then
  update-desktop-database "$PREFIX/applications" || true
fi
echo "Installed WebCom for the current user. Ensure $BIN is on PATH."
echo "Your default browser was not changed. Use WebCom > Make WebCom default browser... or your desktop Default Applications settings when you choose."
