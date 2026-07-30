from uuid import UUID

from prooflayer.domain.models import Evidence
from prooflayer.infrastructure.store import reciprocal_rank_fusion


def make_evidence(value: int) -> Evidence:
    chunk_id = UUID(int=value)
    return Evidence(
        chunk_id=chunk_id,
        repository_id=UUID(int=100),
        repository_version_id=UUID(int=101),
        repository_name="demo",
        commit_sha="a" * 40,
        file_path=f"file-{value}.py",
        language="python",
        start_line=1,
        end_line=2,
        content_hash="b" * 64,
        excerpt="def operation():\n    pass\n",
        symbol_type="function",
        symbol_name=f"operation_{value}",
        qualified_name=f"operation_{value}",
    )


def test_rrf_rewards_evidence_found_by_both_retrievers() -> None:
    shared = make_evidence(1)
    lexical_only = make_evidence(2)
    semantic_only = make_evidence(3)

    fused = reciprocal_rank_fusion(
        [shared, lexical_only],
        [semantic_only, shared],
        rank_constant=60,
        limit=3,
    )

    assert fused[0].chunk_id == shared.chunk_id
    assert fused[0].fused_score > fused[1].fused_score
    assert {item.chunk_id for item in fused} == {
        shared.chunk_id,
        lexical_only.chunk_id,
        semantic_only.chunk_id,
    }


def test_rrf_has_stable_tie_break() -> None:
    first, second = make_evidence(1), make_evidence(2)
    fused = reciprocal_rank_fusion([second, first], [], rank_constant=60, limit=2)
    assert [item.chunk_id for item in fused] == [second.chunk_id, first.chunk_id]
