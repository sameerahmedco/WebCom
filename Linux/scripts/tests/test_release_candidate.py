#!/usr/bin/env python3
"""Qt-independent adversarial tests for the *packaged binary* QA gate."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1]


def load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


candidate = load(SCRIPTS / 'test-release-candidate.py', 'webcom_test_candidate')
fixtures = load(Path(__file__).with_name('test_package_audit.py'), 'webcom_test_package_fixtures')


class PackagedCandidateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        folder = Path(self.temp.name)
        self.archive = folder / 'qa.tar.gz'
        self.build_binary = folder / 'native-webcom'
        self.audit_file = folder / 'audit.json'
        self.build_binary.write_bytes(fixtures.elf64_sample())
        fixtures.fake_archive(self.archive)
        self.audit = candidate.package_audit.audit_archive(self.archive)
        self.audit_file.write_text(json.dumps(self.audit), encoding='utf-8')
        self.calls = []

    def smoke(self, binary: Path, platform: str, timeout: float, budget: float) -> dict:
        self.calls.append((binary, platform, timeout, budget))
        self.assertNotEqual(binary, self.build_binary)
        self.assertTrue(binary.exists())
        self.assertEqual(binary.read_bytes(), self.build_binary.read_bytes())
        self.assertTrue((binary.parent / 'extensions/webcom-ad-blocker/manifest.json').is_file())
        return {
            'schema': 'webcom-linux-native-smoke-v1',
            'product': 'WebCom v3', 'version': '3.0.0', 'engine': 'Qt WebEngine',
            'platform': platform, 'private_profile': True, 'profile_mode': 'private', 'tab_count': 1,
            'dom_javascript': True,
            'status': 'passed', 'pid': 77777,
            'private_named_profile_storage_absent': True,
            'memory_budget_mib': budget,
            'memory_budget_checked': True, 'memory_budget_passed': True,
            'steady_state_checked': True, 'rss_sample_count': 30,
                'webengine_renderer_sample_count': 30, 'webengine_renderer_continuity_passed': True,
                'memory_observation_seconds': 4.5,
                'sampled_peak_process_tree_rss_mib': 125.6,
        }

    def run_gate(self, audit=None, smoke=None, budget=300):
        return candidate.run_candidate(self.archive, self.build_binary,
                                       self.audit_file if audit is None else (None if audit is False else audit),
                                       'xcb', 35, budget, smoke or self.smoke)

    def test_verified_packaged_binary_and_bound_qa_evidence(self):
        result = self.run_gate()
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(result['schema'], 'webcom-linux-release-candidate-v1')
        self.assertEqual(result['status'], 'passed')
        self.assertEqual(result['distribution_status'], 'unsigned-qa-only')
        self.assertIs(result['public_release_approved'], False)
        self.assertEqual(result['package_sha256'], self.audit['sha256'])
        self.assertEqual(result['package_binary_sha256'], candidate.sha256_file(self.build_binary))
        self.assertEqual(len(result['package_files_sha256']), len(candidate.package_audit.MANDATORY))

    def test_normal_profile_candidate_requires_normal_storage_proof(self):
        def normal(binary, platform, timeout, budget, mode=None):
            self.assertEqual(mode, 'normal')
            proof = self.smoke(binary, platform, timeout, budget)
            proof.update(private_profile=False, profile_mode='normal',
                         private_named_profile_storage_absent=False,
                         normal_profile_storage_present=True)
            return proof
        result = candidate.run_candidate(self.archive, self.build_binary,
            self.audit_file, 'xcb', 35, 300, smoke_runner=normal, smoke_mode='normal')
        self.assertEqual(result['smoke_mode'], 'normal')
        self.assertEqual(result['native_smoke']['profile_mode'], 'normal')
        def forged(binary, platform, timeout, budget, mode=None):
            proof = normal(binary, platform, timeout, budget, mode)
            proof['normal_profile_storage_present'] = False
            return proof
        with self.assertRaisesRegex(ValueError, 'storage'):
            candidate.run_candidate(self.archive, self.build_binary,
                self.audit_file, 'xcb', 35, 300, smoke_runner=forged, smoke_mode='normal')

    def test_direct_archive_audit_without_prior_report(self):
        self.assertEqual(self.run_gate(audit=False)['status'], 'passed')

    def test_wrong_build_binary_fails_before_launch(self):
        self.build_binary.write_bytes(b'wrong-binary')
        with self.assertRaisesRegex(ValueError, 'differs'):
            self.run_gate()
        self.assertEqual(self.calls, [])

    def test_stale_precomputed_audit_is_rejected(self):
        stale = dict(self.audit)
        stale['sha256'] = '0' * 64
        self.audit_file.write_text(json.dumps(stale), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'differs'):
            self.run_gate()
        self.assertEqual(self.calls, [])

    def test_archive_replaced_after_audit_is_rejected(self):
        fixtures.fake_archive(self.archive, payload_overrides={
            'WebCom/extensions/webcom-ad-blocker/web-ads.css': b'changed-content',
        })
        with self.assertRaisesRegex(ValueError, 'differs'):
            self.run_gate()
        self.assertEqual(self.calls, [])

    def test_missing_prior_audit_is_rejected(self):
        self.audit_file.unlink()
        with self.assertRaisesRegex(ValueError, 'missing'):
            self.run_gate()

    def test_tampered_payload_is_not_executed(self):
        fixtures.fake_archive(self.archive, extra={'WebCom/other-binary': b'virus'})
        with self.assertRaisesRegex(ValueError, 'Unexpected package payload'):
            self.run_gate(audit=False)
        self.assertEqual(self.calls, [])

    def test_native_failure_cannot_be_overridden(self):
        def no_native(*args):
            raise ValueError('Qt failed to render')
        with self.assertRaisesRegex(ValueError, 'Qt failed'):
            self.run_gate(smoke=no_native)

    def test_fake_native_success_does_not_count(self):
        def fake_native(*args):
            return {'status': 'passed', 'memory_budget_checked': True,
                    'memory_budget_passed': True}
        with self.assertRaisesRegex(ValueError, 'did not satisfy'):
            self.run_gate(smoke=fake_native)

    def test_missing_renderer_continuity_cannot_pass(self):
        def without_renderer(*args):
            proof = self.smoke(*args)
            proof['webengine_renderer_continuity_passed'] = False
            return proof
        with self.assertRaisesRegex(ValueError, 'renderer'):
            self.run_gate(smoke=without_renderer)

    def test_stale_renderer_sample_count_cannot_pass(self):
        def stale_renderer(*args):
            proof = self.smoke(*args)
            proof['webengine_renderer_sample_count'] = 2
            return proof
        with self.assertRaisesRegex(ValueError, 'renderer'):
            self.run_gate(smoke=stale_renderer)

    def test_two_tab_smoke_cannot_pass(self):
        def wrong_tab_count(*args):
            result = self.smoke(*args)
            result['tab_count'] = 2
            return result
        with self.assertRaisesRegex(ValueError, 'tab_count'):
            self.run_gate(smoke=wrong_tab_count)

    def test_nonprivate_profile_cannot_pass(self):
        def dangerous(*args):
            result = self.smoke(*args)
            result['private_profile'] = False
            return result
        with self.assertRaisesRegex(ValueError, 'private_profile'):
            self.run_gate(smoke=dangerous)

    def test_storage_persistence_cannot_pass(self):
        def dangerous(*args):
            result = self.smoke(*args)
            result['private_named_profile_storage_absent'] = False
            return result
        with self.assertRaisesRegex(ValueError, 'private storage isolation'):
            self.run_gate(smoke=dangerous)

    def test_no_memory_sampling_cannot_pass(self):
        def no_sample(*args):
            result = self.smoke(*args)
            result['memory_budget_checked'] = False
            return result
        with self.assertRaisesRegex(ValueError, 'mandatory memory'):
            self.run_gate(smoke=no_sample)

    def test_under_sampled_memory_cannot_pass(self):
        def under_sampled(*args):
            evidence = self.smoke(*args)
            evidence['rss_sample_count'] = 1
            return evidence
        with self.assertRaisesRegex(ValueError, 'insufficient RSS'):
            self.run_gate(smoke=under_sampled)

    def test_too_short_memory_window_cannot_pass(self):
        def too_short(*args):
            evidence = self.smoke(*args)
            evidence['memory_observation_seconds'] = 0.1
            return evidence
        with self.assertRaisesRegex(ValueError, 'insufficient RSS'):
            self.run_gate(smoke=too_short)

    def test_steady_state_flag_cannot_be_forged_false(self):
        def missing_window(*args):
            evidence = self.smoke(*args)
            evidence['steady_state_checked'] = False
            return evidence
        with self.assertRaisesRegex(ValueError, 'sustained memory'):
            self.run_gate(smoke=missing_window)

    def test_over_budget_cannot_pass(self):
        def bad_memory(*args):
            result = self.smoke(*args)
            result['sampled_peak_process_tree_rss_mib'] = 999
            return result
        with self.assertRaisesRegex(ValueError, 'no valid process-tree memory'):
            self.run_gate(smoke=bad_memory)

    def test_budget_mismatch_cannot_pass(self):
        def mismatched(*args):
            result = self.smoke(*args)
            result['memory_budget_mib'] = 500
            return result
        with self.assertRaisesRegex(ValueError, 'budget differs'):
            self.run_gate(smoke=mismatched)

    def test_failed_cli_deletes_stale_success_report(self):
        stale = Path(self.temp.name) / 'native-qa.json'
        stale.write_text('{"status":"passed"}', encoding='utf-8')
        self.build_binary.write_bytes(b'not-the-expected-build')
        result = subprocess.run([
            sys.executable, str(SCRIPTS / 'test-release-candidate.py'),
            '--archive', str(self.archive), '--expected-binary', str(self.build_binary),
            '--audit-report', str(self.audit_file), '--report', str(stale),
        ], text=True, capture_output=True, timeout=10)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('FAILED', result.stderr)
        self.assertFalse(stale.exists())

    def test_bad_configuration_cannot_pass(self):
        with self.assertRaisesRegex(ValueError, 'Unsupported Qt platform'):
            candidate.run_candidate(self.archive, self.build_binary, None, 'offscreen', 35, 300, self.smoke)
        with self.assertRaisesRegex(ValueError, 'timeout'):
            candidate.run_candidate(self.archive, self.build_binary, None, 'xcb', 0, 300, self.smoke)
        with self.assertRaisesRegex(ValueError, 'budget'):
            candidate.run_candidate(self.archive, self.build_binary, None, 'xcb', 35, 0, self.smoke)
        self.assertEqual(self.calls, [])


if __name__ == '__main__':
    unittest.main()
