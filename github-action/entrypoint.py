from __future__ import annotations

import json
import os
from pathlib import Path

from axiom_sdk import Client, ES256Signer, Ed25519Signer, RS256Signer, Record


def _input(name: str, *, required: bool = False) -> str:
    env_name = f"INPUT_{name.upper().replace('-', '_')}"
    value = os.environ.get(env_name, "").strip()
    if required and not value:
        raise SystemExit(f"Missing required input: {name}")
    return value


def _load_text_or_file(value: str) -> str:
    candidate = Path(value)
    if candidate.exists():
        return candidate.read_text(encoding="utf-8")
    return value


def _load_signer() -> Ed25519Signer | RS256Signer | ES256Signer | None:
    raw_key = _input("signing-key")
    if not raw_key:
        return None
    algorithm = _input("signing-algorithm") or "Ed25519"
    key_material = _load_text_or_file(raw_key)
    if algorithm == "Ed25519":
        return Ed25519Signer(key_material)
    if algorithm == "RS256":
        return RS256Signer(key_material)
    if algorithm == "ES256":
        return ES256Signer(key_material)
    raise SystemExit(f"Unsupported signing algorithm: {algorithm}")


def main() -> int:
    endpoint = _input("endpoint", required=True)
    token = _input("api-token", required=True)
    kind = _input("kind", required=True)
    subject_id = _input("subject-id", required=True)
    subject_type = _input("subject-type", required=True)
    payload_path = Path(_input("payload-file", required=True))
    if not payload_path.exists():
        raise SystemExit(f"payload-file does not exist: {payload_path}")

    payload = json.loads(payload_path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise SystemExit("payload-file must contain a JSON object")

    signer = _load_signer()
    with Client(endpoint, token=token) as client:
        previous_hash = client.tip(subject_id)
        record = Record.create(
            kind=kind,
            subject_id=subject_id,
            subject_type=subject_type,
            payload=payload,
            previous_hash=previous_hash,
            signer=signer,
        )
        appended = client.append(record)

    github_output = os.environ.get("GITHUB_OUTPUT")
    if github_output:
        with open(github_output, "a", encoding="utf-8") as handle:
            handle.write(f"record-id={appended.record_id}\n")
            handle.write(f"record-hash={appended.hash}\n")
    print(f"Axiom record appended: {appended.record_id} {appended.hash}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
