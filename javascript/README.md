# axiom-sdk (JavaScript)

Dependency-free JavaScript reference SDK for the Axiom Evidence Format (AEF)
v1.0.

This package is intentionally small and runtime-neutral. It uses Node's built-in
`crypto` module and does not call CloudTune APIs.

## Included

- canonical AEF record body rendering
- SHA-256 record hashing
- AEF record creation
- JSON round-trip helpers
- fail-closed record validation
- hash-chain verification with per-record error reasons
- a small HTTP client for existing standalone Axiom contract/proof endpoints
- TypeScript declarations for the public AEF record, payload, and verifier APIs

## Install Locally

```bash
cd javascript
npm test
```

## Quickstart

```javascript
import { createRecord, verifyChain } from "@axiom/evidence-sdk";

const first = createRecord({
  kind: "model.deployed",
  subjectId: "model-123",
  subjectType: "model",
  payload: { environment: "prod", traffic_pct: 10 },
  previousHash: null,
  createdAt: "2026-04-29T12:00:00Z",
});

const second = createRecord({
  kind: "model.deployed",
  subjectId: "model-123",
  subjectType: "model",
  payload: { environment: "prod", traffic_pct: 100 },
  previousHash: first.hash,
  createdAt: "2026-04-29T12:01:00Z",
});

const result = verifyChain([first, second]);
console.assert(result.ok);
```

## Standalone API Client

The optional HTTP client uses a caller-supplied `baseUrl`, optional bearer token,
runtime `fetch`, JSON-only request bodies, timeout handling, and explicit
`AxiomHttpError` failures for non-2xx responses.

```javascript
import { AxiomClient } from "@axiom/evidence-sdk";

const client = new AxiomClient({
  baseUrl: "https://api.example.com",
  apiKey: process.env.AXIOM_API_KEY,
});

const onboarding = await client.getStandaloneOnboarding({ planId: "team" });
const proof = await client.buildInclusionProof({
  leaves: [{ record_id: first.record_id, sequence: 0, record_hash: first.hash }],
});
```

## Boundary

This JavaScript SDK is a standalone AEF reference implementation. It does not
include append-record HTTP ledger submission, browser storage, package
publication, or signature verification. Those are separate hardening steps
before this can be treated as parity with the Python reference SDK.
