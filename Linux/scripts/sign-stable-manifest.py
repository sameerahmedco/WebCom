#!/usr/bin/env python3
"""Sign an exact Linux Stable manifest with an operator-held Ed25519 private key.

Creates <manifest>.sig as 128 lowercase hex characters plus a newline. The
private signing key must stay OUTSIDE the source repository / release package.
Public builds embed only the matching 32-byte Ed25519 public key.
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

SPKI_PREFIX = bytes.fromhex('302a300506032b6570032100')
ROOT = Path(__file__).resolve().parents[2]


def run_openssl(*args: str) -> bytes:
    result = subprocess.run(['openssl', *args], stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, check=False, timeout=20)
    if result.returncode:
        raise ValueError(f'OpenSSL operation failed ({args[0]}): {result.stderr.decode(errors="replace")[:200]}')
    return result.stdout


def public_hex(private_key: Path) -> str:
    der = run_openssl('pkey', '-in', str(private_key), '-pubout', '-outform', 'DER')
    if len(der) != 44 or not der.startswith(SPKI_PREFIX):
        raise ValueError('Signing key must be an Ed25519 private key')
    return der[len(SPKI_PREFIX):].hex()


def sign_manifest(manifest: Path, private_key: Path, expected_public_hex: str,
                  output: Path) -> str:
    if not re.fullmatch(r'[0-9a-fA-F]{64}', expected_public_hex):
        raise ValueError('Expected pinned Ed25519 public key must be exactly 64 hex characters')
    if not private_key.is_file() or private_key.is_symlink():
        raise ValueError('Signing key is missing or a symlink')
    if private_key.resolve().is_relative_to(ROOT):
        raise ValueError('Private signing key must not reside inside the WebCom source repository')
    if public_hex(private_key) != expected_public_hex.lower():
        raise ValueError('The private signer does not match the pinned public key')
    if not manifest.is_file() or manifest.is_symlink():
        raise ValueError('Manifest is missing or a symlink')
    body = manifest.read_bytes()
    if not body or len(body) > 128 * 1024 or not body.startswith(b'WEBCOM_LINUX_RELEASE\t1\n'):
        raise ValueError('Manifest is missing or has invalid size/identity')
    if not body.endswith(b'\n') or b'\r' in body or b'\x00' in body:
        raise ValueError('Stable manifest must be LF-terminated UTF-8 text')
    sig = run_openssl('pkeyutl', '-sign', '-rawin', '-inkey', str(private_key), '-in', str(manifest))
    if len(sig) != 64:
        raise ValueError('Ed25519 signer returned an unexpected signature size')
    # Write signature atomically; never leave an older signature on failure.
    output.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix='.webcom-signed-', dir=output.parent)
    try:
        with os.fdopen(fd, 'w', encoding='ascii', newline='\n') as handle:
            handle.write(sig.hex() + '\n')
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(tmp, 0o644)
        os.replace(tmp, output)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    return sig.hex()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--private-key', type=Path, required=True)
    parser.add_argument('--expected-public-key', required=True)
    parser.add_argument('--signature', type=Path, required=True)
    args = parser.parse_args()
    try:
        sign_manifest(args.manifest, args.private_key, args.expected_public_key, args.signature)
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        args.signature.unlink(missing_ok=True)
        print(f'WebCom Stable manifest signing FAILED: {exc}', file=sys.stderr)
        return 1
    print(f'Signed manifest: {args.signature} (Ed25519, detached hex)')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
