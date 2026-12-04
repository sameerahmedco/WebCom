#!/usr/bin/env python3
"""Fail-closed AppDir and AppImage source-supply-chain fixture tests."""
from __future__ import annotations

import importlib.util
import os
import subprocess
from unittest import mock
from pathlib import Path
import shutil
import stat
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / 'audit-appimage.py'
spec = importlib.util.spec_from_file_location('webcom_appimage_audit', SCRIPT)
module = importlib.util.module_from_spec(spec)
assert spec and spec.loader
spec.loader.exec_module(module)
SOURCE = Path(__file__).resolve().parents[2]
KEY = 'a1' * 32


def fake_elf(key: str = KEY) -> bytes:
    head = bytearray(64)
    head[:4] = b'\x7fELF'
    head[4] = 2
    head[5] = 1
    head[18:20] = (62).to_bytes(2, 'little')
    return bytes(head) + key.encode('ascii') + b'\nWebCom3\n'


class TestAppImageAudit(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='webcom-appimage-fixture-')
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.appdir = self.root / 'AppDir'
        self.binary = self.root / 'build/webcom'
        self.cache = self.root / 'build/CMakeCache.txt'
        self.binary.parent.mkdir(parents=True)
        self.binary.write_bytes(fake_elf())
        self.binary.chmod(0o755)
        self.cache.write_text('CMAKE_BUILD_TYPE:STRING=Release\nWEBCOM_BUILD_APP:BOOL=ON\n'
                              f'WEBCOM_LINUX_UPDATE_PUBKEY_HEX:STRING={KEY}\n'
                              'WEBCOM_LINUX_STABLE_MANIFEST_URL:UNINITIALIZED=https://updates.example.org/stable-linux.v1.txt\n')
        assets = {
            'usr/bin/webcom': self.binary,
            'usr/share/applications/webcom.desktop': SOURCE / 'resources/webcom.desktop',
            'usr/share/icons/hicolor/256x256/apps/webcom.png': SOURCE / 'resources/webcom-icon.png',
        }
        for name in module.MANDATORY_EXTENSION:
            assets['usr/share/webcom/extensions/webcom-ad-blocker/' + name] = SOURCE / 'extensions/webcom-ad-blocker' / name
        for rel, src in assets.items():
            dst = self.appdir / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
        self.exe('usr/bin/webcom')
        self.write('AppRun', b'#!/bin/sh\nexec /usr/bin/env webcom "$@"\n', executable=True)
        self.write('usr/lib/qt6/libexec/QtWebEngineProcess', fake_elf(), executable=True)
        self.write('usr/lib/libQt6WebEngineCore.so.6', b'qt library')
        self.write('usr/lib/libQt6WebEngineWidgets.so.6', b'qt library')
        self.write('usr/lib/libQt6Network.so.6', b'qt library')
        self.write('usr/lib/libcrypto.so.3', b'crypto library')
        self.write('usr/lib/libssl.so.3', b'ssl library')
        self.write('usr/plugins/platforms/libqxcb.so', b'qt plugin')
        self.write('usr/plugins/platforms/libqwayland-egl.so', b'qt plugin')
        self.write('usr/resources/qtwebengine_resources.pak', b'webengine resources')
        self.write('usr/translations/qtwebengine_locales/en-US.pak', b'webengine en-US')

    def write(self, rel: str, payload: bytes, executable: bool = False):
        target = self.appdir / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payload)
        target.chmod(0o755 if executable else 0o644)
        return target

    def exe(self, rel: str):
        (self.appdir / rel).chmod(0o755)

    def audit(self, prod: bool = False):
        return module.audit_appdir(self.appdir, self.binary, SOURCE,
                                   self.cache if prod else None, prod)

    def test_valid_qa_appdir(self):
        report = self.audit()
        self.assertEqual(report['payload_check'], 'passed')
        self.assertFalse(report['production_update_configured'])
        self.assertFalse(report['public_release_approved'])

    def test_valid_pinned_release_candidate(self):
        report = self.audit(prod=True)
        self.assertTrue(report['production_update_configured'])
        self.assertRegex(report['publisher_key_sha256'], r'^[a-f0-9]{64}$')

    def test_browser_hash_mismatch_rejected(self):
        self.write('usr/bin/webcom', fake_elf('b1' * 32), executable=True)
        with self.assertRaisesRegex(ValueError, 'does not match native'):
            self.audit()

    def test_missing_qt_webengine_process_rejected(self):
        (self.appdir / 'usr/lib/qt6/libexec/QtWebEngineProcess').unlink()
        with self.assertRaisesRegex(ValueError, 'QtWebEngineProcess'):
            self.audit()

    def test_missing_crypto_library_rejected(self):
        (self.appdir / 'usr/lib/libcrypto.so.3').unlink()
        with self.assertRaisesRegex(ValueError, 'libcrypto'):
            self.audit()

    def test_unreviewed_private_key_rejected(self):
        self.write('usr/share/webcom/private-key.pem', b'private-signing-key-fixture')
        with self.assertRaisesRegex(ValueError, 'private credential'):
            self.audit()

    def test_wrong_arch_webengine_process_rejected(self):
        self.write('usr/lib/qt6/libexec/QtWebEngineProcess', b'not ELF', executable=True)
        with self.assertRaisesRegex(ValueError, 'QtWebEngineProcess'):
            self.audit()

    def test_missing_webengine_resources_rejected(self):
        (self.appdir / 'usr/resources/qtwebengine_resources.pak').unlink()
        with self.assertRaisesRegex(ValueError, 'qtwebengine_resources.pak'):
            self.audit()

    def test_missing_x11_plugin_rejected(self):
        (self.appdir / 'usr/plugins/platforms/libqxcb.so').unlink()
        with self.assertRaisesRegex(ValueError, 'xcb'):
            self.audit()

    def test_missing_wayland_plugin_rejected(self):
        (self.appdir / 'usr/plugins/platforms/libqwayland-egl.so').unlink()
        with self.assertRaisesRegex(ValueError, 'Wayland'):
            self.audit()

    def test_replaced_edited_adblocker_rejected(self):
        self.write('usr/share/webcom/extensions/webcom-ad-blocker/network-rules.json', b'{}')
        with self.assertRaisesRegex(ValueError, 'differs from reviewed source'):
            self.audit()

    def test_extra_extension_payload_rejected(self):
        self.write('usr/share/webcom/extensions/webcom-ad-blocker/extra.js', b'console.log(1)')
        with self.assertRaisesRegex(ValueError, 'unreviewed'):
            self.audit()

    def test_world_writable_file_rejected(self):
        icon = self.appdir / 'usr/share/icons/hicolor/256x256/apps/webcom.png'
        icon.chmod(0o666)
        with self.assertRaisesRegex(ValueError, 'permissions'):
            self.audit()

    def test_symlink_outside_bundle_rejected(self):
        icon = self.appdir / 'usr/share/icons/hicolor/256x256/apps/webcom.png'
        icon.unlink()
        icon.symlink_to(SOURCE / 'resources/webcom-icon.png')
        with self.assertRaisesRegex(ValueError, 'escapes package'):
            self.audit()

    def test_missing_publish_key_rejected_for_candidate(self):
        self.cache.write_text('CMAKE_BUILD_TYPE:STRING=Release\nWEBCOM_BUILD_APP:BOOL=ON\n'
                              'WEBCOM_LINUX_UPDATE_PUBKEY_HEX:STRING=\n')
        with self.assertRaisesRegex(ValueError, 'publisher Ed25519 pin'):
            self.audit(prod=True)
        self.assertEqual(self.audit()['payload_check'], 'passed')

    def test_modified_cache_not_enough_without_rebuilt_binary(self):
        self.cache.write_text(self.cache.read_text().replace(KEY, 'b2' * 32))
        with self.assertRaisesRegex(ValueError, 'rebuild required'):
            self.audit(prod=True)

    def test_non_https_update_endpoint_rejected(self):
        self.cache.write_text(self.cache.read_text().replace('https://updates.example.org/', 'http://updates.example.org/'))
        with self.assertRaisesRegex(ValueError, 'pinned HTTPS'):
            self.audit(prod=True)

    def test_release_build_type_required(self):
        self.cache.write_text(self.cache.read_text().replace('Release', 'Debug'))
        with self.assertRaisesRegex(ValueError, 'Release CMake build'):
            self.audit(prod=True)

    def fake_extraction_runtime(self):
        # Tiny ELF harness for --appimage-extract; not an actual AppImage.
        if not shutil.which('cc'):
            self.skipTest('C compiler unavailable for extraction fixture')
        output = self.root / 'fixture.AppImage'
        source = r'''
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
int main(int argc, char **argv) {
    if (argc != 2 || strcmp(argv[1], "--appimage-extract")) return 2;
    const char *src = getenv("WEBCOM_AUDIT_FIXTURE_APPDIR");
    if (!src) return 3;
    execlp("cp", "cp", "-a", src, "squashfs-root", (char*)0);
    return 4;
}
'''
        result = subprocess.run(['cc', '-x', 'c', '-o', str(output), '-'],
                                input=source, text=True, capture_output=True, check=False)
        if result.returncode:
            self.fail('extraction fixture compile failed: ' + result.stderr)
        output.chmod(0o755)
        return output

    def test_simulated_final_image_extraction_audit(self):
        runtime = self.fake_extraction_runtime()
        with mock.patch.dict(os.environ, {'WEBCOM_AUDIT_FIXTURE_APPDIR': str(self.appdir)}):
            result = module.audit_appimage(runtime, self.binary, SOURCE, self.cache, True)
        self.assertTrue(result['payload_extracted_from_appimage'])
        self.assertEqual(result['appimage_sha256'], module.digest(runtime))
        self.assertEqual(result['payload_check'], 'passed')

    def test_simulated_final_image_extraction_rejects_mismatched_blocker(self):
        runtime = self.fake_extraction_runtime()
        self.write('usr/share/webcom/extensions/webcom-ad-blocker/site-config.js', b'// replaced')
        with mock.patch.dict(os.environ, {'WEBCOM_AUDIT_FIXTURE_APPDIR': str(self.appdir)}):
            with self.assertRaisesRegex(ValueError, 'differs from reviewed source'):
                module.audit_appimage(runtime, self.binary, SOURCE, None, False)

    def test_unsafe_appimage_file_rejected(self):
        fake = self.root / 'fake.AppImage'
        fake.write_bytes(b'not a native ELF AppImage')
        fake.chmod(0o755)
        with self.assertRaisesRegex(ValueError, 'ELF64'):
            module.audit_appimage(fake, self.binary, SOURCE, None, False)


if __name__ == '__main__':
    unittest.main(verbosity=2)
