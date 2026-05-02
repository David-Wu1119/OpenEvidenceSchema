from __future__ import annotations

from typing import Callable, Iterable, Any

from cryptography.exceptions import InvalidSignature
from pydantic import BaseModel, Field

from .canonical import compute_hash, parse_created_at
from .record import Record
from .signing import verify_signature

PublicKeyResolver = Callable[[Record], Any]


class VerifyError(BaseModel):
    record_index: int
    record_id: str | None = None
    reason: str


class VerifyResult(BaseModel):
    ok: bool
    errors: list[VerifyError] = Field(default_factory=list)


def _coerce_record(value: dict | Record) -> Record:
    if isinstance(value, Record):
        return value
    return Record.model_validate(value)


def verify_chain(
    records: Iterable[dict | Record],
    pubkey_resolver: PublicKeyResolver | None = None,
) -> VerifyResult:
    errors: list[VerifyError] = []
    prior_record: Record | None = None

    for index, raw_record in enumerate(records):
        try:
            record = _coerce_record(raw_record)
        except Exception as exc:
            errors.append(VerifyError(record_index=index, reason=f"invalid_record: {exc}"))
            prior_record = None
            continue

        expected_hash = compute_hash(
            kind=record.kind,
            subject_id=record.subject_id,
            subject_type=record.subject_type,
            payload=record.payload,
            created_at=record.created_at,
            previous_hash=record.previous_hash,
        )
        if record.hash != expected_hash:
            errors.append(
                VerifyError(
                    record_index=index,
                    record_id=record.record_id,
                    reason="hash_mismatch",
                )
            )

        if prior_record is None:
            if record.previous_hash is not None:
                errors.append(
                    VerifyError(
                        record_index=index,
                        record_id=record.record_id,
                        reason="genesis_previous_hash_must_be_null",
                    )
                )
        else:
            if record.previous_hash != prior_record.hash:
                errors.append(
                    VerifyError(
                        record_index=index,
                        record_id=record.record_id,
                        reason="broken_previous_hash_link",
                    )
                )
            if parse_created_at(record.created_at) < parse_created_at(prior_record.created_at):
                errors.append(
                    VerifyError(
                        record_index=index,
                        record_id=record.record_id,
                        reason="out_of_order_timestamps",
                    )
                )

        if record.signature:
            if not record.signature_algorithm:
                errors.append(
                    VerifyError(
                        record_index=index,
                        record_id=record.record_id,
                        reason="signature_algorithm_missing",
                    )
                )
            elif pubkey_resolver is not None:
                try:
                    public_key = pubkey_resolver(record)
                    if public_key is None:
                        raise LookupError("public key not found")
                    verify_signature(
                        algorithm=record.signature_algorithm,
                        public_key=public_key,
                        hash_hex=record.hash,
                        signature=record.signature,
                    )
                except (InvalidSignature, LookupError, TypeError, ValueError) as exc:
                    errors.append(
                        VerifyError(
                            record_index=index,
                            record_id=record.record_id,
                            reason=f"invalid_signature: {exc}",
                        )
                    )

        prior_record = record

    return VerifyResult(ok=not errors, errors=errors)
