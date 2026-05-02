# Axiom Evidence Format (AEF) v1.0

**Status:** Draft v1.0
**License:** Apache-2.0
**Editor:** CloudTune Family
**Closes master-list item:** #844

## Abstract

The Axiom Evidence Format (AEF) is an open, vendor-neutral wire format for tamper-evident records of AI-system decisions, model lifecycle events, evidence packs, and governance actions. AEF is designed to be:

1. **Auditor-readable** — verifiable without access to the producing system.
2. **Regulator-citable** — referenceable by NAIC, NY DFS, OCC, EU AI Act, M-25-21, and ISO/IEC 42001 attestations.
3. **Vendor-neutral** — implementable by any vendor or open-source project.
4. **Forward-compatible** — schema-versioned with explicit migration rules.

This spec covers the on-disk and over-the-wire encoding only. Storage, replication, and access control are out of scope.

## 1. Record structure

An AEF record is a JSON object with the following top-level fields:

| Field | Type | Required | Description |
|---|---|---|---|
| `aef_version` | string | yes | Spec version. MUST be `"1.0"` for v1.0 records. |
| `record_id` | string (UUIDv4) | yes | Globally unique record identifier. |
| `kind` | string (enum) | yes | Record type. See §2. |
| `subject_id` | string | yes | Identifier of the subject (model_id, run_id, vendor_id, etc.). |
| `subject_type` | string | yes | Subject category (`model`, `run`, `vendor`, `evidence_pack`, etc.). |
| `payload` | object | yes | Kind-specific structured data. |
| `created_at` | string (RFC3339) | yes | UTC timestamp with timezone offset. |
| `previous_hash` | string (hex) or null | yes | SHA-256 hex of the prior record in the chain, or `null` for genesis. |
| `hash` | string (hex) | yes | SHA-256 hex of the canonical body (see §3). |
| `signature` | string (base64) or null | no | Detached signature over `hash`. |
| `signature_algorithm` | string or null | no | One of `Ed25519`, `RS256`, `ES256`, or `null` when the receipt is unsigned. |
| `ledger_id` | string or null | no | Optional logical ledger identifier (multi-tenant deployments), or `null` when no logical ledger is assigned. |

## 2. Record kinds (initial registry)

| Kind | Subject type | Payload schema |
|---|---|---|
| `model.proposed` | model | model spec, owner, intended use |
| `model.validated` | model | validator, evidence pack ref, decision |
| `model.approved` | model | approver, signed approval |
| `model.deployed` | model | endpoint, environment, traffic % |
| `model.retired` | model | reason, successor model_id |
| `run.created` | run | dataset refs, code version, parameters |
| `run.completed` | run | metrics, artifacts, duration |
| `evidence.pack_exported` | evidence_pack | framework, included items, exporter |
| `evidence.pack_imported` | evidence_pack | source, validation result |
| `incident.opened` | incident | severity, scope, opener |
| `incident.closed` | incident | RCA ref, CAPA refs |
| `vendor.intake` | vendor | vendor name, capability, evidence refs |
| `waiver.granted` | waiver | scope, reason, expiry |
| `governance.approval` | approval | role, approver, signature |
| `agent.action` | agent_run | tool, args, result, policy decision |
| `policy.enforced` | policy | rule_id, action (allow/block), context |

Implementations MAY extend the kind registry with custom kinds prefixed `x-{org}.{name}`, e.g. `x-acme.custom_audit`. Custom kinds MUST NOT collide with reserved kinds.

## 3. Canonical hash

The `hash` field is computed as:

```
hash = sha256_hex(
  json.dumps(
    {
      "kind": kind,
      "subject_id": subject_id,
      "subject_type": subject_type,
      "payload": payload,
      "created_at": created_at,
      "previous_hash": previous_hash
    },
    sort_keys=True,
    separators=(",", ":"),
    ensure_ascii=False,
  )
)
```

Notes:
- `sort_keys=True` is mandatory for canonicalization.
- `separators=(",", ":")` removes optional whitespace.
- Nested objects in `payload` MUST also be canonicalized recursively (sorted keys, no whitespace).
- `created_at` MUST be RFC3339 with explicit `+00:00` or `Z` for UTC. Implementations SHOULD use `Z`.
- `aef_version`, `record_id`, `signature`, `signature_algorithm`, `ledger_id`, and the `hash` field itself are NOT included in the canonical body.

## 4. Hash chain

Records form a singly-linked hash chain:

- The first record in a chain (genesis) has `previous_hash = null`.
- Every subsequent record sets `previous_hash` to the `hash` of the immediately prior record in the same chain.
- Chains are scoped per `(ledger_id, subject_id)` by default. Implementations MAY use other scoping (e.g. global single chain) but MUST document their scoping rule.

## 5. Signatures

A producer MAY attach a detached signature over the `hash` field:

- `Ed25519` (recommended) — raw 64-byte signature, base64-encoded.
- `RS256` — RSASSA-PKCS1-v1_5 with SHA-256.
- `ES256` — ECDSA P-256 with SHA-256, IEEE P1363 encoding.

Verifiers MUST validate that the signed material equals the canonical hash recomputed from the record body.

## 6. Verification procedure

A conformant verifier, given a sequence of AEF records, MUST:

1. For each record, recompute the canonical hash per §3 and confirm it equals the `hash` field.
2. For each non-genesis record, confirm `previous_hash` equals the `hash` of the immediately prior record in the chain.
3. If `signature` is present, verify it against the producer's public key.
4. Report any of: hash mismatch, broken link, invalid signature, out-of-order timestamps.

A verifier MUST NOT silently accept a record that fails any of the above checks.

## 7. Conformance

An implementation is **AEF-conformant** if it can produce records that pass the reference verifier (`axiom_sdk.verify_chain`) and consume records produced by the reference producer.

The reference verifier and producer are maintained at `python/` in this repository.

## 8. Schema

The machine-readable JSON Schema for an individual AEF v1.0 record is in `aef-record.schema.json` alongside this document.

## 9. Versioning

This spec uses semver. Backward-incompatible changes increment the major version. New kinds, optional fields, or registry additions are minor versions. Editorial fixes are patch versions.

Records produced under v1.0 MUST remain verifiable indefinitely; later versions of the verifier MUST retain v1.0 verification logic.

The `aef_version` field is the receipt schema version gate. A v1.0 verifier MUST
fail closed on any record whose `aef_version` is not in its explicit supported
version set. Implementations MUST NOT silently coerce unknown versions to
`"1.0"`, because doing so would make hash-chain and signature validation appear
stronger than the parser contract actually supports.

For v1.0, the authoritative schema identifier is:

```text
https://axiom.dev/schemas/aef-record-v1.0.json
```

Reference implementations expose this mapping as code constants so downstream
receivers, validators, and archives can pin both the schema ID and supported
wire versions in tests.

## 10. Acknowledgements

AEF draws on prior art from:
- Certificate Transparency (RFC 6962) — append-only Merkle log
- Sigstore Rekor — transparency log for software supply chain
- C2PA — content provenance manifests
- Aegis ILK — academic immutable logging kernel

AEF is intentionally simpler than Merkle-tree designs: a singly-linked chain is sufficient for the primary use case (per-system audit trail) and dramatically reduces implementation complexity. Future versions MAY add optional Merkle-batch support for high-throughput producers.
