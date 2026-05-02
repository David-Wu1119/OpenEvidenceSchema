from __future__ import annotations

import warnings
from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import Any, Callable, Literal, Protocol
from uuid import uuid4

from .canonical import ensure_json_payload
from .record import Record
from .signing import Signer

LogFailureMode = Literal["raise", "warn"]
SubjectIdFactory = Callable[[dict[str, Any], Any | None, Exception | None], str]


class LedgerClient(Protocol):
    def append(self, record: Record) -> Record:
        ...

    def tip(self, subject_id: str) -> str | None:
        ...


@dataclass
class _MiddlewareState:
    ledger: LedgerClient
    provider: str
    kind: str
    subject_type: str
    signer: Signer | None = None
    on_log_failure: LogFailureMode = "raise"
    subject_id_factory: SubjectIdFactory | None = None
    _hash_cache: dict[str, str] = field(default_factory=dict)

    def _default_subject_id(self, request_summary: dict[str, Any], response_summary: Any | None, error: Exception | None) -> str:
        response_id = _extract_value(response_summary, "id") if response_summary is not None else None
        if isinstance(response_id, str) and response_id:
            return response_id
        request_id = _extract_value(request_summary, "request_id")
        if isinstance(request_id, str) and request_id:
            return request_id
        model = _extract_value(request_summary, "model")
        if isinstance(model, str) and model:
            return f"{self.provider}:{model}:{uuid4().hex}"
        return f"{self.provider}:{uuid4().hex}"

    def _resolve_subject_id(self, request_summary: dict[str, Any], response_summary: Any | None, error: Exception | None) -> str:
        factory = self.subject_id_factory or self._default_subject_id
        subject_id = factory(request_summary, response_summary, error)
        if not isinstance(subject_id, str) or not subject_id.strip():
            raise ValueError("subject_id_factory must return a non-empty string")
        return subject_id.strip()

    def _previous_hash(self, subject_id: str) -> str | None:
        if subject_id in self._hash_cache:
            return self._hash_cache[subject_id]
        previous_hash = self.ledger.tip(subject_id)
        if previous_hash:
            self._hash_cache[subject_id] = previous_hash
        return previous_hash

    def append(self, *, operation: str, request_summary: dict[str, Any], response_summary: dict[str, Any] | None, error: Exception | None) -> Record:
        subject_id = self._resolve_subject_id(request_summary, response_summary, error)
        payload = {
            "provider": self.provider,
            "operation": operation,
            "status": "failed" if error is not None else "succeeded",
            "request": request_summary,
        }
        if response_summary is not None:
            payload["response"] = response_summary
        if error is not None:
            payload["error"] = {
                "type": error.__class__.__name__,
                "message": str(error),
            }
        ensure_json_payload(payload)
        record = Record.create(
            kind=self.kind,
            subject_id=subject_id,
            subject_type=self.subject_type,
            payload=payload,
            previous_hash=self._previous_hash(subject_id),
            signer=self.signer,
        )
        appended = self.ledger.append(record)
        self._hash_cache[subject_id] = appended.hash
        return appended

    def handle_log_failure(self, exc: Exception) -> None:
        if self.on_log_failure == "warn":
            warnings.warn(f"Axiom middleware logging failed: {exc}", RuntimeWarning, stacklevel=2)
            return
        raise exc


class _AttrProxy:
    def __init__(self, target: Any):
        self._target = target

    def __getattr__(self, name: str) -> Any:
        return getattr(self._target, name)


def _extract_value(obj: Any, key: str) -> Any:
    if obj is None:
        return None
    if isinstance(obj, dict):
        return obj.get(key)
    if hasattr(obj, key):
        return getattr(obj, key)
    if hasattr(obj, "get"):
        try:
            return obj.get(key)
        except Exception:
            return None
    return None


def _json_safe_subset(source: dict[str, Any], keys: list[str]) -> dict[str, Any]:
    subset = {key: source[key] for key in keys if key in source and source[key] is not None}
    ensure_json_payload(subset)
    return subset


def _coerce_usage_summary(value: Any) -> dict[str, Any] | None:
    if value is None:
        return None
    if hasattr(value, "model_dump"):
        raw = value.model_dump(mode="json")
    elif isinstance(value, dict):
        raw = value
    elif hasattr(value, "__dict__"):
        raw = {key: item for key, item in vars(value).items() if not key.startswith("_")}
    else:
        return None
    if not isinstance(raw, dict):
        return None
    result: dict[str, Any] = {}
    for key in (
        "input_tokens",
        "output_tokens",
        "total_tokens",
        "cache_creation_input_tokens",
        "cache_read_input_tokens",
    ):
        value = raw.get(key)
        if isinstance(value, int):
            result[key] = value
    if not result:
        return None
    ensure_json_payload(result)
    return result


def _extract_openai_output_text(response: Any) -> str | None:
    output_text = _extract_value(response, "output_text")
    if isinstance(output_text, str) and output_text:
        return output_text
    output = _extract_value(response, "output")
    if isinstance(output, list):
        texts: list[str] = []
        for item in output:
            if isinstance(item, dict):
                content = item.get("content")
            else:
                content = getattr(item, "content", None)
            if isinstance(content, list):
                for block in content:
                    if isinstance(block, dict):
                        if block.get("type") in {"output_text", "text"} and isinstance(block.get("text"), str):
                            texts.append(block["text"])
                    else:
                        if getattr(block, "type", None) in {"output_text", "text"} and isinstance(getattr(block, "text", None), str):
                            texts.append(block.text)
        if texts:
            return "\n".join(texts)
    return None


def _extract_anthropic_text(response: Any) -> str | None:
    content = _extract_value(response, "content")
    if not isinstance(content, list):
        return None
    texts: list[str] = []
    for block in content:
        if isinstance(block, dict):
            if block.get("type") == "text" and isinstance(block.get("text"), str):
                texts.append(block["text"])
        else:
            if getattr(block, "type", None) == "text" and isinstance(getattr(block, "text", None), str):
                texts.append(block.text)
    if texts:
        return "\n".join(texts)
    return None


def _summarize_openai_request(operation: str, kwargs: dict[str, Any]) -> dict[str, Any]:
    summary = {"operation": operation}
    summary.update(
        _json_safe_subset(
            kwargs,
            [
                "model",
                "input",
                "messages",
                "tools",
                "tool_choice",
                "temperature",
                "top_p",
                "metadata",
                "response_format",
                "max_output_tokens",
                "max_tokens",
                "stream",
                "instructions",
            ],
        )
    )
    return summary


def _summarize_openai_response(operation: str, response: Any) -> dict[str, Any]:
    summary = {
        "operation": operation,
        "id": _extract_value(response, "id"),
        "model": _extract_value(response, "model"),
        "status": _extract_value(response, "status") or _extract_value(response, "finish_reason"),
    }
    output_text = _extract_openai_output_text(response)
    if output_text:
        summary["output_text"] = output_text
    usage = _coerce_usage_summary(_extract_value(response, "usage"))
    if usage:
        summary["usage"] = usage
    ensure_json_payload(summary)
    return summary


def _summarize_anthropic_request(kwargs: dict[str, Any]) -> dict[str, Any]:
    summary = {
        "operation": "messages.create",
    }
    summary.update(
        _json_safe_subset(
            kwargs,
            [
                "model",
                "messages",
                "system",
                "temperature",
                "top_p",
                "metadata",
                "tools",
                "tool_choice",
                "max_tokens",
                "stream",
            ],
        )
    )
    return summary


def _summarize_anthropic_response(response: Any) -> dict[str, Any]:
    summary = {
        "operation": "messages.create",
        "id": _extract_value(response, "id"),
        "model": _extract_value(response, "model"),
        "stop_reason": _extract_value(response, "stop_reason"),
        "stop_sequence": _extract_value(response, "stop_sequence"),
    }
    output_text = _extract_anthropic_text(response)
    if output_text:
        summary["output_text"] = output_text
    usage = _coerce_usage_summary(_extract_value(response, "usage"))
    if usage:
        summary["usage"] = usage
    ensure_json_payload(summary)
    return summary


class _WrappedOpenAIResponses(_AttrProxy):
    def __init__(self, target: Any, state: _MiddlewareState):
        super().__init__(target)
        self._state = state

    def create(self, **kwargs: Any) -> Any:
        request_summary = _summarize_openai_request("responses.create", kwargs)
        try:
            response = self._target.create(**kwargs)
        except Exception as exc:
            try:
                self._state.append(
                    operation="responses.create",
                    request_summary=request_summary,
                    response_summary=None,
                    error=exc,
                )
            except Exception as log_exc:
                self._state.handle_log_failure(log_exc)
            raise
        try:
            self._state.append(
                operation="responses.create",
                request_summary=request_summary,
                response_summary=_summarize_openai_response("responses.create", response),
                error=None,
            )
        except Exception as exc:
            self._state.handle_log_failure(exc)
        return response


class _WrappedOpenAIChatCompletions(_AttrProxy):
    def __init__(self, target: Any, state: _MiddlewareState):
        super().__init__(target)
        self._state = state

    def create(self, **kwargs: Any) -> Any:
        request_summary = _summarize_openai_request("chat.completions.create", kwargs)
        try:
            response = self._target.create(**kwargs)
        except Exception as exc:
            try:
                self._state.append(
                    operation="chat.completions.create",
                    request_summary=request_summary,
                    response_summary=None,
                    error=exc,
                )
            except Exception as log_exc:
                self._state.handle_log_failure(log_exc)
            raise
        try:
            self._state.append(
                operation="chat.completions.create",
                request_summary=request_summary,
                response_summary=_summarize_openai_response("chat.completions.create", response),
                error=None,
            )
        except Exception as exc:
            self._state.handle_log_failure(exc)
        return response


class _WrappedAnthropicMessages(_AttrProxy):
    def __init__(self, target: Any, state: _MiddlewareState):
        super().__init__(target)
        self._state = state

    def create(self, **kwargs: Any) -> Any:
        request_summary = _summarize_anthropic_request(kwargs)
        try:
            response = self._target.create(**kwargs)
        except Exception as exc:
            try:
                self._state.append(
                    operation="messages.create",
                    request_summary=request_summary,
                    response_summary=None,
                    error=exc,
                )
            except Exception as log_exc:
                self._state.handle_log_failure(log_exc)
            raise
        try:
            self._state.append(
                operation="messages.create",
                request_summary=request_summary,
                response_summary=_summarize_anthropic_response(response),
                error=None,
            )
        except Exception as exc:
            self._state.handle_log_failure(exc)
        return response


class _OpenAIClientProxy(_AttrProxy):
    def __init__(self, target: Any, state: _MiddlewareState):
        super().__init__(target)
        if not hasattr(target, "responses"):
            raise TypeError("OpenAI client must expose responses")
        self.responses = _WrappedOpenAIResponses(target.responses, state)
        if hasattr(target, "chat") and hasattr(target.chat, "completions"):
            self.chat = SimpleNamespace(completions=_WrappedOpenAIChatCompletions(target.chat.completions, state))


class _AnthropicClientProxy(_AttrProxy):
    def __init__(self, target: Any, state: _MiddlewareState):
        super().__init__(target)
        if not hasattr(target, "messages"):
            raise TypeError("Anthropic client must expose messages")
        self.messages = _WrappedAnthropicMessages(target.messages, state)


def wrap_openai_client(
    client: Any,
    ledger: LedgerClient,
    *,
    signer: Signer | None = None,
    subject_type: str = "llm_call",
    subject_id_factory: SubjectIdFactory | None = None,
    on_log_failure: LogFailureMode = "raise",
    kind: str = "x-axiom.openai_call",
) -> Any:
    state = _MiddlewareState(
        ledger=ledger,
        provider="openai",
        kind=kind,
        subject_type=subject_type,
        signer=signer,
        on_log_failure=on_log_failure,
        subject_id_factory=subject_id_factory,
    )
    return _OpenAIClientProxy(client, state)


def wrap_anthropic_client(
    client: Any,
    ledger: LedgerClient,
    *,
    signer: Signer | None = None,
    subject_type: str = "llm_call",
    subject_id_factory: SubjectIdFactory | None = None,
    on_log_failure: LogFailureMode = "raise",
    kind: str = "x-axiom.anthropic_call",
) -> Any:
    state = _MiddlewareState(
        ledger=ledger,
        provider="anthropic",
        kind=kind,
        subject_type=subject_type,
        signer=signer,
        on_log_failure=on_log_failure,
        subject_id_factory=subject_id_factory,
    )
    return _AnthropicClientProxy(client, state)
