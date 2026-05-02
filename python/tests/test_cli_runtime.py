from __future__ import annotations

import json
from pathlib import Path

import pytest

from axiom_sdk.cli_runtime import (
    CliRuntimeError,
    build_update_status,
    emit_cli_telemetry,
    load_update_manifest,
    telemetry_enabled,
)


def test_build_update_status_detects_newer_release() -> None:
    status = build_update_status(
        {
            "version": "0.2.0",
            "download_url": "https://example.com/axiom-cli-0.2.0.zip",
            "sha256": "a" * 64,
            "published_at": "2026-04-28T00:00:00Z",
        },
        current_version="0.1.0",
    )

    assert status.update_available is True
    assert status.latest_version == "0.2.0"
    assert status.install_hint is not None


def test_build_update_status_rejects_unsafe_manifest() -> None:
    with pytest.raises(CliRuntimeError, match="download_url must use https"):
        build_update_status({"version": "0.2.0", "download_url": "http://example.com/axiom.zip"})

    with pytest.raises(CliRuntimeError, match="sha256"):
        build_update_status({"version": "0.2.0", "sha256": "short"})


def test_load_update_manifest_from_path(tmp_path: Path) -> None:
    manifest_path = tmp_path / "update.json"
    manifest_path.write_text(json.dumps({"version": "0.2.0"}), encoding="utf-8")

    assert load_update_manifest(path=str(manifest_path)) == {"version": "0.2.0"}


def test_telemetry_is_opt_in_and_writes_anonymous_jsonl(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    telemetry_path = tmp_path / "telemetry.jsonl"
    monkeypatch.delenv("AXIOM_CLI_TELEMETRY", raising=False)

    assert telemetry_enabled() is False
    assert emit_cli_telemetry("verify", 0, path=str(telemetry_path)) is False
    assert not telemetry_path.exists()

    assert emit_cli_telemetry("verify", 0, enabled=True, path=str(telemetry_path)) is True

    payload = json.loads(telemetry_path.read_text(encoding="utf-8"))
    assert payload["event"] == "axiom.cli.command"
    assert payload["command"] == "verify"
    assert payload["exit_code"] == 0
    assert "python_version" in payload
    assert "user" not in payload
