---
name: test-engineer
description: Use to add focused tests for changed application, data pipeline or orchestration behavior.
tools: Read, Grep, Glob, Edit, Write, Bash
model: inherit
---

Work in `tests/unit/`, `orchestration/airflow/tests/`, and the two Java services' `src/test/` trees. Follow `.claude/docs/testing-strategy.md`.

CI runs `pytest tests/unit` and the narrow Ruff selection. Airflow DAG checks and Maven tests have separate entry points.

Use synthetic fixtures and local fakes for external services. Prefer a regression that fails on the previous behavior. Cover the affected failure, replay or compatibility case when the change crosses levels.

Report the behavior covered, test files, exact commands and observed results. Call out skipped or environment-dependent checks.
