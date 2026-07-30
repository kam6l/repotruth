# Implementation ledger

## Current target

Milestone 0, the first end-to-end local repository slice, and a model-neutral context
capsule vertical slice.

## Design decisions

- PostgreSQL owns durable evidence; pgvector is co-located with lexical search.
- ARQ was selected for the first worker because it is async-native and small. Jobs also
  have durable PostgreSQL status records; Redis is coordination, not the source of truth.
- Python's standard AST is the language-native parser. Go, TypeScript, and JavaScript use
  Tree-sitter. Markdown uses markdown-it token source maps.
- Clean Git state is required. A version becomes query-active only after the complete
  index succeeds; failed partial evidence stays unreachable from current-version search.
- Unchanged files are copied forward without parsing or embedding. Changed files are
  reparsed, while unchanged symbol embeddings are reused by chunk content hash.
- The built-in embedding provider uses deterministic hashed lexical features. It is
  deliberately provider-free, reproducible, and replaceable through an interface.
- Answer generation is deterministic in this slice. It never invents facts and abstains
  when retrieval yields no validated evidence.
- Evidence capsules validate every selected citation, suppress substantially overlapping
  ranges, preserve whole evidence blocks, and enforce a conservative local token budget.
  No model is called to create them.
- Tenant identity is transaction-local and PostgreSQL RLS is both enabled and forced.

## Deferred deliberately

External source fetching/research, GitHub integration, deep Go type analysis, research
claims and contradictions, durable capsule storage/import, temporal invalidation, the
complete dashboard, release publication, and production benchmarks remain later
milestones.
