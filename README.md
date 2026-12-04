<p align="center">
  <img src="Windows/resources/webcom-icon.png" alt="WebCom browser icon" width="112" />
</p>

<h1 align="center">WebCom</h1>

<p align="center"><strong>Make room for better browsing.</strong></p>
<p align="center">
  A desktop web browser designed around a clean interface, useful everyday tools,
  flexible workspaces, and control over your browsing experience.
</p>
<p align="center">
  <strong>Windows</strong> &nbsp; | &nbsp; <strong>Linux</strong>
</p>
<p align="center">
  <a href="#explore-webcom">Explore features</a> &nbsp;&middot;&nbsp;
  <a href="#get-started">Get started</a> &nbsp;&middot;&nbsp;
  <a href="#platforms">Platforms</a> &nbsp;&middot;&nbsp;
  <a href="#for-developers">For developers</a>
</p>

---

## A browser that works the way you do

Keep projects organized, move between profiles, recover tabs, and browse with fewer distractions. WebCom brings the familiar essentials of a modern browser into a compact desktop experience, with built-in tools for privacy, reading, and productivity.

> **Availability:** WebCom is currently supplied as source code for development and testing. Verified public installers are **not available yet**. See [release readiness](#release-readiness) before distributing builds.

## Explore WebCom

<table>
  <tr>
    <td width="50%" valign="top">
      <h3>Tabs, your way</h3>
      <p>Keep what matters close with tab search, pinned tabs, vertical tabs, split view, and quick reopen. Put idle tabs to sleep when you need to save resources.</p>
    </td>
    <td width="50%" valign="top">
      <h3>Space for every project</h3>
      <p>Organize browsing with workspaces, saved sessions, recently closed tabs, and a New Tab dashboard with shortcuts and recent sites.</p>
    </td>
  </tr>
  <tr>
    <td valign="top">
      <h3>Profiles and private browsing</h3>
      <p>Switch between separate browser profiles, open private browsing sessions, and export or restore selected profile settings.</p>
    </td>
    <td valign="top">
      <h3>Privacy you can see</h3>
      <p>Review site permissions, manage browsing data, and pause or resume the bundled ad blocker for individual sites.</p>
    </td>
  </tr>
  <tr>
    <td valign="top">
      <h3>Read, capture, and save</h3>
      <p>Use Reader Mode, take screenshots, print pages, save PDFs, zoom, find in page, and manage downloads without leaving your browser.</p>
    </td>
    <td valign="top">
      <h3>Made for desktop</h3>
      <p>Native-style controls, keyboard shortcuts, theme options, accessibility support, performance controls, and diagnostics for troubleshooting.</p>
    </td>
  </tr>
</table>

## Everything inside the browser

| Area | Browser features |
| --- | --- |
| **Menus and profiles** | Chrome-inspired, charcoal-colored three-dot menu and separate profile switcher with quick actions, grouped tools, profile avatars, and local-profile status |
| **Browsing** | Address and search bar, back/forward, refresh, New Tab page, search provider choice, find in page, zoom, and Developer Tools |
| **Tabs** | Search, pin, duplicate, mute, reopen closed, close duplicates, vertical/horizontal layouts, split view, and tab sleeping |
| **Organization** | Workspaces, saved sessions, recently closed tabs, tab groups, and startup options |
| **Bookmarks and history** | Bookmark manager and folders, HTML bookmark import/export, searchable browsing history, and site-based cleanup |
| **Profiles** | Multiple profiles, private browsing, profile setup, and selective backup/restore |
| **Downloads** | Download list, progress controls, cancellation, and supported retry/reopen actions |
| **Passwords and autofill** | Browser-engine-managed saved passwords and autofill controls; local profile boundaries apply |
| **Extensions** | Manage supported unpacked Chromium extensions, subject to engine compatibility |
| **Site security** | HTTPS/certificate information, site permissions, and connection details where exposed by the host engine |
| **Privacy** | Site permissions, browsing-data cleanup, cookie/site-data controls, and site information |
| **Ad blocking** | Bundled blocker, per-site pause controls, and a best-effort YouTube ad-skip helper |
| **Reading and capture** | Reader Mode, printing, PDF export, screenshots, and capture tools |
| **Personalization** | Themes, profile colors, New Tab shortcuts, and workspace controls |
| **Reliability** | Crash/session recovery, diagnostics, update verification, and safe local export paths |
| **Accessibility** | Keyboard navigation and native accessibility support; individual integrations depend on the platform |

WebCom is not a Chromium fork. Browser engines and some capabilities differ between the Windows and Linux hosts; see [platform details](#platforms). The bundled ad blocker does not guarantee that every advertisement, including every YouTube ad, is removed.

## Platforms

| | Windows | Linux |
| --- | --- | --- |
| **Desktop host** | Native Win32 / C++ | Qt / C++ |
| **Web engine** | Microsoft Edge WebView2 | Qt WebEngine (Chromium-based) |
| **App experience** | Native Windows browser controls | Qt desktop browser controls |
| **Build guide** | [Windows instructions](Windows/HOW_TO_BUILD.md) | [Linux instructions](BUILD.md) |

Chrome Sync and direct Chrome Web Store installation are **not** built-in. Unpacked Chromium extensions are supported only to the extent permitted by the host web engine. Password and autofill data remain under the corresponding browser engine's controls; profile backup does not export those secrets.

## Get started

The repository includes independent **Windows/** and **Linux/** applications with shared feature/state models.

**Windows** - Windows 10/11, MSVC C++ toolchain, Windows SDK, and WebView2:

```bat
cd Windows
build.cmd
run.cmd
```

**Linux** - CMake, a C++20 compiler, OpenSSL development libraries, and Qt WebEngine with the supported SDK:

```bash
cd Linux
./build.sh
./run.sh
```

For setup details and native runtime requirements, use the [Windows build guide](Windows/HOW_TO_BUILD.md) or [Linux build guide](BUILD.md). Builds generated from this source should be treated as test builds until their native acceptance checks pass.

## For developers

| Resource | Purpose |
| --- | --- |
| [Architecture and host parity](DUAL-PLATFORM.md) | How the two desktop hosts share features and state |
| [Feature contracts](host-feature-contract.json) | Source-level cross-platform capability checks |
| [Windows browser features](Windows/docs/FEATURES.md) | Detailed Windows implementation notes |
| [Linux feature parity](Linux/docs/FEATURE-PARITY.md) | Linux implementation and engine differences |
| [Native QA](NATIVE-QA.md) | Running Windows, X11, and Wayland acceptance |
| [Security](Windows/SECURITY.md) | Vulnerability reporting and safe testing |
| [Contributing](Windows/CONTRIBUTING.md) | Developer guidance |
| [Development history](RELEASE-NOTES.md) | Engineering changes and internal release history |

For quick repository source checks:

```bash
python3 verify-source-hashes.py
python3 validate-repo.py --quick
```

Source hashes confirm that files match the supplied index; they are not a publisher signature.

## Release readiness

The project currently requires native Windows/MSVC/WebView2 and Linux/Qt WebEngine browser-launch results, X11/Wayland testing, realistic memory measurements, signed distribution artifacts, and clean-install/upgrade checks before installers can be advertised as production-ready. No public application license has yet been approved; do not assume this source can be redistributed as an open-source release.

See the [public-launch checklist](PUBLIC-LAUNCH.md). Actual product screenshots will be added when verified native builds are available; this page intentionally does not use mockups as screenshots.
