# Insurance AEF Example Pack

This directory contains a deterministic Axiom Evidence Format (AEF) example for an insurance claims-triage AI governance workflow.

It is intentionally narrow: the sample demonstrates how an insurer can produce verifier-readable records for model proposal, vendor intake, validation, governance approval, model approval, and evidence-pack export.

## Files

- `generate_pack.py` builds the sample records and writes the JSON fixture.
- `insurance_claims_governance_aef_pack.json` is the generated verifier-ready fixture.

## Generate

```bash
PYTHONPATH=../../python/src python generate_pack.py
```

From the repository root:

```bash
PYTHONPATH=python/src python examples/insurance_evidence_pack/generate_pack.py
```

## Verify

```python
import json
from axiom_sdk import verify_chain

with open("insurance_claims_governance_aef_pack.json", "r", encoding="utf-8") as fh:
    pack = json.load(fh)

result = verify_chain(pack["records"])
assert result.ok
```

## Boundaries

This is synthetic evidence for product and verifier demonstrations. It is not legal advice. Production packs must replace the example artifact digests, owners, framework mappings, approvals, and retention rules with customer-specific evidence reviewed by the appropriate legal, compliance, model-risk, and security teams.
