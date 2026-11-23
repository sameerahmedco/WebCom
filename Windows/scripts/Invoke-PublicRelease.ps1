[CmdletBinding()]
param(
    [string]$Version='3.0.0',
    [Parameter(Mandatory=$true)][string]$StableManifestUrl,
    [Parameter(Mandatory=$true)][string]$PackageUrl,
    [Parameter(Mandatory=$true)][string]$PublisherSha256,
    [Parameter(Mandatory=$true)][string]$SigningCertificateSha1,
    [Parameter(Mandatory=$true)][string]$TimestampUrl,
    [string]$PreviousInstaller='',
    [switch]$NoPreviousSignedBuild,
    [Parameter(Mandatory=$true)][string]$PublisherDisplayName,
    [Parameter(Mandatory=$true)][string]$ProductWebsite,
    [Parameter(Mandatory=$true)][string]$RepositoryUrl,
    [Parameter(Mandatory=$true)][string]$SupportUrl,
    [Parameter(Mandatory=$true)][string]$SecurityUrl,
    [Parameter(Mandatory=$true)][string]$PrivacyUrl,
    [Parameter(Mandatory=$true)][string]$ReleaseNotesUrl,
    [Parameter(Mandatory=$true)][ValidateSet('OpenSource','Proprietary')][string]$LicenseMode,
    [string]$LicenseFile='',
    [string]$ReleaseNotesFile='',
    [Parameter(Mandatory=$true)][string]$LaunchEnvironmentReport,
    [string]$ManualAcceptanceReport='',
    [switch]$UseExistingCandidate,
    [switch]$PrepareOnly,
    [ValidateRange(1,100)][int]$MemorySamples=10,
    [ValidateRange(1,3600)][int]$MemoryWarmupSeconds=5,
    [ValidateRange(1,300)][double]$WorkingSetBudgetMiB=300,
    [ValidateRange(0,1048576)][double]$PrivateCommitBudgetMiB=0,
    [string]$OutputDir='release'
)

$ErrorActionPreference='Stop'
function Fail([string]$Message){throw "WebCom public release workflow failed: $Message"}
function Sha256([string]$Path){return (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()}
function Resolve-Required([string]$Path,[string]$Label){if(-not (Test-Path -LiteralPath $Path -PathType Leaf)){Fail "$Label not found: $Path"};return (Resolve-Path -LiteralPath $Path).Path}
if ([Environment]::OSVersion.Platform -ne [PlatformID]::Win32NT) { Fail 'this workflow must execute on Windows' }
$identity=[Security.Principal.WindowsIdentity]::GetCurrent();$principal=New-Object Security.Principal.WindowsPrincipal($identity)
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) { Fail 'run this workflow from an elevated PowerShell session because public-release sign-off requires the machine-install gate' }
if ($PreviousInstaller -and $NoPreviousSignedBuild) { Fail 'use PreviousInstaller or NoPreviousSignedBuild, not both' }
if (-not $PreviousInstaller -and -not $NoPreviousSignedBuild) { Fail 'supply PreviousInstaller, or explicitly pass -NoPreviousSignedBuild for the first signed release' }
if ($Version -notmatch '^\d{1,4}\.\d{1,4}\.\d{1,4}$') { Fail 'public Stable version must be a three-part semantic version' }
if ($ManualAcceptanceReport -and -not $UseExistingCandidate) { Fail 'ManualAcceptanceReport must be finalized against the already-built candidate; rerun with -UseExistingCandidate after recording manual acceptance.' }

$root=Split-Path -Parent $PSScriptRoot
$out=$ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputDir)
New-Item -ItemType Directory -Path $out -Force | Out-Null
$launchEnvironmentPath=Resolve-Required $LaunchEnvironmentReport 'launch-environment report'
$launchEnvironment=Get-Content -LiteralPath $launchEnvironmentPath -Raw -Encoding UTF8|ConvertFrom-Json
if($launchEnvironment.schema -ne 'webcom-launch-environment-v1' -or -not [bool]$launchEnvironment.ready){Fail 'LaunchEnvironmentReport is not ready'}
if($launchEnvironment.version -ne $Version){Fail 'LaunchEnvironmentReport version differs from this release'}
if(([string]$launchEnvironment.signing.publisherSha256).ToLowerInvariant() -ne $PublisherSha256.ToLowerInvariant()){Fail 'LaunchEnvironmentReport publisher fingerprint differs from this release'}

$installer=Join-Path $out "WebCom-Setup-$Version-x64.exe"
$manifest=Join-Path $out 'stable.v2.txt'
$acceptance=Join-Path $out 'acceptance'
$rc=Join-Path $acceptance 'release-candidate.json'

if(-not $UseExistingCandidate){
    Write-Host '=== Phase 1/2: build and sign exact Release Candidate ===' -ForegroundColor Cyan
    & (Join-Path $PSScriptRoot 'Build-ReleaseCandidate.ps1') -Version $Version -Channel stable `
        -StableManifestUrl $StableManifestUrl -PackageUrl $PackageUrl -PublisherSha256 $PublisherSha256 `
        -SigningCertificateSha1 $SigningCertificateSha1 -TimestampUrl $TimestampUrl -OutputDir $out
    if ($LASTEXITCODE -ne 0) { Fail "candidate build exited with $LASTEXITCODE" }
    Resolve-Required $installer 'candidate installer'|Out-Null;Resolve-Required $manifest 'Stable manifest'|Out-Null

    Write-Host '=== Phase 2/2: run mandatory real-Windows Release Candidate gates ===' -ForegroundColor Cyan
    $testArgs=@{CurrentInstaller=$installer;StableManifest=$manifest;ExpectedPublisherSha256=$PublisherSha256;ExpectedVersion=$Version;RunMachineInstall=$true;MemorySamples=$MemorySamples;MemoryWarmupSeconds=$MemoryWarmupSeconds;WorkingSetBudgetMiB=$WorkingSetBudgetMiB;PrivateCommitBudgetMiB=$PrivateCommitBudgetMiB;OutputDirectory=$acceptance}
    if($PreviousInstaller){$testArgs.PreviousInstaller=$PreviousInstaller}else{$testArgs.NoPreviousSignedBuild=$true}
    & (Join-Path $PSScriptRoot 'Test-ReleaseCandidate.ps1') @testArgs
    if ($LASTEXITCODE -ne 0) { Fail "Release Candidate gate exited with $LASTEXITCODE" }
    Resolve-Required $rc 'release-candidate.json'|Out-Null
}else{
    Resolve-Required $installer 'existing candidate installer'|Out-Null;Resolve-Required $manifest 'existing Stable manifest'|Out-Null;Resolve-Required $rc 'existing Release Candidate report'|Out-Null
}

$rcObject=Get-Content -LiteralPath $rc -Raw -Encoding UTF8|ConvertFrom-Json
if($rcObject.schema -ne 'webcom-release-candidate-v1' -or -not [bool]$rcObject.readyForPublicReleaseReview){Fail 'candidate is not ready for manual public-release review'}
if((Sha256 $installer) -ne ([string]$rcObject.currentInstaller.sha256).ToLowerInvariant()){Fail 'candidate installer differs from the Release Candidate report'}

if($PrepareOnly -or -not $ManualAcceptanceReport){
    $pending=Join-Path $out 'LAUNCH-CANDIDATE-PENDING.json'
    $record=[ordered]@{schema='webcom-launch-candidate-pending-v1';generatedAt=(Get-Date).ToUniversalTime().ToString('o');version=$Version;manualAcceptanceRequired=$true;installer=[ordered]@{path=$installer;sha256=(Sha256 $installer)};stableManifest=[ordered]@{path=$manifest;sha256=(Sha256 $manifest)};releaseCandidate=[ordered]@{path=$rc;sha256=(Sha256 $rc)};launchEnvironment=[ordered]@{path=$launchEnvironmentPath;sha256=(Sha256 $launchEnvironmentPath)};nextStep='Run New-ManualAcceptanceReport.ps1 against this exact installer/RC, then rerun Invoke-PublicRelease.ps1 with -UseExistingCandidate -ManualAcceptanceReport.'}
    $record|ConvertTo-Json -Depth 8|Set-Content -LiteralPath $pending -Encoding UTF8
    $hash=Sha256 $pending;("$hash  "+(Split-Path -Leaf $pending))|Set-Content -LiteralPath ($pending+'.sha256') -Encoding ASCII
    Write-Host ''
    Write-Host 'WebCom launch candidate prepared; Stable approval is intentionally pending manual acceptance.' -ForegroundColor Yellow
    Write-Host "Candidate: $installer"
    Write-Host "Release Candidate: $rc"
    Write-Host "Pending record: $pending"
    Write-Host 'No PUBLIC-RELEASE.json was created.'
    return
}

$manualPath=Resolve-Required $ManualAcceptanceReport 'manual-acceptance report'
Write-Host '=== Finalize: promote exact manually accepted candidate ===' -ForegroundColor Cyan
$approval=Join-Path $out 'PUBLIC-RELEASE.json'
$approveArgs=@{ReleaseCandidateReport=$rc;CurrentInstaller=$installer;StableManifest=$manifest;LaunchEnvironmentReport=$launchEnvironmentPath;ManualAcceptanceReport=$manualPath;ExpectedPublisherSha256=$PublisherSha256;ExpectedVersion=$Version;PublisherDisplayName=$PublisherDisplayName;ProductWebsite=$ProductWebsite;RepositoryUrl=$RepositoryUrl;SupportUrl=$SupportUrl;SecurityUrl=$SecurityUrl;PrivacyUrl=$PrivacyUrl;ReleaseNotesUrl=$ReleaseNotesUrl;LicenseMode=$LicenseMode;Output=$approval}
if($LicenseFile){$approveArgs.LicenseFile=$LicenseFile};if($ReleaseNotesFile){$approveArgs.ReleaseNotesFile=$ReleaseNotesFile}
& (Join-Path $PSScriptRoot 'Approve-PublicRelease.ps1') @approveArgs
if($LASTEXITCODE -ne 0){Fail "public-release approval exited with $LASTEXITCODE"}

$evidenceOut=Join-Path $out 'evidence'
& (Join-Path $PSScriptRoot 'New-ReleaseEvidenceBundle.ps1') -PublicReleaseApproval $approval -RepositoryRoot $root -OutputDirectory $evidenceOut
if($LASTEXITCODE -ne 0){Fail "release-evidence bundling exited with $LASTEXITCODE"}
$evidenceZip=Join-Path $evidenceOut ("WebCom-$Version-public-release-evidence.zip");Resolve-Required $evidenceZip 'release-evidence ZIP'|Out-Null
$runReport=Join-Path $out 'PUBLIC-RELEASE-RUN.json'
$run=[ordered]@{schema='webcom-public-release-run-v2';completedAt=(Get-Date).ToUniversalTime().ToString('o');version=$Version;publicationPerformed=$false;installer=[ordered]@{path=$installer;sha256=(Sha256 $installer)};stableManifest=[ordered]@{path=$manifest;sha256=(Sha256 $manifest)};releaseCandidate=[ordered]@{path=$rc;sha256=(Sha256 $rc)};launchEnvironment=[ordered]@{path=$launchEnvironmentPath;sha256=(Sha256 $launchEnvironmentPath)};manualAcceptance=[ordered]@{path=$manualPath;sha256=(Sha256 $manualPath)};approval=[ordered]@{path=$approval;sha256=(Sha256 $approval)};evidence=[ordered]@{path=$evidenceZip;sha256=(Sha256 $evidenceZip)}}
$run|ConvertTo-Json -Depth 8|Set-Content -LiteralPath $runReport -Encoding UTF8;$runHash=Sha256 $runReport;("$runHash  "+(Split-Path -Leaf $runReport))|Set-Content -LiteralPath ($runReport+'.sha256') -Encoding ASCII
Write-Host ''
Write-Host 'WebCom public-release approval completed for the exact manually accepted candidate.' -ForegroundColor Green
Write-Host "Approval: $approval";Write-Host "Evidence: $evidenceZip";Write-Host "Run report: $runReport"
Write-Host 'No artifact was uploaded. Publish the approved files manually, then run Test-PublishedRelease.ps1.'
