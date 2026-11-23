#!/usr/bin/env python3
"""Adversarial archive cases for the Linux QA package audit."""
import importlib.util
import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest

script = Path(__file__).resolve().parents[1] / 'test-package.py'
spec = importlib.util.spec_from_file_location('webcom_package_audit', script)
module = importlib.util.module_from_spec(spec)
assert spec and spec.loader
spec.loader.exec_module(module)


def fake_archive(path, overrides=None, missing=None):
    overrides=overrides or {}
    missing=missing or set()
    with tarfile.open(path, 'w:gz') as tar:
        for name in sorted(module.MANDATORY-missing):
            info=tarfile.TarInfo(name)
            if name.endswith('/manifest.json'):
                data=json.dumps({'manifest_version':3, 'name':'WebCom Ad Blocker'}).encode()
            else:
                data=b'WebCom QA sample'
            info.size=len(data)
            info.mode=0o755 if name=='WebCom/webcom' else 0o644
            if name in overrides:
                info=overrides[name](info)
            tar.addfile(info,io.BytesIO(data) if info.isfile() else None)


class ArchiveAuditTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.archive=Path(self.tmp.name)/'webcom-qa.tar.gz'

    def test_valid_qa_archive(self):
        fake_archive(self.archive)
        result=module.audit_archive(self.archive)
        self.assertEqual(result['structural_audit'],'passed')
        self.assertEqual(result['distribution_status'],'unsigned-qa-only')

    def test_missing_payload_rejected(self):
        fake_archive(self.archive,missing={'WebCom/webcom.png'})
        with self.assertRaisesRegex(ValueError,'Missing package contents'):
            module.audit_archive(self.archive)

    def test_nonexecutable_binary_rejected(self):
        fake_archive(self.archive,overrides={'WebCom/webcom':lambda info: self.nonexec(info)})
        with self.assertRaisesRegex(ValueError,'executable bit'):
            module.audit_archive(self.archive)

    @staticmethod
    def nonexec(info):
        info.mode=0o644
        return info

    def test_symlink_rejected(self):
        fake_archive(self.archive,overrides={'WebCom/webcom.png':lambda info: self.symlink(info)})
        with self.assertRaisesRegex(ValueError,'Symlink'):
            module.audit_archive(self.archive)

    @staticmethod
    def symlink(info):
        info.type=tarfile.SYMTYPE
        info.linkname='/etc/passwd'
        info.size=0
        return info

    def test_path_traversal_rejected(self):
        fake_archive(self.archive)
        with tarfile.open(self.archive,'w:gz') as tar:
            info=tarfile.TarInfo('WebCom/../../outside')
            data=b'unsafe';info.size=len(data)
            tar.addfile(info,io.BytesIO(data))
        with self.assertRaisesRegex(ValueError,'Unsafe archive member path'):
            module.audit_archive(self.archive)

    def test_missing_archive_rejected(self):
        with self.assertRaisesRegex(ValueError,'missing/empty'):
            module.audit_archive(self.archive)


if __name__=='__main__':
    unittest.main()
