# WebCom v3 Latest-76 — Source and native-launch-gate validation

**Snapshot:** Latest-76, semantic product version `3.0.0`.
**Decision:** SOURCE CANDIDATE ONLY. Native release approval **BLOCKED**. This report does not assert a signed installer, native browser launch, or a passing 300 MiB measurement.

## Changes since Latest-75

The Windows native acceptance previously treated an open window with one or more `msedgewebview2.exe` processes as proof of successful rendering. That could succeed even when the target page failed to load. The packaged browser now, only in the isolated Windows QA profile, evaluates a JavaScript expression against a uniquely generated HTML fixture, verifies its title/element/nonce and returns an atomic JSON-encoded result. `Test-WindowsAcceptance.ps1` requires a result matching its fresh nonce before the existing 10-sample, 300 MiB WebView2 memory gate. The cross-platform native evidence reconciler rejects missing or false `runtimeSmoke.domJavascriptVerified` fields. Synthetic tests exercise this gate but do not substitute for an MSVC/WebView2 run.

## Executed checks in this Linux container

| Check | Observed result | Limit |
| --- | --- | --- |
| Root Python contract and adversarial tests | 50/50 passed | Fixtures/static contracts only |
| Windows MSVC source-preflight tool, compiled with GCC | 1,094 checks; zero failures | Not an MSVC compiler run |
| Linux Python QA regressions | 141/141 passed | Fixture tests; not the Qt browser |
| Linux portable GCC/CTest | 57/57 passed | `WEBCOM_BUILD_APP=OFF` |
| Windows portable GCC/CTest | 45/45 passed | `WEBCOM_BUILD_APP=OFF` on Linux; no native WebView2 |
| Ad blocker Node tests | 8/8 passed | Scripts, not live browsing |
| Linux source preflight | 214/214 passed | Static source checks |
| Shared source parity | 141/141 files matched | File identity only |
| Cross-platform host-feature contracts | 25/25 passed | Source declarations only |
| Public-source credential hygiene | Passed | Conservative secret-name scan |

Native Linux CMake configure with `WEBCOM_BUILD_APP=ON` failed: Qt 6.10+ WebEngine SDK (`Qt6Config.cmake`) is absent. The host is Linux; there is no Windows/MSVC/WebView2 build runner. Hence the **new WebView2 DOM integration has not been compiled or run with MSVC**. The tests above do **not** establish its native behavior.

## Still mandatory before public binary distribution

Execute Windows native build + packaged DOM proof + UI regression + sustained memory acceptance; execute Linux Qt/WebEngine native build and X11/Wayland tests against the exact release artifacts; measure real-site browsing and multi-tab performance; obtain approved application licensing, Windows Authenticode and Linux Ed25519 signing; and complete signed install, upgrade, rollback and uninstall checks. Native CI QA artifacts and a source ZIP are **not** publisher approval.
