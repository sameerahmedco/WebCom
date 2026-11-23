[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$PublicReleaseApproval,
    [Parameter(Mandatory=$true)][string]$StableManifestUrl,
    [string]$OutputDirectory = 'publish',
    [switch]$Force
)

$ErrorActionPreference = 'Stop'
function Fail([string]$Message) { throw "WebCom publication bundle creation failed: $Message" }
function Resolve-Required([string]$Path,[string]$Label) {
    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) { Fail "$Label not found: $Path" }
    return (Resolve-Path -LiteralPath $Path).Path
}
function Sha256([string]$Path) { return (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant() }
function CertSha256($Certificate) {
    $sha = [Security.Cryptography.SHA256]::Create()
    try { return ([BitConverter]::ToString($sha.ComputeHash($Certificate.RawData))).Replace('-','').ToLowerInvariant() }
    finally { $sha.Dispose() }
}
function PublicHttps([string]$Value,[string]$Label) {
    $uri = $null
    if (-not [Uri]::TryCreate($Value,[UriKind]::Absolute,[ref]$uri) -or $uri.Scheme -ne 'https') { Fail "$Label must be absolute HTTPS" }
    $host = $uri.DnsSafeHost.ToLowerInvariant()
    if (-not $host -or $host -in @('localhost','127.0.0.1','::1','example.com','example.org','example.net') -or $host.EndsWith('.invalid')) {
        Fail "$Label must use a real public HTTPS host"
    }
    return $uri.AbsoluteUri
}
function Parse-ReleaseManifest([string]$Path) {
    $lines = @(Get-Content -LiteralPath $Path -Encoding UTF8)
    if ($lines.Count -lt 2 -or $lines[0] -ne "WEBCOM_RELEASE`t2") { Fail 'approved Stable manifest is not WEBCOM_RELEASE v2' }
    $fields = @{}
    foreach ($line in $lines[1..($lines.Count-1)]) {
        if (-not $line) { continue }
        $parts = $line -split "`t",2
        if ($parts.Count -eq 2) { $fields[$parts[0]] = $parts[1] }
    }
    foreach ($required in @('version','channel','url','sha256','size','signature','publisher_sha256','published')) {
        if (-not $fields.ContainsKey($required)) { Fail "approved Stable manifest missing field: $required" }
    }
    return $fields
}
function Html([string]$Value) { return [Net.WebUtility]::HtmlEncode($Value) }

if ([Environment]::OSVersion.Platform -ne [PlatformID]::Win32NT) { Fail 'publication bundle creation must execute on Windows so Authenticode can be re-verified' }
$root = Split-Path -Parent $PSScriptRoot
$approvalPath = Resolve-Required $PublicReleaseApproval 'PUBLIC-RELEASE.json'
$approval = Get-Content -LiteralPath $approvalPath -Raw -Encoding UTF8 | ConvertFrom-Json
if ($approval.schema -ne 'webcom-public-release-v1' -or -not [bool]$approval.approvedForPublicRelease -or $approval.channel -ne 'stable') {
    Fail 'approval record is not an approved Stable public release'
}
$version = [string]$approval.version
if ($version -notmatch '^\d{1,4}\.\d{1,4}\.\d{1,4}$') { Fail 'approved version is not a Stable three-part version' }
$stableUrl = PublicHttps $StableManifestUrl 'StableManifestUrl'
foreach ($name in @('product','repository','support','security','privacy','releaseNotes')) {
    PublicHttps ([string]$approval.publicUrls.$name) "approval public URL $name" | Out-Null
}

$outRoot = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputDirectory)
New-Item -ItemType Directory -Path $outRoot -Force | Out-Null
$bundle = Join-Path $outRoot ("WebCom-$version-public")
if (Test-Path -LiteralPath $bundle) {
    if (-not $Force) { Fail "publication directory already exists: $bundle" }
    Remove-Item -LiteralPath $bundle -Recurse -Force
}
New-Item -ItemType Directory -Path $bundle -Force | Out-Null

$installerSource = Resolve-Required ([string]$approval.artifacts.installer.path) 'approved installer'
$installerName = Split-Path -Leaf $installerSource
if ($installerName -ne "WebCom-Setup-$version-x64.exe") { Fail 'approved installer filename does not match the Stable version' }
if ((Sha256 $installerSource) -ne ([string]$approval.artifacts.installer.sha256).ToLowerInvariant()) { Fail 'approved installer hash changed' }
if ((Get-Item -LiteralPath $installerSource).Length -ne [int64]$approval.artifacts.installer.bytes) { Fail 'approved installer size changed' }
$sig = Get-AuthenticodeSignature -LiteralPath $installerSource
if ($sig.Status -ne [System.Management.Automation.SignatureStatus]::Valid -or -not $sig.SignerCertificate) { Fail "approved installer Authenticode status is $($sig.Status)" }
$publisher = CertSha256 $sig.SignerCertificate
if ($publisher -ne ([string]$approval.publisher.certificateSha256).ToLowerInvariant()) { Fail 'approved installer publisher identity changed' }
Copy-Item -LiteralPath $installerSource -Destination (Join-Path $bundle $installerName) -Force

$stableSource = Resolve-Required ([string]$approval.artifacts.stableManifest.path) 'approved Stable manifest'
if ((Sha256 $stableSource) -ne ([string]$approval.artifacts.stableManifest.sha256).ToLowerInvariant()) { Fail 'approved Stable manifest hash changed' }
$stable = Parse-ReleaseManifest $stableSource
if ($stable.version -ne $version -or $stable.channel -ne 'stable' -or $stable.signature -ne 'authenticode') { Fail 'approved Stable manifest identity/signature policy is invalid' }
if ($stable.sha256.ToLowerInvariant() -ne ([string]$approval.artifacts.installer.sha256).ToLowerInvariant() -or [int64]$stable.size -ne [int64]$approval.artifacts.installer.bytes) {
    Fail 'approved Stable manifest package identity differs from approved installer'
}
if ($stable.publisher_sha256.ToLowerInvariant() -ne $publisher) { Fail 'approved Stable manifest publisher pin differs from approved installer' }
$packageUrl = PublicHttps $stable.url 'Stable manifest package URL'
Copy-Item -LiteralPath $stableSource -Destination (Join-Path $bundle 'stable.v2.txt') -Force

$releaseNotesSource = Resolve-Required ([string]$approval.artifacts.releaseNotes.path) 'approved release notes'
if ((Sha256 $releaseNotesSource) -ne ([string]$approval.artifacts.releaseNotes.sha256).ToLowerInvariant()) { Fail 'approved release notes hash changed' }
Copy-Item -LiteralPath $releaseNotesSource -Destination (Join-Path $bundle 'RELEASE-NOTES.md') -Force
$sbomSource = Resolve-Required ([string]$approval.artifacts.sbom.path) 'approved SPDX SBOM'
if ((Sha256 $sbomSource) -ne ([string]$approval.artifacts.sbom.sha256).ToLowerInvariant()) { Fail 'approved SBOM hash changed' }
Copy-Item -LiteralPath $sbomSource -Destination (Join-Path $bundle 'webcom.spdx.json') -Force
$provenanceSource = Resolve-Required ([string]$approval.artifacts.provenance.path) 'approved provenance'
if ((Sha256 $provenanceSource) -ne ([string]$approval.artifacts.provenance.sha256).ToLowerInvariant()) { Fail 'approved provenance hash changed' }
Copy-Item -LiteralPath $provenanceSource -Destination (Join-Path $bundle 'release-provenance.json') -Force

foreach ($doc in @('THIRD-PARTY-NOTICES.md','PRIVACY.md','SECURITY.md','SUPPORT.md')) {
    $source = Resolve-Required (Join-Path $root $doc) $doc
    Copy-Item -LiteralPath $source -Destination (Join-Path $bundle $doc) -Force
}
$licenseName = $null
if ($approval.licensing.file) {
    $licenseSource = Resolve-Required ([string]$approval.licensing.file) 'approved license/terms file'
    if ((Sha256 $licenseSource) -ne ([string]$approval.licensing.sha256).ToLowerInvariant()) { Fail 'approved license/terms hash changed' }
    $licenseName = Split-Path -Leaf $licenseSource
    Copy-Item -LiteralPath $licenseSource -Destination (Join-Path $bundle $licenseName) -Force
}

$public = [ordered]@{
    schema = 'webcom-public-metadata-v1'
    version = $version
    channel = 'stable'
    approvedAt = [string]$approval.approvedAt
    publisher = [ordered]@{ displayName=[string]$approval.publisher.displayName; certificateSha256=$publisher }
    licensing = [ordered]@{ mode=[string]$approval.licensing.mode; file=$licenseName }
    urls = [ordered]@{
        product=[string]$approval.publicUrls.product
        repository=[string]$approval.publicUrls.repository
        support=[string]$approval.publicUrls.support
        security=[string]$approval.publicUrls.security
        privacy=[string]$approval.publicUrls.privacy
        releaseNotes=[string]$approval.publicUrls.releaseNotes
        stableManifest=$stableUrl
    }
    installer = [ordered]@{
        file=$installerName
        url=$packageUrl
        sha256=([string]$approval.artifacts.installer.sha256).ToLowerInvariant()
        bytes=[int64]$approval.artifacts.installer.bytes
        signature='authenticode'
    }
    artifacts = [ordered]@{
        releaseNotes='RELEASE-NOTES.md'
        sbom='webcom.spdx.json'
        provenance='release-provenance.json'
        thirdPartyNotices='THIRD-PARTY-NOTICES.md'
    }
}
$publicPath = Join-Path $bundle 'public-release.json'
$public | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath $publicPath -Encoding UTF8

$releaseBody = @"
# WebCom v$version

WebCom v$version is the approved Stable Windows x64 release.

## Download

- **Installer:** $packageUrl
- **SHA-256:** $($public.installer.sha256)
- **Size:** $($public.installer.bytes) bytes
- **Publisher:** $($public.publisher.displayName)

The installer is Authenticode-signed. Verify the SHA-256 before installation if you downloaded it from a mirror or intermediary.

## Release information

- Product: $($public.urls.product)
- Release notes: $($public.urls.releaseNotes)
- Privacy: $($public.urls.privacy)
- Security: $($public.urls.security)
- Support: $($public.urls.support)

The full changelog is included as `RELEASE-NOTES.md`; SPDX SBOM and release provenance are attached as public release assets.
"@
[IO.File]::WriteAllText((Join-Path $bundle 'GITHUB-RELEASE.md'),$releaseBody,(New-Object Text.UTF8Encoding($false)))

$versionHtml = Html $version
$publisherHtml = Html ([string]$public.publisher.displayName)
$packageHtml = Html $packageUrl
$hashHtml = Html ([string]$public.installer.sha256)
$notesHtml = Html ([string]$public.urls.releaseNotes)
$privacyHtml = Html ([string]$public.urls.privacy)
$securityHtml = Html ([string]$public.urls.security)
$supportHtml = Html ([string]$public.urls.support)
$downloadHtml = @"
<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Download WebCom v$versionHtml</title>
<style>body{font-family:system-ui,-apple-system,"Segoe UI",sans-serif;max-width:760px;margin:64px auto;padding:0 24px;line-height:1.55;color:#171717}a.button{display:inline-block;padding:12px 18px;border-radius:10px;background:#111;color:#fff;text-decoration:none;font-weight:650}code{word-break:break-all;background:#f4f4f4;padding:2px 5px;border-radius:5px}.meta{color:#555}.links a{margin-right:14px}</style></head>
<body><h1>WebCom v$versionHtml</h1><p class="meta">Stable Windows x64 release • Publisher: $publisherHtml</p><p><a class="button" href="$packageHtml">Download WebCom for Windows</a></p><h2>Verify your download</h2><p>SHA-256:<br><code>$hashHtml</code></p><p>Size: $($public.installer.bytes) bytes. The installer is Authenticode-signed.</p><h2>Release information</h2><p class="links"><a href="$notesHtml">Release notes</a><a href="$privacyHtml">Privacy</a><a href="$securityHtml">Security</a><a href="$supportHtml">Support</a></p></body></html>
"@
[IO.File]::WriteAllText((Join-Path $bundle 'download.html'),$downloadHtml,(New-Object Text.UTF8Encoding($false)))

$plan = [ordered]@{
    schema='webcom-publication-plan-v1'
    version=$version
    generatedAt=(Get-Date).ToUniversalTime().ToString('o')
    publishOrder=@(
        [ordered]@{order=1;name='installer-and-release-assets';reason='Make the signed installer and public release page/assets reachable before advertising the update.';installerUrl=$packageUrl;files=@($installerName,'public-release.json','GITHUB-RELEASE.md','RELEASE-NOTES.md','SHA256SUMS.txt','webcom.spdx.json','release-provenance.json','THIRD-PARTY-NOTICES.md')},
        [ordered]@{order=2;name='public-pages';reason='Ensure product, privacy, security, support and release-notes pages are live.';urls=$public.urls},
        [ordered]@{order=3;name='stable-manifest-last';reason='Publish the update manifest only after the signed installer is reachable; this is the activation point for installed browsers.';file='stable.v2.txt';url=$stableUrl;publishLast=$true},
        [ordered]@{order=4;name='live-health-check';reason='Immediately re-download the public manifest and installer and compare them with approval evidence.';command="Test-PublishedRelease.ps1 -PublicReleaseApproval <internal PUBLIC-RELEASE.json> -StableManifestUrl '$stableUrl' -ExpectedVersion '$version'"}
    )
}
$plan | ConvertTo-Json -Depth 12 | Set-Content -LiteralPath (Join-Path $bundle 'PUBLICATION-PLAN.json') -Encoding UTF8

$checksumFiles = Get-ChildItem -LiteralPath $bundle -File | Where-Object { $_.Name -notin @('SHA256SUMS.txt','PUBLICATION-BUNDLE.json') } | Sort-Object Name
$checksumLines = @($checksumFiles | ForEach-Object { "$(Sha256 $_.FullName)  $($_.Name)" })
[IO.File]::WriteAllLines((Join-Path $bundle 'SHA256SUMS.txt'),$checksumLines,(New-Object Text.ASCIIEncoding))

$required = @($installerName,'stable.v2.txt','public-release.json','SHA256SUMS.txt','GITHUB-RELEASE.md','RELEASE-NOTES.md','webcom.spdx.json','release-provenance.json','THIRD-PARTY-NOTICES.md','PRIVACY.md','SECURITY.md','SUPPORT.md','download.html','PUBLICATION-PLAN.json')
if ($licenseName) { $required += $licenseName }
$records = @()
foreach ($file in Get-ChildItem -LiteralPath $bundle -File | Where-Object { $_.Name -ne 'PUBLICATION-BUNDLE.json' } | Sort-Object Name) {
    $records += [ordered]@{ name=$file.Name; sha256=(Sha256 $file.FullName); bytes=$file.Length }
}
$bundleRecord = [ordered]@{
    schema='webcom-publication-bundle-v1'
    createdAt=(Get-Date).ToUniversalTime().ToString('o')
    approvedForPublicRelease=$true
    version=$version
    channel='stable'
    approvalSha256=(Sha256 $approvalPath)
    stableManifestUrl=$stableUrl
    packageUrl=$packageUrl
    requiredFiles=$required
    files=$records
}
$bundleManifestPath = Join-Path $bundle 'PUBLICATION-BUNDLE.json'
$bundleRecord | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath $bundleManifestPath -Encoding UTF8

$verification = Join-Path $outRoot ("WebCom-$version-publication-verification.json")
& (Join-Path $PSScriptRoot 'Test-PublicationBundle.ps1') -BundleDirectory $bundle -PublicReleaseApproval $approvalPath -OutputJson $verification
if ($LASTEXITCODE -ne 0) { Fail "publication-bundle verification exited with $LASTEXITCODE" }

$zip = Join-Path $outRoot ("WebCom-$version-publication.zip")
if (Test-Path -LiteralPath $zip) { Remove-Item -LiteralPath $zip -Force }
Compress-Archive -Path (Join-Path $bundle '*') -DestinationPath $zip -CompressionLevel Optimal
$zipHash = Sha256 $zip
("$zipHash  " + (Split-Path -Leaf $zip)) | Set-Content -LiteralPath ($zip + '.sha256') -Encoding ASCII
Write-Host 'WebCom publication bundle is ready.' -ForegroundColor Green
Write-Host "Directory: $bundle"
Write-Host "ZIP:       $zip"
Write-Host "ZIP SHA:   $zipHash"
Write-Host "Verify:    $verification"
Write-Host 'Publish installer/release assets first and stable.v2.txt last. This command does not upload anything.'
