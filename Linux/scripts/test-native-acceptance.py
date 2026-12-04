#!/usr/bin/env python3
"""Run real WebCom/Qt WebEngine private or normal-profile acceptance.

Normal mode measures a real one-tab disk-backed profile with a local DOM fixture.
Requires a compiled binary and an X11/Wayland Qt runtime; no sandbox bypass.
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
MAX_CAPTURE_BYTES = 32 * 1024 * 1024


def captured_output(handle, *, only_markers: bool = False) -> str:
    """Read a bounded, already-drained native log without blocking the child.

    Redirecting native output to temporary files avoids a PIPE back-pressure
    deadlock when Qt/WebEngine writes more than the kernel pipe buffer.
    Inspect all marker lines, not just the last bytes, so duplicates cannot
    hide behind verbose diagnostic output.
    """
    handle.flush()
    handle.seek(0, os.SEEK_END)
    size = handle.tell()
    if size > MAX_CAPTURE_BYTES:
        raise ValueError('Native smoke log exceeded 32 MiB capture limit')
    handle.seek(0)
    if not only_markers:
        # stderr is diagnostics, not evidence; only include its last 4 KiB.
        handle.seek(max(0, size - 4096))
        return handle.read().decode('utf-8', errors='replace')
    markers = []
    for line in handle:
        if line.startswith(MARKER.encode('ascii')):
            if len(line) > 65536:
                raise ValueError('Native smoke evidence marker is too large')
            markers.append(line.rstrip(b'\r\n').decode('utf-8', errors='replace'))
            if len(markers) > 1:
                raise ValueError('Native smoke emitted more than one evidence marker')
    return '\n'.join(markers)


def parse_evidence(stdout: str, expected_platform: str, mode: str = "private") -> dict:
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
    if mode not in ('private', 'normal'):
        raise ValueError('Unsupported acceptance profile mode')
    expected = {
        'schema': SCHEMA,
        'product': 'WebCom v3',
        'version': '3.0.0',
        'engine': 'Qt WebEngine',
        'private_profile': mode == 'private',
        'profile_mode': mode,
        'tab_count': 1,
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


def process_tree_snapshot(pid: int) -> tuple[int, set[int], set[int]]:
    """Return process-tree resident bytes, WebCom hosts, and Qt renderers.

    AppImage launchers may fork and wait for AppRun/webcom rather than exec it,
    so the parent launcher PID alone is not the browser process identity.
    """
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
        browser_pids = set()
        renderer_pids = set()
        for process in found:
            try:
                executable = os.readlink(f'/proc/{process}/exe')
                if Path(executable).name == 'webcom':
                    browser_pids.add(process)
                elif Path(executable).name == 'QtWebEngineProcess':
                    # Qt WebEngine also launches GPU, utility and crashpad
                    # helpers. Only a real Chromium *renderer* satisfies the
                    # sustained DOM/renderer acceptance evidence.
                    args = Path('/proc', str(process), 'cmdline').read_bytes().split(b'\0')
                    if b'--type=renderer' in args:
                        renderer_pids.add(process)
            except OSError:
                continue
        return sum(resident.get(process, 0) for process in found), browser_pids, renderer_pids
    except OSError:
        return 0, set(), set()


def verified_browser_pid(reported_pid: int, seen_browser_pids: set[int]) -> bool:
    """Require the Qt process to have been observed inside this launch tree."""
    return type(reported_pid) is int and reported_pid in seen_browser_pids


def eligible_memory_sample(rss: int, browser_pids: set[int], renderer_pids: set[int]) -> bool:
    """Only a live browser AND its WebEngine helper make a valid memory sample.

    A parent AppImage launcher or surviving Qt helpers alone must never count
    toward one-tab browser memory evidence.
    """
    return rss > 0 and bool(browser_pids) and bool(renderer_pids)


def run_smoke(binary: Path, platform: str, timeout: float, budget_mib: float | None, mode: str = "private") -> dict:
    if mode not in ('private', 'normal'):
        raise ValueError('Unsupported acceptance profile mode')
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
            'WEBCOM_ACCEPTANCE_ISOLATED': '1',
            'WEBCOM_ACCEPTANCE_ROOT': str(root),
        })
        for key in ('HOME', 'XDG_CONFIG_HOME', 'XDG_CACHE_HOME', 'XDG_DATA_HOME'):
            Path(env[key]).mkdir(mode=0o700, parents=True, exist_ok=True)
        # A real Wayland session must use the compositor's existing runtime dir.
        if platform == 'xcb':
            runtime = root / 'runtime'
            runtime.mkdir(mode=0o700)
            env['XDG_RUNTIME_DIR'] = str(runtime)
        start = time.monotonic()
        flag = '--acceptance-normal-smoke' if mode == 'normal' else '--acceptance-smoke'
        # Never use subprocess.PIPE here: Qt WebEngine can emit enough runtime
        # diagnostics to block on a full pipe before it can finish the smoke.
        # Temporary files also leave no browser logs in the source archive.
        with tempfile.TemporaryFile(mode='w+b') as stdout_capture, \
             tempfile.TemporaryFile(mode='w+b') as stderr_capture:
            proc = subprocess.Popen([str(binary), flag], env=env,
                                    stdout=stdout_capture, stderr=stderr_capture,
                                    start_new_session=True)
            peak = 0
            sample_count = 0
            observed_browser_pids: set[int] = set()
            renderer_continuity_lost = False
            renderer_sample_count = 0
            observation_started = False
            first_sample_at = None
            last_sample_at = None
            try:
                while proc.poll() is None:
                    rss, live_browser_pids, live_renderer_pids = process_tree_snapshot(proc.pid)
                    observed_browser_pids.update(live_browser_pids)
                    if eligible_memory_sample(rss, live_browser_pids, live_renderer_pids):
                        observation_started = True
                        renderer_sample_count += 1
                        sample_count += 1
                        now = time.monotonic()
                        if first_sample_at is None:
                            first_sample_at = now
                        last_sample_at = now
                        peak = max(peak, rss)
                    elif observation_started:
                        # A browser or WebEngine renderer disappearing after
                        # sampling begins is a failed runtime, even if a stale
                        # launcher survives and a DOM marker was already sent.
                        renderer_continuity_lost = True
                    if time.monotonic() - start >= timeout:
                        raise TimeoutError(f'Native smoke exceeded {timeout:g}s')
                    time.sleep(0.15)
                proc.wait(timeout=4)
            except (TimeoutError, subprocess.TimeoutExpired):
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait(timeout=5)
                raise TimeoutError('Qt WebEngine native acceptance timed out')
            finally:
                # Qt WebEngine spawns render/GPU helpers; never leave them running.
                try:
                    os.killpg(proc.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
            stdout = captured_output(stdout_capture, only_markers=True)
            stderr = captured_output(stderr_capture)
        if proc.returncode != 0:
            detail = (stderr or stdout)[-900:].strip()
            raise ValueError(f'Native WebCom exited with {proc.returncode}; {detail}')
        evidence = parse_evidence(stdout, platform, mode)
        if not verified_browser_pid(evidence['pid'], observed_browser_pids):
            raise ValueError('Native smoke process ID was not observed as a WebCom executable in the launched process tree')
        # Private WebEngine never loads a named profile. Catch accidental
        # introduction of disk-backed normal profile state in smoke mode.
        persistent_profiles = [str(path.relative_to(root))
                               for base in (root/'data', root/'config')
                               for path in base.rglob('Profiles') if path.is_dir()]
        if mode == 'private' and persistent_profiles:
            raise ValueError('Private smoke created persistent Profiles storage')
        if mode == 'normal' and not persistent_profiles:
            raise ValueError('Normal-profile smoke did not exercise persistent Profiles storage')
        evidence['private_named_profile_storage_absent'] = mode == 'private'
        evidence['normal_profile_storage_present'] = mode == 'normal' and bool(persistent_profiles)
        observation = (last_sample_at - first_sample_at) if first_sample_at is not None and last_sample_at is not None else 0.0
        # The browser itself deliberately holds its real DOM/renderer open
        # after executing JS; reject short-lived or under-sampled evidence.
        steady = (sample_count >= 12 and observation >= 3.5
                  and not renderer_continuity_lost)
        evidence.update({
            'wall_seconds': round(time.monotonic() - start, 2),
            'rss_sample_count': sample_count,
            'webengine_renderer_sample_count': renderer_sample_count,
            'webengine_renderer_continuity_passed': not renderer_continuity_lost and renderer_sample_count >= 12,
            'memory_observation_seconds': round(observation, 2),
            'steady_state_checked': steady,
            'sampled_peak_process_tree_rss_mib': round(peak / 1048576, 2) if peak else None,
            'memory_budget_mib': budget_mib,
            'memory_budget_checked': budget_mib is not None,
            'memory_budget_passed': None if budget_mib is None or not peak else (peak / 1048576 <= budget_mib),
        })
        if budget_mib is not None:
            if peak == 0:
                raise ValueError('Memory-budget mode requires /proc RSS measurements')
            if not steady:
                raise ValueError('Memory-budget mode requires continuous WebCom and Qt WebEngine processes over 12 samples spanning 3.5 seconds')
            if not evidence['memory_budget_passed']:
                raise ValueError(f'Process-tree RSS {evidence["sampled_peak_process_tree_rss_mib"]} MiB exceeds {budget_mib} MiB')
        return evidence


def main() -> int:
    script_dir = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--binary', type=Path, default=script_dir.parent / 'build' / 'webcom')
    parser.add_argument('--platform', choices=['xcb', 'wayland'], default='xcb')
    parser.add_argument('--mode', choices=['private', 'normal'], default='private',
                        help='Use a normal disk-backed profile for the real one-tab memory gate')
    parser.add_argument('--timeout', type=float, default=35.0)
    parser.add_argument('--memory-budget-mib', type=float, default=None,
                        help='Optional strict peak process-tree RSS ceiling (the default only records an observation)')
    parser.add_argument('--report', type=Path, help='Write JSON evidence in addition to stdout')
    args = parser.parse_args()
    # A failed run must never leave a previously passing report for release tooling.
    if args.report:
        args.report.unlink(missing_ok=True)
    if args.timeout <= 0 or args.timeout > 300:
        parser.error('--timeout must be between 0 and 300 seconds')
    if args.memory_budget_mib is not None and args.memory_budget_mib <= 0:
        parser.error('--memory-budget-mib must be positive')
    try:
        evidence = run_smoke(args.binary.resolve(), args.platform, args.timeout, args.memory_budget_mib, args.mode)
    except (OSError, ValueError, TimeoutError) as exc:
        print(f'WebCom Linux native acceptance FAILED: {exc}', file=sys.stderr)
        return 1
    output = json.dumps(evidence, indent=2, sort_keys=True) + '\n'
    if args.report:
        args.report.parent.mkdir(exist_ok=True, parents=True)
        with tempfile.NamedTemporaryFile('w', encoding='utf-8', dir=args.report.parent,
                                         prefix='.webcom-smoke-', delete=False) as writer:
            temporary = Path(writer.name)
            writer.write(output)
            writer.flush()
            os.fsync(writer.fileno())
        try:
            os.replace(temporary, args.report)
        finally:
            temporary.unlink(missing_ok=True)
    print(output, end='')
    return 0


if __name__ == '__main__':
    sys.exit(main())
