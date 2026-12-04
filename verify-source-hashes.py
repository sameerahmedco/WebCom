#!/usr/bin/env python3
"""Verify or regenerate WebCom's unsigned, exact source-file SHA-256 index.

This is an integrity/completeness check, NOT a publisher signature. To trust a
source distribution, verify its archive digest against an authenticated release.
"""
from __future__ import annotations
import argparse
import hashlib
from pathlib import Path, PurePosixPath
import re
import sys

INDEX = 'SOURCE-HASHES.sha256'
SKIP_DIRS = {'.git', '__pycache__', '.build-validation', 'build', 'build-portable',
             'build-release', 'dist', 'AppDir'}
LINE = re.compile(r'^([0-9a-f]{64})  \./([^\n\r]+)$')


def all_source_files(root: Path) -> dict[str, Path]:
    found = {}
    for file in root.rglob('*'):
        rel = file.relative_to(root)
        if any(part in SKIP_DIRS for part in rel.parts[:-1]):
            continue
        if file.is_symlink():
            raise ValueError(f'Symlink found in source tree: {rel}')
        if not file.is_file() or rel.as_posix() == INDEX:
            continue
        found[rel.as_posix()] = file
    return found


def index_text(root: Path) -> str:
    return ''.join(f'{hashlib.sha256(path.read_bytes()).hexdigest()}  ./{name}\n'
                   for name, path in sorted(all_source_files(root).items()))


def verify(root: Path) -> int:
    content = (root / INDEX).read_text(encoding='utf-8')
    expected = {}
    for i, line in enumerate(content.splitlines(), 1):
        match = LINE.fullmatch(line)
        if not match:
            raise ValueError(f'Malformed SHA-256 index line {i}')
        digest, name = match.groups()
        parts = PurePosixPath(name).parts
        if (not name or name.startswith('/') or parts != tuple(name.split('/'))
                or any(part in ('', '.', '..') for part in parts)
                or name == INDEX):
            raise ValueError(f'Unsafe source index path: {name!r}')
        if name in expected:
            raise ValueError(f'Duplicate source index path: {name}')
        expected[name] = digest
    files = all_source_files(root)
    missing = sorted(files.keys() - expected.keys())
    extra = sorted(expected.keys() - files.keys())
    wrong = sorted(name for name in files.keys() & expected.keys()
                   if hashlib.sha256(files[name].read_bytes()).hexdigest() != expected[name])
    if missing or extra or wrong:
        raise ValueError(f'Source hash index mismatch: {len(missing)} unindexed, '
                         f'{len(extra)} missing, {len(wrong)} modified; '
                         f'examples={((missing + extra + wrong)[:7])}')
    return len(expected)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument('--write', action='store_true',
                        help='Regenerate an UNSIGNED index after intentional edits')
    args = parser.parse_args()
    try:
        root = args.root.resolve()
        if args.write:
            data = index_text(root)
            (root / INDEX).write_text(data, encoding='utf-8')
        count = verify(root)
    except (OSError, ValueError) as exc:
        print(f'WebCom source-index FAILED: {exc}', file=sys.stderr)
        return 1
    print(f'WebCom source hash index verified: {count}/{count} files.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
