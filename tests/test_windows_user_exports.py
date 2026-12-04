"""Source contracts for the user-selected Windows exports.

Portable file-writer tests are executable on Linux; this check also ensures the
native Win32 call sites continue using that tested writer. Native UI execution
is still required for Windows release approval.
"""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
APP = (ROOT / 'Windows/src/app.cpp').read_text(encoding='utf-8')
HELPER = (ROOT / 'Windows/src/user_export_file.h').read_text(encoding='utf-8')
CMAKE = (ROOT / 'Windows/CMakeLists.txt').read_text(encoding='utf-8')


def method(name: str, following: str) -> str:
    return APP.split(f'void BrowserApp::Impl::{name}() {{', 1)[1].split(f'void BrowserApp::Impl::{following}()', 1)[0]


class WindowsExportPreservation(unittest.TestCase):
    def test_all_reader_and_support_exports_are_atomic(self):
        for current, following in (
            ('SaveReaderText', 'ReaderExportMenuPopup'),
            ('SaveReaderHtml', 'SaveReaderMarkdown'),
            ('SaveReaderMarkdown', 'DiagnosticsSnapshotNow'),
            ('ExportRecoveryReportNow', 'CopyDiagnosticsText'),
            ('ExportDiagnosticsBundleNow', 'OpenDataFolderNow'),
        ):
            with self.subTest(current=current):
                start = f'void BrowserApp::Impl::{current}() {{'
                self.assertIn(start, APP)
                section = APP.split(start, 1)[1].split(f'BrowserApp::Impl::{following}(', 1)[0]
                self.assertIn('SaveUserExportAtomically(', section)
                self.assertNotIn('std::ios::trunc', section)
                self.assertNotIn('DeleteFileW(file)', section)
        self.assertIn('#include "user_export_file.h"', APP)

    def test_export_writer_requires_exclusive_staging_and_safe_commit(self):
        for token in ('CREATE_NEW', 'FlushFileBuffers', 'MOVEFILE_REPLACE_EXISTING',
                      'MOVEFILE_WRITE_THROUGH', 'O_EXCL', 'O_NOFOLLOW',
                      'fsync(handle)', 'rename(temp.c_str()', 'unlink(temp.c_str()'):
            self.assertIn(token, HELPER)
        self.assertNotIn('std::filesystem::remove(destination', HELPER)
        self.assertNotIn('DeleteFileW(destination', HELPER)

    def test_windows_native_ctest_includes_export_regressions(self):
        self.assertIn('webcom_user_export_file_tests', CMAKE)
        self.assertIn('tests/user_export_file_tests.cpp', CMAKE)
        self.assertIn('add_test(NAME webcom_user_export_file_tests', CMAKE)


if __name__ == '__main__':
    unittest.main()
