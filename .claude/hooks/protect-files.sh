#!/usr/bin/env bash
exec python3 - 3<&0 <<'PY'
import json
import os
from pathlib import Path
import sys

with os.fdopen(3) as stream:
    event = json.load(stream)

tool_input = event.get("tool_input", {})
file_path = tool_input.get("file_path")
if not file_path:
    sys.exit(0)

cwd = Path(event.get("cwd") or os.getcwd())
root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or cwd).resolve()
requested = Path(os.path.abspath(cwd / Path(file_path).expanduser()))
archives = (root / "archive", root / ".github" / "workflows-archive")


def block(reason):
    print(f"Edit blocked: {reason}", file=sys.stderr)
    sys.exit(2)


for path in (requested, requested.resolve()):
    name = path.name
    if name == ".env" or (name.startswith(".env.") and name != ".env.template"):
        block("use .env.template for shared configuration.")
    if path.suffix in {".pem", ".key"}:
        block("key files must stay outside the edit workflow.")
    if any(folder in path.parents or folder == path for folder in archives):
        block("archived paths are read-only.")
PY
