from __future__ import annotations

from copy import deepcopy

from opentimestamps.core.notary import PendingAttestation
from opentimestamps.core.timestamp import Timestamp

from axiom_sdk import (
    FederatedAnchorManifest,
    anchor_federated_manifest,
    build_federated_anchor_manifest,
    lookup_federated_anchor_member,
    manifest_anchor_result,
    verify_federated_anchor_member,
)


class _FakeSubmitCalendar:
    def __init__(self, url: str):
        self.url = url

    def submit(self, digest: bytes, timeout=None):  # noqa: ANN001
        stamp = Timestamp(digest)
        stamp.attestations.add(PendingAttestation(f"{self.url}/pending"))
        return stamp


def _sample_members() -> list[dict[str, str]]:
    return [
        {
            "participant_id": "tenant-bravo",
            "record_hash": "b" * 64,
            "scope": "prod",
            "nonce": "11" * 16,
        },
        {
            "participant_id": "tenant-alpha",
            "record_hash": "a" * 64,
            "scope": "prod",
            "nonce": "22" * 16,
        },
        {
            "participant_id": "tenant-charlie",
            "record_hash": "c" * 64,
            "scope": "shadow",
            "nonce": "33" * 16,
        },
    ]


def test_build_federated_manifest_is_deterministic_across_input_order():
    members = _sample_members()
    manifest_a = build_federated_anchor_manifest(members)
    manifest_b = build_federated_anchor_manifest(list(reversed(members)))

    assert manifest_a.merkle_root == manifest_b.merkle_root
    assert [member.to_dict() for member in manifest_a.members] == [member.to_dict() for member in manifest_b.members]


def test_verify_federated_manifest_member_proofs_for_every_member():
    manifest = build_federated_anchor_manifest(_sample_members())

    assert manifest.member_count == 3
    for member in manifest.members:
        result = verify_federated_anchor_member(member, merkle_root=manifest.merkle_root)
        assert result.ok is True
        assert result.errors == ()


def test_verify_federated_manifest_detects_tampered_member_payload():
    manifest = build_federated_anchor_manifest(_sample_members())
    tampered_payload = deepcopy(manifest.members[0].to_dict())
    tampered_payload["record_hash"] = "d" * 64
    tampered_member = lookup_federated_anchor_member(
        FederatedAnchorManifest.from_dict(
            {
                **manifest.to_dict(),
                "members": [
                    tampered_payload,
                    *[member.to_dict() for member in manifest.members[1:]],
                ],
            }
        ),
        participant_id=tampered_payload["participant_id"],
        record_hash=tampered_payload["record_hash"],
        scope=tampered_payload["scope"],
    )

    result = verify_federated_anchor_member(tampered_member, merkle_root=manifest.merkle_root)

    assert result.ok is False
    assert "member commitment hash does not match the canonical participant payload" in result.errors
    assert "member proof does not resolve to the requested merkle root" in result.errors


def test_anchor_federated_manifest_preserves_receipt_and_decodes_to_anchor_result():
    manifest = build_federated_anchor_manifest(_sample_members())

    anchored_manifest = anchor_federated_manifest(
        manifest,
        calendars=["https://calendar.example"],
        calendar_factory=_FakeSubmitCalendar,
    )
    anchor_result = manifest_anchor_result(anchored_manifest)

    assert anchored_manifest.anchor_receipt is not None
    assert anchor_result is not None
    assert anchor_result.hash_hex == manifest.merkle_root
    assert anchor_result.status == "pending"
    assert anchor_result.pending_attestation_count == 1


def test_federated_manifest_round_trip_preserves_member_proofs():
    manifest = build_federated_anchor_manifest(_sample_members())

    restored = FederatedAnchorManifest.from_dict(manifest.to_dict())

    assert restored.to_dict() == manifest.to_dict()
