# Axiom playground

The no-signup playground lives at [`./playground/`](./playground/).

Use it to:

- create AEF records locally in the browser
- inspect canonical hashes and `previous_hash` links
- verify the current chain without CloudTune or a hosted Axiom tenant
- export the resulting JSON ledger for verification with `axiom verify`

Important boundary:

- this page is intentionally local-first and anonymous
- it does not publish hashes or anchor them to a public chain
- the browser-local 1,000-record monthly limit is only a friction guard for anonymous use, not the hosted free-tier product
