---
description: Start a Compose level and check its health
argument-hint: "<level>"
allowed-tools: Read, Bash(./pipeline-manager.sh --start --health-check --level *), Bash(docker compose --profile observability ps), Bash(curl --fail --silent --show-error http://localhost:9090/-/healthy), Bash(curl --fail --silent --show-error http://localhost:8001/health)
disable-model-invocation: true
---

Take `$ARGUMENTS` as exactly one level from `0` through `6`, or `9`. If missing or invalid, show usage. Run `./pipeline-manager.sh --start --health-check --level N` from the repository root with the validated number.

For Level 6 also run the direct health probes in `.claude/docs/runbooks.md` and report their results. The manager's Level 6 health dispatch does not check the observability services.
