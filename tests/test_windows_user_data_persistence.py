"""Fail-closed source contracts for native Windows profile state and update staging.

These are *static* contracts. Actual Win32/WebView2 behavior requires native CI.
"""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
APP = (ROOT / 'Windows/src/app.cpp').read_text(encoding='utf-8')
TRANSPORT = (ROOT / 'Windows/src/update_transport_win32.cpp').read_text(encoding='utf-8')


def body(text: str, beginning: str, ending: str) -> str:
    return text.split(beginning, 1)[1].split(ending, 1)[0]


class WindowsDataSafetyContracts(unittest.TestCase):
    def test_history_and_downloads_use_atomic_writer(self):
        for label, end, path in (
            ('SaveHistory() const {', 'RecordHistory(', 'HistoryPathFor(root_, profile_name_)'),
            ('SaveDownloads() const {', 'RefreshDownload(', 'DownloadsPathFor(root_, profile_name_)'),
        ):
            with self.subTest(label=label):
                data = body(APP, label, end)
                self.assertIn('AtomicWritePrivateTextFile(', data)
                self.assertIn(path, data)
                self.assertNotIn('std::filesystem::remove(', data)
                self.assertNotIn('std::filesystem::rename(', data)
                self.assertNotIn('std::ofstream out(temp', data)

    def test_per_site_adblock_rules_remain_atomic(self):
        data = body(APP, 'bool BrowserApp::Impl::PrepareAdBlockerProfileAssets(',
                    'void BrowserApp::Impl::ReloadBundledAdBlocker(')
        self.assertIn('AtomicWritePrivateTextFile(', data)
        self.assertIn('destination / L"network-rules.json"', data)
        self.assertIn('destination / L"site-config.js"', data)
        self.assertNotIn('std::filesystem::remove(path', data)
        self.assertNotIn('std::ofstream out(temporary', data)

    def test_update_download_must_be_private_and_exclusive(self):
        data = body(TRANSPORT, 'bool DownloadHttpsToFile(', '} // namespace')
        self.assertIn('CreateFileW(', data)
        self.assertIn('CREATE_NEW', data)
        self.assertIn('FlushFileBuffers(', data)
        self.assertNotIn('std::ios::trunc', data)
        self.assertNotIn('CREATE_ALWAYS', data)

    def test_verified_installer_is_replaced_only_after_verification(self):
        data = body(TRANSPORT, 'bool DownloadAndVerifyUpdatePackage(', '} // namespace webcom')
        self.assertIn('VerifyStagedUpdatePackage(partial', data)
        self.assertIn('MoveFileExW(', data)
        self.assertIn('MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH', data)
        self.assertIn('sequence.fetch_add(', data)
        self.assertIn('GetCurrentProcessId()', data)
        self.assertIn('GetTickCount64()', data)
        self.assertNotIn('std::filesystem::remove(destination', data)
        self.assertNotIn('std::filesystem::rename(partial', data)
        self.assertLess(data.index('VerifyStagedUpdatePackage(partial'), data.index('MoveFileExW('))


if __name__ == '__main__':
    unittest.main()
