"""Contract-level fixtures for the unsigned multi-platform native QA gate.

Synthetic fixtures only exercise rejection logic: they are not native builds,
publisher signatures, or proof that WebCom is ready for public distribution.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('webcom_verify_native_qa', ROOT/'scripts/verify-native-qa.py')
assert spec and spec.loader
qa = importlib.util.module_from_spec(spec)
spec.loader.exec_module(qa)


def make_windows(directory: Path):
    browser = b'MZ' + b'\0' * 50 + b'fixture-only-binary-not-a-real-webcom.exe'
    ui = b'MZ' + b'fixture-native-ui-test-not-a-real-executable'
    loader = b'fixture-only-webview2-loader-data'
    blocker_names = ('manifest.json', 'network-rules.json', 'site-config.js',
                     'web-ads.css', 'youtube.css', 'youtube-player.js')
    blocker = {name: (b'{"manifest_version":3}' if name == 'manifest.json'
                      else f'fixture:{name}'.encode('ascii')) for name in blocker_names}
    items = {'WebCom/WebCom.exe': browser,
             'WebCom/WebView2Loader.dll': loader,
             'WebCom/WebCom-ui-tests.exe': ui}
    items.update({f'WebCom/extensions/webcom-ad-blocker/{name}': data
                  for name, data in blocker.items()})
    digest = hashlib.sha256(browser).hexdigest()
    archive = directory / 'WebCom-v3-Windows-x64.zip'
    with zipfile.ZipFile(archive, 'w') as output:
        for name, data in items.items():
            output.writestr(name, data)
    acceptance = {
        'schema': 'webcom-windows-acceptance-v1', 'version': '3.0.0',
        'architecture': 'x64', 'configuration': 'Release', 'compilerWarningCount': 0,
        'executable': {'sha256': digest, 'bytes': len(browser),
                       'fileVersion': '3.0.0.0', 'productVersion': '3.0.0.0'},
        'blocker': {'manifestVersion': 3, 'packaged': True},
        'packageIntegrity': {
            'webView2LoaderSha256': hashlib.sha256(loader).hexdigest(),
            'uiReplaySha256': hashlib.sha256(ui).hexdigest(),
            'blockerFilesSha256': {name: hashlib.sha256(data).hexdigest()
                                   for name, data in blocker.items()},
        },
        'nativeUiReplay': {'skipped': False, 'exitCode': 0},
        'runtimeSmoke': {'skipped': False, 'windowReady': True, 'webViewProcessCount': 3, 'domJavascriptVerified': True},
    }
    initial = datetime(2026, 11, 29, tzinfo=timezone.utc)
    samples = [{
        'Scenario': 'one-tab', 'WebViewProcessCount': 3, 'ProcessCount': 4,
        'WorkingSetMiB': 240.0, 'HostWorkingSetMiB': 80.0,
        'WebViewWorkingSetMiB': 160.0, 'BudgetExceeded': False,
        'RootProcessIds': '2311',
        'Timestamp': (initial + timedelta(seconds=2 * i)).isoformat(),
    } for i in range(10)]
    memory = {
        'schema': 'webcom-memory-report-v1', 'scenario': 'one-tab',
        'requireWebViewProcess': True, 'budgetExceeded': False,
        'budgets': {'workingSetMiB': 300, 'privateCommitMiB': 0},
        'sampleCount': len(samples), 'samples': samples,
        'workingSetMiB': {'peak': 240.0},
    }
    return acceptance, memory, archive


def mutate_zip(package: Path, updates: dict[str, bytes]) -> None:
    with zipfile.ZipFile(package) as original:
        contents = {info.filename: original.read(info) for info in original.infolist()}
    contents.update(updates)
    with zipfile.ZipFile(package, 'w') as updated:
        for name, data in contents.items():
            updated.writestr(name, data)


def make_linux():
    binary_sha = 'a' * 64
    package_sha = 'b' * 64
    file_hashes = {'WebCom/webcom': binary_sha}
    audit = {'schema': 'webcom-linux-tarball-audit-v2', 'sha256': package_sha,
             'bytes': 256, 'files_sha256': file_hashes}
    def candidate(platform):
        return {
            'schema': 'webcom-linux-release-candidate-v1',
            'product': 'WebCom v3', 'version': '3.0.0', 'platform': 'linux-x86_64',
            'display_server': platform, 'smoke_mode': 'normal', 'status': 'passed',
            'distribution_status': 'unsigned-qa-only', 'public_release_approved': False,
            'package_sha256': package_sha, 'package_bytes': 256,
            'package_binary_sha256': binary_sha, 'package_files_sha256': file_hashes,
            'native_smoke': {
                'schema': 'webcom-linux-native-smoke-v1', 'version': '3.0.0',
                'engine': 'Qt WebEngine', 'platform': platform,
                'profile_mode': 'normal', 'private_profile': False,
                'dom_javascript': True, 'tab_count': 1, 'status': 'passed',
                'normal_profile_storage_present': True, 'memory_budget_checked': True,
                'memory_budget_passed': True, 'memory_budget_mib': 300,
                'steady_state_checked': True, 'webengine_renderer_continuity_passed': True,
                'rss_sample_count': 12, 'webengine_renderer_sample_count': 12,
                'memory_observation_seconds': 4.2, 'sampled_peak_process_tree_rss_mib': 244.0,
            },
        }
    return candidate('xcb'), candidate('wayland'), audit


class NativeQaEvidenceTests(unittest.TestCase):
    def test_windows_positive_fixture_is_unsigned_qa_only(self):
        with tempfile.TemporaryDirectory() as folder:
            acceptance, memory, package = make_windows(Path(folder))
            result = qa.validate_windows(acceptance, memory, package)
            self.assertEqual(result['native_qa'], 'passed')
            self.assertEqual(result['memory_samples'], 10)

    def test_windows_rejects_missing_real_dom_javascript_proof(self):
        with tempfile.TemporaryDirectory() as folder:
            acceptance, memory, package = make_windows(Path(folder))
            acceptance['runtimeSmoke']['domJavascriptVerified'] = False
            with self.assertRaisesRegex(ValueError, 'DOM and JavaScript'):
                qa.validate_windows(acceptance, memory, package)

    def test_windows_rejects_missing_dom_proof_field(self):
        with tempfile.TemporaryDirectory() as folder:
            acceptance, memory, package = make_windows(Path(folder))
            del acceptance['runtimeSmoke']['domJavascriptVerified']
            with self.assertRaisesRegex(ValueError, 'DOM and JavaScript'):
                qa.validate_windows(acceptance, memory, package)

    def test_windows_rejects_wrong_binary_hash(self):
        with tempfile.TemporaryDirectory() as folder:
            acceptance, memory, package = make_windows(Path(folder))
            acceptance['executable']['sha256'] = '0' * 64
            with self.assertRaisesRegex(ValueError, 'differs'):
                qa.validate_windows(acceptance, memory, package)

    def test_windows_rejects_missing_webview_at_any_sample(self):
        with tempfile.TemporaryDirectory() as folder:
            acceptance, memory, package = make_windows(Path(folder))
            memory['samples'][6]['WebViewProcessCount'] = 0
            with self.assertRaisesRegex(ValueError, 'vanished'):
                qa.validate_windows(acceptance, memory, package)

    def test_windows_rejects_tampered_loader(self):
        with tempfile.TemporaryDirectory() as folder:
            acceptance, memory, package = make_windows(Path(folder))
            mutate_zip(package, {'WebCom/WebView2Loader.dll': b'changed-loader'})
            with self.assertRaisesRegex(ValueError, 'critical file hash differs'):
                qa.validate_windows(acceptance, memory, package)

    def test_windows_rejects_tampered_blocker_asset(self):
        with tempfile.TemporaryDirectory() as folder:
            acceptance, memory, package = make_windows(Path(folder))
            mutate_zip(package, {'WebCom/extensions/webcom-ad-blocker/youtube-player.js': b'changed-script'})
            with self.assertRaisesRegex(ValueError, 'critical file hash differs'):
                qa.validate_windows(acceptance, memory, package)

    def test_windows_rejects_tampered_ui_replay_harness(self):
        with tempfile.TemporaryDirectory() as folder:
            acceptance, memory, package = make_windows(Path(folder))
            mutate_zip(package, {'WebCom/WebCom-ui-tests.exe': b'MZchanged-ui'})
            with self.assertRaisesRegex(ValueError, 'critical file hash differs'):
                qa.validate_windows(acceptance, memory, package)

    def test_windows_rejects_missing_critical_package_hashes(self):
        with tempfile.TemporaryDirectory() as folder:
            acceptance, memory, package = make_windows(Path(folder))
            del acceptance['packageIntegrity']['webView2LoaderSha256']
            with self.assertRaisesRegex(ValueError, 'SHA-256 evidence incomplete'):
                qa.validate_windows(acceptance, memory, package)

    def test_windows_rejects_malicious_secret_like_file(self):
        with tempfile.TemporaryDirectory() as folder:
            acceptance, memory, package = make_windows(Path(folder))
            mutate_zip(package, {'WebCom/release-signing.pfx': b'do-not-package-private-keys'})
            with self.assertRaisesRegex(ValueError, 'unsafe secret-like'):
                qa.validate_windows(acceptance, memory, package)

    def test_windows_rejects_unexpected_executable(self):
        with tempfile.TemporaryDirectory() as folder:
            acceptance, memory, package = make_windows(Path(folder))
            mutate_zip(package, {'WebCom/old-launcher.exe': b'MZold'})
            with self.assertRaisesRegex(ValueError, 'Unexpected file'):
                qa.validate_windows(acceptance, memory, package)

    def test_windows_rejects_unknown_extension_script(self):
        with tempfile.TemporaryDirectory() as folder:
            acceptance, memory, package = make_windows(Path(folder))
            mutate_zip(package, {'WebCom/extensions/webcom-ad-blocker/unused.js': b'old script'})
            with self.assertRaisesRegex(ValueError, 'Unexpected file'):
                qa.validate_windows(acceptance, memory, package)

    def test_windows_rejects_dangerous_entry_path(self):
        with tempfile.TemporaryDirectory() as folder:
            acceptance, memory, package = make_windows(Path(folder))
            mutate_zip(package, {'WebCom/../Credentials.txt': b'outside-app'})
            with self.assertRaisesRegex(ValueError, 'Unsafe Windows package path'):
                qa.validate_windows(acceptance, memory, package)

    def test_windows_rejects_casefolding_collision(self):
        with tempfile.TemporaryDirectory() as folder:
            acceptance, memory, package = make_windows(Path(folder))
            mutate_zip(package, {'webcom/webcom.exe': b'MZother'})
            with self.assertRaisesRegex(ValueError, 'Unsafe Windows package ZIP entry'):
                qa.validate_windows(acceptance, memory, package)

    def test_windows_rejects_casefolding_duplicate_within_root(self):
        with tempfile.TemporaryDirectory() as folder:
            acceptance, memory, package = make_windows(Path(folder))
            mutate_zip(package, {'WebCom/webcom.exe': b'MZother'})
            with self.assertRaisesRegex(ValueError, 'case-insensitive ZIP'):
                qa.validate_windows(acceptance, memory, package)

    def test_windows_rejects_unix_symlink_in_zip(self):
        import stat
        with tempfile.TemporaryDirectory() as folder:
            acceptance, memory, package = make_windows(Path(folder))
            link = zipfile.ZipInfo('WebCom/symlink.txt')
            link.create_system = 3
            link.external_attr = (stat.S_IFLNK | 0o777) << 16
            with zipfile.ZipFile(package, 'a') as target:
                target.writestr(link, 'other.txt')
            with self.assertRaisesRegex(ValueError, 'links or device files'):
                qa.validate_windows(acceptance, memory, package)

    def test_windows_rejects_missing_ui_harness_in_zip(self):
        with tempfile.TemporaryDirectory() as folder:
            acceptance, memory, package = make_windows(Path(folder))
            with zipfile.ZipFile(package) as old:
                contents = {entry.filename: old.read(entry)
                            for entry in old.infolist()
                            if entry.filename != 'WebCom/WebCom-ui-tests.exe'}
            with zipfile.ZipFile(package, 'w') as new:
                for name, data in contents.items():
                    new.writestr(name, data)
            with self.assertRaisesRegex(ValueError, 'missing critical runtime assets'):
                qa.validate_windows(acceptance, memory, package)

    def test_windows_rejects_short_observation(self):
        with tempfile.TemporaryDirectory() as folder:
            acceptance, memory, package = make_windows(Path(folder))
            start = datetime(2026, 11, 29, tzinfo=timezone.utc)
            for i, entry in enumerate(memory['samples']):
                entry['Timestamp'] = (start + timedelta(milliseconds=i * 10)).isoformat()
            with self.assertRaisesRegex(ValueError, 'too brief'):
                qa.validate_windows(acceptance, memory, package)

    def test_windows_rejects_process_reuse(self):
        with tempfile.TemporaryDirectory() as folder:
            acceptance, memory, package = make_windows(Path(folder))
            memory['samples'][-1]['RootProcessIds'] = '999'
            with self.assertRaisesRegex(ValueError, 'identity'):
                qa.validate_windows(acceptance, memory, package)

    def test_linux_pair_good_but_never_public_release_approval(self):
        x11, wayland, audit = make_linux()
        result = qa.validate_linux(x11, wayland, audit, Path('/dev/null'),
                                   audit_runner=lambda path: audit)
        self.assertEqual(result['native_qa'], 'passed')
        self.assertEqual(result['distribution'], 'unsigned-qa-only')

    def test_linux_rejects_different_wayland_binary(self):
        x11, wayland, audit = make_linux()
        wayland['package_binary_sha256'] = 'c' * 64
        with self.assertRaisesRegex(ValueError, 'exact QA package'):
            qa.validate_linux(x11, wayland, audit, Path('/dev/null'),
                              audit_runner=lambda path: audit)

    def test_linux_rejects_renderer_missing(self):
        x11, wayland, audit = make_linux()
        wayland['native_smoke']['webengine_renderer_sample_count'] = 0
        with self.assertRaisesRegex(ValueError, 'native RSS evidence'):
            qa.validate_linux(x11, wayland, audit, Path('/dev/null'),
                              audit_runner=lambda path: audit)

    def test_linux_rejects_unaudited_package(self):
        x11, wayland, audit = make_linux()
        fresh = dict(audit, sha256='d'*64)
        with self.assertRaisesRegex(ValueError, 'differs'):
            qa.validate_linux(x11, wayland, audit, Path('/dev/null'),
                              audit_runner=lambda path: fresh)

    def test_missing_ci_artifacts_fail_closed_and_do_not_approve_release(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            result = qa.evaluate(base/'windows', base/'linux', base/'windows-package')
            self.assertFalse(result['native_qa_passed'])
            self.assertFalse(result['public_release_approved'])
            self.assertFalse(result['signatures_verified'])
            self.assertEqual(len(result['blockers']), 2)

    def test_ci_workflow_collects_independent_evidence(self):
        workflow = (ROOT/'.github/workflows/dual-platform.yml').read_text()
        self.assertIn('native-evidence-summary:', workflow)
        self.assertIn('needs: [windows, linux-native]', workflow)
        self.assertIn('verify-native-qa.py', workflow)
        self.assertIn('webcom-v3-native-qa-summary-not-release-approval', workflow)
        self.assertNotIn('gh release create', workflow)


if __name__ == '__main__':
    unittest.main()
