# Regulator Submission Packages

This directory holds submission-prep bundles for standards and regulator working groups.

Built here:

- NAIC working-group packet source
- Basel/OCC working-group packet source
- deterministic bundle builder
- machine-readable manifests
- regression test for both bundles
- GitHub Actions artifact build

Not built here:

- actual external submission
- regulator correspondence tracking
- acceptance or review outcomes

## Build

```bash
cd submissions
python3 build_submission_packages.py --clean --output-dir ./dist
```

Outputs:

- `dist/naic-working-group-packet.zip`
- `dist/basel-occ-working-group-packet.zip`
- `dist/naic_submission_manifest.json`
- `dist/basel_occ_submission_manifest.json`
