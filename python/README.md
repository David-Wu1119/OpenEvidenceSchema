# axiom-sdk (Python)

Reference Python SDK for the Axiom Evidence Format (AEF) v1.0.

## What it includes

- canonical AEF hashing
- record creation and JSON round-tripping
- chain verification with aggregated error reporting
- optional Ed25519 / RS256 / ES256 signatures
- thin HTTP client for remote ledgers
- CLI verifier
- OpenTimestamps anchoring helpers and CLI
- federated Merkle anchoring for cross-customer proof bundles

## Install

```bash
pip install ./python
```

For release packaging and package-manager manifests:

```bash
python distribution/build_cli_release.py --output-dir dist
python distribution/render_cli_manifests.py \
  --artifact-dir dist \
  --output-dir dist/manifests \
  --repo-owner David-Wu1119 \
  --repo-name OpenEvidenceSchema \
  --tag-name axiom-sdk-v0.1.0
```

That produces a self-contained `axiom.pyz` bundle plus Homebrew and Scoop manifests. Public publication is still a separate step.

For public-chain proof tooling:

```bash
pip install ./python[anchoring]
```

## Quickstart

```python
from axiom_sdk import Record, verify_chain

record = Record.create(
    kind="model.deployed",
    subject_id="model-123",
    subject_type="model",
    payload={"environment": "prod", "traffic_pct": 100},
    previous_hash=None,
)

result = verify_chain([record])
assert result.ok is True
```

## CLI

```bash
axiom verify ./records.json
axiom anchor --path ./records.json --output ./records.ots
axiom federated-build --input ./members.json --output ./federated-manifest.json
axiom federated-verify \
  --manifest ./federated-manifest.json \
  --participant-id tenant-alpha \
  --record-hash aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
```

## Federated anchoring

Customers can cross-anchor blinded commitments under one shared Merkle root, then prove inclusion for their own record hash without revealing other tenants' contents:

```python
from axiom_sdk import (
    anchor_federated_manifest,
    build_federated_anchor_manifest,
    lookup_federated_anchor_member,
    verify_federated_anchor_member,
)

manifest = build_federated_anchor_manifest(
    [
        {"participant_id": "tenant-alpha", "record_hash": "a" * 64, "scope": "prod"},
        {"participant_id": "tenant-bravo", "record_hash": "b" * 64, "scope": "prod"},
    ]
)
anchored_manifest = anchor_federated_manifest(manifest)
member = lookup_federated_anchor_member(
    anchored_manifest,
    participant_id="tenant-alpha",
    record_hash="a" * 64,
    scope="prod",
)
result = verify_federated_anchor_member(member, merkle_root=anchored_manifest.merkle_root)
assert result.ok is True
```


## Provider middleware

OpenAI and Anthropic clients can be wrapped without pinning to a specific SDK version:

```python
from axiom_sdk import Client, wrap_openai_client

ledger = Client("https://ledger.example.com", token="secret")
openai_client = wrap_openai_client(openai_client, ledger)
response = openai_client.responses.create(model="gpt-5.4", input="hello")
```

The wrapper appends AEF records for successful and failed calls. Logging failures are fail-closed by default and can be downgraded to warnings with `on_log_failure="warn"`.


## Framework integrations

Optional adapters are included for the three highest-value orchestration ecosystems:

```python
from axiom_sdk import Client, LangChainAxiomCallbackHandler, LlamaIndexAxiomCallbackHandler, wrap_haystack_component

ledger = Client("https://ledger.example.com", token="secret")
langchain_callbacks = [LangChainAxiomCallbackHandler(ledger)]
llamaindex_handler = LlamaIndexAxiomCallbackHandler(ledger)
haystack_generator = wrap_haystack_component(generator, ledger)
```

These adapters do not hard-require the framework packages at import time. Install extras only when you need them:

```bash
pip install ./python[frameworks]
```
