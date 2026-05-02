use chrono::{DateTime, Utc};
use serde::{Deserialize, Serialize};
use serde_json::{json, Map, Number, Value};
use sha2::{Digest, Sha256};
use std::collections::{BTreeMap, HashSet};
use uuid::Uuid;

pub const AEF_SPEC_VERSION: &str = "1.0";

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct AxiomError(pub String);

impl std::fmt::Display for AxiomError {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        formatter.write_str(&self.0)
    }
}

impl std::error::Error for AxiomError {}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq)]
pub struct AefRecord {
    pub aef_version: String,
    pub record_id: String,
    pub kind: String,
    pub subject_id: String,
    pub subject_type: String,
    pub payload: Map<String, Value>,
    pub created_at: String,
    pub previous_hash: Option<String>,
    pub hash: String,
    pub signature: Option<String>,
    pub signature_algorithm: Option<String>,
    pub ledger_id: Option<String>,
}

#[derive(Debug, Clone)]
pub struct CreateRecordInput {
    pub kind: String,
    pub subject_id: String,
    pub subject_type: String,
    pub payload: Map<String, Value>,
    pub previous_hash: Option<String>,
    pub created_at: Option<String>,
    pub record_id: Option<String>,
    pub ledger_id: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct VerifyChainError {
    pub index: usize,
    pub record_id: Option<String>,
    pub reason: String,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct VerifyChainResult {
    pub ok: bool,
    pub errors: Vec<VerifyChainError>,
}

fn reserved_kinds() -> HashSet<&'static str> {
    [
        "model.proposed", "model.validated", "model.approved", "model.deployed", "model.retired",
        "run.created", "run.completed", "evidence.pack_exported", "evidence.pack_imported",
        "incident.opened", "incident.closed", "vendor.intake", "waiver.granted", "governance.approval",
        "agent.action", "policy.enforced",
    ].into_iter().collect()
}

pub fn validate_kind(kind: &str) -> Result<(), AxiomError> {
    if kind.is_empty() || kind.len() > 128 {
        return Err(AxiomError("kind must be 1..128 characters".to_string()));
    }
    if reserved_kinds().contains(kind) || is_custom_kind(kind) {
        return Ok(());
    }
    Err(AxiomError("kind must be a reserved AEF kind or x-{org}.{name}".to_string()))
}

fn is_custom_kind(kind: &str) -> bool {
    let Some((org, name)) = kind.split_once('.') else { return false; };
    org.starts_with("x-")
        && org[2..].chars().all(|ch| ch.is_ascii_lowercase() || ch.is_ascii_digit() || ch == '-')
        && name.chars().next().is_some_and(|ch| ch.is_ascii_lowercase())
        && name.chars().all(|ch| ch.is_ascii_lowercase() || ch.is_ascii_digit() || ch == '_')
}

pub fn normalize_created_at(value: &str) -> Result<String, AxiomError> {
    if value.is_empty() {
        return Err(AxiomError("created_at is required".to_string()));
    }
    if !(value.ends_with('Z') || value.ends_with("+00:00")) {
        return Err(AxiomError("created_at must be UTC with Z or +00:00".to_string()));
    }
    let parse_value = value.replace("+00:00", "Z");
    let _parsed_utc = DateTime::parse_from_rfc3339(&parse_value)
        .map_err(|error| AxiomError(format!("created_at must be RFC3339: {error}")))?
        .with_timezone(&Utc);
    Ok(value.trim_end_matches('Z').to_string() + if value.ends_with('Z') { "+00:00" } else { "" })
}

pub fn canonical_json(value: &Value) -> Result<String, AxiomError> {
    match value {
        Value::Null => Ok("null".to_string()),
        Value::Bool(true) => Ok("true".to_string()),
        Value::Bool(false) => Ok("false".to_string()),
        Value::Number(number) => encode_number(number),
        Value::String(text) => serde_json::to_string(text).map_err(|error| AxiomError(error.to_string())),
        Value::Array(items) => {
            let mut encoded = Vec::with_capacity(items.len());
            for item in items {
                encoded.push(canonical_json(item)?);
            }
            Ok(format!("[{}]", encoded.join(",")))
        }
        Value::Object(map) => {
            let mut sorted = BTreeMap::new();
            for (key, item) in map {
                sorted.insert(key, item);
            }
            let mut encoded = Vec::with_capacity(sorted.len());
            for (key, item) in sorted {
                encoded.push(format!("{}:{}", serde_json::to_string(key).map_err(|error| AxiomError(error.to_string()))?, canonical_json(item)?));
            }
            Ok(format!("{{{}}}", encoded.join(",")))
        }
    }
}

fn encode_number(number: &Number) -> Result<String, AxiomError> {
    if number.as_f64().is_some_and(|value| !value.is_finite()) {
        return Err(AxiomError("non-finite number".to_string()));
    }
    Ok(number.to_string())
}

pub fn compute_hash(kind: &str, subject_id: &str, subject_type: &str, payload: &Map<String, Value>, created_at: &str, previous_hash: Option<&str>) -> Result<String, AxiomError> {
    let body = canonical_body(kind, subject_id, subject_type, payload, created_at, previous_hash)?;
    let mut hasher = Sha256::new();
    hasher.update(body.as_bytes());
    Ok(format!("{:x}", hasher.finalize()))
}

fn canonical_body(kind: &str, subject_id: &str, subject_type: &str, payload: &Map<String, Value>, created_at: &str, previous_hash: Option<&str>) -> Result<String, AxiomError> {
    validate_kind(kind)?;
    if subject_id.is_empty() || subject_id.len() > 255 { return Err(AxiomError("subject_id must be 1..255 characters".to_string())); }
    if subject_type.is_empty() || subject_type.len() > 50 { return Err(AxiomError("subject_type must be 1..50 characters".to_string())); }
    let created_at = normalize_created_at(created_at)?;
    if previous_hash.is_some_and(|value| !is_hex64(value)) { return Err(AxiomError("previous_hash must be lowercase sha256 hex or null".to_string())); }
    canonical_json(&json!({
        "created_at": created_at,
        "kind": kind,
        "payload": payload,
        "previous_hash": previous_hash,
        "subject_id": subject_id,
        "subject_type": subject_type,
    }))
}

pub fn create_record(input: CreateRecordInput) -> Result<AefRecord, AxiomError> {
    let created_at = normalize_created_at(&input.created_at.unwrap_or_else(|| Utc::now().to_rfc3339().replace('Z', "+00:00")))?;
    let record_id = input.record_id.unwrap_or_else(|| Uuid::new_v4().to_string());
    let hash = compute_hash(&input.kind, &input.subject_id, &input.subject_type, &input.payload, &created_at, input.previous_hash.as_deref())?;
    validate_record(AefRecord { aef_version: AEF_SPEC_VERSION.to_string(), record_id, kind: input.kind, subject_id: input.subject_id, subject_type: input.subject_type, payload: input.payload, created_at, previous_hash: input.previous_hash, hash, signature: None, signature_algorithm: None, ledger_id: input.ledger_id })
}

pub fn validate_record(record: AefRecord) -> Result<AefRecord, AxiomError> {
    if record.aef_version != AEF_SPEC_VERSION { return Err(AxiomError(format!("unsupported AEF version: {}", record.aef_version))); }
    if record.record_id.is_empty() { return Err(AxiomError("record_id is required".to_string())); }
    if !is_hex64(&record.hash) { return Err(AxiomError("hash must be lowercase sha256 hex".to_string())); }
    let expected = compute_hash(&record.kind, &record.subject_id, &record.subject_type, &record.payload, &record.created_at, record.previous_hash.as_deref())?;
    if record.hash != expected { return Err(AxiomError("hash_mismatch".to_string())); }
    Ok(record)
}

pub fn record_to_json(record: AefRecord) -> Result<String, AxiomError> {
    let record = validate_record(record)?;
    let value = serde_json::to_value(record).map_err(|error| AxiomError(error.to_string()))?;
    canonical_json(&value)
}

pub fn record_from_json(encoded: &str) -> Result<AefRecord, AxiomError> {
    let record: AefRecord = serde_json::from_str(encoded).map_err(|error| AxiomError(error.to_string()))?;
    validate_record(record)
}

pub fn verify_chain(records: &[AefRecord]) -> VerifyChainResult {
    let mut errors = Vec::new();
    let mut previous_hash: Option<String> = None;
    for (index, raw) in records.iter().enumerate() {
        match validate_record(raw.clone()) {
            Ok(record) => {
                if record.previous_hash != previous_hash {
                    errors.push(VerifyChainError { index, record_id: Some(record.record_id.clone()), reason: "broken_previous_hash_link".to_string() });
                }
                previous_hash = Some(record.hash);
            }
            Err(error) => {
                errors.push(VerifyChainError { index, record_id: Some(raw.record_id.clone()), reason: format!("invalid_record:{error}") });
                previous_hash = None;
            }
        }
    }
    VerifyChainResult { ok: errors.is_empty(), errors }
}

fn is_hex64(value: &str) -> bool {
    value.len() == 64 && value.bytes().all(|byte| byte.is_ascii_hexdigit() && !byte.is_ascii_uppercase())
}
