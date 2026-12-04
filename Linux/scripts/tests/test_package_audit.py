#!/usr/bin/env python3
"""Adversarial tests for WebCom Linux unsigned QA package integrity."""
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


def elf64_sample() -> bytes:
    header = bytearray(64)
    header[0:4] = b'\x7fELF'
    header[4] = 2  # 64 bit
    header[5] = 1  # little endian
    header[18:20] = (62).to_bytes(2, 'little')  # AMD x86_64
    return bytes(header)


def base_payload(name: str) -> bytes:
    if name == 'WebCom/webcom':
        return elf64_sample()
    if name == 'WebCom/webcom.png':
        return b'\x89PNG\r\n\x1a\n' + b'mock-data'
    if name == 'WebCom/webcom.desktop':
        return (b'[Desktop Entry]\nExec=webcom %U\nIcon=webcom\n'
                b'[Desktop Action NewPrivateWindow]\nExec=webcom --private\n')
    if name.endswith('/manifest.json'):
        return json.dumps({'manifest_version': 3, 'name': 'WebCom Ad Blocker',
                           'declarative_net_request': {'rule_resources': [
                               {'path': 'network-rules.json'}]},
                           'content_scripts': [{'js': ['site-config.js', 'youtube-player.js'],
                                                'css': ['youtube.css', 'web-ads.css']}]}).encode()
    return b'WebCom QA test fixture'


def fake_archive(path, overrides=None, missing=None, extra=None, payload_overrides=None):
    overrides = overrides or {}
    missing = missing or set()
    extra = extra or {}
    payload_overrides = payload_overrides or {}
    with tarfile.open(path, 'w:gz') as tar:
        payloads = {name: payload_overrides.get(name, base_payload(name))
                    for name in module.MANDATORY - missing}
        payloads.update(extra)
        for name in sorted(payloads):
            payload = payloads[name]
            info = tarfile.TarInfo(name)
            info.size = len(payload)
            info.mode = 0o755 if name == 'WebCom/webcom' else 0o644
            if name in overrides:
                info = overrides[name](info)
            tar.addfile(info, io.BytesIO(payload) if info.isfile() else None)


def update_mode(mode):
    def apply(info):
        info.mode = mode
        return info
    return apply


class ArchiveAuditTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.archive = Path(self.tmp.name) / 'webcom-qa.tar.gz'

    def test_valid_qa_archive_with_content_hashes(self):
        fake_archive(self.archive)
        result = module.audit_archive(self.archive)
        self.assertEqual(result['structural_audit'], 'passed')
        self.assertEqual(result['distribution_status'], 'unsigned-qa-only')
        self.assertEqual(len(result['files_sha256']), len(module.MANDATORY))

    def test_missing_payload_rejected(self):
        fake_archive(self.archive, missing={'WebCom/webcom.png'})
        with self.assertRaisesRegex(ValueError, 'Missing package contents'):
            module.audit_archive(self.archive)

    def test_nonexecutable_binary_rejected(self):
        fake_archive(self.archive, overrides={'WebCom/webcom': update_mode(0o644)})
        with self.assertRaisesRegex(ValueError, 'executable bit'):
            module.audit_archive(self.archive)

    def test_world_writable_file_rejected(self):
        fake_archive(self.archive, overrides={'WebCom/webcom.desktop': update_mode(0o666)})
        with self.assertRaisesRegex(ValueError, 'Dangerous'):
            module.audit_archive(self.archive)

    def test_setuid_binary_rejected(self):
        fake_archive(self.archive, overrides={'WebCom/webcom': update_mode(0o4755)})
        with self.assertRaisesRegex(ValueError, 'Dangerous'):
            module.audit_archive(self.archive)

    def test_symlink_rejected(self):
        def symlink(info):
            info.type = tarfile.SYMTYPE
            info.linkname = '/etc/passwd'
            info.size = 0
            return info
        fake_archive(self.archive, overrides={'WebCom/webcom.png': symlink})
        with self.assertRaisesRegex(ValueError, 'Symlink'):
            module.audit_archive(self.archive)

    def test_path_traversal_rejected(self):
        fake_archive(self.archive, extra={'WebCom/../../outside': b'unsafe'})
        with self.assertRaisesRegex(ValueError, 'Unsafe archive member path'):
            module.audit_archive(self.archive)

    def test_stale_file_rejected(self):
        fake_archive(self.archive, extra={'WebCom/build-debug.txt': b'leftover'})
        with self.assertRaisesRegex(ValueError, 'Unexpected package payload'):
            module.audit_archive(self.archive)

    def test_non_linux_binary_rejected(self):
        fake_archive(self.archive, payload_overrides={'WebCom/webcom': b'MZ-Windows-PE'})
        with self.assertRaisesRegex(ValueError, 'ELF64'):
            module.audit_archive(self.archive)

    def test_wrong_arch_rejected(self):
        elf = bytearray(elf64_sample())
        elf[18:20] = (183).to_bytes(2, 'little')  # AArch64, not x86_64
        fake_archive(self.archive, payload_overrides={'WebCom/webcom': bytes(elf)})
        with self.assertRaisesRegex(ValueError, 'x86_64'):
            module.audit_archive(self.archive)

    def test_script_in_desktop_launcher_rejected(self):
        fake_archive(self.archive, payload_overrides={'WebCom/webcom.desktop':
                    b'[Desktop Entry]\nExec=sh -c danger\nIcon=webcom\n'})
        with self.assertRaisesRegex(ValueError, 'launcher'):
            module.audit_archive(self.archive)

    def test_manifest_unapproved_resource_rejected(self):
        bad = json.dumps({'manifest_version': 3, 'name': 'WebCom Ad Blocker',
                          'content_scripts': [{'js': ['inject-remote.js']}]}).encode()
        fake_archive(self.archive, payload_overrides={f'{module.EXT}/manifest.json': bad})
        with self.assertRaisesRegex(ValueError, 'Unexpected extension resource'):
            module.audit_archive(self.archive)

    def test_bad_icon_rejected(self):
        fake_archive(self.archive, payload_overrides={'WebCom/webcom.png': b'not a PNG'})
        with self.assertRaisesRegex(ValueError, 'not a PNG'):
            module.audit_archive(self.archive)

    def test_nonreproducible_owner_rejected(self):
        def own(info):
            info.uid = 1000
            return info
        fake_archive(self.archive, overrides={'WebCom/webcom.desktop': own})
        with self.assertRaisesRegex(ValueError, 'Non-reproducible'):
            module.audit_archive(self.archive)

    def test_duplicate_rejected(self):
        # The tar format permits duplicate names; our audit must not.
        fake_archive(self.archive)
        with tarfile.open(self.archive, 'r:gz') as source:
            files = [(member, source.extractfile(member).read()) for member in source.getmembers()]
        with tarfile.open(self.archive, 'w:gz') as target:
            for member, content in files:
                target.addfile(member, io.BytesIO(content))
            duplicate = tarfile.TarInfo('WebCom/webcom.png')
            content = base_payload('WebCom/webcom.png')
            duplicate.size = len(content)
            duplicate.mode = 0o644
            target.addfile(duplicate, io.BytesIO(content))
        with self.assertRaisesRegex(ValueError, 'Duplicate'):
            module.audit_archive(self.archive)

    def test_missing_archive_rejected(self):
        with self.assertRaisesRegex(ValueError, 'missing/empty'):
            module.audit_archive(self.archive)


if __name__ == '__main__':
    unittest.main()
