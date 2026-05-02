from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .anchoring import anchor_hash, refresh_anchor_proof
from .cli_runtime import CLI_VERSION, CliRuntimeError, build_update_status, emit_cli_telemetry, load_update_manifest
from .errors import AnchoringError
from .federated_anchor import (
    FederatedAnchorManifest,
    anchor_federated_manifest,
    build_federated_anchor_manifest,
    lookup_federated_anchor_member,
    verify_federated_anchor_member,
)
from .record import Record
from .verify import verify_chain


def _load_json(path: str) -> dict | list:
    raw = sys.stdin.read() if path == "-" else Path(path).read_text(encoding="utf-8")
    return json.loads(raw)


def _load_records(path: str) -> list[dict]:
    payload = _load_json(path)
    if isinstance(payload, dict):
        return [payload]
    if isinstance(payload, list):
        return payload
    raise SystemExit("input must be a JSON object or array")


def _load_latest_record_hash(path: str) -> str:
    records = [Record.model_validate(item) for item in _load_records(path)]
    if not records:
        raise SystemExit("record input must not be empty")
    return records[-1].hash


def _load_manifest(path: str) -> FederatedAnchorManifest:
    payload = _load_json(path)
    if not isinstance(payload, dict):
        raise SystemExit("manifest input must be a JSON object")
    return FederatedAnchorManifest.from_dict(payload)


def _write_json_output(payload: dict, output_path: str | None) -> None:
    rendered = json.dumps(payload, indent=2)
    if output_path:
        Path(output_path).write_text(rendered + "\n", encoding="utf-8")
    else:
        print(rendered)


def _execute_command(args: argparse.Namespace) -> int:
    if args.command == "verify":
        records = _load_records(args.path)
        result = verify_chain([Record.model_validate(item) for item in records])
        print(result.model_dump_json(indent=2))
        return 0 if result.ok else 1
    if args.command == "anchor":
        hash_hex = args.hash_hex or _load_latest_record_hash(args.path)
        result = anchor_hash(
            hash_hex,
            calendars=args.calendar or None,
            timeout=args.timeout,
        )
        output_path = Path(args.output or f"{result.hash_hex}.ots")
        output_path.write_bytes(result.proof_bytes)
        payload = result.to_dict()
        payload["output_path"] = str(output_path)
        print(json.dumps(payload, indent=2))
        return 0
    if args.command == "anchor-refresh":
        input_path = Path(args.proof_path)
        result = refresh_anchor_proof(
            input_path.read_bytes(),
            calendars=args.calendar or None,
            timeout=args.timeout,
        )
        output_path = Path(args.output) if args.output else input_path
        output_path.write_bytes(result.proof_bytes)
        payload = result.to_dict()
        payload["output_path"] = str(output_path)
        print(json.dumps(payload, indent=2))
        return 0
    if args.command == "federated-build":
        raw_members = _load_json(args.input)
        if not isinstance(raw_members, list):
            raise SystemExit("federated manifest input must be a JSON array")
        manifest = build_federated_anchor_manifest(raw_members)
        _write_json_output(manifest.to_dict(), args.output)
        return 0
    if args.command == "federated-anchor":
        manifest = _load_manifest(args.manifest)
        anchored_manifest = anchor_federated_manifest(
            manifest,
            calendars=args.calendar or None,
            timeout=args.timeout,
        )
        _write_json_output(anchored_manifest.to_dict(), args.output)
        return 0
    if args.command == "federated-verify":
        manifest = _load_manifest(args.manifest)
        member = lookup_federated_anchor_member(
            manifest,
            participant_id=args.participant_id,
            record_hash=args.record_hash,
            scope=args.scope,
        )
        result = verify_federated_anchor_member(member, merkle_root=manifest.merkle_root)
        print(json.dumps(result.to_dict(), indent=2))
        return 0 if result.ok else 1
    if args.command == "update-check":
        manifest = load_update_manifest(path=args.manifest_path, url=args.manifest_url, timeout=args.timeout)
        status = build_update_status(manifest, current_version=args.current_version)
        print(json.dumps(status.to_dict(), indent=2))
        return 0
    return 1


def main() -> int:
    parser = argparse.ArgumentParser(prog="axiom")
    parser.add_argument("--version", action="version", version=f"%(prog)s {CLI_VERSION}")
    subparsers = parser.add_subparsers(dest="command", required=True)

    verify_parser = subparsers.add_parser("verify", help="Verify one record or a chain of records")
    verify_parser.add_argument("path", help="Path to a JSON file or - for stdin")

    anchor_parser = subparsers.add_parser("anchor", help="Submit a record hash to OpenTimestamps calendars")
    anchor_source = anchor_parser.add_mutually_exclusive_group(required=True)
    anchor_source.add_argument("--hash", dest="hash_hex", help="64-character lowercase SHA-256 hex string")
    anchor_source.add_argument("--path", help="Path to a JSON record or record chain; the latest record hash is anchored")
    anchor_parser.add_argument("--calendar", action="append", default=[], help="Calendar URL override (repeatable)")
    anchor_parser.add_argument("--timeout", type=float, default=10.0, help="Per-calendar timeout in seconds")
    anchor_parser.add_argument("--output", help="Path to the detached OpenTimestamps proof (.ots)")

    refresh_parser = subparsers.add_parser("anchor-refresh", help="Refresh an existing OpenTimestamps proof")
    refresh_parser.add_argument("proof_path", help="Path to an existing detached proof (.ots)")
    refresh_parser.add_argument("--calendar", action="append", default=[], help="Calendar URL override (repeatable)")
    refresh_parser.add_argument("--timeout", type=float, default=10.0, help="Per-calendar timeout in seconds")
    refresh_parser.add_argument("--output", help="Destination for the refreshed proof; defaults to in-place")

    federated_build_parser = subparsers.add_parser(
        "federated-build",
        help="Build a federated Merkle manifest from participant record hashes",
    )
    federated_build_parser.add_argument(
        "--input",
        required=True,
        help="Path to a JSON array of participant entries or - for stdin",
    )
    federated_build_parser.add_argument(
        "--output",
        help="Path to write the federated manifest JSON; defaults to stdout",
    )

    federated_anchor_parser = subparsers.add_parser(
        "federated-anchor",
        help="Anchor a federated Merkle manifest through OpenTimestamps",
    )
    federated_anchor_parser.add_argument("--manifest", required=True, help="Path to a federated manifest JSON file")
    federated_anchor_parser.add_argument("--calendar", action="append", default=[], help="Calendar URL override (repeatable)")
    federated_anchor_parser.add_argument("--timeout", type=float, default=10.0, help="Per-calendar timeout in seconds")
    federated_anchor_parser.add_argument("--output", help="Path to write the anchored manifest JSON; defaults to stdout")

    federated_verify_parser = subparsers.add_parser(
        "federated-verify",
        help="Verify a participant inclusion proof from a federated manifest",
    )
    federated_verify_parser.add_argument("--manifest", required=True, help="Path to a federated manifest JSON file")
    federated_verify_parser.add_argument("--participant-id", required=True, help="Participant identifier in the manifest")
    federated_verify_parser.add_argument("--record-hash", required=True, help="64-character record hash to verify")
    federated_verify_parser.add_argument("--scope", help="Optional scope filter when participant IDs are reused")

    update_parser = subparsers.add_parser("update-check", help="Check whether a newer packaged CLI release is available")
    update_source = update_parser.add_mutually_exclusive_group(required=True)
    update_source.add_argument("--manifest-path", help="Path to a release manifest JSON file")
    update_source.add_argument("--manifest-url", help="HTTPS URL for a release manifest JSON file")
    update_parser.add_argument("--current-version", default=CLI_VERSION, help="Version to compare against; defaults to this CLI version")
    update_parser.add_argument("--timeout", type=float, default=5.0, help="Manifest fetch timeout in seconds")

    args = parser.parse_args()
    exit_code = 1
    try:
        exit_code = _execute_command(args)
        return exit_code
    except (AnchoringError, CliRuntimeError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    finally:
        emit_cli_telemetry(args.command, exit_code)


if __name__ == "__main__":
    raise SystemExit(main())
