#!/usr/bin/env python3
"""Qt-independent fail-closed checks for the native Linux acceptance runner."""
from __future__ import annotations
import importlib.util
import json
import os
from unittest.mock import patch
from pathlib import Path
import tempfile
import subprocess
import sys
import unittest

runner = Path(__file__).resolve().parents[1] / 'test-native-acceptance.py'
spec = importlib.util.spec_from_file_location('webcom_native_acceptance', runner)
smoke = importlib.util.module_from_spec(spec)
assert spec and spec.loader
spec.loader.exec_module(smoke)


def valid_evidence():
    return {'schema': 'webcom-linux-native-smoke-v1', 'product': 'WebCom v3',
            'version': '3.0.0', 'engine': 'Qt WebEngine', 'private_profile': True,
            'tab_count': 1, 'profile_mode': 'private',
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

    def test_one_tab_is_mandatory(self):
        for count in (0, 2, -1, True, '1', None):
            bad = valid_evidence(); bad['tab_count'] = count
            with self.subTest(count=count), self.assertRaisesRegex(ValueError, 'tab_count'):
                smoke.parse_evidence('WEBCOM_ACCEPTANCE_JSON='+json.dumps(bad), 'xcb')

    def test_private_is_mandatory(self):
        bad = valid_evidence(); bad['private_profile'] = False
        with self.assertRaisesRegex(ValueError, 'private_profile'):
            smoke.parse_evidence('WEBCOM_ACCEPTANCE_JSON='+json.dumps(bad), 'xcb')

    def test_normal_profile_has_independent_evidence(self):
        proof = valid_evidence()
        proof.update(private_profile=False, profile_mode='normal')
        msg = 'WEBCOM_ACCEPTANCE_JSON=' + json.dumps(proof)
        self.assertEqual(smoke.parse_evidence(msg, 'xcb', 'normal')['profile_mode'], 'normal')
        with self.assertRaisesRegex(ValueError, 'private_profile'):
            smoke.parse_evidence(msg, 'xcb', 'private')
        proof['private_profile'] = True
        with self.assertRaisesRegex(ValueError, 'private_profile'):
            smoke.parse_evidence('WEBCOM_ACCEPTANCE_JSON='+json.dumps(proof), 'xcb', 'normal')

    def test_unknown_mode_rejected(self):
        with self.assertRaisesRegex(ValueError, 'mode'):
            smoke.parse_evidence('WEBCOM_ACCEPTANCE_JSON='+json.dumps(valid_evidence()), 'xcb', 'unknown')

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

    def test_native_evidence_needs_real_process_id(self):
        # A native executable may be the child of the AppImage launcher.
        # Only a process *observed* as webcom inside this launch tree qualifies.
        source = runner.read_text(encoding='utf-8')
        self.assertIn("verified_browser_pid(evidence['pid'], observed_browser_pids)", source)
        self.assertTrue(smoke.verified_browser_pid(123, {1, 123}))
        self.assertFalse(smoke.verified_browser_pid(2, {1, 123}))
        self.assertFalse(smoke.verified_browser_pid(True, {1, 123}))

    def test_memory_samples_require_live_browser_and_renderer(self):
        self.assertTrue(smoke.eligible_memory_sample(150_000, {103}, {104}))
        self.assertFalse(smoke.eligible_memory_sample(150_000, set(), {104}))
        self.assertFalse(smoke.eligible_memory_sample(150_000, {103}, set()))
        self.assertFalse(smoke.eligible_memory_sample(0, {103}, {104}))

    def test_process_tree_distinguishes_browser_renderer_and_launcher(self):
        statuses = {
            101: 'Name:\tlauncher\nPPid:\t1\nVmRSS:\t10 kB\n',
            102: 'Name:\twebcom\nPPid:\t101\nVmRSS:\t20 kB\n',
            103: 'Name:\tQtWebEngineProcess\nPPid:\t102\nVmRSS:\t30 kB\n',
            104: 'Name:\tQtWebEngineProcess\nPPid:\t102\nVmRSS:\t40 kB\n',
            999: 'Name:\tunrelated\nPPid:\t1\nVmRSS:\t500000 kB\n',
        }
        binaries = {101: '/tmp/AppImage', 102: '/tmp/AppDir/usr/bin/webcom',
                    103: '/tmp/AppDir/usr/libexec/QtWebEngineProcess',
                    104: '/tmp/AppDir/usr/libexec/QtWebEngineProcess', 999: '/bin/python3'}
        original_read_text = Path.read_text
        original_read_bytes = Path.read_bytes
        original_readlink = os.readlink
        def read_text(path, *args, **kwargs):
            parts = str(path).split('/')
            if len(parts) == 4 and parts[1] == 'proc' and parts[3] == 'status':
                return statuses[int(parts[2])]
            return original_read_text(path, *args, **kwargs)
        def read_bytes(path, *args, **kwargs):
            parts = str(path).split('/')
            if len(parts) == 4 and parts[1] == 'proc' and parts[3] == 'cmdline':
                return (b'QtWebEngineProcess\0--type=renderer\0' if int(parts[2]) == 103
                        else b'QtWebEngineProcess\0--type=gpu-process\0')
            return original_read_bytes(path, *args, **kwargs)
        def readlink(path, *args, **kwargs):
            parts = str(path).split('/')
            if len(parts) == 4 and parts[1] == 'proc' and parts[3] == 'exe':
                return binaries[int(parts[2])]
            return original_readlink(path, *args, **kwargs)
        with patch.object(os, 'listdir', return_value=list(map(str, statuses))), \
             patch.object(Path, 'read_text', autospec=True, side_effect=read_text), \
             patch.object(Path, 'read_bytes', autospec=True, side_effect=read_bytes), \
             patch.object(os, 'readlink', side_effect=readlink):
            rss, hosts, renderers = smoke.process_tree_snapshot(101)
        self.assertEqual(rss, 100 * 1024)
        self.assertEqual(hosts, {102})
        self.assertEqual(renderers, {103})
        self.assertTrue(smoke.eligible_memory_sample(rss, hosts, renderers))

    def test_normal_acceptance_must_be_isolated(self):
        source = (runner.parents[1] / 'src' / 'main.cpp').read_text(encoding='utf-8')
        self.assertIn('HasIsolatedAcceptanceStorage()', source)
        self.assertIn('WEBCOM_ACCEPTANCE_ISOLATED', source)
        self.assertIn('WEBCOM_ACCEPTANCE_ROOT', source)
        self.assertIn('rootInfo.canonicalFilePath()', source)
        self.assertIn('root+QStringLiteral("/data/")', source)
        self.assertIn("'WEBCOM_ACCEPTANCE_ISOLATED': '1'", runner.read_text(encoding='utf-8'))
        self.assertIn("'WEBCOM_ACCEPTANCE_ROOT': str(root)", runner.read_text(encoding='utf-8'))

    def test_runner_passes_exact_isolated_storage_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory) / 'qa-environment.json'
            fake = Path(directory) / 'webcom'
            fake.write_text('#!/usr/bin/env python3\n'
                            'import json,os\n'
                            'keys=("HOME","XDG_CONFIG_HOME","XDG_CACHE_HOME","XDG_DATA_HOME",'
                            '"WEBCOM_ACCEPTANCE_ROOT","WEBCOM_ACCEPTANCE_ISOLATED")\n'
                            'open(os.environ["WEBCOM_TEST_ENV_OUT"],"w").write(json.dumps({k:os.environ.get(k) for k in keys}))\n',
                            encoding='utf-8')
            fake.chmod(0o755)
            with patch.dict(os.environ, {'DISPLAY': ':99', 'WEBCOM_TEST_ENV_OUT': str(out)}):
                with self.assertRaisesRegex(ValueError, 'exactly one native smoke marker'):
                    smoke.run_smoke(fake, 'xcb', 4, None, mode='normal')
            env = json.loads(out.read_text(encoding='utf-8'))
            root = Path(env['WEBCOM_ACCEPTANCE_ROOT'])
            self.assertEqual(env['WEBCOM_ACCEPTANCE_ISOLATED'], '1')
            self.assertTrue(root.name.startswith('webcom-native-smoke-'))
            for name, sub in [('HOME','home'),('XDG_CONFIG_HOME','config'),
                              ('XDG_CACHE_HOME','cache'),('XDG_DATA_HOME','data')]:
                self.assertEqual(env[name], str(root / sub))
            self.assertFalse(root.exists(), 'temporary QA profile must be cleaned up')

    def test_real_native_isolation_negative_script_is_wired_into_ci(self):
        workflow = (runner.parents[2] / '.github' / 'workflows' / 'dual-platform.yml').read_text(encoding='utf-8')
        policy = (runner.parent / 'test-qa-isolation.py').read_text(encoding='utf-8')
        self.assertIn('test-qa-isolation.py --binary Linux/build/webcom', workflow)
        self.assertIn("('--acceptance-normal-smoke', '--acceptance-smoke')", policy)
        self.assertIn('proc.returncode != 7', policy)
        self.assertIn("sentinel.read_text(encoding='utf-8') != 'unchanged'", policy)

    def test_failed_run_removes_stale_passing_report(self):
        with tempfile.TemporaryDirectory() as directory:
            report = Path(directory) / 'native-evidence.json'
            report.write_text('{"status":"passed"}', encoding='utf-8')
            result = subprocess.run([sys.executable, str(runner),
                                     '--binary', str(Path(directory)/'missing'),
                                     '--report', str(report), '--platform', 'xcb'],
                                    capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(report.exists())

    def test_acceptance_smoke_keeps_renderer_alive_for_sampling(self):
        source = (runner.parents[1] / 'src' / 'main.cpp').read_text(encoding='utf-8')
        self.assertIn('kNativeMemoryObservationMs=4500', source)
        self.assertIn('singleShot(kNativeMemoryObservationMs', source)
        self.assertIn('QPointer<QWebEngineView>', source)
        self.assertIn('WebEngine DOM reverified after sustained memory sampling', source)
        self.assertIn('rss_sample_count', runner.read_text(encoding='utf-8'))
        self.assertIn('memory_observation_seconds', runner.read_text(encoding='utf-8'))

    def test_verbose_browser_output_cannot_deadlock_smoke(self):
        # More than 64 KiB used to fill subprocess.PIPE before the native
        # process could exit, turning a real result into a false timeout.
        with tempfile.TemporaryDirectory() as d:
            fake = Path(d) / 'webcom'
            fake.write_text('#!/usr/bin/env python3\n'
                            'for _ in range(1500):\n'
                            '    print("diagnostic:" + "x" * 120)\n', encoding='utf-8')
            fake.chmod(0o755)
            with patch.dict(os.environ, {'DISPLAY': ':99'}):
                with self.assertRaisesRegex(ValueError, 'exactly one native smoke marker'):
                    smoke.run_smoke(fake, 'xcb', 4, None)

    def test_verbose_stderr_cannot_deadlock_smoke(self):
        with tempfile.TemporaryDirectory() as d:
            fake = Path(d) / 'webcom'
            fake.write_text('#!/usr/bin/env python3\n'
                            'import sys\n'
                            'for _ in range(1500):\n'
                            '    print("Qt warning:" + "x" * 120, file=sys.stderr)\n',
                            encoding='utf-8')
            fake.chmod(0o755)
            with patch.dict(os.environ, {'DISPLAY': ':99'}):
                with self.assertRaisesRegex(ValueError, 'exactly one native smoke marker'):
                    smoke.run_smoke(fake, 'xcb', 4, None)

    def test_multiple_markers_not_hidden_by_verbose_output(self):
        with tempfile.TemporaryDirectory() as d:
            fake = Path(d) / 'webcom'
            msg = 'WEBCOM_ACCEPTANCE_JSON=' + json.dumps(valid_evidence())
            fake.write_text('#!/usr/bin/env python3\n'
                            'for _ in range(1500):\n'
                            '    print("diagnostic:" + "x" * 120)\n'
                            f'print({msg!r})\n'
                            f'print({msg!r})\n', encoding='utf-8')
            fake.chmod(0o755)
            with patch.dict(os.environ, {'DISPLAY': ':99'}):
                with self.assertRaisesRegex(ValueError, 'more than one evidence marker'):
                    smoke.run_smoke(fake, 'xcb', 4, None)

    def test_non_utf8_diagnostics_are_safe_to_inspect(self):
        with tempfile.TemporaryFile(mode='w+b') as output:
            output.write(b'Qt warning: \xff\xfe\xfd')
            self.assertIn('Qt warning:', smoke.captured_output(output))

    def test_bounded_log_read_rejects_oversized_output(self):
        with tempfile.TemporaryFile(mode='w+b') as output:
            output.write(b'a' * (smoke.MAX_CAPTURE_BYTES + 1))
            with self.assertRaisesRegex(ValueError, 'capture limit'):
                smoke.captured_output(output, only_markers=True)

    def test_missing_binary_is_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaisesRegex(ValueError, 'not found'):
                smoke.run_smoke(Path(d)/'missing-webcom', 'xcb', 1, None)


if __name__ == '__main__':
    unittest.main()
