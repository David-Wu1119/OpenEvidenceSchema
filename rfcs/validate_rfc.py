from __future__ import annotations

import re
import sys
from pathlib import Path

RFC_DIR = Path(__file__).resolve().parent
RFC_GLOB = "[0-9][0-9][0-9][0-9]-*.md"
REQUIRED_LINES = (
    re.compile(r"^- Status: .+$", re.MULTILINE),
    re.compile(r"^- Authors: .+$", re.MULTILINE),
    re.compile(r"^- Created: \d{4}-\d{2}-\d{2}$", re.MULTILINE),
    re.compile(r"^- Target version: .+$", re.MULTILINE),
)
REQUIRED_HEADINGS = (
    "## Summary",
    "## Motivation",
    "## Specification",
    "## Backward Compatibility",
    "## Security Considerations",
    "## Rollout",
    "## Alternatives",
)
TITLE_RE = re.compile(r"^# RFC \d{4}: .+$", re.MULTILINE)


def validate_rfc(path: Path) -> list[str]:
    errors: list[str] = []
    text = path.read_text(encoding="utf-8")
    if not TITLE_RE.search(text):
        errors.append("missing RFC title line")
    for pattern in REQUIRED_LINES:
        if not pattern.search(text):
            errors.append(f"missing metadata line matching: {pattern.pattern}")
    for heading in REQUIRED_HEADINGS:
        if heading not in text:
            errors.append(f"missing heading: {heading}")
    return errors


def main() -> int:
    paths = sorted(RFC_DIR.glob(RFC_GLOB))
    if not paths:
        print("no RFC files found", file=sys.stderr)
        return 1
    failures = 0
    for path in paths:
        errors = validate_rfc(path)
        if errors:
            failures += 1
            print(f"{path}:", file=sys.stderr)
            for error in errors:
                print(f"  - {error}", file=sys.stderr)
    if failures:
        return 1
    print(f"validated {len(paths)} RFC files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
