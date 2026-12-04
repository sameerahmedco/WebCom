#!/usr/bin/env python3
"""Fail-closed native X11/Wayland QA of the *exact* candidate Linux AppImage.

Before a WebCom v3 Linux Stable manifest may be signed, run this on the real
AppImage under both X11 and Wayland. Audits extracted contents afresh and binds
its normal-profile DOM + memory evidence to that immutable package digest.
This is evidence collection, NOT a binary release approval or security review.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import stat
import sys
import tempfile
from typing import Callable

SCRIPTS = Path(__file__).resolve().parent
SCHEMA = 'webcom-linux-appimage-runtime-v1'


def load_script(filename: str, module_name: str):
    spec = importlib.util.spec_from_file_location(module_name, SCRIPTS / filename)
    if spec is None or spec.loader is None:
        raise RuntimeError(f'Missing WebCom validation component: {filename}')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


appimage_audit = load_script('audit-appimage.py', 'webcom_appimage_runtime_audit')
package_gate = load_script('test-release-candidate.py', 'webcom_appimage_runtime_candidate')
smoke_runner_module = load_script('test-native-acceptance.py', 'webcom_appimage_runtime_native')


def digest(path: Path) -> str:
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def read_audit(path: Path) -> dict:
    if not path.is_file() or path.is_symlink() or path.stat().st_size > 65536:
        raise ValueError('AppImage audit file is missing or unsafe')
    try:
        value = json.loads(path.read_text(encoding='utf-8'))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError('AppImage audit file is malformed') from exc
    if not isinstance(value, dict):
        raise ValueError('AppImage audit must be a JSON object')
    return value


def run_candidate(appimage: Path, expected_binary: Path, source_root: Path,
                  cmake_cache: Path, audit_report: Path, platform: str,
                  timeout: float = 45.0, memory_budget_mib: float = 300.0,
                  *, audit_runner: Callable | None = None,
                  smoke_runner: Callable | None = None) -> dict:
    if platform not in ('xcb', 'wayland'):
        raise ValueError('Native display must be either xcb or wayland')
    if not 0 < timeout <= 300 or not 0 < memory_budget_mib <= 65536:
        raise ValueError('Invalid native smoke time or memory budget')
    if (not appimage.is_file() or appimage.is_symlink() or not appimage.name.endswith('.AppImage')
            or appimage.name.endswith('-QA.AppImage') or not os.access(appimage, os.X_OK)):
        raise ValueError('Native release QA requires an executable non-QA AppImage')
    if (not expected_binary.is_file() or expected_binary.is_symlink()
            or not stat.S_ISREG(expected_binary.stat().st_mode)):
        raise ValueError('Native release QA requires an exact regular build-tree executable')
    original_hash = digest(appimage)
    audit_function = audit_runner or appimage_audit.audit_appimage
    fresh_audit = audit_function(appimage, expected_binary, source_root, cmake_cache, True)
    if fresh_audit != read_audit(audit_report):
        raise ValueError('Re-extracted AppImage audit differs from reviewed audit report')
    if (fresh_audit.get('appimage_sha256') != original_hash or
            fresh_audit.get('appimage_bytes') != appimage.stat().st_size or
            fresh_audit.get('binary_sha256') != digest(expected_binary) or
            fresh_audit.get('production_update_configured') is not True or
            fresh_audit.get('payload_extracted_from_appimage') is not True or
            fresh_audit.get('public_release_approved') is not False):
        raise ValueError('Candidate identity or production update configuration is invalid')
    runner = smoke_runner or smoke_runner_module.run_smoke
    smoke = runner(appimage, platform, timeout, memory_budget_mib, mode='normal')
    package_gate.validate_smoke(smoke, platform, memory_budget_mib, smoke_mode='normal')
    if digest(appimage) != original_hash:
        raise ValueError('AppImage changed during native execution')
    return {
        'schema': SCHEMA,
        'product': 'WebCom v3',
        'version': '3.0.0',
        'display_server': platform,
        'smoke_mode': 'normal',
        'appimage_sha256': original_hash,
        'appimage_bytes': fresh_audit['appimage_bytes'],
        'package_binary_sha256': fresh_audit['binary_sha256'],
        'publisher_key_sha256': fresh_audit['publisher_key_sha256'],
        'native_smoke': smoke,
        'status': 'passed',
        'distribution_status': 'unapproved-candidate',
        'public_release_approved': False,
    }


def atomic_json(path: Path, document: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile('w', encoding='utf-8', dir=path.parent,
                                     prefix='.webcom-native-', delete=False) as writer:
        temporary = Path(writer.name)
        json.dump(document, writer, indent=2, sort_keys=True)
        writer.write('\n')
        writer.flush()
        os.fsync(writer.fileno())
    try:
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--appimage', type=Path, required=True)
    parser.add_argument('--expected-binary', type=Path, required=True)
    parser.add_argument('--source-root', type=Path, default=SCRIPTS.parent)
    parser.add_argument('--cmake-cache', type=Path, required=True)
    parser.add_argument('--audit-report', type=Path, required=True)
    parser.add_argument('--platform', choices=('xcb', 'wayland'), required=True)
    parser.add_argument('--timeout', type=float, default=45.0)
    parser.add_argument('--memory-budget-mib', type=float, default=300.0)
    parser.add_argument('--report', type=Path, required=True)
    args = parser.parse_args()
    # Remove stale success evidence even if native Qt, FUSE or the audit fails.
    args.report.unlink(missing_ok=True)
    try:
        result = run_candidate(args.appimage, args.expected_binary,
                               args.source_root.resolve(), args.cmake_cache,
                               args.audit_report, args.platform, args.timeout,
                               args.memory_budget_mib)
        atomic_json(args.report, result)
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0
    except (OSError, ValueError, RuntimeError) as exc:
        print(f'WebCom AppImage native QA FAILED: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
