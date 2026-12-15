---
description: Show logs for a Compose level
argument-hint: "<level>"
allowed-tools: Read, Bash(docker compose --profile '*' logs --tail 100 *)
disable-model-invocation: true
---

Require exactly one level in `$ARGUMENTS`, from `0` through `6`, or `9`. Read `LEVEL_SERVICE_NAMES` in `scripts/common/config.sh` for Levels 0–6 and `pipeline-manager.sh` for Level 9.

Run `docker compose --profile '*' logs --tail 100 SERVICE...` with the service names for that level. Report errors with service names and omit secrets or record payloads. For a live stream, the terminal command is `./pipeline-manager.sh --logs --level N`.
