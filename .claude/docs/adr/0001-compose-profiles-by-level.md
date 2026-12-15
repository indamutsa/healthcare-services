# Compose profiles by level

**Status** Accepted  
**Date** 2026-12-15 (recorded retroactively)

## Context

The local stack includes one-shot jobs and services with distinct prerequisites. A developer often needs only a subset of the stack.

## Decision

Use base services for Level 0 and named Compose profiles for Levels 1–6 and 9. Resolve prerequisites in `pipeline-manager.sh` and start them first. Keep the Kubernetes deployment separate.

## Consequences

A level number identifies a repeatable startup path. A higher local level can start lower levels. Check volume behavior before invoking lifecycle operations.

## Evidence

[Compose](../../../docker-compose.yml), [manager](../../../pipeline-manager.sh), [level configuration](../../../scripts/common/config.sh).
