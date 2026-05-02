from __future__ import annotations

from dataclasses import dataclass

AEF_SPEC_VERSION = "1.0"
AEF_SCHEMA_ID = "https://axiom.dev/schemas/aef-record-v1.0.json"
SUPPORTED_AEF_VERSIONS = (AEF_SPEC_VERSION,)


class AEFVersionError(ValueError):
    """Raised when an AEF record declares an unsupported wire version."""


@dataclass(frozen=True)
class AEFSchemaVersion:
    version: str
    schema_id: str
    compatibility: str


AEF_V1_SCHEMA = AEFSchemaVersion(
    version=AEF_SPEC_VERSION,
    schema_id=AEF_SCHEMA_ID,
    compatibility="stable",
)


def normalize_aef_version(value: object) -> str:
    normalized = str(value or "").strip()
    if not normalized:
        raise AEFVersionError("aef_version is required")
    return normalized


def ensure_supported_aef_version(value: object) -> str:
    normalized = normalize_aef_version(value)
    if normalized not in SUPPORTED_AEF_VERSIONS:
        supported = ", ".join(SUPPORTED_AEF_VERSIONS)
        raise AEFVersionError(f"unsupported AEF version '{normalized}'; supported versions: {supported}")
    return normalized


def schema_id_for_version(value: object) -> str:
    normalized = ensure_supported_aef_version(value)
    if normalized == AEF_SPEC_VERSION:
        return AEF_SCHEMA_ID
    raise AEFVersionError(f"no schema registered for AEF version '{normalized}'")


def is_supported_aef_version(value: object) -> bool:
    try:
        ensure_supported_aef_version(value)
    except AEFVersionError:
        return False
    return True
