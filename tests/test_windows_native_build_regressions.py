"""Portable source contracts for Win32 errors observed in an actual MSVC build.

These prevent known syntax/API regressions without pretending a Linux-hosted
source check is equivalent to compiling the Win32 browser with MSVC.
"""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
APP = (ROOT / 'Windows/src/app.cpp').read_text(encoding='utf-8')
UI = (ROOT / 'Windows/src/native_ui.inl').read_text(encoding='utf-8')
WIN_TEST = (ROOT / 'Windows/tests/windows_ui_tests.cpp').read_text(encoding='utf-8')
PREFLIGHT = (ROOT / 'Windows/tools/source_preflight.cpp').read_text(encoding='utf-8')
README = (ROOT / 'README.md').read_text(encoding='utf-8')


class ReportedMSVCCompilerFailures(unittest.TestCase):
    def test_accessible_labels_support_lazy_permission_load_and_utf8_origins(self):
        self.assertIn('std::wstring NativeActionAccessibleName(const NativeAction& action);', APP)
        self.assertIn('std::wstring BrowserApp::Impl::NativeActionAccessibleName(const NativeAction& action) {', APP)
        self.assertIn('Wide(privacy_origins[command - PrivacyPermissionBase])', APP)

    def test_native_ui_uses_current_enum_and_search_api(self):
        self.assertIn('{L"Check for updates",CheckForUpdates}', UI)
        self.assertNotIn('{L"Check for updates",CheckUpdates}', UI)
        self.assertIn('SleepTimeoutSettingsDetail(sleep_timeout_).c_str()', UI)
        self.assertIn('selected=ShowTabSearch(owner,{r.left,r.bottom+D(6)},items,dpi_,&palette_);', UI)
        self.assertNotIn('ShowTabSearch(owner,{r.left,r.bottom+D(6)},items,dpi_,&palette_,ReducedMotionActive()', UI)

    def test_windows_accessibility_object_ids_have_explicit_expected_type(self):
        self.assertIn('static_cast<DWORD>(OBJID_CLIENT)', WIN_TEST)
        self.assertIn('static_cast<DWORD>(OBJID_WINDOW)', APP)

    def test_prompts_do_not_contain_literal_linebreaks_inside_quoted_literals(self):
        self.assertIn('\\n\\nThis does not delete a bookmark or browsing history.', APP)
        self.assertIn('\\n\\nWebCom will resume downloads', APP)
        self.assertIn('\\n\\nThis does not clear cookies', APP)
        self.assertNotIn('L"?\n\nThis', APP)
        self.assertIn('AddQuotedLiteralFindings', PREFLIGHT)
        self.assertIn('unescaped newline in a quoted C++ literal', PREFLIGHT)

    def test_background_update_retry_variables_do_not_shadow_outer_name(self):
        self.assertEqual(APP.count('const auto background_retry_remaining=UpdateRetryRemainingSeconds('), 2)
        self.assertIn('const auto retry_remaining = UpdateRetryRemainingNow();', APP)

    def test_failed_page_layout_does_not_declare_unused_failed_variable(self):
        # Real MSVC /W4 /WX failure, reported 2026-12-04: C4189 at native_ui.inl:217.
        self.assertNotIn('const bool failed=tab && tab->failed && !tab->web && !IsHome(tab->url);', UI)
        self.assertIn('tab->failed?4:3;', UI)  # failed-page branch remains functional

    def test_msbuild_smokes_compile_full_app_in_both_modes_before_full_build(self):
        cmake = (ROOT / 'Windows/CMakeLists.txt').read_text(encoding='utf-8')
        build = (ROOT / 'Windows/scripts/Build.ps1').read_text(encoding='utf-8')
        prod = cmake.split('add_library(webcom_windows_compile_smoke OBJECT', 1)[1].split(')', 1)[0]
        self.assertIn('src/app.cpp', prod)
        self.assertIn('add_library(webcom_windows_ui_compile_smoke OBJECT src/app.cpp)', cmake)
        self.assertIn('UNICODE _UNICODE NOMINMAX WEBCOM_TEST_MODE', cmake)
        self.assertIn('webcom_windows_ui_compile_smoke', build)
        self.assertLess(build.index("'--target', 'webcom_windows_ui_compile_smoke'"),
                        build.index("Invoke-Checked $cmakePath @('--build', $buildDirectory, '--parallel')"))

    def test_github_landing_page_is_product_facing_not_a_build_number_changelog(self):
        self.assertIn('<h1 align="center">WebCom</h1>', README)
        self.assertNotIn('Latest-', README)
        self.assertNotIn('3.0.0', README)
        for feature in ('Tabs, your way', 'Profiles and private browsing',
                        'Workspaces', 'Reader Mode', 'Ad blocking',
                        'Linux', 'Windows'):
            self.assertIn(feature, README)
        self.assertIn('Verified public installers are **not available yet**', README)


if __name__ == '__main__':
    unittest.main()
