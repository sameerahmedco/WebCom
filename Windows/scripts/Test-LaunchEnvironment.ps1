[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$Config,
    [string]$OutputJson = ''
)

$ErrorActionPreference='Stop'
function Fail([string]$Message){throw "WebCom launch-environment preflight failed: $Message"}
function Sha256([string]$Path){return (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()}
function CertSha256($Certificate){
    $sha=[Security.Cryptography.SHA256]::Create()
    try{return ([BitConverter]::ToString($sha.ComputeHash($Certificate.RawData))).Replace('-','').ToLowerInvariant()}
    finally{$sha.Dispose()}
}
function Is-Placeholder([string]$Value){
    if([string]::IsNullOrWhiteSpace($Value)){return $true}
    return $Value -match 'REPLACE|example\.(com|org|net)|\.invalid(?:/|$)|localhost|127\.0\.0\.1|::1'
}
function Require-PublicHttps([string]$Value,[string]$Label,[switch]$Probe){
    $uri=$null
    if(-not [Uri]::TryCreate($Value,[UriKind]::Absolute,[ref]$uri) -or $uri.Scheme -ne 'https'){Fail "$Label must be an absolute HTTPS URL"}
    if(Is-Placeholder $uri.AbsoluteUri){Fail "$Label still contains a placeholder/non-public host"}
    $status=$null
    if($Probe){
        try{
            $response=Invoke-WebRequest -Uri $uri.AbsoluteUri -Method Head -MaximumRedirection 5 -UseBasicParsing -ErrorAction Stop
            $status=[int]$response.StatusCode
            if($status -lt 200 -or $status -ge 400){Fail "$Label returned HTTP $status"}
        }catch{
            try{
                $response=Invoke-WebRequest -Uri $uri.AbsoluteUri -Method Get -MaximumRedirection 5 -UseBasicParsing -ErrorAction Stop
                $status=[int]$response.StatusCode
                if($status -lt 200 -or $status -ge 400){Fail "$Label returned HTTP $status"}
            }catch{Fail "$Label is not reachable over HTTPS: $($_.Exception.Message)"}
        }
    }
    return [ordered]@{url=$uri.AbsoluteUri;status=$status}
}
function Find-InnoCompiler(){
    foreach($candidate in @(
        "${env:ProgramFiles(x86)}\Inno Setup 7\ISCC.exe",
        "$env:ProgramFiles\Inno Setup 7\ISCC.exe",
        "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
        "$env:ProgramFiles\Inno Setup 6\ISCC.exe"
    )){if($candidate -and (Test-Path -LiteralPath $candidate -PathType Leaf)){return (Resolve-Path -LiteralPath $candidate).Path}}
    return $null
}
function Find-SignTool(){
    $kits=Join-Path ${env:ProgramFiles(x86)} 'Windows Kits\10\bin'
    if(-not (Test-Path -LiteralPath $kits -PathType Container)){return $null}
    $found=Get-ChildItem -LiteralPath $kits -Filter signtool.exe -Recurse -ErrorAction SilentlyContinue |
        Where-Object {$_.FullName -match '\\x64\\signtool\.exe$'} |
        Sort-Object FullName -Descending | Select-Object -First 1
    return $(if($found){$found.FullName}else{$null})
}
function Find-WebView2Runtime(){
    $guid='{F3017226-FE2A-4295-8BDF-00C72A1A7EAC}'
    $paths=@(
        "HKLM:\SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\$guid",
        "HKLM:\SOFTWARE\Microsoft\EdgeUpdate\Clients\$guid",
        "HKCU:\SOFTWARE\Microsoft\EdgeUpdate\Clients\$guid"
    )
    foreach($path in $paths){
        if(Test-Path -LiteralPath $path){
            $value=(Get-ItemProperty -LiteralPath $path -ErrorAction SilentlyContinue).pv
            if($value -and $value -ne '0.0.0.0'){return [ordered]@{registryPath=$path;version=[string]$value}}
        }
    }
    return $null
}
function Resolve-ConfigPath([string]$Root,[string]$Value){
    if([string]::IsNullOrWhiteSpace($Value)){return ''}
    if([IO.Path]::IsPathRooted($Value)){return $Value}
    return Join-Path $Root $Value
}
function Verify-SourceManifest([string]$Root){
    $manifest=Join-Path $Root 'docs\source-hashes.sha256'
    if(-not (Test-Path -LiteralPath $manifest -PathType Leaf)){Fail 'docs/source-hashes.sha256 is missing'}
    $count=0
    foreach($line in Get-Content -LiteralPath $manifest -Encoding UTF8){
        if(-not $line.Trim()){continue}
        if($line -notmatch '^([0-9a-fA-F]{64})\s\s(.+)$'){Fail "invalid source-manifest line: $line"}
        $expected=$Matches[1].ToLowerInvariant();$relative=$Matches[2]
        $path=Join-Path $Root ($relative -replace '^\.\\?','')
        if(-not (Test-Path -LiteralPath $path -PathType Leaf)){Fail "source-manifest file missing: $relative"}
        if((Sha256 $path) -ne $expected){Fail "source-manifest hash mismatch: $relative"}
        ++$count
    }
    if($count -lt 200){Fail 'source-manifest coverage is unexpectedly small'}
    return [ordered]@{entries=$count;sha256=(Sha256 $manifest)}
}

if([Environment]::OSVersion.Platform -ne [PlatformID]::Win32NT){Fail 'launch environment validation must execute on Windows'}
$identity=[Security.Principal.WindowsIdentity]::GetCurrent()
$principal=New-Object Security.Principal.WindowsPrincipal($identity)
if(-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)){Fail 'run launch validation from an elevated PowerShell session; machine-install acceptance is mandatory'}
if(-not [Environment]::Is64BitProcess){Fail 'launch validation must run from 64-bit PowerShell'}
$configPath=(Resolve-Path -LiteralPath $Config).Path
$cfg=Get-Content -LiteralPath $configPath -Raw -Encoding UTF8 | ConvertFrom-Json
if($cfg.schema -ne 'webcom-launch-config-v1'){Fail 'release config has an unsupported schema'}
if([string]$cfg.version -notmatch '^\d{1,4}\.\d{1,4}\.\d{1,4}$'){Fail 'version must be a three-part Stable semantic version'}
if([string]$cfg.publisherSha256 -notmatch '^[0-9A-Fa-f]{64}$'){Fail 'publisherSha256 must be 64 hexadecimal characters'}
if([string]$cfg.signingCertificateSha1 -notmatch '^[0-9A-Fa-f]{40}$'){Fail 'signingCertificateSha1 must be 40 hexadecimal characters'}
if(Is-Placeholder ([string]$cfg.publisherDisplayName)){Fail 'publisherDisplayName is still a placeholder'}
if($cfg.licenseMode -notin @('OpenSource','Proprietary')){Fail 'licenseMode must be OpenSource or Proprietary'}
if([bool]$cfg.noPreviousSignedBuild -and [string]$cfg.previousInstaller){Fail 'set previousInstaller or noPreviousSignedBuild, not both'}
if(-not [bool]$cfg.noPreviousSignedBuild -and -not [string]$cfg.previousInstaller){Fail 'previousInstaller is required after the first signed release'}

$root=Split-Path -Parent $PSScriptRoot
$sourceManifest=Verify-SourceManifest $root
$publicPages=[ordered]@{}
foreach($entry in @(
    @('productWebsite',[string]$cfg.productWebsite),@('repositoryUrl',[string]$cfg.repositoryUrl),
    @('supportUrl',[string]$cfg.supportUrl),@('securityUrl',[string]$cfg.securityUrl),
    @('privacyUrl',[string]$cfg.privacyUrl),@('releaseNotesUrl',[string]$cfg.releaseNotesUrl)
)){$publicPages[$entry[0]]=Require-PublicHttps $entry[1] $entry[0] -Probe}
$stable=Require-PublicHttps ([string]$cfg.stableManifestUrl) 'stableManifestUrl'
$package=Require-PublicHttps ([string]$cfg.packageUrl) 'packageUrl'
$timestamp=Require-PublicHttps ([string]$cfg.timestampUrl) 'timestampUrl'

$vswhere=Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio\Installer\vswhere.exe'
if(-not (Test-Path -LiteralPath $vswhere -PathType Leaf)){Fail 'Visual Studio vswhere.exe not found'}
$vsPath=& $vswhere -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
if($LASTEXITCODE -ne 0 -or -not $vsPath){Fail 'Visual Studio/MSVC C++ tools are not installed'}
$vsPath=@($vsPath)[0].Trim()
$cmake=Get-Command cmake.exe -ErrorAction SilentlyContinue
if(-not $cmake){$cmakePath=Join-Path $vsPath 'Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin\cmake.exe'}else{$cmakePath=$cmake.Source}
$ninja=Get-Command ninja.exe -ErrorAction SilentlyContinue
if(-not $ninja){$ninjaPath=Join-Path $vsPath 'Common7\IDE\CommonExtensions\Microsoft\CMake\Ninja\ninja.exe'}else{$ninjaPath=$ninja.Source}
foreach($tool in @($cmakePath,$ninjaPath)){if(-not (Test-Path -LiteralPath $tool -PathType Leaf)){Fail "required build tool missing: $tool"}}
$inno=Find-InnoCompiler;if(-not $inno){Fail 'Inno Setup 7/6 compiler not found'}
$signtool=Find-SignTool;if(-not $signtool){Fail 'Windows SDK signtool.exe not found'}
$runtime=Find-WebView2Runtime;if(-not $runtime){Fail 'Microsoft Edge WebView2 Evergreen Runtime not found'}

$sha1=([string]$cfg.signingCertificateSha1).Replace(' ','').ToUpperInvariant()
$cert=$null
$certStore=''
foreach($store in @('Cert:\CurrentUser\My','Cert:\LocalMachine\My')){
    $candidate=Get-ChildItem -LiteralPath $store -ErrorAction SilentlyContinue | Where-Object {$_.Thumbprint -eq $sha1} | Select-Object -First 1
    if($candidate){$cert=$candidate;$certStore=$store;break}
}
if(-not $cert){Fail 'configured signing certificate was not found in CurrentUser/My or LocalMachine/My'}
if(-not $cert.HasPrivateKey){Fail 'configured signing certificate has no accessible private key'}
$certSha256=CertSha256 $cert
if($certSha256 -ne ([string]$cfg.publisherSha256).ToLowerInvariant()){Fail 'publisherSha256 does not match the configured signing certificate'}
if($cert.NotAfter.ToUniversalTime() -le [DateTime]::UtcNow.AddDays(14)){Fail 'signing certificate expires in less than 14 days'}

$releaseNotesPath=Resolve-ConfigPath $root ([string]$cfg.releaseNotesFile)
if(-not (Test-Path -LiteralPath $releaseNotesPath -PathType Leaf)){Fail 'releaseNotesFile not found'}
$licensePath=$null
if($cfg.licenseMode -eq 'OpenSource'){
    if(-not [string]$cfg.licenseFile){Fail 'OpenSource launch config requires licenseFile'}
    $licensePath=Resolve-ConfigPath $root ([string]$cfg.licenseFile)
    if(-not (Test-Path -LiteralPath $licensePath -PathType Leaf) -or (Get-Item -LiteralPath $licensePath).Length -le 0){Fail 'OpenSource license file is missing or empty'}
}
if([string]$cfg.previousInstaller){
    $previous=Resolve-ConfigPath $root ([string]$cfg.previousInstaller)
    if(-not (Test-Path -LiteralPath $previous -PathType Leaf)){Fail 'previousInstaller does not exist'}
}
$drive=[IO.DriveInfo]::new(([IO.Path]::GetPathRoot($root)))
if($drive.AvailableFreeSpace -lt 5GB){Fail 'less than 5 GiB free space is available on the release drive'}

if(-not $OutputJson){$OutputJson=Join-Path $root 'launch-environment.json'}
$output=$ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputJson)
$parent=Split-Path -Parent $output;if($parent){New-Item -ItemType Directory -Path $parent -Force | Out-Null}
$report=[ordered]@{
    schema='webcom-launch-environment-v1';checkedAt=(Get-Date).ToUniversalTime().ToString('o');ready=$true;version=[string]$cfg.version;
    config=[ordered]@{path=$configPath;sha256=(Sha256 $configPath)};
    sourceManifest=$sourceManifest;
    windows=[ordered]@{version=[Environment]::OSVersion.VersionString;is64BitProcess=[Environment]::Is64BitProcess;elevated=$true;freeGiB=[math]::Round($drive.AvailableFreeSpace/1GB,2)};
    toolchain=[ordered]@{visualStudio=$vsPath;cmake=$cmakePath;ninja=$ninjaPath;innoSetup=$inno;signTool=$signtool;webView2RuntimeVersion=$runtime.version;webView2RegistryPath=$runtime.registryPath};
    signing=[ordered]@{certificateStore=$certStore;subject=$cert.Subject;thumbprintSha1=$cert.Thumbprint;publisherSha256=$certSha256;notAfter=$cert.NotAfter.ToUniversalTime().ToString('o');hasPrivateKey=$cert.HasPrivateKey};
    urls=[ordered]@{stableManifest=$stable;package=$package;timestamp=$timestamp;publicPages=$publicPages};
    licensing=[ordered]@{mode=[string]$cfg.licenseMode;licenseFile=$licensePath;releaseNotesFile=$releaseNotesPath}
}
$report|ConvertTo-Json -Depth 12|Set-Content -LiteralPath $output -Encoding UTF8
$hash=Sha256 $output
("$hash  "+(Split-Path -Leaf $output))|Set-Content -LiteralPath ($output+'.sha256') -Encoding ASCII
Write-Host 'WebCom launch environment is ready.' -ForegroundColor Green
Write-Host "Report: $output"
Write-Host "SHA256: $hash"
