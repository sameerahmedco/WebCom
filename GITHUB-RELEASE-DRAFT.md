# WebCom v3 | Public release draft (publish ONLY after native approval)

**Title:** WebCom v3 (3.0.0) — Windows and Linux

WebCom is a desktop web browser built with a compact, dark-first interface. It aims to make everyday browsing practical across profiles, workspaces and tabs, while giving users control of their browsing data.

**Core capabilities**

- Tabs, profiles and private windows, workspaces and vertical tabs.
- Bookmarks, History, Recently Closed, sessions, search selection and downloadable profile backups.
- Reader mode, downloads, page tools, privacy controls, site information and Developer Tools.
- Built-in ad blocking, with per-site controls and best-effort YouTube ad skipping (coverage changes with video sites).
- Linux Stable updates: signed metadata, independently verified package SHA-256, explicit user download and manual installation.

**Platforms and engines:** Windows uses native Win32 and Microsoft Edge WebView2. Linux uses native C++20/Qt WebEngine. Engine differences mean extension compatibility, saved-password controls and privacy-data clearing are not identical; direct Chrome Web Store installation and Chrome Sync are **not** promised.

**Availability:** [fill only with exact approved Windows installer + Linux AppImage download links after the corresponding acceptance gates pass]. Publish a source archive separately if licensing permits.

**Minimum requirements:** [complete from native tested machines; do not guess].

**Security and privacy:** [link to final verified policy, disclosure and support URLs].

**Known limitations:** Chromium/Qt/WebView2 extension support depends on engine APIs; YouTube/website blockers may stop working when sites change; Linux installation and updates remain user-directed; the 300 MiB memory target is not a guaranteed real-world single-tab result.

This draft is not a claim that signed installable files currently exist. Keep it out of public release notes until launch approval and link verification are complete.
