from __future__ import annotations

from axiom_sdk import canonical_body, compute_hash


VECTORS = [
    {
        "fields": {
            "kind": "model.deployed",
            "subject_id": "model-123",
            "subject_type": "model",
            "payload": {
                "name": "café",
                "metrics": {"latency_ms": 12.5, "passed": True},
                "tags": ["prod", "eu"],
            },
            "created_at": "2026-04-22T12:30:00+00:00",
            "previous_hash": None,
        },
        "expected_hash": "c23febcfc574a5a5d9e3349144f449107890ce6a36bfa7dd271ad3e237ea88e9",
    },
    {
        "fields": {
            "kind": "run.completed",
            "subject_id": "run-456",
            "subject_type": "run",
            "payload": {"step": 2, "nested": {"alpha": 1, "beta": ["x", 2, None]}},
            "created_at": "2026-04-22T12:31:00+00:00",
            "previous_hash": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
        },
        "expected_hash": "786c02c4f7f43576223ca9a85a9fc8c5be712d48208c6d6baa260ecf4e6af3de",
    },
    {
        "fields": {
            "kind": "evidence.pack_exported",
            "subject_id": "pack-789",
            "subject_type": "evidence_pack",
            "payload": {
                "exporter": "alice@example.com",
                "framework": "nist_ai_rmf",
                "notes": "Δ review",
            },
            "created_at": "2026-04-22T12:32:00+00:00",
            "previous_hash": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
        },
        "expected_hash": "6c350876612f16df428a36b7e5febd51f8badd88cb4286c20130b49d2277a6bf",
    },
]


def test_canonical_hash_fixture_vectors_are_stable():
    for vector in VECTORS:
        assert compute_hash(**vector["fields"]) == vector["expected_hash"]


def test_canonical_body_uses_compact_utf8_json():
    body = canonical_body(**VECTORS[0]["fields"]).decode("utf-8")
    assert '"name":"café"' in body
    assert ": " not in body
    assert ", " not in body
