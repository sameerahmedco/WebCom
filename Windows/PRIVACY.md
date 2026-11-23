# WebCom Privacy

This document describes privacy behavior implemented by WebCom v3 itself. Websites, Microsoft Edge WebView2, Windows, search providers, extension content, and external applications can have separate privacy behavior and policies.

## WebCom telemetry

WebCom v3 does **not** include a WebCom analytics or telemetry upload service and does not automatically upload crash reports, diagnostics, browsing history, cookies, passwords, form contents, or support bundles.


## Search providers

Search text entered in the address bar or New Tab search box is sent directly to the search provider selected for that WebCom profile. Google remains the default, and users can choose Bing, DuckDuckGo, Brave Search, or a validated custom HTTPS provider.

The selected provider can receive the query, IP address and ordinary network/request metadata and applies its own privacy policy. WebCom does not proxy a query or send it to multiple search providers. Custom providers are user-configured endpoints and must use HTTPS; WebCom percent-encodes query text before inserting it into the provider template.

## Browsing and WebView2

Web pages are rendered by the installed Microsoft Edge WebView2 Runtime. Visiting a website sends the normal network requests required to load that site, and websites can use their own cookies, storage, fingerprinting, accounts, analytics, and tracking technologies. WebCom's bundled blocker reduces some advertising/tracking requests but cannot guarantee that a site cannot track a visitor.

Google is the default search provider in this release. Searches sent through the omnibox are therefore requests to Google unless the user enters a direct address.

## Local browser data

Normal profiles can store local browser state such as history, bookmarks, saved sessions, recently closed tabs, profile preferences, permissions, downloads history, extension metadata, and WebView2 profile data. Private tabs are designed not to be added to WebCom's normal session/history/recently-closed stores; WebView2 private-profile behavior remains part of the runtime boundary.

Credential values are controlled by WebView2. WebCom exposes save/autofill controls but does not enumerate, decrypt, export, or display stored password values.

## Runtime logs and support exports

WebCom keeps a small bounded local runtime log for reliability diagnostics. HTTP, HTTPS, and local-file URLs are redacted from log details. Logs rotate locally and are not uploaded automatically.

Support Diagnostics, recovery reports, memory reports, and problem-report templates are created locally only after an explicit user action. Review any generated file before sharing it.

## Updates

Update checks are opt-in. Selecting Stable or Beta alone does not contact the release service. Once checks are enabled, WebCom may contact the configured HTTPS release-manifest endpoint in the background on a persisted six-hour cadence with bounded retry behavior. The hosting service can receive ordinary network metadata such as the user's IP address and the `WebCom/3.0.0 updater` user-agent string; WebCom does not attach browsing history, page URLs, cookies, passwords, form data, profile names, or diagnostics to those requests.

Automatic **verified** installer downloads are a separate opt-in preference. When enabled, WebCom may fetch the package URL from an accepted signed manifest and stage the installer only after size, SHA-256, Authenticode, product/version, and pinned-publisher verification. Installer launch and rollback remain explicit user actions; WebCom does not silently install, restart, or roll back itself. See `docs/BACKGROUND-UPDATES.md`.

## External applications

`mailto:`, `tel:`, and `sms:` links require confirmation before WebCom asks Windows to open another application. Other custom URL schemes are blocked by WebCom's external-protocol policy.

## Clearing data

WebCom provides profile data-clearing and profile-deletion controls. Downloaded files stored outside the profile and bookmarks intentionally preserved by a selected clear operation are not silently deleted.
## Profile backups

WebCom profile backups are created only after an explicit export action and are never uploaded automatically. A full `.webcom-backup` can contain browsing history, visited URLs, locally recorded download paths/source URLs, recently closed items, tabs/workspaces, bookmarks, saved sessions, site-permission choices and WebCom preferences. A privacy-light export excludes browsing history, download-list history, recently closed items and saved site-permission choices.

Profile backups never contain password values, cookies, WebView2 local/session storage, WebView2 cache/database files, extension binaries/source paths, or downloaded files themselves. Restored profiles start with fresh WebView2 site data.

`.webcom-backup` files are not encrypted. Treat them as personal data and store them only in locations you trust. CRC-32 fields detect accidental corruption; they are not cryptographic signatures.
## Clear browsing data

WebCom's Privacy Manager lets you choose a time range (last hour, 24 hours, 7 days, 4 weeks, or all time) and individual data categories before clearing. WebView2-managed categories can include browsing history, cookies/site data, disk cache, download history, autofill form data, and saved passwords. WebCom can also remove its own matching History, Recently Closed recovery, and download-list metadata.

Saved passwords, autofill and download-history cleanup are not preselected. Downloaded files are never deleted by this feature, and active or paused downloads remain in WebCom's Downloads list. Bookmarks and workspaces are preserved. Saved site-permission rules are not time-stamped by WebCom, so they remain a separate explicit all-time reset instead of being silently included in a time-range clear.

For a selected cleanup that includes WebView2-managed data, WebCom waits for the WebView2 clear operation to succeed before deleting the matching WebCom-owned history/recovery records. If the engine clear fails or is interrupted, those WebCom-owned records are left unchanged.

