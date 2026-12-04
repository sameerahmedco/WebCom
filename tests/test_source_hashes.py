#!/usr/bin/env python3
import importlib.util
from pathlib import Path
import tempfile
import unittest

module_path = Path(__file__).resolve().parents[1] / 'verify-source-hashes.py'
spec = importlib.util.spec_from_file_location('webcom_source_index', module_path)
module = importlib.util.module_from_spec(spec)
assert spec and spec.loader
spec.loader.exec_module(module)

class SourceHashTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root/'Windows').mkdir()
        (self.root/'Linux').mkdir()
        (self.root/'Windows'/'a.cpp').write_text('hello')
        (self.root/'Linux'/'b.cpp').write_text('world')
        (self.root/module.INDEX).write_text(module.index_text(self.root))

    def test_valid(self):
        self.assertEqual(module.verify(self.root),2)

    def test_tamper_rejected(self):
        (self.root/'Windows'/'a.cpp').write_text('changed')
        with self.assertRaisesRegex(ValueError,'modified'):
            module.verify(self.root)

    def test_unindexed_file_rejected(self):
        (self.root/'Linux'/'extra.cpp').write_text('forgotten')
        with self.assertRaisesRegex(ValueError,'unindexed'):
            module.verify(self.root)

    def test_deleted_file_rejected(self):
        (self.root/'Linux'/'b.cpp').unlink()
        with self.assertRaisesRegex(ValueError,'missing'):
            module.verify(self.root)

    def test_index_duplicate_rejected(self):
        path=self.root/module.INDEX
        data=path.read_text()
        path.write_text(data+data.splitlines()[0]+'\n')
        with self.assertRaisesRegex(ValueError,'Duplicate'):
            module.verify(self.root)

    def test_path_traversal_rejected(self):
        path=self.root/module.INDEX
        data=path.read_text()
        path.write_text(data+('0'*64)+'  ./../outside\n')
        with self.assertRaisesRegex(ValueError,'Unsafe'):
            module.verify(self.root)

    def test_symlink_rejected(self):
        (self.root/'Linux'/'jump').symlink_to(self.root/'Windows'/'a.cpp')
        with self.assertRaisesRegex(ValueError,'Symlink'):
            module.verify(self.root)

    def test_build_output_ignored(self):
        (self.root/'Linux'/'build').mkdir()
        (self.root/'Linux'/'build'/'binary').write_text('build output')
        self.assertEqual(module.verify(self.root),2)

if __name__=='__main__':
    unittest.main()
