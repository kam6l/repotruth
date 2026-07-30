# ADR 0001: PostgreSQL-first evidence storage

Status: accepted

PostgreSQL with pgvector stores relational provenance, lexical indexes, embeddings, and
recursive graph-like relationships. This keeps transactions and tenant RLS in one
security boundary. A separate graph or vector database can be added behind an adapter
only after a measured workload demonstrates the need.
