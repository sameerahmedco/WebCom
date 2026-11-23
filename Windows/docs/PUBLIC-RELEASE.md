# WebCom v3 public release gate

WebCom should be treated as **Release Candidate source** until the exact signed Windows installer passes the Release Candidate workflow on real Windows. Portable tests are necessary but cannot prove WebView2 runtime behavior, Authenticode, installer registration, DPI/accessibility, or real memory use.

## Source freeze requirements

- portable GCC and Clang test matrices pass,
- blocker/YouTube tests pass,
- source preflight passes,
- `docs/source-hashes.sha256` exactly covers the clean source tree,
- `dependencies.lock.json` is unchanged or intentionally reviewed,
- `SECURITY.md`, `PRIVACY.md`, third-party notices, and release documentation are present,
- no compiler/debug/generated artifacts are committed to the clean source set.

## Windows build requirements

Build from a fresh extraction with normal warnings-as-errors and verified WebView2 dependencies. The staged package must pass `Verify-BuildPackage.ps1`, including PE architecture/version/security flags and required release evidence.

The Windows acceptance run must pass the native UI harness, real WebView2 smoke launch, DPI/accessibility checks, profile/private-mode behavior, update/recovery behavior, and the approved memory budget.

## Signed release requirements

Use the signing/release scripts rather than manually assembling an installer. The final RC evidence must bind the exact source manifest and dependency verification to the signed staged `WebCom.exe`, signed installer, release manifest, SBOM, provenance report, and fresh-installed executable.

Do not publish an unsigned portable development ZIP as the official public release.

## Canonical four-stage release flow

### 1. Validate the launch environment

Use a private/local `webcom-launch-config-v1` file derived from `release-config.example.json`, then run `Test-LaunchEnvironment.ps1`. This verifies the frozen source manifest, elevated 64-bit Windows host, MSVC/CMake/Ninja/Inno/SignTool toolchain, WebView2 Runtime, signing certificate/private key, publisher pin, disk space, licensing decision, previous-release policy, and real public support/security/privacy/release-note HTTPS pages.

### 2. Build and automatically test the exact signed candidate

Run `Invoke-ConfiguredLaunch.ps1 -PrepareOnly`. It builds/signs the exact Stable candidate and runs the Release Candidate gates with the mandatory memory and machine-install checks. It deliberately stops at `LAUNCH-CANDIDATE-PENDING.json`; no public-release approval is emitted yet.

### 3. Perform candidate-bound manual acceptance

Test the exact installer produced in stage 2 for the checks that cannot be honestly automated: Narrator/UI Automation, 100/125/150/200% and mixed-monitor DPI, real per-user/machine/portable/cancelled update flows, background/multi-profile update behavior, full/privacy-light profile backup/restore with WebView2 secrets excluded, per-profile search-provider behavior, and Latest-55 time-ranged/category-selective privacy cleanup. Record those results with `New-ManualAcceptanceReport.ps1`, which hash-binds the evidence to both the installer and `release-candidate.json`.

### 4. Finalize the same candidate without rebuilding

Run `Invoke-ConfiguredLaunch.ps1 -UseExistingCandidate -ManualAcceptanceReport <report>`. The final promotion gate requires:

- `webcom-launch-environment-v1` with `ready=true`,
- launch-environment source-manifest and publisher identity still match,
- the exact public URLs and license mode equal those validated by the environment preflight,
- `readyForPublicReleaseReview=true`,
- mandatory memory gate with a working-set budget no looser than 300 MiB,
- signed package, supply-chain, Windows, release-matrix, fresh-install, and machine-install gates all passed,
- upgrade QA passed or explicitly waived only because no previous signed WebCom build exists,
- installer Authenticode publisher identity still matches the release pin,
- exact installer/manifest/provenance/SBOM/report hashes still match the RC evidence,
- `webcom-manual-acceptance-v1` reports every required manual check passed,
- manual-acceptance installer SHA-256 equals the exact candidate installer,
- manual-acceptance RC SHA-256 equals the exact RC report,
- explicit OpenSource or Proprietary licensing; OpenSource requires a non-empty license file.

A successful promotion writes `PUBLIC-RELEASE.json`, `PUBLIC-RELEASE.json.sha256`, and `PUBLIC-RELEASE-SHA256SUMS.txt`. The evidence bundle includes the launch-environment and manual-acceptance reports. Release scripts still do not upload or publish artifacts.

## Human sign-off that code cannot automate

Before publication, the project owner should also confirm:

- final publisher/company identity shown in Windows metadata and signing certificate,
- support/contact path and GitHub private vulnerability reporting availability,
- distribution website/domain and HTTPS release-manifest URLs,
- software licensing terms if source code is made public,
- privacy/security text has been reviewed for the intended distribution jurisdiction,
- release notes and known limitations are accurate.

These are ownership/legal/operational decisions and cannot be proven by a source build alone.
## Publication boundary

Latest-53 intentionally separates automated RC preparation from manual acceptance and final approval. After the approved artifacts are manually published, run `scripts/Test-PublishedRelease.ps1` against the live Stable manifest. That separate check proves the hosted manifest/installer still match `PUBLIC-RELEASE.json` and that the documented public HTTPS endpoints are reachable. See `docs/POST-RELEASE.md`.

## Post-release incident readiness

Latest-48 adds a post-release incident layer without changing the normal release ceremony. `Test-RollbackCandidate.ps1` proves that a proposed last-known-good target is a previously approved Stable release with exact hashes, valid Authenticode, correct version ordering, and the same publisher certificate. `Prepare-ReleaseWithdrawal.ps1` then prepares a checksummed `WithdrawOnly` or `RestoreLastKnownGood` evidence bundle but never changes public hosting automatically. See `docs/INCIDENT-RESPONSE.md`.

## Latest-53 mandatory launch evidence

Before Stable promotion, run `Test-LaunchEnvironment.ps1` against a real `webcom-launch-config-v1` config, prepare the signed candidate/RC, perform the candidate-bound manual acceptance in `New-ManualAcceptanceReport.ps1`, then finalize with `Invoke-ConfiguredLaunch.ps1 -UseExistingCandidate`. `Approve-PublicRelease.ps1` now requires both `webcom-launch-environment-v1` and `webcom-manual-acceptance-v1`; it refuses approval if the manual report points at a different installer or RC hash. See `docs/LAUNCH-READINESS.md`.

## Latest-56 publication boundary

Stable approval is still not publication. After `PUBLIC-RELEASE.json`, run `New-PublicationBundle.ps1` and `Test-PublicationBundle.ps1` against that exact approval. Publish the signed installer/release assets first and `stable.v2.txt` last. `Publish-GitHubRelease.ps1` is an optional draft-first GitHub helper; it requires an existing remote `v<version>` tag and re-verifies the bundle against the private approval before acting. Immediately after the Stable manifest becomes public, run `Test-PublishedRelease.ps1`; optionally provide `-PublicMetadataUrl` to verify the generated sanitized `public-release.json` too. See `docs/PUBLISH-LIVE.md`.
