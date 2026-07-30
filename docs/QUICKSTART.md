# Five-minute local quick start

Prerequisites: Git, Docker Desktop/Engine with Compose, and available ports 3000, 8000,
55432 (PostgreSQL), and 56379 (Redis). Override the database ports with
`PROOFLAYER_POSTGRES_PORT` and `PROOFLAYER_REDIS_PORT` when necessary.

```bash
cp .env.example .env
docker compose up --build --wait
```

Register the FastAPI demo mounted in the containers:

```bash
curl -sS -X POST http://localhost:8000/api/v1/repositories \
  -H "Content-Type: application/json" \
  -d '{"path":"/workspace/examples/demo-fastapi"}'
```

Start indexing with the returned repository ID. The CLI waits for completion and reports
failure directly:

```bash
docker compose run --rm cli index --wait REPOSITORY_ID
```

Ask a question only after the job status is `succeeded`:

```bash
docker compose run --rm cli ask --repository REPOSITORY_ID \
  "Where is refresh token rotation implemented?"
```

The response includes an immutable commit, exact lines, hashes, retrieval scores, and
citation validation state.

Create verified context for any local or hosted model:

```bash
docker compose run --rm cli pack --repository REPOSITORY_ID --budget 6000 \
  "Explain refresh-token rotation and cite the implementation"
```

See [CONTEXT_CAPSULES.md](CONTEXT_CAPSULES.md) for the dashboard, API, SDK, and MCP forms.
