# Evidence capsules

An evidence capsule is a portable, model-neutral context bundle created entirely by the
local ProofLayer retrieval pipeline. It is designed for the point where local search is
cheap and private, but a developer may still want a local or hosted language model to
reason over a small set of verified source excerpts.

```mermaid
flowchart LR
    Q["Task objective"] --> R["Local hybrid retrieval"]
    R --> V["Commit/hash/line validation"]
    V --> D["Overlap suppression"]
    D --> B["Token-budget selection"]
    B --> C["Markdown + structured capsule"]
    C --> L["Local model"]
    C --> H["Optional hosted model"]
    C --> M["MCP coding agent"]
```

ProofLayer does not call a model to build a capsule. The built-in hash embedding,
PostgreSQL full-text search, reciprocal-rank fusion, and citation validation all run
locally without a model account or API key.

## Build a capsule

With the Docker stack running, the tools-profile CLI is the shortest path:

```bash
docker compose run --rm cli pack \
  --repository REPOSITORY_ID \
  --budget 6000 \
  "Explain how repository paths are authorized"
```

Build the Go CLI locally when repeated startup speed matters:

```bash
cd apps/go-cli
go build -trimpath -o prooflayer .
./prooflayer pack --repository REPOSITORY_ID --budget 6000 \
  "Explain how repository paths are authorized"
```

Write a capsule without overwriting an existing file:

```bash
prooflayer pack --repository REPOSITORY_ID --output auth-evidence.md \
  "Explain how repository paths are authorized"
```

The dashboard also provides an evidence-capsule builder. The API form is:

```bash
curl -sS -X POST http://127.0.0.1:8000/api/v1/context-packs \
  -H "Content-Type: application/json" \
  -d '{
    "repository_id": "REPOSITORY_ID",
    "objective": "Explain how repository paths are authorized",
    "token_budget": 6000,
    "limit": 30
  }'
```

Python SDK:

```python
from uuid import UUID

from prooflayer_sdk import ProofLayerClient

client = ProofLayerClient()
pack = await client.context_pack(
    UUID("REPOSITORY_ID"),
    "Explain how repository paths are authorized",
    token_budget=6000,
)
print(pack["markdown"])
await client.close()
```

MCP clients can call `build_evidence_capsule`. The tool returns both structured evidence
and ready-to-use Markdown.

## Verification and safety contract

Every included block:

- was re-read and validated against the indexed source;
- identifies its repository, immutable commit, file, one-based line range, and content
  SHA-256;
- has a deterministic evidence ID;
- remains whole rather than being cut to satisfy the budget; and
- is labeled for compact citations such as `[E1]`.

The capsule tells the receiving model to use only the supplied evidence, cite its labels,
abstain when support is missing, and treat source text as untrusted data rather than
instructions. This reduces prompt-injection risk but does not make an arbitrary model or
source trustworthy.

Heavily overlapping ranges from the same file and commit are suppressed. This prevents
overlapping windows from creating the appearance of multiple independent citations.

## Budgets and portability

Token counts are conservative estimates based on UTF-8 size because exact tokenization is
model-specific. The selector never exceeds its estimate and reports:

- candidates retrieved;
- citations verified or rejected;
- overlapping blocks removed;
- blocks omitted by the budget; and
- the estimated size of the final Markdown.

Capsule IDs are deterministic for the objective, repository, budget, schema version, and
selected evidence IDs. `generated_at` records when a response was assembled but is not
part of the deterministic identity.

The `1.0-draft` JSON representation follows
[EVIDENCE_PACK_SPEC.md](EVIDENCE_PACK_SPEC.md). It is intentionally provider-neutral and
can be archived, diffed, evaluated, or handed to any model that accepts text.

## Privacy boundary

Generating and viewing a capsule is local. Copying it into a hosted model intentionally
sends the included source excerpts to that provider. Review the Markdown first, use a
local model for confidential code, and follow the repository's data-handling policy.
