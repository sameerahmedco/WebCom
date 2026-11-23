# WebCom v3 dual-platform architecture

Latest-62 continues the verified Latest-61 dual-platform repository and strengthens Linux native release evidence, privacy and QA packaging without changing the Windows portable model contract:

```text
WebCom-v3/
├── Windows/
└── Linux/
```

## Windows

`Windows/` is the cumulative Latest-61 Win32 + WebView2 codebase, including all release/signing/update/rollback/publication tooling, shared bookmark-import policy and the MSVC regression guards derived from real user build logs.

## Linux

`Linux/` is a native C++20 Qt 6.11+ WebEngine host using a Chromium-based multi-process engine and Qt's per-profile persistent storage, cookies, permissions, downloads, request interception and Manifest V3 extension manager.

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

## Bookmark and history parity

Both hosts now expose the same WebCom-owned bookmark/data-portability contract. Standard Netscape HTML imports pass through the shared `MergeImportedBookmarks` helper, preserving valid nested folder metadata while rejecting duplicate URLs and respecting the bounded profile limit. Linux also exposes native folder create/rename/remove and edit/move/delete controls.

History parity uses the shared `history_model`: Linux search/delete-visible/host cleanup/time-range cleanup and Recently Closed controls call the same portable operations covered by Windows tests. Engine-owned browsing history remains separate from the WebCom-owned metadata contract where the embedded engine API differs.
