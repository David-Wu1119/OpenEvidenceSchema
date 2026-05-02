# Axiom MCP Server

Expose Axiom logging and verification as MCP tools.

## Tools

- `axiom_log(kind, subject_id, subject_type, payload)`
- `axiom_verify(subject_id=None, ledger_id=None)`

## Claude Desktop / Cursor config

```json
{
  "mcpServers": {
    "axiom": {
      "command": "axiom-mcp",
      "env": {
        "AXIOM_ENDPOINT": "https://ledger.example.com",
        "AXIOM_TOKEN": "replace-me"
      }
    }
  }
}
```

Optional signing:

```json
{
  "AXIOM_SIGNING_KEY": "<paste PEM private key here>",
  "AXIOM_SIGNING_ALGORITHM": "Ed25519"
}
```
