from __future__ import annotations

import json
from pathlib import Path

import jsonschema

from axiom_sdk import Record
from axiom_sdk.canonical import RESERVED_KINDS


SPEC_DIR = Path(__file__).resolve().parents[2] / "spec"
SCHEMA_PATH = SPEC_DIR / "aef-record.schema.json"
SPEC_PATH = SPEC_DIR / "AEF-v1.0.md"


def _load_schema() -> dict[str, object]:
    return json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))


def _reserved_kind_enum(schema: dict[str, object]) -> set[str]:
    properties = schema["properties"]
    assert isinstance(properties, dict)
    kind = properties["kind"]
    assert isinstance(kind, dict)
    one_of = kind["oneOf"]
    assert isinstance(one_of, list)
    enum_entry = one_of[0]
    assert isinstance(enum_entry, dict)
    reserved = enum_entry["enum"]
    assert isinstance(reserved, list)
    return {str(item) for item in reserved}


def test_aef_record_schema_is_valid_draft_2020_12_schema():
    schema = _load_schema()

    jsonschema.Draft202012Validator.check_schema(schema)
    assert schema["$id"] == "https://axiom.dev/schemas/aef-record-v1.0.json"
    assert schema["title"] == "Axiom Evidence Format Record"


def test_sdk_created_record_validates_against_published_schema():
    schema = _load_schema()
    record = Record.create(
        kind="evidence.pack_exported",
        subject_id="packet-naic-claims-001",
        subject_type="evidence_pack",
        payload={
            "framework": "naic_model_bulletin",
            "exporter": "risk@example.test",
            "included_items": ["model-card", "vendor-soc2", "approval"],
        },
        previous_hash=None,
        created_at="2026-04-22T12:32:00Z",
        ledger_id="tenant-insurance-demo",
    )

    jsonschema.validate(record.model_dump(mode="json"), schema)


def test_custom_extension_kind_validates_against_published_schema():
    schema = _load_schema()
    record = Record.create(
        kind="x-acme.claims_reviewed",
        subject_id="claims-run-42",
        subject_type="run",
        payload={"reviewer": "mrm@example.test", "decision": "approved"},
        previous_hash="a" * 64,
        created_at="2026-04-22T12:33:00+00:00",
    )

    jsonschema.validate(record.model_dump(mode="json"), schema)


def test_schema_reserved_kinds_match_sdk_registry_and_spec_text():
    schema = _load_schema()
    schema_kinds = _reserved_kind_enum(schema)
    spec_text = SPEC_PATH.read_text(encoding="utf-8")

    assert schema_kinds == RESERVED_KINDS
    for kind in RESERVED_KINDS:
        assert f"`{kind}`" in spec_text
