## Product menu and profile switcher redesign (Latest-86 source snapshot)

- Redesigned the Windows top-right three-dot menu as a charcoal, rounded action panel: blue default-browser banner, three real native quick-action buttons, profile preview with color avatar, grouped browsing and utility actions, zoom controls, and a pinned footer for Settings, Help, and Exit.
- Redesigned the Windows profile popup with a larger local-profile identity card, other saved profiles and color badges, private browsing, creation and management, backups, appearance, and deletion. The existing Win32 command handlers, saved data formats, window/profile ownership, and WebView2 flow remain unchanged.
- Extended only the opted-in top-level Win32 menus via `MenuVisualStyle`/`MenuRowKind`; existing compact popups retain their renderer and behavior. Added native keyboard-accessible buttons and left/right tile navigation, monitor clamping, vertical scrolling, and a fixed utility footer.
- Redesigned Linux Qt top-right menus using QWidgetAction content, a user avatar, a three-dot toolbar button, styled grouped actions, zoom controls and a separate profile chooser. Low-frequency commands use Find and edit, Capture and save, and More tools and privacy submenus so the root popup fits smaller displays. Existing Qt browser operations are reused. Linux saved profiles can be selected and a new profile created with name validation and save rollback; no Google sync integration is implied.
- Honest capability mapping: Windows currently uses one native window per saved profile, so the second quick tile is **Profiles**, not a fake New Window action. Linux supports a separate private window. Neither platform's menu claims Google account sync or a guest-profile system.
- Made Win32's early MSVC compilation gate compile `dark_menu.cpp` as well as the already-gated app source, so strict compiler errors in the new popup renderer fail early.
- Added source contracts and a manual test checklist in `UI-MENUS.md`. Native MSVC/Qt builds and runtime menu interactions must pass on their respective systems before replacing the last known-working executable. This package changes UI source, not an installed browser binary.

## Windows MSVC warning-as-error fix and fail-fast native compile gates (Latest-85 source snapshot)

- Corrected an actual Windows MSVC 19.51 `/W4 /WX` failure reported from Latest-84: `Windows/src/native_ui.inl(217): C4189` because an obsolete `failed` local was declared but never read. Removed only the redundant binding; failed-page layout still uses `tab->failed` in the native page discriminator.
- Updated `webcom_windows_compile_smoke` to compile the real production `src/app.cpp` before the full browser, not just the small MSVC header fixtures. Added `webcom_windows_ui_compile_smoke` to compile the same translation unit with `WEBCOM_TEST_MODE` before the full UI-test harness. Both early targets use the normal `/W4 /WX` policy and production SDK/include paths.
- The Windows wrapper runs these early compiler smoke targets before the expensive complete CMake build. An unsupported `-AllowCompilerWarnings` diagnostic override remains explicitly disallowed for public-release acceptance.
- Added source regression assertions for the specific C4189 failure and the early native compilation wiring. These tests are not substitutes for compiling and running the Windows browser with MSVC.
- The redesigned public-facing GitHub READMEs remain product-first and free from snapshot/version labels; the updater's machine-readable internal version remains unchanged at `3.0.0`.
- **Native status:** The supplied Latest-84 Windows build log demonstrates a real MSVC compilation failure. Latest-85 cannot be labeled native-build-passed until an actual Windows/MSVC rebuild succeeds. Linux Qt native testing is also pending.

## Native Windows build corrections and GitHub homepage redesign (Latest-84 source snapshot)

- Fixed the native MSVC build errors reported in the supplied Windows log: mutability of accessibility label lookup, UTF-8/wide-string permission labels, stale update-command enum, Quick Commands detail conversion, tab-search call signature, Win32 accessibility `LONG`/`DWORD` signedness, multiple invalid multiline C++ string literals, and update-retry variable shadowing under `/WX`.
- Enhanced the C++ Windows source preflight to identify unescaped newlines in quoted string/character literals while allowing comments, raw literals, and numeric separators. An injected malformed-string fixture was rejected as expected.
- Rebuilt the GitHub landing README to present WebCom as a browser application, with feature cards and complete feature categories. Removed release counters and version badges from root, Windows, and Linux READMEs while preserving machine-readable versioning for updates and installers.
- Simplified the user-visible Windows About introduction and Linux browser title. All existing browser capabilities and cross-platform shared models remain unchanged.
- Validation on the source package: portable Windows CTest 47/47, portable Linux CTest 57/57, repository Python 73/73, Linux Python 143/143, ad-blocker JavaScript 8/8, shared source parity 142/142, and host feature contracts 25/25.
- The native Windows build has **not been rerun** on an MSVC host after these fixes, and a native Linux Qt WebEngine build could not run in this environment. Public binary release approval, publisher signing, and installation/upgrade tests remain pending.
- Refreshed `Windows/docs/source-hashes.sha256` to cover all 256 current Windows source files (30 stale hashes and four missing entries were found). A regression test now checks Windows manifest coverage and integrity.
- A WebCom GitHub repository is not available through the connected GitHub account, so the redesigned homepage has been saved in the source package but not pushed live.

## WebCom v3 — Latest-83 (Linux PDF and screenshot export preservation)

- **Atomic Save As for PDFs:** The Linux Qt host now uses the byte-array `QWebEnginePage::printToPdf` callback rather than printing directly to a selected filename. Only a nonempty PDF with a `%PDF-` header is committed; cancelled, failed or closed-tab callbacks do not truncate a previous document. Qt `QPointer` guards prevent invoking a destroyed window/page from asynchronous callbacks.
- **Atomic PNG screenshots:** Viewport captures are encoded to an in-memory PNG via `QBuffer` before saving. Failed capture or write now shows an error instead of claiming success, and an existing screenshot remains intact.
- **Shared Qt export helper:** `Linux/src/safe_user_export.cpp` uses `QSaveFile` with **direct-write fallback disabled**, rejects empty/oversized payloads, non-absolute or missing-parent paths, directories and symlinks, and bounds each export to 64 MiB. It does not delete the selected destination on failure.
- **Native test registration:** Added `webcom_linux_user_export_tests` with Qt-native replacement, failed-path, stale-temporary, symlink and binary-output cases. Linux GitHub native CTest runs it when Qt 6.10+ is available; source-only Python guards cover the wiring in this environment.
- **Test status:** Windows portable CTest **47/47**, Linux portable CTest **57/57**, repository Python **66/66**, Linux Python **143/143**, Windows source preflight **1,099**, Linux source preflight **240**, feature contracts **25/25**, shared portable parity **142/142**, ad-blocker JavaScript **8/8**. Real Qt-native export tests and Windows MSVC/WebView2 acceptance remain unexecuted here because Qt 6.10+ and a Windows runner are unavailable.
- **No new features or version change:** public product name **WebCom v3**, semantic version `3.0.0`. Latest-83 remains an **unsigned source candidate**, not an approved public browser binary.

## WebCom v3 — Latest-82 (safe Reader and support exports on Windows)

- **Prevent existing-file loss:** Windows Reader Mode text, HTML, and Markdown exports, plus recovery and support diagnostics ZIP files, now write to an exclusive same-directory temporary file, flush it, and atomically replace the chosen destination only after the write succeeds. On failure the previous document remains intact.
- **Protect binary data:** The new user-export writer preserves UTF-8 BOMs and arbitrary ZIP bytes, checks a 32 MiB upper bound, and refuses to create directories on behalf of Save As. It uses Win32 `CREATE_NEW`/`FlushFileBuffers`/`MoveFileExW` on Windows and an equivalent exclusive `fsync`/rename path for portable unit tests.
- **Regression protection:** Added native Windows CTest target `webcom_user_export_file_tests` and source contracts ensuring all five exports call the validated writer. Tests exercise existing-file replacement, binary payloads, stale temporary files, invalid directories, failed commits and oversized exports.
- **No new product features or format migrations.** Version remains **WebCom v3 / `3.0.0`**. The portable tests do not establish that the Win32 UI or signed installers work until native acceptance runs.

## WebCom v3 — Latest-81 (source candidate)

- **Windows profile data preservation:** Browser history and download-history records now use `AtomicWritePrivateTextFile`; the previous fixed `.tmp` files and delete-before-rename fallbacks are removed.
- **Per-profile blocker configuration:** Generated network-rule exclusions and `site-config.js` now use the same atomic writer. A failed refresh leaves the prior files intact.
- **Windows update staging:** A verified installer is written to a unique private staging file with `CREATE_NEW`, flushed, checked for expected size/SHA-256/product identity/AuthentiCode publisher, then committed using same-directory `MoveFileExW` with `MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH`. An interrupted download or commit failure no longer deletes the previous verified installer.
- **Regression coverage:** 30 strict C++ checks for private file preservation, 4 source-contract checks for Win32 staging/writers, and inclusion of the portable C++ test in the Windows CTest suite.
- **No new browser features, protocol changes, or format migrations.** The public product remains v3 / `3.0.0`.
- **Native approval remains blocked:** These Windows-specific host paths require MSVC/WebView2 execution; Linux Qt 6.10+ SDK and real Windows signing/installer test environment are unavailable here.

## WebCom v3 — Latest-80 (runtime-session crash recovery and log rotation safety)

- Fixed the Windows/Linux runtime-session marker writer (`Logs/session-state.v1`): it no longer truncates a predictable `.tmp` file or deletes the previous marker if replacement fails. It now uses the shared bounded private atomic-file writer with exclusive temp creation, flush and same-directory replacement.
- Fixed log rotation to atomically replace `runtime.previous.log` instead of deleting the last prior log first. If rotation fails, the current log and existing prior log remain intact, and the append reports failure rather than presenting incomplete evidence.
- Added portable regression checks proving a pre-existing legacy `.tmp` file is untouched, a directory at the session-state target is not removed, failed log rotation preserves both paths, and normal rotation still succeeds. Shared Windows/Linux implementations and tests remain byte-identical.
- All 45 Windows portable and 57 Linux portable CTests passed on Linux. The 20-check runtime regression also passed under Clang ASan/UBSan. Real Windows MSVC/WebView2, native Qt WebEngine, X11/Wayland, memory and signing remain unverified; this is a source candidate only.

## WebCom v3 — Latest-79 (fail-closed update scheduling, retry and recovery metadata)

- Replaced the remaining predictable `update-automation.v1.tmp`, `update-retry.v1.tmp`, and `recovery.v1.tmp` save paths with the same bounded, exclusive temporary-file and atomic-replace helper used for update settings in Latest-78. A failed replacement no longer deletes the previous metadata or a directory at the target path.
- Preserved compatibility with the existing `*.v1` data formats and shared the implementation and tests byte-for-byte between Windows portable models and Linux shared models. On Linux writes use owner-only files, `fsync`, and rename; on native Windows they use exclusive `CREATE_NEW`, `FlushFileBuffers`, and `MoveFileExW` replacement.
- Added portable C++ regressions to confirm legacy temp files are untouched, a destination directory is not destroyed to force a save, and failed attempts clean up newly created temp files. Strict `-Werror` builds were run for the changed models on this Linux host. Updated the Windows source preflight to enforce the safer retry/automation/recovery writer instead of requiring the old predictable `.tmp` implementation.
- No new browser features; public name **WebCom v3**, semantic version `3.0.0`. Source-level validation **does not** approve native Windows/WebView2 or Linux/Qt release binaries, signed installers, or real memory acceptance.

## WebCom v3 — Latest-78 (update-state and consent-data preservation)

- Consolidated the shared Windows/Linux writers for `update-state.v1`, `updates.v1` and `onboarding.v1` behind a bounded, atomic private-file replacement helper. A failed commit **never deletes the previous destination** or a directory found at the target path.
- On Linux, state writes use owner-only `0600` exclusive temporary files, `fsync`, and same-directory `rename`. On Windows they use `CREATE_NEW`, `FlushFileBuffers` and `MoveFileExW(MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH)` to avoid the previous delete-then-rename fallback.
- Added portable C++ regressions that verify a target directory is not deleted on failure and the previous predictable `.tmp` name is never truncated. Added repository contract checks for shared model identity and persistence safety.
- No feature changes or version bump: public naming remains **WebCom v3**, semantic version `3.0.0`. These source/portable checks **do not** constitute native Windows/WebView2 or Linux/Qt acceptance or authorize unsigned installers for public distribution.

## WebCom v3 — Latest-77 (Linux data-integrity and acceptance-profile isolation)

- Replaced Linux history saves with `QSaveFile` atomic commit and disabled direct-write fallback. A failed write/commit no longer triggers deletion of the previously committed history file, and deterministic `.tmp` output filenames are no longer used.
- Added a native Qt `webcom_linux_history_storage_tests` executable, covering successful replacement, separate profile storage and denied writes retaining previously saved history. This is run by the Linux native CTest workflow, **not locally without Qt 6**.
- Required both Linux `--acceptance-smoke` and `--acceptance-normal-smoke` to prove a fresh, owner-only temporary root and all isolated HOME/XDG storage paths; a mere `WEBCOM_ACCEPTANCE_ISOLATED=1` flag is insufficient.
- Added a real native Xvfb negative check to the Linux CI workflow to reject acceptance switches pointing at a normal profile, plus updated Python regression tests and source-contract guards.
- Preserved Windows source, all common models and feature contracts. This remains a source-only release candidate; native builds, actual 300 MiB measurements and signed artifacts have not been approved.

## WebCom v3 — Latest-76 (source candidate; native release approval pending)

- Strengthened the Windows **native packaged browser** acceptance: opening a window and spawning WebView2 processes no longer counts as a successful render. The browser must run JavaScript against a uniquely generated local fixture DOM and atomically return the matching one-time nonce from its isolated QA profile.
- Added a `runtimeSmoke.domJavascriptVerified` requirement to the cross-platform native evidence gate, with positive and adversarial source-level fixture tests for missing and false proof. The existing 300 MiB sustained WebView2 process-tree checks remain mandatory.
- The proof-writing path runs only in the explicitly authorized temporary Windows QA environment and does not expose new functionality in ordinary browsing. Updated native QA and Windows acceptance instructions.
- These changes are tested at the source/portable level here, **not on MSVC/WebView2**. Neither a Windows installer nor a Linux Qt AppImage is approved for public binary distribution.

## WebCom v3 — Latest-75 (source candidate, not native-release approval)

- Fixed the Windows native build staging process to clear the target architecture's previous `dist/WebCom*` and ZIP before compilation, preventing old output from surviving a failed rebuild or lingering in the next bundle. A skipped UI build can no longer inherit a previously compiled UI harness.
- Expanded the native Windows acceptance report to record SHA-256 values for the WebView2 loader, native UI test executable and all six bundled ad-blocker files, not just `WebCom.exe`.
- Expanded the cross-platform native evidence gate to match each critical package file against acceptance, reject duplicate/case-colliding or unsafe ZIP paths, symlinks, unexpected executables, extra extension scripts and secret-like file extensions. Added adversarial test cases for tampered and malformed bundles.
- Moved previous source-acceptance reports into `docs/release-evidence/` so the GitHub root focuses on build, validation and public-release guidance. Previous reports and history are retained.
- This environment can validate portable code but cannot execute native Windows/MSVC or Linux Qt WebEngine; Qt 6.10+ SDK was missing during the Latest-75 native CMake probe. `Latest-75` remains a source snapshot, not a public browser version increase.

## Latest-74: Native cross-platform evidence reconciliation (source-only)

- Added `scripts/verify-native-qa.py`, which reads the actual native Windows acceptance JSON, 10+ WebView2 memory samples, and packaged ZIP, then verifies the executable SHA-256 against the file inside the archive.
- Independently re-audits the Linux QA tarball and requires X11 and Wayland native candidate reports to refer to the same package, executable hash, one normal-profile tab, DOM/JavaScript checks and sustained renderer/memory evidence under 300 MiB.
- Added `native-evidence-summary` GitHub Actions job that runs even when a native platform job fails and uploads an explicitly unsigned, non-publishing QA result.
- Added negative acceptance tests for altered packages, disappearing renderers, inconsistent process identity, missing artifacts, and mismatched CI reports.
- Updated root `VERSION` source snapshot to Latest-74 and documented the blocking dependencies; Windows/Linux browser features remain unchanged.
- **No native Windows or Qt Linux browser launch was performed in this container; no signed installer is approved.**

# WebCom v3 Latest-73 | Renderer-continuity and public launch documentation

**Source-only, cumulative over Latest-72. No public binary approval.**

- Linux native memory acceptance now counts RSS samples only while an actual `webcom` browser host and a `QtWebEngineProcess --type=renderer` coexist; AppImage launchers, GPU helpers and disconnected processes are insufficient. Renderer loss during the sampling window fails the test.
- Exact Linux QA and Stable AppImage signing validation reject missing or inconsistent renderer-continuity evidence, including reports from earlier harness versions. Added adversarial tests for these cases.
- Reorganized the repository README into a public-facing build, validation and release-readiness guide, retaining detailed historical changes in this file.
- Added a reproducible source ZIP packager with indexed-file allowlisting, executable-permission preservation, canonical non-future timestamps, no-clobber output, and regression tests. Root GitHub CI now runs all repository unit tests.
- Native Qt/WebEngine, MSVC/WebView2, X11/Wayland runtime, signed installers and real browser memory measurements remain **unverified**.

---

# WebCom v3 Latest-72 | Native Qt acceptance log reliability

**Source-only release candidate; not a signed public binary.** Cumulative source over Latest-71, retaining Windows and Linux with `3.0.0` unchanged.

- Fixed a native Linux test-harness false-timeout risk: unconsumed `subprocess.PIPE` output could block Qt WebEngine before it produced its acceptance result. Capturing stdout/stderr in temporary binary files prevents pipe back-pressure and handles non-UTF-8 diagnostic bytes safely.
- The runner reads all evidence markers from a bounded 32 MiB log, rejects duplicate and oversized markers, and only includes a short stderr tail on a failed native launch. Successful QA output is not stored in source or distributed files.
- Added log-flood, duplicate-marker, bounded-capture and malformed-UTF8 regression tests, including >64 KiB stdout floods, duplicate markers after noisy output, and bounded capture; added permanent source/CI guards against returning to blocking pipes.
- This environment still lacks the Qt 6.10+ WebEngine SDK, a Windows/MSVC host and publisher signing keys. Native X11/Wayland/WebView2 launch, real memory budget and signed-installer approval are **not** claimed.

---

# WebCom v3 Latest-71 | Native CI dependency and memory-evidence fixes

**Source-only candidate. Native Windows and Linux binaries are not yet certified.**

- Fixed the real-headless-Wayland GitHub runner setup by explicitly installing the
  QtWayland module with Qt 6.11.3 and exporting the installed Qt runtime/plugin
  paths in the Wayland test step. Each CI step starts a fresh shell; the previous
  X11 step's exports were not available to Weston/QtWayland tests.
- Added `Linux/scripts/ci-wayland-smoke.sh --check-qt-runtime` to check for
  Qt 6 WebEngine libraries and a Wayland QPA plugin without claiming a native
  browser launch. The source regression test exercises missing SDK, missing
  Wayland plugin and valid SDK-layout cases.
- Strengthened Windows one-tab acceptance: every memory sample must include
  a live WebView2 process and a positive process-tree working set. A renderer
  that disappears during sampling now fails even when memory use is low.
- Windows acceptance refuses `-MeasureMemory` combined with skipped runtime
  smoke (or a non-native cross-architecture run), and clears stale acceptance
  JSON/CSV before each attempt.
- Windows and Linux cross-platform model files, user-visible features and
  public version **WebCom v3 / 3.0.0** are unchanged.

**Boundary:** This fixes launch-test infrastructure, not a native browser defect.
The GitHub-hosted native Windows/WebView2 and Linux Qt/WebEngine workflows must
actually execute successfully before binaries are approved. Signed installer,
AppImage release, representative memory and clean-install upgrade acceptance
remain release blockers.

See [Latest-71 validation](docs/release-evidence/LATEST-71-VALIDATION.md) for observed local checks.

---

# Latest-70 — Native CI launch gates and sustained browser memory proof

**Source release only; not an approved Windows or Linux browser binary.**

- Windows GitHub CI now runs the real packaged WebView2 startup/UI/memory
  acceptance after the logged MSVC build, with an explicit 300 MiB one-tab
  ceiling and machine-readable evidence.
- Linux CI now runs both X11 (Xvfb) and headless Wayland (Weston) against
  the compiled browser and its audited unsigned tarball. Stable signing
  still requires exact production AppImage acceptance evidence.
- Linux native smoke now re-verifies the WebEngine DOM after a 4.5-second
  renderer observation window; package and Stable signing gates reject
  fewer than 12 RSS samples or a span shorter than 3.5 seconds.
- AppImage PID verification now recognizes a genuine `webcom` child launched
  through the AppImage runtime without accepting arbitrary unrelated PIDs.
- PowerShell acceptance now works whether invoked from Windows PowerShell
  5.1 or `pwsh` 7 by using its own executable path.
- Executed locally: Linux portable 57/57, Windows portable 45/45, Linux
  Python 130/130, root Python 16/16, Linux source 204/204, shared 141/141,
  feature contracts 25/25. **No native Qt, MSVC, signed installer, AppImage,
  real-site 300 MiB, or clean-install native certification was obtained here.**

See [Latest-70 launch gates](docs/release-evidence/LATEST-70-LAUNCH-GATES.md) for exact status and
how to run the native jobs on compatible target hosts.

---

# Latest-69 — Native launch-gate attempt and Linux desktop installer fixes

**No public binary approval.** The actual Linux Qt 6.10+ configure failed because the required Qt development SDK was unavailable; Windows/MSVC and publisher-signing infrastructure were also inaccessible. The native release gates remain pending.

- Fixed Linux user-level upgrade retaining stale bundled blocker files, and protected the installed extension directory against symlink redirection.
- Fixed Linux bundled blocker lookup for nondefault `XDG_DATA_HOME`, preserving priority for application-packaged blocker resources.
- Added executable Linux desktop installer fresh-install/upgrade/negative-path regression tests in the portable test matrix.
- Documented actual native-gate blocker evidence and precise target-machine commands in `LATEST-69-NATIVE-GATE-RESULTS.md`.

## WebCom v3 — Latest-68 (source candidate, not public binary release)

- Added a fail-closed **exact AppImage native execution** gate, re-extracting the
  release candidate, verifying the production Qt binary and pinned update key,
  then running isolated normal-profile DOM/JavaScript and 300 MiB process-tree
  RSS checks against the AppImage itself under X11 or real Wayland.
- Stable Linux manifest signing now requires both matching X11 and Wayland native
  QA reports. Wrong-architecture/QA, stale, mismatched, private-only, no-DOM,
  wrong-key or over-budget evidence cannot enable signing; the compiled public
  key must match the private signer pin before a Stable manifest is created.
- Native smoke runner deletes stale passing reports before starting and writes
  successful evidence atomically; added negative regression tests for both
  sign-off gates. Existing Windows source and cross-platform shared feature
  models are unchanged; product version remains WebCom v3 / 3.0.0.
- This is source-level preparation. The Qt AppImage and Windows signed installer
  **still require native builds, real-world acceptance, and operator approval**.

# WebCom v3 Latest-67 - Safer Linux Downloads and Real Normal-Profile Smoke

Latest-67 is a cumulative Windows + Linux source update over Latest-66, with
**public product branding WebCom v3** and semantic version **3.0.0** unchanged.

- **Download consent:** Linux no longer silently accepts renderer-requested file
  downloads. A synchronous Save dialog shows the download origin, requires a
  chosen destination, rejects pre-existing files/symlinks and unsafe suggested
  filenames, and caps prompts at five per rolling minute to resist drive-by
  download floods. Automatically started Qt save-page operations are rejected;
  the explicit Save page as PDF command remains available. The Windows WebView2
  host's existing engine download prompt remains unchanged.
- **More meaningful Linux acceptance:** New `--acceptance-normal-smoke` runs a
  *normal*, disk-backed Qt WebEngine profile with precisely one tab and a
  48-row JS/DOM fixture. It requires `WEBCOM_ACCEPTANCE_ISOLATED=1` inside
  isolated HOME/XDG paths. The native runner distinguishes normal/private
  evidence and checks that the correct persistent-storage behavior occurred.
- **Packaged candidate memory gate:** Native CI now applies the strict 300 MiB
  sampled process-tree RSS smoke budget to the extracted **normal-profile**
  QA binary instead of an unusually light off-the-record profile. A separate
  private-mode native smoke remains in CI for privacy isolation.
- **Regression tests:** Compiled native-host-independent download policy test,
  adversarial normal-profile acceptance parser/candidate tests and expanded
  Linux source preflight. Shared portable Windows/Linux source remains 141/141
  byte-identical.

**Boundary:** The 48-row local fixture is still not representative browsing.
No native Qt/WebEngine build, Wayland/X11 run, signed Windows installer, real
AppImage or public binary publication was completed in this source environment.
Only a production build and target-system acceptance can approve release.

---

# WebCom v3 Latest-66 — AppImage Package Integrity and Reader Lifecycle

Latest-66 is a cumulative source update based on verified Latest-65. Public
branding remains **WebCom v3** with semantic product version **3.0.0**.

- **Audited Linux AppImage packaging:** explicit `--qa` vs `--release-candidate`
  outputs; clean failure handling; independently re-extracts the completed
  AppImage to verify the exact build executable, launcher, icon, bundled
  blocker, Qt WebEngine subprocess/data and X11/Wayland plugins. A candidate
  requires an actual pinned publisher Ed25519 public key and HTTPS Stable
  endpoint embedded in a native Release build. An AppImage audit is *not*
  native desktop acceptance or public approval.
- **Safer Linux Stable inputs:** offline signing requires a matching completed
  AppImage audit report, rejects `-QA.AppImage`, and rechecks SHA-256/size.
  The offline private key remains out of source and is mandatory.
- **Linux command-line usability:** source ZIP now preserves executable bits on Linux shell entrypoints; `./build.sh` and `./run.sh` can be invoked after extraction with a permission-preserving ZIP tool.
- **Reader Mode lifecycle safety:** asynchronous Qt JavaScript callbacks
  cannot access a destroyed tab/browser, or rewrite a tab after page change.
- **Portable tests:** 21 AppImage-audit and 10 stable-input adversarial tests,
  added to Linux CTest; existing signer tests updated for the new audit gate.

**Release boundary:** This package is source only. Native Qt 6.11+/WebEngine
compile, real AppImage creation/X11/Wayland acceptance, signed Windows MSVC
installer, performance and manual publisher sign-off remain outstanding.

# WebCom v3 Latest-65 — Signed Linux Updates and Public Launch Preparation

Cumulative Windows + Linux source snapshot from Latest-64 (product version **WebCom v3 / 3.0.0**). This is source **not** a public approved binary.

- Added OpenSSL-backed Ed25519 verification of Linux Stable manifests against a **compile-time pinned publisher public key**. The browser downloads `<manifest>.sig`, checks exact manifest bytes before parsing or presenting an update, and rejects missing, invalid or mismatched signatures. An unpinned developer build no longer accepts unsigned Linux Stable feeds.
- Changed Linux update downloads to bounded 256 KiB network buffering, incremental SHA-256 and exact signed-length validation. Untrusted packages are rejected and the temporary file is cancelled; only a verified AppImage is committed to Downloads. This eliminates the previous full-AppImage-in-RAM download path.
- Added an offline manifest signer that refuses mismatched public keys and private keys stored inside the repository. Stable manifest creation now fails closed without key material and refuses QA tarballs. No private signing key is included.
- Added OpenSSL compile/test linkage and Ed25519 native verifier tests, eight offline signer regression tests, source preflight requirements and Linux native CI dependency installation.
- Added a public-source hygiene gate to block accidentally packaged private keys/local release configuration, with CI tests and Git ignore protections.
- Added `PUBLIC-LAUNCH.md` and `GITHUB-RELEASE-DRAFT.md` to separate source readiness from actual signed-installer/AppImage publication. GitHub publishing, signing and native desktop tests remain pending.

---

# WebCom v3 Latest-64 — Exact Packaged Linux QA Acceptance

Cumulative source update from Latest-63, retaining Windows and Linux under the **WebCom v3 / 3.0.0** generation.

- Fixed the Linux Qt smoke test so it reuses the private browser's existing tab instead of creating a second tab. Evidence must now prove `tab_count: 1`, so the sampled memory check actually reflects the one-tab local smoke scenario.
- Added `Linux/scripts/test-release-candidate.py`: re-audits the **exact** unsigned QA tarball, checks the previous audit is fresh, requires the packaged native ELF to match `Linux/build/webcom` by SHA-256, safely extracts only allowlisted resources, verifies extracted files against audited hashes, and executes the **packaged** native browser under X11 or Wayland with real DOM/JavaScript, off-the-record, no-named-storage, and strict sampled RSS evidence.
- The packaged QA gate defaults to a **300 MiB process-tree smoke budget**, fails if no process-tree measurement was obtained, and writes machine-readable release-candidate evidence only after every check passes. Evidence explicitly marks `public_release_approved: false` and `distribution_status: unsigned-qa-only`.
- Expanded Qt-independent adversarial gate tests for altered binaries, stale or swapped audits, hostile archive files, false native results, extra tabs, private-profile writes, and memory evidence spoofing.
- Native Linux CI now runs the X11 smoke on the **packaged** QA binary, preserves the exact tarball and corresponding audit/evidence files as a named unsigned QA artifact, and fails instead of presenting an untested package as accepted.
- Documentation and repository checks updated. Windows source and all shared portable models remain unchanged.

**Status:** Source/portable checks may pass on non-Qt Linux, but the real Qt WebEngine CI, native Wayland desktop validation, representative memory/load testing, Windows MSVC/WebView2 builds and final signed/public promotion remain required. No real native binary is provided in this source package.

# WebCom v3 Latest-63 — Renderer Trust, Profile Lifecycle & Package Integrity

Cumulative source stage built on **Latest-62**. Public product generation is still **WebCom v3**, with machine-readable version **3.0.0** on Windows and Linux.

- **Linux renderer security:** only a real clicked link from a host-owned, successfully loaded WebCom internal document can dispatch `webcom:` commands. Remote pages, scripts, subframes and popup navigation are denied. Added portable C++ trust-policy tests, restrictive CSP, an opaque `about:blank` page base and apostrophe-safe HTML escaping.
- **Qt WebEngine lifecycle:** all tab, split-view and DevTools WebEngine views are explicitly destroyed *before* their owning `QWebEngineProfile` is reset during profile switch and shutdown. DevTools windows are now parented and released correctly. This addresses a concrete potential crash/leak path; native CI is needed to verify runtime behavior.
- **Private-profile boundary:** no normal WebCom data root is initialized for a standalone private window; bookmark/search-provider/recently-closed persistence is blocked in private contexts. Native smoke evidence must match the actual launched PID and rejects a persistent `Profiles` folder.
- **Destructive actions:** internal Clear History and Clear Recently Closed require user confirmation and default to No.
- **Unsigned Linux QA archive:** re-stages from scratch, normalizes inherited setgid directory bits, enforces a nine-file allowlist, validates Linux ELF64 x86_64, desktop launch commands, PNG, Manifest V3 asset links and deterministic owner/timestamps, emits per-file SHA-256. Added 16 adversarial archive tests and an independent two-build/stale-file fixture trial, with matching SHA-256. The fixture binary was removed; it is **not** a distributable browser build.
- **Complete source integrity:** root `SOURCE-HASHES.sha256` verifies every shipped source byte; `verify-source-hashes.py` refuses missing, extra and modified files. Eight adversarial self-tests are included and GitHub Actions now verifies the index. The index is **unsigned**, so compare ZIP digests against a trusted release channel.
- **Regression coverage:** Linux portable GCC, Clang and Clang ASan+UBSan CTest **49/49 each** passed, Linux source-preflight **105/105** passed, root shared parity **141/141**, host contract **25/25**. Windows portable models and source are unchanged from Latest-62; Windows native MSVC acceptance still needs a Windows host.

**Remaining release gates:** genuine native Qt 6.11.3 build, X11/Wayland runtime/GUI tests (including WebCom internal links and hostile-page rejection), real single-tab process-memory assessment, Windows MSVC/WebView2 native build and signed installer acceptance, final package/publisher verification. An unsigned QA archive or source ZIP is not a Stable public release.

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
