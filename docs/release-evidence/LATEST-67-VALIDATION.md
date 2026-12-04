# WebCom v3 | Latest-67 source validation

**Product:** WebCom v3 / 3.0.0. **Package:** cumulative Windows and Linux source.
**Status:** Source QA only; public binary release **NOT APPROVED**.

## Tests run in this environment

| Check | Result |
|---|---|
| Linux GCC portable CTest | **55/55 passed** |
| Windows portable CTest from unchanged Windows tree | **45/45 passed** |
| Python script/regression tests | **90/90 passed** |
| Ad blocker/YouTube helper tests (Node) | **8/8 passed** |
| Linux source preflight (including Latest-67 guards) | **193/193 passed** |
| Shared-model exact source/test parity | **141/141 byte-identical** |
| Native-host feature contract parity | **25/25 passed** |
| New download-policy test | GCC and Clang C++20 `-Wall -Wextra -Werror` passed |
| Native acceptance evidence parser | **15/15 passed** (also in CTest) |
| Packaged-candidate negative tests | **18/18 passed** (also in CTest) |
| Windows source files | **253/253 unchanged** from Latest-66 |
| Source SHA-256 index | **478/478 files verified** |
| Repository quick validation | Passed |

The full Clang matrix was not rerun; the changed download-policy test passed
under Clang. The Qt WebEngine C++ SDK is not installed in this container, so
native Linux window compilation and runtime QA were **not** attempted here.
No Windows installer/signature or native Linux AppImage was built.

## New coverage and limitations

- Linux saves require a user-chosen target; dangerous names, collisions,
  symlinks, repeated prompts, and auto-started page saves are rejected.
  The native Qt signals and dialogs still need manual acceptance testing.
- The Linux native harness now has two distinct modes: private/no persistent
  profile, and normal/isolated disk-backed profile with one-tab JavaScript/DOM
  rendering. The packaged **normal** mode is wired to the 300 MiB CI smoke gate.
- The 300 MiB threshold is a sampled *local 48-row DOM fixture*, not proof
  that a normal tab on Google, YouTube or other sites fits this budget.
- GitHub native build workflow has been edited **but not executed** here.

## Hard blockers before public binary launch

Native Qt/WebEngine build under real X11 and Wayland, Qt and Windows download
UI smoke, fresh Windows MSVC/WebView2 build, signed installer and clean
install/update/uninstall acceptance, actual AppImage creation, extended memory
measurement on representative sites, external security/privacy review,
license/publisher/support identity, and operator approval on **exact binaries**.

The file-level source hash index is **unsigned**; archive SHA-256 must be
verified against a separate trusted publication record.
