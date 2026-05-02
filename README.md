# Axiom SDK & Ecosystem

This repository holds the **Axiom open ecosystem assets** — the standalone, vendor-neutral pieces that let any developer or organization log AI-decision evidence to an Axiom-conformant ledger, regardless of whether they use CloudTune.

The strategic intent is described in the CloudTune Family product thesis: turn Axiom from "a vendor's hash-chained ledger" into "the format every regulator and auditor reads."

## Layout

| Path | Purpose | Master-list # |
|---|---|---|
| `spec/` | Axiom Evidence Format (AEF) v1.0 — open receipt standard, JSON Schema, and conformance index | #334, #844, #845 |
| `python/` | `axiom-sdk` — open-source Python SDK | #853 |
| `javascript/` | `@axiom/evidence-sdk` — dependency-free JavaScript AEF record and chain verifier | #345 |
| `typescript/` | `@axiom/evidence-sdk-typescript` — typed AEF record, canonical hash, JSON round-trip, and chain-verification primitives | #853 |
| `go/` | `github.com/axiom-evidence/axiom-go` — Go AEF record, canonical hash, JSON round-trip, and chain-verification primitives | #853 |
| `rust/` | `axiom-evidence` — Rust AEF record, canonical hash, JSON round-trip, and chain-verification primitives | #853 |
| `github-action/` | `axiom-attest` GitHub Action — drop into any CI | #855 |
| `mcp-server/` | Axiom MCP server — log from Claude/Cursor agent loops | #859 |
| `docs/` | Public docs source (becomes docs.cryptoaxiom.net) | #854 |
| `docs/playground/` | No-signup AEF browser playground | #860 |
| `conformance/` | Conformance suite and badge generator | #852 |
| `templates/` | Machine-readable attestation pack templates | #848 |
| `distribution/` | CLI vendored-bundle packaging + Homebrew/Scoop manifest generation | #856 |
| `paper/` | Research manuscript package, bibliography, and bundle builder | #851 |
| `submissions/` | Regulator submission-prep packets and deterministic bundle builder | #849, #850 |

## What's NOT in this repository yet

These 14b items still have real external gaps:

- **#854** `docs.cryptoaxiom.net` public docs site — partial only; docs source and
  deploy workflow are in-repo, but public Pages deployment, DNS/CNAME proof,
  workflow evidence, and deployed artifact hash still need captured evidence
- **#856** Homebrew/apt/scoop install — partial only; release artifact build + manifest generation are in-repo, but public release publication and tap/bucket adoption still need to happen
- **#861** Free tier (1k records/mo, public-chain anchored) — browser-local quota and OpenTimestamps proof tooling exist; hosted quota enforcement and automatic proof promotion still need real service infrastructure

External publication evidence for `#854`, `#856`, and `#861` is validated by
`scripts/validate_axiom_external_publication_evidence.py`. The evidence shape is
documented in `docs/axiom_external_publication_evidence.md`.
- **#862** Stack Overflow / Discord presence — non-code, ongoing

## Positioning vs CloudTune SDK

The internal CloudTune SDK is the **CloudTune SDK** — talks to the full CloudTune product API. Branded `cloudtune-sdk`. Sold as part of CloudTune.

This repository is the **Axiom SDK** — talks only to the AEF-conformant ledger primitive. Branded `axiom`. Open-source under Apache-2.0. Designed to work with any AEF-conformant implementation, including but not limited to CloudTune's hosted Axiom service.

This split is deliberate: it lets Axiom become an open standard that competitors can implement, which is the only path to standards-track adoption (the ISO/NIST/NAIC outcome described in PART XIV).
