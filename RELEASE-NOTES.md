# WebCom v3 Latest-62 — Native Linux Acceptance & Privacy Hardening

Cumulative source update built directly on the verified Latest-61 archive. Public product generation remains **WebCom v3**, with semantic version **3.0.0** on both platforms.

- Added a real Linux `--acceptance-smoke` mode that drives **BrowserWindow + Qt WebEngine**, waits for a rendered DOM, executes JavaScript and validates `QWebEngineProfile::isOffTheRecord()`. It exits non-zero on render/JS timeout and emits a machine-readable evidence marker rather than equating startup with success.
- Added `Linux/scripts/test-native-acceptance.py` with isolated temporary HOME/XDG storage, fail-closed proof validation, real X11/Wayland mode selection, optional process-tree RSS ceiling and JSON test evidence. It refuses the `--no-sandbox` shortcuts.
- Root GitHub Actions native Linux job now runs a real X11/Xvfb browser smoke after the pinned Qt 6.11.3 C++ build and CTest. Evidence is uploaded; the job fails if Qt fails to render/execute JS.
- Fixed private Linux window storage boundaries: private mode no longer loads normal saved WebCom state or configures disk-backed cache, persistent cookies, permission storage, or disk-backed profiles. Normal profile behavior is preserved.
- Bounded same-user Linux single-instance IPC launch input to 64 KiB and 16 URLs (each <=8192 characters) before parsing/forwarding, and restricted external launches to HTTP/HTTPS (not privileged `webcom:action` routes).
- Added deterministic unsigned Linux QA tarball packaging and a fail-closed archive audit for path traversal, symlinks, missing assets, non-executable binary, malformed Manifest V3 metadata and accidentally bundled secrets/build files.
- Added Qt-independent negative tests for native-evidence parsing and archive auditing, registered in portable CTest; stronger source-preflight checks cover the new privacy/acceptance contracts.

**Release boundary:** Source and portable test validation is not a native-binary release approval. Real Qt 6.11.3/WebEngine compile, X11 runtime smoke, manual Wayland/desktop/UI tests, memory target, Windows MSVC/WebView2 release acceptance and signing still have to pass on the exact public candidates before publishing Stable binaries.

# WebCom v3 Latest-61 — History, Recovery & Data Portability Parity

Latest-61 is cumulative over Latest-60 and Latest-59.

- Linux now has a native **History manager** with title/URL search, open/delete per row, delete-visible-matches, whole-host cleanup, Last hour / 24 hours / 7 days / 4 weeks / All time cleanup, and a separate Recently Closed tab with reopen/remove/clear controls. All filtering/deletion uses the byte-identical shared `history_model` already used by Windows.
- Latest-60 bookmark/data-portability work is preserved: Linux now has a native bookmark manager with search, edit, move/delete, nested folder create/rename/remove, standard Netscape bookmark HTML import/export, and first-run import guidance. Windows and Linux share the new `MergeImportedBookmarks` helper for duplicate-safe bounded imports.
- Bookmark import keeps existing URLs, ignores duplicate imported URLs, preserves nested folders, caps profiles at 100 bookmarks, and groups merged metadata deterministically by folder/title.
- Root native-host parity now covers **25** feature areas, adding full bookmark-manager/data-portability and history-manager controls.
- Linux host source-preflight now contains **53** checks covering bookmark/history manager actions in addition to launch/recovery/desktop invariants.
- Windows source-preflight is **1,094/1,094** and permanently requires the shared bookmark merge API plus Windows import wiring.

## Latest-59 — Linux launch, recovery & desktop parity

- Linux `%U` desktop launches now open validated HTTP/HTTPS addresses instead of ignoring them. `--private` is supported from the desktop action and normal URL-handler launches are forwarded to the existing WebCom window.
- Added a fail-closed normal-instance boundary: `QLockFile` owns profile-data writer access and a `QLocalServer` with `UserAccessOption` forwards later launches. If the lock is owned but IPC cannot reach that process, WebCom refuses to create a second normal writer.
- Wired the shared onboarding/runtime-log/reliability models into the Linux native host. First run exposes Welcome; an unclean previous process exposes Recovery & Reliability; Diagnostics can explicitly export a local privacy-safe recovery report with bounded URL-redacted runtime logs.
- Added explicit Linux default-browser setup through `xdg-settings` plus verification. Desktop installation itself never changes the user's default browser. The desktop entry now includes a New Private Window action and stable desktop identity metadata.
- Added `Linux/scripts/test-host-source.py` as a Qt-independent CTest source gate. The cross-platform host contract now covers **23** major feature areas, including onboarding, recovery, diagnostics, default-browser setup, external URL handling and single-instance behavior.

# WebCom v3 Latest-58 — Cross-platform productivity & parity hardening

Latest-58 builds on the Windows + Linux repository introduced in Latest-57.

- Linux now exposes browser-quality tab search (`Ctrl+Shift+A`) with title/URL/workspace filtering and direct tab activation.
- Linux now supports `Ctrl+Shift+T` reopen-closed-tab recovery using the shared Recently Closed format, including workspace/group/pin/keep-awake metadata.
- Linux tab context menus now expose Duplicate, Pin/Unpin, Keep awake/Allow sleep, Mute/Unmute, Move to workspace, Close other tabs and Close tabs to the right. Pinned tabs are protected during bulk close actions.
- Windows gained matching **Close other tabs** and **Close tabs to the right** context actions; pinned/downloading tabs are protected by the Windows bulk-close path.
- Linux adds `Ctrl+L` omnibox focus, Find in page, zoom in/out/reset and Save page as PDF, closing several remaining native-host UX parity gaps.
- Added `host-feature-contract.json` + `check-host-parity.py`: CI now checks 17 major feature contracts against both native hosts rather than relying only on documentation claims.
- Added `sync-shared.py`: Windows remains the authoritative portable-model source snapshot and Linux/shared can be synchronized deterministically with an explicit `--write`; dry-run mode fails on drift.
- Added `validate-repo.py`: one root command runs shared parity, host parity and portable Windows/Linux CMake + CTest validation.
- Fixed the ad-blocker preference regression test so bundled extension assets are located relative to the test source rather than the old working-directory layout; the fix is synchronized byte-for-byte into Linux/shared.
- Windows source-preflight adds permanent guards for the new close-other/close-right actions and for preserving pinned/downloading tabs.

The native Linux Qt WebEngine executable still requires the Qt 6.11.3 CI/native desktop acceptance gate before binary publication.
