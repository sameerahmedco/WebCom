# WebCom v3 for Linux

Native C++20 Linux host for the same WebCom v3 product model used by the Windows build.

## Engine

Linux uses **Qt 6.11+ WebEngine**, a Chromium-based multi-process engine. Qt 6.10+ exposes per-profile Manifest V3 extension management; Qt 6.11 WebEngine is based on Chromium 140.

## Build

Requirements: CMake 3.24+, Ninja, GCC/Clang C++20, Qt 6.10+ Core/Gui/Widgets/Network/WebEngineCore/WebEngineWidgets/PrintSupport.

Debian/Ubuntu-family systems can start with:

```bash
./scripts/install-deps-debian.sh
./build.sh
./run.sh
```

If your distribution ships Qt older than 6.10, install a current Qt 6.11/6.12 desktop SDK and point CMake at it with `CMAKE_PREFIX_PATH`.

## Shared v3 formats/features

`shared/src` and `shared/tests` are byte-identical copies of the portable WebCom v3 models/tests from `../Windows`. `scripts/check-parity.py` fails if they drift. This keeps state/session metadata, bookmarks, search-provider settings, privacy ranges, ad-block exceptions, saved sessions, Recently Closed, profile backup/restore, update/recovery models and diagnostics contracts aligned across platforms.


## Latest-62 native acceptance and private-mode hardening

- `--acceptance-smoke` opens a private, isolated browser window and verifies the real Qt WebEngine DOM/JavaScript pipeline before returning success.
- `scripts/test-native-acceptance.py` runs the native smoke on X11 (`xvfb-run`) or in an existing Wayland session, records JSON evidence and optional sampled memory, and fails closed on missing/false evidence or a disabled sandbox.
- Private windows no longer load normal saved state or configure any persistent Qt cache/cookies/permissions. Normal-profile persistence is unchanged.
- Launch IPC enforces a 64 KiB JSON buffer limit and 16 forwarded URLs per message.
- `scripts/package-tarball.sh` generates a deterministic **unsigned QA-only** tarball; `scripts/test-package.py` checks content and safety. It is not a redistributable, signed Qt/AppImage installer.

## Latest-61 bookmarks and history

- native bookmark manager: search, edit, move/delete, nested folder create/rename/remove and standard HTML import/export
- shared duplicate-safe `MergeImportedBookmarks` policy with Windows
- native History manager: search, per-entry delete/open, delete matching results, whole-host cleanup and five time ranges
- separate Recently Closed tab with reopen/remove/clear controls
- first-run Welcome can offer bookmark HTML import when the profile has no saved bookmarks

These surfaces are covered by the root host-feature contract and Linux source-preflight.

## Latest-59 launch and recovery

- `%U` desktop-handler URLs are validated and opened on startup.
- one normal profile writer is protected by `QLockFile`; later normal launches forward through a user-only `QLocalServer` and exit.
- first-run Welcome uses the shared onboarding model.
- unclean shutdowns expose Recovery & Reliability using the shared runtime-session marker.
- Diagnostics can export a local privacy-safe recovery report with bounded URL-redacted runtime logs.
- default-browser setup is an explicit confirmed `xdg-settings` action; installation never silently changes associations.
- the desktop entry exposes a New Private Window action.

See `docs/DESKTOP-INTEGRATION.md`.
## Latest-58 native productivity parity

The Linux shell now exposes:

- `Ctrl+Shift+A` searchable open-tab picker (title, URL, workspace)
- `Ctrl+Shift+T` reopen closed tab with shared recovery metadata
- tab context menu for duplicate, pin, keep-awake, mute, move-to-workspace, close others and close-right
- `Ctrl+L` omnibox focus/select-all
- `Ctrl+F` Find in page
- `Ctrl++` / `Ctrl+-` / `Ctrl+0` zoom controls
- Save page as PDF

These are covered by the root `host-feature-contract.json` parity gate.

## Linux host feature surface

- Chromium web rendering through Qt WebEngine
- tabs, private windows, workspaces and vertical tabs
- profile-isolated persistent storage/cookies/permissions/cache
- Google/Bing/DuckDuckGo/Brave/custom HTTPS search providers
- bookmarks, history, Recently Closed and saved sessions
- profile backup/restore using `.webcom-backup`
- bundled WebCom blocker, per-site pause list and Manifest V3 extension install/load
- downloads, Reader mode, viewport capture and DevTools
- Privacy Manager route and WebCom time-range cleanup model
- internal New Tab/History/Downloads/Bookmarks/Sessions/Extensions/Privacy/Settings/Profiles/About pages
- freeze/sleep-other-tabs and duplicate-tab cleanup

## Engine-specific boundaries

WebCom keeps the same user-facing product areas, but the embedded engines expose different host APIs. Qt WebEngine does not expose the same WebView2 password/autofill preference switches or WebView2's time-ranged engine-data deletion API. Linux therefore preserves the shared WebCom preferences/metadata and the same Privacy/Passwords surfaces, while password values remain engine-owned and cookie/cache clearing is profile-wide. WebCom never fakes a successful engine operation that Qt does not expose.

## Updates

Linux uses a platform-specific `WEBCOM_LINUX_RELEASE\t1` Stable manifest. The browser accepts only HTTPS manifest/package URLs, validates version/channel/SHA-256/byte count, downloads the package, verifies SHA-256 and size, then leaves installation explicit. Configure the endpoint with the `WEBCOM_LINUX_STABLE_MANIFEST_URL` environment variable or the same CMake cache variable. Generate a final manifest with `scripts/new-stable-manifest.sh` after packaging. WebCom never auto-installs or elevates privileges on Linux.


## Validation

See `docs/VALIDATION.md`. The portable model/parity matrix is validated here; the full Qt WebEngine executable is compiled by the root Qt 6.11.3 Linux CI job and must pass real Linux desktop acceptance before binary release.
