# Axiom Evidence Format Receipt Standard

This directory is the published source of truth for the Axiom Evidence Format (AEF) receipt shape.

## Normative files

| File | Purpose |
|---|---|
| `AEF-v1.0.md` | Human-readable receipt-format specification, canonical hash rule, chain rule, signature rule, and verification procedure. |
| `aef-record.schema.json` | Machine-readable JSON Schema for one AEF v1.0 receipt record. |

## Compatibility contract

- AEF v1.0 receipts use `aef_version: "1.0"`.
- Verifiers fail closed on unsupported `aef_version` values instead of coercing unknown wire formats.
- `hash` is SHA-256 over the canonical body defined in `AEF-v1.0.md`.
- `previous_hash` links records into a subject-scoped chain.
- Detached signatures, when present, sign the canonical `hash`.
- The Python reference SDK must emit records that validate against `aef-record.schema.json`.
- The schema reserved-kind enum must stay aligned with `axiom_sdk.canonical.RESERVED_KINDS`.

## Validation

Run the conformance check from `python`:

```bash
python -m pytest tests/test_aef_spec_schema.py -q
```

This test checks that:

- the schema itself is valid Draft 2020-12 JSON Schema;
- SDK-created receipts validate against the published schema;
- custom `x-{org}.{name}` kinds validate;
- reserved kinds in the schema and SDK stay synchronized.
