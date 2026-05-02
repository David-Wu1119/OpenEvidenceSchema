from __future__ import annotations

import gzip
import importlib.util
import zipfile
from pathlib import Path

MODULE_PATH = Path(__file__).resolve().parents[1] / 'render_cli_manifests.py'
SPEC = importlib.util.spec_from_file_location('axiom_render_cli_manifests', MODULE_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC is not None and SPEC.loader is not None
SPEC.loader.exec_module(MODULE)
render_manifests = MODULE.render_manifests
homebrew_test_record = MODULE._homebrew_test_record


def test_render_manifests(tmp_path: Path):
    artifact_dir = tmp_path / 'artifacts'
    artifact_dir.mkdir()
    zip_path = artifact_dir / 'axiom-cli-0.1.0.zip'
    with zipfile.ZipFile(zip_path, 'w') as archive:
        archive.writestr('lib/axiom_sdk/__init__.py', '__all__ = []\n')
        archive.writestr('axiom', '#!/usr/bin/env bash\n')
        archive.writestr('axiom.cmd', '@echo off\r\n')

    deb_path = artifact_dir / 'axiom-cli_0.1.0_all.deb'
    deb_path.write_bytes(b'!<arch>\nplaceholder')

    output_dir = tmp_path / 'manifests'
    result = render_manifests(
        artifact_dir=artifact_dir,
        output_dir=output_dir,
        repo_owner='David-Wu1119',
        repo_name='OpenEvidenceSchema',
        tag_name='axiom-sdk-v0.1.0',
    )

    formula = Path(result['homebrew_formula']).read_text(encoding='utf-8')
    manifest = Path(result['scoop_manifest']).read_text(encoding='utf-8')
    packages = Path(result['apt_packages']).read_text(encoding='utf-8')
    release_text = Path(result['apt_release']).read_text(encoding='utf-8')
    with gzip.open(result['apt_packages_gz'], 'rt', encoding='utf-8') as handle:
        packages_gz = handle.read()

    assert 'class Axiom < Formula' in formula
    assert 'axiom-cli-0.1.0.zip' in formula
    assert 'python@3.11' in formula
    assert homebrew_test_record()['hash'] in formula
    assert '"reason": "hash_mismatch"' not in formula
    assert '"depends": "python"' in manifest
    assert 'axiom-sdk-v0.1.0' in manifest
    assert 'Package: axiom-cli' in packages
    assert 'Filename: pool/main/a/axiom-cli/axiom-cli_0.1.0_all.deb' in packages
    assert packages == packages_gz
    assert 'Suite: stable' in release_text
    assert 'main/binary-all/Packages.gz' in release_text
