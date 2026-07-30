# Benchmarks

`benchmark_parsing.py` measures real local files and emits raw inputs/results. No benchmark
numbers are checked into the project until the environment, commit, corpus, and command
are recorded.

```bash
uv run python benchmarks/benchmark_parsing.py . --limit 1000
```

PostgreSQL query-plan, 100,000-chunk, concurrency, and incremental-index benchmarks remain
part of Milestone 2 and are not claimed complete.
