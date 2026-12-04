# WebCom v3 Linux release checklist

This checklist is required before publishing a Linux WebCom v3 binary. Portable tests and source-preflight checks do not replace real Qt WebEngine desktop acceptance.

## Build identity

- [ ] Build the exact repository snapshot with Qt 6.11.x/6.12.x WebEngine on x86_64 Linux.
- [ ] Confirm the application reports **WebCom v3 / 3.0.0**.
- [ ] Require `Linux/scripts/test-host-source.py` to pass before the native Qt compile.
- [ ] Require **all current** Linux portable/parity/security-policy/native-runner-selftest CTest targets to pass on the candidate build (the count changes as tests are added).
- [ ] Require the root shared-model and host-feature parity gates to pass.
- [ ] Run `python3 verify-source-hashes.py` and independently verify the published ZIP SHA-256; the source index is unsigned.
- [ ] On the exact Qt candidate, require `scripts/test-native-acceptance.py --platform xcb` to pass in X11/Xvfb and preserve its JSON evidence.
- [ ] Run the same native smoke with `--platform wayland` on a real Wayland compositor, then complete the interactive Wayland matrix below.
- [ ] Confirm private windows do not create disk-backed Qt caches/cookies/permissions or load normal saved profile data.
- [ ] On a hostile test webpage, verify clicking `webcom:action?do=history-clear`, scripted `location.href`, iframe navigation and popup navigation cannot invoke internal WebCom actions.
- [ ] Confirm legitimate links in native New Tab/History/Bookmarks/Welcome pages still navigate and act after the new trust boundary.
- [ ] Open tabs, split view and DevTools; switch between multiple normal profiles and close WebCom, verifying no stale WebEngine-profile crash, leaked process or reused renderer.
- [ ] Verify private bookmarks/search-provider changes/history clear never mutate the normal profile files.
- [ ] Record process-tree memory with the native acceptance runner and enforce an agreed 300 MiB metric only after reproducing measurements on target hardware.
- [ ] Record the package SHA-256 and byte count before generating the Linux Stable manifest.

## First run / onboarding

- [ ] Start from a fresh WebCom data directory and confirm **Welcome to WebCom** appears once.
- [ ] Confirm the checklist reports Default browser, Bookmarks, Workspaces and Update checks using live state.
- [ ] Complete/reopen Welcome actions and confirm no hidden automatic association or update-install change occurs.
- [ ] Cleanly restart and confirm Welcome does not appear again unless onboarding state is intentionally reset.

## Crash / recovery

- [ ] Kill the normal WebCom process without a clean shutdown.
- [ ] Relaunch and confirm **Recovery & Reliability** appears and reports the previous session as unclean.
- [ ] Confirm saved profile/session metadata is recovered through the validated state generation when the current state is corrupted.
- [ ] Export a recovery report and inspect it before sharing: no automatic upload, no cookie/password/form values, HTTP/HTTPS/file URLs redacted from runtime-log detail.
- [ ] Close WebCom normally, relaunch, and confirm no false unclean-session warning.

## Normal single-instance / URL forwarding

- [ ] Start one normal WebCom process and then launch a second normal process with no URL; the first window is activated and no second normal profile writer remains.
- [ ] Launch a second normal process with one HTTP URL and confirm it opens as a tab in the existing window.
- [ ] Repeat with multiple `%U` URLs and confirm each validated HTTP/HTTPS URL opens.
- [ ] Confirm unsupported schemes/options are ignored rather than executed.
- [ ] Simulate an owned profile lock with unavailable IPC and confirm WebCom fails closed instead of starting another normal writer.
- [ ] Confirm private windows do not own/write the normal profile state.

## Desktop integration

- [ ] Run `Linux/scripts/install-desktop.sh`; confirm it installs the executable, icon, desktop entry and blocker payload for the current user.
- [ ] Confirm installation itself **does not change** the default browser.
- [ ] Click an HTTP/HTTPS link from another desktop application and confirm the `%U` handler opens the requested URL in WebCom.
- [ ] Use the desktop **New Private Window** action and confirm it creates an off-the-record window.
- [ ] Use **Make WebCom default browser...**, confirm the explicit warning/confirmation, then verify `xdg-settings get default-web-browser` reports `webcom.desktop`.
- [ ] Change the desktop default away from WebCom and confirm WebCom reports that state without silently reclaiming it.

## Browser feature acceptance

- [ ] Profiles/private browsing, tabs, tab search/reopen/context actions, workspaces and vertical tabs.
- [ ] Search providers and New Tab.
- [ ] Bookmark manager: search; edit/move/delete; nested folder create/rename/remove; import Chrome/Edge/Firefox-compatible HTML; export HTML; duplicate-safe merge; 100-item bound.
- [ ] History manager: title/URL search; open/delete one row; delete visible matches; delete host; Last hour / 24 hours / 7 days / 4 weeks / All time cleanup.
- [ ] Recently Closed: reopen one entry with workspace/group/pin/keep-awake metadata, remove one entry, and clear all.
- [ ] Saved sessions.
- [ ] Extensions, bundled blocker, per-site pause, downloads and DevTools.
- [ ] Reader mode, capture, split view, Find, zoom and PDF export.
- [ ] Profile backup/restore, including a Windows-created `.webcom-backup` and a Linux-created backup restored on Windows.
- [ ] Privacy Manager and documented Qt engine-boundary behavior.
- [ ] Stable update-manifest/package HTTPS + SHA-256/size verification; no automatic installation/elevation.

## Desktop environments / display servers

- [ ] Wayland session: launch, menus/dialogs, clipboard, downloads, DevTools, file dialogs and scaling.
- [ ] X11/XWayland session: same smoke matrix.
- [ ] Test 100%, 125%, 150% and 200% desktop scaling where available.
- [ ] Verify application icon, task switcher identity, `StartupWMClass`, desktop entry and URL association.

## Packaging

- [ ] Run `scripts/package-tarball.sh` and verify its `linux-tarball-audit.json` on the exact native binary. The tarball is unsigned QA-only.
- [ ] Run `scripts/test-release-candidate.py` on the **exact resulting tarball**, with `--expected-binary`, matching `--audit-report`, and `--memory-budget-mib 300`. Confirm one tab, real Qt WebEngine DOM/JavaScript, private-storage isolation, correct packaged executable SHA-256 and a matching JSON QA report. Do not publish if any check fails. QA is never stable-release approval.
- [ ] Inspect exact package payload and `files_sha256`, then build again and compare SHA-256 to rule out stale staging or unreproducible metadata.
- [ ] AppImage/tar candidate starts on a clean supported distribution with required runtime expectations documented.
- [ ] Bundled WebCom ad blocker files are present and loadable.
- [ ] No source build trees, developer credentials, private keys, local absolute paths or test data are included.
- [ ] Compile the **production** native binary with the publisher's verified `WEBCOM_LINUX_UPDATE_PUBKEY_HEX` (an empty key disables the Stable updater).
- [ ] Keep the Ed25519 private signing key outside the repository/build package and test key custody/backup.
- [ ] Generate a matching signed `stable-linux.v1.txt` + `.sig` pair only after the final AppImage is frozen; refuse QA tarballs and an unsigned Stable feed.
- [ ] Test a valid signature, an invalid signature, a missing signature and a mismatched pinned key against the exact native browser.
- [ ] Verify that a large update download streams with bounded memory, aborts on over-size/mismatched hashes, and leaves no partial committed AppImage.
- [ ] Ensure OpenSSL libcrypto is present and has been packaged/deployed according to tested Linux distro requirements.
- [ ] Publish accepted package, then its matching detached `.sig`, **then** the exact Stable manifest last; verify the full live signature chain.
- [ ] Re-download the public package and verify SHA-256 + byte count against the published Linux Stable manifest.

## Latest-66 production AppImage acceptance

- [ ] Build a real Qt WebEngine CMake **Release** executable with the verified
      publisher Ed25519 public key and HTTPS Stable manifest URL configured.
- [ ] Run `scripts/package-appimage.sh --release-candidate`, never publish the
      `-QA.AppImage` output of `--qa`.
- [ ] Verify the independently extracted AppImage audit has the exact binary
      hash, official desktop/icon/blocker assets, QtWebEngineProcess, resource
      PAK, and bundled xcb/Wayland Qt platform plugins.
- [ ] Run the **exact AppImage**, not just build/webcom, on tested X11 and real
      Wayland desktop environments; check one-tab 300 MiB smoke plus realistic
      browsing, profile switching, downloads, extension and privacy operations.
- [ ] Require manual acceptance/release-owner sign-off before offline signing;
      the extracted AppImage audit does **not** confer public approval.
- [ ] Provide matching `WEBCOM_LINUX_APPIMAGE_AUDIT_REPORT` to the Stable
      signing script and confirm the package SHA-256 matches immediately prior
      to publication.

## Latest-68 mandatory exact-AppImage runtime evidence

- [ ] Execute `scripts/test-appimage-runtime.py` against the final non-QA AppImage
      under real X11 (`xcb`), including its production CMake cache and reviewed audit.
- [ ] Execute the same final AppImage under a real Wayland compositor (`wayland`).
- [ ] Require the two JSON reports to bind the **same AppImage SHA-256, executable
      SHA-256, publisher public-key identity**; single normal-profile DOM/JavaScript
      smoke and a measured 300 MiB maximum on each display server.
- [ ] Set `WEBCOM_LINUX_X11_RUNTIME_REPORT` and
      `WEBCOM_LINUX_WAYLAND_RUNTIME_REPORT` before Stable manifest signing;
      missing or stale evidence must block Stable. No QA tarball may substitute.
- [ ] Review additional representative browsing, privacy, security and desktop
      features manually: these reports alone do not approve public distribution.

## Release decision

Do not call the Linux build Stable until the native Qt candidate, desktop integration, crash recovery, single-instance forwarding and public package verification above have all passed on the exact package being published.
