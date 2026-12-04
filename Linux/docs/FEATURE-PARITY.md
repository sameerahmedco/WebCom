# Linux feature parity contract

The Linux product must expose the same WebCom-owned feature areas and persist the same portable metadata formats as Windows. The portable implementation is enforced by `scripts/check-parity.py` and the copied CTest matrix.

| Feature area | Windows | Linux | Contract |
|---|---|---|---|
| Tabs / omnibox / New Tab | Win32 + WebView2 | Qt Widgets + Qt WebEngine | Same product behavior |
| Tab productivity | Search/reopen/duplicate/pin/keep-awake/mute/workspace/bulk-close | Same native actions | Root host-feature contract enforced |
| Page tools | Find/zoom/print | Find/zoom/PDF export | Equivalent user workflow; engine-native output path |
| Profiles/private | WebView2 profiles | QWebEngineProfile | Isolated persistent/off-record contexts |
| Workspaces / vertical tabs | Native | Native Qt | Same metadata/state |
| Bookmarks/history/sessions/recently closed | Full native managers + shared v3 models | Full native bookmark/history managers + shared v3 models | Same file/model contract; same import/search/delete/range helpers |
| Search providers | Shared v3 model | Shared v3 model | Same built-ins + safe custom template |
| Profile backup/restore | Shared v3 model | Shared v3 model | Same `.webcom-backup` format |
| Extensions | WebView2 extension APIs | Qt extension manager | Manifest V3; per-profile |
| Ad blocker/site exceptions | bundled MV3 + preferences | bundled MV3 + interceptor + preferences | Same exception store and extension payload |
| Downloads | WebView2 | Qt WebEngine | Same user surface; engine-native transfer object |
| Reader/capture/DevTools | native host | native host | Same actions, platform implementation |
| Password/autofill page | WebView2 preference controls | engine-owned boundary | Same privacy promise; Qt lacks equivalent host toggles |
| Privacy time ranges | WebView2 range API + shared model | shared WebCom range model | WebCom metadata ranged; Qt cookie/cache clear is profile-wide |
| First run / onboarding | Native Welcome checklist | Same shared onboarding progress model | Same four setup concepts |
| Crash / recovery evidence | Runtime session + Recovery | Shared runtime marker + Recovery/Diagnostics | Same portable evidence/privacy model |
| Default browser | Windows Default Apps | Explicit `xdg-settings` action | User-controlled; installer never silently changes default |
| External URL / single instance | mutex + `WM_COPYDATA` | `QLockFile` + user `QLocalServer` | One normal writer; later URL launches forward |
| Updates/rollback/release evidence | Windows signed installer flow | Linux packaging flow | Same fail-closed principle; package/signature mechanism differs |

Parity means the same WebCom feature contract and portable user metadata, not pretending WebView2 and Qt WebEngine have identical private engine APIs.

## Linux update channel

Linux Stable requires an **Ed25519 detached signature** over the exact HTTPS manifest bytes, verified against a publisher public key pinned into the native browser at build time. Missing keys and malformed/missing signatures fail closed. Only after a valid signature does WebCom interpret Stable channel/version/package HTTPS URL/SHA-256/byte count. The AppImage is streamed to Downloads with bounded memory, full signed size and SHA-256 verification. Installation remains manual and WebCom never elevates privileges or launches a package manager automatically.

Generate the Linux manifest and its `.sig` after producing the final verified AppImage using `scripts/new-stable-manifest.sh` and the offline operator-held private Ed25519 key; this script refuses unsigned Stable manifests and QA-only tarballs. Configure the browser with `WEBCOM_LINUX_STABLE_MANIFEST_URL` and `WEBCOM_LINUX_UPDATE_PUBKEY_HEX` **at build time**. Signing the manifest does not replace native AppImage/runtime/package acceptance; see `../PUBLIC-LAUNCH.md`.

Latest-61 expands `host-feature-contract.json` + `check-host-parity.py` to 25 cross-platform host contracts, including bookmark/data-portability and History/Recently Closed manager behavior. The portable-model hash comparison still proves shared-format identity; the host contract separately proves both native shells retain the required user-facing actions.
