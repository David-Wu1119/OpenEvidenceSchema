from __future__ import annotations

from types import SimpleNamespace

import pytest

from axiom_sdk import Record
from axiom_sdk.middleware import wrap_anthropic_client, wrap_openai_client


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


class FakeOpenAIResponses:
    def __init__(self, response=None, error: Exception | None = None):
        self.response = response
        self.error = error

    def create(self, **kwargs):
        if self.error is not None:
            raise self.error
        return self.response


class FakeOpenAIChatCompletions(FakeOpenAIResponses):
    pass


class FakeAnthropicMessages(FakeOpenAIResponses):
    pass


class FakeOpenAIClient:
    def __init__(self, response=None, chat_response=None, error: Exception | None = None):
        self.responses = FakeOpenAIResponses(response=response, error=error)
        self.chat = SimpleNamespace(completions=FakeOpenAIChatCompletions(response=chat_response or response, error=error))


class FakeAnthropicClient:
    def __init__(self, response=None, error: Exception | None = None):
        self.messages = FakeAnthropicMessages(response=response, error=error)


class ProviderFailure(RuntimeError):
    pass


def test_wrap_openai_client_logs_responses_and_chat_calls():
    ledger = FakeLedger()
    response = {
        "id": "resp_123",
        "model": "gpt-5.4",
        "status": "completed",
        "output_text": "hello",
        "usage": {"input_tokens": 10, "output_tokens": 4, "total_tokens": 14},
    }
    client = wrap_openai_client(
        FakeOpenAIClient(response=response),
        ledger,
        subject_id_factory=lambda request, response, error: "workflow-1",
    )

    first = client.responses.create(model="gpt-5.4", input="hi")
    second = client.chat.completions.create(model="gpt-5.4", messages=[{"role": "user", "content": "hi"}])

    assert first == response
    assert second == response
    assert len(ledger.records) == 2
    assert ledger.records[0].kind == "x-axiom.openai_call"
    assert ledger.records[0].payload["status"] == "succeeded"
    assert ledger.records[0].payload["response"]["id"] == "resp_123"
    assert ledger.records[1].payload["operation"] == "chat.completions.create"
    assert ledger.records[1].previous_hash == ledger.records[0].hash


def test_wrap_anthropic_client_logs_failures_and_reraises():
    ledger = FakeLedger()
    client = wrap_anthropic_client(
        FakeAnthropicClient(error=ProviderFailure("anthropic unavailable")),
        ledger,
        subject_id_factory=lambda request, response, error: "conversation-1",
    )

    with pytest.raises(ProviderFailure, match="anthropic unavailable"):
        client.messages.create(model="claude-3-7-sonnet", messages=[{"role": "user", "content": "hi"}], max_tokens=256)

    assert len(ledger.records) == 1
    assert ledger.records[0].kind == "x-axiom.anthropic_call"
    assert ledger.records[0].payload["status"] == "failed"
    assert ledger.records[0].payload["error"]["type"] == "ProviderFailure"
