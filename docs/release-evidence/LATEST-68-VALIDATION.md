# WebCom v3 | Latest-68 source validation

**Product:** WebCom v3 / `3.0.0` | **Source package:** cumulative Windows + Linux.
**Status:** source candidate only. No public Linux or Windows binary is approved.

## Tests actually executed (Linux container)

| Verification | Observed result |
|---|---|
| Previous Latest-67 source archive SHA-256 | Passed independent `.zip.sha256` check |
| Linux GCC portable CMake + CTest | **56/56 passed** (`WEBCOM_BUILD_APP=OFF`) |
| Windows portable models compiled on Linux with GCC + CTest | **45/45 passed** (`WEBCOM_BUILD_APP=OFF`) |
| Linux Python script/unit tests | **120/120 passed** |
| Root Python regression tests | **12/12 passed** |
| Bundled ad-blocker/YouTube Node tests | **8/8 passed** |
| Linux host source preflight | **202/202 passed** |
| Windows/Linux byte-identical shared source/test models | **141/141 passed** |
| Cross-platform native-host feature contract | **25/25 passed** |
| Public source credential guard, root quick validation | Passed |
| New exact-AppImage QA and Stable publication negative tests | Included in passing Python + CTest runs |

## Native build probe: blocked by missing dependency

Ran an actual native Linux CMake configure with
`WEBCOM_BUILD_APP=ON` and `WEBCOM_BUILD_TESTS=OFF`.
The command stopped at `find_package(Qt6 6.10)` because the Qt6 C++ SDK
(`Qt6Config.cmake` / Qt WebEngine) is **not installed in this container**.
No native Qt browser binary, X11 or Wayland AppImage runtime proof, signed
Windows installer or fresh-install acceptance was produced in this session.
Windows portable GCC tests are **not** Windows MSVC/WebView2 native builds.

## Latest-68 gate behavior

- `Linux/scripts/test-appimage-runtime.py` independently re-extracts and audits
  the final release-candidate AppImage, binds the expected compiled ELF and
  publisher key, then requires the normal-profile Qt DOM/JavaScript smoke and
  strict sampled 300 MiB RSS check on X11 **or** Wayland.
- Stable Linux manifest generation now requires **both** QA reports for the
  same exact AppImage and binary, matching the compiled public update key to
  the offline signer. QA-only packages, mismatched/tampered/over-budget reports,
  and accidental overwrites of an existing signed manifest are rejected.
- Stale passing native smoke evidence is removed before retry, while passing
  reports are written atomically.

## Not established by these tests

Actual X11/Wayland Qt WebEngine window behavior, browser download dialogs,
representative multi-tab site memory use, AppImage FUSE availability, profile
switching, signed Windows install/upgrade/uninstall, publisher approval,
external security review, or end-user distribution. The 300 MiB gate applies
only to a small local DOM smoke fixture, not real sites or an advertised
per-tab memory guarantee. Source SHA-256 index is **unsigned** and requires an
independently trusted archive checksum before use.
