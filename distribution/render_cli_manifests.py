from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import shutil
import tomllib
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from pathlib import Path
from typing import Final

ROOT: Final = Path(__file__).resolve().parents[1]
SDK_PYPROJECT: Final = ROOT / 'python' / 'pyproject.toml'
DEFAULT_ARTIFACT_DIR: Final = ROOT / 'dist'
DEFAULT_OUTPUT_DIR: Final = ROOT / 'dist' / 'manifests'
DEB_PACKAGE_NAME: Final = 'axiom-cli'
DEB_ARCHITECTURE: Final = 'all'
DEB_MAINTAINER: Final = 'Axiom Maintainers <noreply@axiom.invalid>'
DEB_DESCRIPTION: Final = 'Axiom Evidence Format reference CLI'
DEB_LONG_DESCRIPTION: Final = 'Vendored Axiom CLI bundle with chain verification, anchoring, and packaging helpers.'


class ManifestRenderError(RuntimeError):
    pass


def _read_version() -> str:
    data = tomllib.loads(SDK_PYPROJECT.read_text(encoding='utf-8'))
    try:
        return str(data['project']['version'])
    except KeyError as exc:
        raise ManifestRenderError('Unable to determine CLI version from pyproject') from exc


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def _normalize_created_at(value: str) -> str:
    normalized = value.replace('Z', '+00:00') if value.endswith('Z') else value
    parsed = datetime.fromisoformat(normalized)
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ManifestRenderError('created_at fixture must be timezone-aware UTC')
    if parsed.utcoffset() != timedelta(0):
        raise ManifestRenderError('created_at fixture must use an explicit UTC offset')
    return parsed.astimezone(timezone.utc).isoformat()


def _canonical_record_hash(*, kind: str, subject_id: str, subject_type: str, payload: dict[str, object], created_at: str, previous_hash: str | None) -> str:
    body = {
        'kind': kind,
        'subject_id': subject_id,
        'subject_type': subject_type,
        'payload': payload,
        'created_at': _normalize_created_at(created_at),
        'previous_hash': previous_hash,
    }
    encoded = json.dumps(body, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode('utf-8')
    return hashlib.sha256(encoded).hexdigest()


def _homebrew_test_record() -> dict[str, object]:
    record = {
        'record_id': '9eaf13a5-42d7-4df1-9e08-b1d0d713914a',
        'kind': 'model.deployed',
        'subject_id': 'model-123',
        'subject_type': 'model',
        'payload': {'environment': 'prod'},
        'created_at': '2026-04-22T00:00:00Z',
        'previous_hash': None,
    }
    record['hash'] = _canonical_record_hash(
        kind=str(record['kind']),
        subject_id=str(record['subject_id']),
        subject_type=str(record['subject_type']),
        payload=dict(record['payload']),
        created_at=str(record['created_at']),
        previous_hash=None,
    )
    return record


def _homebrew_test_record_json() -> str:
    return json.dumps([_homebrew_test_record()], ensure_ascii=False, separators=(',', ':'))


def render_homebrew_formula(*, artifact_url: str, artifact_sha256: str, homepage_url: str) -> str:
    test_record_json = _homebrew_test_record_json()
    return (
        'class Axiom < Formula\n'
        '  desc "Axiom Evidence Format reference CLI"\n'
        f'  homepage "{homepage_url}"\n'
        f'  url "{artifact_url}"\n'
        f'  sha256 "{artifact_sha256}"\n'
        '  license "Apache-2.0"\n\n'
        '  depends_on "python@3.11"\n\n'
        '  def install\n'
        '    libexec.install Dir["*"]\n'
        '    (bin/"axiom").write <<~EOS\n'
        '      #!/bin/bash\n'
        '      exec "#{libexec}/axiom" "$@"\n'
        '    EOS\n'
        '    chmod 0755, bin/"axiom"\n'
        '  end\n\n'
        '  test do\n'
        '    (testpath/"record.json").write <<~JSON\n'
        f'      {test_record_json}\n'
        '    JSON\n'
        '    output = shell_output("#{bin}/axiom verify #{testpath}/record.json", 0)\n'
        '    assert_match "\\"ok\\": true", output\n'
        '  end\n'
        'end\n'
    )


def render_scoop_manifest(*, version: str, artifact_url: str, artifact_sha256: str, homepage_url: str, repository_url: str) -> str:
    payload = {
        'version': version,
        'description': 'Axiom Evidence Format reference CLI',
        'homepage': homepage_url,
        'license': 'Apache-2.0',
        'depends': 'python',
        'architecture': {
            '64bit': {
                'url': artifact_url,
                'hash': artifact_sha256,
            }
        },
        'bin': [
            ['axiom.cmd', 'axiom'],
        ],
        'checkver': {
            'github': repository_url,
            'regex': 'axiom-sdk-v([\\d.]+)',
        },
        'autoupdate': {
            'architecture': {
                '64bit': {
                    'url': f'{repository_url}/releases/download/axiom-sdk-v$version/axiom-cli-$version.zip',
                }
            }
        },
        'notes': [
            'The Axiom CLI bundle requires Python 3.10+ on PATH.',
            'Run `axiom verify <records.json>` to verify AEF chains.',
        ],
    }
    return json.dumps(payload, indent=2) + '\n'


def _release_datetime() -> datetime:
    source_epoch = int(__import__('os').environ.get('SOURCE_DATE_EPOCH', '0'))
    return datetime.fromtimestamp(source_epoch, tz=timezone.utc)


def _render_packages_file(*, version: str, deb_relative_path: str, deb_sha256: str, deb_size: int, homepage_url: str) -> str:
    return (
        f'Package: {DEB_PACKAGE_NAME}\n'
        f'Version: {version}\n'
        'Section: utils\n'
        'Priority: optional\n'
        f'Architecture: {DEB_ARCHITECTURE}\n'
        f'Maintainer: {DEB_MAINTAINER}\n'
        'Depends: python3 (>= 3.10)\n'
        f'Homepage: {homepage_url}\n'
        f'Filename: {deb_relative_path}\n'
        f'Size: {deb_size}\n'
        f'SHA256: {deb_sha256}\n'
        f'Description: {DEB_DESCRIPTION}\n'
        f' {DEB_LONG_DESCRIPTION}\n'
    )


def _render_release_file(*, packages_path: Path, packages_gz_path: Path, release_root: Path) -> str:
    packages_rel = packages_path.relative_to(release_root).as_posix()
    packages_gz_rel = packages_gz_path.relative_to(release_root).as_posix()
    lines = [
        'Origin: Axiom',
        'Label: Axiom CLI',
        'Suite: stable',
        'Codename: stable',
        f'Date: {format_datetime(_release_datetime(), usegmt=True)}',
        'Architectures: all',
        'Components: main',
        'Description: Unsigned Axiom CLI apt repository artifacts',
        'SHA256:',
    ]
    for path, rel in [(packages_path, packages_rel), (packages_gz_path, packages_gz_rel)]:
        lines.append(f' {_sha256(path)} {path.stat().st_size:16d} {rel}')
    return '\n'.join(lines) + '\n'


def _write_apt_repository(*, artifact_dir: Path, output_dir: Path, version: str, homepage_url: str) -> dict[str, str]:
    deb_name = f'{DEB_PACKAGE_NAME}_{version}_{DEB_ARCHITECTURE}.deb'
    deb_path = artifact_dir / deb_name
    if not deb_path.exists():
        raise ManifestRenderError(f'Expected Debian package missing: {deb_path}')

    apt_root = output_dir / 'apt'
    pool_path = apt_root / 'pool' / 'main' / 'a' / DEB_PACKAGE_NAME / deb_name
    pool_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(deb_path, pool_path)

    packages_dir = apt_root / 'dists' / 'stable' / 'main' / f'binary-{DEB_ARCHITECTURE}'
    packages_dir.mkdir(parents=True, exist_ok=True)
    relative_deb = pool_path.relative_to(apt_root).as_posix()
    packages_content = _render_packages_file(
        version=version,
        deb_relative_path=relative_deb,
        deb_sha256=_sha256(pool_path),
        deb_size=pool_path.stat().st_size,
        homepage_url=homepage_url,
    )
    packages_path = packages_dir / 'Packages'
    packages_path.write_text(packages_content, encoding='utf-8')

    packages_gz_path = packages_dir / 'Packages.gz'
    with packages_gz_path.open('wb') as raw_handle:
        with gzip.GzipFile(fileobj=raw_handle, mode='wb', mtime=int(_release_datetime().timestamp())) as handle:
            handle.write(packages_content.encode('utf-8'))

    release_path = apt_root / 'dists' / 'stable' / 'Release'
    release_path.parent.mkdir(parents=True, exist_ok=True)
    release_path.write_text(
        _render_release_file(packages_path=packages_path, packages_gz_path=packages_gz_path, release_root=apt_root / 'dists' / 'stable'),
        encoding='utf-8',
    )

    return {
        'apt_pool_deb': str(pool_path),
        'apt_packages': str(packages_path),
        'apt_packages_gz': str(packages_gz_path),
        'apt_release': str(release_path),
    }


def render_manifests(*, artifact_dir: Path, output_dir: Path, repo_owner: str, repo_name: str, tag_name: str) -> dict[str, str]:
    version = _read_version()
    zip_path = artifact_dir / f'axiom-cli-{version}.zip'
    if not zip_path.exists():
        raise ManifestRenderError(f'Expected release artifact missing: {zip_path}')
    sha256 = _sha256(zip_path)
    repository_url = f'https://github.com/{repo_owner}/{repo_name}'
    homepage_url = repository_url
    artifact_url = f'https://github.com/{repo_owner}/{repo_name}/releases/download/{tag_name}/{zip_path.name}'

    output_dir.mkdir(parents=True, exist_ok=True)
    formula_path = output_dir / 'Formula' / 'axiom.rb'
    formula_path.parent.mkdir(parents=True, exist_ok=True)
    formula_path.write_text(
        render_homebrew_formula(artifact_url=artifact_url, artifact_sha256=sha256, homepage_url=homepage_url),
        encoding='utf-8',
    )

    scoop_path = output_dir / 'bucket' / 'axiom.json'
    scoop_path.parent.mkdir(parents=True, exist_ok=True)
    scoop_path.write_text(
        render_scoop_manifest(
            version=version,
            artifact_url=artifact_url,
            artifact_sha256=sha256,
            homepage_url=homepage_url,
            repository_url=repository_url,
        ),
        encoding='utf-8',
    )

    result = {
        'version': version,
        'artifact_url': artifact_url,
        'artifact_sha256': sha256,
        'homebrew_formula': str(formula_path),
        'scoop_manifest': str(scoop_path),
    }
    result.update(_write_apt_repository(artifact_dir=artifact_dir, output_dir=output_dir, version=version, homepage_url=homepage_url))
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description='Render Homebrew, Scoop, and apt repository artifacts for the Axiom CLI release artifact.')
    parser.add_argument('--artifact-dir', default=str(DEFAULT_ARTIFACT_DIR), help='Directory containing release artifacts.')
    parser.add_argument('--output-dir', default=str(DEFAULT_OUTPUT_DIR), help='Directory where manifests will be written.')
    parser.add_argument('--repo-owner', required=True, help='GitHub repository owner.')
    parser.add_argument('--repo-name', required=True, help='GitHub repository name.')
    parser.add_argument('--tag-name', required=True, help='Git tag or release name backing the artifacts.')
    args = parser.parse_args()

    result = render_manifests(
        artifact_dir=Path(args.artifact_dir).resolve(),
        output_dir=Path(args.output_dir).resolve(),
        repo_owner=args.repo_owner,
        repo_name=args.repo_name,
        tag_name=args.tag_name,
    )
    for key, value in result.items():
        print(f'{key}={value}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
