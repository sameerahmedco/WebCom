#!/usr/bin/env python3
"""Run the real WebCom/Qt WebEngine private-profile acceptance path.

Requires a compiled Linux/build/webcom and a real X11 or Wayland Qt platform.
No network access, external website, persistent normal profile, or sandbox bypass.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import tempfile
import time

MARKER = 'WEBCOM_ACCEPTANCE_JSON='
SCHEMA = 'webcom-linux-native-smoke-v1'


def parse_evidence(stdout: str, expected_platform: str) -> dict:
    """Fail closed if the native binary did not prove a real JS/DOM page load."""
    lines = [line[len(MARKER):] for line in stdout.splitlines() if line.startswith(MARKER)]
    if len(lines) != 1:
        raise ValueError(f'Expected exactly one native smoke marker, found {len(lines)}')
    try:
        payload = json.loads(lines[0])
    except json.JSONDecodeError as exc:
        raise ValueError('Invalid smoke evidence JSON') from exc
    if not isinstance(payload, dict):
        raise ValueError('Native smoke evidence must be an object')
    expected = {
        'schema': SCHEMA,
        'product': 'WebCom v3',
        'version': '3.0.0',
        'engine': 'Qt WebEngine',
        'private_profile': True,
        'dom_javascript': True,
        'status': 'passed',
        'platform': expected_platform,
    }
    for key, value in expected.items():
        if payload.get(key) != value or type(payload.get(key)) is not type(value):
            raise ValueError(f'Native smoke evidence did not satisfy {key!r}')
    if type(payload.get('pid')) is not int or payload['pid'] <= 0:
        raise ValueError('Native smoke evidence is missing its process ID')
    return payload


def process_tree_rss_bytes(pid: int) -> int:
    """Best-effort instantaneous resident bytes of browser plus WebEngine children."""
    try:
        proc_entries = []
        for name in os.listdir('/proc'):
            if not name.isdigit():
                continue
            try:
                status = Path('/proc', name, 'status').read_text()
                parent = re.search(r'^PPid:\s*(\d+)', status, re.M)
                rss = re.search(r'^VmRSS:\s*(\d+)\s*kB', status, re.M)
                proc_entries.append((int(name), int(parent.group(1)) if parent else 0,
                                     int(rss.group(1)) * 1024 if rss else 0))
            except (OSError, ValueError):
                continue
        children = {}
        resident = {}
        for process, parent, rss in proc_entries:
            children.setdefault(parent, []).append(process)
            resident[process] = rss
        queue = [pid]
        found = set()
        while queue:
            current = queue.pop()
            if current in found:
                continue
            found.add(current)
            queue.extend(children.get(current, ()))
        return sum(resident.get(process, 0) for process in found)
    except OSError:
        return 0


def run_smoke(binary: Path, platform: str, timeout: float, budget_mib: float | None) -> dict:
    if not binary.is_file() or not os.access(binary, os.X_OK):
        raise ValueError(f'Native WebCom executable not found/executable: {binary}')
    if platform == 'xcb' and not os.environ.get('DISPLAY'):
        raise ValueError('X11 smoke needs DISPLAY; use xvfb-run -a ... or a real X11 session')
    if platform == 'wayland' and not os.environ.get('WAYLAND_DISPLAY'):
        raise ValueError('Wayland smoke needs WAYLAND_DISPLAY and a real compositor')
    sandbox_opt = os.environ.get('QTWEBENGINE_DISABLE_SANDBOX', '').strip().lower()
    if sandbox_opt and sandbox_opt not in ('0', 'false', 'no'):
        raise ValueError('Refusing an acceptance run with Chromium sandbox disabled')
    chromium_flags = os.environ.get('QTWEBENGINE_CHROMIUM_FLAGS', '')
    if '--no-sandbox' in chromium_flags:
        raise ValueError('Refusing an acceptance run with --no-sandbox')

    with tempfile.TemporaryDirectory(prefix='webcom-native-smoke-') as tmp:
        root = Path(tmp)
        env = os.environ.copy()
        env.update({
            'HOME': str(root / 'home'),
            'XDG_CONFIG_HOME': str(root / 'config'),
            'XDG_CACHE_HOME': str(root / 'cache'),
            'XDG_DATA_HOME': str(root / 'data'),
            'QT_QPA_PLATFORM': platform,
        })
        for key in ('HOME', 'XDG_CONFIG_HOME', 'XDG_CACHE_HOME', 'XDG_DATA_HOME'):
            Path(env[key]).mkdir(mode=0o700, parents=True, exist_ok=True)
        # A real Wayland session must use the compositor's existing runtime dir.
        if platform == 'xcb':
            runtime = root / 'runtime'
            runtime.mkdir(mode=0o700)
            env['XDG_RUNTIME_DIR'] = str(runtime)
        start = time.monotonic()
        proc = subprocess.Popen([str(binary), '--acceptance-smoke'], env=env,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                text=True, start_new_session=True)
        peak = 0
        try:
            while proc.poll() is None:
                peak = max(peak, process_tree_rss_bytes(proc.pid))
                if time.monotonic() - start >= timeout:
                    raise TimeoutError(f'Native smoke exceeded {timeout:g}s')
                time.sleep(0.15)
            stdout, stderr = proc.communicate(timeout=4)
        except (TimeoutError, subprocess.TimeoutExpired):
            os.killpg(proc.pid, signal.SIGKILL)
            stdout, stderr = proc.communicate(timeout=5)
            raise TimeoutError('Qt WebEngine native acceptance timed out')
        finally:
            # Qt WebEngine spawns render/GPU helpers; never leave them running.
            try:
                os.killpg(proc.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
        if proc.returncode != 0:
            detail = (stderr or stdout)[-900:].strip()
            raise ValueError(f'Native WebCom exited with {proc.returncode}; {detail}')
        evidence = parse_evidence(stdout, platform)
        evidence.update({
            'wall_seconds': round(time.monotonic() - start, 2),
            'sampled_peak_process_tree_rss_mib': round(peak / 1048576, 2) if peak else None,
            'memory_budget_mib': budget_mib,
            'memory_budget_checked': budget_mib is not None,
            'memory_budget_passed': None if budget_mib is None or not peak else (peak / 1048576 <= budget_mib),
        })
        if budget_mib is not None:
            if peak == 0:
                raise ValueError('Memory-budget mode requires /proc RSS measurements')
            if not evidence['memory_budget_passed']:
                raise ValueError(f'Process-tree RSS {evidence["sampled_peak_process_tree_rss_mib"]} MiB exceeds {budget_mib} MiB')
        return evidence


def main() -> int:
    script_dir = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--binary', type=Path, default=script_dir.parent / 'build' / 'webcom')
    parser.add_argument('--platform', choices=['xcb', 'wayland'], default='xcb')
    parser.add_argument('--timeout', type=float, default=35.0)
    parser.add_argument('--memory-budget-mib', type=float, default=None,
                        help='Optional strict peak process-tree RSS ceiling (the default only records an observation)')
    parser.add_argument('--report', type=Path, help='Write JSON evidence in addition to stdout')
    args = parser.parse_args()
    if args.timeout <= 0 or args.timeout > 300:
        parser.error('--timeout must be between 0 and 300 seconds')
    if args.memory_budget_mib is not None and args.memory_budget_mib <= 0:
        parser.error('--memory-budget-mib must be positive')
    try:
        evidence = run_smoke(args.binary.resolve(), args.platform, args.timeout, args.memory_budget_mib)
    except (OSError, ValueError, TimeoutError) as exc:
        print(f'WebCom Linux native acceptance FAILED: {exc}', file=sys.stderr)
        return 1
    output = json.dumps(evidence, indent=2, sort_keys=True) + '\n'
    if args.report:
        args.report.parent.mkdir(exist_ok=True, parents=True)
        args.report.write_text(output, encoding='utf-8')
    print(output, end='')
    return 0


if __name__ == '__main__':
    sys.exit(main())
