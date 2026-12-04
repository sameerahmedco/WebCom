#!/usr/bin/env bash
# GitHub native QA: run the exact unsigned tarball under a headless Weston
# Wayland compositor. A passing smoke is NOT public-release AppImage approval.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
for executable in python3; do
  command -v "$executable" >/dev/null || { echo "Missing Wayland QA dependency: $executable" >&2; exit 1; }
done
# GitHub steps do not inherit shell exports from earlier steps. Resolve the
# same Qt 6 SDK used for CMake, then fail clearly if QtWayland is missing.
QT_ROOT="${WEBCOM_QT_ROOT:-$HOME/Qt/6.11.3/gcc_64}"
if [[ ! -f "$QT_ROOT/lib/libQt6Core.so.6" || ! -f "$QT_ROOT/lib/libQt6WebEngineCore.so.6" ]]; then
  echo "Missing native Qt 6 WebEngine runtime in $QT_ROOT/lib" >&2
  exit 1
fi
wayland_plugins=( "$QT_ROOT"/plugins/platforms/*wayland*.so )
if [[ ! -f "${wayland_plugins[0]}" ]]; then
  echo "Missing QtWayland platform plugin in $QT_ROOT/plugins/platforms" >&2
  exit 1
fi
export QT_PLUGIN_PATH="$QT_ROOT/plugins${QT_PLUGIN_PATH:+:$QT_PLUGIN_PATH}"
export QT_QPA_PLATFORM_PLUGIN_PATH="$QT_ROOT/plugins/platforms"
export LD_LIBRARY_PATH="$QT_ROOT/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
# Selftest mode only proves SDK selection, NOT native runtime acceptance.
if [[ "${1:-}" == '--check-qt-runtime' ]]; then
  printf 'Qt 6 WebEngine + QtWayland runtime located at %s\n' "$QT_ROOT"
  exit 0
fi
if [[ $# -gt 0 ]]; then
  echo 'Unsupported Wayland QA argument' >&2
  exit 2
fi
command -v weston >/dev/null || { echo 'Missing Wayland QA dependency: weston' >&2; exit 1; }
RUNTIME="$(mktemp -d -t webcom-wayland-XXXXXX)"
chmod 700 "$RUNTIME"
export XDG_RUNTIME_DIR="$RUNTIME" WAYLAND_DISPLAY=webcom-ci
export LIBGL_ALWAYS_SOFTWARE=1
WESTON_PID=""
cleanup() {
  if [[ -n "$WESTON_PID" ]]; then
    kill "$WESTON_PID" 2>/dev/null || true
    wait "$WESTON_PID" 2>/dev/null || true
  fi
  rm -rf "$RUNTIME"
}
trap cleanup EXIT
weston --backend=headless-backend.so --socket="$WAYLAND_DISPLAY" --idle-time=0 --no-config > "$ROOT/native-wayland-compositor.log" 2>&1 &
WESTON_PID="$!"
for i in $(seq 1 60); do
  [[ -S "$RUNTIME/$WAYLAND_DISPLAY" ]] && break
  if ! kill -0 "$WESTON_PID" 2>/dev/null; then
    echo 'Wayland compositor exited before creating its socket' >&2
    cat "$ROOT/native-wayland-compositor.log" >&2
    exit 1
  fi
  sleep 0.25
done
if [[ ! -S "$RUNTIME/$WAYLAND_DISPLAY" ]]; then
  echo 'Wayland compositor did not create a socket' >&2
  cat "$ROOT/native-wayland-compositor.log" >&2
  exit 1
fi
python3 "$ROOT/scripts/test-native-acceptance.py" \
  --binary "$ROOT/build/webcom" --platform wayland --mode normal \
  --memory-budget-mib 300 --report "$ROOT/native-acceptance-wayland.json"
python3 "$ROOT/scripts/test-release-candidate.py" \
  --archive "$ROOT/dist/WebCom-v3-Linux-x86_64.tar.gz" \
  --expected-binary "$ROOT/build/webcom" \
  --audit-report "$ROOT/dist/linux-tarball-audit.json" \
  --platform wayland --smoke-mode normal --memory-budget-mib 300 \
  --report "$ROOT/native-release-candidate-wayland.json"
