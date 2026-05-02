# Hash-chained AI Evidence: A Verifiable Ledger Format for Governed AI Systems

**Authors:** Axiom Engineering

## Abstract

Governed AI systems fail audit readiness when evidence is fragmented across model registries, ticket systems, PDFs, and ephemeral vendor logs. This paper introduces **hash-chained AI evidence** as an operational format for preserving the lifecycle of governed AI decisions, releases, reviews, and exceptions in a verifier-friendly ledger. The contribution is pragmatic rather than theoretical: a canonical JSON record body, deterministic hashing rules, previous-hash linkage, optional signatures, and public verification tooling. The design is implemented in the Axiom Evidence Format (AEF), an open specification paired with a JSON Schema, reference verifier, SDK, GitHub Action, MCP server, conformance suite, and federated anchoring workflow. We describe the threat model, canonicalization rules, verification contract, and governance applications across insurance, banking, and enterprise AI assurance. The result is an evidence layer that can be validated independently of the control-plane vendor that produced it.

## 1. Problem

Modern AI governance programs need to prove not only that controls exist, but also that the evidence behind those controls is durable, ordered, tamper-evident, and portable. In practice, evidence trails break because:

1. release and approval metadata live in separate systems,
2. exported packets are regenerated from mutable source data,
3. exception handling and incident response are not anchored into the same record chain,
4. external auditors cannot replay the integrity story without trusting the original vendor.

This creates a structural gap between product telemetry and regulator-grade evidence.

## 2. Design Goal

The design goal is not a blockchain replacement. The target is a **portable evidence ledger primitive** with the following requirements:

- deterministic canonicalization,
- chain verification without vendor trust,
- optional cryptographic signing,
- compatibility with regulator and auditor packet workflows,
- compatibility with federated anchoring for cross-customer proof without raw-data sharing.

## 3. Axiom Evidence Format

AEF models each evidence event as a canonical record with the following logical fields:

- `kind`
- `subject_id`
- `subject_type`
- `payload`
- `created_at`
- `previous_hash`
- `hash`
- optional `signature`
- optional `signature_algorithm`

The canonical body excludes the computed hash itself and is serialized with sorted keys, compact separators, and UTF-8 encoding. The ledger hash is the SHA-256 digest of this canonical body. Each non-genesis record points at the previous record hash, creating a tamper-evident chain per subject.

## 4. Threat Model

The format is intended to detect:

- post-hoc mutation of evidence payloads,
- reordered release or approval histories,
- dropped exception or incident records,
- forged packets that omit disqualifying intermediate events,
- unverifiable packet exports that require privileged vendor access.

The format does **not** by itself solve:

- secure identity proofing for signers,
- hosted-service quota enforcement,
- public-chain finality,
- confidentiality of the underlying evidence payload.

Those remain system responsibilities outside the record format.

## 5. Verification Contract

Verification consists of four checks:

1. recompute the canonical hash and compare to the stored `hash`,
2. verify `previous_hash` linkage across the chain,
3. verify optional signatures against the declared algorithm and key material,
4. report all failures in a structured result instead of stopping at the first mismatch.

This produces a verifier that is usable in batch audit pipelines and does not require direct database access to the originating system.

## 6. Governance Use Cases

The format is suited to governed AI control planes where evidence must survive product boundaries. In the CloudTune family, the same primitive is used to capture:

- impact assessment approvals,
- attestation exports,
- vendor evidence updates,
- release and rollback events,
- exception and incident lifecycle state,
- connector sync events,
- evaluator reviewer signoff.

The same pattern generalizes to regulator packet generation in insurance, model-risk management in banking, and cross-vendor evidence intake.

## 7. Federated Anchoring

Single-tenant verification is necessary but not sufficient for ecosystem trust. We therefore extend the model with a federated anchoring flow:

- each participant contributes a blinded commitment,
- commitments are assembled into a deterministic Merkle manifest,
- the Merkle root is anchored through OpenTimestamps,
- each participant keeps an inclusion proof without revealing sibling content.

This enables shared anchoring and later proof replay while preserving k-anonymous membership semantics.

## 8. Implementation Status

The reference implementation included with Axiom currently ships:

- AEF v1.0 specification and JSON Schema,
- canonical verifier and conformance suite,
- Python SDK,
- OpenAI and Anthropic middleware,
- LangChain, LlamaIndex, and Haystack integrations,
- GitHub Action,
- MCP server,
- no-signup playground,
- federated anchor SDK and CLI flow.

These assets make the format independently testable by developers, auditors, and partner ecosystems.

## 9. Limitations

This package is a productized manuscript, not a peer-reviewed publication. The current limitations are operational and should be stated explicitly:

- the hosted free-tier quota path is still partial,
- non-Python SDKs remain incomplete,
- public docs deployment is not yet finalized,
- regulator adoption requires external submission and review beyond the repo.

## 10. Conclusion

Hash-chained AI evidence is useful because it narrows the distance between product telemetry and verifier-grade governance evidence. AEF demonstrates that the core primitive can be standardized as a portable record format rather than locked to a single governance vendor. The path from here is not more proprietary packaging. It is conformance, submission, adoption, and independent verification.

## Artifact Pointers

- Spec: `../spec/AEF-v1.0.md`
- Schema: `../spec/aef-record.schema.json`
- Conformance: `../conformance/README.md`
- NIST crosswalk: `../docs/nist-ai-rmf-crosswalk.md`
- ISO 42001 attestation: `../docs/iso-42001-attestation.md`
- Federated anchor: `../docs/federated-anchor.md`
