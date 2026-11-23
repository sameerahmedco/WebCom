[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$Config,
    [string]$ManualAcceptanceReport='',
    [switch]$UseExistingCandidate,
    [switch]$PrepareOnly
)
$ErrorActionPreference='Stop'
function Fail([string]$Message){throw "WebCom configured launch failed: $Message"}
$root=Split-Path -Parent $PSScriptRoot
$configPath=(Resolve-Path -LiteralPath $Config).Path
$cfg=Get-Content -LiteralPath $configPath -Raw -Encoding UTF8|ConvertFrom-Json
if($cfg.schema -ne 'webcom-launch-config-v1'){Fail 'launch config has an unsupported schema'}
$out=if([IO.Path]::IsPathRooted([string]$cfg.outputDir)){[string]$cfg.outputDir}else{Join-Path $root ([string]$cfg.outputDir)}
New-Item -ItemType Directory -Path $out -Force|Out-Null
$envReport=Join-Path $out 'launch-environment.json'
& (Join-Path $PSScriptRoot 'Test-LaunchEnvironment.ps1') -Config $configPath -OutputJson $envReport
if($LASTEXITCODE -ne 0){Fail "launch-environment preflight exited with $LASTEXITCODE"}
$args=@{Version=[string]$cfg.version;StableManifestUrl=[string]$cfg.stableManifestUrl;PackageUrl=[string]$cfg.packageUrl;PublisherSha256=[string]$cfg.publisherSha256;SigningCertificateSha1=[string]$cfg.signingCertificateSha1;TimestampUrl=[string]$cfg.timestampUrl;PublisherDisplayName=[string]$cfg.publisherDisplayName;ProductWebsite=[string]$cfg.productWebsite;RepositoryUrl=[string]$cfg.repositoryUrl;SupportUrl=[string]$cfg.supportUrl;SecurityUrl=[string]$cfg.securityUrl;PrivacyUrl=[string]$cfg.privacyUrl;ReleaseNotesUrl=[string]$cfg.releaseNotesUrl;LicenseMode=[string]$cfg.licenseMode;LaunchEnvironmentReport=$envReport;MemorySamples=[int]$cfg.memorySamples;MemoryWarmupSeconds=[int]$cfg.memoryWarmupSeconds;WorkingSetBudgetMiB=[double]$cfg.workingSetBudgetMiB;PrivateCommitBudgetMiB=[double]$cfg.privateCommitBudgetMiB;OutputDir=$out}
function Resolve-ConfigPath([string]$Value){if(-not $Value){return ''};if([IO.Path]::IsPathRooted($Value)){return $Value};return Join-Path $root $Value}
if([string]$cfg.previousInstaller){$args.PreviousInstaller=Resolve-ConfigPath ([string]$cfg.previousInstaller)}elseif([bool]$cfg.noPreviousSignedBuild){$args.NoPreviousSignedBuild=$true}else{Fail 'configure previousInstaller or noPreviousSignedBuild'}
if([string]$cfg.licenseFile){$args.LicenseFile=Resolve-ConfigPath ([string]$cfg.licenseFile)}
if([string]$cfg.releaseNotesFile){$args.ReleaseNotesFile=Resolve-ConfigPath ([string]$cfg.releaseNotesFile)}
if($ManualAcceptanceReport){$args.ManualAcceptanceReport=Resolve-ConfigPath $ManualAcceptanceReport}
if($UseExistingCandidate){$args.UseExistingCandidate=$true};if($PrepareOnly){$args.PrepareOnly=$true}
& (Join-Path $PSScriptRoot 'Invoke-PublicRelease.ps1') @args
