# Open Evidence Schema v0

This repository contains the canonical JSON Schema for CloudTune/Axiom evidence export bundles.

## Files

- `schemas/open-evidence-schema-v0.json`: JSON Schema generated from the production CloudTune evidence export contract
- `examples/README.md`: how to generate a real example bundle from CloudTune

## Current scope

The v0 schema models the `project_model_evidence_export` envelope returned by `GET /v1/evidence/export`.
It covers:

- framework metadata
- signed manifest
- embedded PDF artifact metadata
- source evidence snapshot
- AI inventory records
- vendor AI intake records
- waiver and incident records
- governance board-packet and review-schedule payloads

## Validation

Use any Draft 2020-12 compatible JSON Schema validator against `schemas/open-evidence-schema-v0.json`.

## Regeneration

The schema is generated from the CloudTune backend Pydantic model `EvidenceExportResponse`.
If the export contract changes, regenerate this file from the backend and publish a versioned update.

## Release status

This repo is local-only right now. Publishing to GitHub still requires a remote and push credentials.
