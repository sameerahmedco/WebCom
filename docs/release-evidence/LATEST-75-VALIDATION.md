# WebCom v3 Latest-75 — source release validation

**Release status:** Source candidate only. Neither native Windows nor native Linux browser executables have been approved for public distribution. `3.0.0` remains the product semver; `Latest-75` identifies this source snapshot.

## Changes carried forward from Latest-74

1. **Windows staging safety:** `Windows/scripts/Build.ps1` removes the previous architecture-specific staged browser and portable ZIP before new compilation starts, preventing a failed rebuild from leaving an obsolete distributable-looking ZIP. It also prevents a skipped UI-test build from packaging a stale native UI harness.
2. **Exact Windows package identity:** `Test-WindowsAcceptance.ps1` includes SHA-256 hashes for `WebCom.exe` (existing), `WebView2Loader.dll`, `WebCom-ui-tests.exe`, and each of the six built-in ad-blocker assets. `scripts/verify-native-qa.py` validates these against the actual Windows ZIP, in addition to the native runtime and 300 MiB one-tab evidence.
3. **Fail-closed archive safety:** The Windows package audit rejects missing/changed critical assets, duplicate case-insensitive filenames, traversal paths, unsafe/special names, symlinks, unexpected binaries/extensions and likely signing-key files. The package member and uncompressed size limits remain in force.
4. **Cleaner publication tree:** Earlier validation reports were moved to `docs/release-evidence/`; GitHub README/build/public-launch guidance was simplified without deleting earlier reports or feature code.

## Executed in this container

| Validation | Result | Scope |
| --- | --- | --- |
| Linux portable C++ (GCC, CTest) | **57/57 passed** | Compiled portable shared models on Linux, **not** Qt browser |
| Windows portable C++ (GCC, CTest) | **45/45 passed** | Portable C++ built on Linux, **not** MSVC/WebView2 native app |
| Linux Python QA regression tests | **141/141 passed** | Package, native evidence parser, signing and related fixture tests |
| Root Python regression tests | **47/47 passed** | Includes new Windows package-integrity adversarial tests |
| Bundled ad-blocker Node tests | **8/8 passed** | Script/manifest unit tests, not live YouTube coverage |
| Linux source preflight | **214/214 passed** | Static source checks |
| Shared Windows/Linux source parity | **141/141 passed** | Byte-identical shared source and tests |
| Cross-platform feature contracts | **25/25 passed** | Source-level declarations |

**Native Linux CMake probe:** Failed to configure because Qt 6.10+ `Qt6Config.cmake` is missing. DNS access to the Qt download host also failed. No native Qt browser was compiled, launched, or memory-tested here.

**Native Windows:** No Windows/MSVC/WebView2 build runner or release signing certificate is available in this environment. `Test-WindowsAcceptance.ps1` and signing/install/upgrade scripts are prepared but were not executed natively here. The critical-file hash output is source-checked and fixture-tested, not an MSVC runtime pass.

**GitHub Actions:** The root `dual-platform.yml` includes Windows and Linux native jobs and a fail-closed summary; no accessible WebCom repository or completed real native CI artifacts were available for this turn.

**License and publisher:** The root application license is still pending an explicit decision; neither signing keys nor signed public binaries are bundled. Publication/approval must not be inferred from this source ZIP or its SHA-256 index.

## Required before a public binary release

Execute the native CI matrix on Windows and Linux, review exact native artifact hashes, test signed Windows install/upgrade/uninstall, build and validate the production-key-pinned AppImage on actual X11 and Wayland, verify update signatures, approve the application license and release URLs, and record publisher approval. Native QA success alone is not public-release authorization.
