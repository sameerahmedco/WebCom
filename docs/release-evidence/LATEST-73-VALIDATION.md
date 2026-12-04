# WebCom v3 Latest-73 | Renderer-continuity and public source readiness

**Status:** Cumulative Windows + Linux source candidate. **NOT approved for public binary distribution.**
**Baseline:** Latest-72 verified ZIP SHA-256 `09b8f3156d623e9aea750a80e39286d557ced32f28db0a558d53f6860103bc2e`.
**Product:** WebCom v3 / semantic version `3.0.0` (unchanged).

## What changed

1. **Native Linux memory smoke requires a live renderer.** Process-tree sampling now distinguishes the `webcom` host, a real `QtWebEngineProcess --type=renderer`, and non-renderer helpers or AppImage launchers. A valid RSS sample is counted only when both host and renderer are present; renderer disappearance during the observation window fails the steady-state check.
2. **Packaging and Stable signing fail closed.** Linux QA tarball and production AppImage gates now require `webengine_renderer_sample_count` to match the full sampling count and `webengine_renderer_continuity_passed: true`. Missing or outdated reports cannot authorize a Stable manifest.
3. **Deterministic source archive.** Added `scripts/package-source.py` to preserve Linux executable permissions, reject unindexed files and symlinks, normalize future-dated source timestamps, refuse overwriting prior archives, and create the SHA-256 sidecar. Root GitHub CI runs every repository test.
4. **Negative tests and CI coverage.** New tests exercise missing renderer hosts, GPU-only helpers, forged renderer sampling, and a renderer disappearing during acceptance.
5. **Public repository clarity.** The top-level README now prioritizes platform requirements, actual build commands, source vs. binary testing distinctions, license status and the release checklist. Full historical notes remain in `RELEASE-NOTES.md`.

## Checks executed

| Validation | Actual result |
| --- | --- |
| Source ZIP baseline checksum | Pass, Latest-72 SHA-256 verified |
| Linux portable C++ / CTest, GCC | **57/57 passed** |
| Windows portable / CTest, unchanged Windows source (Linux host) | **45/45 passed** |
| Linux Python regressions | **141/141 passed** |
| Root Python regression tests | **22/22 passed** |
| Bundled ad-blocker Node tests | **8/8 passed** |
| Linux source-preflight checks | **214/214 passed** |
| Shared Linux/Windows models | **141/141 byte-identical** |
| Host feature contracts | **25/25 passed** |
| Native Linux Qt/WebEngine configuration | **Blocked:** Qt 6.10+ SDK unavailable locally |
| Native Windows MSVC/WebView2 build & UI launch | **Not run:** no Windows build host |
| Native X11/Wayland, real browser 300 MiB, signed installer/AppImage | **Not run/approved** |
| Real clean-install and upgrade | **Not run:** native installers not available; existing fixture tests are not a substitute |

The source-file hash and clean-extraction results are checked after this report is incorporated into the archive. The Linux process fixture tests are **synthetic**, not evidence that a real Qt WebEngine renderer ran on this container.

## Next required external step

On a WebCom GitHub repository or equivalent Windows/Linux machines, execute `.github/workflows/dual-platform.yml` and collect native Windows acceptance and exact Linux X11/Wayland package evidence. Review the 300 MiB local-DOM smoke separately from representative-site measurements, then perform publisher signing, installer upgrade/rollback and final public approval. The connected GitHub account previously exposed no accessible WebCom repository. No binary signing keys are included in this source.
