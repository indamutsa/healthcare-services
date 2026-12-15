---
description: Review the current diff using the project code-reviewer rules
allowed-tools: Read, Grep, Glob, Bash(git status *), Bash(git diff *)
disable-model-invocation: true
---

Read and apply `.claude/agents/code-reviewer.md` and `.claude/docs/definition-of-done.md` to the current staged and unstaged diffs and relevant untracked files. Lead with findings in descending severity and give file and line references. Call out verification gaps.
