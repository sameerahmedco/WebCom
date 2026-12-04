#!/usr/bin/env python3
"""Reject QA/stale AppImages before operator-held Stable manifest signing.

This checks package identity and a *completed extracted AppImage audit*. It
cannot grant public-release approval, replace native QA, or authenticate a
manifest (the offline Ed25519 signing key does the last job).
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit


def validate_runtime_report(path: Path, platform: str, package_hash: str,
                            package_bytes: int, binary_hash: str, publisher_hash: str) -> None:
    """Require exact-package normal-profile native evidence on each display server.

    Evidence remains operator-supplied QA, not a cryptographic attestation.
    """
    if not path.is_file() or path.is_symlink() or path.stat().st_size > 128 * 1024:
        raise ValueError(f'Missing or unsafe {platform} native AppImage runtime evidence')
    try:
        evidence = json.loads(path.read_text(encoding='utf-8'))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(f'Malformed {platform} native AppImage runtime evidence') from exc
    if not isinstance(evidence, dict):
        raise ValueError(f'Native {platform} evidence must be an object')
    required = {
        'schema': 'webcom-linux-appimage-runtime-v1', 'product': 'WebCom v3',
        'version': '3.0.0', 'status': 'passed', 'display_server': platform,
        'smoke_mode': 'normal', 'appimage_sha256': package_hash,
        'appimage_bytes': package_bytes, 'package_binary_sha256': binary_hash,
        'publisher_key_sha256': publisher_hash,
        'public_release_approved': False, 'distribution_status': 'unapproved-candidate',
    }
    for key, expected in required.items():
        if evidence.get(key) != expected or type(evidence.get(key)) is not type(expected):
            raise ValueError(f'{platform} runtime evidence does not match {key}')
    smoke = evidence.get('native_smoke')
    if not isinstance(smoke, dict):
        raise ValueError(f'{platform} runtime evidence has no native Qt smoke proof')
    proof = {
        'schema': 'webcom-linux-native-smoke-v1', 'product': 'WebCom v3',
        'version': '3.0.0', 'engine': 'Qt WebEngine', 'platform': platform,
        'status': 'passed', 'profile_mode': 'normal', 'private_profile': False,
        'tab_count': 1, 'dom_javascript': True,
        'normal_profile_storage_present': True, 'memory_budget_checked': True,
        'memory_budget_passed': True,
    }
    for key, expected in proof.items():
        if smoke.get(key) != expected or type(smoke.get(key)) is not type(expected):
            raise ValueError(f'{platform} native smoke does not satisfy {key}')
    if type(smoke.get('pid')) is not int or smoke['pid'] <= 0:
        raise ValueError(f'{platform} runtime proof lacks a valid process ID')
    budget = smoke.get('memory_budget_mib')
    rss = smoke.get('sampled_peak_process_tree_rss_mib')
    if (type(budget) not in (float, int) or not 0 < budget <= 300 or
            type(rss) not in (float, int) or not 0 < rss <= budget):
        raise ValueError(f'{platform} runtime proof exceeds the 300 MiB memory ceiling')
    count = smoke.get('rss_sample_count')
    duration = smoke.get('memory_observation_seconds')
    if (smoke.get('steady_state_checked') is not True or type(count) is not int or count < 12 or
            type(duration) not in (float, int) or duration < 3.5):
        raise ValueError(f'{platform} runtime proof lacks sustained one-tab memory sampling')
    if (type(smoke.get('webengine_renderer_sample_count')) is not int or
            smoke['webengine_renderer_sample_count'] != count or
            smoke.get('webengine_renderer_continuity_passed') is not True):
        raise ValueError(f'{platform} runtime proof lacks continuous Qt WebEngine renderer evidence')


def verify(package: Path, audit_path: Path, download_url: str,
           x11_report: Path, wayland_report: Path,
           expected_pinned_public_key: str) -> dict:
    if (not package.is_file() or package.is_symlink() or not package.name.endswith('.AppImage')
            or package.name.endswith('-QA.AppImage')):
        raise ValueError('Stable signing requires the audited non-QA AppImage')
    parsed = urlsplit(download_url)
    if (parsed.scheme != 'https' or not parsed.hostname or parsed.username or parsed.password
            or parsed.fragment or not parsed.path.endswith('.AppImage')
            or parsed.path.endswith('-QA.AppImage')
            or any(ord(c) <= 0x20 or ord(c) == 0x7f for c in download_url)):
        raise ValueError('Stable signing requires an HTTPS non-QA AppImage URL')
    if not audit_path.is_file() or audit_path.is_symlink() or audit_path.stat().st_size > 65536:
        raise ValueError('AppImage audit report is missing or unsafe')
    report = json.loads(audit_path.read_text(encoding='utf-8'))
    if (not isinstance(report, dict) or report.get('schema') != 'webcom-linux-appimage-audit-v1'
            or report.get('product') != 'WebCom v3' or report.get('version') != '3.0.0'
            or report.get('payload_check') != 'passed'
            or report.get('payload_extracted_from_appimage') is not True
            or report.get('production_update_configured') is not True
            or report.get('qt_webengine_runtime') != 'present'
            or report.get('x11_plugin') is not True or report.get('wayland_plugin') is not True
            or report.get('public_release_approved') is not False):
        raise ValueError('AppImage audit does not establish a complete production-configured payload')
    if not re.fullmatch('[a-f0-9]{64}', str(report.get('binary_sha256', ''))):
        raise ValueError('AppImage audit is missing executable identity')
    if not re.fullmatch('[a-f0-9]{64}', str(report.get('publisher_key_sha256', ''))):
        raise ValueError('AppImage audit is missing the pinned update key identity')
    if not re.fullmatch(r'[a-fA-F0-9]{64}', expected_pinned_public_key):
        raise ValueError('Stable signing requires a 32-byte publisher Ed25519 public key pin')
    expected_key_hash = hashlib.sha256(bytes.fromhex(expected_pinned_public_key)).hexdigest()
    if report['publisher_key_sha256'] != expected_key_hash:
        raise ValueError('AppImage compiled publisher key does not match Stable signing key')
    with package.open('rb') as handle:
        package_hash = hashlib.file_digest(handle, 'sha256').hexdigest()
    if report.get('appimage_sha256') != package_hash or report.get('appimage_bytes') != package.stat().st_size:
        raise ValueError('AppImage was replaced or modified after release candidate audit')
    for platform, report_path in (('xcb', x11_report), ('wayland', wayland_report)):
        validate_runtime_report(report_path, platform, package_hash, package.stat().st_size,
                                report['binary_sha256'], report['publisher_key_sha256'])
    return {'appimage_sha256': package_hash, 'bytes': package.stat().st_size,
            'audit_passed': True, 'x11_runtime_passed': True, 'wayland_runtime_passed': True,
            'native_release_approval': 'not asserted'}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--appimage', type=Path, required=True)
    parser.add_argument('--audit-report', type=Path, required=True)
    parser.add_argument('--url', required=True)
    parser.add_argument('--x11-runtime-report', required=True, type=Path)
    parser.add_argument('--wayland-runtime-report', required=True, type=Path)
    parser.add_argument('--expected-pinned-public-key', required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(verify(args.appimage, args.audit_report, args.url,
                                args.x11_runtime_report, args.wayland_runtime_report,
                                args.expected_pinned_public_key), sort_keys=True))
    except (OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
        print(f'WebCom Linux Stable input verification FAILED: {exc}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
