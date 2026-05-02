from __future__ import annotations

import argparse
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
import shutil
import zipfile

PAPER_ROOT = Path(__file__).resolve().parent
SDK_ROOT = PAPER_ROOT.parent
DEFAULT_OUTPUT_DIR = PAPER_ROOT / "dist"
REQUIRED_ARTIFACTS = {
    "manuscript": PAPER_ROOT / "manuscript.md",
    "metadata": PAPER_ROOT / "metadata.json",
    "references": PAPER_ROOT / "references.bib",
    "citation": PAPER_ROOT / "CITATION.cff",
    "spec": SDK_ROOT / "spec" / "AEF-v1.0.md",
    "schema": SDK_ROOT / "spec" / "aef-record.schema.json",
    "conformance": SDK_ROOT / "conformance" / "README.md",
    "federated_anchor": SDK_ROOT / "docs" / "federated-anchor.md",
}


@dataclass(frozen=True)
class PackagedArtifact:
    label: str
    source_path: Path
    archive_path: str
    sha256: str
    size_bytes: int


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _load_metadata() -> dict[str, object]:
    metadata_path = REQUIRED_ARTIFACTS["metadata"]
    with metadata_path.open("r", encoding="utf-8") as handle:
        metadata = json.load(handle)
    if metadata.get("status") != "submission_package":
        raise ValueError("paper metadata must declare status=submission_package")
    if not isinstance(metadata.get("title"), str) or not str(metadata["title"]).strip():
        raise ValueError("paper metadata title is required")
    if not isinstance(metadata.get("abstract"), str) or not str(metadata["abstract"]).strip():
        raise ValueError("paper metadata abstract is required")
    return metadata


def _collect_artifacts() -> list[PackagedArtifact]:
    artifacts: list[PackagedArtifact] = []
    for label, source_path in REQUIRED_ARTIFACTS.items():
        if not source_path.is_file():
            raise FileNotFoundError(f"required paper artifact missing: {source_path}")
        if source_path.stat().st_size == 0:
            raise ValueError(f"required paper artifact is empty: {source_path}")
        relative_archive_path = str(source_path.relative_to(SDK_ROOT))
        artifacts.append(
            PackagedArtifact(
                label=label,
                source_path=source_path,
                archive_path=relative_archive_path,
                sha256=_sha256_file(source_path),
                size_bytes=source_path.stat().st_size,
            )
        )
    return artifacts


def build_submission_package(output_dir: Path) -> dict[str, object]:
    output_dir.mkdir(parents=True, exist_ok=True)
    metadata = _load_metadata()
    artifacts = _collect_artifacts()

    abstract_text = str(metadata["abstract"]).strip() + "\n"
    abstract_path = output_dir / "abstract.txt"
    abstract_path.write_text(abstract_text, encoding="utf-8")

    manifest = {
        "title": metadata["title"],
        "slug": metadata["slug"],
        "status": metadata["status"],
        "authors": metadata["authors"],
        "keywords": metadata["keywords"],
        "artifacts": [
            {
                "label": artifact.label,
                "archive_path": artifact.archive_path,
                "sha256": artifact.sha256,
                "size_bytes": artifact.size_bytes,
            }
            for artifact in artifacts
        ],
    }
    manifest_path = output_dir / "submission_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    archive_path = output_dir / "hash-chained-ai-evidence-paper.zip"
    if archive_path.exists():
        archive_path.unlink()
    with zipfile.ZipFile(archive_path, mode="w", compression=zipfile.ZIP_DEFLATED) as archive:
        for artifact in artifacts:
            archive.write(artifact.source_path, arcname=artifact.archive_path)
        archive.write(abstract_path, arcname="paper/abstract.txt")
        archive.write(manifest_path, arcname="paper/submission_manifest.json")

    return {
        "archive_path": str(archive_path),
        "manifest_path": str(manifest_path),
        "abstract_path": str(abstract_path),
        "artifact_count": len(artifacts),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Build the Hash-chained AI Evidence paper package.")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--clean", action="store_true", help="Remove and recreate the output directory before building.")
    args = parser.parse_args()

    output_dir = args.output_dir.resolve()
    if args.clean and output_dir.exists():
        shutil.rmtree(output_dir)

    result = build_submission_package(output_dir)
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
