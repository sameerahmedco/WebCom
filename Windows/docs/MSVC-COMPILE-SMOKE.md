# WebCom focused MSVC compile smoke

Latest-51 adds an early Windows/MSVC compile-smoke phase before the complete native browser build.

## Why this exists

Earlier real Windows builds reached deep into the native target graph before failing on compiler-specific source patterns. The important regression classes were:

- Win32 `POINT` / `RECT` coordinates use `LONG`, while generic integer literals and GDI+ overloads can cause ambiguous MSVC template/overload resolution.
- Native UI test code must see `StartupMode` through `storage.h` and use the namespace-qualified enum rather than a field-order-sensitive `SavedProfile` positional aggregate.
- Menu command identifiers must not reuse member-function names such as workspace rename/delete actions.

The source-preflight already rejects these patterns. Latest-51 adds an actual Windows compile target so the relevant headers and implementation compile under the selected MSVC toolchain before the expensive full browser target begins.

## Target

CMake target:

```text
webcom_windows_compile_smoke
```

It compiles:

```text
tests/windows_msvc_compile_smoke.cpp
src/annotation_editor.cpp
```

The smoke source exercises:

- explicit `std::clamp<LONG>` selection,
- integer GDI+ `DrawLine` overload selection through `static_cast<INT>`,
- `StartupMode::Continue` through the current `SavedProfile` definition,
- the current `MenuItem` aggregate shape.

The real annotation editor is included so its actual Win32/GDI+ implementation is compiled, not merely a simplified model.

## Build order

`Build.ps1` now performs:

1. source-preflight compilation and execution,
2. `webcom_windows_compile_smoke`,
3. full WebCom + Windows UI harness build,
4. CTest,
5. package verification.

The production `WebCom` target and `webcom_windows_ui_tests` also depend on the smoke target, so direct CMake builds retain the early dependency.

## Release evidence

A Release-ready package must record:

```text
MSVC compile smoke: PASSED before the full browser build (...)
```

`Test-WindowsAcceptance.ps1` also requires the Windows build log to show both the focused compile-smoke phase and the `webcom_windows_compile_smoke` target. `Verify-BuildPackage.ps1` rejects a Release-ready package that does not record the passed phase.

## What this does not prove

The smoke target is an early compiler-regression gate. It does not replace the complete Windows build, native UI harness, real WebView2 launch, installer/UAC tests, accessibility acceptance, DPI tests, memory acceptance, signing, or the Release Candidate workflow.
