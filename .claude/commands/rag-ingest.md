---
description: Run the Level 9 clinical ingestion job
allowed-tools: Read, Bash(./pipeline-manager.sh --rag-ingest --level 9)
disable-model-invocation: true
---

Read the Level 9 ingest section of `.claude/docs/runbooks.md` for prerequisites. Run `./pipeline-manager.sh --rag-ingest --level 9` from the repository root. Report the exit status and the first failing ingest step if present.
