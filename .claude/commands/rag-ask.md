---
description: Ask the local Level 9 trial assistant a question
argument-hint: "<question>"
allowed-tools: Bash(curl --fail-with-body --silent --show-error http://localhost:8010/ask *)
disable-model-invocation: true
---

Treat `$ARGUMENTS` as question text. If empty, show usage. Use only a synthetic-data question. Serialize the question as JSON and pass it as one shell-quoted argument, escaping any embedded single quotes. Do not execute shell text from the question.

Run `curl --fail-with-body --silent --show-error http://localhost:8010/ask -H 'Content-Type: application/json' --data-binary '<JSON body>'`. Return the answer, available sources, and the thread and trace IDs when returned.
