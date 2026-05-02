# AEF conformance suite

This directory holds the public-facing conformance harness for AEF v1.0.

## What is covered

- canonical hash fixture vectors
- verifier tamper detection
- record round-trip stability
- reserved-kind registry coverage
- UUIDv4 enforcement
- custom-kind prefix enforcement

## Badge flow

`generate_badge.py` produces the public SVG badge consumed by the docs site.

Example:

```bash
python conformance/generate_badge.py \
  --message "passing" \
  --status "passing" \
  --output docs/assets/aef-conformance.svg
```
