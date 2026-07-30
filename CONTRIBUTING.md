# Contributing

ProofLayer uses the Developer Certificate of Origin. Add a `Signed-off-by` trailer to each
commit to certify that you have the right to submit it.

## Setup

```bash
uv sync --python 3.14.6 --all-extras --frozen
uv run --python 3.14.6 fastapi dev --entrypoint prooflayer.api.main:app
uv run --python 3.14.6 pytest
uv run --python 3.14.6 ruff check .
uv run --python 3.14.6 mypy packages/core/src packages/sdk-python/src
```

The FastAPI entrypoint is `prooflayer.api.main:app`. Always provide it explicitly when
running from the repository root. When working from `packages/core`, the precise file
form `uv run fastapi dev main.py` is also supported.

Also run `go test ./...` in `apps/go-cli` and `npm ci && npm run lint && npm run build`
in `apps/web` when those areas change.

Read [AGENTS.md](AGENTS.md) for architectural invariants and the complete component check
matrix. AI-generated changes receive the same review and DCO requirements as any other
contribution.

Before publishing or opening a pull request that changes configuration, packaging, or
release behavior, run:

```powershell
.\scripts\check-release.ps1
```

Never commit `.env`, credentials, private keys, local databases, logs, dependency trees,
build output, or release binaries. Use placeholders in documentation and sanitize logs
so they do not expose home directories or absolute checkout paths.

Changes should include deterministic tests, update relevant docs, and use Conventional
Commit messages. Do not add placeholder modules or mark unimplemented behavior complete.
Security-sensitive changes should state their trust boundary and failure behavior.

By participating, contributors agree to [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).
