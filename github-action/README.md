# Axiom GitHub Action

Append an AEF-conformant record to a remote Axiom ledger from CI.

## Usage

```yaml
- name: Append Axiom attestation
  uses: ./github-action
  with:
    endpoint: ${{ secrets.AXIOM_ENDPOINT }}
    api-token: ${{ secrets.AXIOM_TOKEN }}
    kind: model.deployed
    subject-id: model-123
    subject-type: model
    payload-file: ./build/axiom-payload.json
    signing-key: ${{ secrets.AXIOM_SIGNING_KEY }}
    signing-algorithm: Ed25519
```

## Security

- store `api-token` and `signing-key` in GitHub Secrets
- never inline private keys in workflow YAML
- the action signs the hash field, not arbitrary workflow output
