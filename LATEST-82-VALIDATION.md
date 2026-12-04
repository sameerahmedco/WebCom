# WebCom v3 — Latest-82 validation

**Product version:** WebCom v3 / `3.0.0`  
**Base:** verified Latest-81 source archive (`0b4a9a73c93007e403e71506fd75e97f03c3698972ef2540e047aec6f966e2c7`)  
**Status:** UNSIGNED SOURCE CANDIDATE. Not approved for public binary distribution.

## Changes

Windows Reader Mode TXT, HTML and Markdown exports, and the recovery/support diagnostics ZIP exporters, now use `SaveUserExportAtomically` rather than truncating and deleting the selected path. The helper stages writes exclusively in the chosen directory, flushes them and atomically replaces the target on success. It has a 32 MiB bound, does not create missing directories, and preserves binary payload bytes.

The change has no user-facing new features, data-format migrations or new update protocols.

## Executed in this Linux environment

| Check | Observed result | Scope |
| --- | --- | --- |
| Windows **portable** CTest | **47/47 passed** | Includes new user-export tests; does NOT build Win32 app |
| Windows C++ source preflight | **1,099 checks; no findings** | Static source scan, not native MSVC |
| New export-writer tests (portable) | **46/46 passed** | Existing-target, binary bytes, failed replacement, stale temp, invalid paths, size cap |
| Export-writer tests under Clang ASan/UBSan | **46/46 passed** | Portable implementation on Linux |
| Linux **portable** CTest | **57/57 passed** | Shared core and QA selftests; no native Qt browser |
| Repository Python | **62/62 passed** | Includes all-five-export source wiring contract |
| Ad blocker Node tests | **8/8 passed** | Script tests, not live YouTube coverage |
| Linux source preflight | **227/227 passed** | Static/source checks |
| Shared model parity | **142/142 identical** | Shared Windows/Linux portable files |
| Host feature contracts | **25/25 passed** | Source contracts only |
| Public-source key hygiene | **Passed** | Filename/key-format scan |

## Native release blockers

- Linux native CMake configuration was attempted: **blocked** because Qt 6.10+ (`Qt6Config.cmake`) is unavailable here. No Qt WebEngine application launched.
- Windows Win32/MSVC/WebView2 build and UI Save As behavior were **not** executed in this environment. The new Windows-specific calls remain pending native CI.
- X11 and Wayland runtime checks, real 300 MiB browsing memory measurements, signed installer and AppImage verification, clean-install and upgrade tests, license and publisher approval remain **pending**.
- The source checksum index and ZIP integrity checks are not a digital signature or release approval.

Latest-82 may be published as an accurately labeled source candidate where licensing permits; it must not be presented as tested public installers.
