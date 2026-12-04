# WebCom - modern three-dot and profile menus: validation report

## Scope and baseline

- Baseline: cumulative WebCom source snapshot Latest-85. The user reports that the Windows browser now builds and runs on their machine.
- Changes: Chrome-inspired modern **three-dot browser menu** and **separate profile popup** for Windows and Linux desktop hosts. This source-only update leaves the browser engines, profile persistence formats, update code, and existing non-top-level popup styling unchanged.
- The public GitHub README stays feature-first and contains no internal source snapshot numbers. Internal build metadata retains `3.0.0` and `Latest-86` so update/build tooling is not broken.
- The Windows native menu uses the existing `ShowDarkMenu` engine with opt-in style and native owner-drawn tiles; it adds the grouped action list, profile hero, colored local profile chips, zoom row, and a scroll-independent Settings/Help/Exit footer.
- Linux uses the existing Qt host and QMenu/QWidgetAction, with top-right three-dot and avatar controls; compact submenus for Find and edit, Capture and save, and More tools and privacy keep advanced commands accessible without a tall root popup.
- The screenshots were a **visual reference**, not evidence that Chrome's Google account sync/guest accounts are implemented. The second Windows quick tile opens Profiles because its current host does not create an independent extra normal browser window. All action buttons route through existing WebCom handlers.

## Verified in the source/portable environment

| Test | Result | What it establishes |
| --- | --- | --- |
| Windows GCC portable CTest | 47/47 PASS | Existing portable shared model tests; NOT a Win32/WebView2 UI build |
| Linux GCC portable CTest | 57/57 PASS | Existing portable shared model and Linux harness tests; NOT a Qt WebEngine UI build |
| Repository Python unit tests | 88/88 PASS | Includes 13 modern-menu source contracts, source manifest and archive/CI validations |
| Linux Python regression tests | 143/143 PASS | Source and native-harness fixture regressions |
| Windows GCC source preflight | 6,526 checks, no failures | MSVC-oriented source inspection, compiled/run on Linux only |
| Linux source preflight | 240/240 PASS | Linux source-contract checks |
| Shared Windows/Linux source parity | 142/142 identical | Portable model and shared header synchronization |
| Cross-platform host feature contracts | 25/25 PASS | Existing command coverage in both source hosts |
| Bundled ad-blocker JavaScript | 8/8 PASS | Existing bundled JS regression checks |
| Windows source integrity manifest | 256 indexed files, verified | Exact Windows source snapshot, unsigned checksum index |
| Source archive integrity | Verified separately at packaging | Exact `SOURCE-HASHES.sha256`, clean extraction, archive digest, executable permissions |

The final source hash and archive entry counts are provided by `verify-source-hashes.py` and `scripts/package-source.py` after the report and all metadata are finalized.

## Native acceptance not performed

- **Windows MSVC/Win32/WebView2:** the new `dark_menu.cpp` and application UI changes have **NOT** been compiled or launched here. The existing early MSVC compile gate includes them, but actual test on a Windows host is required before replacing a working build.
- **Linux Qt WebEngine:** native CMake configuration fails because the required Qt 6.10+ SDK is not installed (`Qt6Config.cmake` unavailable). The modern Qt menus are **NOT** native-compiled or visually smoke-tested here.
- Windows DPI (100-200%), keyboard focus, screen reader, profile switching, live zoom/scroll, mouse wheel, and monitor clipping need native interactive testing. Manual checklist: `UI-MENUS.md`.
- Actual native memory measurements, signed installers, clean install/upgrade and X11/Wayland release acceptance remain outside this source-only iteration.

## Safe Windows rollout

1. **Keep the currently working WebCom installation/source. Do not overwrite its executable or saved profiles.**
2. Extract the new complete ZIP into its **own folder**.
3. In `WebCom-v3\\Windows`, run `build.cmd` with MSVC warnings-as-errors enabled. The early compile gates should detect native UI errors before the full build.
4. Launch that newly built candidate independently and test both menus with `UI-MENUS.md`.
5. Only replace the previous working executable once the native build and interactive QA pass. If any native error occurs, preserve the old working version and share `Windows\\build-last.log` for a targeted fix.

The changed files were compared with the previous source snapshot; all previous source files were retained. These changes are *not* pushed to the live GitHub repository, which is not exposed through the connected account.
