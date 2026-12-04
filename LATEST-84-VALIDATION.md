# WebCom native compile corrections and GitHub homepage — source validation

## What the Windows build log proved

A real Windows MSVC build restored and verified the WebView2 SDK, configured successfully, passed its older 1,094-check source preflight, then stopped during compilation of `app.cpp`, `native_ui.inl`, and `windows_ui_tests.cpp`. It did **not** produce a successful native browser binary. The log is the basis for these targeted fixes.

## Corrected build errors

| Reported failure | Source correction |
| --- | --- |
| Non-const permission lookup invoked by const accessibility method | Made `NativeActionAccessibleName` non-const while retaining lazy permission loading |
| UTF-8 origin handed to a `std::wstring_view` formatter | Explicit `Wide(...)` conversion |
| Unknown `CheckUpdates` enum | Uses `CheckForUpdates` |
| `std::wstring` passed to `const wchar_t*` Quick Commands helper | Uses `c_str()` at the immediate copying call |
| Boolean sixth argument in `ShowTabSearch` call | Uses the published five-argument overload and default options |
| Win32 `LONG`/`DWORD` object ID warning under `/WX` | Explicit `DWORD` casts |
| C2001 newline in multiple C++ strings | Escaped line breaks in confirmation and download retry messages |
| C4456 shadowed retry count | Separate background retry local name |

The Windows release-manifest index was also refreshed: 30 stale hashes corrected and four previously unindexed source files added. The updated C++ Windows preflight now checks quoted literals, and a deliberately malformed fixture fails with a precise diagnostic before the browser build. Internal version and updater compatibility settings are unchanged.

## GitHub homepage

The root `README.md` is a product-facing homepage with the WebCom icon, two-column feature cards, grouped browser capabilities, Windows/Linux platform information, build instructions, and honest availability. The `Windows/README.md` and `Linux/README.md` now follow the same presentation style. No internal version counter or build-sequence label appears in these public landing pages. The detailed release history remains in `RELEASE-NOTES.md`.

## Checks executed in this Linux environment

| Check | Result |
| --- | --- |
| Windows portable CTest | 47/47 passed |
| Linux portable CTest | 57/57 passed |
| Repository Python tests | 73/73 passed |
| Linux Python tests | 143/143 passed |
| Ad-blocker Node tests | 8/8 passed |
| Windows C++ source preflight | 6,530 checks, 0 failures |
| Windows release source manifest | 256/256 hashes and file coverage verified |
| Invalid-string negative preflight fixture | Correctly rejected |
| Linux source preflight | 240/240 passed |
| Shared model parity | 142/142 byte-identical |
| Cross-platform host feature contracts | 25/25 passed |

**Not tested:** native MSVC/WebView2 compilation after these corrections; native Qt WebEngine launch; X11/Wayland; 300 MiB actual browsing measurement; Authenticode signing; real install/upgrade/uninstall. This is a corrected **source package**, not an approved Windows or Linux installer.

## Rebuild on Windows

From the extracted, corrected repository on a supported Windows PC:

```bat
cd Windows
build.cmd
```

A successful build must finish the entire WebCom target, UI-test target, CTest, and portable ZIP packaging. Do not rely on the earlier partial MSVC build log as proof of success. If MSVC reports another error after this source correction, use the **first compiler error** from the new `Windows/build-last.log` to identify the next defect.

## GitHub update status

The connected GitHub account has no accessible WebCom repository, so **no live GitHub README was changed**. The updated files are ready to commit when the WebCom repository is available. Publisher license approval and native acceptance are separate prerequisites for public distribution.
