from __future__ import annotations

import os
import time
from typing import Any

import httpx

from .errors import ClientError, ResponseShapeError
from .record import Record
from .verify import VerifyResult


class Client:
    def __init__(
        self,
        endpoint: str,
        *,
        token: str | None = None,
        timeout: float = 20.0,
        max_retries: int = 3,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.endpoint = endpoint.rstrip("/")
        self.max_retries = max_retries
        headers = {"Accept": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        self._client = httpx.Client(
            base_url=self.endpoint,
            headers=headers,
            timeout=timeout,
            transport=transport,
        )

    @classmethod
    def from_env(cls) -> "Client":
        endpoint = os.environ.get("AXIOM_ENDPOINT")
        token = os.environ.get("AXIOM_TOKEN")
        if not endpoint:
            raise ClientError("AXIOM_ENDPOINT is required")
        return cls(endpoint, token=token)

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> "Client":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    def _request(self, method: str, path: str, **kwargs: Any) -> Any:
        last_error: Exception | None = None
        for attempt in range(self.max_retries):
            try:
                response = self._client.request(method, path, **kwargs)
            except httpx.RequestError as exc:
                last_error = exc
                if attempt + 1 >= self.max_retries:
                    break
                time.sleep(0.25 * (2 ** attempt))
                continue
            if response.status_code >= 500 and attempt + 1 < self.max_retries:
                time.sleep(0.25 * (2 ** attempt))
                continue
            if response.status_code >= 400:
                raise ClientError(f"{method} {path} failed: {response.status_code} {response.text}")
            if not response.content:
                return None
            return response.json()
        raise ClientError(f"{method} {path} failed after retries: {last_error}")

    @staticmethod
    def _coerce_record_payload(payload: Any) -> Record:
        if isinstance(payload, dict) and "record" in payload and isinstance(payload["record"], dict):
            payload = payload["record"]
        if not isinstance(payload, dict):
            raise ResponseShapeError("record response must be a JSON object")
        return Record.model_validate(payload)

    def append(self, record: Record) -> Record:
        payload = self._request("POST", "/records", json=record.model_dump(mode="json"))
        return self._coerce_record_payload(payload)

    def get(self, record_id: str) -> Record:
        payload = self._request("GET", f"/records/{record_id}")
        return self._coerce_record_payload(payload)

    def list(
        self,
        *,
        subject_id: str | None = None,
        ledger_id: str | None = None,
        limit: int | None = None,
    ) -> list[Record]:
        params = {
            key: value
            for key, value in {
                "subject_id": subject_id,
                "ledger_id": ledger_id,
                "limit": limit,
            }.items()
            if value is not None
        }
        payload = self._request("GET", "/records", params=params)
        if isinstance(payload, dict):
            if isinstance(payload.get("records"), list):
                payload = payload["records"]
            elif isinstance(payload.get("items"), list):
                payload = payload["items"]
        if not isinstance(payload, list):
            raise ResponseShapeError("list response must be a JSON array")
        return [self._coerce_record_payload(item) for item in payload]

    def tip(self, subject_id: str, *, ledger_id: str | None = None) -> str | None:
        records = self.list(subject_id=subject_id, ledger_id=ledger_id, limit=1)
        if not records:
            return None
        return records[0].hash

    def verify_remote(
        self,
        *,
        subject_id: str | None = None,
        ledger_id: str | None = None,
    ) -> VerifyResult:
        if subject_id:
            payload = self._request("GET", f"/verify/{subject_id}")
        else:
            payload = self._request("GET", "/verify", params={"ledger_id": ledger_id} if ledger_id else None)
        if isinstance(payload, dict) and "result" in payload and isinstance(payload["result"], dict):
            payload = payload["result"]
        if isinstance(payload, dict) and "valid" in payload and "issues" in payload:
            return VerifyResult(
                ok=bool(payload["valid"]),
                errors=[{"record_index": -1, "record_id": None, "reason": issue} for issue in payload["issues"]],
            )
        return VerifyResult.model_validate(payload)
