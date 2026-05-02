from __future__ import annotations

import json
import os
import platform
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen

CLI_VERSION = "0.1.0"
TELEMETRY_ENV = "AXIOM_CLI_TELEMETRY"
TELEMETRY_PATH_ENV = "AXIOM_CLI_TELEMETRY_FILE"
DEFAULT_UPDATE_TIMEOUT_SECONDS = 5.0


class CliRuntimeError(RuntimeError):
    pass


@dataclass(frozen=True)
class UpdateStatus:
    current_version: str
    latest_version: str | None
    update_available: bool
    download_url: str | None
    sha256: str | None
    published_at: str | None
    install_hint: str | None

    def to_dict(self) -> dict[str, object]:
        return {
            "current_version": self.current_version,
            "latest_version": self.latest_version,
            "update_available": self.update_available,
            "download_url": self.download_url,
            "sha256": self.sha256,
            "published_at": self.published_at,
            "install_hint": self.install_hint,
        }


def _parse_version(value: str) -> tuple[int, ...]:
    core = value.strip().split("-", 1)[0]
    if not core:
        raise CliRuntimeError("version must not be empty")
    parts: list[int] = []
    for part in core.split("."):
        if not part.isdigit():
            raise CliRuntimeError(f"unsupported semantic version segment: {part!r}")
        parts.append(int(part))
    return tuple(parts)


def _is_newer_version(candidate: str, current: str) -> bool:
    left = list(_parse_version(candidate))
    right = list(_parse_version(current))
    size = max(len(left), len(right))
    left.extend([0] * (size - len(left)))
    right.extend([0] * (size - len(right)))
    return tuple(left) > tuple(right)


def load_update_manifest(path: str | None = None, url: str | None = None, timeout: float = DEFAULT_UPDATE_TIMEOUT_SECONDS) -> dict[str, object]:
    if bool(path) == bool(url):
        raise CliRuntimeError("provide exactly one update manifest source: --manifest-path or --manifest-url")

    if path:
        try:
            raw = Path(path).read_text(encoding="utf-8")
        except OSError as exc:
            raise CliRuntimeError(f"unable to read update manifest: {exc}") from exc
    else:
        assert url is not None
        if not url.startswith("https://"):
            raise CliRuntimeError("update manifest URL must use https")
        request = Request(url, headers={"User-Agent": f"axiom-cli/{CLI_VERSION}"})
        try:
            with urlopen(request, timeout=timeout) as response:  # noqa: S310 - HTTPS-only URL is validated above.
                raw = response.read(1024 * 1024).decode("utf-8")
        except (OSError, URLError) as exc:
            raise CliRuntimeError(f"unable to fetch update manifest: {exc}") from exc

    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise CliRuntimeError(f"update manifest is not valid JSON: {exc.msg}") from exc

    if not isinstance(payload, dict):
        raise CliRuntimeError("update manifest must be a JSON object")
    return payload


def build_update_status(manifest: dict[str, object], current_version: str = CLI_VERSION) -> UpdateStatus:
    latest_version = manifest.get("version")
    if not isinstance(latest_version, str) or not latest_version.strip():
        raise CliRuntimeError("update manifest requires a non-empty string version")

    download_url = manifest.get("download_url")
    if download_url is not None and not isinstance(download_url, str):
        raise CliRuntimeError("update manifest download_url must be a string when provided")
    if isinstance(download_url, str) and download_url and not download_url.startswith("https://"):
        raise CliRuntimeError("update manifest download_url must use https")

    sha256 = manifest.get("sha256")
    if sha256 is not None and (not isinstance(sha256, str) or len(sha256) != 64):
        raise CliRuntimeError("update manifest sha256 must be a 64-character string when provided")

    published_at = manifest.get("published_at")
    if published_at is not None and not isinstance(published_at, str):
        raise CliRuntimeError("update manifest published_at must be a string when provided")

    update_available = _is_newer_version(latest_version, current_version)
    return UpdateStatus(
        current_version=current_version,
        latest_version=latest_version,
        update_available=update_available,
        download_url=download_url if isinstance(download_url, str) and download_url else None,
        sha256=sha256 if isinstance(sha256, str) else None,
        published_at=published_at if isinstance(published_at, str) else None,
        install_hint=(
            "Install through the package manager manifest used for this CLI, or download and verify the release artifact SHA-256."
            if update_available
            else None
        ),
    )


def telemetry_enabled(value: str | None = None) -> bool:
    candidate = os.environ.get(TELEMETRY_ENV) if value is None else value
    return str(candidate).strip().lower() in {"1", "true", "yes", "on"}


def emit_cli_telemetry(command: str, exit_code: int, *, enabled: bool | None = None, path: str | None = None) -> bool:
    if enabled is None and not telemetry_enabled():
        return False
    if enabled is False:
        return False

    telemetry_path = Path(path or os.environ.get(TELEMETRY_PATH_ENV, "~/.axiom/telemetry.jsonl")).expanduser()
    event = {
        "event": "axiom.cli.command",
        "command": command,
        "exit_code": exit_code,
        "version": CLI_VERSION,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "platform": platform.system().lower(),
        "python_version": f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
    }

    try:
        telemetry_path.parent.mkdir(parents=True, exist_ok=True)
        with telemetry_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(event, sort_keys=True, separators=(",", ":")) + "\n")
    except OSError:
        return False
    return True
