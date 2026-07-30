from pathlib import Path

import pytest

from prooflayer.evaluation.metrics import EvaluationCaseResult, EvaluationMetrics
from prooflayer.evaluation.pack import load_evaluation_pack


def test_five_case_pack_is_valid() -> None:
    pack = load_evaluation_pack(Path("examples/evaluation-packs/fastapi-authentication.yaml"))
    assert pack.name == "fastapi-authentication-evaluation"
    assert len(pack.cases) == 5
    assert pack.cases[-1].expected_behavior == "abstain"


def test_deterministic_evaluation_metrics() -> None:
    results = (
        EvaluationCaseResult(
            case_id="location",
            retrieved_files=("wrong.py", "auth.py"),
            retrieved_symbols=("rotate",),
            expected_files=("auth.py",),
            expected_symbols=("rotate",),
            expected_abstention=False,
            abstained=False,
            citation_validity=(True,),
        ),
        EvaluationCaseResult(
            case_id="unsupported",
            retrieved_files=(),
            retrieved_symbols=(),
            expected_files=(),
            expected_symbols=(),
            expected_abstention=True,
            abstained=True,
        ),
    )

    metrics = EvaluationMetrics.calculate(results)

    assert metrics.recall_at_k == 1.0
    assert metrics.mean_reciprocal_rank == 0.5
    assert metrics.expected_file_hit_rate == 1.0
    assert metrics.expected_symbol_hit_rate == 1.0
    assert metrics.citation_validity == 1.0
    assert metrics.correct_abstention_rate == 1.0
    assert metrics.precision_at_k == pytest.approx(2 / 3)
