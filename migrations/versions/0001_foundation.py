"""Milestone 0 tenant-safe evidence foundation.

Revision ID: 0001_foundation
Revises:
Create Date: 2026-07-30
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0001_foundation"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


TABLES = (
    "jobs",
    "repositories",
    "query_runs",
    "repository_versions",
    "generated_answers",
    "source_files",
    "answer_claims",
    "code_symbols",
    "chunks",
    "chunk_embeddings",
    "citations",
)


def _execute_statements(sql: str) -> None:
    """Execute plain DDL one statement at a time for asyncpg compatibility."""
    for statement in sql.split(";"):
        if normalized := statement.strip():
            op.execute(normalized)


def upgrade() -> None:
    _execute_statements(
        """
        CREATE TABLE organizations (
            id UUID PRIMARY KEY,
            slug VARCHAR(100) NOT NULL UNIQUE,
            name VARCHAR(200) NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );

        CREATE TABLE jobs (
            id UUID PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            kind VARCHAR(100) NOT NULL,
            status VARCHAR(50) NOT NULL,
            progress DOUBLE PRECISION NOT NULL,
            input_json JSONB NOT NULL,
            result_json JSONB,
            error_code VARCHAR(100),
            error_message TEXT,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );

        CREATE TABLE repositories (
            id UUID PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            name VARCHAR(200) NOT NULL,
            local_path TEXT NOT NULL,
            remote_url TEXT,
            default_branch VARCHAR(255),
            current_ref VARCHAR(255),
            current_version_id UUID,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            CONSTRAINT uq_repositories_org_path UNIQUE (organization_id, local_path)
        );

        CREATE TABLE query_runs (
            id UUID PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            repository_id UUID NOT NULL REFERENCES repositories(id) ON DELETE CASCADE,
            question TEXT NOT NULL,
            retriever_configuration JSONB NOT NULL,
            latency_ms DOUBLE PRECISION NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );

        CREATE TABLE repository_versions (
            id UUID PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            repository_id UUID NOT NULL REFERENCES repositories(id) ON DELETE CASCADE,
            commit_sha VARCHAR(64) NOT NULL,
            parent_commit_sha VARCHAR(64),
            branch VARCHAR(255) NOT NULL,
            author VARCHAR(320) NOT NULL,
            committed_at TIMESTAMPTZ NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            CONSTRAINT uq_repository_versions_commit
                UNIQUE (organization_id, repository_id, commit_sha)
        );

        ALTER TABLE repositories ADD CONSTRAINT fk_repositories_current_version
            FOREIGN KEY (current_version_id) REFERENCES repository_versions(id) ON DELETE SET NULL;

        CREATE TABLE generated_answers (
            id UUID PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            query_run_id UUID NOT NULL REFERENCES query_runs(id) ON DELETE CASCADE,
            answerability VARCHAR(80) NOT NULL,
            answer TEXT NOT NULL,
            confidence DOUBLE PRECISION NOT NULL,
            model VARCHAR(200) NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );

        CREATE TABLE source_files (
            id UUID PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            repository_version_id UUID NOT NULL
                REFERENCES repository_versions(id) ON DELETE CASCADE,
            path TEXT NOT NULL,
            language VARCHAR(50) NOT NULL,
            content_hash VARCHAR(64) NOT NULL,
            content TEXT NOT NULL,
            byte_size BIGINT NOT NULL,
            redacted BOOLEAN NOT NULL DEFAULT false,
            CONSTRAINT uq_source_files_version_path
                UNIQUE (organization_id, repository_version_id, path)
        );

        CREATE TABLE answer_claims (
            id UUID PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            answer_id UUID NOT NULL REFERENCES generated_answers(id) ON DELETE CASCADE,
            claim TEXT NOT NULL,
            claim_type VARCHAR(100) NOT NULL,
            status VARCHAR(80) NOT NULL,
            confidence DOUBLE PRECISION NOT NULL
        );

        CREATE TABLE code_symbols (
            id UUID PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            repository_version_id UUID NOT NULL
                REFERENCES repository_versions(id) ON DELETE CASCADE,
            source_file_id UUID NOT NULL REFERENCES source_files(id) ON DELETE CASCADE,
            parent_symbol_id UUID REFERENCES code_symbols(id) ON DELETE SET NULL,
            symbol_type VARCHAR(80) NOT NULL,
            name VARCHAR(500) NOT NULL,
            qualified_name TEXT NOT NULL,
            start_line INTEGER NOT NULL CHECK (start_line > 0),
            end_line INTEGER NOT NULL CHECK (end_line >= start_line),
            metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
            CONSTRAINT uq_code_symbols_location
                UNIQUE (organization_id, source_file_id, qualified_name, start_line)
        );

        CREATE TABLE chunks (
            id UUID PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            repository_id UUID NOT NULL REFERENCES repositories(id) ON DELETE CASCADE,
            repository_version_id UUID NOT NULL
                REFERENCES repository_versions(id) ON DELETE CASCADE,
            source_file_id UUID NOT NULL REFERENCES source_files(id) ON DELETE CASCADE,
            code_symbol_id UUID REFERENCES code_symbols(id) ON DELETE SET NULL,
            language VARCHAR(50) NOT NULL,
            symbol_type VARCHAR(80),
            symbol_name VARCHAR(500),
            qualified_name TEXT,
            start_line INTEGER NOT NULL CHECK (start_line > 0),
            end_line INTEGER NOT NULL CHECK (end_line >= start_line),
            content_hash VARCHAR(64) NOT NULL,
            content TEXT NOT NULL,
            token_count INTEGER NOT NULL CHECK (token_count >= 0),
            CONSTRAINT uq_chunks_file_hash_line
                UNIQUE (organization_id, source_file_id, content_hash, start_line)
        );

        CREATE TABLE chunk_embeddings (
            id UUID PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            chunk_id UUID NOT NULL REFERENCES chunks(id) ON DELETE CASCADE,
            provider VARCHAR(100) NOT NULL,
            model VARCHAR(200) NOT NULL,
            dimensions INTEGER NOT NULL CHECK (dimensions = 384),
            embedding VECTOR(384) NOT NULL,
            CONSTRAINT uq_chunk_embedding_model
                UNIQUE (organization_id, chunk_id, provider, model)
        );

        CREATE TABLE citations (
            id UUID PRIMARY KEY,
            organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            answer_claim_id UUID NOT NULL REFERENCES answer_claims(id) ON DELETE CASCADE,
            chunk_id UUID NOT NULL REFERENCES chunks(id) ON DELETE RESTRICT,
            commit_sha VARCHAR(64) NOT NULL,
            file_path TEXT NOT NULL,
            start_line INTEGER NOT NULL,
            end_line INTEGER NOT NULL,
            content_hash VARCHAR(64) NOT NULL,
            excerpt TEXT NOT NULL,
            validated BOOLEAN NOT NULL,
            validation_error TEXT,
            CONSTRAINT uq_citation_claim_chunk
                UNIQUE (organization_id, answer_claim_id, chunk_id)
        );

        CREATE INDEX ix_jobs_org_status ON jobs (organization_id, status);
        CREATE INDEX ix_repositories_organization_id ON repositories (organization_id);
        CREATE INDEX ix_query_runs_org_created ON query_runs (organization_id, created_at);
        CREATE INDEX ix_repository_versions_repo_created
            ON repository_versions (repository_id, created_at DESC);
        CREATE INDEX ix_source_files_hash ON source_files (content_hash);
        CREATE INDEX ix_source_files_org_version
            ON source_files (organization_id, repository_version_id);
        CREATE INDEX ix_source_files_path ON source_files (path);
        CREATE INDEX ix_code_symbols_name ON code_symbols (name);
        CREATE INDEX ix_code_symbols_qualified_name ON code_symbols (qualified_name);
        CREATE INDEX ix_chunks_org_repository ON chunks (organization_id, repository_id);
        CREATE INDEX ix_chunks_symbol_name ON chunks (symbol_name);
        CREATE INDEX ix_chunks_search_vector
            ON chunks USING gin (to_tsvector('simple'::regconfig, content));
        CREATE INDEX ix_chunk_embeddings_vector_hnsw
            ON chunk_embeddings USING hnsw (embedding vector_cosine_ops);

        INSERT INTO organizations (id, slug, name)
        VALUES ('00000000-0000-0000-0000-000000000001', 'local', 'Local workspace');
        """
    )

    for table in TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(
            f"""
            CREATE POLICY {table}_organization_isolation ON {table}
            USING (
                organization_id =
                NULLIF(current_setting('app.current_organization_id', true), '')::uuid
            )
            WITH CHECK (
                organization_id =
                NULLIF(current_setting('app.current_organization_id', true), '')::uuid
            )
            """
        )

    table_list = ", ".join(TABLES)
    op.execute("GRANT USAGE ON SCHEMA public TO application_user, worker_user, readonly_observer")
    op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON {table_list} TO application_user")
    op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON {table_list} TO worker_user")
    op.execute(f"GRANT SELECT ON {table_list} TO readonly_observer")
    op.execute("GRANT SELECT ON organizations TO application_user, worker_user, readonly_observer")


def downgrade() -> None:
    for table in reversed(TABLES):
        op.execute(f"DROP TABLE IF EXISTS {table} CASCADE")
    op.execute("DROP TABLE IF EXISTS organizations CASCADE")
