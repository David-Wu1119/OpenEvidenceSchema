from __future__ import annotations

import argparse
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
import shutil
import zipfile

SUBMISSIONS_ROOT = Path(__file__).resolve().parent
SDK_ROOT = SUBMISSIONS_ROOT.parent
DEFAULT_OUTPUT_DIR = SUBMISSIONS_ROOT / 'dist'

PACKAGES = {
    'naic': {
        'archive_name': 'naic-working-group-packet.zip',
        'manifest_name': 'naic_submission_manifest.json',
        'metadata': SUBMISSIONS_ROOT / 'naic_metadata.json',
        'cover_packet': SUBMISSIONS_ROOT / 'naic_working_group_packet.md',
    },
    'basel_occ': {
        'archive_name': 'basel-occ-working-group-packet.zip',
        'manifest_name': 'basel_occ_submission_manifest.json',
        'metadata': SUBMISSIONS_ROOT / 'basel_occ_metadata.json',
        'cover_packet': SUBMISSIONS_ROOT / 'basel_occ_working_group_packet.md',
    },
}

COMMON_ARTIFACTS = {
    'spec': SDK_ROOT / 'spec' / 'AEF-v1.0.md',
    'schema': SDK_ROOT / 'spec' / 'aef-record.schema.json',
    'crosswalk': SDK_ROOT / 'docs' / 'nist-ai-rmf-crosswalk.md',
    'iso_template': SDK_ROOT / 'templates' / 'iso_42001_attestation_pack.json',
    'paper': SDK_ROOT / 'paper' / 'manuscript.md',
    'paper_metadata': SDK_ROOT / 'paper' / 'metadata.json',
}


@dataclass(frozen=True)
class Artifact:
    label: str
    source_path: Path
    archive_path: str
    sha256: str
    size_bytes: int


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def _artifact(label: str, path: Path) -> Artifact:
    if not path.is_file():
        raise FileNotFoundError(f'missing submission artifact: {path}')
    if path.stat().st_size == 0:
        raise ValueError(f'empty submission artifact: {path}')
    return Artifact(
        label=label,
        source_path=path,
        archive_path=str(path.relative_to(SDK_ROOT)),
        sha256=_sha256(path),
        size_bytes=path.stat().st_size,
    )


def _load_metadata(path: Path) -> dict[str, object]:
    with path.open('r', encoding='utf-8') as handle:
        payload = json.load(handle)
    if payload.get('status') != 'submission_prep':
        raise ValueError(f'{path.name} must declare status=submission_prep')
    return payload


def build_submission_packages(output_dir: Path) -> dict[str, object]:
    output_dir.mkdir(parents=True, exist_ok=True)
    result: dict[str, object] = {}

    for key, package in PACKAGES.items():
        metadata = _load_metadata(package['metadata'])
        artifacts = [
            _artifact('metadata', package['metadata']),
            _artifact('cover_packet', package['cover_packet']),
            *[_artifact(label, path) for label, path in COMMON_ARTIFACTS.items()],
        ]
        manifest = {
            'target': metadata['target'],
            'slug': metadata['slug'],
            'status': metadata['status'],
            'title': metadata['title'],
            'artifacts': [
                {
                    'label': artifact.label,
                    'archive_path': artifact.archive_path,
                    'sha256': artifact.sha256,
                    'size_bytes': artifact.size_bytes,
                }
                for artifact in artifacts
            ],
        }
        manifest_path = output_dir / package['manifest_name']
        manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + '\n', encoding='utf-8')

        archive_path = output_dir / package['archive_name']
        if archive_path.exists():
            archive_path.unlink()
        with zipfile.ZipFile(archive_path, mode='w', compression=zipfile.ZIP_DEFLATED) as archive:
            for artifact in artifacts:
                archive.write(artifact.source_path, arcname=artifact.archive_path)
            archive.write(manifest_path, arcname=f'submissions/{package["manifest_name"]}')

        result[key] = {
            'archive_path': str(archive_path),
            'manifest_path': str(manifest_path),
            'artifact_count': len(artifacts),
        }

    return result


def main() -> int:
    parser = argparse.ArgumentParser(description='Build regulator submission-prep packages.')
    parser.add_argument('--output-dir', type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument('--clean', action='store_true')
    args = parser.parse_args()

    output_dir = args.output_dir.resolve()
    if args.clean and output_dir.exists():
        shutil.rmtree(output_dir)

    print(json.dumps(build_submission_packages(output_dir), indent=2, sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
