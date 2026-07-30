# Provider configuration

The first slice ships one zero-account provider:

| Capability | Provider | Configuration |
| --- | --- | --- |
| Embeddings | `local-hash-v1` | Fixed 384 dimensions, deterministic, no network |
| Answer synthesis | `deterministic-evidence-synthesis-v1` | Validated evidence only |
| Context compilation | `evidence-capsule-1.0-draft` | Verified, overlap-aware, token-budgeted |

These are reproducible baselines. They are intentionally modest and make lexical search,
symbol navigation, evaluation, citation inspection, and portable model context available
without an LLM.

The `EmbeddingProvider` protocol accepts batches and returns vectors. LLM, reranker,
search, object-storage, and external credential adapters are deferred. External provider
credentials must not be added as plain environment data to the database; the planned
credential store requires tenant scope, encryption at rest, rotation, audit events, and
write-only API responses.
