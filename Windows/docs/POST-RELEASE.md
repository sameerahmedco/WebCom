# WebCom v3 publication and post-release verification

WebCom does not upload release artifacts automatically. Public release is intentionally split into two stages:

1. **local approval and evidence generation**, then
2. **verification of the files actually published to the Internet**.

This prevents a release from being considered healthy merely because the local Windows RC passed.

## Local launch validation and approval

Run from an **elevated 64-bit Windows PowerShell** session. Latest-53 uses a two-step local flow so the exact signed candidate can be manually tested before Stable approval.

1. Copy `release-config.example.json` to a private `release-config.json` and fill the real publisher/signing/URL/licensing values.
2. Prepare the exact candidate and automated RC:

```powershell
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File .\scripts\Invoke-ConfiguredLaunch.ps1 `
  -Config .
elease-config.json `
  -PrepareOnly
```

This stops at `LAUNCH-CANDIDATE-PENDING.json` and does **not** produce `PUBLIC-RELEASE.json`.

3. Complete the manual acceptance matrix on that exact candidate and record `manual-acceptance.json` with `New-ManualAcceptanceReport.ps1`.
4. Finalize without rebuilding:

```powershell
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File .\scripts\Invoke-ConfiguredLaunch.ps1 `
  -Config .
elease-config.json `
  -UseExistingCandidate `
  -ManualAcceptanceReport .
eleasecceptance\manual-acceptance.json
```

The finalizer revalidates the launch environment, exact installer/RC hashes, manual acceptance, signing identity, licensing, memory/machine-install/upgrade gates, then creates the approval/evidence outputs. It deliberately **does not publish or upload anything**.

## Release evidence archive

`New-ReleaseEvidenceBundle.ps1` creates:

```text
WebCom-3.0.0-public-release-evidence.zip
```

The archive contains the exact approved installer, Stable manifest, approval record, RC report, acceptance reports, signed-dist verification, SBOM, provenance, source-manifest identity, dependency lock, public policy documents, and an internal `EVIDENCE-MANIFEST.json` with hashes and byte counts.

Every copied file is hashed again before compression. The evidence ZIP itself also receives a `.sha256` file.

Archive this bundle with the release even if it is not distributed to end users.

## After manual publication

Once the approved installer and Stable manifest are live at their intended HTTPS URLs, run:

```powershell
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File .\scripts\Test-PublishedRelease.ps1 `
  -PublicReleaseApproval .\release\PUBLIC-RELEASE.json `
  -StableManifestUrl https://downloads.example.org/webcom/stable.v2.txt
```

This downloads the **live** Stable manifest and installer and verifies that they are still the exact approved artifacts.

The check requires:

- HTTPS with no downgrade redirect,
- live Stable-manifest SHA-256 equals the approved manifest,
- manifest version/channel is the approved Stable version,
- live installer SHA-256 and byte count match the manifest,
- live installer SHA-256 matches `PUBLIC-RELEASE.json`,
- Authenticode remains valid,
- publisher certificate SHA-256 matches approval,
- product, repository, support, security, privacy, and release-notes URLs are reachable over HTTPS.

It writes:

```text
published-release-health.json
published-release-health.json.sha256
```

A local RC pass does not substitute for this post-publication check: hosting mistakes, stale CDN objects, or the wrong uploaded file can only be detected after publication.

## If the live check fails

Do not update the Stable manifest to point to an unapproved replacement. Restore the exact approved artifact or withdraw the release endpoint while the issue is investigated.

If a new binary is required, treat it as a new release candidate: rebuild, retest, approve, archive evidence, publish, and re-run the live health check.
## Release incident / withdrawal workflow

If a healthy local RC was published but the release later needs to be withdrawn, do not improvise a lower-version manifest or replace binaries without evidence. Use `docs/INCIDENT-RESPONSE.md`.

For a previously approved last-known-good release, validate it first:

```powershell
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File .\scripts\Test-RollbackCandidate.ps1 `
  -CurrentPublicReleaseApproval .\release-current\PUBLIC-RELEASE.json `
  -PreviousPublicReleaseApproval .\release-previous\PUBLIC-RELEASE.json
```

Then prepare either a withdrawal-only or last-known-good restore package with `Prepare-ReleaseWithdrawal.ps1`. The tooling generates checksummed incident evidence and manual actions only; it never edits hosting/CDN state automatically.

An older Stable manifest **cannot automatically downgrade machines already running the affected newer version**. Those clients require the verified in-product rollback path when available or a new higher-version hotfix that completes the full release chain.

## Latest-56 publication bundle

After `PUBLIC-RELEASE.json` exists, create and verify the upload-ready public bundle with `New-PublicationBundle.ps1`. The bundle is hash-bound back to the private approval, contains sanitized `public-release.json`, public checksums/SBOM/provenance/release notes and a host-neutral download page, and explicitly records the publication order. Publish installer/release assets first and the approved `stable.v2.txt` updater manifest last. If using GitHub, `Publish-GitHubRelease.ps1` creates a draft against an already-existing `v<version>` remote tag and only publishes it after an explicit `-Publish`. See `docs/PUBLISH-LIVE.md`.
