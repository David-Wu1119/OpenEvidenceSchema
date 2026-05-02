from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from axiom_sdk import (
    AEF_SCHEMA_ID,
    AEF_SPEC_VERSION,
    SUPPORTED_AEF_VERSIONS,
    AEFVersionError,
    Record,
    ensure_supported_aef_version,
    is_supported_aef_version,
    schema_id_for_version,
    verify_chain,
)

SPEC_DIR = Path(__file__).resolve().parents[2] / "spec"
SCHEMA_PATH = SPEC_DIR / "aef-record.schema.json"


def test_version_constants_match_published_schema() -> None:
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))

    assert AEF_SPEC_VERSION == "1.0"
    assert SUPPORTED_AEF_VERSIONS == ("1.0",)
    assert schema_id_for_version(AEF_SPEC_VERSION) == AEF_SCHEMA_ID
    assert schema["$id"] == AEF_SCHEMA_ID
    assert schema["properties"]["aef_version"]["const"] == AEF_SPEC_VERSION


def test_version_helpers_fail_closed_for_unknown_versions() -> None:
    assert ensure_supported_aef_version("1.0") == "1.0"
    assert is_supported_aef_version("1.0") is True
    assert is_supported_aef_version("2.0") is False

    with pytest.raises(AEFVersionError):
        schema_id_for_version("2.0")


def test_record_rejects_unsupported_aef_version() -> None:
    record = Record.create(
        kind="run.created",
        subject_id="run-123",
        subject_type="run",
        payload={"dataset": "claims.csv"},
        previous_hash=None,
        created_at="2026-04-28T12:00:00Z",
    )
    payload = record.model_dump(mode="json")
    payload["aef_version"] = "2.0"

    with pytest.raises(ValidationError, match="unsupported AEF version"):
        Record.model_validate(payload)


def test_verify_chain_rejects_unsupported_aef_version() -> None:
    record = Record.create(
        kind="run.completed",
        subject_id="run-123",
        subject_type="run",
        payload={"metrics": {"f1": 0.92}},
        previous_hash=None,
        created_at="2026-04-28T12:01:00Z",
    )
    payload = record.model_dump(mode="json")
    payload["aef_version"] = "0.9"

    result = verify_chain([payload])

    assert result.ok is False
    assert result.errors[0].reason.startswith("invalid_record:")
    assert "unsupported AEF version" in result.errors[0].reason
