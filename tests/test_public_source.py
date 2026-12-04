import importlib.util
from pathlib import Path
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts' / 'check-public-source.py'
spec = importlib.util.spec_from_file_location('webcom_public_source_check', SCRIPT)
module = importlib.util.module_from_spec(spec)
assert spec and spec.loader
spec.loader.exec_module(module)

class PublicSourceHygieneTests(unittest.TestCase):
    def test_clean_tree(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / 'README.md').write_text('WebCom v3')
            self.assertEqual(module.inspect(root), [])

    def test_key_filename_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / 'private.pem').write_text('not a real key')
            self.assertEqual(len(module.inspect(root)), 1)

    def test_private_material_rejected_even_in_markdown(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / 'docs.md').write_text('-----BEGIN ' + 'PRIVATE KEY-----')
            self.assertEqual(len(module.inspect(root)), 1)

    def test_ignored_build_outputs_not_shipped(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / 'build').mkdir()
            (root / 'build' / 'bad.pem').write_text('private')
            self.assertEqual(module.inspect(root), [])

if __name__ == '__main__':
    unittest.main()
