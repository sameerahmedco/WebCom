# Publishing WebCom v3 live

Latest-56 adds the final publication boundary after `PUBLIC-RELEASE.json` has been created. The publication tools never bypass the Release Candidate, launch-environment, manual-acceptance, signing, memory, installer or upgrade gates.

The key rule is:

> **Publish the signed installer/release assets first. Publish `stable.v2.txt` at the updater URL last.**

The Stable manifest is the activation point for already-installed WebCom clients. Keeping it last prevents clients from discovering a release whose installer is not yet reachable.

## Prerequisites

Before publication you must already have the exact approved Stable artifacts produced by the Latest-55/56 release workflow:

- `PUBLIC-RELEASE.json`,
- `PUBLIC-RELEASE.json.sha256`,
- approved signed `WebCom-Setup-<version>-x64.exe`,
- approved `stable.v2.txt`,
- release provenance and SPDX SBOM,
- candidate-bound launch/manual acceptance evidence,
- the real public product/repository/support/security/privacy/release-notes HTTPS pages.

Do not run the publication flow from an unapproved installer or from a source rebuild performed after manual acceptance.

## 1. Create the upload-ready public bundle

Run on Windows from the same trusted release workspace:

```powershell
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File .\scripts\New-PublicationBundle.ps1 `
  -PublicReleaseApproval .\release\PUBLIC-RELEASE.json `
  -StableManifestUrl https://YOUR-PUBLIC-HOST/path/stable.v2.txt `
  -OutputDirectory .\publish
```

This creates:

```text
publish/
  WebCom-3.0.0-public/
    WebCom-Setup-3.0.0-x64.exe
    stable.v2.txt
    public-release.json
    PUBLICATION-BUNDLE.json
    PUBLICATION-PLAN.json
    SHA256SUMS.txt
    GITHUB-RELEASE.md
    RELEASE-NOTES.md
    download.html
    webcom.spdx.json
    release-provenance.json
    THIRD-PARTY-NOTICES.md
    PRIVACY.md
    SECURITY.md
    SUPPORT.md
    [approved license/terms file, when configured]
  WebCom-3.0.0-publication.zip
  WebCom-3.0.0-publication.zip.sha256
  WebCom-3.0.0-publication-verification.json
```

The bundle creator re-verifies the approved installer hash/size, Authenticode publisher, Stable manifest, release notes, SBOM, provenance and license/terms identity before copying anything.

`public-release.json` is intentionally sanitized public metadata. It contains public URLs, version, installer hash/size and publisher certificate SHA-256; it does **not** copy the private approval record with release-machine paths and acceptance-report locations.

## 2. Verify the public bundle against the private approval

`New-PublicationBundle.ps1` automatically runs the verifier, but it can also be rerun explicitly:

```powershell
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File .\scripts\Test-PublicationBundle.ps1 `
  -BundleDirectory .\publish\WebCom-3.0.0-public `
  -PublicReleaseApproval .\release\PUBLIC-RELEASE.json
```

The verifier fails if:

- the bundle is bound to a different `PUBLIC-RELEASE.json`,
- any file hash/size changes,
- the installer hash/size differs from approval,
- Authenticode is invalid,
- the signer certificate SHA-256 differs from approval,
- `stable.v2.txt` differs from approval or points at another installer,
- public metadata disagrees with the Stable manifest,
- an unexpected file appears in the public directory,
- obvious private-key/certificate-container material is included,
- public text/JSON/HTML exposes common local release-machine paths,
- `SHA256SUMS.txt` no longer matches the bundle.

## 3. GitHub release: draft first

If the approved repository is GitHub, the included publisher uses the official GitHub CLI. It requires an **existing remote tag** named exactly `v<version>` so it cannot silently tag a different/unreviewed commit.

Create the draft with all verified assets:

```powershell
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File .\scripts\Publish-GitHubRelease.ps1 `
  -BundleDirectory .\publish\WebCom-3.0.0-public `
  -PublicReleaseApproval .\release\PUBLIC-RELEASE.json
```

Review the draft and its assets. Then publish the existing draft:

```powershell
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File .\scripts\Publish-GitHubRelease.ps1 `
  -BundleDirectory .\publish\WebCom-3.0.0-public `
  -PublicReleaseApproval .\release\PUBLIC-RELEASE.json `
  -Publish
```

The script verifies the publication bundle again before any GitHub action. It refuses a mismatched version tag and refuses to create a release when the remote tag does not already exist.

You may also publish the bundle manually or through another hosting/CDN provider. The GitHub helper is optional; the approval and live-health rules are not.

## 4. Make public pages/assets reachable

Before activating the updater, verify all of these are public and served over HTTPS:

- installer package URL from `stable.v2.txt`,
- product/download page,
- release notes,
- privacy page,
- security page,
- support page,
- repository/release page,
- optional hosted `public-release.json`.

The included `download.html` is a host-neutral static starting point. It shows the approved version, direct installer URL, byte count, SHA-256 and public policy links. Adapt styling/branding if needed, but do not change the approved installer identity shown to users.

## 5. Publish the Stable updater manifest **last**

Only after the signed installer and public pages are reachable should you upload the approved bundle's exact:

```text
stable.v2.txt
```

to the configured Stable manifest URL.

Do not regenerate or edit the manifest after approval. Its SHA-256 is already recorded in `PUBLIC-RELEASE.json`.

## 6. Run the live health check immediately

After the Stable manifest is public:

```powershell
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File .\scripts\Test-PublishedRelease.ps1 `
  -PublicReleaseApproval .\release\PUBLIC-RELEASE.json `
  -StableManifestUrl https://YOUR-PUBLIC-HOST/path/stable.v2.txt `
  -ExpectedVersion 3.0.0
```

If you also host the generated sanitized metadata:

```powershell
  -PublicMetadataUrl https://YOUR-PUBLIC-HOST/path/public-release.json
```

The live checker downloads the real public manifest and installer, checks exact approval hashes/bytes, revalidates Authenticode and publisher identity, verifies the manifest/package relationship, probes all approved public pages, and optionally verifies hosted public metadata.

Archive:

```text
published-release-health.json
published-release-health.json.sha256
```

with your release evidence.

## 7. If live verification fails

Do **not** modify the public binary in place and do not weaken publisher/version checks.

Before `stable.v2.txt` is live, simply keep the release inactive and fix the hosting problem.

After activation, use the documented incident workflow:

- `Prepare-ReleaseWithdrawal.ps1 -Mode WithdrawOnly`, or
- validate/prepare a last-known-good restore with `Test-RollbackCandidate.ps1` and `Prepare-ReleaseWithdrawal.ps1 -Mode RestoreLastKnownGood`.

If clients already installed the affected version, publishing an older Stable manifest does not automatically downgrade them. Use the verified in-product rollback path where available or ship a higher-version hotfix through the complete release chain.

## Publication completion definition

WebCom v3 is genuinely **live** only when all are true:

1. exact signed candidate passed Windows RC and manual acceptance,
2. `PUBLIC-RELEASE.json` approved that exact installer,
3. publication bundle verification passed against that approval,
4. installer/release page is public,
5. approved Stable manifest was published last,
6. `Test-PublishedRelease.ps1` passed against the real public endpoints,
7. live-health evidence was archived.
