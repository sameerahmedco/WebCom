# WebCom v3 Linux release checklist

This checklist is required before publishing a Linux WebCom v3 binary. Portable tests and source-preflight checks do not replace real Qt WebEngine desktop acceptance.

## Build identity

- [ ] Build the exact repository snapshot with Qt 6.11.x/6.12.x WebEngine on x86_64 Linux.
- [ ] Confirm the application reports **WebCom v3 / 3.0.0**.
- [ ] Require `Linux/scripts/test-host-source.py` to pass before the native Qt compile.
- [ ] Require all **48/48** Linux portable/parity/runner-selftest CTest targets to pass on the candidate build.
- [ ] Require the root shared-model and host-feature parity gates to pass.
- [ ] On the exact Qt candidate, require `scripts/test-native-acceptance.py --platform xcb` to pass in X11/Xvfb and preserve its JSON evidence.
- [ ] Run the same native smoke with `--platform wayland` on a real Wayland compositor, then complete the interactive Wayland matrix below.
- [ ] Confirm private windows do not create disk-backed Qt caches/cookies/permissions or load normal saved profile data.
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
- [ ] AppImage/tar candidate starts on a clean supported distribution with required runtime expectations documented.
- [ ] Bundled WebCom ad blocker files are present and loadable.
- [ ] No source build trees, developer credentials, private keys, local absolute paths or test data are included.
- [ ] Generate `stable-linux.v1.txt` only after the final package is frozen.
- [ ] Publish the package before the Stable manifest so installed browsers never see a package URL that is not yet reachable.
- [ ] Re-download the public package and verify SHA-256 + byte count against the published Linux Stable manifest.

## Release decision

Do not call the Linux build Stable until the native Qt candidate, desktop integration, crash recovery, single-instance forwarding and public package verification above have all passed on the exact package being published.
