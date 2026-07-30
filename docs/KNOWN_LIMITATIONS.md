# Known limitations

- The current milestone is local-only and single-user. Startup refuses non-local mode
  because user authentication and membership authorization are not implemented yet.
- Only clean selected Git paths are indexable. Dirty worktrees are rejected so stored
  evidence cannot be mislabeled with `HEAD`.
- The local hash embedding is a reproducible baseline, not a high-quality natural
  language model. Retrieval quality should be measured before replacing it.
- Changed files are structurally reparsed, but embeddings for unchanged symbol chunks are
  reused by content hash. Unchanged files are copied forward without parsing or embedding.
- Python, Go, TypeScript/JavaScript, and Markdown have structural symbol extraction.
  YAML, JSON, TOML, and SQL use fallback chunks in this slice.
- Research, SSRF-safe web fetching, contradictions, temporal invalidation, GitHub checks,
  authenticated MCP resources, full data exports, and full dashboard screens are not built.
- Evidence capsules use a conservative UTF-8-size token estimate because tokenization is
  model-specific. Capsules are generated on demand and are not yet stored or imported.
- The direct RLS integration test requires PostgreSQL and runs in the Compose CI job.
- `npm audit --omit=dev` reports zero production findings. npm currently reports
  development-only advisories in the ESLint/Next lint plugin chain; the affected packages
  are not copied into the production standalone image.
