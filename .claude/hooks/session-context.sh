#!/usr/bin/env bash
python3 - 3<&0 <<'PY' || printf '%s\n' "Before review, check .claude/docs/definition-of-done.md."
import json
import os
import shutil
import subprocess


def output(args, cwd):
    try:
        result = subprocess.run(args, cwd=cwd, capture_output=True, text=True, timeout=3, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    return result.stdout.strip() if result.returncode == 0 else None


with os.fdopen(3) as stream:
    try:
        event = json.load(stream)
    except ValueError:
        event = {}

root = os.environ.get("CLAUDE_PROJECT_DIR") or event.get("cwd") or os.getcwd()
branch = output(["git", "branch", "--show-current"], root)
if branch == "":
    branch = output(["git", "rev-parse", "--short", "HEAD"], root)
print(f"Git branch: {branch or 'unavailable'}")

if shutil.which("docker"):
    services = output(["docker", "compose", "--profile", "*", "ps", "--status", "running", "--services"], root)
    count = "unavailable" if services is None else len(set(services.splitlines()))
    print(f"Running Compose services: {count}")

print("Before review, check .claude/docs/definition-of-done.md.")
PY
exit 0
