# Axiom CLI distribution

This directory holds the release-packaging lane for the standalone `axiom` CLI.

## What it builds

- `axiom-cli-<version>/lib/` — vendored SDK dependencies for the CLI
- `axiom-cli-<version>/axiom` — Unix wrapper
- `axiom-cli-<version>/axiom.cmd` — Windows wrapper
- `axiom-cli-<version>.zip` — release artifact for GitHub Releases and Scoop
- `axiom-cli_<version>_all.deb` — Debian package for manual install or apt-repo publication
- `checksums.txt` — SHA-256 for the release artifacts
- generated Homebrew, Scoop, and unsigned apt repository metadata

## Why a vendored bundle

The CLI already targets Python 3.10+, but compiled dependencies like `pydantic_core` cannot be imported reliably from inside a plain zipapp. The vendored bundle keeps the runtime contract honest:

- no unpublished Homebrew dependency resources
- no fragile ad hoc `pip install` inside package managers
- one portable artifact for Homebrew and Scoop
- compatibility with binary wheels vendored into `lib/`

## Build locally

```bash
python distribution/build_cli_release.py --output-dir dist
python distribution/render_cli_manifests.py \
  --artifact-dir dist \
  --output-dir dist/manifests \
  --repo-owner David-Wu1119 \
  --repo-name OpenEvidenceSchema \
  --tag-name axiom-sdk-v0.1.0
```

The second step produces:

- `manifests/Formula/axiom.rb`
- `manifests/bucket/axiom.json`
- `manifests/apt/pool/main/a/axiom-cli/axiom-cli_<version>_all.deb`
- `manifests/apt/dists/stable/main/binary-all/Packages`
- `manifests/apt/dists/stable/main/binary-all/Packages.gz`
- `manifests/apt/dists/stable/Release`

## Update checks and telemetry

The CLI exposes a safe update-check path:

```bash
axiom update-check --manifest-url https://example.com/axiom-cli-update.json
```

The manifest must be HTTPS JSON with at least a `version` field, and optional `download_url`, `sha256`, and
`published_at` fields. The command reports whether a newer packaged release is available; it does not modify the local
installation or download code automatically.

CLI telemetry is opt-in only:

```bash
AXIOM_CLI_TELEMETRY=true axiom verify ./records.json
```

When enabled, the CLI appends anonymous command metadata to `~/.axiom/telemetry.jsonl` or the path in
`AXIOM_CLI_TELEMETRY_FILE`. It records command name, exit code, CLI version, timestamp, platform, and Python version; it
does not record record payloads, paths, usernames, hostnames, or tokens.

## Current boundary

This lane now produces release artifacts, package-manager manifests, and unsigned apt repository metadata, but it does not itself publish a GitHub release, a dedicated Homebrew tap repository, a Scoop bucket, or a signed/public apt repository. Until those external publication and signing steps happen, `#856` should be treated as partial rather than complete.

## Publication evidence gate

Before `#856` can be marked built, validate captured publication evidence:

```bash
python scripts/validate_axiom_external_publication_evidence.py \
  --evidence /path/to/axiom-cli-publication-evidence.json \
  --require-section cli_distribution \
  --json
```

The evidence packet must include the public GitHub release, published Homebrew
tap, published Scoop bucket, and signed/public apt repository metadata. The
shared contract is documented in `docs/axiom_external_publication_evidence.md`.
