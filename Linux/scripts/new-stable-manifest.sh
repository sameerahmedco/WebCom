#!/usr/bin/env bash
# The Linux public Stable manifest MUST be Ed25519-signed with a private key
# held outside the source tree. Never publish a manifest without its .sig.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PACKAGE="${1:-$ROOT/dist/WebCom-v3-Linux-x86_64.AppImage}"
URL="${WEBCOM_LINUX_PACKAGE_URL:-${2:-}}"
OUT="${3:-$ROOT/dist/stable-linux.v1.txt}"
SIGNING_KEY="${WEBCOM_LINUX_MANIFEST_SIGNING_KEY:-}"
PINNED_KEY="${WEBCOM_LINUX_UPDATE_PUBKEY_HEX:-}"
APPIMAGE_AUDIT="${WEBCOM_LINUX_APPIMAGE_AUDIT_REPORT:-}"
X11_RUNTIME_REPORT="${WEBCOM_LINUX_X11_RUNTIME_REPORT:-}"
WAYLAND_RUNTIME_REPORT="${WEBCOM_LINUX_WAYLAND_RUNTIME_REPORT:-}"
[[ -f "$PACKAGE" && ! -L "$PACKAGE" ]] || { echo "AppImage package not found/unsafe: $PACKAGE" >&2; exit 1; }
[[ "$PACKAGE" == *.AppImage && "$URL" == *.AppImage ]] || { echo "Only a verified AppImage can be published on the Linux Stable channel (no QA tarballs)." >&2; exit 1; }
[[ "$URL" == https://* && "$URL" != *$'\n'* && "$URL" != *$'\r'* && "$URL" != *$'\t'* && "$URL" != *' '* && "$URL" != *'@'* ]] || {
  echo "Specify a public HTTPS package URL without credentials or whitespace." >&2; exit 1; }
[[ -n "$SIGNING_KEY" && -n "$PINNED_KEY" ]] || {
  echo "A public manifest REQUIRES WEBCOM_LINUX_MANIFEST_SIGNING_KEY and WEBCOM_LINUX_UPDATE_PUBKEY_HEX." >&2; exit 1; }
[[ -n "$APPIMAGE_AUDIT" ]] || {
  echo "Stable signing REQUIRES WEBCOM_LINUX_APPIMAGE_AUDIT_REPORT from the extracted release-candidate AppImage audit." >&2; exit 1; }
[[ -n "$X11_RUNTIME_REPORT" && -n "$WAYLAND_RUNTIME_REPORT" ]] || {
  echo "Stable signing REQUIRES exact-AppImage X11 and Wayland native runtime QA reports." >&2; exit 1; }
python3 "$ROOT/scripts/verify-stable-appimage.py" --appimage "$PACKAGE" --audit-report "$APPIMAGE_AUDIT" \
  --x11-runtime-report "$X11_RUNTIME_REPORT" --wayland-runtime-report "$WAYLAND_RUNTIME_REPORT" \
  --expected-pinned-public-key "$PINNED_KEY" --url "$URL" >/dev/null
# Never overwrite previously generated publisher-signed files. An earlier
# manifest/signature pair may already be live or deliberately archived.
# New releases use clean staging output paths, then upload the signature first
# and the manifest last (the two files cannot be atomically published together).
[[ ! -e "$OUT" && ! -L "$OUT" && ! -e "$OUT.sig" && ! -L "$OUT.sig" ]] || {
  echo "Stable manifest output or signature already exists; choose a clean staging path." >&2; exit 1; }
mkdir -p "$(dirname "$OUT")"
TEMP="$(mktemp "$(dirname "$OUT")/.webcom-manifest.XXXXXX")"
trap 'rm -f "$TEMP"' EXIT
HASH="$(sha256sum "$PACKAGE" | awk '{print $1}')"
SIZE="$(stat -c %s "$PACKAGE")"
[[ "$SIZE" -gt 0 && "$SIZE" -le 1073741824 ]] || { echo "Stable package size out of bounds" >&2; exit 1; }
PUBLISHED="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
# Print literal field values with tabs. Untrusted URL contents never enter a
# shell command or printf format string.
{
  printf 'WEBCOM_LINUX_RELEASE\t1\n'
  printf 'version\t3.0.0\n'
  printf 'channel\tstable\n'
  printf 'url\t%s\n' "$URL"
  printf 'sha256\t%s\n' "$HASH"
  printf 'size\t%s\n' "$SIZE"
  printf 'published\t%s\n' "$PUBLISHED"
} > "$TEMP"
python3 "$ROOT/scripts/sign-stable-manifest.py" --manifest "$TEMP" \
  --private-key "$SIGNING_KEY" --expected-public-key "$PINNED_KEY" --signature "$OUT.sig"
# Never replace the live manifest body unless signature creation succeeded.
install -m 0644 "$TEMP" "$OUT"
printf 'Created signed Stable manifest pair:\n %s\n %s\nSHA-256 package: %s\n' "$OUT" "$OUT.sig" "$HASH"
