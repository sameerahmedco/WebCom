# WebCom v3 — Windows + Linux

This is the dual-platform WebCom v3 repository.

```text
WebCom-v3/
├── Windows/   # Win32 + Microsoft WebView2
└── Linux/     # C++20 + Qt 6.11+ WebEngine
```

Both folders use product version **WebCom v3 / 3.0.0**. Latest-62 is cumulative over the verified Latest-61 feature-parity source. Linux now has an opt-in real Qt WebEngine DOM/JavaScript acceptance mode, stronger private-profile isolation, bounded single-instance IPC, and audited unsigned QA packaging. All existing Windows source and the 141 shared portable model/test files are preserved.

## Build

Windows:

```bat
cd Windows
build.cmd
```

Linux:

```bash
cd Linux
./build.sh
```

## Latest-62 native acceptance

The Linux CI build now runs a real X11/Xvfb smoke of the native Qt WebEngine browser. The smoke uses an isolated off-the-record profile, checks actual DOM and JavaScript execution, records process-tree RSS, emits JSON evidence, and fails instead of pretending a successful process start proves rendering.

```bash
# Run after compiling the native Qt 6.11+ target, with an available X11 server:
xvfb-run -a python3 Linux/scripts/test-native-acceptance.py \
  --binary Linux/build/webcom --platform xcb --report Linux/native-acceptance-x11.json

# Run in an existing Wayland session using its compositor:
python3 Linux/scripts/test-native-acceptance.py \
  --binary Linux/build/webcom --platform wayland --report Linux/native-acceptance-wayland.json
```

The acceptance runner never disables the Chromium sandbox. Private windows cannot read normal saved browser state or opt into persistent profile storage. Native binaries and public installers still need physical Windows/Linux desktop acceptance, privacy tests and final signing before release.

## Latest-58 productivity parity

Linux now includes browser-quality tab search, reopen-closed-tab recovery, a full tab context menu (duplicate/pin/keep-awake/mute/workspace/bulk-close), Ctrl+L, find-in-page, zoom and PDF export. Windows now has matching Close other tabs / Close tabs to the right actions with pinned/downloading-tab protection.

Root tooling:

```bash
python3 check-host-parity.py
python3 sync-shared.py        # check only
python3 sync-shared.py --write
python3 validate-repo.py --quick
python3 validate-repo.py
```

`host-feature-contract.json` currently enforces 25 major product-feature contracts across both native hosts.

## Latest-59 launch & recovery parity

Linux now handles `%U` HTTP/HTTPS desktop launches, forwards later normal launches to the existing process through a user-scoped local IPC channel, protects profile data with `QLockFile`, and refuses a second normal writer when forwarding is unavailable. First-run Welcome, crash evidence, Recovery/Diagnostics and recovery-report export now use the same portable onboarding/runtime/reliability models as Windows. Default-browser changes are explicit user actions; installation never silently changes desktop associations.

`Linux/scripts/test-host-source.py` is registered in CTest and protects these host-level invariants even on systems that do not have the Qt WebEngine SDK. `host-feature-contract.json` now enforces 25 major cross-platform host contracts.

## Latest-60 bookmarks & data portability

Linux gained a full native bookmark manager with search, edit, move/delete, nested folders, Netscape HTML import/export and first-run import guidance. Windows and Linux use the same `MergeImportedBookmarks` model helper, so duplicate handling, nested-folder preservation and the 100-bookmark profile limit cannot drift by platform.

## Latest-61 history & recovery manager

Linux now exposes a native History manager with shared-model search, per-entry delete/open, delete matching search results, whole-host cleanup and five time-range cleanup choices. Recently Closed has its own tab with reopen, remove-entry and clear-all controls. These actions use the same portable `HistoryMatches`, `DeleteHistoryMatches`, `DeleteHistoryRange`, `HistoryHost` and `DeleteHistoryHost` logic as Windows.

## Parity

Run:

```bash
cd Linux
python3 scripts/check-parity.py
```

The parity gate compares every copied portable model/test against the Windows source and fails on drift. See `Linux/docs/FEATURE-PARITY.md` for the engine-boundary matrix.

## Product direction

Windows uses the Win32/WebView2 host. Linux uses a native C++20 Qt WebEngine application. Qt 6.11 provides a Chromium 140 engine, persistent profiles, downloads/cookies/permissions/request interception, and per-profile Manifest V3 extension management.


## Validation status

Portable Windows/Linux model tests and parity are validated in this source snapshot. The native Linux Qt WebEngine host requires the repository's Qt 6.11.3 CI/native Linux acceptance before a Linux binary is published; see `Linux/docs/VALIDATION.md`.
