# Hash-chained AI Evidence Paper Package

This directory packages the current manuscript lane for roadmap item `#851`.

It is deliberately a **submission package**, not a fake publication claim.
Built here:

- manuscript source in Markdown
- structured paper metadata
- bibliography file
- reproducible bundle builder
- regression test that validates the exported archive contents

Not built here:

- journal or conference acceptance
- DOI registration
- external publisher submission
- public paper-host deployment

## Files

| Path | Purpose |
|---|---|
| `manuscript.md` | Primary manuscript source |
| `metadata.json` | Machine-readable title, abstract, keywords, and artifact pointers |
| `references.bib` | Bibliography for the manuscript package |
| `CITATION.cff` | Citation metadata for the manuscript package |
| `build_paper_package.py` | Builds a portable submission archive |
| `tests/test_build_paper_package.py` | Verifies archive structure and manifest integrity |

## Build

```bash
cd paper
python3 build_paper_package.py --output-dir ./dist
```

Expected output:

- `dist/hash-chained-ai-evidence-paper.zip`
- `dist/submission_manifest.json`
- `dist/abstract.txt`

The generated manifest is deterministic for a given source tree and records SHA-256 hashes for every packaged artifact.


## CI

The GitHub Actions workflow `.github/workflows/axiom-paper-package.yml` rebuilds the submission package and uploads the ZIP plus manifest as a workflow artifact whenever the paper sources or referenced AEF artifacts change.
