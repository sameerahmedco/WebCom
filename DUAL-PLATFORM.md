# WebCom v3 dual-platform architecture

**Latest-82 release-safety note:** Windows Reader and support ZIP exports use complete-or-no-change saves; failed writes cannot delete a previous document. Portable CTest coverage is available, but native Windows acceptance is still mandatory.


## Native AppImage acceptance under X11 and Wayland

The Linux Stable signer now **fails closed without both** real-desktop normal-profile
AppImage runtime reports. These are deliberately separate from the source, QA
`.tar.gz` and extracted-AppImage audits. Both reports must identify the **same
final AppImage SHA-256, compiled executable hash, pinned update key**, show
actual Qt WebEngine DOM/JavaScript execution in one normal isolated tab and
record a sampled process-tree RSS of at most 300 MiB. A local 48-row fixture
is only a smoke baseline, **not** representative site performance evidence.

After building a Qt 6.11+ `Release` binary with the real publisher Ed25519
**public** key and Stable HTTPS URL, packaging `--release-candidate` and
reviewing its extracted-AppImage audit, run on a **real desktop**:

```bash
# From repository root, on an X11/Xvfb host with working AppImage runtime/FUSE:
xvfb-run -a python3 Linux/scripts/test-appimage-runtime.py \
  --appimage Linux/dist/WebCom-v3-Linux-x86_64.AppImage \
  --expected-binary Linux/build/webcom --source-root Linux \
  --cmake-cache Linux/build/CMakeCache.txt \
  --audit-report Linux/dist/WebCom-v3-Linux-x86_64-audit.json \
  --platform xcb --memory-budget-mib 300 \
  --report Linux/dist/appimage-native-x11.json

# Inside a real, working Wayland compositor session (not Xvfb):
python3 Linux/scripts/test-appimage-runtime.py \
  --appimage Linux/dist/WebCom-v3-Linux-x86_64.AppImage \
  --expected-binary Linux/build/webcom --source-root Linux \
  --cmake-cache Linux/build/CMakeCache.txt \
  --audit-report Linux/dist/WebCom-v3-Linux-x86_64-audit.json \
  --platform wayland --memory-budget-mib 300 \
  --report Linux/dist/appimage-native-wayland.json
```

Before **offline** manifest signing, set
`WEBCOM_LINUX_X11_RUNTIME_REPORT=...`,
`WEBCOM_LINUX_WAYLAND_RUNTIME_REPORT=...` and the existing
`WEBCOM_LINUX_APPIMAGE_AUDIT_REPORT=...`. The signer rejects absent, stale,
private-only, oversized or wrong-artifact evidence. On any failed run the
runner deletes its previous report instead of leaving stale success JSON.
These JSON reports are operator-controlled **QA evidence**, not cryptographic
attestations or public-release approval. Human review, full feature/installer
acceptance, realistic browsing measurements and security/privacy checks remain
necessary before publishing the signed manifest.

## Latest-67 Linux download and acceptance boundaries

A user-chosen file path is required for Linux webpage downloads, matching the
Windows engine-driven download confirmation flow rather than permitting silent
writes. Native Linux QA now has independent private-mode and normal-mode
proofs: the packaged normal-profile binary is used for the one-tab sampled
memory gate, with source-level checks verifying this CI wiring. The normal
mode is isolated from real user profiles by an explicit QA-only environment
flag and temporary HOME/XDG directories. These changes do not touch any of
Windows's 253 source files or the 141 shared portable model/test peers.


Latest-63 continues the Latest-62 dual-platform repository and hardens Linux renderer-to-browser trust, WebEngine profile lifecycle, private-window storage and reproducible Linux QA artifacts without changing Windows or mirrored portable models:

```text
WebCom-v3/
├── Windows/
└── Linux/
```

## Latest-66 AppImage and Reader safety

Linux now distinguishes explicitly named QA AppImages from release candidates.
The builder audits its AppDir and the independently extracted final AppImage,
requiring bundled Qt WebEngine resources and X11/Wayland plugins. Release
candidates additionally require a pinned Ed25519 key/HTTPS update origin baked
into the compiled browser, and the Stable signing entrypoint requires a
package-matching candidate audit. Reader Mode guards asynchronous callbacks
against destroyed or navigated WebEngine pages. These changes are Linux-host
and release-tooling specific; Windows source and all 141 mirrored portable
model/test files remain unchanged.

## Latest-65 public-launch readiness

Linux Stable update manifests now have Ed25519 publisher authenticity through a compile-time pinned public key and a detached `.sig`, in addition to HTTPS and package SHA-256/size validation. Package downloads stream to an atomic file with bounded network buffering rather than consuming an entire AppImage in memory. Signing the manifest is a separate offline operator step; native builds, licensing, signing, AppImage deployment and real desktop QA are still required before public binaries. See [PUBLIC-LAUNCH.md](PUBLIC-LAUNCH.md).

## Windows

`Windows/` is the cumulative Latest-61 Win32 + WebView2 codebase, including all release/signing/update/rollback/publication tooling, shared bookmark-import policy and the MSVC regression guards derived from real user build logs.

## Linux

`Linux/` is a native C++20 Qt 6.11+ WebEngine host using a Chromium-based multi-process engine and Qt's per-profile persistent storage, cookies, permissions, downloads, request interception and Manifest V3 extension manager.

## Latest-63 renderer trust and profile lifecycle

The Qt Linux browser now explicitly distinguishes host-owned internal HTML from remote content. Only a real clicked link in a successfully loaded WebCom internal document can invoke a `webcom:` internal route; remote pages, scripts, subframes and popups cannot request browser-owned actions. Internal chrome pages now use `about:blank` instead of a network-looking base URL, have restrictive Content Security Policy and escape apostrophes in dynamic HTML attributes.

On profile switch and window destruction, WebCom now deletes tab/Reader/DevTools/split renderers before deleting or replacing their shared `QWebEngineProfile`. Private windows avoid initializing the normal application data root and cannot save normal bookmarks, search preferences or Recently Closed state; persistent deletion actions require confirmation.

Linux QA packaging now starts with a clean destination and enforces exact payload contents, deterministic permissions/metadata, ELF64 x86_64 identity, desktop entry command integrity, MV3 asset references, and per-file SHA-256 evidence. Adversarial tests and a two-run fixture package comparison confirm the build-stage audit; the fixture itself is **not** distributed.

## Latest-62 Linux native acceptance and privacy

The Linux host exposes `--acceptance-smoke`: an off-the-record WebCom window loads local HTML in the actual Qt WebEngine renderer, evaluates JavaScript, validates the private profile and prints machine-readable evidence. `Linux/scripts/test-native-acceptance.py` isolates HOME/XDG data, enforces the evidence contract, measures sampled process-tree RSS and rejects sandbox bypasses. The pinned Qt CI builds the native host and executes the smoke under X11/Xvfb; Wayland real-compositor acceptance remains required before release.

Private Linux windows no longer load the normal profile's saved metadata or create disk-backed Qt profile stores. Normal profile URL-forwarding messages are bounded by size and count. QA tar packaging now includes an archive structural audit; these artifacts are unsigned and are not public releases.

## Shared model parity

Linux carries byte-identical copies of the portable Windows v3 feature models and tests under `Linux/shared`. `Linux/scripts/check-parity.py` compares those files to `Windows/src` and `Windows/tests` and fails on drift.

That shared contract covers the portable formats/logic for state, profiles, bookmarks, sessions, Recently Closed, search providers, privacy ranges, ad-blocker exceptions, profile backup/restore, update/recovery models, diagnostics and related browser behavior.

## Native-host parity

The Linux host exposes the same WebCom-owned product areas: tabs, omnibox/New Tab, profiles/private browsing, workspaces/vertical tabs, history/bookmarks/sessions/recovery, search choice, extensions/ad blocker, downloads, privacy, Reader, split view, capture, DevTools, site-info/security, diagnostics and backup/restore.

The two embedded engines do not expose identical private APIs. WebCom does not fake parity where the host engine lacks an equivalent API: Qt WebEngine does not expose WebView2's saved-password/autofill host preference switches or its time-ranged browsing-data clear API. Linux keeps the same privacy surfaces and shared metadata formats while password values remain engine-owned and Qt cookie/cache clearing is profile-wide.

## Validation

- Windows portable CTest: 45/45
- Windows source-preflight: 1,094/1,094
- Linux GCC portable/parity CTest: 46/46
- Linux Clang portable/parity CTest: 46/46
- Linux ASan+UBSan portable/parity CTest: 46/46
- Bundled ad blocker / YouTube tests: 8/8
- Shared model/test parity: 141 files byte-identical
- Linux host source-preflight: 53/53
- Native-host feature contract: 25/25

The native Qt WebEngine executable still requires a Linux environment with Qt 6.10+ (recommended 6.11/6.12) to compile and run. CI includes a Qt 6.11.3 native Linux build job.

## Linux update channel

The Linux host now implements an explicit Stable update check rather than a placeholder. It validates a Linux-specific HTTPS release manifest, package HTTPS URL, semantic version, SHA-256 and byte count; downloaded packages are kept only after size/hash verification. Installation remains manual. Windows continues to use its Authenticode-signed installer/manifest chain; Linux package signing follows the chosen distribution/AppImage signing mechanism, so the trust primitive is platform-specific even though the WebCom behavior is fail-closed on both.

## Host feature contract

`host-feature-contract.json` + `check-host-parity.py` verify that both native hosts expose key product areas such as tab search/reopen/duplicate/pin/keep-awake/mute/workspace movement/bulk close, find-in-page, zoom, PDF/print, Reader, split view, Privacy, backup, extensions and updates. This complements byte-identical portable-model parity rather than replacing it.

## Shared-model synchronization

`sync-shared.py` treats `Windows/src` + `Windows/tests` as the authoritative portable snapshot for files already mirrored under `Linux/shared`. Running without `--write` is a drift check; `--write` explicitly synchronizes changed peers, after which `check-dual-repo.py` must pass.

`validate-repo.py` provides a root one-command validation path for parity/contracts plus both portable CMake/CTest matrices.

## Launch and recovery parity

Both hosts now enforce a single normal profile writer and forward later normal URL launches into the existing browser process. Windows uses its mutex/`WM_COPYDATA` path; Linux uses `QLockFile` plus a user-scoped `QLocalServer`. Both expose first-run onboarding, crash/recovery evidence and diagnostics through the shared portable models.

Linux desktop installation does not silently claim default-browser status. The user-confirmed action uses `xdg-settings` directly, verifies the result, and fails closed if the desktop entry/tooling is unavailable. See `Linux/docs/DESKTOP-INTEGRATION.md`.

## Latest-64 native Linux package evidence

Linux's automated candidate gate now audits the exact unsigned QA archive, verifies the compiled binary identity and all extracted SHA-256 hashes, and executes the archived binary in an isolated one-tab Qt WebEngine native smoke. It enforces the 300 MiB sampled minimal-page process-tree RSS gate in CI and marks the output unsigned QA only. Windows continues to use its independent signed installer / WebView2 Release Candidate approval workflow. Neither platform is approved for public binary release by passing portable tests alone.

## Bookmark and history parity

Both hosts now expose the same WebCom-owned bookmark/data-portability contract. Standard Netscape HTML imports pass through the shared `MergeImportedBookmarks` helper, preserving valid nested folder metadata while rejecting duplicate URLs and respecting the bounded profile limit. Linux also exposes native folder create/rename/remove and edit/move/delete controls.

History parity uses the shared `history_model`: Linux search/delete-visible/host cleanup/time-range cleanup and Recently Closed controls call the same portable operations covered by Windows tests. Engine-owned browsing history remains separate from the WebCom-owned metadata contract where the embedded engine API differs.

## Latest-77 host-specific safety improvements

Linux history file writes now use Qt's atomic `QSaveFile` rather than the old delete-and-retry rename fallback; this does not change the shared history data format or Windows host. Native acceptance modes require explicit isolated QA storage paths and a private temporary root, with new Qt and Xvfb CI regression checks. The Windows/WebView2 host and 141 shared portable source/test files remain unchanged. These native regression tests still require execution on a Qt-enabled Linux runner.
