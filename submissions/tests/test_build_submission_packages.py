from __future__ import annotations

import json
from pathlib import Path
import sys
import zipfile

SUBMISSIONS_ROOT = Path(__file__).resolve().parents[1]
if str(SUBMISSIONS_ROOT) not in sys.path:
    sys.path.insert(0, str(SUBMISSIONS_ROOT))

from build_submission_packages import build_submission_packages  # noqa: E402


def test_build_submission_packages(tmp_path: Path) -> None:
    result = build_submission_packages(tmp_path)

    assert set(result.keys()) == {'naic', 'basel_occ'}

    for key, archive_name, manifest_name in (
        ('naic', 'naic-working-group-packet.zip', 'naic_submission_manifest.json'),
        ('basel_occ', 'basel-occ-working-group-packet.zip', 'basel_occ_submission_manifest.json'),
    ):
        archive_path = Path(result[key]['archive_path'])
        manifest_path = Path(result[key]['manifest_path'])
        assert archive_path.name == archive_name
        assert manifest_path.name == manifest_name
        assert archive_path.is_file()
        assert manifest_path.is_file()
        manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
        assert manifest['status'] == 'submission_prep'
        assert manifest['artifacts']

        with zipfile.ZipFile(archive_path) as archive:
            names = set(archive.namelist())
        assert 'spec/AEF-v1.0.md' in names
        assert 'spec/aef-record.schema.json' in names
        assert 'docs/nist-ai-rmf-crosswalk.md' in names
        assert 'templates/iso_42001_attestation_pack.json' in names
        assert 'paper/manuscript.md' in names
