---
description: Check the health of a Compose level
argument-hint: "<level>"
allowed-tools: Read, Bash(./pipeline-manager.sh --health-check --level *), Bash(docker compose --profile observability ps), Bash(curl --fail --silent --show-error http://localhost:9090/-/healthy), Bash(curl --fail --silent --show-error http://localhost:8001/health)
disable-model-invocation: true
---

Require exactly one level in `$ARGUMENTS`, from `0` through `6`, or `9`. Run `./pipeline-manager.sh --health-check --level N` from the repository root with the validated number.

For Level 6 run the direct probes in `.claude/docs/runbooks.md` as well. Report failed checks, including dependency failures, and the affected service or job.
