"""Source-level safety contracts for the opt-in top-right WebCom browser menus.

These checks supplement (never substitute for) native Win32 and Qt UI tests.
"""
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
WINDOWS_APP = (ROOT / 'Windows/src/app.cpp').read_text(encoding='utf-8')
WINDOWS_MENU = (ROOT / 'Windows/src/dark_menu.cpp').read_text(encoding='utf-8')
WINDOWS_HEADER = (ROOT / 'Windows/src/dark_menu.h').read_text(encoding='utf-8')
WINDOWS_CMAKE = (ROOT / 'Windows/CMakeLists.txt').read_text(encoding='utf-8')
LINUX_APP = (ROOT / 'Linux/src/browser_window.cpp').read_text(encoding='utf-8')
LINUX_HEADER = (ROOT / 'Linux/src/browser_window.h').read_text(encoding='utf-8')


def section(source, begin, end):
    start = source.index(begin)
    return source[start:source.index(end, start)]


class ModernBrowserMenuContracts(unittest.TestCase):
    def test_new_styling_does_not_change_other_windows_popups(self):
        self.assertIn('MenuVisualStyle visual_style = MenuVisualStyle::Compact', WINDOWS_HEADER)
        self.assertIn('visual_style != MenuVisualStyle::Compact', WINDOWS_MENU)
        self.assertIn('MenuVisualStyle::Browser', WINDOWS_APP)
        self.assertIn('MenuVisualStyle::Profiles', WINDOWS_APP)

    def test_main_menu_has_chrome_like_regions(self):
        menu = section(WINDOWS_APP, 'void BrowserApp::Impl::MainMenu()', 'void BrowserApp::Impl::ProfileMenu()')
        for label in ('Set WebCom as your default browser', 'Your WebCom', 'Tools and actions',
                      'Workspaces and privacy', 'Passwords and autofill', 'History', 'Downloads',
                      'Bookmarks', 'Extensions', 'Delete browsing data', 'Zoom', 'Capture and save',
                      'Settings', 'Help', 'Exit'):
            self.assertIn(label, menu, label)
        for kind in ('MenuRowKind::Banner', 'MenuRowKind::Tiles', 'MenuRowKind::ProfileCard',
                     'MenuRowKind::Section', 'MenuRowKind::Footer'):
            self.assertIn(kind, menu)

    def test_quick_actions_use_existing_dispatch(self):
        menu = section(WINDOWS_APP, 'void BrowserApp::Impl::MainMenu()', 'void BrowserApp::Impl::ProfileMenu()')
        for cmd in ('NewTab', 'NewProfileWindow', 'PrivateTab'):
            self.assertIn(cmd, menu)
        self.assertIn('case NewProfileWindow: ProfileMenu();', WINDOWS_APP)
        # One window per profile; do not invent a new normal-window behavior.
        self.assertIn('one native', menu)

    def test_profile_menu_keeps_all_profile_management_actions(self):
        menu = section(WINDOWS_APP, 'void BrowserApp::Impl::ProfileMenu()', 'void BrowserApp::Impl::TabMenu(')
        for cmd in ('ProfileManager', 'ProfileBase +', 'AddProfile', 'RenameProfileDisplayNameCmd',
                    'ProfileColorMenu', 'ExportProfileBackupCmd', 'RestoreProfileBackupCmd',
                    'ExportProfileSetupCmd', 'ImportProfileSetupCmd', 'CreateProfileDesktopShortcutCmd',
                    'DeleteCurrentProfileCmd', 'PrivateTab'):
            self.assertIn(cmd, menu)
        self.assertIn('state_.profiles.size() < 32', menu)
        self.assertIn('MenuRowKind::ProfileCard', menu)
        self.assertIn('ProfileColor(appearance', menu)

    def test_tiles_are_real_accessible_buttons_not_dead_pictures(self):
        for code in ('TileCommand(', 'TileRect(', 'tile_buttons.push_back',
                     'WS_TABSTOP | BS_OWNERDRAW | BS_NOTIFY', 'WM_DRAWITEM',
                     'WM_COMMAND', 'WM_KEYDOWN', 'WM_MOUSEWHEEL', 'TileStep('):
            self.assertIn(code, WINDOWS_MENU)
        self.assertIn('state->TileCommand(tile.row, tile.part)', WINDOWS_MENU)
        self.assertIn('if (Actionable(selected) && IsTiles(selected))', WINDOWS_MENU)

    def test_footer_stays_visible_as_scroll_content_moves(self):
        for code in ('sticky_footer_index', 'scroll_view_bottom', 'scroll_content_height',
                     'DisplayRow(sticky_footer_index)', 'button.row == sticky_footer_index'):
            self.assertIn(code, WINDOWS_MENU)
        self.assertIn('state.items.back().kind == MenuRowKind::Footer', WINDOWS_MENU)

    def test_zoom_continues_dispatching_original_commands(self):
        self.assertIn('ZoomOut, ZoomIn, FullScreen, page', WINDOWS_APP)
        for code in ('DrawZoomButton(', 'ZoomRect(', 'PartCommand(index, part)'):
            self.assertIn(code, WINDOWS_MENU)

    def test_msvc_compiles_new_native_menu_during_early_gate(self):
        gate = section(WINDOWS_CMAKE,
                       'add_library(webcom_windows_compile_smoke OBJECT',
                       'target_compile_features(webcom_windows_compile_smoke')
        self.assertIn('src/app.cpp', gate)
        self.assertIn('src/dark_menu.cpp', gate)
        self.assertIn('src/annotation_editor.cpp', gate)

    def test_linux_has_top_right_menus_and_real_qt_buttons(self):
        for code in ('showProfilePopup()', 'profileAction_', 'QWidgetAction',
                     'StyleWebComPopup', 'AddWebComProfileCard', 'WebComTile',
                     'Set WebCom as your default browser', 'MoreMenuIcon()',
                     'QMenu::aboutToShow'):
            self.assertIn(code, LINUX_APP)
        self.assertIn('void showProfilePopup();', LINUX_HEADER)

    def test_linux_long_menu_keeps_tools_in_real_submenus(self):
        menu = section(LINUX_APP, 'void BrowserWindow::buildMenus()', 'void BrowserWindow::showProfilePopup()')
        for label in ('main->addMenu("Find and edit")',
                      'main->addMenu("Capture and save")',
                      'main->addMenu("More tools and privacy")',
                      'addMore("Saved sessions"', 'addCapture("Save page as PDF"',
                      'addFind("Find in page"'):
            self.assertIn(label, menu)
        # Avoid an off-screen, multi-column Qt menu full of advanced actions.
        self.assertNotIn('AddWebComSection(main,"More tools and privacy")', menu)

    def test_windows_menu_icon_gdi_cleanup_is_balanced(self):
        menu = section(WINDOWS_MENU, 'void IncognitoIcon(', 'RECT TileRectInRow(')
        self.assertEqual(menu.count('DeleteObject(pen);'), 1)
        self.assertEqual(menu.count('DeleteObject(brush);'), 1)

    def test_linux_profile_switching_preserves_validation_and_save_rollback(self):
        menu = section(LINUX_APP, 'void BrowserWindow::showProfilePopup()', 'void BrowserWindow::connectProfile()')
        for code in ('IsValidProfileName(key)', 'profile.name==profileName_', 'switchProfile(',
                     'SaveState(root_,state_,&error)', 'state_.profiles.pop_back()',
                     'Open private window', 'Manage profiles', 'Export profile backup'):
            self.assertIn(code, menu)
        self.assertNotIn('Google Account', menu)
        self.assertNotIn('Sync is on', menu)

    def test_no_runtime_migration_or_profile_engine_rewrite(self):
        for file in ('Windows/src/app.h', 'Windows/src/profile_host_impl.inl',
                     'Windows/src/storage.cpp', 'Linux/src/profile_runtime.cpp'):
            self.assertTrue((ROOT / file).is_file())
        self.assertNotIn('Guest profile', LINUX_APP)


if __name__ == '__main__':
    unittest.main()
