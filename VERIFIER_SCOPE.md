# Axiom OSS Verifier Scope

The open-source boundary for Axiom is the verifier and evidence-format SDK, not the hosted CloudTune control plane.

## Included

- `python/src/axiom_sdk/verify.py` reference chain verifier.
- `axiom verify <records.json>` CLI command.
- `spec/aef-record.schema.json` JSON Schema for AEF records.
- `conformance/` badge and conformance helpers.
- Apache-2.0 license for the verifier/SDK lane.

## Not Included

- Hosted CloudTune tenant features.
- Customer evidence storage.
- Enterprise RBAC, billing, or procurement workflows.
- Any standards-body donation or certification claim.

## Validation

Run:

```bash
node scripts/validate_axiom_oss_verifier.js
```
