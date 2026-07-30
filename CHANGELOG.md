# Changelog

All notable changes will follow Keep a Changelog, and releases will use Semantic
Versioning.

## [Unreleased]

### Added

- Milestone 0 service foundation and Docker Compose topology
- Tenant-scoped PostgreSQL/pgvector schema with forced RLS
- Safe local Git ingestion with structural parsers and incremental evidence reuse
- Hybrid RRF retrieval, deterministic answers, claims, and exact citation validation
- Go CLI, Python SDK source, MCP tools, minimal dashboard, demo repositories, and tests
- Native Windows launcher with automatic loopback port selection and sanitized logs
- Token-budgeted evidence capsules through API, dashboard, Go CLI, Python SDK, and MCP
- Docker tools-profile CLI with synchronous `index --wait`
- Public AI-contributor guidance, issue forms, release audit, and open-source checklist

### Fixed

- Avoid host PostgreSQL/Redis collisions by defaulting to ports 55432 and 56379
- Execute Alembic DDL one statement at a time for asyncpg compatibility
- Keep a supervised indexing worker running when the launcher reuses an existing API
