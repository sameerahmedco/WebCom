# WebCom v3 — Latest-79 validation

**Product version:** WebCom v3 (`3.0.0`). **Snapshot:** Latest-79.  
**Decision:** SOURCE CANDIDATE ONLY — NOT APPROVED FOR PUBLIC INSTALLER DISTRIBUTION.

## Changes from Latest-78

- `update-automation.v1` and `update-retry.v1` now save through the existing bounded, private `AtomicWritePrivateTextFile` helper instead of a predictable `.tmp` file and delete-before-retry fallback.
- Recovery metadata (`Updates/recovery/recovery.v1`) now uses the same atomic writer. The preserved installer is still Authenticode/SHA-256 checked by the native Windows update path before being offered for rollback; source-level tests do not replace that check.
- Windows/Linux shared model implementations and tests stay byte-identical. Existing v1 on-disk formats are unchanged.
- New regressions verify a legacy temporary file is not overwritten, a directory destination is never deleted to force a replacement, and failed writes do not leak newly created temporary files.
- Windows source preflight now enforces the new atomic update metadata save paths rather than requiring the retired `.tmp` pattern.

## Checks actually performed on this Linux host

| Check | Result | Scope |
| --- | --- | --- |
| Windows portable GCC CTest | **45/45 passed** | Windows portable source on Linux; **not** native MSVC/WebView2 |
| Linux portable GCC CTest | **57/57 passed** | Shared C++ models and scripts; **not** native Qt/WebEngine |
| Updated C++ persistence tests | **21 automation + 22 retry + 21 recovery passed on each platform** | Strict GCC `-Werror`; fake file paths, not Windows OS/runtime |
| Updated Linux models under Clang ASan/UBSan | **64/64 checks passed** | Changed portable C++ models |
| Windows source preflight | **1,098 checks, 0 failures** | Source-only |
| Linux source preflight | **227/227 passed** | Source-only |
| Repository Python tests | **54/54 passed** | Policy and source checks |
| Linux Python tests | **143/143 passed** | Fixture tests; a synthetic smoke test initially timed out under concurrent compilation and passed on rerun without contention |
| Ad-blocker Node tests | **8/8 passed** | JavaScript tests; not real-world website behavior |
| Shared source/test parity | **142/142 byte-identical** | Model parity only |
| Host feature contracts | **25/25 passed** | Source declarations only |
| Public-source key/credential scan | **Passed** | Basic artifact hygiene guard |

**Native Linux:** CMake configuration with `WEBCOM_BUILD_APP=ON` failed because the Qt 6.10+ development SDK (`Qt6Config.cmake`) is absent. No native Qt executable, AppImage, or X11/Wayland run occurred.  
**Native Windows:** Not performed on this Linux host. No actual MSVC/WebView2 browser, signed installer, install/upgrade, or 300 MiB real-browsing acceptance was tested.

## Release blockers

Run actual native Windows and Linux CI on compatible build runners, including X11 and Wayland, live WebView2/Qt WebEngine rendering, memory sampling, signed binary verification, clean install and upgrade testing, and a final public-release authorization. The unsigned source index and ZIP checksum prove packaging consistency only; they are not publisher signatures.
