# WebCom v3 Linux validation

Latest-62 builds directly on the verified Latest-61 dual-platform source and adds an executable native Qt WebEngine acceptance contract, improved private-profile isolation, bounded launch IPC, and audited QA packaging. The native Qt C++ SDK is not available in this source-build container.

Validated in the source-build environment:

- GCC portable/parity/acceptance-runner/audit CTest: **48/48 passed** in Latest-62.
- Clang portable/parity CTest: **46/46 passed on Latest-61**; not re-run for Latest-62.
- ASan + UBSan portable/parity CTest: **46/46 passed on Latest-61** with leak detection enabled; not re-run for Latest-62.
- Bundled ad-blocker / YouTube JavaScript tests: **8/8 passed**.
- Cross-platform parity: **141 shared source/test files byte-identical** to the Windows v3 source.
- Bash build/package script syntax: passed.
- Windows portable CTest from the same dual tree: **45/45 passed**.
- Windows source preflight from the same dual tree: **1,094/1,094 passed**.
- Native-host feature contract: **25/25 cross-platform feature areas passed**.
- Root shared synchronization dry-run: **141/141 peers already synchronized**.
- Bookmark model import/merge/folder checks: **72/72 passed** on Windows and Linux.
- Linux host source-preflight: **75/75** checks passed, including new private-mode, native-rendering, package-test and bounded IPC source contracts.

## Native Linux compile gate

The current execution container does not provide the Qt 6 WebEngine C++ development SDK, so the final Qt host cannot be compiled in this container. The root GitHub Actions workflow contains an Ubuntu 24.04 native build that installs Qt **6.11.3** (including Qt WebEngine), builds/tests the full `Linux/` application, runs the actual browser renderer under X11/Xvfb with a JavaScript DOM assertion, and audits an unsigned QA tarball. This CI job has been updated in source; it has **not been executed in this environment**.

Before publishing a Linux binary, require that native CI job to pass and perform real desktop acceptance for profile isolation, tabs/workspaces, extension loading, downloads, private browsing, update-package verification, desktop integration, DPI/scaling and memory use.

## Latest-61 host changes requiring native Qt acceptance

Before publishing the Linux binary, exercise the bookmark manager (HTML import/export, nested folders, edit/move/delete), History search/delete/host/time-range controls, Recently Closed reopen/remove/clear, plus the Latest-58/59 tab, onboarding, recovery, URL-forwarding and default-browser flows on the exact Qt candidate. The portable suites cannot prove Qt signal/shortcut/dialog/runtime behavior. See `docs/RELEASE-CHECKLIST.md`.

## Latest-62 executable acceptance and QA archive audit

After the real Qt native binary exists, run from repository root:

```bash
xvfb-run -a python3 Linux/scripts/test-native-acceptance.py \
  --binary Linux/build/webcom --platform xcb \
  --report Linux/native-acceptance-x11.json

# Within a running real Wayland session:
python3 Linux/scripts/test-native-acceptance.py \
  --binary Linux/build/webcom --platform wayland \
  --report Linux/native-acceptance-wayland.json

# Create/audit an unsigned QA tar (not a public binary):
bash Linux/scripts/package-tarball.sh
```

The smoke uses an isolated temporary HOME/XDG profile and a local HTML string. Success requires real `QWebEngineView::loadFinished`, JavaScript evaluation and an off-the-record profile. It has a 20-second in-app failure deadline and a 35-second default runner timeout. A process starting without rendering cannot pass. No actual X11/Wayland smoke or packaging of an executable was performed in the source-build container because Qt WebEngine headers/libraries are unavailable.

A sampled RSS figure is printed for browser + renderer processes, but it is not a verified 300 MiB product claim. For a strict observed ceiling, explicitly pass `--memory-budget-mib 300` during representative acceptance. A fully signed, publishable build additionally requires all checks in `RELEASE-CHECKLIST.md`.
