# Clinical RAG routing and read-only SQL

**Status** Accepted  
**Date** 2026-12-15 (recorded retroactively)

## Context

Questions may need trial rows, document evidence or both. Generated queries need bounded access.

## Decision

Use LangGraph for routing and thread state, PydanticAI for typed model calls, LiteLLM for model routing, and pgvector for document search. Use the dedicated reader role and validate and bound SQL before execution. Store checkpoints in the separate agent database.

## Consequences

Answers can carry citations and executed SQL. Ingest, SQL and checkpoint paths use distinct roles. Check both direct and generated SQL when changing the guard.

## Evidence

[Graph](../../../applications/clinical-rag/app/graph.py), [SQL guard](../../../applications/clinical-rag/app/sql_guard.py), [database bootstrap](../../../db/clinical-db/init/01-bootstrap.sh).
