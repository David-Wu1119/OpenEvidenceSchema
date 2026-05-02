# Axiom RFC process

This directory holds the formal change-control process for public AEF changes.

## Governance committee

The governance committee is the CODEOWNERS set for `rfcs/`.

Current committee in this repository:

- `@David-Wu1119`

## When an RFC is required

Open an RFC for any change that affects:

- AEF wire format or reserved kinds
- verifier behavior or conformance rules
- detached-signature rules
- anchoring or interoperability behavior
- public SDK or CLI contracts
- governance process for AEF itself

## Lifecycle

1. Open an `AEF RFC proposal` issue.
2. Draft the RFC under `rfcs/` using `0000-template.md`.
3. Request governance committee review.
4. Merge only after the committee marks the RFC `Accepted` or `Rejected` with rationale.
5. Follow-on implementation PRs must cite the accepted RFC id.

## Validation

`validate_rfc.py` enforces required headers and sections. The `Axiom RFC Validation` GitHub Action runs the same check in CI.
