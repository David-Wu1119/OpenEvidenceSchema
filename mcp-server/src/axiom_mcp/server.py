from __future__ import annotations

import os
from typing import Any

from axiom_sdk import Client, ES256Signer, Ed25519Signer, RS256Signer, Record, verify_chain


def _build_client() -> Client:
    return Client.from_env()


def _build_signer_from_env() -> Ed25519Signer | RS256Signer | ES256Signer | None:
    key_material = os.environ.get("AXIOM_SIGNING_KEY", "").strip()
    if not key_material:
        return None
    algorithm = os.environ.get("AXIOM_SIGNING_ALGORITHM", "Ed25519").strip() or "Ed25519"
    if algorithm == "Ed25519":
        return Ed25519Signer(key_material)
    if algorithm == "RS256":
        return RS256Signer(key_material)
    if algorithm == "ES256":
        return ES256Signer(key_material)
    raise ValueError(f"unsupported signing algorithm: {algorithm}")


def axiom_log_tool(kind: str, subject_id: str, subject_type: str, payload: dict[str, Any]) -> dict[str, str]:
    if not isinstance(payload, dict):
        raise ValueError("payload must be an object")
    with _build_client() as client:
        record = Record.create(
            kind=kind,
            subject_id=subject_id,
            subject_type=subject_type,
            payload=payload,
            previous_hash=client.tip(subject_id),
            signer=_build_signer_from_env(),
        )
        appended = client.append(record)
    return {"record_id": appended.record_id, "hash": appended.hash}


def axiom_verify_tool(subject_id: str | None = None, ledger_id: str | None = None) -> dict[str, Any]:
    with _build_client() as client:
        records = client.list(subject_id=subject_id, ledger_id=ledger_id)
    result = verify_chain(records)
    return result.model_dump(mode="json")


def build_server():
    from mcp.server.fastmcp import FastMCP

    server = FastMCP("axiom")

    @server.tool()
    def axiom_log(kind: str, subject_id: str, subject_type: str, payload: dict[str, Any]) -> dict[str, str]:
        return axiom_log_tool(kind=kind, subject_id=subject_id, subject_type=subject_type, payload=payload)

    @server.tool()
    def axiom_verify(subject_id: str | None = None, ledger_id: str | None = None) -> dict[str, Any]:
        return axiom_verify_tool(subject_id=subject_id, ledger_id=ledger_id)

    return server


def main() -> None:
    build_server().run()
