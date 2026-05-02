from __future__ import annotations

from types import SimpleNamespace
from uuid import uuid4

import pytest

from axiom_sdk import Record
from axiom_sdk.integrations import (
    LangChainAxiomCallbackHandler,
    LlamaIndexAxiomCallbackHandler,
    wrap_haystack_component,
)


class FakeLedger:
    def __init__(self):
        self.records: list[Record] = []
        self.hashes: dict[str, str] = {}

    def tip(self, subject_id: str) -> str | None:
        return self.hashes.get(subject_id)

    def append(self, record: Record) -> Record:
        self.records.append(record)
        self.hashes[record.subject_id] = record.hash
        return record


class FakeGeneration:
    def __init__(self, text: str):
        self.text = text


class FakeLangChainResponse:
    def __init__(self, text: str):
        self.generations = [[FakeGeneration(text)]]
        self.llm_output = {"token_usage": {"total_tokens": 12}}


class FakeHaystackComponent:
    def __init__(self, *, result=None, error: Exception | None = None):
        self.result = result
        self.error = error

    def run(self, *args, **kwargs):
        if self.error is not None:
            raise self.error
        return self.result


class HaystackFailure(RuntimeError):
    pass


def test_langchain_callback_handler_logs_success_and_failure():
    ledger = FakeLedger()
    handler = LangChainAxiomCallbackHandler(ledger)
    run_id = uuid4()

    handler.on_llm_start({"name": "gpt-5.4"}, ["hello"], run_id=run_id)
    handler.on_llm_end(FakeLangChainResponse("world"), run_id=run_id)

    assert len(ledger.records) == 1
    assert ledger.records[0].kind == "x-axiom.langchain_run"
    assert ledger.records[0].payload["status"] == "succeeded"
    assert ledger.records[0].payload["response"]["output_text"] == "world"

    failed_run_id = uuid4()
    handler.on_llm_start({"name": "gpt-5.4"}, ["hello again"], run_id=failed_run_id)
    handler.on_llm_error(RuntimeError("provider error"), run_id=failed_run_id)

    assert len(ledger.records) == 2
    assert ledger.records[1].payload["status"] == "failed"
    assert ledger.records[1].payload["error"]["type"] == "RuntimeError"


def test_llamaindex_callback_handler_logs_completed_events():
    ledger = FakeLedger()
    handler = LlamaIndexAxiomCallbackHandler(ledger)

    event_id = handler.on_event_start("LLM", payload={"query": "hi"}, event_id="evt-1")
    assert event_id == "evt-1"
    handler.on_event_end("LLM", payload={"response": "hello"}, event_id="evt-1")

    assert len(ledger.records) == 1
    assert ledger.records[0].kind == "x-axiom.llamaindex_event"
    assert ledger.records[0].payload["request"]["event_type"] == "LLM"
    assert ledger.records[0].payload["response"]["payload"]["response"] == "hello"


def test_haystack_component_wrapper_logs_result_and_errors():
    ledger = FakeLedger()
    wrapped = wrap_haystack_component(FakeHaystackComponent(result={"answers": ["ok"]}), ledger)

    result = wrapped.run(question="what happened")
    assert result == {"answers": ["ok"]}
    assert len(ledger.records) == 1
    assert ledger.records[0].kind == "x-axiom.haystack_component"
    assert ledger.records[0].payload["response"]["result"]["answers"] == ["ok"]

    wrapped_failure = wrap_haystack_component(FakeHaystackComponent(error=HaystackFailure("boom")), ledger)
    with pytest.raises(HaystackFailure, match="boom"):
        wrapped_failure.run(question="fail")
    assert len(ledger.records) == 2
    assert ledger.records[1].payload["status"] == "failed"
    assert ledger.records[1].payload["error"]["type"] == "HaystackFailure"
