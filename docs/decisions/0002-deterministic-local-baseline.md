# ADR 0002: Deterministic local baseline

Status: accepted

The initial embedding provider hashes lexical features into a normalized vector, and the
initial answer synthesizer only describes validated retrieved evidence. This makes the
system reproducible, offline-capable, and honest about unsupported questions. Higher
quality local or external providers will implement the same interfaces and be compared
through evaluation packs.
