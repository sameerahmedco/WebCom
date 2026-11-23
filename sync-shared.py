#!/usr/bin/env python3
from pathlib import Path
import argparse, hashlib, shutil, sys

root=Path(__file__).resolve().parent
win=root/'Windows'; lin=root/'Linux'/'shared'
parser=argparse.ArgumentParser(description='Synchronize Linux/shared portable WebCom models/tests from the authoritative Windows portable source snapshot.')
parser.add_argument('--write',action='store_true',help='copy changed peers from Windows into Linux/shared; without this flag only report drift')
args=parser.parse_args()

pairs=[]
for folder,peer_folder in [('src','src'),('tests','tests')]:
    for target in sorted((lin/folder).iterdir()):
        if not target.is_file(): continue
        source=win/peer_folder/target.name
        if not source.exists():
            print(f'ERROR: Linux/shared/{folder}/{target.name} has no Windows peer',file=sys.stderr);sys.exit(2)
        pairs.append((source,target))

changed=[]
for source,target in pairs:
    if hashlib.sha256(source.read_bytes()).digest()!=hashlib.sha256(target.read_bytes()).digest():
        changed.append((source,target))

if not changed:
    print(f'Shared portable contract already synchronized: {len(pairs)} files.')
    sys.exit(0)
if not args.write:
    print(f'Shared portable contract drift detected in {len(changed)} file(s):')
    for source,target in changed: print(f' - {target.relative_to(root)} <- {source.relative_to(root)}')
    print('Run: python3 sync-shared.py --write')
    sys.exit(1)
for source,target in changed:
    shutil.copy2(source,target)
    print(f'Updated {target.relative_to(root)}')
print(f'Synchronized {len(changed)} changed file(s); {len(pairs)} portable peers covered.')
