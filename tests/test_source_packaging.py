"""Source-only reproducible ZIP regression checks (no real browser needed)."""
from __future__ import annotations
import hashlib
import importlib.util
from pathlib import Path
import stat
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]

def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

packer = load('webcom_source_packager', ROOT / 'scripts' / 'package-source.py')
index = load('webcom_source_hash_fixture', ROOT / 'verify-source-hashes.py')

class SourcePackageTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.source = self.root / 'source'
        (self.source / 'Linux').mkdir(parents=True)
        (self.source / 'Windows').mkdir(parents=True)
        (self.source / 'Linux' / 'build.sh').write_text('#!/bin/sh\nexit 0\n')
        (self.source / 'Linux' / 'build.sh').chmod(0o755)
        (self.source / 'Windows' / 'app.cpp').write_text('int main() { return 0; }\n')
        (self.source / index.INDEX).write_text(index.index_text(self.source))

    def test_two_archives_are_byte_identical_with_normalized_time(self):
        a = self.root / 'a.zip'
        b = self.root / 'b.zip'
        da, na = packer.build_package(self.source, a)
        db, nb = packer.build_package(self.source, b)
        self.assertEqual((da, na), (db, nb))
        self.assertEqual(a.read_bytes(), b.read_bytes())
        self.assertEqual(da, hashlib.sha256(a.read_bytes()).hexdigest())
        self.assertTrue((self.root / 'a.zip.sha256').is_file())
        with zipfile.ZipFile(a) as archive:
            self.assertEqual(archive.namelist(), [
                'WebCom-v3/Linux/build.sh', 'WebCom-v3/SOURCE-HASHES.sha256',
                'WebCom-v3/Windows/app.cpp'])
            self.assertEqual(archive.getinfo('WebCom-v3/Linux/build.sh').date_time,
                             packer.CANONICAL_TIME)
            self.assertEqual((archive.getinfo('WebCom-v3/Linux/build.sh').external_attr >> 16) & 0o777, 0o755)

    def test_unindexed_file_cannot_be_published(self):
        (self.source / 'extra.txt').write_text('new but not hashed')
        with self.assertRaisesRegex(ValueError, 'unindexed'):
            packer.build_package(self.source, self.root / 'bad.zip')
        self.assertFalse((self.root / 'bad.zip').exists())

    def test_symlink_cannot_be_published(self):
        (self.source / 'Linux' / 'evil').symlink_to(self.source / 'Windows' / 'app.cpp')
        with self.assertRaisesRegex(ValueError, 'Symlink'):
            packer.build_package(self.source, self.root / 'bad.zip')

    def test_no_overwrite_and_no_inside_root_output(self):
        with self.assertRaisesRegex(ValueError, 'outside'):
            packer.build_package(self.source, self.source / 'bad.zip')
        existing = self.root / 'existing.zip'
        existing.write_bytes(b'keep')
        with self.assertRaisesRegex(ValueError, 'overwrite'):
            packer.build_package(self.source, existing)
        self.assertEqual(existing.read_bytes(), b'keep')

    def test_unsafe_executable_permissions_rejected(self):
        (self.source / 'Linux' / 'build.sh').chmod(0o777)
        (self.source / index.INDEX).write_text(index.index_text(self.source))
        with self.assertRaisesRegex(ValueError, 'Unsafe source file mode'):
            packer.build_package(self.source, self.root / 'bad.zip')

if __name__ == '__main__':
    unittest.main()
