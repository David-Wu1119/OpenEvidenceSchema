use axiom_evidence::{create_record, record_from_json, record_to_json, verify_chain, CreateRecordInput};
use serde_json::{json, Map, Value};

fn payload(value: Value) -> Map<String, Value> {
    value.as_object().unwrap().clone()
}

#[test]
fn creates_records_and_verifies_chain() {
    let first = create_record(CreateRecordInput { kind: "model.deployed".into(), subject_id: "model-123".into(), subject_type: "model".into(), payload: payload(json!({"environment":"prod","traffic_pct":10})), previous_hash: None, created_at: Some("2026-04-29T12:00:00Z".into()), record_id: Some("11111111-1111-4111-8111-111111111111".into()), ledger_id: None }).unwrap();
    let second = create_record(CreateRecordInput { kind: "model.deployed".into(), subject_id: "model-123".into(), subject_type: "model".into(), payload: payload(json!({"environment":"prod","traffic_pct":100})), previous_hash: Some(first.hash.clone()), created_at: Some("2026-04-29T12:01:00Z".into()), record_id: Some("22222222-2222-4222-8222-222222222222".into()), ledger_id: None }).unwrap();
    assert!(verify_chain(&[first, second]).ok);
}

#[test]
fn round_trips_canonical_json() {
    let record = create_record(CreateRecordInput { kind: "x-demo.audit_event".into(), subject_id: "custom-subject".into(), subject_type: "custom".into(), payload: payload(json!({"b":[2,1],"a":{"ok":true}})), previous_hash: None, created_at: Some("2026-04-29T12:00:00Z".into()), record_id: Some("33333333-3333-4333-8333-333333333333".into()), ledger_id: None }).unwrap();
    let encoded = record_to_json(record.clone()).unwrap();
    assert_eq!(record_from_json(&encoded).unwrap(), record);
}
