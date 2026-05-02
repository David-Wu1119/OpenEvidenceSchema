from __future__ import annotations

import json
from pathlib import Path
import sys
import zipfile

PAPER_ROOT = Path(__file__).resolve().parents[1]
if str(PAPER_ROOT) not in sys.path:
    sys.path.insert(0, str(PAPER_ROOT))

from build_paper_package import build_submission_package  # noqa: E402


def test_build_submission_package(tmp_path: Path) -> None:
    result = build_submission_package(tmp_path)

    archive_path = Path(result["archive_path"])
    manifest_path = Path(result["manifest_path"])
    abstract_path = Path(result["abstract_path"])

    assert archive_path.is_file()
    assert manifest_path.is_file()
    assert abstract_path.is_file()
    assert result["artifact_count"] >= 8

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["slug"] == "hash-chained-ai-evidence"
    assert manifest["status"] == "submission_package"
    assert any(item["archive_path"] == "paper/manuscript.md" for item in manifest["artifacts"])
    assert any(item["archive_path"] == "spec/AEF-v1.0.md" for item in manifest["artifacts"])

    with zipfile.ZipFile(archive_path) as archive:
      names = set(archive.namelist())
    assert "paper/manuscript.md" in names
    assert "paper/metadata.json" in names
    assert "paper/references.bib" in names
    assert "paper/CITATION.cff" in names
    assert "spec/AEF-v1.0.md" in names
    assert "paper/abstract.txt" in names
    assert "paper/submission_manifest.json" in names
