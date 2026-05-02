from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import ModuleType

from axiom_sdk import Record, verify_chain

SDK_ROOT = Path(__file__).resolve().parents[2]
EXAMPLE_DIR = SDK_ROOT / "examples" / "insurance_evidence_pack"
FIXTURE_PATH = EXAMPLE_DIR / "insurance_claims_governance_aef_pack.json"
GENERATOR_PATH = EXAMPLE_DIR / "generate_pack.py"

EXPECTED_KINDS = [
    "model.proposed",
    "vendor.intake",
    "run.completed",
    "model.validated",
    "governance.approval",
    "model.approved",
    "evidence.pack_exported",
]


def _load_generator() -> ModuleType:
    spec = importlib.util.spec_from_file_location("insurance_aef_example_generator", GENERATOR_PATH)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _load_fixture() -> dict:
    return json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))


def test_insurance_aef_example_pack_fixture_is_verifier_ready():
    pack = _load_fixture()
    records = [Record.model_validate(record) for record in pack["records"]]

    result = verify_chain(records)

    assert result.ok is True
    assert result.errors == []
    assert pack["industry"] == "insurance"
    assert pack["aef_pack_version"] == "1.0"
    assert pack["record_count"] == len(EXPECTED_KINDS)
    assert [record.kind for record in records] == EXPECTED_KINDS
    assert {record.ledger_id for record in records} == {"ledger-insurance-demo-2026-q2"}
    assert records[0].previous_hash is None
    assert records[-1].subject_type == "evidence_pack"
    assert pack["verification"]["chain_ok"] is True
    assert pack["verification"]["genesis_hash"] == records[0].hash
    assert pack["verification"]["tip_hash"] == records[-1].hash


def test_insurance_aef_example_pack_carries_naic_review_context():
    pack = _load_fixture()
    records = [Record.model_validate(record) for record in pack["records"]]
    proposed, vendor_intake, validation_run, validated, approval, approved, exported = records

    assert proposed.payload["business_process"] == "claims_triage"
    assert "NAIC-Model-Bulletin-2023" in proposed.payload["framework_refs"]
    assert proposed.payload["prohibited_use"] == "Automated claim denial or final coverage determination."
    assert vendor_intake.payload["data_processing_mode"] == "metadata_and_redacted_claim_text_only"
    assert vendor_intake.payload["due_diligence_status"] == "conditionally_accepted"
    assert validation_run.payload["bias_checks"]["protected_class_proxy_review"] == "completed"
    assert validated.payload["decision"] == "pass_with_monitoring_conditions"
    assert approval.payload["human_review_required"] is True
    assert approved.payload["next_review_due"] == "2026-07-08"

    included = exported.payload["included_items"]
    assert len(included) == len(records) - 1
    assert [item["hash"] for item in included] == [record.hash for record in records[:-1]]
    assert exported.payload["framework"] == "NAIC Model Bulletin insurance AI governance review"
    assert exported.payload["redaction_profile"] == "auditor_safe_metadata_only"
    assert pack["subject"]["evidence_pack_id"] == exported.subject_id


def test_insurance_aef_example_pack_generator_matches_committed_fixture(tmp_path: Path):
    generator = _load_generator()
    generated_path = generator.write_pack(tmp_path / "generated_pack.json")

    generated = json.loads(generated_path.read_text(encoding="utf-8"))
    committed = _load_fixture()

    assert generated == committed
