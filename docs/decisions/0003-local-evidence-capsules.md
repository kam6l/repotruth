# ADR 0003: Compile model context locally as verified evidence capsules

Status: accepted

## Context

Repository assistants often couple retrieval to one model provider, send excessive source
context, or let generated prose invent citation labels. Smaller local models and costly
hosted models both perform poorly when the retriever supplies stale, duplicated, or
truncated code. ProofLayer already has model-free hybrid retrieval and exact citation
validation.

## Decision

ProofLayer will compile a model-neutral evidence capsule before any optional model call.
The compiler:

- revalidates source against an immutable commit;
- suppresses substantially overlapping ranges from the same file;
- selects only whole blocks under a conservative approximate token budget;
- assigns deterministic capsule and evidence IDs;
- emits structured JSON plus human-readable Markdown; and
- separates a safety/abstention contract from fenced, untrusted source excerpts.

The current implementation does not call, route, or price a model. Users intentionally
choose whether the resulting capsule stays local or is sent to a hosted provider.

## Consequences

- Retrieval quality and evidence selection can be tested independently of generation.
- A capsule is reusable across local, hosted, and future models.
- Hosted-model cost and source disclosure become explicit at the handoff.
- Exact token counts remain unavailable without coupling to a tokenizer, so the budget is
  a documented conservative estimate.
- Durable capsule storage, imports, response-claim validation, and freshness invalidation
  remain future work.
