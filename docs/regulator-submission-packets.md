# Regulator Submission Packets

The repository now includes deterministic submission-prep bundles for the open regulator-adoption lanes:

- `#849` NAIC working group
- `#850` Basel/OCC working groups

These are **submission-prep artifacts**, not false claims of actual filing or adoption.

## Included source

- `submissions/naic_working_group_packet.md`
- `submissions/basel_occ_working_group_packet.md`
- `submissions/naic_metadata.json`
- `submissions/basel_occ_metadata.json`
- `submissions/build_submission_packages.py`

## Build

```bash
cd submissions
python3 build_submission_packages.py --clean --output-dir ./dist
```

Expected outputs:

- `dist/naic-working-group-packet.zip`
- `dist/basel-occ-working-group-packet.zip`
- `dist/naic_submission_manifest.json`
- `dist/basel_occ_submission_manifest.json`

Each ZIP includes the current AEF spec, schema, NIST crosswalk, ISO 42001 template, and paper manuscript so the external packet stays tied to the same evidence format artifacts shipped in-repo.
