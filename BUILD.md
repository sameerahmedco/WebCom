# Build WebCom v3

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

### Native Linux acceptance (Latest-62)

The Qt-independent model tests are not a substitute for building the `Linux/build/webcom` executable with **Qt WebEngine 6.11.x/6.12.x** and proving the browser can render a page and execute JavaScript. With a local X11 display or `xvfb-run` installed:

```bash
xvfb-run -a python3 Linux/scripts/test-native-acceptance.py \
  --binary Linux/build/webcom --platform xcb \
  --report Linux/native-acceptance-x11.json
```

For a Wayland desktop, run the same script with `--platform wayland` inside that session. `--memory-budget-mib 300` makes the sampled process-tree RSS budget strict; without it, memory is **observational only** and is not a passing 300 MiB claim. The runner refuses any Chromium sandbox bypass, uses a temporary isolated profile and never contacts external sites. It does not cover all interactive browser workflows.

### Linux packaging

`Linux/build.sh` produces a deterministic **unsigned QA-only** tarball and automatically audits its contents. That tarball depends on an appropriate Qt WebEngine runtime on the target and is not a signed public installer. For AppImage packaging, install `linuxdeploy`, its Qt plugin and `appimagetool`, then run:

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

The native Qt WebEngine job must then pass and the exact candidate must complete `Linux/docs/RELEASE-CHECKLIST.md`, especially first-run/recovery, `%U` URL forwarding, the normal-instance lock/IPC boundary and explicit default-browser behavior.
