[CmdletBinding()]
param(
    [ValidateSet('Release', 'Debug')]
    [string]$Configuration = 'Release',
    [ValidateSet('x64', 'ARM64')]
    [string]$Architecture = 'x64',
    [string]$SdkDir,
    [string]$StableManifestUrl = '',
    [string]$BetaManifestUrl = '',
    [string]$PublisherSha256 = '',
    [switch]$SkipTests,
    [switch]$SkipUiTests,
    [switch]$AllowCompilerWarnings,
    [switch]$RequireVerifiedDependencies
)

$ErrorActionPreference = 'Stop'
$repositoryRoot = Split-Path -Parent $PSScriptRoot
$originalHostArchitecture = $env:PROCESSOR_ARCHITECTURE
if ($env:PROCESSOR_ARCHITEW6432) { $originalHostArchitecture = $env:PROCESSOR_ARCHITEW6432 }

function Invoke-Checked([string]$Program, [string[]]$Arguments) {
    & $Program @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "Command failed with exit code ${LASTEXITCODE}: $Program $($Arguments -join ' ')"
    }
}

try {
    if ([Environment]::OSVersion.Platform -ne [PlatformID]::Win32NT) {
        throw 'Building the browser requires Windows. Portable core tests can be built separately on Linux.'
    }

    # A failing rebuild must not leave an obsolete browser ZIP available for
    # accidental publication. Clear only this architecture's generated outputs,
    # never other architecture packages, profiles, or source files.
    $packageDirectoryName = if ($Architecture -eq 'x64') { 'WebCom' } else { 'WebCom-arm64' }
    $packageDirectory = Join-Path $repositoryRoot "dist\$packageDirectoryName"
    $packageZip = Join-Path $repositoryRoot "dist\WebCom-v3-Windows-$($Architecture.ToLowerInvariant()).zip"
    foreach ($obsolete in @($packageDirectory, $packageZip)) {
        if (Test-Path -LiteralPath $obsolete) {
            Remove-Item -LiteralPath $obsolete -Recurse -Force -ErrorAction Stop
        }
        if (Test-Path -LiteralPath $obsolete) {
            throw "Could not clear obsolete release output: $obsolete"
        }
    }

    $vswherePath = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio\Installer\vswhere.exe'
    if (-not (Test-Path -LiteralPath $vswherePath)) {
        throw 'Visual Studio C++ Build Tools were not found. Install Desktop development with C++, including CMake tools and a Windows SDK. See BUILDING.md.'
    }
    $visualStudioDirectory = & $vswherePath -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
    if ($LASTEXITCODE -ne 0 -or -not $visualStudioDirectory) {
        throw 'No Visual Studio installation with the MSVC x64/x86 toolset was found. See BUILDING.md.'
    }
    $visualStudioDirectory = @($visualStudioDirectory)[0].Trim()
    $developerCommand = Join-Path $visualStudioDirectory 'Common7\Tools\VsDevCmd.bat'

    $cmakeCommand = Get-Command cmake.exe -ErrorAction SilentlyContinue
    $cmakePath = if ($cmakeCommand) { $cmakeCommand.Source } else {
        Join-Path $visualStudioDirectory 'Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin\cmake.exe'
    }
    $ninjaCommand = Get-Command ninja.exe -ErrorAction SilentlyContinue
    $ninjaPath = if ($ninjaCommand) { $ninjaCommand.Source } else {
        Join-Path $visualStudioDirectory 'Common7\IDE\CommonExtensions\Microsoft\CMake\Ninja\ninja.exe'
    }
    foreach ($requiredTool in @($developerCommand, $cmakePath, $ninjaPath)) {
        if (-not (Test-Path -LiteralPath $requiredTool -PathType Leaf)) {
            throw "Required C++ build tool missing: $requiredTool. Install the C++ CMake tools component in Visual Studio Installer."
        }
    }

    # Import the real Visual Studio environment; no hard-coded compiler/SDK versions.
    $targetArchitecture = $Architecture.ToLowerInvariant()
    $hostArchitecture = if ($originalHostArchitecture -match '^ARM64$') { 'arm64' } else { 'x64' }
    $environmentCommand = 'call "{0}" -no_logo -arch={1} -host_arch={2} >nul && set' -f $developerCommand, $targetArchitecture, $hostArchitecture
    $environmentLines = & $env:ComSpec /d /c $environmentCommand
    if ($LASTEXITCODE -ne 0) {
        throw "Visual Studio could not configure the $Architecture compiler. Check that the matching MSVC build tools are installed."
    }
    foreach ($line in $environmentLines) {
        $separator = $line.IndexOf('=')
        if ($separator -gt 0) {
            [Environment]::SetEnvironmentVariable($line.Substring(0, $separator), $line.Substring($separator + 1), 'Process')
        }
    }

    $restoreScript = Join-Path $PSScriptRoot 'Restore-WebView2.ps1'
    $dependencyVerification = Join-Path $repositoryRoot '.deps\webview2-verification.json'
    $restoreArgs = @{ VerificationJson = $dependencyVerification }
    if ($SdkDir) { $restoreArgs.SdkDir = $SdkDir }
    if ($RequireVerifiedDependencies) { $restoreArgs.RequireOfficialHash = $true }
    $resolvedSdk = & $restoreScript @restoreArgs
    $resolvedSdk = [string]$resolvedSdk
    if (-not $resolvedSdk) { throw 'WebView2 SDK restore did not return a directory.' }

    if (($StableManifestUrl -or $BetaManifestUrl) -and $PublisherSha256 -notmatch '^[0-9A-Fa-f]{64}$') {
        throw 'A release manifest URL requires -PublisherSha256 with the 64-hex SHA-256 fingerprint of the Authenticode signer certificate.'
    }
    foreach ($endpoint in @($StableManifestUrl, $BetaManifestUrl)) {
        if ($endpoint -and $endpoint -notmatch '^https://\S+$') { throw "Update manifest endpoints must be compact HTTPS URLs: $endpoint" }
    }
    $buildDirectory = Join-Path $repositoryRoot "build\windows-$Architecture-$Configuration"
    Write-Host "Building WebCom $Architecture ($Configuration)..."
    if ($AllowCompilerWarnings) {
        Write-Warning 'Diagnostic mode: WebCom native /WX is disabled. Do not use this switch for Release Candidate or public-release sign-off.'
    }
    $configureArgs = @(
        '-S', $repositoryRoot, '-B', $buildDirectory, '-G', 'Ninja',
        "-DCMAKE_MAKE_PROGRAM=$ninjaPath", "-DCMAKE_BUILD_TYPE=$Configuration",
        "-DWEBVIEW2_SDK_DIR=$resolvedSdk", '-DWEBCOM_BUILD_APP=ON', '-DBUILD_TESTING=ON', "-DWEBCOM_BUILD_UI_TESTS=$(if ($SkipUiTests) { 'OFF' } else { 'ON' })",
        "-DWEBCOM_WARNINGS_AS_ERRORS=$(if ($AllowCompilerWarnings) { 'OFF' } else { 'ON' })",
        "-DWEBCOM_STABLE_MANIFEST_URL=$StableManifestUrl", "-DWEBCOM_BETA_MANIFEST_URL=$BetaManifestUrl", "-DWEBCOM_PUBLISHER_SHA256=$PublisherSha256"
    )
    Invoke-Checked $cmakePath $configureArgs

    Write-Host 'Running MSVC source preflight before compiling the browser...'
    Invoke-Checked $cmakePath @('--build', $buildDirectory, '--target', 'webcom_source_preflight', '--parallel')
    $preflightExecutable = Join-Path $buildDirectory 'webcom_source_preflight.exe'
    if (-not (Test-Path -LiteralPath $preflightExecutable -PathType Leaf)) {
        throw "MSVC source preflight executable was not produced: $preflightExecutable"
    }
    Invoke-Checked $preflightExecutable @($repositoryRoot)

    Write-Host 'Compiling the real browser app.cpp under MSVC /WX before the full build...'
    Invoke-Checked $cmakePath @('--build', $buildDirectory, '--target', 'webcom_windows_compile_smoke', '--parallel')
    if (-not $SkipUiTests) {
        Write-Host 'Compiling the isolated UI-test app.cpp under MSVC /WX before the full build...'
        Invoke-Checked $cmakePath @('--build', $buildDirectory, '--target', 'webcom_windows_ui_compile_smoke', '--parallel')
    }

    Invoke-Checked $cmakePath @('--build', $buildDirectory, '--parallel')

    $crossCompiled = ($Architecture -eq 'ARM64' -and $originalHostArchitecture -notmatch '^ARM64$')
    if (-not $SkipTests -and -not $crossCompiled) {
        $ctestPath = Join-Path (Split-Path -Parent $cmakePath) 'ctest.exe'
        Invoke-Checked $ctestPath @('--test-dir', $buildDirectory, '--output-on-failure')
    }
    elseif ($crossCompiled -and -not $SkipTests) {
        Write-Warning 'ARM64 cross-build: the portable and native UI tests were compiled but cannot run on this x64 host. Run them on ARM64 Windows before distributing the ARM64 build.'
    }
    else {
        Write-Warning 'Portable and native UI tests skipped by request.'
    }

    # Re-create the clean stage after a successful compile and test pass.
    New-Item -ItemType Directory -Path $packageDirectory -Force | Out-Null
    foreach ($binaryName in @('WebCom.exe', 'WebView2Loader.dll')) {
        Copy-Item -LiteralPath (Join-Path $buildDirectory $binaryName) -Destination $packageDirectory -Force
    }
    $adBlockerSource = Join-Path $repositoryRoot 'extensions\webcom-ad-blocker'
    $adBlockerDestination = Join-Path $packageDirectory 'extensions\webcom-ad-blocker'
    New-Item -ItemType Directory -Path $adBlockerDestination -Force | Out-Null
    foreach ($extensionFile in Get-ChildItem -LiteralPath $adBlockerSource -File) {
        Copy-Item -LiteralPath $extensionFile.FullName -Destination $adBlockerDestination -Force
    }
    $uiTestBinary = Join-Path $buildDirectory 'WebCom-ui-tests.exe'
    if (-not $SkipUiTests -and (Test-Path -LiteralPath $uiTestBinary)) {
        Copy-Item -LiteralPath $uiTestBinary -Destination $packageDirectory -Force
    }
    foreach ($licenseName in @('LICENSE', 'NOTICE')) {
        $licensePath = Join-Path $resolvedSdk "$licenseName.txt"
        if (Test-Path -LiteralPath $licensePath) {
            Copy-Item -LiteralPath $licensePath -Destination (Join-Path $packageDirectory "$licenseName-WebView2.txt") -Force
        }
    }
    foreach ($brandAsset in @('webcom.ico', 'webcom-icon.png')) {
        $assetPath = Join-Path $repositoryRoot "resources\$brandAsset"
        if (Test-Path -LiteralPath $assetPath) { Copy-Item -LiteralPath $assetPath -Destination $packageDirectory -Force }
    }
    foreach ($documentName in @('README.md', 'HOW_TO_BUILD.md', 'BUILDING.md', 'START-HERE.txt', 'SECURITY.md', 'PRIVACY.md', 'CONTRIBUTING.md', 'THIRD-PARTY-NOTICES.md', 'run.cmd', 'Test-UI.cmd')) {
        $documentPath = Join-Path $repositoryRoot $documentName
        if (Test-Path -LiteralPath $documentPath) {
            Copy-Item -LiteralPath $documentPath -Destination $packageDirectory -Force
        }
    }
    foreach ($scriptName in @('Measure-WebComMemory.ps1', 'Open-RuntimeDownload.ps1', 'Test-WindowsAcceptance.ps1')) {
        Copy-Item -LiteralPath (Join-Path $PSScriptRoot $scriptName) -Destination $packageDirectory -Force
    }
    $docsDirectory = Join-Path $repositoryRoot 'docs'
    if (Test-Path -LiteralPath $docsDirectory) {
        Copy-Item -LiteralPath $docsDirectory -Destination $packageDirectory -Recurse -Force
    }
    if (-not (Test-Path -LiteralPath $dependencyVerification -PathType Leaf)) {
        throw "Dependency verification report missing: $dependencyVerification"
    }
    Copy-Item -LiteralPath $dependencyVerification -Destination (Join-Path $packageDirectory 'docs\DEPENDENCY-VERIFICATION.json') -Force
    Copy-Item -LiteralPath (Join-Path $repositoryRoot 'dependencies.lock.json') -Destination (Join-Path $packageDirectory 'docs\dependencies.lock.json') -Force

    # A local MSVC build must not inherit the supplied cross-preview's hashes.
    $builtExecutable = Join-Path $packageDirectory 'WebCom.exe'
    $builtUiTests = Join-Path $packageDirectory 'WebCom-ui-tests.exe'
    $testResult = if ($SkipTests) { 'NOT RUN: skipped by request.' }
                  elseif ($crossCompiled) { 'NOT RUN: target architecture differs from the host.' }
                  elseif ($SkipUiTests) { 'PASSED: CTest completed portable checks; native Windows UI harness was not built.' }
                  else { 'PASSED: CTest completed, including portable checks and the native Windows UI harness.' }
    $buildInfo = @(
        "WebCom for Windows $((Get-Item -LiteralPath $builtExecutable).VersionInfo.ProductVersion)",
        "Build UTC: $([DateTime]::UtcNow.ToString('yyyy-MM-dd HH:mm:ss'))",
        "Target: $Architecture Windows; configuration: $Configuration",
        'Toolchain: installed Visual Studio C++ tools, CMake and Ninja.',
        'WebView2 Runtime: separately installed Microsoft Edge WebView2 Evergreen.',
        "Executable bytes: $((Get-Item -LiteralPath $builtExecutable).Length)",
        "Executable SHA256: $((Get-FileHash -LiteralPath $builtExecutable -Algorithm SHA256).Hash.ToLowerInvariant())",
        $(if (Test-Path -LiteralPath $builtUiTests) { "Native UI harness SHA256: $((Get-FileHash -LiteralPath $builtUiTests -Algorithm SHA256).Hash.ToLowerInvariant())" } else { 'Native UI harness: NOT BUILT' }),
        "Tests: $testResult",
        "Warnings as errors: $(if ($AllowCompilerWarnings) { 'OFF' } else { 'ON' })",
        'Native security hardening: /GS /guard:cf /DYNAMICBASE /NXCOMPAT /HIGHENTROPYVA /CETCOMPAT; safe DLL search + heap/image-load mitigations at startup.',
        'MSVC compile smoke: PASSED before the full browser build (Win32 LONG/GDI+ overloads, StartupMode profile seed, MenuItem aggregate).',
        "Update stable manifest: $(if ($StableManifestUrl) { $StableManifestUrl } else { 'NOT CONFIGURED' })",
        "Update beta manifest: $(if ($BetaManifestUrl) { $BetaManifestUrl } else { 'NOT CONFIGURED' })",
        "Publisher SHA256: $(if ($PublisherSha256) { $PublisherSha256.ToLowerInvariant() } else { 'NOT CONFIGURED' })",
        "Dependency lock SHA256: $((Get-FileHash -LiteralPath (Join-Path $repositoryRoot 'dependencies.lock.json') -Algorithm SHA256).Hash.ToLowerInvariant())",
        "Verified release dependencies: $(if ($RequireVerifiedDependencies) { 'REQUIRED' } else { 'NOT REQUIRED' })",
        'Live-website rendering, DPI transitions, screen-reader behavior and RAM benchmarks require separate Windows acceptance testing.',
        'Native UI checks use isolated temporary data and do not start the WebView2 engine.'
    )
    $buildInfo | Set-Content -LiteralPath (Join-Path $packageDirectory 'docs\BUILD-INFO.txt') -Encoding UTF8

    Write-Host 'Verifying staged Windows package integrity...'
    $verifyPackage = Join-Path $PSScriptRoot 'Verify-BuildPackage.ps1'
    $verifyArgs = @{
        DistDir = $packageDirectory
        RepositoryRoot = $repositoryRoot
        ExpectedVersion = '3.0.0'
        ExpectedArchitecture = $Architecture
        ExpectedConfiguration = $Configuration
        ExpectedPublisherSha256 = $PublisherSha256
        OutputJson = (Join-Path $packageDirectory 'docs\PACKAGE-VERIFICATION.json')
    }
    if (-not $SkipUiTests) { $verifyArgs.RequireUiTests = $true }
    if (-not $SkipTests -and -not $crossCompiled) { $verifyArgs.RequireTestsPassed = $true }
    if ($Configuration -eq 'Release' -and $StableManifestUrl -and $PublisherSha256 -and $RequireVerifiedDependencies -and -not $SkipUiTests -and -not $SkipTests -and -not $crossCompiled -and -not $AllowCompilerWarnings) {
        $verifyArgs.RequireReleaseReady = $true
    }
    & $verifyPackage @verifyArgs
    if ($LASTEXITCODE -ne 0) { throw "staged package verification exited with $LASTEXITCODE" }

    Compress-Archive -LiteralPath $packageDirectory -DestinationPath $packageZip
    Write-Host ''
    Write-Host "Build complete: $(Join-Path $packageDirectory 'WebCom.exe')"
    Write-Host "Portable package: $packageZip"
    Write-Host 'The Microsoft Edge WebView2 Evergreen Runtime is also required on the computer that runs WebCom.'
}
catch {
    Write-Error $_ -ErrorAction Continue
    exit 1
}
