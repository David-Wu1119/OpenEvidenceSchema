from __future__ import annotations

import base64
import re
from dataclasses import dataclass
from typing import Any, Callable

from .errors import AnchoringError

_HEX_64_RE = re.compile(r"^[0-9a-f]{64}$")


def _require_ots() -> dict[str, Any]:
    try:
        from opentimestamps.calendar import DEFAULT_AGGREGATORS, CommitmentNotFoundError, RemoteCalendar
        from opentimestamps.core.notary import PendingAttestation
        from opentimestamps.core.op import OpSHA256
        from opentimestamps.core.serialize import BytesDeserializationContext, BytesSerializationContext
        from opentimestamps.core.timestamp import DetachedTimestampFile, Timestamp
    except ImportError as exc:
        raise AnchoringError(
            "OpenTimestamps support requires the anchoring extra: pip install axiom-sdk[anchoring]"
        ) from exc

    return {
        "DEFAULT_AGGREGATORS": DEFAULT_AGGREGATORS,
        "CommitmentNotFoundError": CommitmentNotFoundError,
        "RemoteCalendar": RemoteCalendar,
        "PendingAttestation": PendingAttestation,
        "OpSHA256": OpSHA256,
        "BytesDeserializationContext": BytesDeserializationContext,
        "BytesSerializationContext": BytesSerializationContext,
        "DetachedTimestampFile": DetachedTimestampFile,
        "Timestamp": Timestamp,
    }


def _normalize_hash_hex(hash_hex: str) -> str:
    if not isinstance(hash_hex, str) or not _HEX_64_RE.fullmatch(hash_hex):
        raise AnchoringError("hash_hex must be a lowercase 64-character SHA-256 hex string")
    return hash_hex


def _iter_attestations(timestamp: Any):
    for attestation in getattr(timestamp, "attestations", set()):
        yield attestation
    for child in getattr(timestamp, "ops", {}).values():
        yield from _iter_attestations(child)


def _serialize_detached_timestamp(detached: Any, serializer_cls: Any) -> bytes:
    context = serializer_cls()
    detached.serialize(context)
    return context.getbytes()


def deserialize_anchor_proof(proof_bytes: bytes) -> Any:
    ots = _require_ots()
    if not isinstance(proof_bytes, (bytes, bytearray)) or not proof_bytes:
        raise AnchoringError("proof_bytes must be non-empty bytes")
    context = ots["BytesDeserializationContext"](bytes(proof_bytes))
    return ots["DetachedTimestampFile"].deserialize(context)


@dataclass(frozen=True)
class AnchorResult:
    hash_hex: str
    proof_bytes: bytes
    status: str
    pending_attestation_count: int
    confirmed_attestation_count: int
    successful_calendars: tuple[str, ...]
    failures: tuple[str, ...]

    @property
    def proof_base64(self) -> str:
        return base64.b64encode(self.proof_bytes).decode("ascii")

    def to_dict(self) -> dict[str, Any]:
        return {
            "hash_hex": self.hash_hex,
            "status": self.status,
            "pending_attestation_count": self.pending_attestation_count,
            "confirmed_attestation_count": self.confirmed_attestation_count,
            "successful_calendars": list(self.successful_calendars),
            "failures": list(self.failures),
            "proof_base64": self.proof_base64,
        }


def _build_result(
    *,
    hash_hex: str,
    detached: Any,
    proof_bytes: bytes,
    successful_calendars: list[str],
    failures: list[str],
) -> AnchorResult:
    ots = _require_ots()
    pending_cls = ots["PendingAttestation"]
    pending_count = 0
    confirmed_count = 0
    for attestation in _iter_attestations(detached.timestamp):
        if isinstance(attestation, pending_cls):
            pending_count += 1
        else:
            confirmed_count += 1
    if confirmed_count > 0:
        status = "confirmed"
    elif pending_count > 0:
        status = "pending"
    else:
        status = "unattested"
    return AnchorResult(
        hash_hex=hash_hex,
        proof_bytes=proof_bytes,
        status=status,
        pending_attestation_count=pending_count,
        confirmed_attestation_count=confirmed_count,
        successful_calendars=tuple(successful_calendars),
        failures=tuple(failures),
    )


def anchor_hash(
    hash_hex: str,
    *,
    calendars: list[str] | tuple[str, ...] | None = None,
    timeout: int | float | None = 10,
    user_agent: str = "axiom-sdk",
    calendar_factory: Callable[[str], Any] | None = None,
) -> AnchorResult:
    normalized_hash = _normalize_hash_hex(hash_hex)
    ots = _require_ots()
    digest = bytes.fromhex(normalized_hash)
    timestamp = ots["Timestamp"](digest)
    successful_calendars: list[str] = []
    failures: list[str] = []

    calendar_urls = list(calendars or ots["DEFAULT_AGGREGATORS"])
    if not calendar_urls:
        raise AnchoringError("at least one calendar URL is required")

    for calendar_url in calendar_urls:
        calendar = (
            calendar_factory(calendar_url)
            if calendar_factory is not None
            else ots["RemoteCalendar"](calendar_url, user_agent=user_agent)
        )
        try:
            submitted = calendar.submit(digest, timeout=timeout)
            timestamp.merge(submitted)
            successful_calendars.append(calendar_url)
        except Exception as exc:
            failures.append(f"{calendar_url}: {exc}")

    if not successful_calendars:
        raise AnchoringError("all calendar submissions failed: " + "; ".join(failures))

    detached = ots["DetachedTimestampFile"](ots["OpSHA256"](), timestamp)
    proof_bytes = _serialize_detached_timestamp(detached, ots["BytesSerializationContext"])
    return _build_result(
        hash_hex=normalized_hash,
        detached=detached,
        proof_bytes=proof_bytes,
        successful_calendars=successful_calendars,
        failures=failures,
    )


def refresh_anchor_proof(
    proof_bytes: bytes,
    *,
    calendars: list[str] | tuple[str, ...] | None = None,
    timeout: int | float | None = 10,
    user_agent: str = "axiom-sdk",
    calendar_factory: Callable[[str], Any] | None = None,
) -> AnchorResult:
    ots = _require_ots()
    detached = deserialize_anchor_proof(proof_bytes)
    hash_hex = detached.file_digest.hex()
    successful_calendars: list[str] = []
    failures: list[str] = []

    calendar_urls = list(calendars or ots["DEFAULT_AGGREGATORS"])
    if not calendar_urls:
        raise AnchoringError("at least one calendar URL is required")

    for calendar_url in calendar_urls:
        calendar = (
            calendar_factory(calendar_url)
            if calendar_factory is not None
            else ots["RemoteCalendar"](calendar_url, user_agent=user_agent)
        )
        try:
            fetched = calendar.get_timestamp(detached.file_digest, timeout=timeout)
            detached.timestamp.merge(fetched)
            successful_calendars.append(calendar_url)
        except ots["CommitmentNotFoundError"] as exc:
            failures.append(f"{calendar_url}: {exc.reason}")
        except Exception as exc:
            failures.append(f"{calendar_url}: {exc}")

    proof_bytes_refreshed = _serialize_detached_timestamp(detached, ots["BytesSerializationContext"])
    return _build_result(
        hash_hex=hash_hex,
        detached=detached,
        proof_bytes=proof_bytes_refreshed,
        successful_calendars=successful_calendars,
        failures=failures,
    )
