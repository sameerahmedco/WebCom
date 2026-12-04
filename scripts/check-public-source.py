#!/usr/bin/env python3
"""Block accidental signing keys / local release configurations in public source.

This is an added source hygiene gate, not a guarantee against all secret leaks.
Run together with the exact source SHA index and human review before publication.
"""
from __future__ import annotations
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
SKIP_DIRS = {'.git', '__pycache__', '.build-validation', 'build', 'build-portable', 'build-release', 'dist', 'AppDir'}
SECRET_SUFFIXES = {'.pfx', '.p12', '.pem', '.key'}
SECRET_NAMES = {'release-config.json', 'release-config.local.json', '.env', '.env.local',
                'credentials.json', 'id_ed25519', 'id_rsa', 'id_ecdsa', 'id_dsa'}
# Detect embedded real private keys, even if someone accidentally saves one in .md.
SECRET_HEADER = re.compile(rb'-----BEGIN (?:(?:[A-Z]+ )?PRIVATE KEY|OPENSSH PRIVATE KEY)-----')


def inspect(root: Path) -> list[str]:
    violations = []
    for path in root.rglob('*'):
        rel = path.relative_to(root)
        if any(part in SKIP_DIRS for part in rel.parts[:-1]):
            continue
        if path.is_symlink():
            violations.append(f'Unexpected symlink: {rel}')
            continue
        if not path.is_file():
            continue
        if path.name.lower() in SECRET_NAMES or path.suffix.lower() in SECRET_SUFFIXES:
            violations.append(f'Private credential/key filename: {rel}')
            continue
        if path.stat().st_size > 1024 * 1024:
            continue
        try:
            contents = path.read_bytes()
        except OSError as exc:
            violations.append(f'Cannot inspect {rel}: {exc}')
            continue
        if SECRET_HEADER.search(contents):
            violations.append(f'Private key material found: {rel}')
    return sorted(violations)


def main() -> int:
    violations = inspect(ROOT)
    if violations:
        for violation in violations:
            print(f'WebCom public-source hygiene FAILED: {violation}', file=sys.stderr)
        return 1
    print('WebCom public-source key/credential hygiene preflight passed.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
