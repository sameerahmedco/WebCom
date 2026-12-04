# Build WebCom v3

**Latest-83 release-safety note:** Linux Save As PDF and viewport PNG exports now stage a complete result before atomically replacing the selected file. A native Qt `webcom_linux_user_export_tests` suite tests existing-file preservation and failure cases when Qt 6.10+ is available; this environment cannot run it. Windows Reader and support ZIP exports retain the complete-or-no-change behavior added in Latest-82. Native acceptance remains mandatory.


For Windows source builds, `Windows/scripts/Build.ps1` deliberately clears this
architecture's previous `dist` browser folder and ZIP at the start of a build.
A failed build leaves no stale downloadable ZIP. Preserve an approved older
release outside `dist` before rebuilding; never treat a previous ZIP as evidence
for new source. Actual Windows builds require MSVC/WebView2 on Windows.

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

## Windows

```bat
cd Windows
build.cmd
```

Requires current Visual Studio C++ Build Tools, Windows SDK, CMake/Ninja, WebView2 Evergreen Runtime, and internet access for the pinned SDK restore on first build.

## Linux

Qt **6.10+** is required because WebCom uses `QWebEngineExtensionManager`; Qt 6.11/6.12 is recommended.

```bash
cd Linux
./scripts/install-deps-debian.sh   # where the distribution provides a recent enough Qt
./build.sh
./run.sh
```

If distro Qt is older than 6.10, install a current Qt desktop SDK and configure with its prefix:

```bash
cmake -S Linux -B Linux/build -G Ninja \
  -DCMAKE_PREFIX_PATH="$HOME/Qt/6.11.3/gcc_64" \
  -DCMAKE_BUILD_TYPE=Release
cmake --build Linux/build --parallel
ctest --test-dir Linux/build --output-on-failure
```

### Latest-66 Linux AppImage builds (native SDK and linuxdeploy required)

After successfully building the native Qt 6.11+ host, installing `linuxdeploy`
with the Qt plugin and `appimagetool`, use:

```bash
bash Linux/scripts/package-appimage.sh --qa
# Candidate after rebuilding with pinned Ed25519 public key AND Stable URL:
bash Linux/scripts/package-appimage.sh --release-candidate
```

QA images have a `-QA.AppImage` suffix and are explicitly excluded from Stable
publication. Candidate images receive an audit report based on an independently
**extracted** final image, not just build-directory files. The audit verifies
QtWebEngineProcess, resource `.pak` files, crypto/HTTPS libraries, X11 and Wayland plugins, launcher,
icon, blocker contents and exact binary identity. An audit cannot replace real
Qt runtime or manual release acceptance. A public Stable manifest requires
an external publisher signing key and the candidate audit report; see
[PUBLIC-LAUNCH.md](PUBLIC-LAUNCH.md).

### Latest-67 Linux normal-profile performance smoke

After a real Qt WebEngine native build and `bash Linux/scripts/package-tarball.sh`,
use `--smoke-mode normal` on the packaged candidate to measure one isolated
*disk-backed* browser profile. GitHub Actions uses that mode for the 300 MiB
smoke threshold, while a separate private smoke proves off-record behavior.
This is **not** a real-site memory benchmark and requires manual desktop QA.

```bash
xvfb-run -a python3 Linux/scripts/test-release-candidate.py \
  --archive Linux/dist/WebCom-v3-Linux-x86_64.tar.gz \
  --expected-binary Linux/build/webcom \
  --audit-report Linux/dist/linux-tarball-audit.json \
  --platform xcb --smoke-mode normal --memory-budget-mib 300
```

### Native Linux acceptance (Latest-64)

The Qt-independent model tests are not a substitute for building the `Linux/build/webcom` executable with **Qt WebEngine 6.11.x/6.12.x** and proving the browser can render a page and execute JavaScript. With a local X11 display or `xvfb-run` installed:

```bash
xvfb-run -a python3 Linux/scripts/test-native-acceptance.py \
  --binary Linux/build/webcom --platform xcb \
  --report Linux/native-acceptance-x11.json
```

For a Wayland desktop, run the same script with `--platform wayland` inside that session. `--memory-budget-mib 300` makes the sampled process-tree RSS budget strict; without it, memory is **observational only** and is not a passing 300 MiB claim. The runner refuses any Chromium sandbox bypass, uses a temporary isolated profile and never contacts external sites. It does not cover all interactive browser workflows.

### Exact-package Linux QA gate (Latest-64)

After the native Qt build and `bash Linux/scripts/package-tarball.sh`, verify the exact shipped executable using:

```bash
xvfb-run -a python3 Linux/scripts/test-release-candidate.py \
  --archive Linux/dist/WebCom-v3-Linux-x86_64.tar.gz \
  --expected-binary Linux/build/webcom \
  --audit-report Linux/dist/linux-tarball-audit.json \
  --platform xcb --memory-budget-mib 300 \
  --report Linux/native-release-candidate-x11.json
```

This is a strict **single-tab local HTML smoke** memory check, not proof that general browsing stays under 300 MiB. A successful unsigned package gate does **not** approve a public release.

### Linux packaging

`Linux/build.sh` produces a deterministic **unsigned QA-only** tarball and automatically audits its exact nine-file payload, binary architecture, launcher, extension assets and SHA-256 manifest. Its staging folder is cleaned on every packaging run. That tarball depends on an appropriate Qt WebEngine runtime on the target and is not a signed public installer. For AppImage packaging, install `linuxdeploy`, its Qt plugin and `appimagetool`, then run:

```bash
cd Linux
./scripts/package-appimage.sh
```

## Latest-59 Linux launch validation

Before a public Linux binary, require:

```bash
python3 Linux/scripts/test-host-source.py
python3 check-dual-repo.py
python3 check-host-parity.py
python3 validate-repo.py
```

Before building, verify the cumulative source ZIP contents:

```bash
python3 verify-source-hashes.py
```

The SHA-256 source-file index is unsigned; independently verify the publisher-provided ZIP digest before trusting it.

The native Qt WebEngine job must then pass and the exact candidate must complete `Linux/docs/RELEASE-CHECKLIST.md`, especially first-run/recovery, `%U` URL forwarding, the normal-instance lock/IPC boundary and explicit default-browser behavior.

## Latest-77 native Linux data-integrity regressions

With a real Qt 6.10+ development SDK and a native WebCom build:

```bash
ctest --test-dir Linux/build --output-on-failure -R webcom_linux_history_storage_tests
xvfb-run -a python3 Linux/scripts/test-qa-isolation.py --binary Linux/build/webcom
```

The first runs against Qt `QSaveFile` and checks that replacement and failed writes preserve user history. The second expects the actual browser to exit with code `7` for both QA switches when the temporary-root integrity guard rejects an ordinary profile. The existing `test-native-acceptance.py` exercises the positive isolated path. These checks require a native binary; passing portable CTest alone does not execute them.
