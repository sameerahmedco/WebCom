#!/usr/bin/env python3
"""QA of Linux desktop file staging only. A stub cannot certify Qt/WebEngine."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

LINUX = Path(__file__).resolve().parents[2]


class DesktopInstallTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='webcom-desktop-test-')
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.fixture = root / 'source'
        self.home = root / 'home'
        self.data = root / 'custom xdg data'
        self.home.mkdir()
        self.data.mkdir()
        for rel in ('scripts/install-desktop.sh', 'resources/webcom.desktop', 'resources/webcom-icon.png'):
            target = self.fixture / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(LINUX / rel, target)
        shutil.copytree(LINUX/'extensions/webcom-ad-blocker',
                        self.fixture/'extensions/webcom-ad-blocker')
        self.binary = self.fixture/'build/webcom'
        self.binary.parent.mkdir(parents=True)
        self.set_binary('v1')
        self.env = os.environ.copy()
        self.env.update({'HOME': str(self.home), 'XDG_DATA_HOME': str(self.data),
                         'XDG_CONFIG_HOME': str(root/'config'), 'XDG_CACHE_HOME': str(root/'cache')})
        self.installed = self.home/'.local/bin/webcom'
        self.blocker = self.data/'webcom/extensions/webcom-ad-blocker'

    def set_binary(self, version):
        self.binary.write_text('#!/bin/sh\necho ' + version + '\n')
        self.binary.chmod(0o755)

    def install(self, successful=True):
        p = subprocess.run(['bash', str(self.fixture/'scripts/install-desktop.sh')],
                           env=self.env, capture_output=True, text=True, timeout=15)
        if successful:
            self.assertEqual(p.returncode, 0, p.stderr)
        else:
            self.assertNotEqual(p.returncode, 0, p.stdout)
        return p

    def test_fresh_install_upgrade_preserves_profile_and_removes_obsolete_files(self):
        self.install()
        self.assertTrue(self.installed.is_file())
        self.assertIn('v1', self.installed.read_text())
        self.assertTrue((self.blocker/'manifest.json').is_file())
        self.assertTrue((self.data/'applications/webcom.desktop').exists())
        self.assertTrue((self.data/'icons/hicolor/256x256/apps/webcom.png').exists())
        profile = self.data/'webcom/Profiles/important-profile'
        profile.mkdir(parents=True)
        (profile/'settings.json').write_text('preserve me')
        (self.blocker/'retired-resource.js').write_text('obsolete')
        self.set_binary('v2')
        self.install()
        self.assertIn('v2', self.installed.read_text())
        self.assertFalse((self.blocker/'retired-resource.js').exists())
        self.assertEqual((profile/'settings.json').read_text(), 'preserve me')
        self.assertEqual(list(self.blocker.parent.glob('.webcom-stage.*')), [])
        self.assertEqual(list(self.blocker.parent.glob('.webcom-backup.*')), [])

    def test_missing_source_file_does_not_remove_installed_bundle(self):
        self.install()
        (self.fixture/'extensions/webcom-ad-blocker/manifest.json').unlink()
        self.install(successful=False)
        self.assertTrue((self.blocker/'manifest.json').is_file())
        self.assertTrue(self.installed.is_file())

    def test_symlinked_extension_parent_is_rejected(self):
        outside = Path(self.tmp.name)/'outside'
        outside.mkdir()
        link = self.data/'webcom/extensions'
        link.parent.mkdir()
        link.symlink_to(outside, target_is_directory=True)
        self.install(successful=False)
        self.assertEqual(list(outside.iterdir()), [])

    def test_pinned_package_bundle_has_priority_over_user_data_fallback(self):
        source = (LINUX/'src/browser_window.cpp').read_text()
        self.assertIn('QStandardPaths::GenericDataLocation', source)
        self.assertIn('QFileInfo::exists(local+"/manifest.json")?local:', source)
        self.assertIn('QFileInfo::exists(dev+"/manifest.json")?dev:xdg', source)
        self.assertIn('if(privateMode_)return;', source)


if __name__ == '__main__':
    unittest.main()
