[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$ReleaseCandidateReport,
    [Parameter(Mandatory=$true)][string]$Installer,
    [Parameter(Mandatory=$true)][string]$Reviewer,
    [Parameter(Mandatory=$true)][switch]$NarratorAndUiAutomationPassed,
    [Parameter(Mandatory=$true)][switch]$Dpi100Passed,
    [Parameter(Mandatory=$true)][switch]$Dpi125Passed,
    [Parameter(Mandatory=$true)][switch]$Dpi150Passed,
    [Parameter(Mandatory=$true)][switch]$Dpi200Passed,
    [Parameter(Mandatory=$true)][switch]$MixedMonitorDpiPassed,
    [Parameter(Mandatory=$true)][switch]$PerUserUpdateInstallPassed,
    [Parameter(Mandatory=$true)][switch]$MachineUpdateInstallPassed,
    [Parameter(Mandatory=$true)][switch]$PortableUpdateBlockedPassed,
    [Parameter(Mandatory=$true)][switch]$CancelledInstallRecoveryPassed,
    [Parameter(Mandatory=$true)][switch]$BackgroundUpdateSchedulingPassed,
    [Parameter(Mandatory=$true)][switch]$MultiProfileUpdateLockPassed,
    [Parameter(Mandatory=$true)][switch]$FullProfileBackupRestorePassed,
    [Parameter(Mandatory=$true)][switch]$PrivacyLightBackupRestorePassed,
    [Parameter(Mandatory=$true)][switch]$BackupSecretsExcludedPassed,
    [Parameter(Mandatory=$true)][switch]$SearchProviderChoicePassed,
    [Parameter(Mandatory=$true)][switch]$PrivacyCleanupPassed,
    [Parameter(Mandatory=$true)][switch]$CoreBrowsingSmokePassed,
    [string]$Notes='',
    [string]$OutputJson=''
)
$ErrorActionPreference='Stop'
function Fail([string]$Message){throw "WebCom manual acceptance report failed: $Message"}
function Sha256([string]$Path){return (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()}
if([Environment]::OSVersion.Platform -ne [PlatformID]::Win32NT){Fail 'manual acceptance evidence must be recorded on Windows'}
if([string]::IsNullOrWhiteSpace($Reviewer)){Fail 'Reviewer is required'}
$rcPath=(Resolve-Path -LiteralPath $ReleaseCandidateReport).Path
$installerPath=(Resolve-Path -LiteralPath $Installer).Path
$rc=Get-Content -LiteralPath $rcPath -Raw -Encoding UTF8|ConvertFrom-Json
if($rc.schema -ne 'webcom-release-candidate-v1' -or -not [bool]$rc.readyForPublicReleaseReview){Fail 'ReleaseCandidateReport is not ready for public-release review'}
$installerHash=Sha256 $installerPath
if($installerHash -ne ([string]$rc.currentInstaller.sha256).ToLowerInvariant()){Fail 'Installer does not match the Release Candidate report'}
$checks=[ordered]@{
    coreBrowsingSmoke=[bool]$CoreBrowsingSmokePassed
    narratorAndUiAutomation=[bool]$NarratorAndUiAutomationPassed
    dpi100=[bool]$Dpi100Passed;dpi125=[bool]$Dpi125Passed;dpi150=[bool]$Dpi150Passed;dpi200=[bool]$Dpi200Passed;mixedMonitorDpi=[bool]$MixedMonitorDpiPassed
    perUserUpdateInstall=[bool]$PerUserUpdateInstallPassed;machineUpdateInstall=[bool]$MachineUpdateInstallPassed;portableUpdateBlocked=[bool]$PortableUpdateBlockedPassed;cancelledInstallRecovery=[bool]$CancelledInstallRecoveryPassed
    backgroundUpdateScheduling=[bool]$BackgroundUpdateSchedulingPassed;multiProfileUpdateLock=[bool]$MultiProfileUpdateLockPassed
    fullProfileBackupRestore=[bool]$FullProfileBackupRestorePassed;privacyLightBackupRestore=[bool]$PrivacyLightBackupRestorePassed;backupSecretsExcluded=[bool]$BackupSecretsExcludedPassed
    searchProviderChoice=[bool]$SearchProviderChoicePassed
    privacyCleanup=[bool]$PrivacyCleanupPassed
}
$failed=@($checks.GetEnumerator()|Where-Object{-not $_.Value}|ForEach-Object{$_.Key})
if($failed.Count){Fail ('manual acceptance has failed/unconfirmed checks: '+($failed -join ', '))}
if(-not $OutputJson){$OutputJson=Join-Path (Split-Path -Parent $rcPath) 'manual-acceptance.json'}
$output=$ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputJson)
$report=[ordered]@{schema='webcom-manual-acceptance-v1';recordedAt=(Get-Date).ToUniversalTime().ToString('o');allPassed=$true;version=[string]$rc.version;reviewer=$Reviewer;installer=[ordered]@{path=$installerPath;sha256=$installerHash};releaseCandidate=[ordered]@{path=$rcPath;sha256=(Sha256 $rcPath)};checks=$checks;notes=$Notes}
$report|ConvertTo-Json -Depth 10|Set-Content -LiteralPath $output -Encoding UTF8
$hash=Sha256 $output
("$hash  "+(Split-Path -Leaf $output))|Set-Content -LiteralPath ($output+'.sha256') -Encoding ASCII
Write-Host 'WebCom manual acceptance evidence recorded.' -ForegroundColor Green
Write-Host "Report: $output"
Write-Host "SHA256: $hash"
