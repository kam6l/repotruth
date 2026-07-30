# Local-first and network behavior

ProofLayer's core retrieval and evidence workflows do not require a model account,
telemetry service, or paid API.

## Runtime boundary

| Component | Default network behavior |
| --- | --- |
| API and worker | Connect only to the configured PostgreSQL and Redis services |
| Local hash embedding | CPU-only, deterministic, and no network calls |
| Hybrid retrieval | PostgreSQL full-text and pgvector queries only |
| Citation validation | Re-reads indexed evidence from PostgreSQL |
| Evidence capsules | Built locally; no model is called |
| Dashboard | Calls the loopback ProofLayer API |
| MCP server | Calls the configured ProofLayer API |
| Telemetry | None implemented |

All published development ports bind to `127.0.0.1`. The first Docker build still needs
network access to download base images and dependencies. Installing Python, Go, Node.js,
Rust, or package-manager dependencies can also require their upstream registries.

After images and dependencies are present, the implemented repository indexing, search,
deterministic answers, evaluations, and evidence-capsule workflows can operate without an
LLM provider. An administrator preparing an air-gapped environment must mirror and review
the required container images and packages before transfer.

## Optional model use

ProofLayer currently does not send prompts to Ollama, LocalAI, OpenAI-compatible APIs, or
hosted model providers. Use an evidence capsule as the explicit handoff:

1. retrieve and verify context locally;
2. inspect the exact source excerpts;
3. choose a local or hosted model under your own policy; and
4. require label citations in the response.

Copying a capsule to a hosted model is a deliberate data transfer. ProofLayer cannot
enforce the provider's retention, training, or privacy terms after that handoff.

## Audit commands

```powershell
docker compose config
.\scripts\check-release.ps1
```

The release audit checks publishable filenames, common high-confidence secret formats,
absolute user paths, ignore coverage, the origin URL, lockfile freshness, Compose
validity, and launcher tests. It prints file paths but never prints matching secret
contents.
