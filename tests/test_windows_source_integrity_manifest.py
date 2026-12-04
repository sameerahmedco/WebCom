"""Verify the Windows release signer sees an exact, current source-manifest."""
from pathlib import Path
import hashlib
import re
import unittest

WIN = Path(__file__).resolve().parents[1] / 'Windows'
INDEX = WIN / 'docs/source-hashes.sha256'
SKIP = {'build', 'dist', 'release', '.deps', 'acceptance', '.git', '.vs', '__pycache__'}
IGNORED = {'docs/source-hashes.sha256', 'build-last.log'}


class WindowsSourceIntegrityManifest(unittest.TestCase):
    def test_windows_release_source_manifest_matches_every_source_file(self):
        records = {}
        for line in INDEX.read_text(encoding='utf-8').splitlines():
            match = re.fullmatch(r'([0-9a-f]{64})  \./([^\r\n]+)', line)
            self.assertIsNotNone(match, line)
            digest, rel = match.groups()
            self.assertNotIn(rel, records)
            self.assertNotIn('..', Path(rel).parts)
            records[rel] = digest
        files = {}
        for path in WIN.rglob('*'):
            rel = path.relative_to(WIN)
            if any(part in SKIP for part in rel.parts[:-1]):
                continue
            if not path.is_file() or rel.as_posix() in IGNORED:
                continue
            self.assertFalse(path.is_symlink(), str(rel))
            files[rel.as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
        self.assertGreaterEqual(len(files), 250)
        self.assertEqual(records, files)


if __name__ == '__main__':
    unittest.main()
