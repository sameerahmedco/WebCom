#!/usr/bin/env python3
"""Independently reconcile native CI artifacts for WebCom v3.

This is a fail-closed *unsigned QA* gate, not a code-signing certificate,
security review, public release authorization, or proof of provenance. The
native Windows and Linux workflows must run on real OS/Qt/WebView2 hosts.
"""
from __future__ import annotations

import argparse
from datetime import datetime
import hashlib
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import sys
import tempfile
import tarfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
HASH = re.compile(r'^[a-f0-9]{64}$')
MAX_JSON = 5 * 1024 * 1024


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def regular_file(path: Path, limit: int | None = None) -> Path:
    require(path.is_file() and not path.is_symlink(), f'Missing or unsafe file: {path}')
    if limit is not None:
        require(0 < path.stat().st_size <= limit, f'Missing/oversized file: {path}')
    return path


def locate(directory: Path, basename: str) -> Path:
    require(directory.is_dir() and not directory.is_symlink(), f'Missing artifact directory: {directory}')
    matches = [path for path in directory.rglob(basename) if path.name == basename]
    require(len(matches) == 1, f'Expected exactly one {basename} in {directory}, found {len(matches)}')
    path = matches[0]
    require(path.resolve().is_relative_to(directory.resolve()), f'Artifact escapes directory: {path}')
    return regular_file(path)


def read_json(path: Path) -> dict:
    regular_file(path, MAX_JSON)
    try:
        data = json.loads(path.read_text(encoding='utf-8-sig'))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(f'Malformed JSON: {path.name}') from exc
    require(isinstance(data, dict), f'JSON evidence must be an object: {path.name}')
    return data


def digest(path: Path) -> str:
    with regular_file(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def is_hash(value: object) -> bool:
    return isinstance(value, str) and HASH.fullmatch(value) is not None


def numeric(value: object) -> bool:
    return type(value) in (int, float) and value == value


def time_stamp(value: object) -> datetime:
    require(isinstance(value, str), 'Missing timestamp in memory sample')
    try:
        parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
    except ValueError as exc:
        raise ValueError('Invalid memory sample timestamp') from exc
    require(parsed.tzinfo is not None, 'Memory sample timestamp must be timezone aware')
    return parsed


def validate_windows(acceptance: dict, memory: dict, archive: Path) -> dict:
    require(acceptance.get('schema') == 'webcom-windows-acceptance-v1', 'Windows acceptance schema mismatch')
    require(acceptance.get('version') == '3.0.0' and acceptance.get('architecture') == 'x64', 'Wrong Windows product/version/architecture')
    require(acceptance.get('configuration') == 'Release', 'Windows native build is not Release configuration')
    require(type(acceptance.get('compilerWarningCount')) is int and acceptance['compilerWarningCount'] == 0,
            'Windows native build contains warnings or missing warning evidence')
    executable = acceptance.get('executable', {})
    require(isinstance(executable, dict) and is_hash(executable.get('sha256')),
            'Windows executable SHA-256 evidence missing')
    require(numeric(executable.get('bytes')) and executable['bytes'] > 0, 'Windows executable size missing')
    require(executable.get('productVersion') in ('3.0.0', '3.0.0.0') and
            executable.get('fileVersion') in ('3.0.0', '3.0.0.0'), 'Windows executable version mismatch')
    require(acceptance.get('blocker', {}).get('manifestVersion') == 3 and
            acceptance.get('blocker', {}).get('packaged') is True,
            'Windows bundled blocker validation missing')
    ui = acceptance.get('nativeUiReplay', {})
    require(ui.get('skipped') is False and type(ui.get('exitCode')) is int and ui['exitCode'] == 0,
            'Windows native UI replay did not pass')
    smoke = acceptance.get('runtimeSmoke', {})
    require(smoke.get('skipped') is False and smoke.get('windowReady') is True and
            smoke.get('domJavascriptVerified') is True and
            type(smoke.get('webViewProcessCount')) is int and smoke['webViewProcessCount'] >= 1,
            'Windows browser/WebView2 DOM and JavaScript runtime smoke did not pass')
    require(memory.get('schema') == 'webcom-memory-report-v1' and memory.get('scenario') == 'one-tab',
            'Windows memory report is not a one-tab measurement')
    require(memory.get('requireWebViewProcess') is True and memory.get('budgetExceeded') is False,
            'Windows memory report skipped WebView2 or exceeded the budget')
    require(isinstance(memory.get('budgets'), dict) and memory['budgets'].get('workingSetMiB') == 300,
            'Windows memory threshold must be exactly 300 MiB')
    samples = memory.get('samples', [])
    require(type(memory.get('sampleCount')) is int and memory['sampleCount'] >= 10 and
            isinstance(samples, list) and len(samples) == memory['sampleCount'],
            'Windows native memory evidence requires at least ten complete samples')
    roots = set()
    moments = []
    peak = 0.0
    for entry in samples:
        require(isinstance(entry, dict) and entry.get('Scenario') == 'one-tab',
                'Windows memory samples have the wrong scenario')
        require(type(entry.get('WebViewProcessCount')) is int and entry['WebViewProcessCount'] >= 1 and
                type(entry.get('ProcessCount')) is int and entry['ProcessCount'] >= 2,
                'Windows browser or WebView2 renderer vanished during memory sampling')
        rss = entry.get('WorkingSetMiB')
        require(numeric(rss) and 0 < rss <= 300 and
                numeric(entry.get('HostWorkingSetMiB')) and entry['HostWorkingSetMiB'] > 0 and
                numeric(entry.get('WebViewWorkingSetMiB')) and entry['WebViewWorkingSetMiB'] > 0 and
                entry.get('BudgetExceeded') is False,
                'Windows memory sample is empty, incomplete, or exceeds 300 MiB')
        peak = max(peak, rss)
        root_id = entry.get('RootProcessIds', '')
        require(isinstance(root_id, str) and re.fullmatch(r'[1-9][0-9]*', root_id) is not None,
                'Windows one-tab memory sample must identify exactly one host process')
        roots.add(root_id)
        moments.append(time_stamp(entry.get('Timestamp')))
    require(len(roots) == 1 and all(a < b for a, b in zip(moments, moments[1:])),
            'Windows host identity or sample ordering changed')
    require((moments[-1] - moments[0]).total_seconds() >= 12,
            'Windows memory observations are too brief')
    require(isinstance(memory.get('workingSetMiB'), dict) and
            numeric(memory['workingSetMiB'].get('peak')) and
            abs(memory['workingSetMiB']['peak'] - peak) <= 0.1,
            'Windows peak RSS summary differs from sample data')
    integrity = acceptance.get('packageIntegrity')
    require(isinstance(integrity, dict), 'Windows critical-package hashes missing')
    loader_sha = integrity.get('webView2LoaderSha256')
    ui_sha = integrity.get('uiReplaySha256')
    blocker_sha = integrity.get('blockerFilesSha256')
    blocker_names = ('manifest.json', 'network-rules.json', 'site-config.js',
                     'web-ads.css', 'youtube.css', 'youtube-player.js')
    require(is_hash(loader_sha) and is_hash(ui_sha) and
            isinstance(blocker_sha, dict) and set(blocker_sha) == set(blocker_names) and
            all(is_hash(value) for value in blocker_sha.values()),
            'Windows loader, UI replay or ad-blocker SHA-256 evidence incomplete')
    critical = {
        'WebCom/WebCom.exe': executable['sha256'],
        'WebCom/WebView2Loader.dll': loader_sha,
        'WebCom/WebCom-ui-tests.exe': ui_sha,
    }
    critical.update({f'WebCom/extensions/webcom-ad-blocker/{name}': blocker_sha[name]
                     for name in blocker_names})
    regular_file(archive, 1024 * 1024 * 1024)
    with zipfile.ZipFile(archive) as packed:
        entries = packed.infolist()
        require(0 < len(entries) < 10000, 'Windows ZIP has too many entries')
        seen = set()
        extracted_bytes = 0
        canonical = {}
        # Windows filenames are case-insensitive; ZIP records are not. A source
        # file must not be able to masquerade as the verified executable.
        reserved = {'con', 'prn', 'aux', 'nul', *(f'com{i}' for i in range(1, 10)),
                    *(f'lpt{i}' for i in range(1, 10))}
        for member in entries:
            name = member.filename
            require(name and len(name) < 250 and name.startswith('WebCom/') and
                    not name.startswith('WebCom//') and '\\' not in name and
                    not name.startswith('/') and not (member.flag_bits & 1),
                    'Unsafe Windows package ZIP entry')
            is_dir = name.endswith('/')
            parts = name.rstrip('/').split('/')
            require(parts[0] == 'WebCom' and all(part and part not in ('.', '..') and
                    part.rstrip(' .') == part and ':' not in part and
                    not any(ord(char) < 32 for char in part) and
                    part.split('.')[0].casefold() not in reserved for part in parts),
                    'Unsafe Windows package path')
            if member.create_system == 3:
                mode = member.external_attr >> 16
                require(not stat.S_ISLNK(mode) and
                        not (stat.S_IFMT(mode) not in (0, stat.S_IFDIR, stat.S_IFREG)),
                        'Windows package must not contain links or device files')
            key = name.rstrip('/').casefold()
            require(key not in seen, 'Duplicate Windows case-insensitive ZIP entry')
            seen.add(key)
            if is_dir:
                require(member.file_size == 0, 'Windows ZIP directory contains file data')
                continue
            require(member.file_size <= 256 * 1024 * 1024,
                    'Oversized Windows ZIP member')
            extracted_bytes += member.file_size
            require(extracted_bytes <= 768 * 1024 * 1024,
                    'Windows ZIP extracted content exceeds safety limit')
            canonical[name] = member
        require(set(critical).issubset(canonical), 'Windows portable ZIP is missing critical runtime assets')
        for name, expected_sha in critical.items():
            member = canonical[name]
            if name == 'WebCom/WebCom.exe':
                require(member.file_size == executable['bytes'],
                        'Windows executable size differs from native acceptance evidence')
            sha = hashlib.sha256()
            with packed.open(member) as stream:
                first = stream.read(2)
                if name in ('WebCom/WebCom.exe', 'WebCom/WebCom-ui-tests.exe'):
                    require(first == b'MZ', f'Windows executable {name} is not a PE file')
                sha.update(first)
                for block in iter(lambda: stream.read(1024 * 1024), b''):
                    sha.update(block)
            require(sha.hexdigest() == expected_sha,
                    f'Windows package critical file hash differs from acceptance evidence: {name}')
        # Refuse to mark a package as QA-passed if a late build step included
        # a private key or credentials in any bundled documentation or asset.
        unsafe_suffixes = ('.pfx', '.p12', '.p8', '.pem', '.key', '.kdbx', '.env')
        for name in canonical:
            require(not name.casefold().endswith(unsafe_suffixes),
                    'Windows portable ZIP includes an unsafe secret-like file')
        # Build.ps1 publishes only specific root-level deliverables, documentation,
        # and the six bundled blocker files. An unexpected DLL/script in an
        # extracted browser directory can be a code-loading or support risk.
        allowed_root_files = {
            'WebCom.exe', 'WebView2Loader.dll', 'WebCom-ui-tests.exe',
            'LICENSE-WebView2.txt', 'NOTICE-WebView2.txt',
            'webcom.ico', 'webcom-icon.png',
            'README.md', 'HOW_TO_BUILD.md', 'BUILDING.md', 'START-HERE.txt',
            'SECURITY.md', 'PRIVACY.md', 'CONTRIBUTING.md',
            'THIRD-PARTY-NOTICES.md', 'run.cmd', 'Test-UI.cmd',
            'Measure-WebComMemory.ps1', 'Open-RuntimeDownload.ps1',
            'Test-WindowsAcceptance.ps1',
        }
        for name in canonical:
            parts = name.split('/')
            if len(parts) == 2:
                allowed = parts[1] in allowed_root_files
            elif parts[1] == 'docs' and len(parts) == 3:
                allowed = parts[2].casefold().endswith(('.md', '.txt', '.json', '.sha256'))
            elif parts[1] == 'extensions':
                allowed = name in critical
            else:
                allowed = False
            require(allowed, f'Unexpected file in Windows portable release: {name}')
    return {'platform': 'windows-x64', 'executable_sha256': executable['sha256'],
            'zip_sha256': digest(archive), 'memory_peak_mib': round(peak, 2),
            'memory_samples': len(samples), 'native_qa': 'passed'}


def validate_linux(x11: dict, wayland: dict, audit: dict, archive: Path, *, audit_runner=None) -> dict:
    spec = importlib.util.spec_from_file_location('webcom_tar_audit', ROOT/'Linux/scripts/test-package.py')
    require(spec is not None and spec.loader is not None, 'Linux package audit module unavailable')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    fresh = (audit_runner or module.audit_archive)(archive)
    require(audit == fresh, 'Linux tarball audit report differs from independently audited package')
    hashes = set()
    binaries = set()
    for platform, item in [('xcb', x11), ('wayland', wayland)]:
        require(item.get('schema') == 'webcom-linux-release-candidate-v1' and
                item.get('product') == 'WebCom v3' and item.get('version') == '3.0.0',
                f'Invalid Linux {platform} package evidence identity')
        require(item.get('platform') == 'linux-x86_64' and item.get('display_server') == platform and
                item.get('smoke_mode') == 'normal' and item.get('status') == 'passed' and
                item.get('distribution_status') == 'unsigned-qa-only' and
                item.get('public_release_approved') is False,
                f'Linux {platform} native QA has incorrect scope or status')
        require(item.get('package_sha256') == fresh['sha256'] and
                item.get('package_bytes') == fresh['bytes'] and
                item.get('package_binary_sha256') == fresh['files_sha256']['WebCom/webcom'] and
                item.get('package_files_sha256') == fresh['files_sha256'],
                f'Linux {platform} report is not bound to the exact QA package')
        smoke = item.get('native_smoke', {})
        require(smoke.get('schema') == 'webcom-linux-native-smoke-v1' and
                smoke.get('version') == '3.0.0' and smoke.get('engine') == 'Qt WebEngine' and
                smoke.get('platform') == platform and smoke.get('profile_mode') == 'normal' and
                smoke.get('private_profile') is False and smoke.get('dom_javascript') is True and
                smoke.get('tab_count') == 1 and smoke.get('status') == 'passed' and
                smoke.get('normal_profile_storage_present') is True,
                f'Linux {platform} real DOM/normal-profile evidence missing')
        require(smoke.get('memory_budget_checked') is True and smoke.get('memory_budget_passed') is True and
                smoke.get('memory_budget_mib') == 300 and smoke.get('steady_state_checked') is True and
                smoke.get('webengine_renderer_continuity_passed') is True,
                f'Linux {platform} sustained memory/renderer gate not passed')
        count = smoke.get('rss_sample_count')
        require(type(count) is int and count >= 12 and smoke.get('webengine_renderer_sample_count') == count and
                numeric(smoke.get('memory_observation_seconds')) and smoke['memory_observation_seconds'] >= 3.5 and
                numeric(smoke.get('sampled_peak_process_tree_rss_mib')) and
                0 < smoke['sampled_peak_process_tree_rss_mib'] <= 300,
                f'Linux {platform} native RSS evidence missing or out of range')
        hashes.add(item['package_sha256'])
        binaries.add(item['package_binary_sha256'])
    require(len(hashes) == 1 and len(binaries) == 1,
            'Linux X11 and Wayland ran different packages')
    return {'platform': 'linux-x86_64', 'tarball_sha256': fresh['sha256'],
            'executable_sha256': fresh['files_sha256']['WebCom/webcom'],
            'x11_peak_mib': x11['native_smoke']['sampled_peak_process_tree_rss_mib'],
            'wayland_peak_mib': wayland['native_smoke']['sampled_peak_process_tree_rss_mib'],
            'native_qa': 'passed', 'distribution': 'unsigned-qa-only'}


def evaluate(windows_dir: Path, linux_dir: Path, windows_package_dir: Path) -> dict:
    checks = {}
    blockers = []
    try:
        checks['windows'] = validate_windows(read_json(locate(windows_dir, 'windows-acceptance.json')),
                                             read_json(locate(windows_dir, 'memory-one-tab.json')),
                                             locate(windows_package_dir, 'WebCom-v3-Windows-x64.zip'))
    except (ValueError, OSError, zipfile.BadZipFile) as exc:
        blockers.append(f'Windows native QA: {exc}')
    try:
        checks['linux'] = validate_linux(read_json(locate(linux_dir, 'native-release-candidate-x11.json')),
                                         read_json(locate(linux_dir, 'native-release-candidate-wayland.json')),
                                         read_json(locate(linux_dir, 'linux-tarball-audit.json')),
                                         locate(linux_dir, 'WebCom-v3-Linux-x86_64.tar.gz'))
    except (ValueError, OSError, tarfile.TarError) as exc:
        blockers.append(f'Linux X11/Wayland native QA: {exc}')
    return {'schema': 'webcom-native-ci-qa-summary-v1', 'product': 'WebCom v3', 'version': '3.0.0',
            'native_qa_passed': not blockers, 'checks': checks, 'blockers': blockers,
            'public_release_approved': False, 'signatures_verified': False,
            'note': ('This report reconciles unsigned native CI QA only. Public distribution still requires '
                     'signed installers/updaters, manual install/upgrade acceptance, approved license and '
                     'public URLs. CI artifacts alone do not prove publisher authenticity.')}


def atomic_report(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile('w', encoding='utf-8', dir=path.parent,
                                     prefix='.webcom-qa-', delete=False) as out:
        temp = Path(out.name)
        json.dump(data, out, indent=2, sort_keys=True)
        out.write('\n')
        out.flush()
        os.fsync(out.fileno())
    try:
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--windows-dir', type=Path, required=True)
    p.add_argument('--windows-package-dir', type=Path, required=True)
    p.add_argument('--linux-dir', type=Path, required=True)
    p.add_argument('--report', type=Path, required=True)
    args = p.parse_args()
    result = evaluate(args.windows_dir, args.linux_dir, args.windows_package_dir)
    atomic_report(args.report, result)
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if result['native_qa_passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
