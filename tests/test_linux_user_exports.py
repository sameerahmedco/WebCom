"""Source contracts for Linux PDF and screenshot exports.

These run without Qt. The real QSaveFile replacement regression is compiled
and run by native Linux CI when the Qt 6 SDK is available.
"""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
WINDOW = (ROOT / "Linux/src/browser_window.cpp").read_text(encoding="utf-8")
HELPER = (ROOT / "Linux/src/safe_user_export.cpp").read_text(encoding="utf-8")
CMAKE = (ROOT / "Linux/CMakeLists.txt").read_text(encoding="utf-8")
TEST = (ROOT / "Linux/tests/safe_user_export_tests.cpp").read_text(encoding="utf-8")


def section(start: str, following: str) -> str:
    return WINDOW.split(f"void BrowserWindow::{start}(){{", 1)[1].split(
        f"void BrowserWindow::{following}()", 1
    )[0]


class LinuxUserExports(unittest.TestCase):
    def test_pdf_must_render_to_bytes_then_commit(self):
        content = section("savePagePdf", "applyWorkspaceVisibility")
        self.assertIn("printToPdf([safeWindow, safePage, path]", content)
        self.assertIn('pdf.startsWith("%PDF-")', content)
        self.assertIn("QPointer<BrowserWindow>", content)
        self.assertIn("QPointer<QWebEnginePage>", content)
        self.assertIn("SaveUserExportAtomically(path, pdf, &error)", content)
        self.assertNotIn("printToPdf(path)", content)
        self.assertNotIn('"PDF export requested:', content)

    def test_png_must_encode_then_commit(self):
        content = section("captureViewport", "readerMode")
        self.assertIn('view->grab().save(&buffer, "PNG")', content)
        self.assertIn("SaveUserExportAtomically(path, png, &error)", content)
        self.assertNotIn('grab().save(path', content)
        self.assertIn("QMessageBox::warning", content)

    def test_qsavefile_never_uses_direct_write_fallback(self):
        for token in ("QSaveFile staged", "staged.setDirectWriteFallback(false)",
                      "staged.cancelWriting()", "staged.commit()", "target.isSymbolicLink()",
                      "payload.size()) > maxBytes", "!parent.isDir()"):
            with self.subTest(token=token):
                self.assertIn(token, HELPER)
        self.assertNotIn("QFile::remove", HELPER)
        self.assertNotIn("setDirectWriteFallback(true)", HELPER)

    def test_native_qt_tests_are_registered(self):
        for token in ("src/safe_user_export.cpp", "tests/safe_user_export_tests.cpp",
                      "webcom_linux_user_export_tests", "add_test(NAME webcom_linux_user_export_tests"):
            self.assertIn(token, CMAKE)
        for token in ("target.isSymbolicLink()", "ReadFile(target) != old",
                      "ReadFile(target + \".tmp\")", "SaveUserExportAtomically(missing"):
            if token == "target.isSymbolicLink()":
                self.assertIn(token, HELPER)
            else:
                self.assertIn(token, TEST)


if __name__ == "__main__":
    unittest.main()
