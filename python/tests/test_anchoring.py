from __future__ import annotations

import pytest

from opentimestamps.core.notary import BitcoinBlockHeaderAttestation, PendingAttestation
from opentimestamps.core.timestamp import DetachedTimestampFile, Timestamp

from axiom_sdk.anchoring import anchor_hash, deserialize_anchor_proof, refresh_anchor_proof


class _FakeSubmitCalendar:
    def __init__(self, url: str):
        self.url = url

    def submit(self, digest: bytes, timeout=None):  # noqa: ANN001
        stamp = Timestamp(digest)
        stamp.attestations.add(PendingAttestation(f"{self.url}/pending"))
        return stamp


class _FakeRefreshCalendar:
    def __init__(self, url: str):
        self.url = url

    def get_timestamp(self, commitment: bytes, timeout=None):  # noqa: ANN001
        stamp = Timestamp(commitment)
        stamp.attestations.add(BitcoinBlockHeaderAttestation(900000))
        return stamp


def test_anchor_hash_creates_pending_detached_proof():
    result = anchor_hash(
        "a" * 64,
        calendars=["https://calendar.example"],
        calendar_factory=_FakeSubmitCalendar,
    )

    assert result.status == "pending"
    assert result.pending_attestation_count == 1
    assert result.confirmed_attestation_count == 0
    assert result.successful_calendars == ("https://calendar.example",)
    assert result.failures == ()

    detached = deserialize_anchor_proof(result.proof_bytes)
    assert isinstance(detached, DetachedTimestampFile)
    assert detached.file_digest.hex() == "a" * 64


def test_refresh_anchor_proof_merges_confirmed_attestation():
    anchored = anchor_hash(
        "b" * 64,
        calendars=["https://calendar.example"],
        calendar_factory=_FakeSubmitCalendar,
    )

    refreshed = refresh_anchor_proof(
        anchored.proof_bytes,
        calendars=["https://calendar.example"],
        calendar_factory=_FakeRefreshCalendar,
    )

    assert refreshed.status == "confirmed"
    assert refreshed.confirmed_attestation_count == 1
    assert refreshed.pending_attestation_count == 1
    assert refreshed.successful_calendars == ("https://calendar.example",)


def test_anchor_hash_rejects_invalid_hash():
    with pytest.raises(Exception, match="hash_hex"):
        anchor_hash("not-a-hash", calendars=["https://calendar.example"], calendar_factory=_FakeSubmitCalendar)
