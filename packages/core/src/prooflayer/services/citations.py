from __future__ import annotations

import hashlib
from uuid import UUID

from prooflayer.domain.models import CitationResult, Evidence
from prooflayer.infrastructure.store import PostgresStore


class CitationService:
    def __init__(self, store: PostgresStore) -> None:
        self.store = store

    async def validate(self, organization_id: UUID, evidence: Evidence) -> CitationResult:
        stored = await self.store.source_excerpt(organization_id, evidence.chunk_id)
        if stored is None:
            return CitationResult(evidence, False, "evidence chunk no longer exists")
        source_content, start_line, end_line, commit_sha = stored
        if (start_line, end_line) != (evidence.start_line, evidence.end_line):
            return CitationResult(evidence, False, "stored line range changed")
        if commit_sha != evidence.commit_sha:
            return CitationResult(evidence, False, "stored commit changed")
        lines = source_content.splitlines(keepends=True)
        excerpt = "".join(lines[start_line - 1 : end_line])
        if excerpt != evidence.excerpt:
            return CitationResult(evidence, False, "excerpt does not match source lines")
        if hashlib.sha256(excerpt.encode()).hexdigest() != evidence.content_hash:
            return CitationResult(evidence, False, "excerpt content hash mismatch")
        return CitationResult(evidence, True)
