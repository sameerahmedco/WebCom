#!/usr/bin/env python3
"""Audit the *payload* of a WebCom Linux AppImage, not merely its filename.

The AppDir is inspected before appimagetool, then the resulting AppImage is
extracted independently and the same payload audited again. A passing audit
is NOT a native desktop test, a signature, or a public-release approval.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile
from urllib.parse import urlsplit

SCHEMA = 'webcom-linux-appimage-audit-v1'
MANDATORY_EXTENSION = (
    'manifest.json', 'network-rules.json', 'site-config.js',
    'web-ads.css', 'youtube-player.js', 'youtube.css',
)
MAX_FILES = 20000
MAX_FILE_BYTES = 512 * 1024 * 1024
MAX_TOTAL_BYTES = 2 * 1024 * 1024 * 1024


def digest(path: Path) -> str:
    with path.open('rb') as handle:
        return hashlib.file_digest(handle, 'sha256').hexdigest()


def elf_x86_64(path: Path) -> bool:
    with path.open('rb') as handle:
        head = handle.read(64)
    return (len(head) >= 20 and head[:4] == b'\x7fELF' and
            head[4] == 2 and head[5] == 1 and
            int.from_bytes(head[18:20], 'little') == 62)


def read_cache(path: Path) -> dict[str, str]:
    if not path.is_file() or path.is_symlink():
        raise ValueError('Native CMakeCache.txt is missing or unsafe')
    result: dict[str, str] = {}
    for line in path.read_text(encoding='utf-8').splitlines():
        if line.startswith('//') or line.startswith('#') or '=' not in line:
            continue
        left, value = line.split('=', 1)
        key = left.split(':', 1)[0]
        result[key] = value
    return result


def production_configuration(cache_file: Path, binary: Path) -> dict:
    cache = read_cache(cache_file)
    key = cache.get('WEBCOM_LINUX_UPDATE_PUBKEY_HEX', '')
    url = cache.get('WEBCOM_LINUX_STABLE_MANIFEST_URL', '')
    if cache.get('CMAKE_BUILD_TYPE') != 'Release' or cache.get('WEBCOM_BUILD_APP') != 'ON':
        raise ValueError('Public AppImage candidate requires a native Release CMake build')
    if not re.fullmatch(r'[a-fA-F0-9]{64}', key) or set(key.lower()) == {'0'}:
        raise ValueError('Public AppImage candidate has no valid publisher Ed25519 pin')
    parsed = urlsplit(url)
    if (parsed.scheme != 'https' or not parsed.hostname or parsed.username or parsed.password
            or parsed.fragment or not parsed.path.endswith('.txt')
            or any(ord(c) < 0x20 for c in url)):
        raise ValueError('Public AppImage candidate needs a pinned HTTPS Stable manifest URL')
    # An old binary with a newly edited cache is not sufficient. The browser
    # must actually contain the compiler-embedded key used for signature checks.
    if bytes.fromhex(key) == b'\x00' * 32:
        raise ValueError('All-zero release key is forbidden')
    needle = key.lower().encode('ascii')
    with binary.open('rb') as handle:
        body = handle.read()
    if needle not in body.lower():
        raise ValueError('Compiled browser lacks the configured publisher key; rebuild required')
    return {'publisher_key_sha256': hashlib.sha256(bytes.fromhex(key)).hexdigest(),
            'stable_manifest_origin': f'{parsed.scheme}://{parsed.netloc}',
            'configuration': 'release-pinned'}


def audited_files(appdir: Path) -> dict[str, Path]:
    if not appdir.is_dir() or appdir.is_symlink():
        raise ValueError('AppDir is missing or is a symlink')
    root = appdir.resolve()
    result: dict[str, Path] = {}
    count = 0
    total = 0
    for parent, dirs, files in os.walk(root, followlinks=False):
        for entry in [*(Path(parent) / n for n in dirs), *(Path(parent) / n for n in files)]:
            rel = entry.relative_to(root).as_posix()
            mode = entry.lstat().st_mode
            # POSIX symlink mode bits are usually 0777, but links do not have
            # independently enforceable write permissions. Audit their target
            # instead and reject any link that escapes the packaged AppDir.
            if entry.is_symlink():
                destination = entry.resolve(strict=True)
                if not destination.is_relative_to(root):
                    raise ValueError(f'AppDir symlink escapes package: {rel}')
                if destination.is_file():
                    result[rel] = entry
                continue
            if mode & (stat.S_ISUID | stat.S_ISGID | stat.S_ISVTX | stat.S_IWOTH):
                raise ValueError(f'Unsafe AppDir permissions: {rel}')
            if entry.is_dir():
                continue
            if not entry.is_file():
                raise ValueError(f'Unexpected AppDir special file: {rel}')
            count += 1
            if count > MAX_FILES or entry.stat().st_size > MAX_FILE_BYTES:
                raise ValueError('AppDir file count or individual size exceeds limit')
            total += entry.stat().st_size
            if total > MAX_TOTAL_BYTES:
                raise ValueError('AppDir uncompressed payload exceeds 2 GiB')
            result[rel] = entry
    return result


def audit_appdir(appdir: Path, expected_binary: Path, source_root: Path,
                 cache_file: Path | None = None, require_production_config: bool = False) -> dict:
    if not expected_binary.is_file() or not elf_x86_64(expected_binary):
        raise ValueError('Expected native build executable must be Linux ELF64 x86_64')
    files = audited_files(appdir)
    # A binary packager must never silently carry local release credentials.
    # Deliberately conservative: unknown key/certificate bundles require
    # review instead of being copied into a public browser package.
    forbidden_names = {'id_rsa', 'id_ed25519', '.env', 'release-config.json',
                       'private-key.pem', 'signing-key.pem', 'secrets.json'}
    for relative in files:
        filename = Path(relative).name.lower()
        if (filename in forbidden_names or filename.endswith(('.p12', '.pfx', '.key', '.kdbx'))
                or ('private' in filename and filename.endswith('.pem'))):
            raise ValueError(f'Potential private credential bundled in AppImage: {relative}')
    def required(name: str) -> Path:
        if name not in files or not files[name].is_file():
            raise ValueError(f'Missing AppImage payload: {name}')
        return files[name]
    binary = required('usr/bin/webcom')
    if binary.is_symlink() or not elf_x86_64(binary) or not (binary.stat().st_mode & 0o111):
        raise ValueError('AppImage browser must be an executable Linux x86_64 binary')
    expected_hash = digest(expected_binary)
    if digest(binary) != expected_hash:
        raise ValueError('AppImage browser does not match native build executable')
    launcher = required('usr/share/applications/webcom.desktop')
    icon = required('usr/share/icons/hicolor/256x256/apps/webcom.png')
    if digest(launcher) != digest(source_root / 'resources/webcom.desktop'):
        raise ValueError('AppImage desktop launcher does not match reviewed source')
    if digest(icon) != digest(source_root / 'resources/webcom-icon.png'):
        raise ValueError('AppImage icon does not match reviewed source')
    if not icon.read_bytes().startswith(b'\x89PNG\r\n\x1a\n'):
        raise ValueError('AppImage icon is not PNG')
    required('AppRun')
    if not (files['AppRun'].stat().st_mode & 0o111):
        raise ValueError('AppImage AppRun entrypoint is not executable')
    extension_prefix = 'usr/share/webcom/extensions/webcom-ad-blocker/'
    for name in MANDATORY_EXTENSION:
        target = required(extension_prefix + name)
        if digest(target) != digest(source_root / 'extensions/webcom-ad-blocker' / name):
            raise ValueError(f'AppImage extension resource differs from reviewed source: {name}')
    extensions = [p for p in files if p.startswith(extension_prefix)]
    if len(extensions) != len(MANDATORY_EXTENSION):
        raise ValueError('AppImage extension contains unreviewed or missing resources')

    # linuxdeploy-qt must bring the actual WebEngine subprocess and resources,
    # not just QtWidgets. Running AppImage without these silently breaks browsing.
    basenames = {Path(name).name for name in files}
    mandatory_basenames = ('QtWebEngineProcess', 'qtwebengine_resources.pak')
    for part in mandatory_basenames:
        if part not in basenames:
            raise ValueError(f'AppImage missing Qt WebEngine runtime: {part}')
    if not any(name.startswith('libQt6WebEngineCore.so') for name in basenames):
        raise ValueError('AppImage missing Qt6WebEngineCore shared library')
    if not any(name.startswith('libQt6WebEngineWidgets.so') for name in basenames):
        raise ValueError('AppImage missing Qt6WebEngineWidgets shared library')
    if not any(name.startswith('libQt6Network.so') for name in basenames):
        raise ValueError('AppImage missing Qt6Network HTTPS dependency')
    if not any(name.startswith('libcrypto.so') for name in basenames):
        raise ValueError('AppImage missing OpenSSL libcrypto for signed update verification')
    if not any(name.startswith('libssl.so') for name in basenames):
        raise ValueError('AppImage missing OpenSSL libssl for HTTPS update transport')
    if 'libqxcb.so' not in basenames:
        raise ValueError('AppImage missing X11 xcb Qt platform plugin')
    if not any(name.startswith('libqwayland') and name.endswith('.so') for name in basenames):
        raise ValueError('AppImage missing native Wayland Qt platform plugin')
    if not any('/qtwebengine_locales/' in ('/' + name) and name.endswith('.pak') for name in files):
        raise ValueError('AppImage missing Qt WebEngine locales')
    process_paths = [path for path in files if Path(path).name == 'QtWebEngineProcess']
    if not any(elf_x86_64(files[path]) and (files[path].stat().st_mode & 0o111) for path in process_paths):
        raise ValueError('AppImage QtWebEngineProcess is not executable ELF64 x86_64')
    output = {'schema': SCHEMA, 'product': 'WebCom v3', 'version': '3.0.0',
              'binary_sha256': expected_hash, 'file_count': len(files),
              'payload_check': 'passed', 'x11_plugin': True, 'wayland_plugin': True,
              'qt_webengine_runtime': 'present', 'production_update_configured': False,
              'public_release_approved': False, 'distribution_status': 'unapproved-candidate'}
    if require_production_config:
        if cache_file is None:
            raise ValueError('Public candidate requires CMakeCache.txt')
        output.update(production_configuration(cache_file, expected_binary))
        output['production_update_configured'] = True
    return output


def audit_appimage(appimage: Path, expected_binary: Path, source_root: Path,
                   cache_file: Path | None, require_production_config: bool) -> dict:
    if not appimage.is_file() or appimage.is_symlink() or not (appimage.stat().st_mode & 0o111):
        raise ValueError('AppImage is missing, not executable or is a symlink')
    if appimage.stat().st_size < 20 or appimage.stat().st_size > MAX_TOTAL_BYTES:
        raise ValueError('AppImage byte count out of bounds')
    if not elf_x86_64(appimage):
        raise ValueError('AppImage is not an ELF64 x86_64 runtime')
    with tempfile.TemporaryDirectory(prefix='webcom-appimage-audit-') as td:
        result = subprocess.run([str(appimage.resolve()), '--appimage-extract'], cwd=td,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                timeout=120, check=False)
        if result.returncode != 0:
            raise ValueError('AppImage extraction failed: ' + result.stderr.decode(errors='replace')[-250:])
        payload = Path(td) / 'squashfs-root'
        evidence = audit_appdir(payload, expected_binary, source_root, cache_file,
                                require_production_config)
        evidence['appimage_sha256'] = digest(appimage)
        evidence['appimage_bytes'] = appimage.stat().st_size
        evidence['payload_extracted_from_appimage'] = True
        return evidence


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    loc = parser.add_mutually_exclusive_group(required=True)
    loc.add_argument('--appdir', type=Path)
    loc.add_argument('--appimage', type=Path)
    parser.add_argument('--expected-binary', required=True, type=Path)
    parser.add_argument('--source-root', required=True, type=Path)
    parser.add_argument('--cmake-cache', type=Path)
    parser.add_argument('--require-production-config', action='store_true')
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    if args.report:
        args.report.unlink(missing_ok=True)
    try:
        if args.appdir:
            result = audit_appdir(args.appdir, args.expected_binary, args.source_root,
                                  args.cmake_cache, args.require_production_config)
        else:
            result = audit_appimage(args.appimage, args.expected_binary, args.source_root,
                                    args.cmake_cache, args.require_production_config)
        output = json.dumps(result, indent=2, sort_keys=True) + '\n'
        if args.report:
            args.report.parent.mkdir(parents=True, exist_ok=True)
            args.report.write_text(output, encoding='utf-8')
        print(output, end='')
        return 0
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        print(f'WebCom Linux AppImage audit FAILED: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
