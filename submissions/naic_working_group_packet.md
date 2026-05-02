# NAIC Working Group Submission Packet

## Purpose

This packet prepares AEF for an insurance-regulator conversation. It is written for an audience evaluating whether a portable evidence format can improve model-governance review, filing support, and examiner verification in insurance workflows.

## Submission Thesis

AEF gives an insurer, examiner, or third-party auditor a deterministic way to verify that exported AI governance evidence has not been reordered or mutated after the fact. The format is especially relevant to insurance because filing and claims-governance programs often rely on packet exports assembled from mutable internal systems.

## Why Insurance Needs This

Insurance AI oversight routinely crosses:

- model governance,
- claims operations,
- underwriting governance,
- vendor evidence,
- state-specific overlay requirements.

The evidence chain is usually fragmented across policy, ticketing, model, and document systems. AEF addresses that fragmentation by making the evidence export itself verifiable.

## Included Artifacts

- AEF v1.0 specification
- AEF JSON Schema
- NIST AI RMF crosswalk
- ISO 42001 attestation pack template
- conformance suite overview
- paper package abstract and manuscript

## Recommended Review Questions

1. Does the format make examiner packet replay easier without requiring direct tenant access?
2. Can an insurer export a packet that a regulator verifies independently?
3. Does the chain preserve exception, waiver, and incident lifecycle order?
4. Does the format fit bulletin overlays without changing the canonical record contract?

## Scope Boundary

This packet is submission-prep only. It does not claim NAIC adoption, approval, or endorsement.
