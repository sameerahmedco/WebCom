# WebCom v3 | Latest-66 source validation

**Snapshot:** cumulative WebCom v3 source, semantic version 3.0.0. Windows and Linux are kept in separate directories. This report does **not** approve a public binary release.

## Checks completed in the source-build environment

| Gate | Evidence | Result |
|---|---|---|
| Linux portable C++ / Python CTest (GCC) | `cmake -DWEBCOM_BUILD_APP=OFF`, CTest | 54/54 passed |
| Linux portable C++ / Python CTest (Clang) | separate clean Clang build, CTest | 54/54 passed |
| Windows portable C++ CTest (Linux host) | `cmake -DWEBCOM_BUILD_APP=OFF`, CTest | 45/45 passed |
| Python negative/contract tests | `unittest discover` on Linux scripts | 86/86 passed |
| Bundled ad-blocker + YouTube helper | Node.js test runner | 8/8 passed |
| Linux host source preflight | `Linux/scripts/test-host-source.py` | 168/168 checks passed |
| Cross-platform portable source/test parity | `check-dual-repo.py` | 141/141 byte-identical files |
| Native-host feature contracts | `check-host-parity.py` | 25/25 areas passed |
| Public source credential preflight | `scripts/check-public-source.py` | Passed |
| Source-file SHA-256 integrity | `verify-source-hashes.py` | See final index count |

The AppImage audit's positive **simulated extraction** uses a deliberately synthetic ELF fixture; it is not an actual Qt browser or AppImage. This validates the audit code path and tamper rejection only.

## Mandatory tests not completed here

- Native Linux Qt 6.11+/Qt WebEngine compilation, real X11 and Wayland application runs, AppImage production build and its independent final-payload audit, installer/desktop integration, sandbox and real-workload performance measurements.
- Native Windows MSVC/WebView2 build, signing, clean-install/update/uninstall testing, Windows accessibility and multi-profile lifecycle acceptance.
- Real single-tab browsing RSS target of 300 MiB on representative pages, sustained YouTube/site blocking validation, human security/privacy QA, publisher licensing/support policy and final public release sign-off.

No executable, signed installer, AppImage or live GitHub release is represented as approved by these portable tests. See [PUBLIC-LAUNCH.md](PUBLIC-LAUNCH.md) and platform release checklists.
