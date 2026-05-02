from __future__ import annotations

import argparse
import html
from pathlib import Path


def _badge_color(status: str) -> str:
    normalized = status.strip().lower()
    if normalized in {"passing", "pass", "ok", "conformant"}:
        return "#1f8b4c"
    if normalized in {"partial", "warning"}:
        return "#b7791f"
    return "#c53030"


def render_badge(*, label: str, message: str, status: str) -> str:
    safe_label = html.escape(label)
    safe_message = html.escape(message)
    label_width = max(90, 7 * len(label) + 24)
    message_width = max(96, 7 * len(message) + 24)
    total_width = label_width + message_width
    color = _badge_color(status)
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{total_width}" height="20" role="img" aria-label="{safe_label}: {safe_message}">
  <linearGradient id="smooth" x2="0" y2="100%">
    <stop offset="0" stop-color="#fff" stop-opacity=".7"/>
    <stop offset=".1" stop-color="#aaa" stop-opacity=".1"/>
    <stop offset=".9" stop-opacity=".3"/>
    <stop offset="1" stop-opacity=".5"/>
  </linearGradient>
  <mask id="round"><rect width="{total_width}" height="20" rx="3" fill="#fff"/></mask>
  <g mask="url(#round)">
    <rect width="{label_width}" height="20" fill="#555"/>
    <rect x="{label_width}" width="{message_width}" height="20" fill="{color}"/>
    <rect width="{total_width}" height="20" fill="url(#smooth)"/>
  </g>
  <g fill="#fff" text-anchor="middle" font-family="Verdana,Geneva,DejaVu Sans,sans-serif" text-rendering="geometricPrecision" font-size="11">
    <text x="{label_width / 2}" y="15" fill="#010101" fill-opacity=".3">{safe_label}</text>
    <text x="{label_width / 2}" y="14">{safe_label}</text>
    <text x="{label_width + message_width / 2}" y="15" fill="#010101" fill-opacity=".3">{safe_message}</text>
    <text x="{label_width + message_width / 2}" y="14">{safe_message}</text>
  </g>
</svg>
'''


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate an AEF conformance badge SVG.")
    parser.add_argument("--label", default="AEF conformance")
    parser.add_argument("--message", required=True)
    parser.add_argument("--status", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(render_badge(label=args.label, message=args.message, status=args.status), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
