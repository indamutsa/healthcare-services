---
description: Check the current diff against the definition of done
allowed-tools: Read, Grep, Glob, Bash(git status *), Bash(git diff *)
disable-model-invocation: true
---

Read `.claude/docs/definition-of-done.md`. Inspect staged and unstaged diffs and relevant untracked files listed by `git status --short`.

For each item, report the evidence and whether it is met, missing, or inapplicable. Use the affected levels to choose verification steps. Record runtime checks that require a running environment.
