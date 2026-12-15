---
description: Create the next numbered architecture decision record
argument-hint: "<decision title>"
allowed-tools: Read, Glob, Write, Edit
disable-model-invocation: true
---

Use `$ARGUMENTS` as the decision title. If empty, show usage. Read `.claude/docs/adr/template.md` and find the largest four-digit ADR number in that directory.

Create the next numbered ADR, using a lowercase hyphenated slug and the current date. Use Proposed status and describe the decision and consequences from the supplied context. Add an index entry to `.claude/docs/adr/README.md`. Check that the selected filename is unused before writing.
