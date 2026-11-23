#!/usr/bin/env python3
"""Qt-independent fail-closed checks for the native Linux acceptance runner."""
from __future__ import annotations
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

runner = Path(__file__).resolve().parents[1] / 'test-native-acceptance.py'
spec = importlib.util.spec_from_file_location('webcom_native_acceptance', runner)
smoke = importlib.util.module_from_spec(spec)
assert spec and spec.loader
spec.loader.exec_module(smoke)


def valid_evidence():
    return {'schema': 'webcom-linux-native-smoke-v1', 'product': 'WebCom v3',
            'version': '3.0.0', 'engine': 'Qt WebEngine', 'private_profile': True,
            'dom_javascript': True, 'status': 'passed', 'platform': 'xcb',
            'pid': 12345}


class NativeAcceptanceTests(unittest.TestCase):
    def test_valid_proof(self):
        msg = 'WEBCOM_ACCEPTANCE_JSON=' + json.dumps(valid_evidence())
        self.assertEqual(smoke.parse_evidence(msg, 'xcb')['pid'], 12345)

    def test_missing_proof_rejected(self):
        with self.assertRaisesRegex(ValueError, 'exactly one'):
            smoke.parse_evidence('WebCom opened successfully!', 'xcb')

    def test_multiple_proofs_rejected(self):
        msg = 'WEBCOM_ACCEPTANCE_JSON=' + json.dumps(valid_evidence())
        with self.assertRaisesRegex(ValueError, 'exactly one'):
            smoke.parse_evidence(msg+'\n'+msg, 'xcb')

    def test_junk_proof_rejected(self):
        with self.assertRaisesRegex(ValueError, 'Invalid'):
            smoke.parse_evidence('WEBCOM_ACCEPTANCE_JSON={broken', 'xcb')

    def test_metadata_cannot_replace_dom_proof(self):
        bad = valid_evidence(); bad['dom_javascript'] = False
        with self.assertRaisesRegex(ValueError, 'dom_javascript'):
            smoke.parse_evidence('WEBCOM_ACCEPTANCE_JSON='+json.dumps(bad), 'xcb')

    def test_private_is_mandatory(self):
        bad = valid_evidence(); bad['private_profile'] = False
        with self.assertRaisesRegex(ValueError, 'private_profile'):
            smoke.parse_evidence('WEBCOM_ACCEPTANCE_JSON='+json.dumps(bad), 'xcb')

    def test_platform_must_match(self):
        with self.assertRaisesRegex(ValueError, 'platform'):
            smoke.parse_evidence('WEBCOM_ACCEPTANCE_JSON='+json.dumps(valid_evidence()), 'wayland')

    def test_version_must_match(self):
        bad = valid_evidence(); bad['version'] = 'v2'
        with self.assertRaisesRegex(ValueError, 'version'):
            smoke.parse_evidence('WEBCOM_ACCEPTANCE_JSON='+json.dumps(bad), 'xcb')

    def test_pid_must_be_positive_int(self):
        for bad_pid in (0, -1, None, True, '123'):
            bad = valid_evidence(); bad['pid'] = bad_pid
            with self.subTest(bad_pid=bad_pid), self.assertRaisesRegex(ValueError, 'process ID'):
                smoke.parse_evidence('WEBCOM_ACCEPTANCE_JSON='+json.dumps(bad), 'xcb')

    def test_missing_binary_is_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaisesRegex(ValueError, 'not found'):
                smoke.run_smoke(Path(d)/'missing-webcom', 'xcb', 1, None)


if __name__ == '__main__':
    unittest.main()
