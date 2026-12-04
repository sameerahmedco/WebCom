# WebCom v3 Linux validation

## Latest-68: exact AppImage X11 + Wayland runtime gate (not yet run natively)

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

## Latest-67: normal-profile packaged smoke and download consent

The old one-tab `--acceptance-smoke` remains an off-the-record privacy smoke.
For the strict 300 MiB baseline, native CI now runs the **exact extracted QA
binary** in `--smoke-mode normal` with an isolated named WebEngine profile,
JavaScript, DOM fixture, and positive disk-storage evidence. The 48-row local
fixture is not a real-world site and cannot prove ordinary webpage RSS. The
runner refuses to launch with the sandbox disabled and requires its normal
mode to be explicitly isolated from live profile directories.

```bash
# On a native Qt 6.11+ Linux build host; run from the repository root.
bash Linux/scripts/package-tarball.sh
xvfb-run -a python3 Linux/scripts/test-release-candidate.py \
  --archive Linux/dist/WebCom-v3-Linux-x86_64.tar.gz \
  --expected-binary Linux/build/webcom \
  --audit-report Linux/dist/linux-tarball-audit.json \
  --platform xcb --smoke-mode normal --memory-budget-mib 300 \
  --report Linux/native-release-candidate-x11.json
```

Linux webpage download requests now require an explicit Save destination. The
host rejects invalid names, pre-existing paths, symlinks, and automatically
started page saves, and limits repeated Save prompts. These Qt runtime paths
still require human testing on the native browser, including accepted/cancelled
file downloads, page-save paths and normal/private mode.

---


## Latest-66: AppImage payload and signer regression tests

`Linux/scripts/tests/test_appimage_audit.py` exercises valid QA/release
fixtures and rejects missing QtWebEngineProcess, data PAKs, crypto/HTTPS libraries, X11/Wayland
plugins, corrupt or changed ad-blocker files, escaped symlinks, wrong ELF
architecture and stale build/public-key configurations. A separate
`test_stable_appimage.py` validates that Stable publication input has a matching
extracted-AppImage audit report and SHA-256, rather than a QA or tampered file.
Both suites are registered in portable CTest and do **not** claim Qt WebEngine
rendering or AppImage runtime acceptance. A genuine AppImage build still needs
`linuxdeploy`, the Qt plugin, `appimagetool`, real native Qt and platform QA.

## Latest-64: exact packaged native QA acceptance

The `test-release-candidate.py` gate binds the complete unsigned QA tarball audit to the built executable, extracts the allowlisted tarball safely, verifies all extracted file hashes, then launches that exact packaged binary. Passing requires Qt WebEngine rendering and JavaScript, off-the-record isolation, a **single actual tab** and a strict process-tree smoke RSS budget (300 MiB by default). The generated JSON explicitly says public release is **not approved**. Re-running the gate recomputes the audit instead of trusting a stale report. Native CI now runs the full packaged gate after `package-tarball.sh` and saves the tarball and evidence together.

Run from repository root on a real Qt-capable Linux machine:

```bash
bash Linux/scripts/package-tarball.sh
xvfb-run -a python3 Linux/scripts/test-release-candidate.py \
  --archive Linux/dist/WebCom-v3-Linux-x86_64.tar.gz \
  --expected-binary Linux/build/webcom \
  --audit-report Linux/dist/linux-tarball-audit.json \
  --report Linux/native-release-candidate-x11.json \
  --platform xcb --memory-budget-mib 300
```

**Limitations:** The single-tab memory number is a sampled resident process-tree maximum for a locally rendered minimal HTML page, not representative browsing memory, tab switching, large websites, streaming video, background profiles, or a launch-ready performance claim. A native Qt 6.11+ SDK and actual display server are required. Qt-independent selftests prove the gate rejects forged inputs; they cannot prove a real browser executable runs. Native Wayland acceptance, real-world workloads and installer safety remain outstanding until executed on target desktops.

---

## Latest-63 — renderer trust, profile lifecycle and QA packaging

This is a targeted source-hardening update over Latest-62. In the present container, **Linux GCC, Clang and Clang ASan+UBSan portable CTest passed 49/49 each**, the Linux host source preflight passed **105/105**, shared source/test parity was **141/141**, and the native-host contract was **25/25**. Python security/auditor selftests passed **11/11** and **16/16** respectively; those are also included as CTest targets. A simulated ELF64 x86_64 QA payload was packaged **twice with identical archive SHA-256**, with an intentionally inserted stale file cleared before the second build. That fixture was deleted afterward and is not a real browser binary.

Native Qt 6.11+ WebEngine headers/libraries are unavailable in this environment. Therefore native Linux rendering, real WebEngine extension behavior, X11/Wayland behavior, private-profile persistence and profile-switch crash behavior still **must** pass on native CI/desktop builds. Windows native MSVC/installer acceptance also remains outstanding. No source-only evidence is represented as native release approval.

See `docs/RELEASE-CHECKLIST.md` for hostile-page internal-route checks, internal page navigation regression, split-view/DevTools profile lifetime, and QA archive reproducibility.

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
