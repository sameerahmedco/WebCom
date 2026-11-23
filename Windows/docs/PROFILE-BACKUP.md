# WebCom profile backup and restore

Latest-52 adds a portable `.webcom-backup` format for WebCom-owned profile metadata.

The feature is intentionally separate from the existing **Export profile setup** command. Profile setup exports preferences only. A profile backup can also preserve tabs, bookmarks, sessions, history and other WebCom metadata depending on the user's export choice.

## Export choices

When exporting a backup, WebCom asks whether to include browsing activity.

### Full metadata backup

Includes the current profile's WebCom-owned data when present:

- saved tabs, pinned/keep-awake state, tab groups and workspaces,
- startup pages and profile-local host preferences,
- bookmarks and bookmark folders,
- saved sessions,
- recently closed recovery entries,
- browsing history,
- download-list history, including locally recorded result paths/source URLs,
- site-permission choices stored by WebCom,
- appearance, New Tab, performance, search-provider and ad-blocker preferences.

### Privacy-light backup

Excludes:

- browsing history,
- download-list history,
- recently closed entries,
- saved site-permission choices.

It still retains saved tabs/workspaces, bookmarks, saved sessions and WebCom preferences.

## Always excluded

WebCom never puts these into `.webcom-backup`:

- saved password values,
- cookies,
- WebView2 local/session storage,
- WebView2 cache,
- WebView2 browsing database files,
- extension binaries,
- unpacked-extension source paths/metadata,
- downloaded files themselves.

A restored profile therefore starts with **fresh WebView2 site data and credential storage**.

## Restore policy

Backups restore into a **new profile key only**. WebCom does not overwrite a live/existing profile from a backup.

Restore validates:

- archive format/version,
- source profile name,
- fixed known metadata entry IDs,
- per-entry size limits,
- per-entry CRC-32 corruption checks,
- overall 16 MiB archive limit,
- the embedded profile state by round-tripping it through WebCom's canonical state parser/writer.

If metadata restoration succeeds but WebCom cannot commit the new profile to `state.v1`, the newly restored metadata files are removed again.

## Archive integrity and confidentiality

CRC-32 is used to detect accidental corruption. It is **not** a cryptographic signature and does not make a backup trusted simply because its checksum matches.

`.webcom-backup` files are **not encrypted**. A full backup can contain sensitive browsing history, URLs, local download paths, tabs and site-permission choices. Store backups only in locations you trust, and delete exports you no longer need.

WebCom does not automatically upload profile backups.

## Profile deletion

WebCom does not create hidden backups when a profile is deleted. The delete confirmation explicitly tells the user to export a backup first if they want to retain restorable WebCom metadata. This keeps "Delete profile" semantics honest: deleting a profile does not secretly retain a copy elsewhere.

Search provider preference metadata is included in both full and privacy-light backups because it is a browser setting rather than browsing activity.
