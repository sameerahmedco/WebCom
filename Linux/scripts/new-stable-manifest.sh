#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PACKAGE="${1:-$ROOT/dist/WebCom-v3-Linux-x86_64.AppImage}"
URL="${WEBCOM_LINUX_PACKAGE_URL:-${2:-}}"
OUT="${3:-$ROOT/dist/stable-linux.v1.txt}"
[[ -f "$PACKAGE" ]] || { echo "Package not found: $PACKAGE" >&2; exit 1; }
[[ "$URL" == https://* ]] || { echo "Set WEBCOM_LINUX_PACKAGE_URL (or argument 2) to the public HTTPS package URL." >&2; exit 1; }
HASH="$(sha256sum "$PACKAGE" | awk '{print $1}')"
SIZE="$(stat -c %s "$PACKAGE")"
PUBLISHED="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
cat > "$OUT" <<MANIFEST
WEBCOM_LINUX_RELEASE	1
version	3.0.0
channel	stable
url	$URL
sha256	$HASH
size	$SIZE
published	$PUBLISHED
MANIFEST
printf 'Created %s\nSHA256: %s\nSize: %s\n' "$OUT" "$HASH" "$SIZE"
