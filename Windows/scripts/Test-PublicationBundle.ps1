[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$BundleDirectory,
    [Parameter(Mandatory=$true)][string]$PublicReleaseApproval,
    [string]$OutputJson = ''
)

$ErrorActionPreference='Stop'
function Fail([string]$Message){throw "WebCom publication-bundle verification failed: $Message"}
function Sha256([string]$Path){return (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()}
function CertSha256($Certificate){
    $sha=[Security.Cryptography.SHA256]::Create()
    try{return ([BitConverter]::ToString($sha.ComputeHash($Certificate.RawData))).Replace('-','').ToLowerInvariant()}
    finally{$sha.Dispose()}
}
function PublicHttps([string]$Value,[string]$Label){
    $uri=$null
    if(-not [Uri]::TryCreate($Value,[UriKind]::Absolute,[ref]$uri) -or $uri.Scheme -ne 'https'){Fail "$Label must be absolute HTTPS"}
    $host=$uri.DnsSafeHost.ToLowerInvariant()
    if(-not $host -or $host -in @('localhost','127.0.0.1','::1','example.com','example.org','example.net') -or $host.EndsWith('.invalid')){Fail "$Label must use a real public HTTPS host"}
    return $uri.AbsoluteUri
}
function Parse-ReleaseManifest([string]$Path){
    $lines=@(Get-Content -LiteralPath $Path -Encoding UTF8)
    if($lines.Count -lt 2 -or $lines[0] -ne "WEBCOM_RELEASE`t2"){Fail 'stable.v2.txt is not WEBCOM_RELEASE v2'}
    $fields=@{}
    foreach($line in $lines[1..($lines.Count-1)]){
        if(-not $line){continue};$parts=$line -split "`t",2;if($parts.Count -eq 2){$fields[$parts[0]]=$parts[1]}
    }
    foreach($required in @('version','channel','url','sha256','size','signature','publisher_sha256','published')){if(-not $fields.ContainsKey($required)){Fail "stable.v2.txt missing field: $required"}}
    return $fields
}

if([Environment]::OSVersion.Platform -ne [PlatformID]::Win32NT){Fail 'publication bundle verification must execute on Windows so Authenticode can be verified'}
$bundle=(Resolve-Path -LiteralPath $BundleDirectory).Path
if(-not (Test-Path -LiteralPath $PublicReleaseApproval -PathType Leaf)){Fail 'PUBLIC-RELEASE.json not found'}
$approvalPath=(Resolve-Path -LiteralPath $PublicReleaseApproval).Path
$approval=Get-Content -LiteralPath $approvalPath -Raw -Encoding UTF8|ConvertFrom-Json
if($approval.schema -ne 'webcom-public-release-v1' -or -not [bool]$approval.approvedForPublicRelease -or $approval.channel -ne 'stable'){Fail 'PUBLIC-RELEASE.json is not an approved Stable release'}
$manifestPath=Join-Path $bundle 'PUBLICATION-BUNDLE.json'
if(-not (Test-Path -LiteralPath $manifestPath -PathType Leaf)){Fail 'PUBLICATION-BUNDLE.json is missing'}
$bundleManifest=Get-Content -LiteralPath $manifestPath -Raw -Encoding UTF8|ConvertFrom-Json
if($bundleManifest.schema -ne 'webcom-publication-bundle-v1'){Fail 'publication bundle has an unsupported schema'}
if($bundleManifest.version -notmatch '^\d{1,4}\.\d{1,4}\.\d{1,4}$' -or $bundleManifest.channel -ne 'stable'){Fail 'publication bundle version/channel is invalid'}
if(-not [bool]$bundleManifest.approvedForPublicRelease){Fail 'publication bundle is not based on an approved public release'}
if($bundleManifest.version -ne [string]$approval.version){Fail 'publication bundle version differs from PUBLIC-RELEASE approval'}
if(([string]$bundleManifest.approvalSha256).ToLowerInvariant() -ne (Sha256 $approvalPath)){Fail 'publication bundle is bound to a different PUBLIC-RELEASE approval'}

$expected=@{}
foreach($record in @($bundleManifest.files)){
    $name=[string]$record.name
    if(-not $name -or $name.Contains('/') -or $name.Contains('\\') -or $expected.ContainsKey($name)){Fail 'publication bundle file list contains an invalid/duplicate name'}
    $path=Join-Path $bundle $name
    if(-not (Test-Path -LiteralPath $path -PathType Leaf)){Fail "publication file is missing: $name"}
    if((Get-Item -LiteralPath $path).Length -ne [int64]$record.bytes){Fail "publication file size mismatch: $name"}
    if((Sha256 $path) -ne ([string]$record.sha256).ToLowerInvariant()){Fail "publication file SHA-256 mismatch: $name"}
    $expected[$name]=$path
}
foreach($required in @($bundleManifest.requiredFiles)){
    if(-not $expected.ContainsKey([string]$required)){Fail "required publication file is not covered by bundle manifest: $required"}
}

$dangerous=@('.pfx','.p12','.p7b','.key','.pem','.cer','.crt','.csr','.snk')
foreach($file in Get-ChildItem -LiteralPath $bundle -File){
    if($file.Name -eq 'PUBLICATION-BUNDLE.json'){continue}
    if(-not $expected.ContainsKey($file.Name)){Fail "unexpected file in publication directory: $($file.Name)"}
    if($dangerous -contains $file.Extension.ToLowerInvariant()){Fail "credential/key material must never be placed in the public bundle: $($file.Name)"}
}

$publicMetadataPath=Join-Path $bundle 'public-release.json'
$public=Get-Content -LiteralPath $publicMetadataPath -Raw -Encoding UTF8|ConvertFrom-Json
if($public.schema -ne 'webcom-public-metadata-v1' -or $public.version -ne $bundleManifest.version -or $public.channel -ne 'stable'){Fail 'public-release.json identity differs from the publication bundle'}
foreach($urlName in @('product','repository','support','security','privacy','releaseNotes','stableManifest')){PublicHttps ([string]$public.urls.$urlName) "public-release.json $urlName"|Out-Null}
PublicHttps ([string]$public.installer.url) 'public-release.json installer URL'|Out-Null

$stablePath=Join-Path $bundle 'stable.v2.txt'
$stable=Parse-ReleaseManifest $stablePath
if($stable.version -ne $public.version -or $stable.channel -ne 'stable'){Fail 'Stable manifest version/channel differs from public-release.json'}
if($stable.signature -ne 'authenticode'){Fail 'Stable manifest must require Authenticode'}
if($stable.url -ne [string]$public.installer.url){Fail 'Stable manifest package URL differs from public-release.json'}
if($stable.sha256.ToLowerInvariant() -ne ([string]$public.installer.sha256).ToLowerInvariant()){Fail 'Stable manifest installer hash differs from public-release.json'}
if([int64]$stable.size -ne [int64]$public.installer.bytes){Fail 'Stable manifest installer size differs from public-release.json'}
if($stable.publisher_sha256.ToLowerInvariant() -ne ([string]$public.publisher.certificateSha256).ToLowerInvariant()){Fail 'Stable manifest publisher pin differs from public-release.json'}

$installerName=[string]$public.installer.file
if(-not $expected.ContainsKey($installerName)){Fail 'public-release.json installer file is missing from bundle'}
$installerPath=$expected[$installerName]
$installerHash=Sha256 $installerPath
if($installerHash -ne ([string]$public.installer.sha256).ToLowerInvariant()){Fail 'public installer hash differs from public-release.json'}
if((Get-Item -LiteralPath $installerPath).Length -ne [int64]$public.installer.bytes){Fail 'public installer size differs from public-release.json'}
if($installerHash -ne ([string]$approval.artifacts.installer.sha256).ToLowerInvariant()){Fail 'public installer hash differs from PUBLIC-RELEASE approval'}
if((Get-Item -LiteralPath $installerPath).Length -ne [int64]$approval.artifacts.installer.bytes){Fail 'public installer size differs from PUBLIC-RELEASE approval'}
if((Sha256 $stablePath) -ne ([string]$approval.artifacts.stableManifest.sha256).ToLowerInvariant()){Fail 'public Stable manifest differs from PUBLIC-RELEASE approval'}
$signature=Get-AuthenticodeSignature -LiteralPath $installerPath
if($signature.Status -ne [System.Management.Automation.SignatureStatus]::Valid -or -not $signature.SignerCertificate){Fail "public installer Authenticode status is $($signature.Status)"}
$publisher=CertSha256 $signature.SignerCertificate
if($publisher -ne ([string]$public.publisher.certificateSha256).ToLowerInvariant()){Fail 'public installer publisher differs from public-release.json'}

# Public text/JSON/HTML assets must not expose ordinary local filesystem paths.
$textExtensions=@('.json','.md','.txt','.html')
foreach($file in Get-ChildItem -LiteralPath $bundle -File|Where-Object{$textExtensions -contains $_.Extension.ToLowerInvariant()}){
    $text=Get-Content -LiteralPath $file.FullName -Raw -Encoding UTF8
    if($text -match '(?i)[A-Z]:\\Users\\' -or $text -match '(?i)(/mnt/data/|/home/[^/]+/)'){Fail "public file appears to contain a local filesystem path: $($file.Name)"}
    if($text -match '(?i)BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY'){Fail "public file appears to contain private key material: $($file.Name)"}
}

$checksumsPath=Join-Path $bundle 'SHA256SUMS.txt'
$checksumLines=@(Get-Content -LiteralPath $checksumsPath -Encoding ASCII|Where-Object{$_})
foreach($line in $checksumLines){
    if($line -notmatch '^([0-9a-f]{64})  ([^/\\]+)$'){Fail "invalid SHA256SUMS line: $line"}
    $path=Join-Path $bundle $Matches[2]
    if(-not (Test-Path -LiteralPath $path -PathType Leaf)){Fail "SHA256SUMS references a missing file: $($Matches[2])"}
    if((Sha256 $path) -ne $Matches[1]){Fail "SHA256SUMS hash mismatch: $($Matches[2])"}
}

if(-not $OutputJson){$OutputJson=Join-Path (Split-Path -Parent $bundle) ("WebCom-"+$public.version+"-publication-verification.json")}
$output=$ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputJson)
$report=[ordered]@{schema='webcom-publication-bundle-verification-v1';verifiedAt=(Get-Date).ToUniversalTime().ToString('o');passed=$true;version=$public.version;approval=[ordered]@{path=$approvalPath;sha256=(Sha256 $approvalPath)};bundle=[ordered]@{path=$bundle;manifestSha256=(Sha256 $manifestPath);fileCount=$expected.Count};installer=[ordered]@{file=$installerName;sha256=$installerHash;bytes=(Get-Item -LiteralPath $installerPath).Length;publisherSha256=$publisher;authenticodeStatus=[string]$signature.Status};stableManifest=[ordered]@{sha256=(Sha256 $stablePath);url=[string]$public.urls.stableManifest};publicMetadata=[ordered]@{sha256=(Sha256 $publicMetadataPath)}}
$report|ConvertTo-Json -Depth 10|Set-Content -LiteralPath $output -Encoding UTF8
$hash=Sha256 $output
("$hash  "+(Split-Path -Leaf $output))|Set-Content -LiteralPath ($output+'.sha256') -Encoding ASCII
Write-Host 'WebCom publication bundle verification passed.' -ForegroundColor Green
Write-Host "Report: $output"
Write-Host "SHA256: $hash"
