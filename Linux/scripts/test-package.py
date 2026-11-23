#!/usr/bin/env python3
"""Fail-closed structural audit of the unsigned Linux WebCom QA tarball."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import tarfile

MANDATORY = {
    'WebCom/webcom',
    'WebCom/webcom.desktop',
    'WebCom/webcom.png',
    'WebCom/extensions/webcom-ad-blocker/manifest.json',
    'WebCom/extensions/webcom-ad-blocker/network-rules.json',
    'WebCom/extensions/webcom-ad-blocker/site-config.js',
    'WebCom/extensions/webcom-ad-blocker/youtube-player.js',
}
FORBIDDEN_SUFFIX = ('.pem', '.key', '.p12', '.pfx', '.env', '.user')


def audit_archive(archive: Path) -> dict:
    if not archive.is_file() or archive.stat().st_size == 0:
        raise ValueError(f'Archive missing/empty: {archive}')
    names = set()
    regular = 0
    with tarfile.open(archive, 'r:gz') as tar:
        members = tar.getmembers()
        if len(members) > 500:
            raise ValueError('Unexpectedly large Linux QA tarball member count')
        for member in members:
            name = member.name.rstrip('/')
            parts = name.split('/')
            if (not name or name.startswith('/') or '..' in parts or parts[0] != 'WebCom'
                    or any(part in ('', '.') for part in parts)):
                raise ValueError(f'Unsafe archive member path: {name!r}')
            if name in names:
                raise ValueError(f'Duplicate archive member path: {name}')
            names.add(name)
            if not (member.isfile() or member.isdir()):
                raise ValueError(f'Symlink, hardlink or special member forbidden: {name}')
            if member.isfile():
                regular += 1
                if member.size > 250 * 1024 * 1024:
                    raise ValueError(f'Oversized archive member: {name}')
                if name.lower().endswith(FORBIDDEN_SUFFIX):
                    raise ValueError(f'Secret-like archive member: {name}')
                if any(part.lower() in ('build', 'tests', '__pycache__', '.git') for part in parts):
                    raise ValueError(f'Development-only member: {name}')
        missing = MANDATORY - names
        if missing:
            raise ValueError(f'Missing package contents: {sorted(missing)}')
        binary = tar.getmember('WebCom/webcom')
        if not binary.isfile() or not (binary.mode & 0o111):
            raise ValueError('WebCom binary missing executable bit')
        ext = tar.extractfile('WebCom/extensions/webcom-ad-blocker/manifest.json')
        if ext is None:
            raise ValueError('Bundled extension manifest cannot be read')
        try:
            extension = json.loads(ext.read(65536))
        except (ValueError, UnicodeDecodeError) as exc:
            raise ValueError('Bundled extension manifest is invalid JSON') from exc
        if extension.get('manifest_version') != 3:
            raise ValueError('Bundled extension is not a Manifest V3 extension')
    with archive.open('rb') as source:
        digest = hashlib.file_digest(source, 'sha256').hexdigest()
    return {
        'schema': 'webcom-linux-tarball-audit-v1',
        'product': 'WebCom v3',
        'version': '3.0.0',
        'archive_name': archive.name,
        'sha256': digest,
        'bytes': archive.stat().st_size,
        'regular_files': regular,
        'structural_audit': 'passed',
        'distribution_status': 'unsigned-qa-only',
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive', required=True, type=Path)
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    try:
        report = audit_archive(args.archive)
    except (OSError, ValueError, tarfile.TarError) as exc:
        parser.exit(1, f'WebCom Linux QA package audit FAILED: {exc}\n')
    output = json.dumps(report, indent=2, sort_keys=True) + '\n'
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(output, encoding='utf-8')
    print(output, end='')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
