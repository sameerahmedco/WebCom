#!/usr/bin/env python3
"""Validate the *packaged* Linux WebCom browser, not just a build-tree binary.

This is an unsigned QA release-candidate gate. It is not a public signing,
installer, Wayland-compatibility or representative browsing-performance gate.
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
import tarfile
import tempfile
from typing import Callable

SCRIPTS = Path(__file__).resolve().parent
SCHEMA = 'webcom-linux-release-candidate-v1'


def load_script(filename: str, name: str):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / filename)
    if spec is None or spec.loader is None:
        raise RuntimeError(f'Cannot load required validation module: {filename}')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


package_audit = load_script('test-package.py', 'webcom_candidate_package_audit')
native_smoke = load_script('test-native-acceptance.py', 'webcom_candidate_native_smoke')


def sha256_file(path: Path) -> str:
    with path.open('rb') as handle:
        return hashlib.file_digest(handle, 'sha256').hexdigest()


def read_audit_report(path: Path) -> dict:
    if not path.is_file() or path.stat().st_size > 100_000:
        raise ValueError('Previous package audit missing or unexpectedly large')
    try:
        report = json.loads(path.read_text(encoding='utf-8'))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError('Previous package audit is not valid JSON') from exc
    if not isinstance(report, dict):
        raise ValueError('Previous package audit must be a JSON object')
    return report


def extract_audited_payload(archive: Path, destination: Path,
                            expected_hashes: dict[str, str]) -> Path:
    """Extract only audited regular members, without tarfile.extractall()."""
    # Re-audit here rather than trusting a caller-supplied evidence file.
    package_audit.audit_archive(archive)
    with tarfile.open(archive, 'r:gz') as tar:
        for member in tar.getmembers():
            name = member.name.rstrip('/')
            if member.isdir():
                (destination / name).mkdir(mode=0o700, parents=True, exist_ok=True)
                continue
            if not member.isfile() or name not in package_audit.MANDATORY:
                raise ValueError('Unexpected archive payload during extraction')
            target = destination / name
            target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            source = tar.extractfile(member)
            if source is None:
                raise ValueError(f'Cannot extract {name}')
            with source, target.open('xb') as output:
                remaining = member.size
                while remaining:
                    block = source.read(min(1024 * 1024, remaining))
                    if not block:
                        raise ValueError(f'Truncated archive member: {name}')
                    output.write(block)
                    remaining -= len(block)
            target.chmod(0o755 if name == 'WebCom/webcom' else 0o644)
            if sha256_file(target) != expected_hashes.get(name):
                raise ValueError(f'Extracted member differs from first package audit: {name}')
    return destination / 'WebCom' / 'webcom'


def validate_smoke(evidence: dict, platform: str, budget: float, smoke_mode: str = "private") -> None:
    if not isinstance(evidence, dict):
        raise ValueError('Packaged native smoke evidence must be a JSON object')
    # Reuse the native runner's schema validator so a successful exit alone
    # cannot be misreported as real Qt DOM/JavaScript execution.
    native_smoke.parse_evidence('WEBCOM_ACCEPTANCE_JSON=' + json.dumps(evidence), platform, smoke_mode)
    if smoke_mode == 'private' and evidence.get('private_named_profile_storage_absent') is not True:
        raise ValueError('Packaged private smoke did not prove private storage isolation')
    if smoke_mode == 'normal' and evidence.get('normal_profile_storage_present') is not True:
        raise ValueError('Packaged normal smoke did not exercise disk-backed profile storage')
    if evidence.get('memory_budget_checked') is not True or evidence.get('memory_budget_passed') is not True:
        raise ValueError('Packaged native smoke did not satisfy the mandatory memory check')
    actual_budget = evidence.get('memory_budget_mib')
    if type(actual_budget) not in (int, float) or actual_budget != budget:
        raise ValueError('Packaged native smoke memory budget differs from requested gate')
    rss = evidence.get('sampled_peak_process_tree_rss_mib')
    if type(rss) not in (int, float) or rss <= 0 or rss > budget:
        raise ValueError('Packaged native smoke has no valid process-tree memory measurement')
    if evidence.get('steady_state_checked') is not True:
        raise ValueError('Packaged native smoke lacks sustained memory observation')
    count = evidence.get('rss_sample_count')
    seconds = evidence.get('memory_observation_seconds')
    if type(count) is not int or count < 12 or type(seconds) not in (int, float) or seconds < 3.5:
        raise ValueError('Packaged native smoke has insufficient RSS samples or observation time')
    renderer_count = evidence.get('webengine_renderer_sample_count')
    if (type(renderer_count) is not int or renderer_count != count or
            evidence.get('webengine_renderer_continuity_passed') is not True):
        raise ValueError('Packaged native smoke lacks continuous WebCom + Qt WebEngine renderer evidence')


def run_candidate(archive: Path, expected_binary: Path, audit_report: Path | None,
                  platform: str, timeout: float, memory_budget_mib: float,
                  smoke_runner: Callable | None = None,
                  smoke_mode: str = 'private') -> dict:
    """Produce one complete QA evidence document or fail; never approve public distribution."""
    if platform not in ('xcb', 'wayland'):
        raise ValueError('Unsupported Qt platform')
    if smoke_mode not in ('private', 'normal'):
        raise ValueError('Unsupported native profile mode')
    if timeout <= 0 or timeout > 300:
        raise ValueError('Native acceptance timeout must be in (0, 300] seconds')
    if not 0 < memory_budget_mib <= 65536:
        raise ValueError('Memory budget must be positive and bounded')
    if not expected_binary.is_file() or not stat.S_ISREG(expected_binary.stat().st_mode):
        raise ValueError('Expected native build binary is missing or not a regular file')

    audit = package_audit.audit_archive(archive)
    if audit_report is not None and read_audit_report(audit_report) != audit:
        raise ValueError('Previously saved package audit differs from current archive')
    expected_sha = sha256_file(expected_binary)
    packaged_sha = audit['files_sha256'].get('WebCom/webcom')
    if packaged_sha != expected_sha:
        raise ValueError('Packaged binary SHA-256 differs from the native build binary')

    with tempfile.TemporaryDirectory(prefix='webcom-candidate-') as tmp:
        unpacked_binary = extract_audited_payload(archive, Path(tmp), audit['files_sha256'])
        if sha256_file(archive) != audit['sha256']:
            raise ValueError('Archive changed between initial audit and extraction')
        if sha256_file(unpacked_binary) != expected_sha:
            raise ValueError('Extracted executable hash differs from approved package')
        run = smoke_runner if smoke_runner is not None else native_smoke.run_smoke
        if smoke_mode == 'normal':
            smoke = run(unpacked_binary, platform, timeout, memory_budget_mib, mode='normal')
        else:
            smoke = run(unpacked_binary, platform, timeout, memory_budget_mib)
        validate_smoke(smoke, platform, memory_budget_mib, smoke_mode)

    return {
        'schema': SCHEMA,
        'product': 'WebCom v3',
        'version': '3.0.0',
        'platform': 'linux-x86_64',
        'display_server': platform,
        'smoke_mode': smoke_mode,
        'package_sha256': audit['sha256'],
        'package_bytes': audit['bytes'],
        'package_binary_sha256': expected_sha,
        'package_files_sha256': audit['files_sha256'],
        'audit_schema': audit['schema'],
        'native_smoke': smoke,
        'status': 'passed',
        'distribution_status': 'unsigned-qa-only',
        'public_release_approved': False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive', required=True, type=Path, help='Exact audited Linux QA .tar.gz')
    parser.add_argument('--expected-binary', required=True, type=Path,
                        help='Native build-tree executable whose hash must equal the archive payload')
    parser.add_argument('--audit-report', type=Path, help='Previously emitted package audit, checked against a fresh audit')
    parser.add_argument('--platform', choices=['xcb', 'wayland'], default='xcb')
    parser.add_argument('--smoke-mode', choices=['private', 'normal'], default='private')
    parser.add_argument('--timeout', type=float, default=35.0)
    parser.add_argument('--memory-budget-mib', type=float, default=300.0,
                        help='Strict sampled process-tree smoke ceiling; default: 300 MiB')
    parser.add_argument('--report', type=Path, help='JSON QA evidence file; never a public-release approval')
    args = parser.parse_args()
    try:
        # Never retain a stale success artifact when the current gate fails.
        if args.report:
            args.report.unlink(missing_ok=True)
        report = run_candidate(args.archive.resolve(), args.expected_binary.resolve(),
                               args.audit_report.resolve() if args.audit_report else None,
                               args.platform, args.timeout, args.memory_budget_mib, smoke_mode=args.smoke_mode)
        output = json.dumps(report, indent=2, sort_keys=True) + '\n'
        if args.report:
            args.report.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=args.report.parent,
                                             prefix='.webcom-candidate-', delete=False) as writer:
                writer.write(output)
                temporary = Path(writer.name)
            try:
                os.replace(temporary, args.report)
            finally:
                temporary.unlink(missing_ok=True)
        print(output, end='')
        return 0
    except (OSError, ValueError, tarfile.TarError, RuntimeError) as exc:
        print(f'WebCom Linux packaged release-candidate QA FAILED: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
