#!/usr/bin/env bash
set -euo pipefail

repo_root=$(git -C "$(dirname "$0")" rev-parse --show-toplevel)
cd "$repo_root"

for tool in ruff pytest; do
    if ! command -v "$tool" >/dev/null 2>&1; then
        printf 'Install %s before running the developer checks.\n' "$tool" >&2
        exit 1
    fi
done

ruff check --select E9,F63,F7,F82 applications/ orchestration/ tests/
pytest tests/unit -v

# Pipe through a subshell so pipefail also captures Git and syntax-check failures.
{
    git diff --name-only --diff-filter=ACMRT -z HEAD -- '*.sh' &&
    git ls-files --others --exclude-standard -z -- '*.sh'
} | (
    while IFS= read -r -d '' script; do
        if [[ -f "$script" ]]; then
            bash -n -- "$script" || exit 1
        fi
    done
)
