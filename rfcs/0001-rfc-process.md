# RFC 0001: AEF governance and RFC process

- Status: Accepted
- Authors: @David-Wu1119
- Created: 2026-04-22
- Target version: AEF governance

## Summary

AEF changes that affect interoperability or public developer contracts must land through a repository-visible RFC process with named governance ownership.

## Motivation

Without a formal RFC path, spec, verifier, and SDK changes can drift independently. That breaks external verifiers and weakens standards-track credibility.

## Specification

The authoritative RFC path for AEF changes is:

1. proposal issue via the AEF RFC proposal template
2. markdown RFC under `rfcs/`
3. governance committee review enforced through CODEOWNERS
4. CI validation of required RFC sections
5. implementation PRs linked back to an accepted RFC

The governance committee for this repository is defined by CODEOWNERS on `rfcs/`.

## Backward Compatibility

This process does not change AEF wire behavior directly. It changes how future incompatible or standards-relevant changes are admitted.

## Security Considerations

The RFC requirement reduces silent verifier drift and undocumented format changes. It does not eliminate malicious change risk on its own; branch protection and reviewer discipline still matter.

## Rollout

- add RFC directory and validation script
- add issue template and CODEOWNERS ownership
- require future public AEF changes to cite an accepted RFC

## Alternatives

- Informal issue discussion only: rejected because it is too easy for normative changes to get buried in implementation PRs.
- External standards body first: rejected because the project still needs repo-local governance before outside standardization.
