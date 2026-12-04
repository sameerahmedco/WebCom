# WebCom v3 / 3.0.0 — Latest-69 native launch-gate attempt

**Date:** 2026-11-25  | **Decision:** **NOT approved** for public binary distribution.

These are real observations from the Debian 13 x86_64 execution environment, not a simulation of Windows or a passing Qt WebEngine acceptance. Latest-68 source ZIP digest was independently matched to its `.zip.sha256` file before editing.

| Requested check | Actual result | Evidence / reason |
|---|---|---|
| Native Windows build and launch | **BLOCKED — not tested** | No Windows host, Visual Studio/MSVC `cl.exe`, or PowerShell. Existing portable Windows C++ tests compiled on Linux do not qualify. |
| Native Linux build and launch | **BLOCKED — configure failed** | CMake `WEBCOM_BUILD_APP=ON` failed at `find_package(Qt6 6.10)`; `Qt6Config.cmake` not installed. No `Linux/build/webcom` executable exists. |
| Linux X11 | **BLOCKED — no native browser binary** | Xvfb is available; native smoke runner correctly exits nonzero without an executable. X11 runtime capability was not established. |
| Linux Wayland | **BLOCKED — no native browser binary or compositor** | No `WAYLAND_DISPLAY` session and no qualifying native executable. |
| 300 MiB one-tab RSS goal | **UNMEASURED** | No native WebEngine browser process; a portable/unit-test memory result would not establish this goal. |
| Signed Windows installer | **BLOCKED** | No Windows build host, usable publisher certificate/private key, timestamping endpoint, signed candidate, or signed-installation evidence. |
| Signed Linux updater/AppImage | **BLOCKED** | No native AppImage, published HTTPS feed or publisher signing key; signed manifest and real package identity cannot be established here. |
| Native clean install / upgrade / rollback | **BLOCKED** | No native executable/installer or previous signed installer. Must run end-to-end on target machines. |
| Linux user-level desktop installer *file operations* | **TESTED — passed after fix** | Isolated fixture: fresh installation, version replacement, stale-extension cleanup, preservation of profile files, custom `XDG_DATA_HOME`, safe failure on missing resource/symlink, no default-browser change. **Stub executable**, not a Qt runtime pass. |

## Portable checks completed in this environment (not native acceptance)

- Linux C++ portable CMake + CTest: **57/57 passed**, including the new desktop-installer test.
- Windows portable CTest from the unchanged baseline built previously under Linux: **45/45 passed**. This is **not** an MSVC/WebView2 launch test.
- Linux Python unit tests: **124/124 passed**.
- Root Python unit tests: **12/12 passed**.
- Bundled ad blocker/YouTube Node tests: **8/8 passed**.
- Linux source preflight: **202/202**; cross-platform shared-file parity **141/141** and feature contracts **25/25**.
- Isolated native Linux configure: **failed due to absent Qt 6.10+ SDK**; no native binary or 300 MiB measurement produced.

## Genuine defect discovered and fixed

The Linux user-level installer copied the bundled blocker into a pre-existing directory on upgrade, leaving retired files behind. The current installer now stages a complete blocker replacement, rolls back on replacement failure, and refuses a symlinked extension directory. The browser now also checks the standard XDG data location when looking for the installed bundled blocker, while preferring application-packaged resources. A new portable regression test protects these behaviors.

## Run the native acceptance on the actual target systems

### On Windows 10/11 with MSVC + WebView2 (PowerShell)

```powershell
cd Windows
.\scripts\Test-WindowsAcceptance.ps1 -Configuration Release -Architecture x64 `
  -MeasureMemory -MemorySamples 10 -WorkingSetBudgetMiB 300 `
  -OutputDirectory acceptance\native-windows
```

A **signed installer is not approved** by this source/runtime check. After the publisher certificate, pinned identity, signed manifest and candidate exist, run `scripts\Test-ReleaseCandidate.ps1` with `-CurrentInstaller`, `-StableManifest`, `-ExpectedPublisherSha256`, `-RunMachineInstall` and **either** `-PreviousInstaller` or `-NoPreviousSignedBuild`. Use the former for real upgrade testing. Finally complete the mandatory manual review and public-release approval script.

### On Linux with Qt >= 6.10, Qt WebEngine, Ninja, Xvfb

```bash
cmake -S Linux -B Linux/build -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_PREFIX_PATH=/path/to/qt/gcc_64
cmake --build Linux/build --parallel 4
ctest --test-dir Linux/build --output-on-failure
xvfb-run -a python3 Linux/scripts/test-native-acceptance.py \
  --binary Linux/build/webcom --platform xcb --mode normal \
  --memory-budget-mib 300 --report Linux/native-x11.json
```

Inside a **real Wayland desktop compositor session** (`WAYLAND_DISPLAY` set):

```bash
python3 Linux/scripts/test-native-acceptance.py \
  --binary Linux/build/webcom --platform wayland --mode normal \
  --memory-budget-mib 300 --report Linux/native-wayland.json
```

For public Linux distribution, first package the exact release-candidate AppImage using a pinned publisher public key and Stable HTTPS endpoint; then run `Linux/scripts/test-appimage-runtime.py` separately for X11 and Wayland and complete the signed manifest gate. A simple local HTML fixture below 300 MiB is **not** proof that real-world browsing meets 300 MiB. Collect representative website/profile/multitab measurements before advertising that target.

## Source and acceptance integrity

Do not publish an installer based solely on this report. The existing fail-closed gates, signing/evidence requirements and release checklist remain mandatory. `SOURCE-HASHES.sha256` is an unsigned completeness index; the distributed ZIP digest must be verified against the publishing channel.
