#!/usr/bin/env python3
"""Fail-closed audit of the UNSIGNED Linux x86_64 QA package.

This prevents accidental source files, stale build output, symlinks, traversal,
malformed resources, dangerous permissions and non-x86_64 binaries from being
mistaken for releasable WebCom binaries. It is NOT a signature check.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import re
import tarfile

APP = 'WebCom'
EXT = f'{APP}/extensions/webcom-ad-blocker'
MANDATORY = {
    f'{APP}/webcom',
    f'{APP}/webcom.desktop',
    f'{APP}/webcom.png',
    f'{EXT}/manifest.json',
    f'{EXT}/network-rules.json',
    f'{EXT}/site-config.js',
    f'{EXT}/youtube-player.js',
    f'{EXT}/youtube.css',
    f'{EXT}/web-ads.css',
}
ALLOWED_DIRS = {APP, f'{APP}/extensions', EXT}
MAX_ARCHIVE_BYTES = 300 * 1024 * 1024
MAX_UNCOMPRESSED_BYTES = 300 * 1024 * 1024
MAX_SINGLE_FILE = 250 * 1024 * 1024


def _read_member(tar: tarfile.TarFile, name: str, limit: int) -> bytes:
    member = tar.getmember(name)
    if not member.isfile() or member.size > limit:
        raise ValueError(f'Invalid or oversized resource: {name}')
    source = tar.extractfile(member)
    if source is None:
        raise ValueError(f'Cannot read required resource: {name}')
    with source:
        return source.read(limit + 1)


def _read_prefix(tar: tarfile.TarFile, name: str, count: int) -> bytes:
    """Read only a fixed header from a previously size-bounded member."""
    member = tar.getmember(name)
    source = tar.extractfile(member)
    if source is None:
        raise ValueError(f'Cannot read header: {name}')
    with source:
        return source.read(count)


def audit_archive(archive: Path) -> dict:
    if not archive.is_file() or archive.stat().st_size == 0:
        raise ValueError(f'Archive missing/empty: {archive}')
    if archive.stat().st_size > MAX_ARCHIVE_BYTES:
        raise ValueError('Linux QA archive exceeds size limit')
    names: set[str] = set()
    file_hashes: dict[str, str] = {}
    regular = 0
    total_bytes = 0
    with tarfile.open(archive, 'r:gz') as tar:
        members = tar.getmembers()
        if len(members) > 32:
            raise ValueError('Unexpectedly large Linux QA tarball member count')
        for member in members:
            name = member.name.rstrip('/')
            parts = name.split('/')
            if (not name or name.startswith('/') or '..' in parts
                    or any(part in ('', '.') for part in parts)):
                raise ValueError(f'Unsafe archive member path: {name!r}')
            if name in names:
                raise ValueError(f'Duplicate archive member path: {name}')
            names.add(name)
            if not (member.isfile() or member.isdir()):
                raise ValueError(f'Symlink, hardlink or special member forbidden: {name}')
            if member.uid != 0 or member.gid != 0 or member.mtime != 0:
                raise ValueError(f'Non-reproducible owner/time metadata: {name}')
            if member.mode & 0o7022:  # setuid/setgid/sticky, group/other write
                raise ValueError(f'Dangerous package file permissions: {name}')
            if member.isdir():
                if name not in ALLOWED_DIRS:
                    raise ValueError(f'Unexpected package directory: {name}')
                continue
            if name not in MANDATORY:
                raise ValueError(f'Unexpected package payload: {name}')
            regular += 1
            total_bytes += member.size
            if member.size == 0 or member.size > MAX_SINGLE_FILE or total_bytes > MAX_UNCOMPRESSED_BYTES:
                raise ValueError(f'Oversized/empty package member: {name}')
            if name == f'{APP}/webcom' and not (member.mode & 0o111):
                raise ValueError('WebCom binary missing executable bit')
            if name != f'{APP}/webcom' and (member.mode & 0o111):
                raise ValueError(f'Unexpected executable resource: {name}')
            source = tar.extractfile(member)
            if source is None:
                raise ValueError(f'Unable to read member: {name}')
            digest = hashlib.sha256()
            with source:
                while block := source.read(1024 * 1024):
                    digest.update(block)
            file_hashes[name] = digest.hexdigest()
        missing = MANDATORY - names
        if missing:
            raise ValueError(f'Missing package contents: {sorted(missing)}')
        binary_header = _read_prefix(tar, f'{APP}/webcom', 64)
        if (len(binary_header) < 20 or binary_header[:4] != b'\x7fELF'
                or binary_header[4] != 2 or binary_header[5] != 1
                or int.from_bytes(binary_header[18:20], 'little') != 62):
            raise ValueError('WebCom binary must be Linux ELF64 x86_64')
        if not _read_prefix(tar, f'{APP}/webcom.png', 8).startswith(b'\x89PNG\r\n\x1a\n'):
            raise ValueError('Bundled WebCom icon is not a PNG')
        desktop = _read_member(tar, f'{APP}/webcom.desktop', 65536).decode('utf-8', errors='strict')
        entries = re.findall(r'^Exec=(.+)$', desktop, re.M)
        if (entries != ['webcom %U', 'webcom --private']
                or '[Desktop Entry]' not in desktop or 'Icon=webcom' not in desktop):
            raise ValueError('Desktop launcher commands or icon identity invalid')
        manifest = _read_member(tar, f'{EXT}/manifest.json', 65536)
        try:
            extension = json.loads(manifest)
        except (ValueError, UnicodeDecodeError) as exc:
            raise ValueError('Bundled extension manifest is invalid JSON') from exc
        if (not isinstance(extension, dict) or extension.get('manifest_version') != 3
                or extension.get('name') != 'WebCom Ad Blocker'):
            raise ValueError('Bundled extension is not the expected Manifest V3 extension')
        referenced = set()
        for script in extension.get('content_scripts', []):
            if not isinstance(script, dict):
                raise ValueError('Invalid extension content_script entry')
            referenced.update(script.get('js', []))
            referenced.update(script.get('css', []))
        for rule in extension.get('declarative_net_request', {}).get('rule_resources', []):
            referenced.add(rule.get('path'))
        for rel in referenced:
            if not isinstance(rel, str) or f'{EXT}/{rel}' not in MANDATORY:
                raise ValueError('Unexpected extension resource reference')
            if f'{EXT}/{rel}' not in names:
                raise ValueError('Extension references a missing resource')
    with archive.open('rb') as source:
        archive_sha = hashlib.file_digest(source, 'sha256').hexdigest()
    return {
        'schema': 'webcom-linux-tarball-audit-v2',
        'product': 'WebCom v3',
        'version': '3.0.0',
        'archive_name': archive.name,
        'sha256': archive_sha,
        'bytes': archive.stat().st_size,
        'regular_files': regular,
        'uncompressed_bytes': total_bytes,
        'files_sha256': dict(sorted(file_hashes.items())),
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
    except (OSError, ValueError, tarfile.TarError, UnicodeError) as exc:
        parser.exit(1, f'WebCom Linux QA package audit FAILED: {exc}\n')
    output = json.dumps(report, indent=2, sort_keys=True) + '\n'
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(output, encoding='utf-8')
    print(output, end='')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
