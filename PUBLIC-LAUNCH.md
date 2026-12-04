# WebCom v3 | Public launch runbook

**Latest-82 release-safety note:** Windows Reader and support ZIP exports use complete-or-no-change saves; failed writes cannot delete a previous document. Portable CTest coverage is available, but native Windows acceptance is still mandatory.


**Status of this source snapshot:** Latest-82 source candidate. **Not a publicly approved executable.**
The source ZIP contains `Windows/` and `Linux/`; neither a native Windows installer nor an independently reviewed Linux AppImage is shipped in it.

## Windows native DOM/JavaScript acceptance (Latest-76)

The Windows source and native QA runner now require more than a visible WebCom
window and an idle WebView2 helper. On an actual Windows/MSVC/WebView2 host,
`Test-WindowsAcceptance.ps1` creates a unique local HTML fixture in an isolated
temporary profile. The packaged browser evaluates JavaScript, confirms the
fixture DOM, and atomically records a one-time nonce result. The runner compares
that result to its own nonce **before** it starts the sustained one-tab memory
measurement. `scripts/verify-native-qa.py` rejects reports that omit the verified
DOM/JavaScript field. The QA data root and marker are removed after the run;
normal browser launches never generate acceptance proof files.

These are source changes awaiting **native** execution. A local portable model
build cannot certify this WebView2 integration or 300 MiB limit.

## Normal-profile memory and download gate

Linux now requires an explicit user save path for webpage downloads, refuses
existing targets/symlinks/invalid filenames and throttles repeated prompts.
The new normal-profile Qt smoke requires isolated HOME/XDG paths and an
explicit QA environment flag; the packaged-candidate X11 CI gate uses that
normal-profile mode under the strict 300 MiB one-tab smoke budget. The
private-mode smoke is retained separately. **Neither local fixture is a
representative website benchmark.** Real page-load, scrolling, YouTube,
multi-tab, memory, download-dialog and browser-permission acceptance remain
required before publishing native binaries.

## Linux signed update verification

The Linux Stable update chain is no longer only HTTPS plus a hash supplied by the same server. It now requires an **Ed25519 detached signature** over the exact manifest bytes, verified against a **publisher-owned public key compiled into the browser**. Missing/invalid public keys or signatures cause update checking to fail closed. Downloading an update uses a bounded network buffer, streams to an atomic file in Downloads, and commits only after the full signed size and SHA-256 match. No automatic installation or elevation occurs.

**Do not put the signing private key in GitHub, a source ZIP, CI logs, or AppImage.** Keep the private key outside this source directory and back it up securely. Only the 64-character hex public key is embedded into Linux browser builds.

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
`WEBCOM_LINUX_APPIMAGE_AUDIT_REPORT=...`. The compiled update public
key must also match the offline signing key used for the Stable manifest. The signer rejects absent, stale,
private-only, oversized or wrong-artifact evidence. On any failed run the
runner deletes its previous report instead of leaving stale success JSON.
These JSON reports are operator-controlled **QA evidence**, not cryptographic
attestations or public-release approval. Human review, full feature/installer
acceptance, realistic browsing measurements and security/privacy checks remain
necessary before publishing the signed manifest.

## Latest-66: AppImage candidate gate (source implementation, not executed native)

An AppImage built with only `linuxdeploy` and `appimagetool` is not automatically
portable. On a native Qt/WebEngine Linux build host, install those tools and
run one of these explicit commands from the repository root:

```bash
bash Linux/scripts/package-appimage.sh --qa
# Output: Linux/dist/WebCom-v3-Linux-x86_64-QA.AppImage (never publish to Stable)

# After compiling the real publisher key and Stable HTTPS URL into a fresh
# native CMake Release build:
bash Linux/scripts/package-appimage.sh --release-candidate
# Output: Linux/dist/WebCom-v3-Linux-x86_64.AppImage
# Audit:  Linux/dist/WebCom-v3-Linux-x86_64-audit.json
```

The AppImage audit checks the bundled ELF x86_64 executables, verifies the
final extracted browser matches `Linux/build/webcom` byte-for-byte, and detects
missing Qt WebEngine subprocess/resources, crypto/HTTPS libraries, X11/Wayland plugins, altered blocker
files, unsafe links and unconfigured publisher keys. A passing audit is **only
packaging evidence**; it does not prove X11/Wayland launch, 300 MiB browsing,
Windows installers or signing. Complete those native acceptance gates and
operator review on the **exact** AppImage before the signing step.

Linux Stable signing now additionally requires the final extracted-candidate
audit report (and refuses QA filenames):

```bash
export WEBCOM_LINUX_APPIMAGE_AUDIT_REPORT="$(pwd)/Linux/dist/WebCom-v3-Linux-x86_64-audit.json"
# Also configure the externally-held private key, public key, and HTTPS URL
# according to section 4 below; do not commit private credentials.
```

The audit is unsigned integrity evidence, not an approval certificate or a
substitute for manual sign-off. The holder of the offline Ed25519 private key
must enforce the full release checklist before signing any Stable manifest.

## 1. Decide the launch identity

Before changing the repository to public or advertising downloads, the project owner must provide:

- publisher legal/display identity, final brand/icon and support email/domain;
- **explicit software license decision**; the repository currently has no root application LICENSE. Do not describe this source as open source until a suitable license is chosen and added;
- live HTTPS privacy, security, support, source/repository, release-notes and download locations;
- Windows Authenticode signing certificate/private key, trusted timestamp service and required publisher pin;
- an independently generated Ed25519 signing keypair for Linux Stable manifests, with the private key stored offline; and
- target Linux distributions and minimum runtime requirements, plus tested Windows x64/ARM64 support scope.

## 2. Freeze and verify source

```bash
python3 verify-source-hashes.py
python3 scripts/check-public-source.py
python3 check-dual-repo.py
python3 check-host-parity.py
python3 validate-repo.py
```

Compare the source ZIP SHA-256 with a trusted publication record. The included `SOURCE-HASHES.sha256` itself is unsigned and does not authenticate a publisher.

## 3. Windows: native signed release gate

Follow [Windows launch readiness](Windows/docs/LAUNCH-READINESS.md) and [public release procedure](Windows/docs/PUBLIC-RELEASE.md). On Windows with MSVC, WebView2, Inno Setup, SignTool and real signing keys:

1. Fill in the **local** `Windows/release-config.json` from the provided example; keep private credentials outside Git.
2. Run `Windows/scripts/Invoke-ConfiguredLaunch.ps1 -Config ... -PrepareOnly` to produce an exact signed release candidate and full automated acceptance.
3. Run interactive Narrator/DPI/privacy/profile/install/update/backup and realistic browsing/memory acceptance on the same signed installer.
4. Bind manual evidence to the exact installer, then run `-UseExistingCandidate -ManualAcceptanceReport ...` to create `PUBLIC-RELEASE.json` if and only if all gates pass.
5. Generate and verify the publication bundle; upload the signed installer first and stable manifest last. Re-download and validate the live files.

Never publish the Windows portable source/test artifact as a signed installer. No Windows signed artifact was generated in this source environment.

## 4. Linux: real Qt acceptance, signed Stable feed

The unsigned `Linux/scripts/package-tarball.sh` remains **QA-only**. Run the real Qt 6.11+ WebEngine build in native Linux; require the packaged X11 gate (including the one-tab 300 MiB idle-smoke sample), real Wayland smoke, manual multi-site memory/profile/extension/browser workflows, and clean distribution tests.

For a final Linux production build, compile the **trusted** public key into the browser:

```bash
cmake -S Linux -B Linux/build -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DWEBCOM_LINUX_UPDATE_PUBKEY_HEX='<64-character-hex-ED25519-PUBLIC-KEY>' \
  -DWEBCOM_LINUX_STABLE_MANIFEST_URL='https://YOUR-VERIFIED-DOMAIN/stable-linux.v1.txt'
cmake --build Linux/build
```

A developer build with an empty key can browse normally but **cannot** consume unsigned Stable manifests. OpenSSL libcrypto is a build/runtime dependency. Audit the AppImage with its full Qt runtime and bundled WebEngine process resources before publication.

Only after the exact AppImage has passed native tests and a valid private key is held **outside this repository**, create a signed manifest pair:

```bash
export WEBCOM_LINUX_MANIFEST_SIGNING_KEY='/SECURE-EXTERNAL-PATH/ed25519-private.pem'
export WEBCOM_LINUX_UPDATE_PUBKEY_HEX='<64-character-hex-ED25519-PUBLIC-KEY>'
export WEBCOM_LINUX_PACKAGE_URL='https://YOUR-VERIFIED-DOMAIN/WebCom-v3-Linux-x86_64.AppImage'
bash Linux/scripts/new-stable-manifest.sh \
  Linux/dist/WebCom-v3-Linux-x86_64.AppImage "$WEBCOM_LINUX_PACKAGE_URL" \
  Linux/dist/stable-linux.v1.txt
```

The generator **refuses unsigned Stable publication**, wrong signing keys and QA `.tar.gz` paths. It produces `stable-linux.v1.txt` plus `stable-linux.v1.txt.sig` (128 hex characters). The signature covers exact bytes, including LF/newline; do not edit the manifest after signing. The browser obtains the detached signature from the manifest URL with `.sig` appended to its URL path.

Publish in this order:

1. Exact accepted AppImage and checksum; verify the uploaded package by downloading it again.
2. Exact `stable-linux.v1.txt.sig` signature file.
3. The matching `stable-linux.v1.txt` **last** (only after both previous URLs are live).
4. Check the installed WebCom browser against that signed endpoint, and verify the expected version and no auto-installation.

**Do not** publish a Linux Stable feed from CI's unsigned QA tarball, or a Linux AppImage built without the real pinned public key. Linux manifest signatures protect update metadata but do not replace native AppImage runtime, sandbox, extension, memory, install or human safety testing.

## 5. GitHub launch

The connected GitHub account currently has no confirmed WebCom repository. **Do not infer a repository or publish to an unrelated one.** Once the intended repository is identified, publish this source to a review branch, run every CI workflow, attach only binaries that passed their platform gates, and use [the public release draft](GITHUB-RELEASE-DRAFT.md).

No production binary should be advertised as ready solely because portable CTests, source parity or an unsigned QA tarball pass. The initial announcement should link to actual checked release assets and official privacy/support pages, not placeholders.

## 6. Post-launch monitoring and rollback

Run Windows `Test-PublishedRelease.ps1` on the exact live release; monitor startup crashes, Linux Wayland/X11 behavior, signed manifest and downloadable package availability, install/update failures, tab/RSS regressions, and security reports. Use the existing Windows withdrawal/rollback procedures for a compromised installer. For Linux, remove or replace a compromised manifest only through a newly signed, version-consistent release; do not switch a pinned key without a reviewed key-rotation build.

## Cannot be completed by source-only validation

Real MSVC/WebView2 builds, Windows signing and installer acceptance, native Qt/WebEngine X11 + Wayland testing, representative 300 MiB browsing measurements, Linux AppImage runtime acceptance, legal licensing, publisher identities and public hosting must be done on target systems. Until then the release status remains **source candidate / not approved for public binary launch**.

## Latest-77: user profile protection in Linux native QA

The Linux native CI job now checks the real Qt history file replacement behavior (`webcom_linux_history_storage_tests`) and deliberately invokes both acceptance switches with an ordinary temporary HOME/XDG profile under Xvfb (`Linux/scripts/test-qa-isolation.py`). Both must pass before the Linux native job can pass. The acceptance runner also supplies a fresh owner-only `WEBCOM_ACCEPTANCE_ROOT`. These checks are not substitutes for packaged browser X11/Wayland runtime, signing, or real-use memory acceptance.
