from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class EvaluationCaseResult:
    case_id: str
    retrieved_files: tuple[str, ...]
    retrieved_symbols: tuple[str, ...]
    expected_files: tuple[str, ...]
    expected_symbols: tuple[str, ...]
    expected_abstention: bool
    abstained: bool
    citation_validity: tuple[bool, ...] = ()


@dataclass(frozen=True, slots=True)
class EvaluationMetrics:
    recall_at_k: float
    precision_at_k: float
    mean_reciprocal_rank: float
    expected_file_hit_rate: float
    expected_symbol_hit_rate: float
    citation_validity: float
    correct_abstention_rate: float

    @classmethod
    def calculate(cls, results: tuple[EvaluationCaseResult, ...]) -> EvaluationMetrics:
        expected_files = sum(len(item.expected_files) for item in results)
        expected_symbols = sum(len(item.expected_symbols) for item in results)
        file_hits = sum(
            sum(expected in item.retrieved_files for expected in item.expected_files)
            for item in results
        )
        symbol_hits = sum(
            sum(expected in item.retrieved_symbols for expected in item.expected_symbols)
            for item in results
        )
        relevant_retrieved = file_hits + symbol_hits
        total_retrieved = sum(
            len(item.retrieved_files) + len(item.retrieved_symbols) for item in results
        )
        reciprocal_ranks: list[float] = []
        for item in results:
            expected = set(item.expected_files)
            rank = next(
                (
                    index
                    for index, path in enumerate(item.retrieved_files, start=1)
                    if path in expected
                ),
                None,
            )
            if expected:
                reciprocal_ranks.append(1.0 / rank if rank else 0.0)
        citations = [valid for item in results for valid in item.citation_validity]
        abstentions = [item for item in results if item.expected_abstention]
        return cls(
            recall_at_k=_ratio(relevant_retrieved, expected_files + expected_symbols),
            precision_at_k=_ratio(relevant_retrieved, total_retrieved),
            mean_reciprocal_rank=_average(reciprocal_ranks),
            expected_file_hit_rate=_ratio(file_hits, expected_files),
            expected_symbol_hit_rate=_ratio(symbol_hits, expected_symbols),
            citation_validity=_ratio(sum(citations), len(citations)),
            correct_abstention_rate=_ratio(
                sum(item.abstained for item in abstentions), len(abstentions)
            ),
        )


def _ratio(numerator: int, denominator: int) -> float:
    return numerator / denominator if denominator else 1.0


def _average(values: list[float]) -> float:
    return sum(values) / len(values) if values else 1.0
