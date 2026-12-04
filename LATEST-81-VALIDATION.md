# WebCom v3 — Latest-81 validation

**Product:** WebCom v3 / `3.0.0`  
**Source snapshot:** Latest-81  
**Release status:** **UNSIGNED SOURCE CANDIDATE; NOT APPROVED FOR PUBLIC BINARY DISTRIBUTION**

## Changes since Latest-80

- Windows browsing history and download-history saving no longer uses predictable `.tmp` files or destructive fallback replacement.
- Windows per-profile generated ad-blocker network rules and site exceptions are written with atomic replacement.
- Windows update downloads now use exclusive, uniquely named staging files; only verified, signed packages replace a previously staged installer, without deleting it first.
- Added 30 portable C++ storage-writer checks and 4 Windows-source contract regression tests; CTest includes the storage-writer checks.
- No feature changes or state-format migrations.

## Tests executed in this Linux environment

| Test | Result | Meaning |
| --- | --- | --- |
| Windows portable GCC CTest | **46/46 passed** | Portable models, **not MSVC/WebView2** |
| Linux portable GCC CTest | **57/57 passed** | Portable models and QA selftests, **not native Qt WebEngine** |
| Windows private-state strict C++ tests | **30/30 passed** | Atomic helper behavior on Linux |
| Windows private-state Clang ASan/UBSan | **30/30 passed** | No detected memory/UB errors in isolated helper test |
| Root Python regressions | **59/59 passed** | Includes four static Windows persistence/staging checks |
| Linux Python regressions | **143/143 passed** | Portable runner/packaging selftests |
| Windows source preflight | **1,098 checks, 0 findings** | Source scan only; cannot compile WebView2 code here |
| Linux source preflight | **227/227 passed** | Source scan |
| Ad-blocker Node tests | **8/8 passed** | Script tests, not live website coverage |
| Shared source parity | **142/142 identical** | Shared portable code identity |
| Host feature contracts | **25/25 passed** | Source contracts, not runtime certification |
| Public-source secret hygiene | **Passed** | Filename / key-format screening |

## Native test blockers

- **Native Windows:** MSVC/Windows SDK/WebView2 runtime and native Windows host unavailable here. The new WinHTTP exclusive file-creation and final `MoveFileExW` paths must still run on Windows; signed installer and real upgrade/rollback tests remain pending.
- **Native Linux:** Configuration attempted with native Qt WebEngine enabled, but **`Qt6Config.cmake` (Qt 6.10+) is missing**; no real native Linux browser could be built. X11, Wayland, DOM, and 300 MiB memory results remain unverified.
- **GitHub native CI:** A WebCom repository and its native workflow results are not connected to this environment.
- **Signing:** No publisher signing identity/keys, signed release artifacts, or public approval were used or produced.

**Source SHA-256 checksums do not substitute for signed binaries or native launch results.**
