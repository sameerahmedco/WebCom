# WebCom Latest-85 — native MSVC build-error response

## User-supplied Windows evidence (December 4, 2026)

The Latest-84 x64 Release build restored and verified the WebView2 SDK, passed 6,530 source-preflight checks, compiled the focused existing smoke test, and reached `app.cpp` at [135/243] in the Ninja build. Both production `WebCom` and UI-test builds then stopped under strict `/W4 /WX`:

```text
Windows/src/native_ui.inl(217): error C2220: warning treated as error
Windows/src/native_ui.inl(217): warning C4189: 'failed': local variable is initialized but not referenced
```

The root cause was a redundant variable that was never read. It was deleted, without altering the existing failed-page discriminator (`tab->failed?4:3`). This is a **real compiler error** from the provided Windows build log, not a hypothetical source check.

## Prevent recurrence

The earlier compile-smoke target only compiled a dedicated Win32 smoke fixture and annotation editor. This allowed a warning in the large browser UI implementation to appear late in the build. The compile-smoke target now also compiles the actual `src/app.cpp`, and a separate test-mode target does the same with `WEBCOM_TEST_MODE`. Both run before the full MSVC build, with production `/WX` enabled by default.

## Verification status

- Native Windows MSVC rebuild of **Latest-85**: **NOT RUN** in this Linux environment. Reported error is source-fixed; only a real Windows rebuild can establish that no further MSVC warnings remain.
- Native Linux Qt build, X11/Wayland, memory, signing, installation and upgrade acceptance: **NOT RUN / NOT APPROVED**.
- Windows portable C++ CTest (GCC on Linux): **47/47 passed**. This is *not* native Windows compilation.
- Linux portable C++ CTest (GCC on Linux): **57/57 passed**. This is *not* native Qt/WebEngine compilation.
- Repository Python regression suite: **75/75 passed**.
- Linux Python regression suite: **143/143 passed**.
- Windows source preflight compiled and executed on Linux: **6,533 checks, zero failures**.
- Linux source preflight: **240/240 passed**; shared source parity **142/142 byte identical**; host feature contracts **25/25 passed**.
- Bundled ad-blocker JavaScript tests: **8/8 passed**.
- Windows release source manifest: **256/256 files indexed and SHA-256 verified**.
- The exact clean ZIP integrity and file-count results are documented in the final delivery; these checks are not a cryptographic publisher signature.

## Windows rebuild

Extract the newly packaged complete source ZIP into a **new folder**. From `WebCom-v3\Windows`, run `build.cmd`. Do not disable compiler warnings (`-AllowCompilerWarnings`) for a release candidate. With the new early compile-smoke targets, any future warning from `app.cpp` appears before the bulk of the application build.

This source archive is **not a signed public release**. The public GitHub README remains feature-first with no internal snapshot version badges.
