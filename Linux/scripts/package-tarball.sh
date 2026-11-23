#!/usr/bin/env bash
# Development/QA tarball: Qt WebEngine libraries must already be available on the target.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BINARY="$ROOT/build/webcom"
[[ -f "$BINARY" && -x "$BINARY" ]] || { echo "Native Qt WebCom binary missing: $BINARY" >&2; exit 1; }
for required in "$ROOT/resources/webcom.desktop" "$ROOT/resources/webcom-icon.png" "$ROOT/extensions/webcom-ad-blocker/manifest.json"; do
  [[ -f "$required" ]] || { echo "Missing package resource: $required" >&2; exit 1; }
done
mkdir -p "$ROOT/dist/WebCom/extensions"
install -m 0755 "$BINARY" "$ROOT/dist/WebCom/webcom"
install -m 0644 "$ROOT/resources/webcom.desktop" "$ROOT/dist/WebCom/webcom.desktop"
install -m 0644 "$ROOT/resources/webcom-icon.png" "$ROOT/dist/WebCom/webcom.png"
rm -rf "$ROOT/dist/WebCom/extensions/webcom-ad-blocker"
cp -a "$ROOT/extensions/webcom-ad-blocker" "$ROOT/dist/WebCom/extensions/"
ARCHIVE="$ROOT/dist/WebCom-v3-Linux-x86_64.tar.gz"
# Fixed owner, mtime and gzip header for deterministic build evidence.
( cd "$ROOT/dist" && tar --sort=name --mtime='@0' --owner=0 --group=0 --numeric-owner -cf - WebCom | gzip -n > "$ARCHIVE" )
python3 "$ROOT/scripts/test-package.py" --archive "$ARCHIVE" --report "$ROOT/dist/linux-tarball-audit.json"
printf 'Created QA tarball: %s\n' "$ARCHIVE"
