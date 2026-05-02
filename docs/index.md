# Axiom for Developers

Axiom is the open evidence-ledger layer of the CloudTune family.

![AEF conformance](assets/aef-conformance.svg)

This docs stub covers the developer-facing minimum needed to adopt AEF today:

- the AEF v1.0 spec
- the reference Python SDK and verifier
- the conformance suite and public badge
- NIST AI RMF and ISO/IEC 42001 crosswalk material
- the GitHub Action for CI attestations
- the MCP server for agent workflows
- the no-signup browser playground
- the hash-chained AI evidence paper package
- regulator submission-prep packets for NAIC and Basel/OCC

## Current scope

Built in this repository:

- `spec/` — public AEF v1.0 spec and JSON Schema
- `python/` — reference Python SDK and verifier
- `typescript/` — native TypeScript SDK source package
- `javascript/` — JavaScript runtime package and declarations
- `go/` — Go SDK source package
- `rust/` — Rust SDK source package
- `github-action/` — CI attestation action
- `mcp-server/` — MCP tools for `axiom_log` and `axiom_verify`
- `conformance/` — public conformance suite + badge generator
- `templates/` — attestation-pack templates
- `docs/playground/` — no-signup AEF browser playground
- `paper/` — manuscript, bibliography, and deterministic submission bundle for the hash-chained AI evidence paper
- `submissions/` — deterministic regulator submission-prep bundles for NAIC and Basel/OCC lanes

Not built here yet:

- hosted free tier with central quota enforcement
