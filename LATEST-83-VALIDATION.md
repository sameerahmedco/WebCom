# WebCom v3 — Latest-83 validation

**Product version:** WebCom v3 / `3.0.0`  
**Source baseline:** exact Latest-82 source ZIP, SHA-256 `2d29ea32b5fccb9b5f54e52ac96f7c07534c6b7dde340d4af7558b8eaf3089f8`  
**Distribution:** cumulative, unsigned Windows + Linux **source candidate**; **not** an approved public browser binary.

## Changes

- Added `Linux/src/safe_user_export.{h,cpp}` for bounded (64 MiB) Qt `QSaveFile` commits with direct-write fallback disabled and destination/symlink validation.
- Linux `savePagePdf` now uses the byte-array `printToPdf` callback and checks the `%PDF-` signature; `QPointer` handles page/window teardown before an asynchronous callback.
- Linux `captureViewport` now encodes into an in-memory `QBuffer`, verifies capture success, and uses the same atomic save helper.
- Native Qt `Linux/tests/safe_user_export_tests.cpp` is built and executed by the Linux native CTest workflow, covering successful overwrite, existing-file preservation on failed writes, size limits, non-directories, symlinks and stale temporary files.
- Added four source-contract regressions to `tests/test_linux_user_exports.py` and 13 Linux source preflight checks. All existing Windows/Linux shared code and feature contracts are unchanged.

## Checks executed in this Linux container

| Check | Observed result | Scope |
| --- | --- | --- |
| Windows **portable** CMake build/CTest | **47/47 passed** | Builds portable model tests only; not a native MSVC/WebView2 browser |
| Linux **portable** CMake build/CTest | **57/57 passed** | Builds portable models and source/QA tests; not a Qt WebEngine browser |
| Repository Python unit tests | **66/66 passed** | Includes the four new Linux export source-contract tests |
| Linux Python regression suite | **143/143 passed** | QA/signing/package simulations; no Qt browser |
| Windows source preflight | **1,099 checks passed** | Static C++ source scan; not a Windows compilation |
| Linux source preflight | **240/240 passed** | Includes new export safety wiring checks |
| Cross-platform model parity | **142/142 identical** | Source parity only |
| Cross-platform host-feature contracts | **25/25 passed** | Static feature contracts |
| Ad-blocker Node tests | **8/8 passed** | JavaScript unit tests, not live browser coverage |
| Public-source credential hygiene | **Passed** | Static filename/key scan |

## Native checks not completed

A real `cmake -S Linux -DWEBCOM_BUILD_APP=ON` probe failed because `Qt6Config.cmake` (Qt 6.10+) is absent. The newly added native Qt export tests did **not** run here. Native Windows MSVC/WebView2 compilation, X11/Wayland execution, representative browsing and the 300 MiB target, signed installers, and clean-install/upgrade acceptance also remain unverified. No publisher keys were created or inserted, and no public deployment occurred.

## Verification boundary

A source-file hash index and a verified ZIP check completeness and transfer integrity, not trusted publisher identity or public-release approval. Native Qt and MSVC acceptance must pass on their respective hosts before browser binaries are distributed.
