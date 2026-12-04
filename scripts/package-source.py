#!/usr/bin/env python3
"""Create a deterministic, complete, unsigned WebCom v3 source ZIP.

No generated binaries, signing secrets, or CI build trees are included. The ZIP
carries the existing source hash index, but that index is NOT a signature.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import importlib.util
from pathlib import Path
import stat
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
PREFIX = 'WebCom-v3/'
CANONICAL_TIME = (2026, 1, 1, 0, 0, 0)


def load_index():
    spec = importlib.util.spec_from_file_location('webcom_source_hash_check', ROOT / 'verify-source-hashes.py')
    if spec is None or spec.loader is None:
        raise ValueError('Source hash index verifier is unavailable')
    index = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(index)
    return index


def build_package(source: Path, destination: Path) -> tuple[str, int]:
    """Emit exact source index contents, preserving execute bits and safe paths."""
    source = source.resolve()
    destination = destination.resolve()
    if source == destination or source in destination.parents:
        raise ValueError('Write source archive outside the source tree')
    if not destination.name.endswith('.zip'):
        raise ValueError('Source archive must have a .zip extension')
    index = load_index()
    count = index.verify(source)
    files = index.all_source_files(source)
    files[index.INDEX] = source / index.INDEX
    if len(files) != count + 1:
        raise ValueError('Source index and candidate ZIP payload do not match')
    if destination.exists() or destination.is_symlink() or Path(str(destination) + '.sha256').exists():
        raise ValueError('Refusing to overwrite an existing archive or checksum file')
    destination.parent.mkdir(parents=True, exist_ok=True)
    try:
        with zipfile.ZipFile(destination, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=7,
                             allowZip64=True) as archive:
            for rel, path in sorted(files.items()):
                if path.is_symlink() or not path.is_file():
                    raise ValueError(f'Unsafe source member: {rel}')
                mode = stat.S_IMODE(path.stat().st_mode)
                if mode & 0o6000 or mode & 0o022:
                    raise ValueError(f'Unsafe source file mode: {rel}')
                entry = zipfile.ZipInfo(PREFIX + rel, date_time=CANONICAL_TIME)
                entry.create_system = 3
                entry.external_attr = (stat.S_IFREG | mode) << 16
                entry.compress_type = zipfile.ZIP_DEFLATED
                with path.open('rb') as src, archive.open(entry, 'w', force_zip64=True) as dst:
                    while chunk := src.read(1024 * 1024):
                        dst.write(chunk)
        with zipfile.ZipFile(destination) as archive:
            if archive.testzip() is not None:
                raise ValueError('Created source archive failed CRC validation')
            contents = archive.namelist()
            if contents != [PREFIX + rel for rel in sorted(files)]:
                raise ValueError('Created source archive has an unexpected payload')
            for rel, path in files.items():
                info = archive.getinfo(PREFIX + rel)
                zip_mode = (info.external_attr >> 16) & 0o777
                if zip_mode != stat.S_IMODE(path.stat().st_mode):
                    raise ValueError(f'Executable permissions lost for {rel}')
                if info.date_time > datetime.datetime.now(datetime.timezone.utc).timetuple()[:6]:
                    raise ValueError('Archive has future source timestamps')
        digest = hashlib.sha256(destination.read_bytes()).hexdigest()
        checksum = Path(str(destination) + '.sha256')
        checksum.write_text(f'{digest}  {destination.name}\n', encoding='ascii')
        return digest, len(files)
    except BaseException:
        destination.unlink(missing_ok=True)
        Path(str(destination) + '.sha256').unlink(missing_ok=True)
        raise


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=ROOT)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    try:
        digest, count = build_package(args.source, args.output)
    except (OSError, ValueError, zipfile.BadZipFile) as exc:
        print(f'WebCom source packaging FAILED: {exc}', file=sys.stderr)
        return 1
    print(f'Created unsigned WebCom source archive: {args.output} ({count} indexed files)')
    print(f'SHA-256: {digest}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
