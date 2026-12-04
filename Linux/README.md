<p align="center"><img src="../Windows/resources/webcom-icon.png" width="100" alt="WebCom browser icon" /></p>
<h1 align="center">WebCom for Linux</h1>
<p align="center"><strong>A compact Qt desktop browser powered by Qt WebEngine.</strong></p>
<p align="center"><a href="../README.md">Explore all browser features</a> &middot; <a href="../BUILD.md">Build instructions</a> &middot; <a href="docs/FEATURE-PARITY.md">Feature parity</a></p>

## Everyday browsing, organized

WebCom on Linux includes tab search, vertical tabs, workspaces, separate profiles, private browsing, history and bookmarks managers, saved sessions, downloads, Reader Mode, screenshots, PDF export, site permissions, and bundled ad blocking.

| Browsing tools | Privacy and productivity |
| --- | --- |
| Address bar, tabs, tab search, and split view | Profiles, private browsing, and workspaces |
| Bookmarks, history, and recently closed tabs | Site permissions, browsing data, and ad blocker controls |
| Downloads, page search, zoom, and Reader Mode | Tab sleeping, saved sessions, and profile backup |
| Screenshots and PDF export | Recovery and diagnostics |

The [main WebCom page](../README.md) presents the full cross-platform feature set. Individual Linux integrations depend on the installed Qt WebEngine version.

## Build WebCom

Requires CMake, Ninja, a C++20 compiler, OpenSSL development files, and a supported Qt 6 WebEngine SDK with Qt Widgets and associated components.

```bash
./scripts/install-deps-debian.sh
./build.sh
./run.sh
```

See the [Linux build guide](../BUILD.md) for SDK setup. Native browser launch must be tested under both X11 and Wayland before release; passing portable C++ tests is not sufficient.

## More information

- [Linux feature parity and engine boundaries](docs/FEATURE-PARITY.md)
- [Desktop integration](docs/DESKTOP-INTEGRATION.md)
- [Release acceptance checklist](docs/RELEASE-CHECKLIST.md)
- [Cross-platform architecture](../DUAL-PLATFORM.md)
- [Public-release prerequisites](../PUBLIC-LAUNCH.md)

The source contains QA packaging and update-verification tooling, not an approved public installer. The bundled blocker cannot guarantee coverage on all websites. Chrome Sync and direct Chrome Web Store installation are not included.
