<p align="center"><img src="resources/webcom-icon.png" width="100" alt="WebCom browser icon" /></p>
<h1 align="center">WebCom for Windows</h1>
<p align="center"><strong>A familiar web browser with native Windows controls and Microsoft Edge WebView2 rendering.</strong></p>
<p align="center"><a href="../README.md">Explore all browser features</a> &middot; <a href="HOW_TO_BUILD.md">Build instructions</a> &middot; <a href="docs/WINDOWS-ACCEPTANCE.md">Native testing</a></p>

## Browse your way

WebCom combines smart tab management, profiles, workspaces, a customizable New Tab page, privacy controls, bundled ad blocking, bookmarks, download management, and Reader Mode in a compact Windows desktop interface.

| Everyday browsing | Productivity and control |
| --- | --- |
| Tabs, vertical tabs, tab search, split view | Workspaces, saved sessions, and recently closed tabs |
| Bookmarks, history, search providers | Multiple profiles and private sessions |
| Reader Mode, screenshots, printing | Site permissions, ad-block pause controls |
| Downloads and failed-download retry | Tab sleeping, accessibility options, diagnostics |

The full feature overview is on the [main WebCom page](../README.md).

## Build WebCom

Requires a supported Windows desktop, Visual Studio C++ Build Tools, a Windows SDK, CMake/Ninja, and the pinned WebView2 SDK. The build restores and checks the dependency as documented in [HOW_TO_BUILD.md](HOW_TO_BUILD.md).

```bat
build.cmd
run.cmd
```

Do not distribute output as an approved installer until it passes native browser execution, memory, installer, update, and signing acceptance. See [Windows acceptance](docs/WINDOWS-ACCEPTANCE.md) and the [public-release checklist](docs/PUBLIC-RELEASE-CHECKLIST.md).

## Technical documentation

- [Build and run](HOW_TO_BUILD.md)
- [Feature details](docs/FEATURES.md)
- [Privacy controls](PRIVACY.md)
- [Security and support](SECURITY.md)
- [Development history](docs/RELEASE-NOTES.md)

WebCom is built around WebView2 and does not provide Chrome Sync, direct Chrome Web Store installation, or a custom Chromium fork. Browser engine behavior can differ from other Chromium-based browsers.
