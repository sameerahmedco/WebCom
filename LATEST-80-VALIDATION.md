# WebCom v3 — Latest-80 validation

**Product:** WebCom v3 / `3.0.0`  
**Source snapshot:** Latest-80  
**Approval:** **SOURCE CANDIDATE ONLY; PUBLIC BINARY RELEASE BLOCKED**

## Changes from Latest-79

- Replaced the unsafe predictable `Logs/session-state.v1.tmp` writer and delete-before-rename fallback with the shared atomic state writer on both platforms.
- Reworked `runtime.log` → `runtime.previous.log` rotation to preserve old evidence if replacement fails, without deleting the previous log first.
- Added tests for legacy temp-file preservation, non-file destinations, failed and successful log rotations.
- Kept all on-disk marker and log formats unchanged; no browser features were introduced.

## Executed checks (Linux host)

| Check | Result | Limits |
| --- | --- | --- |
| Windows portable CTest | **45/45 passed** | GCC/Linux host; **not native Windows MSVC/WebView2** |
| Linux portable CTest | **57/57 passed** | Portable models/scripts; **not native Qt WebEngine** |
| Runtime-log C++ tests | **20/20 passed** | GCC `-Werror` direct build, both platforms share source |
| Runtime-log Clang ASan/UBSan | **20/20 passed** | Linux process; not MSVC or Qt |
| Repository Python tests | **55 passed** | Source/CI contract tests |
| Linux Python regressions | **143 passed** | Synthetic/native-runner selftests, not native browser runtime |
| Windows source preflight | **1,098 checks passed** | Linux-host source scan, not Windows compiler |
| Linux source preflight | **227/227 passed** | Source-only |
| Ad-blocker JS unit tests | **8/8 passed** | Node.js, not real website coverage |
| Shared portable parity | **142/142 matching** | Source identity, not native feature parity |
| Cross-platform feature contracts | **25/25 passed** | Source-declared contracts |
| Public-source secret guard | **Passed** | Basic filename/key-content screening |

## Native gate attempts and outstanding requirements

- **Linux Qt:** Native CMake configuration failed because `Qt6Config.cmake` for Qt 6.10+ is not installed in this environment. No real Qt browser executable was created, and no X11/Wayland or 300 MiB browser measurement was run.
- **Windows WebView2:** Windows MSVC/WebView2 toolchain and Windows runtime unavailable; native build, signed installer, launch/JS check and upgrades not tested.
- **Signing/approval:** Publisher keys, signed installers, public update endpoints, clean install/upgrade/uninstall tests and final release authorization remain missing.
- **Native CI:** WebCom GitHub repository is not accessible to the connected GitHub account here; existing target-platform workflows have not been run.

**This is an unsigned source package.** File checksums confirm archive consistency, not publisher authenticity or runtime suitability. Do not present it as a production-ready installer.
