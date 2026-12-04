# WebCom v3 — Latest-78 validation

**Snapshot:** Latest-78; public generation **WebCom v3**; semantic version `3.0.0`.
**Release decision:** **SOURCE CANDIDATE ONLY — NOT APPROVED FOR PUBLIC BINARY LAUNCH.**

## Changes in this snapshot

1. **Fail-closed update state.** `update-state.v1` and `updates.v1` are written via a common, bounded, private atomic-write helper rather than predictable `.tmp` files and a delete-before-replace fallback.
2. **Consent/onboarding persistence.** `onboarding.v1` uses the same replacement mechanism. Linux uses owner-only O_EXCL/O_NOFOLLOW temporary files, `fsync` and POSIX rename; Windows uses exclusive CREATE_NEW, FlushFileBuffers and MoveFileExW with atomic replacement flags. A failed operation never first deletes the existing state.
3. **Cross-platform regressions.** Added tests for target-directory refusal, preservation of preexisting legacy `.tmp` files, and byte-identical portable helper/model source files. No user-facing feature changes.

## Checks actually executed in this Linux environment

| Check | Result | Scope |
|---|---|---|
| Windows portable GCC CTest | **45/45 passed** | Windows-side portable code compiled on Linux, **not** native MSVC or WebView2 |
| Linux portable GCC CTest | **57/57 passed** | Shared C++ and script regressions, **not** native Qt WebEngine |
| Standalone updated state tests (per platform) | **61/61 update + 14/14 onboarding passed** | Includes failed replacement and legacy `.tmp` preservation |
| Updated Linux state tests under Clang ASan/UBSan | **75/75 checks passed** | Memory/undefined behavior checks for changed models |
| Repository Python tests | **53/53 passed** | Source and release policy checks |
| Linux Python tests | **143/143 passed** | Native runner/package fixture tests; not a real browser |
| Windows source preflight (Linux host) | **1,095 checks / 0 failures** | Source-only assertions, not MSVC |
| Linux host-source preflight | **227/227 passed** | Source policy checks, not Qt compilation |
| Bundled ad-blocker/YouTube Node tests | **8/8 passed** | JavaScript behavior under Node, not live browser ads |
| Shared Windows/Linux models | **142/142 byte-identical** | File parity, not native UI parity |
| Cross-platform feature contracts | **25/25 passed** | Declared host feature source contracts |
| Public-source key/credential hygiene | **Passed** | Basic secret-file scan; not a comprehensive audit |

**Native Linux CMake configure:** **BLOCKED** — Qt 6.10+ SDK not installed; `Qt6Config.cmake` missing. No Qt browser executable or AppImage was built in this environment.

**Native Windows MSVC/WebView2:** **NOT EXECUTED** (Linux-only host). Real X11/Wayland compatibility, 300 MiB browser measurements, publisher signing, clean-install/upgrade, and production approval **remain outstanding**.

## Release requirements still outstanding

Run the repository's native Windows and Linux GitHub Actions jobs on an accessible WebCom repository using real MSVC/WebView2 and Qt 6.10+ WebEngine runners. Verify a packaged browser launches and renders, memory performance with actual websites, X11/Wayland and signed installer/AppImage, then complete clean install/upgrade/uninstall, publishing URL checks, and license/publisher approval. Do not describe this source ZIP or unsigned QA artifacts as public binary release approval.
