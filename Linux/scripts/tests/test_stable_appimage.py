#!/usr/bin/env python3
"""Contract tests for fail-closed Linux Stable input verification."""
from __future__ import annotations
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / 'verify-stable-appimage.py'
spec = importlib.util.spec_from_file_location('webcom_verify_stable_appimage', SCRIPT)
module = importlib.util.module_from_spec(spec)
assert spec and spec.loader
spec.loader.exec_module(module)


class TestStableAppImage(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='webcom-stable-appimage-')
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.package = root / 'WebCom-v3-Linux-x86_64.AppImage'
        self.package.write_bytes(b'AppImage fixture not for production')
        self.hash = hashlib.sha256(self.package.read_bytes()).hexdigest()
        self.audit = root / 'appimage-audit.json'
        self.url = 'https://downloads.example.org/WebCom-v3-Linux-x86_64.AppImage'
        self.pin = 'ab' * 32
        self.report = {
            'schema': 'webcom-linux-appimage-audit-v1', 'product': 'WebCom v3',
            'version': '3.0.0', 'payload_check': 'passed',
            'payload_extracted_from_appimage': True, 'production_update_configured': True,
            'qt_webengine_runtime': 'present', 'x11_plugin': True,
            'wayland_plugin': True, 'public_release_approved': False,
            'binary_sha256': 'c1'*32, 'publisher_key_sha256': hashlib.sha256(bytes.fromhex(self.pin)).hexdigest(),
            'appimage_sha256': self.hash, 'appimage_bytes': self.package.stat().st_size,
        }
        self.x11 = root / 'native-x11.json'
        self.wayland = root / 'native-wayland.json'
        self.native = {
            'schema': 'webcom-linux-appimage-runtime-v1', 'product': 'WebCom v3',
            'version': '3.0.0', 'display_server': 'xcb', 'smoke_mode': 'normal',
            'appimage_sha256': self.hash, 'appimage_bytes': self.package.stat().st_size,
            'package_binary_sha256': self.report['binary_sha256'],
            'publisher_key_sha256': self.report['publisher_key_sha256'],
            'status': 'passed', 'public_release_approved': False,
            'distribution_status': 'unapproved-candidate',
            'native_smoke': {
                'schema': 'webcom-linux-native-smoke-v1', 'product': 'WebCom v3',
                'version': '3.0.0', 'engine': 'Qt WebEngine', 'platform': 'xcb',
                'status': 'passed', 'private_profile': False, 'profile_mode': 'normal',
                'tab_count': 1, 'dom_javascript': True, 'pid': 12345,
                'normal_profile_storage_present': True,
                'memory_budget_checked': True, 'memory_budget_passed': True,
                'memory_budget_mib': 300.0, 'steady_state_checked': True, 'rss_sample_count': 30,
                'webengine_renderer_sample_count': 30, 'webengine_renderer_continuity_passed': True,
                'memory_observation_seconds': 4.5,
                'sampled_peak_process_tree_rss_mib': 181.0,
            }
        }
        self.save_native()
        self.save()

    def save_native(self):
        self.x11.write_text(json.dumps(self.native))
        wayland = json.loads(json.dumps(self.native))
        wayland['display_server'] = 'wayland'
        wayland['native_smoke']['platform'] = 'wayland'
        self.wayland.write_text(json.dumps(wayland))

    def save(self):
        self.audit.write_text(json.dumps(self.report), encoding='utf-8')

    def check(self, url=None):
        return module.verify(self.package, self.audit, url or self.url, self.x11, self.wayland, self.pin)

    def test_reviewed_candidate_allowed_as_signing_input(self):
        self.assertEqual(self.check()['appimage_sha256'], self.hash)

    def test_audit_must_be_from_extracted_appimage(self):
        self.report.pop('payload_extracted_from_appimage'); self.save()
        with self.assertRaisesRegex(ValueError, 'complete production'):
            self.check()

    def test_compiled_key_must_match_current_offline_signer(self):
        self.pin = 'cc' * 32
        with self.assertRaisesRegex(ValueError, 'does not match Stable signing key'):
            self.check()

    def test_malformed_operator_pin_rejected(self):
        self.pin = 'not a hex public key'
        with self.assertRaisesRegex(ValueError, '32-byte publisher'):
            self.check()

    def test_pinned_update_key_required(self):
        self.report['publisher_key_sha256'] = None; self.save()
        with self.assertRaisesRegex(ValueError, 'pinned update key'):
            self.check()

    def test_qa_filename_rejected(self):
        self.package = self.package.with_name('WebCom-v3-Linux-x86_64-QA.AppImage')
        self.package.write_bytes(b'AppImage fixture not for production')
        with self.assertRaisesRegex(ValueError, 'non-QA'):
            self.check()

    def test_qa_url_rejected(self):
        with self.assertRaisesRegex(ValueError, 'non-QA'):
            self.check('https://downloads.example.org/WebCom-v3-Linux-x86_64-QA.AppImage')

    def test_modified_candidate_rejected(self):
        self.package.write_bytes(self.package.read_bytes() + b'tampered')
        with self.assertRaisesRegex(ValueError, 'modified'):
            self.check()

    def test_missing_wayland_bundle_rejected(self):
        self.report['wayland_plugin'] = False; self.save()
        with self.assertRaisesRegex(ValueError, 'complete production'):
            self.check()

    def test_missing_audit_rejected(self):
        self.audit.unlink()
        with self.assertRaisesRegex(ValueError, 'missing'):
            self.check()

    def test_http_url_rejected(self):
        with self.assertRaisesRegex(ValueError, 'HTTPS'):
            self.check(self.url.replace('https://','http://'))

    def test_missing_x11_runtime_rejected(self):
        self.x11.unlink()
        with self.assertRaisesRegex(ValueError, 'xcb'):
            self.check()

    def test_missing_wayland_runtime_rejected(self):
        self.wayland.unlink()
        with self.assertRaisesRegex(ValueError, 'wayland'):
            self.check()

    def test_wrong_x11_appimage_identity_rejected(self):
        self.native['appimage_sha256'] = '0' * 64
        self.save_native()
        with self.assertRaisesRegex(ValueError, 'appimage_sha256'):
            self.check()

    def test_wrong_wayland_display_proof_rejected(self):
        data = json.loads(self.wayland.read_text())
        data['native_smoke']['platform'] = 'xcb'
        self.wayland.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, 'platform'):
            self.check()

    def test_failed_javascript_rejected(self):
        self.native['native_smoke']['dom_javascript'] = False
        self.save_native()
        with self.assertRaisesRegex(ValueError, 'dom_javascript'):
            self.check()

    def test_short_runtime_memory_evidence_rejected(self):
        self.native['native_smoke']['memory_observation_seconds'] = 0.1
        self.save_native()
        with self.assertRaisesRegex(ValueError, 'sustained'):
            self.check()

    def test_under_sampled_runtime_evidence_rejected(self):
        self.native['native_smoke']['rss_sample_count'] = 1
        self.save_native()
        with self.assertRaisesRegex(ValueError, 'sustained'):
            self.check()

    def test_renderer_disappearance_evidence_rejected(self):
        self.native['native_smoke']['webengine_renderer_continuity_passed'] = False
        self.save_native()
        with self.assertRaisesRegex(ValueError, 'renderer'):
            self.check()

    def test_stale_renderer_sample_count_rejected(self):
        self.native['native_smoke']['webengine_renderer_sample_count'] = 1
        self.save_native()
        with self.assertRaisesRegex(ValueError, 'renderer'):
            self.check()

    def test_over_budget_rss_rejected(self):
        self.native['native_smoke']['sampled_peak_process_tree_rss_mib'] = 301
        self.save_native()
        with self.assertRaisesRegex(ValueError, 'memory'):
            self.check()

    def test_private_profile_disallowed_for_stable_signing(self):
        self.native['native_smoke']['profile_mode'] = 'private'
        self.save_native()
        with self.assertRaisesRegex(ValueError, 'profile_mode'):
            self.check()

    def test_unsigned_evidence_cannot_mark_release_approved(self):
        self.native['public_release_approved'] = True
        self.save_native()
        with self.assertRaisesRegex(ValueError, 'public_release_approved'):
            self.check()

    def test_wrong_native_publisher_key_rejected(self):
        self.native['publisher_key_sha256'] = 'f' * 64
        self.save_native()
        with self.assertRaisesRegex(ValueError, 'publisher_key_sha256'):
            self.check()

    def test_credentials_url_rejected(self):
        with self.assertRaisesRegex(ValueError, 'HTTPS'):
            self.check('https://user:token@downloads.example.org/WebCom-v3-Linux-x86_64.AppImage')


if __name__ == '__main__':
    unittest.main(verbosity=2)
