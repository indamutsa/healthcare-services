# Definition of done

- [ ] **Code**. Review the full diff and trace the change through its normal CLI, API, job or deployment entry point.
- [ ] **Tests**. Run the affected suite from the [testing strategy](testing-strategy.md). Add a regression test when behavior changes and exercise failure or retry paths where relevant.
- [ ] **Lint**. Run `ruff check --select E9,F63,F7,F82 applications/ tests/`, `bash -n` on changed shell files, and parse changed YAML and JSON.
- [ ] **Documentation**. Compare commands, flags, paths and examples with the implementation. Update the caller-facing docs when behavior changes.
- [ ] **Configuration**. Compare Compose or manifests, the application's config loader, and `.env.template` for renamed or added variables. Verify startup with optional variables unset and confirm required values fail clearly.
- [ ] **Health**. Run the affected level's checks in the [runbook](runbooks.md). For one-shot jobs, check the exit code and verify the resulting partition, index or model artifact.
- [ ] **Security**. Review the diff for credentials and real patient data. For Level 9, check reader grants, SQL guard behavior and rejected unauthenticated MCP calls.
- [ ] **Data contract**. Read existing Kafka messages, Parquet partitions or API fixtures with the changed code. Verify partition keys, feature order and label semantics. Record the migration and rollback sequence for incompatible changes.
- [ ] **Observability**. Inspect service or job logs for actionable failures. Check the affected metric target or Level 9 trace where configured, including a failure path.
- [ ] **PR description**. State the affected levels, configuration or contract changes, and commands and results reviewers can reproduce. List any checks that still need a running environment.
