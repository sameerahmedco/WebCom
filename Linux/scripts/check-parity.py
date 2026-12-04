#!/usr/bin/env python3
from pathlib import Path
import hashlib, sys
root=Path(__file__).resolve().parents[2]
win=root/'Windows'; lin=root/'Linux'
errors=[]; checked=0
for src in sorted((lin/'shared'/'src').glob('*')):
    if not src.is_file(): continue
    peer=win/'src'/src.name
    if not peer.exists(): errors.append(f'missing Windows peer: src/{src.name}'); continue
    checked+=1
    if hashlib.sha256(src.read_bytes()).digest()!=hashlib.sha256(peer.read_bytes()).digest(): errors.append(f'model drift: src/{src.name}')
for src in sorted((lin/'shared'/'tests').glob('*')):
    if not src.is_file(): continue
    peer=win/'tests'/src.name
    if not peer.exists(): errors.append(f'missing Windows peer: tests/{src.name}'); continue
    checked+=1
    if hashlib.sha256(src.read_bytes()).digest()!=hashlib.sha256(peer.read_bytes()).digest(): errors.append(f'test drift: tests/{src.name}')
required=['core.cpp','storage.cpp','bookmarks.cpp','search_preferences.cpp','privacy_cleanup_model.cpp','profile_backup_model.cpp','saved_sessions.cpp','recently_closed_model.cpp','ad_blocker_preferences.cpp','site_permissions.cpp','update_model.cpp','diagnostics_model.cpp']
for name in required:
    if not (lin/'shared'/'src'/name).exists(): errors.append(f'missing parity model: {name}')

# Host-level parity invariants: the Linux implementation must keep the same
# product areas while using the Qt WebEngine equivalents.
host=(lin/'src'/'browser_window.cpp').read_text()
profile=(lin/'src'/'profile_runtime.cpp').read_text()
cmake=(lin/'CMakeLists.txt').read_text()
required_host={
    'workspaces':'addWorkspace()',
    'vertical tabs':'toggleVerticalTabs()',
    'tab sleeping':'setLifecycleState(QWebEnginePage::LifecycleState::Frozen)',
    'duplicate tabs':'closeDuplicateTabs()',
    'search providers':'SearchProviderDisplayName',
    'bookmarks':'SaveBookmarks',
    'history':'SaveHistoryFile',
    'saved sessions':'SaveNamedSessions',
    'recently closed':'SaveRecentlyClosed',
    'profile backup':'ExportProfileBackup',
    'profile restore':'RestoreProfileBackupFiles',
    'privacy':'clearBrowsingData()',
    'extensions':'installExtension()',
    'reader mode':'readerMode()',
    'capture':'captureViewport()',
    'split view':'openSplitView()',
    'site security':'siteInfo()',
    'downloads':'downloadRequested',
    'private browsing':'openPrivateWindow()',
    'DevTools':'setDevToolsPage',
    'New Tab shortcuts':'AddHomeShortcut',
    'ad blocker exceptions':'SaveAdBlockerSiteExceptions',
    'safe update check':'checkForUpdates()',
    'verified update download':'state->hash.addData(chunk)',
    'tab search':'showTabSearch()',
    'reopen closed tab':'reopenClosedTab()',
    'tab context menu':'showTabContextMenu',
    'duplicate tab action':'duplicateTab(int index',
    'pin tab action':'togglePinTab',
    'keep-awake tab action':'toggleKeepAwakeTab',
    'mute tab action':'toggleMuteTab',
    'move tab to workspace':'moveTabToWorkspace',
    'close other tabs':'closeOtherTabs',
    'close tabs right':'closeTabsToRight',
    'find in page':'findInPage()',
    'zoom controls':'zoomReset()',
    'PDF export':'savePagePdf()',
}
for label,token in required_host.items():
    if token not in host and token not in profile:
        errors.append(f'Linux host missing feature invariant: {label} ({token})')
for token in [r'WEBCOM_LINUX_RELEASE\t1','scheme()!=QStringLiteral("https")','state->hash.result().toHex()!=expectedSha256','will not install it automatically']:
    if token not in host: errors.append(f'Linux update safety invariant missing: {token}')
for token in ['QWebEngineProfile','PersistentPermissionsPolicy::StoreOnDisk','setUrlRequestInterceptor','extensionManager()']:
    if token not in profile: errors.append(f'Linux profile host missing Qt WebEngine invariant: {token}')
for token in ['find_package(Qt6 6.10 REQUIRED','WebEngineCore','WebEngineWidgets','WEBCOM_BUILD_APP']:
    if token not in cmake: errors.append(f'Linux CMake missing native browser invariant: {token}')
# Keep the Windows-only regressions from the user's real MSVC logs permanently guarded.
annotation=(win/'src'/'annotation_editor.cpp').read_text()
ui_tests=(win/'tests'/'windows_ui_tests.cpp').read_text()
if 'std::clamp<LONG>' not in annotation: errors.append('Windows regression guard missing: explicit LONG clamp')
if 'static_cast<INT>(a.x)' not in annotation: errors.append('Windows regression guard missing: explicit GDI+ INT DrawLine coordinates')
if 'webcom::StartupMode::Continue' not in ui_tests: errors.append('Windows regression guard missing: qualified StartupMode in UI tests')

print(f'WebCom parity check: {checked} shared source/test files compared')
if errors:
    for e in errors: print('FAIL:',e)
    sys.exit(1)
print('WebCom parity check passed: Linux portable models/tests are byte-identical to Windows v3.')
