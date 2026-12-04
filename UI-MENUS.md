# WebCom menus: design and acceptance

The GitHub homepage describes WebCom as a browser; internal snapshots are tracked in RELEASE-NOTES.md, not shown in the browser UI. Both top-right menus are Chrome-inspired but retain WebCom language and supported actions.

## Windows native implementation

- `Windows/src/app.cpp`: MainMenu and ProfileMenu provide actual command IDs; no change to Dispatch, browser engine, state, process security, or profile host.
- `Windows/src/dark_menu.{h,cpp}`: opt-in `Browser` and `Profiles` menu layout. Other popups remain `Compact` by default.
- Main menu: blue default-app banner, new tab / profiles / Incognito quick tiles, current profile hero, browsing sections, zoom and reading/capture tools, workspaces/privacy, pinned Settings/Help/Exit.
- Profile menu: current local identity, passwords, profile customization, saved profiles with current/running status and color, backup/restore, add, private, manage, delete. No fake online-account or guest sign-in state.
- All action tiles have Win32 owner-drawn button controls, names for assistive technology, and keyboard focus. Esc dismisses; up/down chooses rows; left/right chooses tile; Return activates; wheel scrolls the content independently of the footer.

## Linux Qt implementation

- `Linux/src/browser_window.cpp`: Qt stylesheet and QWidgetAction widgets for the main menu, toolbar three-dot button and profile avatar, profile switcher, zoom row, real actions. Less-common commands live in styled Find and edit, Capture and save, and More tools and privacy submenus, avoiding a huge multi-column top-level popup.
- Profiles switch through the existing Qt profile runtime; new profile names are validated and the registry save must succeed before switching. There is no cookie/password/profile data migration.
- `New tab`, `Profiles` and `Private window` are provided. Separate guest-account sign-in and Chrome/Google Sync are not implemented.

## Native manual acceptance (pending)

Test in a fresh source checkout, without replacing the installed WebCom executable. Keep the existing profile data directory intact.

1. **Build:** Windows `Windows/build.cmd` must complete with MSVC `/W4 /WX`; Linux `Linux/build.sh` must complete with installed Qt WebEngine SDK. Early Windows compile gate includes app.cpp and dark_menu.cpp.
2. **Main popup:** open from the top-right control; verify rounding, width, grouping, clipping at 100%, 125%, 150%, and 200% DPI. Test small 768p screen and multiple monitors.
3. **Quick actions:** create a new tab; open profile switcher; open a private tab/window. Do not expect a second normal window from Windows' Profiles button.
4. **Profile popup:** test multiple profiles including long Unicode labels, current profile card, colors, create, switch, manage, and import/export. Confirm saved tabs and downloads stay intact.
5. **Input:** pointer, touchpad wheel, Tab, Shift+Tab, Up/Down, Left/Right in tile row, Enter/Space, Escape, and outside click. Verify Settings/Help/Exit stay visible on a short screen in Windows.
6. **Zoom:** use minus/plus/reset repeatedly; percentage updates when reopened; fullscreen toggles. Verify disabled page actions are not silently invoked.
7. **Persistence:** after menu use, restart and verify open tabs, bookmarks, profile settings, and password/autofill boundaries remain unchanged.
8. **Accessibility:** test Windows screen reader/keyboard names for tile actions and Qt focus/contrast, along with WebCom's high-contrast and reduced-motion settings.
9. **Regression:** check new menu does not break tab context menu, bookmark popups, history, downloads, ad blocker, extension manager, or print/export.
10. **Rollback:** if build or native smoke fails, keep the currently working executable; do not replace live files. Use previous source to rebuild while retaining the same saved profile directory.

## Validation distinction

Portable C++ tests and static source contracts verify shared logic and action wiring only. This environment cannot compile the new Win32 renderer with MSVC or start Qt WebEngine. They must not be described as a passed native UI or public-release acceptance test.
