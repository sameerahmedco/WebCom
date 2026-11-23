# WebCom Search & Omnibox Choice

Latest-54 makes WebCom's address-bar and New Tab search provider a **per-profile preference** instead of hard-wiring every search to Google.

Google remains the default for existing profiles and for profiles that have never changed this setting. No existing user is silently moved to another provider.

## Built-in providers

WebCom includes four fixed HTTPS search templates:

- Google
- Bing
- DuckDuckGo
- Brave Search

Selecting a provider changes ambiguous/search text typed into the omnibox, the New Tab search box, profile-targeted launch requests, and the search action shown in omnibox suggestions. Explicit website addresses still open directly and do not pass through the search provider.

For example, with DuckDuckGo selected:

```text
privacy browser
```

becomes a DuckDuckGo query, while:

```text
example.com
```

still opens `https://example.com` directly.

## Custom providers

A custom provider requires:

- a display name of 1–40 characters,
- an **HTTPS** URL template,
- exactly one `{searchTerms}` placeholder,
- the placeholder to appear **after the provider hostname**,
- no spaces/control characters in the URL template.

Example:

```text
https://search.example/find?q={searchTerms}&source=webcom
```

WebCom percent-encodes the user's UTF-8 query before substituting it. Custom templates cannot place the search phrase in the hostname, cannot contain embedded credentials, and cannot use HTTP.

If a saved custom provider becomes invalid/corrupt, WebCom fails safely back to Google rather than using an unvalidated URL template.

## Per-profile behavior

The choice is stored in a bounded versioned file under the profile's WebCom-owned Search metadata. Different WebCom profiles can therefore use different providers simultaneously.

Search preference changes do not modify WebView2 cookies, accounts, passwords, site storage, history, or Windows' default browser configuration.

## Profile backup and restore

`.webcom-backup` includes the per-profile search preference in both full and privacy-light backups because it is a browser preference rather than browsing activity.

Restoring the backup into a new profile restores the selected provider or validated custom template under the new profile key. Passwords, cookies and WebView2 storage remain excluded as described in `docs/PROFILE-BACKUP.md`.

## Privacy

When a user submits search text, the query is sent to the selected provider's HTTPS endpoint. That provider can receive ordinary network metadata such as IP address and request headers and applies its own privacy policy.

WebCom does not proxy search queries and does not send the same search to multiple providers. Choosing a custom provider means the user is explicitly choosing the HTTPS endpoint that receives search text.

## Windows release acceptance

Before Stable release, verify on real Windows:

1. New/existing profiles with no search preference still use Google.
2. Google, Bing, DuckDuckGo and Brave Search each produce the expected HTTPS query URL.
3. Explicit domains/URLs bypass search even when a non-Google provider is selected.
4. Omnibox suggestion text and New Tab branding show the selected provider.
5. Two concurrently open profiles can use different providers independently.
6. Custom HTTPS templates accept exactly one `{searchTerms}` token and reject HTTP, duplicate/missing tokens, credentials, spaces and hostname substitution.
7. A custom provider query containing spaces, `+`, `&`, Unicode and reserved characters is percent-encoded before navigation.
8. Profile backup/restore carries the search preference into the new profile.
9. Deleting a profile removes its Search metadata file.
