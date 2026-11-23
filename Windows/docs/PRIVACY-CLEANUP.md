# WebCom Privacy Cleanup

Latest-55 replaces the old immediate whole-profile **Delete browsing data** action with a reviewable Privacy Manager workflow.

## Time ranges

WebCom supports:

- Last hour
- Last 24 hours
- Last 7 days
- Last 4 weeks
- All time

For bounded ranges, the Windows host calls WebView2 `ICoreWebView2Profile2::ClearBrowsingDataInTimeRange`. WebView2 uses UNIX-epoch seconds with an inclusive start and exclusive end; WebCom captures one `now` value for the cleanup and uses that same boundary for its own metadata.

## Categories

Users can independently select:

- Browsing history
- Cookies and site data
- Cached files and pages
- Download history
- Autofill form data
- Saved passwords
- Recently Closed recovery

The default selection is History + Cookies/site data + Cache + Recently Closed. **Saved passwords, autofill and download history are not preselected.**

## What WebCom keeps

This cleanup never deletes:

- downloaded files,
- bookmarks,
- workspaces,
- profile backups,
- saved site-permission rules.

Active and paused downloads remain in the WebCom Downloads list. Selecting Download history removes only removable history/list records in the chosen range; it does not cancel a download or remove a downloaded file.

Saved site-permission rules are intentionally separate because WebCom's permission-rule format does not store a creation timestamp. Privacy Manager keeps **Reset all permissions** as an explicit all-time operation instead of pretending those rules can be safely filtered by time.

## Transaction boundary

If the selected categories contain WebView2-managed data, WebCom performs the WebView2 operation first. Only after the completion handler reports success does WebCom remove matching local History, Recently Closed, and download-list entries.

If WebView2 reports failure/interruption, the WebCom-owned metadata stays unchanged. This avoids a misleading partial cleanup in which the browser UI says history is gone while engine-managed cookies/cache/password data was not actually removed.

A selection containing only WebCom-owned data (for example, only Recently Closed recovery) does not require a normal WebView2 page to have been created first.

## Keyboard/menu behavior

`Ctrl+Shift+Del` and **Delete browsing data...** open Privacy Manager at the reviewable cleanup surface. They do not immediately erase the profile.

## Release acceptance

The exact signed Windows candidate must verify:

1. every time range,
2. independent category toggles,
3. safe default selection,
4. WebView2 + WebCom coordinated success behavior,
5. no-local-wipe behavior when WebView2 fails,
6. active/paused download protection,
7. preservation of downloaded files/bookmarks/workspaces/permissions,
8. accessibility/keyboard activation of range/category controls,
9. `Ctrl+Shift+Del` routing.

Record the result with `New-ManualAcceptanceReport.ps1 -PrivacyCleanupPassed`.
