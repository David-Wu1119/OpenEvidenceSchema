# Axiom Rust SDK

Rust implementation of the Axiom Evidence Format record and chain-verification primitives.

## Local validation

```bash
cd rust
cargo test
```

## Example

```rust
use axiom_evidence::{create_record, CreateRecordInput};

let record = create_record(CreateRecordInput {
    kind: "model.deployed".into(),
    subject_id: "claims-triage-v4".into(),
    subject_type: "model".into(),
    payload: serde_json::json!({"environment":"prod"}).as_object().unwrap().clone(),
    previous_hash: None,
    created_at: None,
    record_id: None,
    ledger_id: None,
})?;
```

This package is local-only. It does not publish records, create hosted ledgers, sign records, or contact CloudTune.
