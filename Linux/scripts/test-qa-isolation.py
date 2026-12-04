#!/usr/bin/env python3
"""Native Qt negative test: QA switches must not touch a normal profile.

Run under xvfb-run against a real compiled WebCom binary. This is an
acceptance-security regression, not proof of production browsing readiness.
"""
from __future__ import annotations
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def check(binary: Path) -> None:
    with tempfile.TemporaryDirectory(prefix='webcom-ordinary-profile-') as directory:
        root = Path(directory)
        names = {'HOME': 'home', 'XDG_CONFIG_HOME': 'config',
                 'XDG_CACHE_HOME': 'cache', 'XDG_DATA_HOME': 'data'}
        env = os.environ.copy()
        for key, subdir in names.items():
            target = root / subdir
            target.mkdir(mode=0o700)
            env[key] = str(target)
        env['WEBCOM_ACCEPTANCE_ISOLATED'] = '1'
        env['WEBCOM_ACCEPTANCE_ROOT'] = str(root)
        env['QT_QPA_PLATFORM'] = 'xcb'
        sentinel = root / 'data' / 'do-not-touch.txt'
        sentinel.write_text('unchanged', encoding='utf-8')
        # Even an opt-in flag must not make an ordinary home directory a QA root.
        # The safe runner creates a private webcom-native-smoke-* directory.
        for mode in ('--acceptance-normal-smoke', '--acceptance-smoke'):
            proc = subprocess.run([str(binary), mode], env=env,
                                  capture_output=True, text=True, timeout=15)
            if proc.returncode != 7:
                raise RuntimeError(f'{mode}: expected rejection exit 7, got '
                                   f'{proc.returncode}; stderr={proc.stderr[-1024:]}')
            if sentinel.read_text(encoding='utf-8') != 'unchanged':
                raise RuntimeError('QA switch modified existing profile data')
            if list((root / 'data').glob('WebCom*')):
                raise RuntimeError('QA switch created application profile storage')


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--binary', type=Path, required=True)
    args = parser.parse_args()
    binary = args.binary.resolve()
    if not binary.is_file() or not os.access(binary, os.X_OK):
        parser.error(f'executable browser binary required: {binary}')
    try:
        check(binary)
    except (OSError, subprocess.TimeoutExpired, RuntimeError) as exc:
        print(f'Linux QA storage isolation FAILED: {exc}', file=sys.stderr)
        return 1
    print('Linux QA storage isolation: real native negative checks passed')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
