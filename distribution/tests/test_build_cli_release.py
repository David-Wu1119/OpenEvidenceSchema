from __future__ import annotations

import importlib.util
import io
import tarfile
from pathlib import Path

MODULE_PATH = Path(__file__).resolve().parents[1] / 'build_cli_release.py'
SPEC = importlib.util.spec_from_file_location('axiom_build_cli_release', MODULE_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC is not None and SPEC.loader is not None
SPEC.loader.exec_module(MODULE)
build_deb_package = MODULE.build_deb_package


def _read_ar_members(path: Path) -> dict[str, bytes]:
    data = path.read_bytes()
    assert data.startswith(b'!<arch>\n')
    cursor = 8
    members: dict[str, bytes] = {}
    while cursor < len(data):
        header = data[cursor:cursor + 60]
        if not header:
            break
        name = header[:16].decode('ascii').strip().rstrip('/')
        size = int(header[48:58].decode('ascii').strip())
        payload_start = cursor + 60
        payload_end = payload_start + size
        members[name] = data[payload_start:payload_end]
        cursor = payload_end + (size % 2)
    return members


def test_build_deb_package_contains_control_and_data(tmp_path: Path):
    release_root = tmp_path / 'axiom-cli-0.1.0'
    (release_root / 'lib' / 'axiom_sdk').mkdir(parents=True)
    (release_root / 'lib' / 'axiom_sdk' / '__init__.py').write_text('__all__ = []\n', encoding='utf-8')
    (release_root / 'axiom').write_text('#!/usr/bin/env bash\n', encoding='utf-8')
    (release_root / 'axiom').chmod(0o755)
    (release_root / 'axiom.cmd').write_text('@echo off\r\n', encoding='utf-8')
    (release_root / 'README.txt').write_text('Axiom CLI\n', encoding='utf-8')

    deb_path = build_deb_package(output_dir=tmp_path, release_root=release_root, version='0.1.0')
    members = _read_ar_members(deb_path)

    assert members['debian-binary'] == b'2.0\n'

    with tarfile.open(fileobj=io.BytesIO(members['control.tar.gz']), mode='r:gz') as control_tar:
        control_text = control_tar.extractfile('./control').read().decode('utf-8')
    assert 'Package: axiom-cli' in control_text
    assert 'Version: 0.1.0' in control_text

    with tarfile.open(fileobj=io.BytesIO(members['data.tar.gz']), mode='r:gz') as data_tar:
        names = data_tar.getnames()
        symlink = data_tar.getmember('./usr/bin/axiom')
    assert './opt/axiom-cli/0.1.0/axiom' in names
    assert './opt/axiom-cli/0.1.0/lib/axiom_sdk/__init__.py' in names
    assert symlink.issym()
    assert symlink.linkname == '/opt/axiom-cli/0.1.0/axiom'
