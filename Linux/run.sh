#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
if [[ -x "$ROOT/build/webcom" ]]; then exec "$ROOT/build/webcom" "$@"; fi
if [[ -x "$ROOT/dist/WebCom/webcom" ]]; then exec "$ROOT/dist/WebCom/webcom" "$@"; fi
echo "WebCom is not built yet. Run ./build.sh first." >&2
exit 1
