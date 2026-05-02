from __future__ import annotations

import base64
import hashlib
import json
import secrets
from dataclasses import dataclass, field
from typing import Any, Callable, Iterable, Mapping

from .anchoring import AnchorResult, anchor_hash
from .errors import AnchoringError

_HEX_64_CHARS = set("0123456789abcdef")
_MANIFEST_VERSION = "federated-anchor-v1"


def _require_hash_hex(value: str, field_name: str) -> str:
    normalized = str(value).strip().lower()
    if len(normalized) != 64 or any(char not in _HEX_64_CHARS for char in normalized):
        raise AnchoringError(f"{field_name} must be a lowercase 64-character SHA-256 hex string")
    return normalized


def _require_text(value: str, field_name: str) -> str:
    normalized = str(value).strip()
    if not normalized:
        raise AnchoringError(f"{field_name} must not be blank")
    return normalized


def _require_nonce_hex(value: str, field_name: str = "nonce") -> str:
    normalized = str(value).strip().lower()
    if len(normalized) < 16 or len(normalized) % 2 != 0:
        raise AnchoringError(f"{field_name} must be an even-length hex string with at least 16 characters")
    if any(char not in _HEX_64_CHARS for char in normalized):
        raise AnchoringError(f"{field_name} must contain only lowercase hex characters")
    return normalized


def _canonical_member_bytes(*, participant_id: str, record_hash: str, scope: str, nonce: str) -> bytes:
    body = {
        "nonce": nonce,
        "participant_id": participant_id,
        "record_hash": record_hash,
        "scope": scope,
    }
    return json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def _hash_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def _combine_hashes(left_hash: str, right_hash: str) -> str:
    return _hash_bytes(bytes.fromhex(left_hash) + bytes.fromhex(right_hash))


def _normalize_member_mapping(
    raw: Mapping[str, Any],
    nonce_factory: Callable[[], str],
) -> FederatedAnchorMember:
    participant_id = _require_text(raw.get("participant_id", ""), "participant_id")
    record_hash = _require_hash_hex(raw.get("record_hash", ""), "record_hash")
    scope = _require_text(raw.get("scope", "default"), "scope")
    nonce = _require_nonce_hex(raw.get("nonce") or nonce_factory())
    commitment_hash = _hash_bytes(
        _canonical_member_bytes(
            participant_id=participant_id,
            record_hash=record_hash,
            scope=scope,
            nonce=nonce,
        )
    )
    return FederatedAnchorMember(
        participant_id=participant_id,
        record_hash=record_hash,
        scope=scope,
        nonce=nonce,
        commitment_hash=commitment_hash,
    )


@dataclass(frozen=True)
class FederatedAnchorProofStep:
    side: str
    sibling_hash: str

    def __post_init__(self) -> None:
        if self.side not in {"left", "right"}:
            raise AnchoringError("proof side must be 'left' or 'right'")
        object.__setattr__(self, "sibling_hash", _require_hash_hex(self.sibling_hash, "sibling_hash"))

    def to_dict(self) -> dict[str, str]:
        return {
            "side": self.side,
            "sibling_hash": self.sibling_hash,
        }

    @classmethod
    def from_dict(cls, payload: Mapping[str, Any]) -> FederatedAnchorProofStep:
        return cls(
            side=_require_text(payload.get("side", ""), "side"),
            sibling_hash=_require_hash_hex(payload.get("sibling_hash", ""), "sibling_hash"),
        )


@dataclass(frozen=True)
class FederatedAnchorMember:
    participant_id: str
    record_hash: str
    scope: str
    nonce: str
    commitment_hash: str
    proof: tuple[FederatedAnchorProofStep, ...] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        object.__setattr__(self, "participant_id", _require_text(self.participant_id, "participant_id"))
        object.__setattr__(self, "record_hash", _require_hash_hex(self.record_hash, "record_hash"))
        object.__setattr__(self, "scope", _require_text(self.scope, "scope"))
        object.__setattr__(self, "nonce", _require_nonce_hex(self.nonce))
        object.__setattr__(self, "commitment_hash", _require_hash_hex(self.commitment_hash, "commitment_hash"))
        object.__setattr__(self, "proof", tuple(self.proof))

    def to_dict(self) -> dict[str, Any]:
        return {
            "participant_id": self.participant_id,
            "record_hash": self.record_hash,
            "scope": self.scope,
            "nonce": self.nonce,
            "commitment_hash": self.commitment_hash,
            "proof": [step.to_dict() for step in self.proof],
        }

    @classmethod
    def from_dict(cls, payload: Mapping[str, Any]) -> FederatedAnchorMember:
        return cls(
            participant_id=_require_text(payload.get("participant_id", ""), "participant_id"),
            record_hash=_require_hash_hex(payload.get("record_hash", ""), "record_hash"),
            scope=_require_text(payload.get("scope", "default"), "scope"),
            nonce=_require_nonce_hex(payload.get("nonce", "")),
            commitment_hash=_require_hash_hex(payload.get("commitment_hash", ""), "commitment_hash"),
            proof=tuple(FederatedAnchorProofStep.from_dict(step) for step in payload.get("proof", []) or []),
        )


@dataclass(frozen=True)
class FederatedAnchorManifest:
    version: str
    merkle_root: str
    member_count: int
    members: tuple[FederatedAnchorMember, ...]
    anchor_receipt: dict[str, Any] | None = None

    def __post_init__(self) -> None:
        if self.version != _MANIFEST_VERSION:
            raise AnchoringError(f"version must be {_MANIFEST_VERSION}")
        object.__setattr__(self, "merkle_root", _require_hash_hex(self.merkle_root, "merkle_root"))
        object.__setattr__(self, "members", tuple(self.members))
        if self.member_count != len(self.members):
            raise AnchoringError("member_count does not match the number of members")
        if self.anchor_receipt is not None and not isinstance(self.anchor_receipt, dict):
            raise AnchoringError("anchor_receipt must be a dictionary when present")

    def to_dict(self) -> dict[str, Any]:
        payload = {
            "version": self.version,
            "merkle_root": self.merkle_root,
            "member_count": self.member_count,
            "members": [member.to_dict() for member in self.members],
        }
        if self.anchor_receipt is not None:
            payload["anchor_receipt"] = self.anchor_receipt
        return payload

    @classmethod
    def from_dict(cls, payload: Mapping[str, Any]) -> FederatedAnchorManifest:
        members = tuple(FederatedAnchorMember.from_dict(item) for item in payload.get("members", []) or [])
        member_count = int(payload.get("member_count", len(members)))
        return cls(
            version=_require_text(payload.get("version", ""), "version"),
            merkle_root=_require_hash_hex(payload.get("merkle_root", ""), "merkle_root"),
            member_count=member_count,
            members=members,
            anchor_receipt=payload.get("anchor_receipt") if isinstance(payload.get("anchor_receipt"), dict) else None,
        )


@dataclass(frozen=True)
class FederatedAnchorVerificationResult:
    ok: bool
    computed_commitment_hash: str
    computed_merkle_root: str
    errors: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "computed_commitment_hash": self.computed_commitment_hash,
            "computed_merkle_root": self.computed_merkle_root,
            "errors": list(self.errors),
        }


def _build_merkle_root_and_proofs(commitments: list[str]) -> tuple[str, list[tuple[FederatedAnchorProofStep, ...]]]:
    if not commitments:
        raise AnchoringError("at least one federated member is required")

    if len(commitments) == 1:
        return commitments[0], [tuple()]

    proofs: list[list[FederatedAnchorProofStep]] = [[] for _ in commitments]
    level: list[tuple[str, list[int]]] = [(commitment, [index]) for index, commitment in enumerate(commitments)]

    while len(level) > 1:
        next_level: list[tuple[str, list[int]]] = []
        cursor = 0
        while cursor < len(level):
            left_hash, left_indexes = level[cursor]
            if cursor + 1 < len(level):
                right_hash, right_indexes = level[cursor + 1]
                for member_index in left_indexes:
                    proofs[member_index].append(FederatedAnchorProofStep(side="right", sibling_hash=right_hash))
                for member_index in right_indexes:
                    proofs[member_index].append(FederatedAnchorProofStep(side="left", sibling_hash=left_hash))
                parent_indexes = left_indexes + right_indexes
            else:
                right_hash = left_hash
                for member_index in left_indexes:
                    proofs[member_index].append(FederatedAnchorProofStep(side="right", sibling_hash=right_hash))
                parent_indexes = left_indexes[:]

            next_level.append((_combine_hashes(left_hash, right_hash), parent_indexes))
            cursor += 2
        level = next_level

    return level[0][0], [tuple(steps) for steps in proofs]


def build_federated_anchor_manifest(
    members: Iterable[Mapping[str, Any] | FederatedAnchorMember],
    *,
    nonce_factory: Callable[[], str] | None = None,
) -> FederatedAnchorManifest:
    nonce_factory = nonce_factory or (lambda: secrets.token_hex(16))
    normalized_members: list[FederatedAnchorMember] = []
    for item in members:
        if isinstance(item, FederatedAnchorMember):
            normalized_members.append(item)
            continue
        if isinstance(item, Mapping):
            normalized_members.append(_normalize_member_mapping(item, nonce_factory))
            continue
        raise AnchoringError("members must be mappings or FederatedAnchorMember instances")

    if not normalized_members:
        raise AnchoringError("at least one federated member is required")

    dedupe_keys: set[tuple[str, str, str, str]] = set()
    for member in normalized_members:
        member_key = (member.participant_id, member.record_hash, member.scope, member.nonce)
        if member_key in dedupe_keys:
            raise AnchoringError("duplicate federated member entries are not allowed")
        dedupe_keys.add(member_key)

    ordered_members = sorted(
        normalized_members,
        key=lambda item: (item.commitment_hash, item.participant_id, item.scope, item.record_hash, item.nonce),
    )
    merkle_root, proofs = _build_merkle_root_and_proofs([member.commitment_hash for member in ordered_members])
    resolved_members = tuple(
        FederatedAnchorMember(
            participant_id=member.participant_id,
            record_hash=member.record_hash,
            scope=member.scope,
            nonce=member.nonce,
            commitment_hash=member.commitment_hash,
            proof=proofs[index],
        )
        for index, member in enumerate(ordered_members)
    )
    return FederatedAnchorManifest(
        version=_MANIFEST_VERSION,
        merkle_root=merkle_root,
        member_count=len(resolved_members),
        members=resolved_members,
    )


def verify_federated_anchor_member(
    member: FederatedAnchorMember,
    *,
    merkle_root: str,
) -> FederatedAnchorVerificationResult:
    normalized_root = _require_hash_hex(merkle_root, "merkle_root")
    errors: list[str] = []
    expected_commitment = _hash_bytes(
        _canonical_member_bytes(
            participant_id=member.participant_id,
            record_hash=member.record_hash,
            scope=member.scope,
            nonce=member.nonce,
        )
    )
    if expected_commitment != member.commitment_hash:
        errors.append("member commitment hash does not match the canonical participant payload")

    computed_root = expected_commitment
    for step in member.proof:
        if step.side == "left":
            computed_root = _combine_hashes(step.sibling_hash, computed_root)
        else:
            computed_root = _combine_hashes(computed_root, step.sibling_hash)

    if computed_root != normalized_root:
        errors.append("member proof does not resolve to the requested merkle root")

    return FederatedAnchorVerificationResult(
        ok=not errors,
        computed_commitment_hash=expected_commitment,
        computed_merkle_root=computed_root,
        errors=tuple(errors),
    )


def anchor_federated_manifest(
    manifest: FederatedAnchorManifest,
    *,
    calendars: list[str] | tuple[str, ...] | None = None,
    timeout: int | float | None = 10,
    user_agent: str = "axiom-sdk",
    calendar_factory: Any | None = None,
) -> FederatedAnchorManifest:
    result = anchor_hash(
        manifest.merkle_root,
        calendars=calendars,
        timeout=timeout,
        user_agent=user_agent,
        calendar_factory=calendar_factory,
    )
    return FederatedAnchorManifest(
        version=manifest.version,
        merkle_root=manifest.merkle_root,
        member_count=manifest.member_count,
        members=manifest.members,
        anchor_receipt=result.to_dict(),
    )


def lookup_federated_anchor_member(
    manifest: FederatedAnchorManifest,
    *,
    participant_id: str,
    record_hash: str,
    scope: str | None = None,
) -> FederatedAnchorMember:
    normalized_participant_id = _require_text(participant_id, "participant_id")
    normalized_record_hash = _require_hash_hex(record_hash, "record_hash")
    normalized_scope = _require_text(scope, "scope") if scope is not None else None
    for member in manifest.members:
        if member.participant_id != normalized_participant_id:
            continue
        if member.record_hash != normalized_record_hash:
            continue
        if normalized_scope is not None and member.scope != normalized_scope:
            continue
        return member
    raise AnchoringError("no federated member proof matched the requested participant_id / record_hash / scope")


def manifest_anchor_result(manifest: FederatedAnchorManifest) -> AnchorResult | None:
    if not manifest.anchor_receipt:
        return None

    receipt = manifest.anchor_receipt
    proof_base64 = receipt.get("proof_base64")
    if not isinstance(proof_base64, str) or not proof_base64:
        raise AnchoringError("manifest anchor receipt is missing proof_base64")
    try:
        proof_bytes = base64.b64decode(proof_base64, validate=True)
    except Exception as exc:
        raise AnchoringError("manifest anchor receipt proof_base64 is not valid base64") from exc

    return AnchorResult(
        hash_hex=_require_hash_hex(receipt.get("hash_hex", ""), "hash_hex"),
        proof_bytes=proof_bytes,
        status=_require_text(receipt.get("status", ""), "status"),
        pending_attestation_count=int(receipt.get("pending_attestation_count", 0)),
        confirmed_attestation_count=int(receipt.get("confirmed_attestation_count", 0)),
        successful_calendars=tuple(str(item) for item in receipt.get("successful_calendars", []) or []),
        failures=tuple(str(item) for item in receipt.get("failures", []) or []),
    )
