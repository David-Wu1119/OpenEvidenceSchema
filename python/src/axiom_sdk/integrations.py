from __future__ import annotations

from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import Any, Callable, Literal, Protocol
from uuid import UUID, uuid4

from .canonical import ensure_json_payload
from .record import Record
from .signing import Signer

LogFailureMode = Literal["raise", "warn"]
SubjectIdFactory = Callable[[dict[str, Any], dict[str, Any] | None, Exception | None], str]


class LedgerClient(Protocol):
    def append(self, record: Record) -> Record:
        ...

    def tip(self, subject_id: str) -> str | None:
        ...


class _FallbackBaseCallbackHandler:
    raise_error = True


class _FallbackLlamaIndexHandler:
    def start_trace(self, trace_id: str | None = None) -> None:
        return None

    def end_trace(self, trace_id: str | None = None, trace_map: dict[str, list[str]] | None = None) -> None:
        return None


try:
    from langchain_core.callbacks import BaseCallbackHandler as _LangChainBaseCallbackHandler
except Exception:  # pragma: no cover - optional dependency
    _LangChainBaseCallbackHandler = _FallbackBaseCallbackHandler

try:
    from llama_index.core.callbacks.base_handler import BaseCallbackHandler as _LlamaIndexBaseCallbackHandler
except Exception:  # pragma: no cover - optional dependency
    _LlamaIndexBaseCallbackHandler = _FallbackLlamaIndexHandler


@dataclass
class _AxiomLogState:
    ledger: LedgerClient
    kind: str
    subject_type: str
    provider: str
    signer: Signer | None = None
    on_log_failure: LogFailureMode = "raise"
    subject_id_factory: SubjectIdFactory | None = None
    _hash_cache: dict[str, str] = field(default_factory=dict)

    def _default_subject_id(
        self,
        request_summary: dict[str, Any],
        response_summary: dict[str, Any] | None,
        error: Exception | None,
    ) -> str:
        if response_summary:
            for key in ("id", "run_id", "event_id", "component", "model"):
                value = response_summary.get(key)
                if isinstance(value, str) and value:
                    return f"{self.provider}:{value}"
        for key in ("run_id", "event_id", "component", "model"):
            value = request_summary.get(key)
            if isinstance(value, str) and value:
                return f"{self.provider}:{value}"
        return f"{self.provider}:{uuid4().hex}"

    def resolve_subject_id(
        self,
        request_summary: dict[str, Any],
        response_summary: dict[str, Any] | None,
        error: Exception | None,
    ) -> str:
        factory = self.subject_id_factory or self._default_subject_id
        subject_id = factory(request_summary, response_summary, error)
        if not isinstance(subject_id, str) or not subject_id.strip():
            raise ValueError("subject_id_factory must return a non-empty string")
        return subject_id.strip()

    def previous_hash(self, subject_id: str) -> str | None:
        if subject_id in self._hash_cache:
            return self._hash_cache[subject_id]
        previous = self.ledger.tip(subject_id)
        if previous:
            self._hash_cache[subject_id] = previous
        return previous

    def append(self, *, request_summary: dict[str, Any], response_summary: dict[str, Any] | None, error: Exception | None) -> Record:
        ensure_json_payload(request_summary)
        if response_summary is not None:
            ensure_json_payload(response_summary)
        subject_id = self.resolve_subject_id(request_summary, response_summary, error)
        payload: dict[str, Any] = {
            "provider": self.provider,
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
            previous_hash=self.previous_hash(subject_id),
            signer=self.signer,
        )
        appended = self.ledger.append(record)
        self._hash_cache[subject_id] = appended.hash
        return appended

    def handle_log_failure(self, exc: Exception) -> None:
        if self.on_log_failure == "warn":
            import warnings

            warnings.warn(f"Axiom integration logging failed: {exc}", RuntimeWarning, stacklevel=2)
            return
        raise exc


def _stringify_run_id(value: Any) -> str | None:
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, str) and value:
        return value
    return None


def _coerce_json_value(value: Any) -> Any:
    if value is None or isinstance(value, (str, bool, int, float)):
        return value
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, list):
        return [_coerce_json_value(item) for item in value]
    if isinstance(value, tuple):
        return [_coerce_json_value(item) for item in value]
    if isinstance(value, dict):
        return {str(key): _coerce_json_value(item) for key, item in value.items()}
    if hasattr(value, "model_dump"):
        dumped = value.model_dump(mode="json")
        return _coerce_json_value(dumped)
    if hasattr(value, "dict"):
        try:
            dumped = value.dict()
        except Exception:
            return str(value)
        return _coerce_json_value(dumped)
    if hasattr(value, "__dict__"):
        return {
            key: _coerce_json_value(item)
            for key, item in vars(value).items()
            if not key.startswith("_")
        }
    return str(value)


def _truncate_text(value: Any, *, limit: int = 2000) -> str | None:
    if value is None:
        return None
    text = value if isinstance(value, str) else str(value)
    if len(text) <= limit:
        return text
    return text[:limit] + "…"


def _extract_langchain_generation_text(response: Any) -> str | None:
    generations = getattr(response, "generations", None)
    if not isinstance(generations, list):
        return None
    texts: list[str] = []
    for batch in generations:
        if not isinstance(batch, list):
            continue
        for generation in batch:
            text = getattr(generation, "text", None)
            if not isinstance(text, str):
                message = getattr(generation, "message", None)
                text = getattr(message, "content", None)
            if isinstance(text, str) and text:
                texts.append(text)
    if texts:
        return "\n".join(texts)
    return None


class LangChainAxiomCallbackHandler(_LangChainBaseCallbackHandler):
    def __init__(
        self,
        ledger: LedgerClient,
        *,
        signer: Signer | None = None,
        subject_type: str = "agent_run",
        subject_id_factory: SubjectIdFactory | None = None,
        on_log_failure: LogFailureMode = "raise",
        kind: str = "x-axiom.langchain_run",
    ) -> None:
        super().__init__()
        self.raise_error = on_log_failure == "raise"
        self._state = _AxiomLogState(
            ledger=ledger,
            kind=kind,
            subject_type=subject_type,
            provider="langchain",
            signer=signer,
            on_log_failure=on_log_failure,
            subject_id_factory=subject_id_factory,
        )
        self._pending: dict[str, dict[str, Any]] = {}

    def on_llm_start(self, serialized: dict[str, Any], prompts: list[str], *, run_id: UUID, parent_run_id: UUID | None = None, tags=None, metadata=None, **kwargs: Any) -> Any:
        run_key = _stringify_run_id(run_id) or uuid4().hex
        self._pending[run_key] = {
            "operation": "llm",
            "run_id": run_key,
            "parent_run_id": _stringify_run_id(parent_run_id),
            "serialized": _coerce_json_value(serialized),
            "prompts": _coerce_json_value(prompts),
            "tags": _coerce_json_value(tags),
            "metadata": _coerce_json_value(metadata),
            "invocation_params": _coerce_json_value(kwargs),
            "model": _coerce_json_value(getattr(serialized, "get", lambda _k, _d=None: None)("name") if isinstance(serialized, dict) else None),
        }
        return None

    def on_chat_model_start(self, serialized: dict[str, Any], messages: list[list[Any]], *, run_id: UUID, parent_run_id: UUID | None = None, tags=None, metadata=None, **kwargs: Any) -> Any:
        run_key = _stringify_run_id(run_id) or uuid4().hex
        self._pending[run_key] = {
            "operation": "chat_model",
            "run_id": run_key,
            "parent_run_id": _stringify_run_id(parent_run_id),
            "serialized": _coerce_json_value(serialized),
            "messages": _coerce_json_value(messages),
            "tags": _coerce_json_value(tags),
            "metadata": _coerce_json_value(metadata),
            "invocation_params": _coerce_json_value(kwargs),
            "model": _coerce_json_value(serialized.get("name") if isinstance(serialized, dict) else None),
        }
        return None

    def on_llm_end(self, response: Any, *, run_id: UUID, **kwargs: Any) -> Any:
        run_key = _stringify_run_id(run_id) or uuid4().hex
        request_summary = self._pending.pop(run_key, {"operation": "llm", "run_id": run_key})
        response_summary = {
            "run_id": run_key,
            "llm_output": _coerce_json_value(getattr(response, "llm_output", None)),
            "output_text": _truncate_text(_extract_langchain_generation_text(response)),
        }
        try:
            self._state.append(request_summary=request_summary, response_summary=response_summary, error=None)
        except Exception as exc:
            self._state.handle_log_failure(exc)
        return None

    def on_llm_error(self, error: BaseException, *, run_id: UUID, **kwargs: Any) -> Any:
        run_key = _stringify_run_id(run_id) or uuid4().hex
        request_summary = self._pending.pop(run_key, {"operation": "llm", "run_id": run_key})
        try:
            self._state.append(
                request_summary=request_summary,
                response_summary=None,
                error=error if isinstance(error, Exception) else RuntimeError(str(error)),
            )
        except Exception as exc:
            self._state.handle_log_failure(exc)
        return None


class LlamaIndexAxiomCallbackHandler(_LlamaIndexBaseCallbackHandler):
    def __init__(
        self,
        ledger: LedgerClient,
        *,
        signer: Signer | None = None,
        subject_type: str = "agent_run",
        subject_id_factory: SubjectIdFactory | None = None,
        on_log_failure: LogFailureMode = "raise",
        kind: str = "x-axiom.llamaindex_event",
    ) -> None:
        try:
            super().__init__(event_starts_to_ignore=[], event_ends_to_ignore=[])
        except TypeError:
            try:
                super().__init__()
            except Exception:
                pass
        self._state = _AxiomLogState(
            ledger=ledger,
            kind=kind,
            subject_type=subject_type,
            provider="llamaindex",
            signer=signer,
            on_log_failure=on_log_failure,
            subject_id_factory=subject_id_factory,
        )
        self._pending: dict[str, dict[str, Any]] = {}

    def on_event_start(self, event_type: Any, payload: dict[str, Any] | None = None, event_id: str = "", parent_id: str = "", **kwargs: Any) -> str:
        event_key = event_id or uuid4().hex
        self._pending[event_key] = {
            "event_type": str(getattr(event_type, "value", event_type)),
            "event_id": event_key,
            "parent_id": parent_id or None,
            "payload": _coerce_json_value(payload or {}),
            "context": _coerce_json_value(kwargs),
        }
        return event_key

    def on_event_end(self, event_type: Any, payload: dict[str, Any] | None = None, event_id: str = "", **kwargs: Any) -> None:
        event_key = event_id or uuid4().hex
        request_summary = self._pending.pop(
            event_key,
            {
                "event_type": str(getattr(event_type, "value", event_type)),
                "event_id": event_key,
                "payload": {},
                "context": {},
            },
        )
        response_summary = {
            "event_type": str(getattr(event_type, "value", event_type)),
            "event_id": event_key,
            "payload": _coerce_json_value(payload or {}),
            "context": _coerce_json_value(kwargs),
        }
        try:
            self._state.append(request_summary=request_summary, response_summary=response_summary, error=None)
        except Exception as exc:
            self._state.handle_log_failure(exc)


class _HaystackComponentProxy:
    def __init__(self, component: Any, state: _AxiomLogState):
        self._component = component
        self._state = state

    def __getattr__(self, name: str) -> Any:
        return getattr(self._component, name)

    def run(self, *args: Any, **kwargs: Any) -> Any:
        component_name = self._component.__class__.__name__
        request_summary = {
            "component": component_name,
            "operation": "run",
            "args": _coerce_json_value(list(args)),
            "kwargs": _coerce_json_value(kwargs),
        }
        try:
            result = self._component.run(*args, **kwargs)
        except Exception as error:
            try:
                self._state.append(request_summary=request_summary, response_summary=None, error=error)
            except Exception as exc:
                self._state.handle_log_failure(exc)
            raise
        response_summary = {
            "component": component_name,
            "operation": "run",
            "result": _coerce_json_value(result),
        }
        try:
            self._state.append(request_summary=request_summary, response_summary=response_summary, error=None)
        except Exception as exc:
            self._state.handle_log_failure(exc)
        return result


def wrap_haystack_component(
    component: Any,
    ledger: LedgerClient,
    *,
    signer: Signer | None = None,
    subject_type: str = "agent_run",
    subject_id_factory: SubjectIdFactory | None = None,
    on_log_failure: LogFailureMode = "raise",
    kind: str = "x-axiom.haystack_component",
) -> Any:
    state = _AxiomLogState(
        ledger=ledger,
        kind=kind,
        subject_type=subject_type,
        provider="haystack",
        signer=signer,
        on_log_failure=on_log_failure,
        subject_id_factory=subject_id_factory,
    )
    return _HaystackComponentProxy(component, state)
