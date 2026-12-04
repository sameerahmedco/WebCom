#!/usr/bin/env python3
"""Offline contract tests for the Linux Ed25519 Stable publication pair."""
import importlib.util
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / 'sign-stable-manifest.py'
BASH = Path(__file__).resolve().parents[1] / 'new-stable-manifest.sh'
spec = importlib.util.spec_from_file_location('webcom_signed_manifest', SCRIPT)
module = importlib.util.module_from_spec(spec)
assert spec and spec.loader
spec.loader.exec_module(module)


@unittest.skipUnless(shutil.which('openssl'), 'OpenSSL CLI required')
class TestSignedManifest(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='webcom-manifest-test-')
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.private = self.root / 'private.pem'
        subprocess.run(['openssl', 'genpkey', '-algorithm', 'Ed25519', '-out', str(self.private)],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        self.pin = module.public_hex(self.private)
        self.manifest = self.root / 'stable-linux.v1.txt'
        self.manifest.write_bytes(b'WEBCOM_LINUX_RELEASE\t1\nversion\t3.0.0\nchannel\tstable\n')
        self.signature = self.root / 'stable-linux.v1.txt.sig'

    def test_private_signer_matches_pinned_public_key(self):
        self.assertEqual(len(self.pin), 64)
        result = module.sign_manifest(self.manifest, self.private, self.pin, self.signature)
        self.assertEqual(self.signature.read_text(), result + '\n')
        self.assertEqual(len(bytes.fromhex(result)), 64)

    def test_wrong_public_key_rejected(self):
        with self.assertRaisesRegex(ValueError, 'does not match'):
            module.sign_manifest(self.manifest, self.private, '0' * 64, self.signature)
        self.assertFalse(self.signature.exists())

    def test_missing_pubkey_rejected(self):
        with self.assertRaisesRegex(ValueError, 'exactly 64'):
            module.sign_manifest(self.manifest, self.private, '', self.signature)

    def test_untrusted_header_rejected(self):
        self.manifest.write_text('VERSION=3\n')
        with self.assertRaisesRegex(ValueError, 'identity'):
            module.sign_manifest(self.manifest, self.private, self.pin, self.signature)

    def test_whitespace_tampering_changes_signature(self):
        original = module.sign_manifest(self.manifest, self.private, self.pin, self.signature)
        self.manifest.write_bytes(self.manifest.read_bytes() + b'\n')
        replacement = module.sign_manifest(self.manifest, self.private, self.pin, self.signature)
        self.assertNotEqual(original, replacement)

    def test_shell_refuses_unsigned_stable_publication(self):
        import os
        package = self.root / 'test.AppImage'; package.write_bytes(b'appimage test fixture')
        env = os.environ.copy()
        env.pop('WEBCOM_LINUX_MANIFEST_SIGNING_KEY', None)
        env.pop('WEBCOM_LINUX_UPDATE_PUBKEY_HEX', None)
        result = subprocess.run(['bash', str(BASH), str(package), 'https://example.org/WebCom.AppImage', str(self.manifest)],
                                env=env, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('REQUIRES', result.stderr)

    def candidate_audit(self, package):
        output = self.root / 'candidate-audit.json'
        output.write_text(json.dumps({
            'schema': 'webcom-linux-appimage-audit-v1', 'product': 'WebCom v3',
            'version': '3.0.0', 'payload_check': 'passed',
            'payload_extracted_from_appimage': True, 'production_update_configured': True,
            'qt_webengine_runtime': 'present', 'x11_plugin': True,
            'wayland_plugin': True, 'public_release_approved': False,
            'binary_sha256': '9a' * 32, 'publisher_key_sha256': hashlib.sha256(bytes.fromhex(self.pin)).hexdigest(),
            'appimage_sha256': hashlib.sha256(package.read_bytes()).hexdigest(),
            'appimage_bytes': package.stat().st_size,
        }), encoding='utf-8')
        return output

    def runtime_evidence(self, package, platform):
        audit = json.loads(self.candidate_audit(package).read_text())
        output = self.root / f'candidate-native-{platform}.json'
        output.write_text(json.dumps({
            'schema': 'webcom-linux-appimage-runtime-v1', 'product': 'WebCom v3',
            'version': '3.0.0', 'status': 'passed', 'display_server': platform,
            'smoke_mode': 'normal', 'appimage_sha256': audit['appimage_sha256'],
            'appimage_bytes': audit['appimage_bytes'],
            'package_binary_sha256': audit['binary_sha256'],
            'publisher_key_sha256': audit['publisher_key_sha256'],
            'distribution_status': 'unapproved-candidate', 'public_release_approved': False,
            'native_smoke': {
                'schema': 'webcom-linux-native-smoke-v1', 'product': 'WebCom v3',
                'version': '3.0.0', 'engine': 'Qt WebEngine', 'status': 'passed',
                'platform': platform, 'profile_mode': 'normal', 'private_profile': False,
                'tab_count': 1, 'dom_javascript': True, 'pid': 12345,
                'normal_profile_storage_present': True,
                'memory_budget_checked': True, 'memory_budget_passed': True,
                'memory_budget_mib': 300.0, 'steady_state_checked': True, 'rss_sample_count': 30,
                'webengine_renderer_sample_count': 30, 'webengine_renderer_continuity_passed': True,
                'memory_observation_seconds': 4.5,
                'sampled_peak_process_tree_rss_mib': 180.0,
            },
        }), encoding='utf-8')
        return output

    def test_shell_signs_exact_manifest_pair(self):
        import os
        package = self.root / 'test.AppImage'; package.write_bytes(b'appimage test fixture')
        env = os.environ.copy()
        env['WEBCOM_LINUX_MANIFEST_SIGNING_KEY'] = str(self.private)
        env['WEBCOM_LINUX_UPDATE_PUBKEY_HEX'] = self.pin
        env['WEBCOM_LINUX_APPIMAGE_AUDIT_REPORT'] = str(self.candidate_audit(package))
        env['WEBCOM_LINUX_X11_RUNTIME_REPORT'] = str(self.runtime_evidence(package, 'xcb'))
        env['WEBCOM_LINUX_WAYLAND_RUNTIME_REPORT'] = str(self.runtime_evidence(package, 'wayland'))
        output = self.root / 'stable-final.txt'
        result = subprocess.run(['bash', str(BASH), str(package), 'https://example.org/WebCom.AppImage', str(output)],
                                env=env, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(output.read_bytes().startswith(b'WEBCOM_LINUX_RELEASE\t1\n'))
        self.assertEqual(len((self.root / 'stable-final.txt.sig').read_text().strip()), 128)

    def test_shell_refuses_to_overwrite_prior_signed_pair(self):
        import os
        package = self.root / 'test.AppImage'; package.write_bytes(b'appimage test fixture')
        env = os.environ.copy()
        env['WEBCOM_LINUX_MANIFEST_SIGNING_KEY'] = str(self.private)
        env['WEBCOM_LINUX_UPDATE_PUBKEY_HEX'] = self.pin
        env['WEBCOM_LINUX_APPIMAGE_AUDIT_REPORT'] = str(self.candidate_audit(package))
        env['WEBCOM_LINUX_X11_RUNTIME_REPORT'] = str(self.runtime_evidence(package, 'xcb'))
        env['WEBCOM_LINUX_WAYLAND_RUNTIME_REPORT'] = str(self.runtime_evidence(package, 'wayland'))
        output = self.root / 'prior-stable.txt'
        output.write_text('existing production signed manifest')
        sig = self.root / 'prior-stable.txt.sig'
        sig.write_text('prior detached signature')
        result = subprocess.run(['bash', str(BASH), str(package),
                                 'https://example.org/WebCom.AppImage', str(output)],
                                env=env, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('already exists', result.stderr)
        self.assertEqual(output.read_text(), 'existing production signed manifest')
        self.assertEqual(sig.read_text(), 'prior detached signature')

    def test_shell_rejects_missing_wayland_qa(self):
        import os
        package = self.root / 'test.AppImage'; package.write_bytes(b'appimage test fixture')
        env = os.environ.copy()
        env['WEBCOM_LINUX_MANIFEST_SIGNING_KEY'] = str(self.private)
        env['WEBCOM_LINUX_UPDATE_PUBKEY_HEX'] = self.pin
        env['WEBCOM_LINUX_APPIMAGE_AUDIT_REPORT'] = str(self.candidate_audit(package))
        env['WEBCOM_LINUX_X11_RUNTIME_REPORT'] = str(self.runtime_evidence(package, 'xcb'))
        env.pop('WEBCOM_LINUX_WAYLAND_RUNTIME_REPORT', None)
        result = subprocess.run(['bash', str(BASH), str(package),
                                 'https://example.org/WebCom.AppImage', str(self.manifest)],
                                env=env, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('X11 and Wayland', result.stderr)

    def test_shell_refuses_unreviewed_appimage(self):
        import os
        package = self.root / 'test.AppImage'; package.write_bytes(b'appimage test fixture')
        env = os.environ.copy()
        env['WEBCOM_LINUX_MANIFEST_SIGNING_KEY'] = str(self.private)
        env['WEBCOM_LINUX_UPDATE_PUBKEY_HEX'] = self.pin
        env.pop('WEBCOM_LINUX_APPIMAGE_AUDIT_REPORT', None)
        result = subprocess.run(['bash', str(BASH), str(package),
                                 'https://example.org/WebCom.AppImage', str(self.manifest)],
                                env=env, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('APPIMAGE_AUDIT_REPORT', result.stderr)

    def test_shell_rejects_tampered_qa_appimage(self):
        import os
        package = self.root / 'WebCom-v3-Linux-x86_64-QA.AppImage'
        package.write_bytes(b'appimage QA fixture')
        env = os.environ.copy()
        env['WEBCOM_LINUX_MANIFEST_SIGNING_KEY'] = str(self.private)
        env['WEBCOM_LINUX_UPDATE_PUBKEY_HEX'] = self.pin
        env['WEBCOM_LINUX_APPIMAGE_AUDIT_REPORT'] = str(self.candidate_audit(package))
        result = subprocess.run(['bash', str(BASH), str(package),
                                 'https://example.org/WebCom-v3-Linux-x86_64-QA.AppImage',
                                 str(self.manifest)], env=env, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)

    def test_shell_rejects_qa_tarball(self):
        import os
        package = self.root / 'QA.tar.gz'; package.write_bytes(b'qa')
        env = os.environ.copy()
        env['WEBCOM_LINUX_MANIFEST_SIGNING_KEY'] = str(self.private)
        env['WEBCOM_LINUX_UPDATE_PUBKEY_HEX'] = self.pin
        result = subprocess.run(['bash', str(BASH), str(package), 'https://example.org/qa.tar.gz', str(self.manifest)],
                                env=env, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Only a verified AppImage', result.stderr)

if __name__ == '__main__':
    unittest.main(verbosity=2)
