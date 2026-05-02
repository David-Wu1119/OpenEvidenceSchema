from __future__ import annotations

from uuid import uuid1, uuid4

import pytest

from axiom_sdk import Record, verify_chain


RESERVED_KIND_FIXTURES = [
    ("model.proposed", "model", {"owner": "owner@example.com", "intended_use": "triage"}),
    ("model.validated", "model", {"validator": "validator@example.com", "decision": "approve"}),
    ("model.approved", "model", {"approver": "approver@example.com", "signature_ref": "sig-1"}),
    ("model.deployed", "model", {"environment": "prod", "traffic_pct": 100}),
    ("model.retired", "model", {"reason": "superseded", "successor_model_id": "model-next"}),
    ("run.created", "run", {"dataset_refs": ["dataset-1"], "parameters": {"epochs": 3}}),
    ("run.completed", "run", {"metrics": {"accuracy": 0.98}, "duration_seconds": 42}),
    ("evidence.pack_exported", "evidence_pack", {"framework": "nist_ai_rmf", "included_items": ["binder"]}),
    ("evidence.pack_imported", "evidence_pack", {"source": "external", "validation_result": "ok"}),
    ("incident.opened", "incident", {"severity": "high", "scope": "prod"}),
    ("incident.closed", "incident", {"rca_ref": "rca-1", "capa_refs": ["capa-1"]}),
    ("vendor.intake", "vendor", {"vendor_name": "Acme AI", "capability": "ocr"}),
    ("waiver.granted", "waiver", {"scope": "model-release", "expiry": "2026-12-31"}),
    ("governance.approval", "approval", {"role": "risk", "approver": "risk@example.com"}),
    ("agent.action", "agent_run", {"tool": "search", "result": "ok", "policy_decision": "allow"}),
    ("policy.enforced", "policy", {"rule_id": "rule-1", "action": "allow", "context": {"surface": "api"}}),
]


def test_reserved_aef_kinds_roundtrip_and_verify():
    records = []
    previous_hash = None
    subject_id = "conformance-subject"
    for index, (kind, subject_type, payload) in enumerate(RESERVED_KIND_FIXTURES):
        record = Record.create(
            kind=kind,
            subject_id=subject_id,
            subject_type=subject_type,
            payload={"fixture_index": index, **payload},
            previous_hash=previous_hash,
            created_at=f"2026-04-22T13:{index:02d}:00+00:00",
            record_id=str(uuid4()),
        )
        reloaded = Record.from_json(record.to_json())
        assert reloaded == record
        records.append(record)
        previous_hash = record.hash

    result = verify_chain(records)
    assert result.ok is True
    assert result.errors == []


def test_record_id_must_be_uuidv4():
    with pytest.raises(ValueError, match="UUIDv4"):
        Record.create(
            kind="model.deployed",
            subject_id="model-1",
            subject_type="model",
            payload={"environment": "prod"},
            previous_hash=None,
            record_id=str(uuid1()),
            created_at="2026-04-22T13:00:00+00:00",
        )


@pytest.mark.parametrize("kind", ["x-acme.custom_audit", "x-demo.rule_event"])
def test_custom_kind_prefixes_are_allowed(kind: str):
    record = Record.create(
        kind=kind,
        subject_id="custom-subject",
        subject_type="custom",
        payload={"ok": True},
        previous_hash=None,
        created_at="2026-04-22T13:00:00+00:00",
    )
    assert record.kind == kind


@pytest.mark.parametrize("kind", ["custom.audit", "x-.broken", "x-acme.Broken", "agent.action.extra"])
def test_malformed_kinds_are_rejected(kind: str):
    with pytest.raises(ValueError, match="kind"):
        Record.create(
            kind=kind,
            subject_id="bad-kind",
            subject_type="custom",
            payload={"ok": True},
            previous_hash=None,
            created_at="2026-04-22T13:00:00+00:00",
        )
