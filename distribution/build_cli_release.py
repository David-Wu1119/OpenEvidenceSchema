from __future__ import annotations

import argparse
import hashlib
import io
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import tomllib
import zipfile
from pathlib import Path
from typing import Final

ROOT: Final = Path(__file__).resolve().parents[1]
SDK_DIR: Final = ROOT / 'python'
PYPROJECT_PATH: Final = SDK_DIR / 'pyproject.toml'
DEFAULT_OUTPUT_DIR: Final = ROOT / 'dist'
DEB_PACKAGE_NAME: Final = 'axiom-cli'
DEB_ARCHITECTURE: Final = 'all'
DEB_MAINTAINER: Final = 'Axiom Maintainers <noreply@axiom.invalid>'
DEB_DESCRIPTION: Final = (
    'Axiom Evidence Format reference CLI\n'
    ' Vendored Axiom CLI bundle with chain verification, anchoring, and packaging helpers.\n'
    ' Python 3.10+ is required on the target host.'
)


class BuildError(RuntimeError):
    pass


def _read_version() -> str:
    data = tomllib.loads(PYPROJECT_PATH.read_text(encoding='utf-8'))
    try:
        return str(data['project']['version'])
    except KeyError as exc:
        raise BuildError(f'Unable to determine SDK version from {PYPROJECT_PATH}') from exc


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def _write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding='utf-8')


def _stage_cli_package(*, python_executable: str, stage_dir: Path) -> None:
    subprocess.run(
        [
            python_executable,
            '-m',
            'pip',
            'install',
            '--disable-pip-version-check',
            '--no-compile',
            '--target',
            str(stage_dir),
            str(SDK_DIR),
        ],
        check=True,
        env={**os.environ, 'PIP_DISABLE_PIP_VERSION_CHECK': '1'},
    )


def _source_date_epoch() -> int:
    raw = os.environ.get('SOURCE_DATE_EPOCH')
    if raw is None:
        return 0
    try:
        value = int(raw)
    except ValueError as exc:
        raise BuildError('SOURCE_DATE_EPOCH must be an integer when set') from exc
    if value < 0:
        raise BuildError('SOURCE_DATE_EPOCH must be non-negative')
    return value


def _build_release_bundle(*, output_dir: Path, python_executable: str) -> tuple[str, Path, Path]:
    version = _read_version()
    release_root = output_dir / f'axiom-cli-{version}'
    if release_root.exists():
        shutil.rmtree(release_root)
    release_root.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix='axiom-cli-stage-'):
        stage_dir = release_root / 'lib'
        _stage_cli_package(python_executable=python_executable, stage_dir=stage_dir)

    unix_wrapper = release_root / 'axiom'
    _write_text(
        unix_wrapper,
        '#!/usr/bin/env bash\nset -euo pipefail\nSCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"\nexport PYTHONPATH="$SCRIPT_DIR/lib${PYTHONPATH:+:$PYTHONPATH}"\nexec python3 -m axiom_sdk.cli "$@"\n',
    )
    unix_wrapper.chmod(0o755)

    windows_wrapper = release_root / 'axiom.cmd'
    _write_text(
        windows_wrapper,
        '@echo off\r\nset SCRIPT_DIR=%~dp0\r\nset PYTHONPATH=%SCRIPT_DIR%lib;%PYTHONPATH%\r\npython -m axiom_sdk.cli %*\r\n',
    )

    _write_text(
        release_root / 'README.txt',
        (
            f'Axiom CLI {version}\n\n'
            'Run ./axiom verify <records.json> on Unix-like systems or axiom.cmd verify <records.json> on Windows.\n'
            'Python 3.10+ is required on the host machine.\n'
            'The lib/ directory contains vendored Python dependencies for this release.\n'
        ),
    )

    zip_path = output_dir / f'axiom-cli-{version}.zip'
    if zip_path.exists():
        zip_path.unlink()
    with zipfile.ZipFile(zip_path, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(release_root.rglob('*')):
            if path.is_dir():
                continue
            archive.write(path, arcname=str(path.relative_to(release_root)))

    return version, release_root, zip_path


def _tarinfo(name: str, *, mode: int, mtime: int, type_: bytes = tarfile.REGTYPE, size: int = 0, linkname: str = '') -> tarfile.TarInfo:
    info = tarfile.TarInfo(name=name)
    info.mode = mode
    info.mtime = mtime
    info.type = type_
    info.size = size
    info.uid = 0
    info.gid = 0
    info.uname = 'root'
    info.gname = 'root'
    info.linkname = linkname
    return info


def _gzip_tar_bytes(add_members, *, mtime: int) -> bytes:
    import gzip

    buffer = io.BytesIO()
    with gzip.GzipFile(fileobj=buffer, mode='wb', mtime=mtime) as gz_handle:
        with tarfile.open(fileobj=gz_handle, mode='w') as tar_handle:
            add_members(tar_handle, mtime)
    return buffer.getvalue()


def _build_control_text(*, version: str) -> str:
    return (
        f'Package: {DEB_PACKAGE_NAME}\n'
        f'Version: {version}\n'
        'Section: utils\n'
        'Priority: optional\n'
        f'Architecture: {DEB_ARCHITECTURE}\n'
        f'Maintainer: {DEB_MAINTAINER}\n'
        'Depends: python3 (>= 3.10)\n'
        'Homepage: https://github.com/David-Wu1119/OpenEvidenceSchema\n'
        f'Description: {DEB_DESCRIPTION}\n'
    )


def _control_archive(*, version: str, mtime: int) -> bytes:
    control_text = _build_control_text(version=version).encode('utf-8')

    def add_members(tar_handle: tarfile.TarFile, current_mtime: int) -> None:
        info = _tarinfo('./control', mode=0o644, mtime=current_mtime, size=len(control_text))
        tar_handle.addfile(info, io.BytesIO(control_text))

    return _gzip_tar_bytes(add_members, mtime=mtime)


def _iter_release_files(release_root: Path) -> list[Path]:
    return [path for path in sorted(release_root.rglob('*')) if path.is_file()]


def _data_archive(*, release_root: Path, version: str, mtime: int) -> bytes:
    install_root = f'./opt/axiom-cli/{version}'
    release_files = _iter_release_files(release_root)

    def add_members(tar_handle: tarfile.TarFile, current_mtime: int) -> None:
        directories = {
            '.',
            './opt',
            './opt/axiom-cli',
            install_root,
            './usr',
            './usr/bin',
        }
        for path in release_files:
            relative = path.relative_to(release_root)
            parents = list(relative.parents)[:-1]
            for parent in parents:
                parent_text = str(parent)
                if parent_text in ('', '.'):
                    continue
                directories.add(f'{install_root}/{parent_text}')
        for directory in sorted(directories):
            info = _tarinfo(directory, mode=0o755, mtime=current_mtime, type_=tarfile.DIRTYPE)
            tar_handle.addfile(info)

        for path in release_files:
            relative = path.relative_to(release_root)
            archive_name = f'{install_root}/{relative.as_posix()}'
            data = path.read_bytes()
            mode = 0o755 if path.name == 'axiom' else 0o644
            info = _tarinfo(archive_name, mode=mode, mtime=current_mtime, size=len(data))
            tar_handle.addfile(info, io.BytesIO(data))

        symlink = _tarinfo(
            './usr/bin/axiom',
            mode=0o755,
            mtime=current_mtime,
            type_=tarfile.SYMTYPE,
            linkname=f'/opt/axiom-cli/{version}/axiom',
        )
        tar_handle.addfile(symlink)

    return _gzip_tar_bytes(add_members, mtime=mtime)


def _write_ar_member(handle, name: str, data: bytes, *, mtime: int) -> None:
    if len(name) > 15:
        raise BuildError(f'ar member name too long: {name}')
    header = (
        f'{name}/'.ljust(16)
        + f'{mtime}'.ljust(12)
        + f'{0}'.ljust(6)
        + f'{0}'.ljust(6)
        + f'{0o100644:o}'.ljust(8)
        + f'{len(data)}'.ljust(10)
        + '`\n'
    )
    handle.write(header.encode('ascii'))
    handle.write(data)
    if len(data) % 2 == 1:
        handle.write(b'\n')


def build_deb_package(*, output_dir: Path, release_root: Path, version: str) -> Path:
    mtime = _source_date_epoch()
    deb_path = output_dir / f'{DEB_PACKAGE_NAME}_{version}_{DEB_ARCHITECTURE}.deb'
    if deb_path.exists():
        deb_path.unlink()

    control_archive = _control_archive(version=version, mtime=mtime)
    data_archive = _data_archive(release_root=release_root, version=version, mtime=mtime)
    with deb_path.open('wb') as handle:
        handle.write(b'!<arch>\n')
        _write_ar_member(handle, 'debian-binary', b'2.0\n', mtime=mtime)
        _write_ar_member(handle, 'control.tar.gz', control_archive, mtime=mtime)
        _write_ar_member(handle, 'data.tar.gz', data_archive, mtime=mtime)
    return deb_path


def _write_checksums(*, output_dir: Path, release_root: Path, zip_path: Path, deb_path: Path) -> Path:
    checksum_path = output_dir / 'checksums.txt'
    lines = []
    for artifact in [release_root / 'axiom', release_root / 'axiom.cmd', zip_path, deb_path]:
        lines.append(f'{_sha256(artifact)}  {artifact.name}')
    _write_text(checksum_path, '\n'.join(lines) + '\n')
    return checksum_path


def build_release(*, output_dir: Path, python_executable: str) -> dict[str, str]:
    output_dir.mkdir(parents=True, exist_ok=True)
    version, release_root, zip_path = _build_release_bundle(output_dir=output_dir, python_executable=python_executable)
    deb_path = build_deb_package(output_dir=output_dir, release_root=release_root, version=version)
    checksum_path = _write_checksums(output_dir=output_dir, release_root=release_root, zip_path=zip_path, deb_path=deb_path)
    return {
        'version': version,
        'release_root': str(release_root),
        'zip_path': str(zip_path),
        'deb_path': str(deb_path),
        'checksum_path': str(checksum_path),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description='Build self-contained Axiom CLI release artifacts.')
    parser.add_argument('--output-dir', default=str(DEFAULT_OUTPUT_DIR), help='Directory where release artifacts will be written.')
    parser.add_argument('--python-executable', default=sys.executable, help='Python executable used to vendor the CLI package.')
    args = parser.parse_args()

    result = build_release(output_dir=Path(args.output_dir).resolve(), python_executable=args.python_executable)
    for key, value in result.items():
        print(f'{key}={value}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
