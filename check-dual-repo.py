#!/usr/bin/env python3
from pathlib import Path
import subprocess,sys
root=Path(__file__).resolve().parent
required=[root/'Windows',root/'Linux',root/'Linux'/'CMakeLists.txt',root/'Windows'/'CMakeLists.txt',root/'Linux'/'src'/'browser_window.cpp',root/'Linux'/'scripts'/'check-parity.py',root/'Linux'/'scripts'/'test-host-source.py',root/'host-feature-contract.json',root/'check-host-parity.py']
missing=[str(p.relative_to(root)) for p in required if not p.exists()]
if missing:
 print('Missing:',*missing,sep='\n - ');sys.exit(1)
subprocess.check_call([sys.executable,str(root/'Linux'/'scripts'/'check-parity.py')])
subprocess.check_call([sys.executable,str(root/'Linux'/'scripts'/'test-host-source.py')])
subprocess.check_call([sys.executable,str(root/'check-host-parity.py')])
print('Dual-platform repository preflight passed.')
