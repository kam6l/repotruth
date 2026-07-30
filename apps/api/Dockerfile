FROM python:3.14.6-slim-bookworm AS builder

COPY --from=ghcr.io/astral-sh/uv:0.12.0 /uv /uvx /bin/
ENV PROOFLAYER_TREE_SITTER_CACHE_DIR=/app/.tree-sitter-cache \
    UV_PYTHON=3.14.6 \
    UV_PYTHON_DOWNLOADS=never
WORKDIR /app
COPY pyproject.toml uv.lock* README.md alembic.ini ./
COPY packages/core packages/core
COPY migrations migrations
COPY language-pack.toml .
RUN uv sync --frozen --no-dev
RUN uv run python -c "from tree_sitter_language_pack import PackConfig, configure, download; configure(PackConfig(cache_dir='/app/.tree-sitter-cache')); download(['python', 'go', 'typescript', 'javascript'])"

FROM python:3.14.6-slim-bookworm
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PROOFLAYER_TREE_SITTER_CACHE_DIR=/app/.tree-sitter-cache
WORKDIR /app
COPY --from=builder /app /app
USER 65532:65532
EXPOSE 8000
CMD ["uvicorn", "prooflayer.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
