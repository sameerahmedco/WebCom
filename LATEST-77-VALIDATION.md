# WebCom v3 — Latest-77 validation

**Snapshot:** Latest-77; public version **WebCom v3**; semantic version `3.0.0`.
**Decision:** **SOURCE CANDIDATE ONLY. Public binary launch remains BLOCKED.**

## Release fixes

1. **Linux browsing-history loss prevention.** `SaveHistoryFile` now uses Qt `QSaveFile` with `setDirectWriteFallback(false)` and a commit-only success result, rather than deleting the old history on a failed rename or truncating a predictable `.tmp` path. The exact native implementation is covered by `webcom_linux_history_storage_tests`, which tests profile separation, history replacement, write denial (on non-root runners), and previously committed data preservation.
2. **Linux QA profile safety.** Both native acceptance switches now verify `WEBCOM_ACCEPTANCE_ROOT` points to a fresh `webcom-native-smoke-*` directory under the system temp directory, that its permissions are owner-only, that HOME/XDG_CONFIG_HOME/XDG_CACHE_HOME/XDG_DATA_HOME resolve inside it, and that the application's Qt data path remains under the isolated data root. The Python runner supplies this root and cleans it up. Native Linux CI includes a real X11 negative test proving ordinary storage is rejected.
3. **Release test coverage.** Added source-level guards and a Qt-native storage regression target, without adding browser features. Windows host source and all shared models are unchanged.

## Checks executed in this Linux environment

| Check | Result | What it proves |
|---|---|---|
| Windows portable GCC/CTest | **45/45 passed** | Common Windows C++ models on a Linux host; not MSVC/WebView2 |
| Linux portable GCC/CTest | **57/57 passed** | Portable Linux shared models; not Qt WebEngine |
| Root Python regression suite | **50/50 passed** | CI/release validation policies |
| Linux Python regression suite | **143/143 passed** | Native harness and packaging policies (fixtures) |
| Linux static host source checks | **227/227 passed** | Code and QA-source invariants; not native execution |
| Bundled ad-blocker/YouTube Node tests | **8/8 passed** | Extension script behavior, not live ad suppression |
| Shared source identity | **141/141 matched** | Windows/Linux common model files byte-identical |
| Cross-platform host contract | **25/25 passed** | Declared features; not native UI parity proof |
| Public-source credential hygiene | **Passed** | No obvious packaged private signing material |

**Native Linux CMake probe:** Failed to configure on this host because the Qt 6.10+ development SDK is absent (`Qt6Config.cmake` not found). The **new Qt-native history test and real QA isolation negative test are configured, but not executed here**. Native Windows builds and signing cannot run in this Linux environment.

## Required native gates before public distribution

Run GitHub Actions from a dedicated WebCom repository with Windows/MSVC/WebView2 and Linux/Qt WebEngine 6.10+ to build and execute the packaged browser. Require successful real X11/Wayland and Windows memory/DOM/JS acceptance, then complete signed installer/AppImage checks, realistic site performance benchmarks, clean-install/upgrade/uninstall tests, license and publisher approval. Neither the source ZIP nor unsigned QA fixtures are a public release certificate.
