# Evaluation packs

Packs are YAML or JSON documents with a name, integer version, and deterministic cases.
Each case can declare expected files, symbols, claims, citation requirements, or expected
abstention. The starter pack is
`examples/evaluation-packs/fastapi-authentication.yaml`.

The Go CLI computes expected-file hit rate, expected-symbol hit rate, and correct
abstention without an LLM judge:

```bash
prooflayer eval --repository REPOSITORY_ID \
  examples/evaluation-packs/fastapi-authentication.yaml
```

Quality gates return a non-zero exit code. LLM-as-judge is deliberately absent from the
first slice.
