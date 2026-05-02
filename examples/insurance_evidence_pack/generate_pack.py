from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from axiom_sdk import Record, verify_chain

PACK_ID = "insurance-claims-triage-naic-aef-example-2026-q2"
LEDGER_ID = "ledger-insurance-demo-2026-q2"
MODEL_ID = "claims-triage-v3"
EVIDENCE_PACK_ID = "evidence-pack-insurance-claims-triage-2026-q2"
DEFAULT_OUTPUT_PATH = Path(__file__).with_name("insurance_claims_governance_aef_pack.json")

_RECORD_IDS = {
    "model_proposed": "00000000-0000-4000-8000-000000000001",
    "vendor_intake": "00000000-0000-4000-8000-000000000002",
    "validation_run": "00000000-0000-4000-8000-000000000003",
    "model_validated": "00000000-0000-4000-8000-000000000004",
    "governance_approval": "00000000-0000-4000-8000-000000000005",
    "model_approved": "00000000-0000-4000-8000-000000000006",
    "pack_exported": "00000000-0000-4000-8000-000000000007",
}


def _record(
    *,
    kind: str,
    subject_id: str,
    subject_type: str,
    payload: dict[str, Any],
    previous_hash: str | None,
    created_at: str,
    record_id: str,
) -> Record:
    return Record.create(
        kind=kind,
        subject_id=subject_id,
        subject_type=subject_type,
        payload=payload,
        previous_hash=previous_hash,
        created_at=created_at,
        record_id=record_id,
        ledger_id=LEDGER_ID,
    )


def build_records() -> list[Record]:
    records: list[Record] = []

    proposed = _record(
        kind="model.proposed",
        subject_id=MODEL_ID,
        subject_type="model",
        payload={
            "ai_system_id": "ai-system-insurance-claims-triage",
            "business_process": "claims_triage",
            "data_categories": [
                "claim_notes",
                "policy_metadata",
                "prior_claim_history",
            ],
            "deployment_scope": "internal_claims_operations",
            "framework_refs": [
                "NAIC-Model-Bulletin-2023",
                "NIST-AI-RMF-1.0",
                "NYDFS-Insurance-Circular-Letter-2024-07",
            ],
            "intended_use": "Prioritize inbound property claims for adjuster review; not authorized to deny, price, or settle claims without human approval.",
            "jurisdictions": ["CA", "NY", "TX"],
            "owner": "claims_operations",
            "prohibited_use": "Automated claim denial or final coverage determination.",
            "risk_tier": "customer_impacting_high_review",
        },
        previous_hash=None,
        created_at="2026-04-01T14:00:00+00:00",
        record_id=_RECORD_IDS["model_proposed"],
    )
    records.append(proposed)

    vendor_intake = _record(
        kind="vendor.intake",
        subject_id="vendor-claims-llm-assist",
        subject_type="vendor",
        payload={
            "capability": "Hosted language-model summarization for claim notes and adjuster queue hints.",
            "data_processing_mode": "metadata_and_redacted_claim_text_only",
            "due_diligence_status": "conditionally_accepted",
            "evidence_refs": [
                {
                    "digest_sha256": "1111111111111111111111111111111111111111111111111111111111111111",
                    "id": "vendor-soc2-2026-03",
                    "title": "SOC 2 Type II bridge letter",
                },
                {
                    "digest_sha256": "2222222222222222222222222222222222222222222222222222222222222222",
                    "id": "vendor-ai-controls-2026-03",
                    "title": "AI control questionnaire",
                },
            ],
            "expiry": "2026-10-01",
            "residual_risk": "medium",
            "reviewer": "third_party_risk",
            "vendor_name": "Example Claims AI Vendor",
        },
        previous_hash=records[-1].hash,
        created_at="2026-04-01T15:00:00+00:00",
        record_id=_RECORD_IDS["vendor_intake"],
    )
    records.append(vendor_intake)

    validation_run = _record(
        kind="run.completed",
        subject_id="validation-run-2026-q2-claims-triage",
        subject_type="run",
        payload={
            "artifacts": [
                {
                    "digest_sha256": "3333333333333333333333333333333333333333333333333333333333333333",
                    "id": "claims-triage-eval-report-2026-q2",
                    "type": "evaluation_report",
                }
            ],
            "bias_checks": {
                "protected_class_proxy_review": "completed",
                "state_queue_delta_threshold_pct": 5,
                "worst_state_queue_delta_pct": 2.4,
            },
            "code_version": "claims-triage@8f4d3d1",
            "dataset_refs": [
                "claims-sample-redacted-2026-q1",
                "human-adjuster-outcomes-2025-q4",
            ],
            "duration_seconds": 1840,
            "metrics": {
                "adjuster_queue_precision": 0.91,
                "critical_claim_recall": 0.94,
                "hallucination_rate": 0.006,
            },
            "parameters": {
                "max_claim_note_chars": 6000,
                "redaction_policy": "insurance-claims-v2",
            },
        },
        previous_hash=records[-1].hash,
        created_at="2026-04-03T20:30:00+00:00",
        record_id=_RECORD_IDS["validation_run"],
    )
    records.append(validation_run)

    validated = _record(
        kind="model.validated",
        subject_id=MODEL_ID,
        subject_type="model",
        payload={
            "decision": "pass_with_monitoring_conditions",
            "evidence_pack_ref": EVIDENCE_PACK_ID,
            "monitoring_conditions": [
                "Monthly state-level queue distribution drift review.",
                "Quarterly hallucination sampling by claims QA.",
                "Vendor control evidence refresh before 2026-10-01.",
            ],
            "run_ref": validation_run.subject_id,
            "validator": "model_risk_management",
        },
        previous_hash=records[-1].hash,
        created_at="2026-04-04T16:00:00+00:00",
        record_id=_RECORD_IDS["model_validated"],
    )
    records.append(validated)

    governance_approval = _record(
        kind="governance.approval",
        subject_id="approval-claims-triage-v3-2026-q2",
        subject_type="approval",
        payload={
            "approval_scope": "limited_production_use",
            "approved_wording_sha256": "4444444444444444444444444444444444444444444444444444444444444444",
            "approvals": [
                {
                    "decision": "approve",
                    "name": "Maya Patel",
                    "role": "compliance",
                    "signed_at": "2026-04-05T13:10:00+00:00",
                },
                {
                    "decision": "approve",
                    "name": "Jon Reed",
                    "role": "legal",
                    "signed_at": "2026-04-05T13:25:00+00:00",
                },
                {
                    "decision": "approve",
                    "name": "Avery Chen",
                    "role": "model_risk",
                    "signed_at": "2026-04-05T13:40:00+00:00",
                },
            ],
            "framework_refs": ["NAIC-Model-Bulletin-2023"],
            "human_review_required": True,
        },
        previous_hash=records[-1].hash,
        created_at="2026-04-05T14:00:00+00:00",
        record_id=_RECORD_IDS["governance_approval"],
    )
    records.append(governance_approval)

    approved = _record(
        kind="model.approved",
        subject_id=MODEL_ID,
        subject_type="model",
        payload={
            "approval_ref": governance_approval.subject_id,
            "approver": "ai_governance_council",
            "conditions": [
                "No autonomous claim denial.",
                "Adverse-impact escalations must be reviewed by compliance within two business days.",
                "All queue-recommendation explanations must be retained for one year.",
            ],
            "effective_date": "2026-04-08",
            "next_review_due": "2026-07-08",
            "signed_approval_sha256": "5555555555555555555555555555555555555555555555555555555555555555",
        },
        previous_hash=records[-1].hash,
        created_at="2026-04-05T15:00:00+00:00",
        record_id=_RECORD_IDS["model_approved"],
    )
    records.append(approved)

    exported = _record(
        kind="evidence.pack_exported",
        subject_id=EVIDENCE_PACK_ID,
        subject_type="evidence_pack",
        payload={
            "exporter": "axiom-sdk-example-generator",
            "framework": "NAIC Model Bulletin insurance AI governance review",
            "included_items": [
                {
                    "hash": record.hash,
                    "kind": record.kind,
                    "record_id": record.record_id,
                    "subject_id": record.subject_id,
                }
                for record in records
            ],
            "limitations": [
                "Synthetic example only; not legal advice and not a substitute for carrier-specific regulatory review.",
                "Digest values reference example evidence placeholders and must be replaced with real artifact hashes in production.",
            ],
            "pack_id": PACK_ID,
            "recipient_role": "examiner_or_auditor",
            "redaction_profile": "auditor_safe_metadata_only",
        },
        previous_hash=records[-1].hash,
        created_at="2026-04-06T12:00:00+00:00",
        record_id=_RECORD_IDS["pack_exported"],
    )
    records.append(exported)

    return records


def build_pack() -> dict[str, Any]:
    records = build_records()
    verification = verify_chain(records)
    return {
        "aef_pack_version": "1.0",
        "description": "Deterministic insurance claims-triage governance example for AEF verifier demos.",
        "industry": "insurance",
        "ledger_id": LEDGER_ID,
        "pack_id": PACK_ID,
        "record_count": len(records),
        "records": [record.model_dump(mode="json") for record in records],
        "subject": {
            "ai_system_id": "ai-system-insurance-claims-triage",
            "evidence_pack_id": EVIDENCE_PACK_ID,
            "model_id": MODEL_ID,
        },
        "verification": {
            "chain_ok": verification.ok,
            "errors": [error.model_dump(mode="json") for error in verification.errors],
            "genesis_hash": records[0].hash,
            "tip_hash": records[-1].hash,
        },
    }


def write_pack(output_path: Path = DEFAULT_OUTPUT_PATH) -> Path:
    pack = build_pack()
    if not pack["verification"]["chain_ok"]:
        raise RuntimeError("cannot write an AEF pack with a failing hash-chain verification")
    output_path.write_text(json.dumps(pack, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return output_path


def main() -> None:
    output_path = write_pack()
    print(f"wrote {output_path}")


if __name__ == "__main__":
    main()
