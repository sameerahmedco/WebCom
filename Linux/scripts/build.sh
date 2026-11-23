#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
python3 scripts/check-parity.py
cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DWEBCOM_BUILD_APP=ON -DWEBCOM_BUILD_TESTS=ON
cmake --build build --parallel "$(nproc)"
ctest --test-dir build --output-on-failure
"$ROOT/scripts/package-tarball.sh"
printf '\nBuilt: %s\n' "$ROOT/dist/WebCom-v3-Linux-x86_64.tar.gz"
