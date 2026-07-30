# ProofLayer

[![CI](https://github.com/kam6l/repotruth/actions/workflows/ci.yml/badge.svg)](https://github.com/kam6l/repotruth/actions/workflows/ci.yml)
[![CodeQL](https://github.com/kam6l/repotruth/actions/workflows/codeql.yml/badge.svg)](https://github.com/kam6l/repotruth/actions/workflows/codeql.yml)
[![License](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)

ProofLayer is open-source, provenance-first infrastructure for turning repositories into
verifiable evidence. It scans code and documentation, extracts symbols, stores immutable
source locations, retrieves relevant evidence, and produces answers whose citations can
be checked against an exact commit and line range.

The useful core is free and local: no model download, GPU, cloud account, telemetry
service, or paid API is required for indexing, hybrid retrieval, citation validation,
evaluation, or evidence-capsule generation.

> [!IMPORTANT]
> ProofLayer is an internal development codename. Public naming and trademark review is
> not complete; see [docs/NAMING.md](docs/NAMING.md). The current local-workspace mode is
> single-user development software, not a hardened multi-tenant service.

## Why this is not another repository chatbot

ProofLayer treats retrieval as a testable compilation step. It can build a small,
token-budgeted evidence capsule locally, then hand that verified context to an optional
local or hosted model. The model is replaceable; the commit, exact lines, hashes,
retrieval scores, and citation checks remain independently inspectable.

- No model is trusted to invent its own citations.
- Overlapping source windows are suppressed instead of counted as independent support.
- Context is portable Markdown and JSON rather than a provider-specific conversation.
- Indexed source is untrusted data and is explicitly separated from model instructions.
- Deterministic local answers abstain when verified evidence is missing.

## What is implemented

- Safe local Git scanning with configurable repository-root boundaries and ignore rules.
- Python, Go, TypeScript, JavaScript, and Markdown structural parsing.
- Symbol-aware chunking and incremental PostgreSQL/pgvector storage.
- Local deterministic embeddings, lexical search, vector search, and hybrid RRF retrieval.
- Evidence-backed answers, claim records, and commit/path/line/hash citation validation.
- Model-neutral evidence capsules with citation verification, overlap suppression, and
  configurable context budgets.
- FastAPI API, ARQ background worker, Next.js dashboard, Python SDK, Go CLI, and MCP server.
- Deterministic evaluation packs for retrieval and citation regressions.
- A native Windows launcher that supervises infrastructure, migrations, worker, API, and web.

External research ingestion, production authentication, contradiction tracking, and public
release automation remain roadmap work. See [ROADMAP.md](ROADMAP.md) and
[docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md).

## Architecture

```mermaid
flowchart LR
    R["Git repositories"] --> I["Scanner and parsers"]
    I --> W["ARQ indexing worker"]
    W --> P[("PostgreSQL + pgvector")]
    A["FastAPI API"] --> P
    A --> D[("Redis")]
    W --> D
    Q["Retrieval and citation validation"] --> A
    P --> Q
    Q --> C["Evidence capsule compiler"]
    C --> M["Any local or hosted model"]
    UI["Next.js dashboard"] --> A
    CLI["Go CLI / Python SDK / MCP"] --> A
```

All development ports are bound to `127.0.0.1`. Containers use standard internal ports;
host PostgreSQL and Redis default to `55432` and `56379` to avoid collisions with locally
installed services.

## Choose a way to run it

### Option 1: Docker Compose

This is the shortest cross-platform path and starts PostgreSQL, Redis, migrations, worker,
API, and dashboard.

Requirements:

- Git
- Docker Desktop or another Docker Engine with Compose 2.24 or newer
- free loopback ports `3000`, `8000`, `55432`, and `56379`

```bash
cp .env.example .env
docker compose up --build --wait
```

PowerShell equivalent:

```powershell
Copy-Item .env.example .env
docker compose up --build --wait
```

Open:

- Dashboard: <http://127.0.0.1:3000>
- API documentation: <http://127.0.0.1:8000/docs>
- Liveness: <http://127.0.0.1:8000/health/live>
- Readiness: <http://127.0.0.1:8000/health/ready>

Check the stack using the bundled, zero-install CLI container:

```bash
docker compose run --rm cli doctor
```

Stop the stack:

```bash
docker compose down
```

To use different host database ports, edit the local `.env` file:

```dotenv
PROOFLAYER_POSTGRES_PORT=55433
PROOFLAYER_REDIS_PORT=56380
```

The `.env` file is intentionally ignored by Git. Never place production credentials in
`.env.example`.

### Option 2: Native Windows launcher

The launcher is a small native executable with an interactive double-click menu. It:

1. validates Python 3.14.6, uv, Node.js, npm, and Docker;
2. starts Docker Desktop when installed in a standard location;
3. selects safe loopback PostgreSQL/Redis ports when the preferred ports are occupied;
4. starts and health-checks PostgreSQL and Redis;
5. applies Alembic migrations;
6. starts the ARQ indexing worker and FastAPI;
7. installs the exact locked frontend dependencies when needed;
8. starts Next.js, performs HTTP readiness checks, and opens the browser; and
9. records sanitized logs and stops child process trees cleanly.

The compiled executable is a release artifact and is not committed to the source tree.
Download it from a project release when available, or build it locally:

```powershell
Set-Location C:\path\to\repotruth
.\scripts\build-launcher.ps1
.\dist\ProofLayer.exe doctor
.\dist\ProofLayer.exe all
```

Building requires the stable Rust toolchain. Running the launcher requires:

- Docker Desktop/Engine with Compose
- Python 3.14.6
- uv 0.12.0 installed outside the project environment
- Node.js 24 or newer

Install the pinned uv version once:

```powershell
py -3.14 -m pip install --user --upgrade "uv==0.12.0"
```

Launcher commands:

```powershell
.\dist\ProofLayer.exe                 # interactive menu
.\dist\ProofLayer.exe all             # infrastructure + worker + API + web
.\dist\ProofLayer.exe backend         # infrastructure + worker + API
.\dist\ProofLayer.exe frontend        # web only
.\dist\ProofLayer.exe infra           # PostgreSQL + Redis only
.\dist\ProofLayer.exe doctor
.\dist\ProofLayer.exe status
.\dist\ProofLayer.exe stop
```

Useful overrides:

```powershell
.\dist\ProofLayer.exe all --no-open
.\dist\ProofLayer.exe backend --api-port 8100
.\dist\ProofLayer.exe backend --postgres-port 55433 --redis-port 56380
.\dist\ProofLayer.exe frontend --web-port 3100
```

Logs and process state are written under `%LOCALAPPDATA%\ProofLayer`, outside the
repository. See [apps/launcher/README.md](apps/launcher/README.md) and
[docs/WINDOWS.md](docs/WINDOWS.md).

## Index the included demo

The Docker environment mounts this checkout read-only at `/workspace`. Register and index
the included FastAPI demo using the bundled CLI:

```bash
docker compose run --rm cli repo add /workspace/examples/demo-fastapi
```

Use the returned repository ID. `--wait` reports progress and exits only when indexing
succeeds or fails:

```bash
docker compose run --rm cli index --wait REPOSITORY_ID
docker compose run --rm cli ask --repository REPOSITORY_ID \
  "Where is access-token expiration configured?"
```

Answers include the indexed commit, exact source lines, hashes, retrieval scores, and
citation-validation state.

## Give any model verified context

Build a Markdown evidence capsule locally before spending tokens on a model:

```bash
docker compose run --rm cli pack \
  --repository REPOSITORY_ID \
  --budget 6000 \
  "Explain how access tokens expire and cite the enforcement code"
```

The capsule contains whole, hash-validated source blocks with labels such as `[E1]`,
removes heavily overlapping evidence, and tells the receiving model to abstain rather
than guess. Paste it into a local model, or intentionally provide it to a hosted model
after reviewing the included source. The dashboard and MCP tool
`build_evidence_capsule` expose the same workflow. See
[docs/CONTEXT_CAPSULES.md](docs/CONTEXT_CAPSULES.md) and
[docs/LOCAL_FIRST.md](docs/LOCAL_FIRST.md).

Browse the complete [documentation index](docs/README.md).

## Local development

Backend requirements are Python 3.14.6 and uv 0.12.0:

```powershell
py -3.14 -m uv sync --all-extras --frozen
py -3.14 -m uv run ruff check .
py -3.14 -m uv run mypy packages/core/src packages/sdk-python/src
py -3.14 -m uv run pytest -m "not integration"
```

Start only the database services:

```powershell
docker compose up -d --wait postgres redis
```

For manual host-side API and worker commands, use localhost connection URLs rather than
the Docker-only service names in `.env`:

```powershell
$env:PROOFLAYER_DATABASE_URL = "postgresql+asyncpg://application_user:application_password@127.0.0.1:55432/prooflayer"
$env:PROOFLAYER_MIGRATION_DATABASE_URL = "postgresql+asyncpg://migration_owner:migration_password@127.0.0.1:55432/prooflayer"
$env:PROOFLAYER_REDIS_URL = "redis://127.0.0.1:56379/0"
$env:PROOFLAYER_ALLOWED_REPOSITORY_ROOTS = (Get-Location).Path

py -3.14 -m uv run --frozen alembic upgrade head
py -3.14 -m uv run --frozen fastapi dev --entrypoint prooflayer.api.main:app
```

In another terminal with the same environment values:

```powershell
py -3.14 -m uv run --frozen arq prooflayer.worker.WorkerSettings
```

Frontend:

```powershell
Set-Location apps\web
npm ci
npm run lint
npm run build
npm run dev
```

Other components:

```bash
cd apps/go-cli && go test ./...
cd examples/demo-go-api && go test ./...
```

## Troubleshooting

### PostgreSQL host port cannot be bound

The project does not require host port `5432`. Current Compose defaults use `55432`, and
the Windows launcher automatically selects another free loopback port if needed.

Inspect the effective Compose configuration:

```powershell
docker compose config
docker compose port postgres 5432
docker compose port redis 6379
```

### FastAPI exits with a Redis timeout

Redis was not running or the API used the Docker hostname from `.env` while running on
the host. Use the launcher, the complete Compose stack, or the explicit localhost
environment values in the development section.

### Docker engine is unavailable

Starting the Docker CLI is not enough; Docker Desktop or another Docker Engine must be
running. Docker AI and Docker account sign-in are not required to diagnose or run this
project.

### Windows cannot remove `.venv\Scripts`

Do not run the copy of `uv.exe` from inside an environment that uv needs to replace. Open
a fresh terminal and invoke the user-level installation:

```powershell
py -3.14 -m uv sync --all-extras --frozen
```

## Security and source hygiene

- Runtime services and database ports bind to loopback by default.
- Core runtime workflows include no telemetry or implicit model-provider calls.
- `.env`, virtual environments, credentials, private keys, databases, logs, IDE files,
  dependency trees, build output, and release binaries are ignored.
- Example passwords are development-only and must be replaced outside local development.
- Repository paths sent to the API are restricted by
  `PROOFLAYER_ALLOWED_REPOSITORY_ROOTS`.
- Run `.\scripts\check-release.ps1` before publishing source.
- Enable GitHub secret scanning and push protection on the public repository.
- Report vulnerabilities through a private security advisory; see [SECURITY.md](SECURITY.md).

## Contributing

Read [CONTRIBUTING.md](CONTRIBUTING.md), [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md), and
[GOVERNANCE.md](GOVERNANCE.md). Contributions use the Developer Certificate of Origin
and should include a `Signed-off-by` trailer.

## License

ProofLayer is open-source software licensed under the
[Apache License 2.0](LICENSE). See [NOTICE](NOTICE) for attribution information.
