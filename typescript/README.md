# Axiom TypeScript SDK

Dependency-free TypeScript implementation of the Axiom Evidence Format record and chain-verification primitives.

## Local validation

```bash
cd typescript
npm install
npm run typecheck
```

## Example

```ts
import { createRecord, verifyChain } from "@axiom/evidence-sdk-typescript";

const first = createRecord({
  kind: "model.deployed",
  subjectId: "claims-triage-v4",
  subjectType: "model",
  payload: { environment: "prod" },
  previousHash: null,
});

console.log(verifyChain([first]));
```

This package only implements local AEF primitives. It does not publish records, create ledgers, sign records, or contact CloudTune.
