# WebCom v3 Linux desktop integration

Latest-59 closes the Linux launch/recovery gap around the native desktop shell.

## URL-handler launches

`webcom.desktop` advertises HTTP, HTTPS and HTML handling and starts WebCom with:

```text
Exec=webcom %U
```

The Linux entry point now validates incoming command-line URLs and actually opens accepted `http://`, `https://` and `webcom:` addresses. Unknown options and unsupported schemes are ignored. External `webcom:` routes are intentionally not accepted from CLI or IPC, so untrusted desktop launches cannot trigger privileged internal `webcom:action` controls.

## Single normal instance

Normal WebCom launches share one profile writer per user/application-data root:

1. `QLockFile` owns the normal profile-data writer boundary.
2. A `QLocalServer` with `UserAccessOption` receives later normal launches.
3. Later launches send validated URLs to the existing WebCom window and exit.
4. If another process owns the profile lock but IPC cannot reach it, WebCom **fails closed** instead of creating a second normal profile writer.

This protects session/state files and keeps runtime crash evidence meaningful.

Private windows do not own the normal-profile lock. They use Qt WebEngine's off-the-record profile and may run separately. Latest-62 prevents private windows from loading normal saved WebCom state or configuring disk-backed Qt storage/cache, persistent cookies or saved permissions. The private profile exists only in memory and does not mutate normal saved state.

## Private desktop action

The desktop entry exposes:

```text
New Private Window
```

which launches:

```text
webcom --private
```

## Default browser

Installing WebCom does **not** silently make it the default browser. `install-desktop.sh` only installs the executable, desktop entry, icon and bundled extension.

From a normal WebCom window the user can explicitly choose **Make WebCom default browser...**. After confirmation, WebCom calls `xdg-settings set default-web-browser webcom.desktop` directly with an argument list (no shell command construction), then re-queries the desktop to verify the change.

If `xdg-settings` is unavailable or `webcom.desktop` is not installed, the action fails with a user-facing explanation instead of claiming success.

## First run and recovery

The Linux host now uses the same portable WebCom models as Windows for:

- first-run onboarding progress,
- bounded runtime logs,
- unclean-shutdown detection,
- privacy-safe recovery reporting.

A first normal launch opens **Welcome to WebCom** with the same four setup concepts used by Windows: Default browser, Bookmarks, Workspaces and Update checks.

If the previous normal process did not record a clean shutdown, the next launch opens **Recovery & Reliability**. The user can inspect diagnostics or explicitly export a local recovery report. Nothing is uploaded automatically.

The runtime log redacts HTTP, HTTPS and file URLs through the shared WebCom runtime-log model before storage.

## Acceptance

Before publishing the Linux binary, test on the exact Qt candidate:

- fresh first run and one-time Welcome behavior,
- a forced process kill followed by Recovery & Reliability,
- clean close followed by no false crash warning,
- second normal process forwarding one and multiple URLs,
- refusal to create a second writer when the profile lock is owned and IPC is unavailable,
- `%U` HTTP/HTTPS desktop launches,
- private desktop action,
- explicit default-browser confirmation and re-query,
- install script does not change the default browser by itself,
- local recovery-report export and URL redaction.

## Latest-62 native launch smoke

Once a Qt 6.11+ `webcom` binary exists, run `scripts/test-native-acceptance.py` with a real X11 or Wayland session to test the renderer and off-the-record profile. The runner enforces a sandboxed Qt WebEngine DOM/JavaScript proof and emits machine-readable evidence; it does not change the default browser or use normal user profile data. Single-instance IPC is now limited to 16 forwarded URLs and 64 KiB per JSON message.
