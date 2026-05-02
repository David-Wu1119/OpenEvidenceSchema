from __future__ import annotations

from axiom_sdk import Record, VerifyResult
from axiom_mcp import server as server_module


class _FakeClient:
    def __init__(self):
        self.appended = None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return None

    def tip(self, subject_id: str):
        return "a" * 64

    def append(self, record: Record) -> Record:
        self.appended = record
        return record

    def list(self, subject_id=None, ledger_id=None):
        return [
            Record.create(
                kind="run.completed",
                subject_id=subject_id or "run-1",
                subject_type="run",
                payload={"status": "ok"},
                previous_hash=None,
                created_at="2026-04-22T12:00:00+00:00",
            )
        ]


def test_axiom_log_tool_builds_and_appends_record(monkeypatch):
    fake_client = _FakeClient()
    monkeypatch.setattr(server_module, "_build_client", lambda: fake_client)
    monkeypatch.setattr(server_module, "_build_signer_from_env", lambda: None)

    result = server_module.axiom_log_tool(
        kind="model.deployed",
        subject_id="model-1",
        subject_type="model",
        payload={"traffic_pct": 100},
    )

    assert fake_client.appended is not None
    assert fake_client.appended.previous_hash == "a" * 64
    assert result["record_id"] == fake_client.appended.record_id
    assert result["hash"] == fake_client.appended.hash


def test_axiom_verify_tool_returns_structured_result(monkeypatch):
    monkeypatch.setattr(server_module, "_build_client", lambda: _FakeClient())
    result = server_module.axiom_verify_tool(subject_id="run-1")

    assert result == VerifyResult(ok=True, errors=[]).model_dump(mode="json")
