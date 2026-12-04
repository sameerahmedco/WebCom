# WebCom v3 Latest-71 | Launch readiness and observed validation

**Date:** 2026-11-25  |  **Public binaries:** NOT APPROVED
**Source baseline:** `WebCom-v3-Windows-Linux-Source-Latest-70.zip` (SHA-256 `f3279fdf8edd1b573bd879a6c42a98c468d7ceae1f6407282de5abd630cf7704`)

## Changes implemented

1. Linux Wayland CI installs `qtwayland` in the `aqt` Qt 6.11.3 module selection. Its Weston smoke script now independently configures `QT_PLUGIN_PATH`, `QT_QPA_PLATFORM_PLUGIN_PATH` and `LD_LIBRARY_PATH`, rather than relying on previous CI step exports (which do not persist).
2. A test-only `--check-qt-runtime` mode verifies Qt 6 WebEngine libraries and the QtWayland plugin are present. Regression tests cover missing SDK, missing plugin and valid path layout. **These are SDK checks, not browser launch tests.**
3. Windows one-tab acceptance passes `-RequireWebViewProcess` to `Measure-WebComMemory.ps1`; a memory sample without a live descendant renderer or positive working set fails, even if it is under 300 MiB.
4. Windows acceptance refuses a memory run combined with a skipped runtime test or cross-target execution; stale JSON/CSV evidence is cleared before every attempt.
5. Browser features, profile data models, public v3 versioning and 141 shared cross-platform source files are unchanged.

## Executed here (portable/source checks, not native desktop approval)

| Check | Observed result |
|---|---|
| Windows portable C++/CTest compiled with Linux toolchain | **45/45 passed** |
| Linux portable C++/CTest compiled with Linux toolchain | **57/57 passed** |
| Linux regression Python unittest | **130/130 passed** |
| Root Python source/CI regression unittest | **17/17 passed** |
| Bundled ad-blocker Node tests | **8/8 passed** |
| Linux source preflight | **204/204 passed** |
| Shared file parity | **141/141 passed** |
| Cross-platform feature contracts | **25/25 passed** |
| Wayland SDK negative/present fixture tests | **Passed** |
| Linux native Qt/QtWebEngine CMake configure | **Blocked (Qt6Config.cmake missing)** |
| Windows native MSVC/WebView2 | **Not possible in Linux environment** |
| Signed Windows installer/upgrade, Linux release AppImage, one-tab native RSS, X11/Wayland actual browser launches | **Not verified** |

### Exact native configure blocker

`cmake -S Linux -B ... -G Ninja -DCMAKE_BUILD_TYPE=Release`

Result: `Could not find a package configuration file provided by "Qt6" (requested version 6.10)`; `Qt6Config.cmake` missing. This is a toolchain absence, not an application compilation failure.

## How to obtain native approval

1. Upload this repository root to a **WebCom** repository with GitHub Actions enabled. Do not upload into an unrelated company repository.
2. Run **WebCom dual-platform CI** and inspect the Windows native acceptance reports and the Linux X11/Wayland package reports (including the 300 MiB one-tab smoke check). Treat any failing native step as a blocker.
3. On controlled Windows and Linux signing systems, perform signed installer/AppImage packaging, verified clean-install/upgrade/uninstall, exact artifact signature and hash checks, real-site workloads, and manual release approval.
4. Native acceptance is a prerequisite for calling WebCom publicly ready. This ZIP is **source-only** and contains no approved installer.
