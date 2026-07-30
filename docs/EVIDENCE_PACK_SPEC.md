# Evidence Pack specification 1.0-draft

Status: draft. The context-capsule API implements the repository-evidence subset.
Importers must preserve unknown fields when possible and reject unsupported major schema
versions.

```json
{
  "schema_version": "1.0-draft",
  "question": "Where is token rotation implemented?",
  "claims": [],
  "evidence": [],
  "contradictions": [],
  "repository_versions": [],
  "external_sources": [],
  "evaluation": {},
  "generated_at": "2026-07-30T00:00:00Z"
}
```

## Identity and hashing

Evidence IDs are deterministic SHA-256 values over the canonical source identity and
content hash. Repository evidence must include repository ID, immutable commit SHA, path,
one-based inclusive start/end lines, content SHA-256, and the exact stored excerpt.
External evidence must include canonical URL, retrieval time, publisher/domain, snapshot
reference, and content SHA-256.

Claims use the statuses `supported`, `partially_supported`, `contradicted`, `unverified`,
`outdated`, `not_applicable`, or `requires_human_review`. Model prose is never itself
source evidence.

Canonical JSON uses UTF-8, lexicographically sorted object keys, no insignificant
whitespace, and RFC 3339 UTC timestamps. Importers must validate hashes before accepting
an evidence relationship.

## Context-capsule profile

`POST /api/v1/context-packs` produces the `1.0-draft` repository-only profile. It adds:

- a deterministic `capsule_id`;
- an objective and conservative approximate token budget;
- selection statistics for invalid, duplicate, and budget-omitted evidence;
- deterministic evidence IDs and short labels;
- a model-instruction safety contract; and
- ready-to-use Markdown.

The capsule identity excludes `generated_at` and includes the objective, repository,
schema version, token budget, and ordered selected evidence IDs. See
[CONTEXT_CAPSULES.md](CONTEXT_CAPSULES.md).
