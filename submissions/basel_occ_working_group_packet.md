# Basel / OCC Working Group Submission Packet

## Purpose

This packet prepares AEF for a banking-regulator conversation. It is written for reviewers evaluating whether a portable evidence format can strengthen model-risk management, release controls, and audit replay for governed AI systems.

## Submission Thesis

Banking AI oversight depends on preserving evidence integrity across model changes, review signoff, exceptions, incidents, and release decisions. AEF supplies a portable evidence ledger contract so that evidence can be validated independently of the originating platform.

## Why Banking Needs This

Banking control environments must reconcile:

- traditional MRM evidence,
- generative AI agent controls,
- release and rollback events,
- policy exceptions,
- vendor evidence and review cadence.

Evidence often leaves the control plane as screenshots, PDFs, or mutable exports. AEF makes the exported packet verifiable after it leaves the originating system.

## Included Artifacts

- AEF v1.0 specification
- AEF JSON Schema
- NIST AI RMF crosswalk
- ISO 42001 attestation pack template
- conformance suite overview
- paper package abstract and manuscript

## Recommended Review Questions

1. Does the format improve independent replay of release and approval history?
2. Does the chain preserve exceptions and incidents in the right order?
3. Can MRM reviewers validate evidence without direct product access?
4. Can the format layer under bank-specific overlays without breaking the canonical verifier?

## Scope Boundary

This packet is submission-prep only. It does not claim Basel, OCC, or bank-regulator adoption, approval, or endorsement.
