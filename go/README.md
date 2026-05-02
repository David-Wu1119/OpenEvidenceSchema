# Axiom Go SDK

Go implementation of the Axiom Evidence Format record and chain-verification primitives.

## Local validation

```bash
cd go
go test ./...
```

## Example

```go
record, err := axiom.CreateRecord(axiom.CreateRecordInput{
    Kind: "model.deployed",
    SubjectID: "claims-triage-v4",
    SubjectType: "model",
    Payload: map[string]any{"environment": "prod"},
})
```

This package is local-only. It does not publish records, create hosted ledgers, sign records, or contact CloudTune.
