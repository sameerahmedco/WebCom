#!/usr/bin/env python3
from pathlib import Path
import json,sys
root=Path(__file__).resolve().parent
contract=json.loads((root/'host-feature-contract.json').read_text(encoding='utf-8'))
if contract.get('schema')!='webcom-v3-host-feature-contract-v1':
    print('Unsupported host feature contract schema',file=sys.stderr);sys.exit(2)
windows='\n'.join((root/'Windows'/p).read_text(encoding='utf-8',errors='ignore') for p in ['src/app.cpp','src/native_ui.inl','src/tab_search.cpp','src/profile_host_impl.inl','src/main.cpp'])
linux='\n'.join((root/'Linux'/p).read_text(encoding='utf-8',errors='ignore') for p in ['src/browser_window.cpp','src/browser_window.h','src/main.cpp','src/linux_desktop_integration.cpp','resources/webcom.desktop'])
failures=[]
for feature in contract.get('features',[]):
    fid=feature.get('id','<unnamed>')
    for token in feature.get('windows_tokens',[]):
        if token not in windows: failures.append(f'{fid}: Windows token missing: {token}')
    for token in feature.get('linux_tokens',[]):
        if token not in linux: failures.append(f'{fid}: Linux token missing: {token}')
if failures:
    print('Host feature parity failed:',file=sys.stderr)
    for failure in failures: print(' - '+failure,file=sys.stderr)
    sys.exit(1)
print(f"Host feature parity passed: {len(contract.get('features',[]))} cross-platform feature contracts.")
