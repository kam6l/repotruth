# Architecture

ProofLayer keeps evidence immutable and provider interfaces replaceable. PostgreSQL is the
durable system of record; Redis coordinates work but is never the only copy of job state.

```mermaid
flowchart LR
    CLI["Go CLI"] --> API["FastAPI API"]
    WEB["Next.js dashboard"] --> API
    MCP["MCP server"] --> API
    API --> PG[("PostgreSQL + pgvector")]
    API --> REDIS[("Redis / ARQ queue")]
    REDIS --> WORKER["Index worker"]
    WORKER --> SAFE["Safe repository scanner"]
    SAFE --> PARSE["AST / Tree-sitter parsers"]
    PARSE --> CHUNK["Symbol-aware chunker"]
    CHUNK --> EMBED["Local embedding provider"]
    EMBED --> PG
    API --> RETRIEVE["Lexical + vector + RRF"]
    RETRIEVE --> VERIFY["Citation validator"]
    VERIFY --> PG
    VERIFY --> CAPSULE["Token-budgeted evidence capsule"]
    CAPSULE --> MODELS["Optional local / hosted models"]
```

## First vertical slice

```mermaid
sequenceDiagram
    participant U as User
    participant A as API
    participant Q as ARQ worker
    participant G as Git repository
    participant P as PostgreSQL

    U->>A: Register allowed local path
    A->>G: Read immutable Git metadata
    A->>P: Create tenant-owned repository
    U->>A: Request index
    A->>P: Create durable queued job
    A->>Q: Enqueue job ID
    Q->>G: Scan without executing repository code
    Q->>P: Reuse unchanged file evidence
    Q->>P: Store symbols, chunks, embeddings
    U->>A: Ask repository question
    A->>P: FTS + vector retrieval
    A->>A: Reciprocal-rank fusion
    A->>P: Re-read exact source lines
    A->>A: Verify commit, excerpt, and hash
    A->>P: Store answer, atomic claim, citations
    A-->>U: Answer or explicit abstention
```

## Boundaries

- Route handlers validate transport input and call services.
- Services own indexing, retrieval, answer, citation, and evaluation behavior.
- Infrastructure adapters own Git, filesystem, Redis, PostgreSQL, and providers.
- `organization_id` is set with `SET LOCAL` for every transaction. RLS is enabled and
  forced on every tenant table.
- Repository and web content are always data. No indexed repository command is executed.
- The deterministic local embedding provider is a baseline, not a claim of
  state-of-the-art semantic quality.
- Evidence capsules are a deliberate trust boundary: free local retrieval decides what
  context is eligible, while any later model is optional and receives only an explicitly
  inspectable bundle.

See [docs/decisions/0001-postgres-first.md](docs/decisions/0001-postgres-first.md) and
[docs/decisions/0002-deterministic-local-baseline.md](docs/decisions/0002-deterministic-local-baseline.md).
