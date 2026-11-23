[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$BundleDirectory,
    [Parameter(Mandatory=$true)][string]$PublicReleaseApproval,
    [string]$Repository='',
    [string]$Tag='',
    [string]$Target='',
    [switch]$Publish
)
$ErrorActionPreference='Stop'
function Fail([string]$Message){throw "WebCom GitHub release publish failed: $Message"}
function Run-Gh([string[]]$Arguments){& gh @Arguments;if($LASTEXITCODE-ne0){Fail ("gh failed: gh "+($Arguments-join' '))}}
$bundle=(Resolve-Path -LiteralPath $BundleDirectory).Path
$verifyOut=Join-Path (Split-Path -Parent $bundle) 'github-publication-verification.json'
& (Join-Path $PSScriptRoot 'Test-PublicationBundle.ps1') -BundleDirectory $bundle -PublicReleaseApproval $PublicReleaseApproval -OutputJson $verifyOut
if($LASTEXITCODE-ne0){Fail "publication bundle verification exited with $LASTEXITCODE"}
$publicPath=Join-Path $bundle 'public-release.json';if(-not(Test-Path -LiteralPath $publicPath -PathType Leaf)){Fail 'public-release.json not found in bundle'}
$public=Get-Content -LiteralPath $publicPath -Raw -Encoding UTF8|ConvertFrom-Json
if($public.schema-ne'webcom-public-metadata-v1'-or$public.channel-ne'stable'){Fail 'publication bundle is not a Stable WebCom public bundle'}
if(-not$Tag){$Tag='v'+[string]$public.version}
if($Tag-ne('v'+[string]$public.version)){Fail 'Tag must exactly match v<approved-version>'}
if(-not$Repository){
    $uri=[Uri]$public.urls.repository
    if($uri.DnsSafeHost.ToLowerInvariant()-ne'github.com'){Fail 'Repository was not supplied and the approved repository URL is not github.com'}
    $Repository=$uri.AbsolutePath.Trim('/');if($Repository.EndsWith('.git')){$Repository=$Repository.Substring(0,$Repository.Length-4)}
}
if($Repository-notmatch'^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$'){Fail 'Repository must use OWNER/REPO form'}
if(-not(Get-Command gh -ErrorAction SilentlyContinue)){Fail 'GitHub CLI (gh) is not installed or not on PATH'}
Run-Gh @('auth','status')
# The tag must already exist remotely. Do not let release creation silently tag an unreviewed commit.
Run-Gh @('api',"repos/$Repository/git/ref/tags/$Tag")
$existingDraft=$null
$existingOutput=& gh release view $Tag -R $Repository --json isDraft --jq '.isDraft' 2>$null
if($LASTEXITCODE-eq0){$existingDraft=([string]$existingOutput).Trim().ToLowerInvariant() -eq 'true'}
if($null -ne $existingDraft){
    if(-not $existingDraft){Fail "GitHub release $Tag is already published"}
    if(-not $Publish){Fail "GitHub draft release already exists for $Tag; review it and rerun with -Publish to make it live"}
    Run-Gh @('release','edit',$Tag,'-R',$Repository,'--draft=false','--latest')
    Write-Host 'Existing GitHub draft release published and marked Latest.' -ForegroundColor Green
    Write-Host 'Important: publish the Stable update manifest at its configured update URL only after verifying the installer/release assets are reachable.'
    return
}

$notes=Join-Path $bundle 'GITHUB-RELEASE.md';if(-not(Test-Path -LiteralPath $notes -PathType Leaf)){Fail 'GITHUB-RELEASE.md is missing'}
$installer=Join-Path $bundle ([string]$public.installer.file)
$assets=@($installer,(Join-Path $bundle 'SHA256SUMS.txt'),(Join-Path $bundle 'public-release.json'),(Join-Path $bundle 'webcom.spdx.json'),(Join-Path $bundle 'release-provenance.json'),(Join-Path $bundle 'stable.v2.txt'),(Join-Path $bundle 'THIRD-PARTY-NOTICES.md'))
foreach($asset in $assets){if(-not(Test-Path -LiteralPath $asset -PathType Leaf)){Fail "release asset is missing: $asset"}}
$args=@('release','create',$Tag)+$assets+@('-R',$Repository,'--verify-tag','--title',("WebCom "+$public.version),'--notes-file',$notes,'--draft')
if($Target){$args+=@('--target',$Target)}
Run-Gh $args
Write-Host "GitHub draft release created for $Repository $Tag with all verified assets." -ForegroundColor Green
if($Publish){
    Run-Gh @('release','edit',$Tag,'-R',$Repository,'--draft=false','--latest')
    Write-Host 'GitHub release published and marked Latest.' -ForegroundColor Green
}else{
    Write-Host 'Release remains a draft. Review it, then rerun with -Publish only when ready.' -ForegroundColor Yellow
}
Write-Host 'Important: publish the Stable update manifest at its configured update URL only after the installer/release assets are live.'
