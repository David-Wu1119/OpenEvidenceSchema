from __future__ import annotations

from cryptography.hazmat.primitives.asymmetric import ed25519

from axiom_sdk import Ed25519Signer, Record, verify_chain


def test_verify_chain_happy_path_and_tamper_detection():
    private_key = ed25519.Ed25519PrivateKey.generate()
    public_key = private_key.public_key()
    signer = Ed25519Signer(private_key)

    r1 = Record.create(
        kind="model.deployed",
        subject_id="model-1",
        subject_type="model",
        payload={"traffic_pct": 10},
        previous_hash=None,
        signer=signer,
        created_at="2026-04-22T12:00:00+00:00",
    )
    r2 = Record.create(
        kind="model.deployed",
        subject_id="model-1",
        subject_type="model",
        payload={"traffic_pct": 100},
        previous_hash=r1.hash,
        signer=signer,
        created_at="2026-04-22T12:01:00+00:00",
    )

    result = verify_chain([r1, r2], pubkey_resolver=lambda _record: public_key)
    assert result.ok is True
    assert result.errors == []

    tampered_payload = r2.model_copy(deep=True)
    tampered_payload.payload["traffic_pct"] = 75
    broken_link = r2.model_copy(update={"previous_hash": "0" * 64})
    bad_hash = r2.model_copy(update={"hash": "f" * 64})

    tampered_result = verify_chain([r1, tampered_payload], pubkey_resolver=lambda _record: public_key)
    assert tampered_result.ok is False
    assert {error.reason.split(":", 1)[0] for error in tampered_result.errors} == {"hash_mismatch"}

    broken_link_result = verify_chain([r1, broken_link], pubkey_resolver=lambda _record: public_key)
    assert broken_link_result.ok is False
    assert {error.reason.split(":", 1)[0] for error in broken_link_result.errors} == {"hash_mismatch", "broken_previous_hash_link"}

    bad_hash_result = verify_chain([r1, bad_hash], pubkey_resolver=lambda _record: public_key)
    assert bad_hash_result.ok is False
    assert {error.reason.split(":", 1)[0] for error in bad_hash_result.errors} == {"hash_mismatch", "invalid_signature"}
