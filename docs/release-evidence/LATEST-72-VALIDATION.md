# WebCom v3 Latest-72 | Native acceptance harness reliability

**Status:** cumulative Windows + Linux source candidate, **not approved for public binary distribution**.
**Baseline:** `WebCom-v3-Windows-Linux-Source-Latest-71.zip`; SHA-256 `67baca0c4004eb797901e18dc5647049262ff77f271fab4af04bc2700715c8aa` (verified).
**Version:** public WebCom v3 / semantic `3.0.0` (unchanged).

## Change validated

The Linux real-Qt acceptance harness no longer leaves unconsumed stdout/stderr pipes that can deadlock when Qt WebEngine emits verbose startup diagnostics. Logs go to bounded temporary binary files, avoiding output-pipe back-pressure and safely decoding non-UTF-8 diagnostics. The parser checks all evidence markers (not merely the last bytes) and rejects duplicates and excessive output. No native success evidence was synthesized.

The native runner's no-sandbox policy, exact browser-PID verification, 300 MiB option, one-tab mode and separate normal/private profile acceptance remain in force. Windows browser and portable models are unchanged.

## Tests executed in this environment

| Test | Observed result |
|---|---|
| Latest-71 archive SHA-256 and ZIP integrity | Passed |
| Linux portable C++ / CTest (GCC 14.2.0) | **57/57 passed** |
| Windows portable C++ / CTest (Linux GCC toolchain; not native MSVC) | **45/45 passed** |
| Linux Python regressions | **135/135 passed** |
| Root Python regressions | **17/17 passed** |
| Bundled ad-blocker Node tests | **8/8 passed** |
| Linux source preflight | **210/210 passed** |
| Shared Windows/Linux models | **141/141 matched** |
| Cross-platform feature contracts | **25/25 matched** |
| Public-source credential hygiene | Passed |
| Native Linux Qt/WebEngine CMake configuration | **BLOCKED:** Qt 6.10+ SDK (`Qt6Config.cmake`) absent |
| Windows native MSVC/WebView2 compilation/launch | **NOT RUN:** no Windows host |
| Linux native X11/Wayland / AppImage execution | **NOT RUN:** Qt WebEngine SDK absent |
| Real browser process-tree memory <= 300 MiB | **NOT MEASURED** |
| Signed native installers, clean-install and upgrade acceptance | **NOT APPROVED** |

**Native configure command:**

```bash
cmake -S Linux -B /tmp/webcom-linux-native -G Ninja -DCMAKE_BUILD_TYPE=Release
```

Failure observed: `Could not find a package configuration file provided by "Qt6" (requested version 6.10)`.

## Remaining release actions

Use the existing `.github/workflows/dual-platform.yml` on a WebCom repository with GitHub Actions or equivalent Windows/Linux build runners. Review actual Windows MSVC/WebView2 and Linux Qt/WebEngine X11/Wayland acceptance artifacts; then perform exact signed AppImage/installer, upgrade, uninstall, practical browsing and 300 MiB measurements. Do **not** treat a successful source test or unsigned QA package as public release approval.

The source index `SOURCE-HASHES.sha256` is unsigned and proves only archive self-consistency. Validate the ZIP checksum against a trusted release channel.
