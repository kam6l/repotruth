# Threat model

## Assets

- Private repository content and exact source excerpts
- Tenant membership and repository authorization
- Git metadata and historical evidence
- Provider credentials, API keys, and usage records
- Research snapshots, claims, evaluation data, and exports

## Trust boundaries

Repository files, Git metadata strings, future web pages, model output, MCP callers, API
requests, queue messages, and plugins are untrusted. PostgreSQL tenant context, signed
application releases, and explicit operator configuration form the trusted base.

## Implemented controls

| Threat | Current control |
| --- | --- |
| Cross-tenant reads/writes | Forced PostgreSQL RLS, transaction-local tenant UUID, non-owner roles |
| Path traversal | Canonical path resolution and configured allowed roots |
| Symlink escape | Symlink files/directories are skipped; traversal does not follow links |
| Malicious repository execution | Scanner reads bytes only; no install/build/generate command runs |
| Binary/decompression abuse | Binary and oversized source files are rejected; archives are not ingested |
| Secret disclosure | High-signal patterns are redacted before content storage/embedding |
| Prompt injection in source | Source is parsed as data; deterministic synthesis does not execute instructions |
| Prompt injection in model handoff | Evidence capsules separate a safety contract from fenced, untrusted excerpts |
| Stale/fake citations | Commit, exact lines, excerpt, and SHA-256 are revalidated before storage |
| Context-budget exhaustion | Capsules select whole verified blocks under a conservative bounded estimate |
| Inflated duplicate support | Substantially overlapping ranges from one file/commit are suppressed |
| Queue confusion | PostgreSQL owns job state; tenant and IDs are explicit queue arguments |
| Unbounded cost | Current provider is local and deterministic; limits are enforced on files/results |

## Open risks

- Authentication is local-workspace only. Multi-user identity and API-key verification
  are not implemented yet.
- Remote clone, archive ingestion, and web fetching are deliberately absent until their
  SSRF, DNS-rebinding, archive, and credential controls land.
- Secret detection is defense in depth, not a guarantee. Repositories should not contain
  live secrets.
- Tenant RLS has a direct integration test but it must run against the Compose database.
- The dashboard is an operational overview, not a complete authorization boundary.
- Plugin isolation, encrypted provider credentials, webhook verification, and MCP auth
  remain future milestones.

## Security invariants

1. Application and worker roles never own tenant tables and never receive `BYPASSRLS`.
2. An empty tenant setting matches no tenant rows.
3. Evidence tied to an old commit is never silently relabeled as current.
4. Unsupported claims lead to abstention, not fabricated citations.
5. Basic ingestion never executes code from the target repository.
6. A context capsule never treats retrieved source as instructions and never invents
   evidence to fill a budget.
