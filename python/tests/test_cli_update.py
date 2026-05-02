from __future__ import annotations

import json
import sys
from pathlib import Path

from axiom_sdk.cli import main


def test_cli_update_check_outputs_update_status(tmp_path: Path, capsys, monkeypatch) -> None:
    manifest_path = tmp_path / "update.json"
    manifest_path.write_text(
        json.dumps(
            {
                "version": "0.2.0",
                "download_url": "https://example.com/axiom-cli-0.2.0.zip",
                "sha256": "b" * 64,
                "published_at": "2026-04-28T00:00:00Z",
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(
        sys,
        "argv",
        ["axiom", "update-check", "--manifest-path", str(manifest_path), "--current-version", "0.1.0"],
    )

    assert main() == 0

    payload = json.loads(capsys.readouterr().out)
    assert payload["current_version"] == "0.1.0"
    assert payload["latest_version"] == "0.2.0"
    assert payload["update_available"] is True
    assert payload["download_url"] == "https://example.com/axiom-cli-0.2.0.zip"


def test_cli_update_check_records_opt_in_telemetry(tmp_path: Path, capsys, monkeypatch) -> None:
    manifest_path = tmp_path / "update.json"
    telemetry_path = tmp_path / "telemetry.jsonl"
    manifest_path.write_text(json.dumps({"version": "0.1.0"}), encoding="utf-8")
    monkeypatch.setenv("AXIOM_CLI_TELEMETRY", "true")
    monkeypatch.setenv("AXIOM_CLI_TELEMETRY_FILE", str(telemetry_path))
    monkeypatch.setattr(sys, "argv", ["axiom", "update-check", "--manifest-path", str(manifest_path)])

    assert main() == 0
    assert json.loads(capsys.readouterr().out)["update_available"] is False

    event = json.loads(telemetry_path.read_text(encoding="utf-8"))
    assert event["event"] == "axiom.cli.command"
    assert event["command"] == "update-check"
    assert event["exit_code"] == 0
