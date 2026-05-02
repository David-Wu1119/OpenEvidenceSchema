from __future__ import annotations

from axiom_sdk import Record, compute_hash


def test_record_roundtrip_is_stable():
    record = Record.create(
        kind="run.completed",
        subject_id="run-123",
        subject_type="run",
        payload={"metrics": {"f1": 0.98}, "artifacts": ["weights.bin"]},
        previous_hash="a" * 64,
        created_at="2026-04-22T12:30:00+00:00",
    )
    reloaded = Record.from_json(record.to_json())

    assert reloaded == record
    assert compute_hash(
        kind=reloaded.kind,
        subject_id=reloaded.subject_id,
        subject_type=reloaded.subject_type,
        payload=reloaded.payload,
        created_at=reloaded.created_at,
        previous_hash=reloaded.previous_hash,
    ) == record.hash
