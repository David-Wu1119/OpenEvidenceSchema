from __future__ import annotations

import hashlib
import json
import math
from datetime import datetime, timedelta, timezone
from typing import Any

from .errors import CanonicalizationError

RESERVED_KINDS = {
    "model.proposed",
    "model.validated",
    "model.approved",
    "model.deployed",
    "model.retired",
    "run.created",
    "run.completed",
    "evidence.pack_exported",
    "evidence.pack_imported",
    "incident.opened",
    "incident.closed",
    "vendor.intake",
    "waiver.granted",
    "governance.approval",
    "agent.action",
    "policy.enforced",
}
CUSTOM_KIND_PATTERN = r"^x-[a-z0-9-]+\.[a-z][a-z0-9_]*$"


def _validate_json_native(value: Any, *, path: str) -> None:
    if value is None or isinstance(value, (str, bool, int)):
        return
    if isinstance(value, float):
        if not math.isfinite(value):
            raise CanonicalizationError(f"{path} contains a non-finite float")
        return
    if isinstance(value, list):
        for index, item in enumerate(value):
            _validate_json_native(item, path=f"{path}[{index}]")
        return
    if isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str):
                raise CanonicalizationError(f"{path} contains a non-string object key")
            _validate_json_native(item, path=f"{path}.{key}")
        return
    raise CanonicalizationError(
        f"{path} contains a non-JSON-native value of type {type(value).__name__}"
    )


def ensure_json_payload(payload: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise CanonicalizationError("payload must be a JSON object")
    _validate_json_native(payload, path="payload")
    return payload


def parse_created_at(value: str | datetime) -> datetime:
    if isinstance(value, datetime):
        dt = value
    elif isinstance(value, str):
        normalized = value.replace("Z", "+00:00") if value.endswith("Z") else value
        try:
            dt = datetime.fromisoformat(normalized)
        except ValueError as exc:
            raise CanonicalizationError("created_at must be RFC3339") from exc
    else:
        raise CanonicalizationError("created_at must be an RFC3339 string or datetime")
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise CanonicalizationError("created_at must be timezone-aware UTC")
    if dt.utcoffset() != timedelta(0):
        raise CanonicalizationError("created_at must use an explicit UTC offset")
    dt = dt.astimezone(timezone.utc)
    return dt


def normalize_created_at(value: str | datetime) -> str:
    return parse_created_at(value).isoformat()


def canonical_record_body(
    *,
    kind: str,
    subject_id: str,
    subject_type: str,
    payload: dict[str, Any],
    created_at: str | datetime,
    previous_hash: str | None,
) -> dict[str, Any]:
    return {
        "kind": kind,
        "subject_id": subject_id,
        "subject_type": subject_type,
        "payload": ensure_json_payload(payload),
        "created_at": normalize_created_at(created_at),
        "previous_hash": previous_hash,
    }


def canonical_body(
    *,
    kind: str,
    subject_id: str,
    subject_type: str,
    payload: dict[str, Any],
    created_at: str | datetime,
    previous_hash: str | None,
) -> bytes:
    body = canonical_record_body(
        kind=kind,
        subject_id=subject_id,
        subject_type=subject_type,
        payload=payload,
        created_at=created_at,
        previous_hash=previous_hash,
    )
    return json.dumps(
        body,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")


def compute_hash(
    *,
    kind: str,
    subject_id: str,
    subject_type: str,
    payload: dict[str, Any],
    created_at: str | datetime,
    previous_hash: str | None,
) -> str:
    return hashlib.sha256(
        canonical_body(
            kind=kind,
            subject_id=subject_id,
            subject_type=subject_type,
            payload=payload,
            created_at=created_at,
            previous_hash=previous_hash,
        )
    ).hexdigest()
