from __future__ import annotations

import base64
import json
import re
from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .canonical import CUSTOM_KIND_PATTERN, RESERVED_KINDS, compute_hash, ensure_json_payload, normalize_created_at
from .signing import Signer
from .versioning import AEF_SPEC_VERSION, ensure_supported_aef_version

_CUSTOM_KIND_RE = re.compile(CUSTOM_KIND_PATTERN)
_HEX_64_RE = re.compile(r"^[0-9a-f]{64}$")


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid")

    aef_version: str = AEF_SPEC_VERSION
    record_id: str
    kind: str
    subject_id: str = Field(min_length=1, max_length=255)
    subject_type: str = Field(min_length=1, max_length=50)
    payload: dict[str, Any]
    created_at: str
    previous_hash: str | None = None
    hash: str
    signature: str | None = None
    signature_algorithm: str | None = None
    ledger_id: str | None = Field(default=None, max_length=255)

    @field_validator("aef_version")
    @classmethod
    def _validate_aef_version(cls, value: str) -> str:
        return ensure_supported_aef_version(value)

    @field_validator("record_id")
    @classmethod
    def _validate_record_id(cls, value: str) -> str:
        parsed = UUID(value)
        if parsed.version != 4:
            raise ValueError("record_id must be a UUIDv4")
        return str(parsed)

    @field_validator("kind")
    @classmethod
    def _validate_kind(cls, value: str) -> str:
        if value in RESERVED_KINDS:
            return value
        if _CUSTOM_KIND_RE.fullmatch(value):
            return value
        raise ValueError("kind must be a reserved AEF kind or an x-{org}.{name} custom kind")

    @field_validator("payload")
    @classmethod
    def _validate_payload(cls, value: dict[str, Any]) -> dict[str, Any]:
        return ensure_json_payload(value)

    @field_validator("created_at")
    @classmethod
    def _validate_created_at(cls, value: str) -> str:
        return normalize_created_at(value)

    @field_validator("previous_hash", "hash")
    @classmethod
    def _validate_hash_hex(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if not _HEX_64_RE.fullmatch(value):
            raise ValueError("hash fields must be lowercase 64-character hex strings")
        return value

    @field_validator("signature_algorithm")
    @classmethod
    def _validate_signature_algorithm(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if value not in {"Ed25519", "RS256", "ES256"}:
            raise ValueError("signature_algorithm must be Ed25519, RS256, or ES256")
        return value

    @field_validator("signature")
    @classmethod
    def _validate_signature(cls, value: str | None) -> str | None:
        if value is None:
            return None
        base64.b64decode(value)
        return value

    @model_validator(mode="after")
    def _validate_signature_pairing(self) -> "Record":
        if self.signature and not self.signature_algorithm:
            raise ValueError("signature_algorithm is required when signature is present")
        if self.signature_algorithm and not self.signature:
            raise ValueError("signature is required when signature_algorithm is present")
        return self

    @classmethod
    def create(
        cls,
        *,
        kind: str,
        subject_id: str,
        subject_type: str,
        payload: dict[str, Any],
        previous_hash: str | None,
        signer: Signer | None = None,
        created_at: datetime | str | None = None,
        record_id: str | None = None,
        ledger_id: str | None = None,
    ) -> "Record":
        created_at_value = normalize_created_at(created_at or datetime.now(timezone.utc))
        record_id_value = record_id or str(uuid4())
        record_hash = compute_hash(
            kind=kind,
            subject_id=subject_id,
            subject_type=subject_type,
            payload=payload,
            created_at=created_at_value,
            previous_hash=previous_hash,
        )
        signature = None
        signature_algorithm = None
        if signer is not None:
            signature = base64.b64encode(signer.sign(record_hash)).decode("ascii")
            signature_algorithm = signer.algorithm
        return cls(
            record_id=record_id_value,
            kind=kind,
            subject_id=subject_id,
            subject_type=subject_type,
            payload=payload,
            created_at=created_at_value,
            previous_hash=previous_hash,
            hash=record_hash,
            signature=signature,
            signature_algorithm=signature_algorithm,
            ledger_id=ledger_id,
        )

    def to_json(self) -> str:
        return json.dumps(
            self.model_dump(mode="json"),
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        )

    @classmethod
    def from_json(cls, value: str | bytes) -> "Record":
        payload = json.loads(value.decode("utf-8") if isinstance(value, bytes) else value)
        return cls.model_validate(payload)
