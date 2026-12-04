# WebCom v3 Latest-70 | Native launch CI gate and local results

**Date:** 2026-11-25. **Public binary launch decision:** **NOT APPROVED.**

Latest-70 is a cumulative Windows + Linux source update to Latest-69, with
public branding **WebCom v3** and internal version **3.0.0** unchanged. This
stage makes target-host native acceptance execute automatically when the source
is pushed to a GitHub repository. It does **not** mean any new native platform
build was run successfully in this development container.

## Implemented launch-gate changes

- The repository-root Windows GitHub Actions job now builds using `build.cmd`,
  preserving the MSVC source preflight log, then runs the exact packaged
  `WebCom.exe` through `scripts/Test-WindowsAcceptance.ps1 -SkipBuild
  -MeasureMemory -MemorySamples 10 -WorkingSetBudgetMiB 300`.
  If the runtime fails or the memory limit is exceeded, CI fails. It uploads
  the unsigned QA ZIP *only if native acceptance passes* and records evidence.
- The nested Windows workflow was aligned with the same acceptance gate.
  PowerShell memory sampling invokes the actual running PowerShell host,
  supporting both Windows PowerShell and `pwsh` without a hard-coded path.
- The repository-root Linux native workflow now starts **Weston headless
  Wayland** and tests the real compiled browser and exact extracted unsigned
  QA tarball in addition to the existing X11 smoke. CI cannot replace final
  signed **AppImage** testing, which still requires the publisher key and a
  real X11/Wayland release-candidate AppImage.
- Native Linux acceptance holds the real DOM/JavaScript page open for 4.5s
  and **re-verifies the DOM** before returning success. Native memory
  evidence requires at least **12 positive process-tree RSS samples** spanning
  **3.5 seconds**; both package QA and Stable signing reject inadequate proof.
- AppImage launcher PID and its WebCom child process are no longer assumed
  to match. The native evidence PID must be observed as an actual `webcom`
  executable **inside the launched process tree** during the run; unrelated
  processes and forged process IDs are rejected.

## Executed locally (source and portable validation; not native runtime)

| Gate | Latest-70 observed result |
|---|---|
| Exact input ZIP | Latest-69 `.zip.sha256` checked successfully |
| Linux portable C++/CTest | **57/57 PASS** |
| Windows portable C++/CTest compiled on Linux | **45/45 PASS** (not MSVC) |
| Linux Python regression suite | **130/130 PASS** |
| Root Python tests (incl. CI-contract protections) | **16/16 PASS** |
| Linux source preflight | **204/204 PASS** |
| Shared model/test parity | **141/141 PASS** |
| Cross-platform feature contracts | **25/25 PASS** |
| GitHub workflow YAML parse + Wayland shell syntax | PASS |

## Native release gates still missing actual passing evidence

| Requested native gate | Status and action |
|---|---|
| Windows MSVC/WebView2 build and launch | **NOT RUN here.** A Windows 2022 GitHub runner must execute the new native job. |
| Windows one-tab peak <=300 MiB | **UNMEASURED here.** Same Windows job will record 10 memory samples; actual web-content benchmarking remains separate. |
| Linux Qt 6.10+/WebEngine build and launch | **BLOCKED here:** native Qt WebEngine SDK unavailable. GitHub Linux native job is configured, but has not run. |
| Linux X11 smoke | **NOT RUN with native browser.** CI uses Xvfb on the exact packaged QA binary. |
| Linux Wayland smoke | **NOT RUN with native browser.** CI uses a real headless Weston compositor on the exact packaged QA binary. |
| Linux one-tab peak <=300 MiB | **UNMEASURED here.** X11 + Wayland CI gate now needs sustained RSS proof. |
| Signed Windows installer + uninstall/upgrade | **NOT RUN:** requires Windows signing certificate, signed installer, previous installer, and release-candidate QA. |
| Signed Linux AppImage/update | **NOT RUN:** requires approved native AppImage, publisher Ed25519 key, published HTTPS endpoint, and exact X11/Wayland AppImage reports. |
| Real website and multitab performance | **NOT RUN:** the local 48-row DOM smoke is not a representative browsing benchmark. |

## How to actually run the newly wired native checks

1. Commit **all files at the extracted `WebCom-v3/` root**, including the
   `.github/workflows/dual-platform.yml` file, into a **WebCom** GitHub repo.
   A nested `Windows/.github/workflows/` alone is not active for the combined
   repo.
2. Run GitHub Actions > **WebCom dual-platform CI** > **Run workflow**.
   The `windows` job must produce `WebCom-v3-Windows-x64.zip` plus a valid
   `windows-acceptance.json` / `memory-one-tab.json`. The `linux-native` job
   must produce matching X11 and Wayland QA reports for the exact tarball.
3. Treat every failed native check as a blocker. Inspect the uploaded logs;
   correct the failing native code/build issue and rerun before proceeding.
4. After native QA passes, complete the separately documented **signed**
   Windows Release Candidate + Linux AppImage install, upgrade, rollback,
   publisher-key, real-website, and manual approval checks. Neither GitHub
   portable QA ZIP is an approved public installer.

**Why no GitHub run was triggered here:** the connected GitHub account has no
visible WebCom repository; the only accessible repository was `UnitedPlanet`.
Do **not** publish this browser into that unrelated repository. No signing
private key, publisher certificate, or public distribution URL was provided.
