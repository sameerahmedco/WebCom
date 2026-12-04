# WebCom v3 — Native QA handoff (Latest-82)

**Latest-82 release-safety note:** Windows Reader and support ZIP exports use complete-or-no-change saves; failed writes cannot delete a previous document. Portable CTest coverage is available, but native Windows acceptance is still mandatory.


This is a **source handoff for actual Windows and Linux native testing**, not a binary release certificate. The source package deliberately contains no signed installer, AppImage release, release private key, or synthetic native screenshots.

## One required GitHub action

Create or connect a dedicated repository for WebCom and push the **contents** of the `WebCom-v3/` directory to its root. Check that `.github/workflows/dual-platform.yml` is at the GitHub repository root; `.github/workflows` inside another subdirectory will not execute as a workflow.

Open **Actions → WebCom dual-platform CI → Run workflow** (or push to the repository). A real Windows GitHub runner builds the WebView2 application and samples memory. A real Linux runner installs Qt 6.11.3/WebEngine, builds the application, tests packaged X11 and Weston/Wayland sessions. These are job configurations, not local proof of success.

## What the new summary checks

The `native-evidence-summary` CI job runs even if an upstream native build fails. It downloads:

1. `webcom-v3-windows-native-acceptance` with `windows-acceptance.json` and `memory-one-tab.json`;
2. `webcom-v3-windows-unsigned-native-qa-not-for-public-release` containing the actual Windows portable ZIP;
3. `webcom-v3-linux-unsigned-qa-candidate` containing the original audited Linux QA tarball, its independent audit and X11/Wayland native reports.

`python3 scripts/verify-native-qa.py --windows-dir evidence/windows --windows-package-dir evidence/windows-package --linux-dir evidence/linux --report evidence/native-qa-summary.json`:

- Checks the exact Windows packaged PE file SHA-256 against native acceptance evidence, UI replay, a live WebView2 runtime, and a fresh DOM/JavaScript nonce proof returned by the packaged browser itself.
- Verifies packaged `WebView2Loader.dll`, UI replay harness and all bundled ad-blocker assets against their SHA-256 values recorded by the native Windows acceptance run. Rejects unsafe/duplicate ZIP entries and unexpected files.
- Requires at least 10 sustained *one-tab* Windows memory samples with continuously observed browser and WebView2 processes, within the 300 MiB smoke ceiling.
- Independently audits the Linux tarball and requires both display-server reports to refer to that **same immutable package**, with normal-profile DOM rendering and continuous Qt WebEngine renderer memory evidence.
- Reports separate Windows/Linux blockers and exits nonzero if evidence is missing or inconsistent. The final JSON **always** includes `public_release_approved: false` and `signatures_verified: false`.

This is source-checked validation, **not tamper-proof provenance**. CI JSON alone is not cryptographically signed; review the trusted job identity and artifacts before accepting it. No test fixture constitutes a native runtime result.

## Still required for public distribution

Complete manual native feature testing, Windows signed installer validation and clean-install/upgrade/uninstall, a publisher signing certificate and timestamp, Linux production-key-pinned **AppImage** build with full X11/Wayland acceptance on the exact image, signed update feeds, license approval, final public download/support links, and approval of the release artifact hashes. The unsigned Linux QA tarball is not equivalent to a release AppImage.

**Do not upload public binary releases based only on a green QA summary.** Keep the public name `WebCom v3`; machine version remains `3.0.0`.

## Latest-77 native data-safety checks

The Linux native CI job now compiles and runs `webcom_linux_history_storage_tests`
against Qt Core and runs `test-qa-isolation.py` against the **real** WebCom
executable inside Xvfb. The former verifies non-destructive history replacement;
the latter verifies that neither QA switch can create/overwrite user-profile
data outside the runner's isolated temporary root. Both fail the Linux native
job if they fail. Running only portable or static tests does not complete these
native checks.

### Latest-81 source-only checks

Windows native acceptance must cover interrupted update downloads, an existing staged signed installer, and permission-denied replacement attempts. The new portable tests verify the shared atomic writer on this Linux build host; Python source contracts reject a return to fixed `.tmp` names, destination deletion, or non-exclusive update staging. Only an actual Windows/MSVC/WebView2 runner can certify that the Win32 APIs behave correctly in the real host.

### Latest-82 export-preservation checks

The Windows `webcom_user_export_file_tests` CTest runs on the native MSVC runner as well as portable Linux builds. It validates complete-or-no-change writes for Reader TXT/HTML/Markdown and support ZIP files. The actual Save As workflow and filesystem permissions must still be exercised on native Windows before binary release.
