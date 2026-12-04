# WebCom v3 Latest-74 validation (source handoff)

**Source snapshot:** Latest-74. **Product generation:** WebCom v3. **Machine version:** 3.0.0.

## Verified in this environment

| Check | Result |
| --- | --- |
| Previous Latest-73 archive SHA-256 | Matched: `15de78119c270104dad87221f2a8e278bc885550edbc8cbf71771da62724e916` |
| Root Python contract tests | 33/33 passed (includes 11 new native-evidence negative/positive fixture tests) |
| Linux Python regression tests | 141/141 passed |
| Linux GCC portable C++ CTest | 57/57 passed |
| Windows portable C++ CTest, built on Linux | 45/45 passed; **NOT native Windows/MSVC** |
| Bundled ad-blocker JavaScript tests | 8/8 passed |
| Linux source preflight | 214/214 passed |
| Shared source/test file parity | 141/141 byte-identical |
| Cross-platform feature contracts | 25/25 passed |
| Public-source credential filename/header guard | Passed |
| Windows acceptance runner script execution on Windows | **NOT RUN** |
| Linux native Qt WebEngine app build | **BLOCKED:** `Qt6Config.cmake` is absent (CMake `find_package(Qt6 6.10 ...)` fails) |
| Linux X11/Wayland native browser execution | **NOT RUN** |
| Real Windows/Linux 300 MiB browser sample | **NOT MEASURED** |
| Signed installers, update feed and production upgrade | **NOT APPROVED / NOT RUN** |

## Source changes and purpose

- New `scripts/verify-native-qa.py` checks **actual** Windows CI acceptance, ten-plus WebView2 memory samples and the shipped ZIP executable hash, plus **actual** Linux X11/Wayland QA reports against one independently re-audited tarball. Unknown, absent or mismatched evidence fails closed.
- Root GitHub Actions workflow now includes `native-evidence-summary` after Windows and Linux native jobs; it still generates a blocked summary if either native job fails. The report explicitly sets `public_release_approved: false` and `signatures_verified: false` even when unsigned native QA passes.
- Eleven dedicated regression tests check missing evidence, mismatched package hashes, Windows renderer disappearance and PID reuse, too-short observations, missing Linux renderers and CI artifact names.
- Corrected stale source snapshot in `VERSION`, and added [native QA handoff instructions](NATIVE-QA.md). No user-facing features or browser-engine architecture changed.

**Limits:** Native CI jobs in this source archive have not executed on their target platforms here. The new QA evidence gate is not a cryptographic signature or independent verification of the GitHub runner's identity. The Linux unsigned tarball is not a release-ready AppImage. A green native QA result would be necessary but not sufficient for a binary public launch.
