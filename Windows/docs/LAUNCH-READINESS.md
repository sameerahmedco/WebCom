# WebCom v3 launch readiness

Latest-53 converts the remaining launch prerequisites into a fail-closed evidence flow. It does **not** claim that Windows-only checks have passed in source; it makes those checks mandatory before `PUBLIC-RELEASE.json` can exist.

## 1. Create the real release configuration

Copy:

```text
release-config.example.json
```

to a private/local release configuration such as:

```text
release-config.json
```

Fill in the real values for:

- publisher display name,
- code-signing certificate SHA-1 selector,
- publisher certificate SHA-256 pin,
- timestamp service,
- Stable manifest URL,
- installer package URL,
- product/repository/support/security/privacy/release-notes HTTPS URLs,
- OpenSource vs Proprietary licensing mode,
- license file when OpenSource,
- previous signed installer or the explicit first-release waiver,
- memory budgets and output directory.

Do not commit a private release config containing internal certificate/tooling details if the repository is public.

## 2. Validate the Windows launch machine

From **elevated 64-bit Windows PowerShell**:

```powershell
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File .\scripts\Test-LaunchEnvironment.ps1 `
  -Config .\release-config.json `
  -OutputJson .\release\launch-environment.json
```

The gate checks:

- elevated 64-bit Windows,
- Visual Studio/MSVC C++ tools,
- CMake and Ninja,
- Inno Setup 7/6,
- Windows SDK `signtool.exe`,
- Microsoft Edge WebView2 Evergreen Runtime,
- the exact signing certificate in CurrentUser/My or LocalMachine/My,
- accessible private key,
- certificate SHA-256 equals configured publisher pin,
- certificate does not expire within 14 days,
- source-manifest integrity,
- at least 5 GiB free release-drive space,
- licensing/release-notes files,
- first-release vs previous-installer policy,
- public product/repository/support/security/privacy/release-notes HTTPS pages.

The future Stable manifest/package URLs are validated as real HTTPS destinations but do not need to be live yet.

## 3. Prepare the exact signed launch candidate

Preferred config-driven command:

```powershell
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File .\scripts\Invoke-ConfiguredLaunch.ps1 `
  -Config .\release-config.json `
  -PrepareOnly
```

This runs the environment preflight, builds/signs the exact candidate, runs the full Release Candidate gates including machine-install and memory acceptance, and stops deliberately at:

```text
LAUNCH-CANDIDATE-PENDING.json
```

It **does not** create `PUBLIC-RELEASE.json`.

## 4. Perform the checks that cannot be honestly automated

Test the exact installer and RC report produced above. Required manual acceptance covers:

- core browsing smoke,
- Narrator and UI Automation,
- 100%, 125%, 150%, and 200% DPI,
- mixed-monitor DPI,
- per-user update install without unnecessary UAC,
- machine update install with UAC,
- portable/ambiguous update launch blocked,
- cancelled installer recovery,
- background update cadence,
- multi-profile update locking,
- full profile backup/restore,
- privacy-light backup/restore,
- proof that WebView2 secrets remain excluded,
- search-provider choice: built-ins, explicit URL bypass, concurrent-profile isolation, custom-template rejection/encoding, and backup portability.
- privacy cleanup: every time range, category toggles/defaults, WebView2 + WebCom coordinated clear, failure-no-local-wipe behavior, active-download protection, and Ctrl+Shift+Del routing.

After each check has actually passed, record evidence against the exact candidate:

```powershell
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File .\scripts\New-ManualAcceptanceReport.ps1 `
  -ReleaseCandidateReport .\release\acceptance\release-candidate.json `
  -Installer .\release\WebCom-Setup-3.0.0-x64.exe `
  -Reviewer "REVIEWER NAME" `
  -CoreBrowsingSmokePassed `
  -NarratorAndUiAutomationPassed `
  -Dpi100Passed -Dpi125Passed -Dpi150Passed -Dpi200Passed -MixedMonitorDpiPassed `
  -PerUserUpdateInstallPassed -MachineUpdateInstallPassed -PortableUpdateBlockedPassed `
  -CancelledInstallRecoveryPassed -BackgroundUpdateSchedulingPassed -MultiProfileUpdateLockPassed `
  -FullProfileBackupRestorePassed -PrivacyLightBackupRestorePassed -BackupSecretsExcludedPassed `
  -SearchProviderChoicePassed -PrivacyCleanupPassed
```

The report is hash-bound to both the exact installer and `release-candidate.json`.

## 5. Finalize without rebuilding

Use the same release configuration and **reuse** the manually tested candidate:

```powershell
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File .\scripts\Invoke-ConfiguredLaunch.ps1 `
  -Config .\release-config.json `
  -UseExistingCandidate `
  -ManualAcceptanceReport .\release\acceptance\manual-acceptance.json
```

Final approval now requires all of the following simultaneously:

- launch-environment report is ready,
- source-manifest identity still matches,
- publisher certificate pin still matches,
- automated RC gates pass,
- memory gate is mandatory and no looser than 300 MiB working set,
- machine-install gate passes,
- upgrade policy is passed or explicitly first-release waived,
- manual acceptance is all passed,
- manual acceptance installer SHA-256 equals the candidate installer,
- manual acceptance RC SHA-256 equals the current RC report,
- licensing and real public URLs are valid.

Only then can `Approve-PublicRelease.ps1` emit:

```text
PUBLIC-RELEASE.json
PUBLIC-RELEASE.json.sha256
PUBLIC-RELEASE-SHA256SUMS.txt
```

The evidence archive also includes `launch-environment.json` and `manual-acceptance.json`.

## 6. Publish manually, then verify the live release

The release scripts still do not upload anything automatically. After manually publishing the exact approved installer and Stable manifest, run `Test-PublishedRelease.ps1` and archive its checksummed health report.

If the live files differ from approval, do not silently replace them with a new binary. Restore the approved files or restart the full RC → manual acceptance → approval chain for a new binary.
