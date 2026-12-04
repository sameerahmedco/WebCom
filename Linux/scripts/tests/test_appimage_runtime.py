#!/usr/bin/env python3
"""Portable adversarial tests for exact-appimage X11/Wayland runtime release QA."""
from __future__ import annotations
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

SCRIPT = Path(__file__).resolve().parents[1] / 'test-appimage-runtime.py'
spec = importlib.util.spec_from_file_location('webcom_appimage_runtime_test', SCRIPT)
module = importlib.util.module_from_spec(spec)
assert spec and spec.loader
spec.loader.exec_module(module)


class RuntimeGateTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix='webcom-appimage-runtime-')
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.appimage = self.root / 'WebCom-v3-Linux-x86_64.AppImage'
        self.appimage.write_bytes(b'fake release appimage - never a distributable binary')
        self.appimage.chmod(0o755)
        self.exe = self.root / 'build' / 'webcom'
        self.exe.parent.mkdir()
        self.exe.write_bytes(b'fake qt browser')
        self.cache = self.root / 'CMakeCache.txt'
        self.cache.write_text('release fake')
        self.audit_file = self.root / 'audit.json'
        self.audit = {
            'appimage_sha256': module.digest(self.appimage),
            'appimage_bytes': self.appimage.stat().st_size,
            'binary_sha256': module.digest(self.exe),
            'publisher_key_sha256': 'cd' * 32,
            'production_update_configured': True,
            'payload_extracted_from_appimage': True,
            'public_release_approved': False,
        }
        self.save()
        self.native = {
            'schema': 'webcom-linux-native-smoke-v1', 'product': 'WebCom v3',
            'version': '3.0.0', 'engine': 'Qt WebEngine', 'platform': 'xcb',
            'private_profile': False, 'profile_mode': 'normal', 'tab_count': 1,
            'dom_javascript': True, 'status': 'passed', 'pid': 12345,
            'normal_profile_storage_present': True,
            'memory_budget_checked': True, 'memory_budget_passed': True,
            'memory_budget_mib': 300.0, 'steady_state_checked': True, 'rss_sample_count': 30,
                'webengine_renderer_sample_count': 30, 'webengine_renderer_continuity_passed': True,
                'memory_observation_seconds': 4.5,
                'sampled_peak_process_tree_rss_mib': 191.0,
        }

    def save(self):
        self.audit_file.write_text(json.dumps(self.audit))

    def run_candidate(self, platform='xcb', **kwargs):
        self.native['platform'] = platform
        audit = kwargs.pop('audit_runner', lambda *_: self.audit)
        native = kwargs.pop('smoke_runner', lambda *args, **kw: self.native)
        return module.run_candidate(self.appimage, self.exe, self.root,
                                    self.cache, self.audit_file, platform,
                                    audit_runner=audit, smoke_runner=native, **kwargs)

    def test_valid_x11_evidence(self):
        report = self.run_candidate()
        self.assertEqual(report['appimage_sha256'], module.digest(self.appimage))
        self.assertEqual(report['display_server'], 'xcb')
        self.assertFalse(report['public_release_approved'])

    def test_valid_wayland_evidence(self):
        self.assertEqual(self.run_candidate('wayland')['display_server'], 'wayland')

    def test_stale_saved_audit_rejected(self):
        self.audit_file.write_text(json.dumps({'appimage_sha256': '0'*64}))
        with self.assertRaisesRegex(ValueError, 'differs'):
            self.run_candidate()

    def test_edited_appimage_rejected(self):
        self.appimage.write_bytes(b'silently replaced binary')
        with self.assertRaisesRegex(ValueError, 'identity'):
            self.run_candidate()

    def test_qa_artifact_rejected(self):
        self.appimage.rename(self.appimage.with_name('WebCom-v3-Linux-x86_64-QA.AppImage'))
        self.appimage = self.appimage.with_name('WebCom-v3-Linux-x86_64-QA.AppImage')
        with self.assertRaisesRegex(ValueError, 'non-QA'):
            self.run_candidate()

    def test_missing_production_pin_rejected(self):
        self.audit['production_update_configured'] = False
        self.save()
        with self.assertRaisesRegex(ValueError, 'production'):
            self.run_candidate()

    def test_wrong_build_binary_rejected(self):
        self.exe.write_bytes(b'changed browser')
        with self.assertRaisesRegex(ValueError, 'identity'):
            self.run_candidate()

    def test_forged_tab_count_rejected(self):
        self.native['tab_count'] = 2
        with self.assertRaisesRegex(ValueError, 'tab_count'):
            self.run_candidate()

    def test_private_mode_rejected_for_release(self):
        self.native['profile_mode'] = 'private'
        with self.assertRaisesRegex(ValueError, 'profile_mode'):
            self.run_candidate()

    def test_missing_persistent_profile_rejected(self):
        self.native['normal_profile_storage_present'] = False
        with self.assertRaisesRegex(ValueError, 'normal smoke'):
            self.run_candidate()

    def test_memory_over_budget_rejected(self):
        self.native['sampled_peak_process_tree_rss_mib'] = 301
        with self.assertRaisesRegex(ValueError, 'memory'):
            self.run_candidate()

    def test_missing_js_rejected(self):
        self.native['dom_javascript'] = False
        with self.assertRaisesRegex(ValueError, 'dom_javascript'):
            self.run_candidate()

    def test_modified_during_execution_rejected(self):
        def tampering_runner(*args, **kwargs):
            self.appimage.write_bytes(b'changed by runtime')
            return self.native
        with self.assertRaisesRegex(ValueError, 'changed during'):
            self.run_candidate(smoke_runner=tampering_runner)

    def test_invalid_platform_rejected(self):
        with self.assertRaisesRegex(ValueError, 'display'):
            self.run_candidate('offscreen')

    def test_symlink_appimage_rejected(self):
        alias = self.root / 'alias.AppImage'
        alias.symlink_to(self.appimage)
        self.appimage = alias
        with self.assertRaisesRegex(ValueError, 'non-QA'):
            self.run_candidate()

    def test_atomic_json_output(self):
        report = self.run_candidate()
        path = self.root / 'report.json'
        module.atomic_json(path, report)
        self.assertEqual(json.loads(path.read_text())['display_server'], 'xcb')
        self.assertEqual(sorted(path.parent.glob('.webcom-native-*')), [])


if __name__ == '__main__':
    unittest.main()
