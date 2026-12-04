#!/usr/bin/env python3
from pathlib import Path
import argparse, os, shutil, subprocess, sys
root=Path(__file__).resolve().parent
parser=argparse.ArgumentParser(description='Validate the WebCom v3 dual-platform source repository.')
parser.add_argument('--quick',action='store_true',help='run parity/contracts only; skip portable CMake/CTest builds')
args=parser.parse_args()
def run(cmd, cwd=root, env=None):
    print('+',' '.join(map(str,cmd)))
    subprocess.check_call(list(map(str,cmd)),cwd=cwd,env=env)
run([sys.executable,root/'scripts'/'check-public-source.py'])
run([sys.executable,root/'check-dual-repo.py'])
run([sys.executable,root/'check-host-parity.py'])
run([sys.executable,root/'sync-shared.py'])
if args.quick:
    print('WebCom dual-platform quick validation passed.');sys.exit(0)
if not shutil.which('cmake') or not shutil.which('ctest'):
    raise SystemExit('cmake and ctest are required for full validation')
build_root=root/'.build-validation'
if build_root.exists(): shutil.rmtree(build_root)
for name,source in [('windows-portable',root/'Windows'),('linux-portable',root/'Linux')]:
    build=build_root/name
    run(['cmake','-S',source,'-B',build,'-DWEBCOM_BUILD_APP=OFF','-DBUILD_TESTING=ON','-DCMAKE_BUILD_TYPE=Release'])
    run(['cmake','--build',build,'--parallel','4'])
    run(['ctest','--test-dir',build,'--output-on-failure'])
if shutil.which('node'):
    run(['node','--test',root/'Windows'/'tests'/'ad_blocker_tests.cjs'])
print('WebCom dual-platform full validation passed.')
