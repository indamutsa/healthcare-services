#!/usr/bin/env bash
exec python3 - 3<&0 <<'PY'
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

with os.fdopen(3) as stream:
    event = json.load(stream)

file_path = event.get("tool_input", {}).get("file_path")
if not file_path:
    sys.exit(0)

path = Path(event.get("cwd") or os.getcwd()) / Path(file_path).expanduser()
if path.suffix == ".py":
    if shutil.which("ruff"):
        command = ["ruff", "check", "--select", "E9,F63,F7,F82", "--", str(path)]
    else:
        command = [sys.executable, "-m", "py_compile", str(path)]
elif path.suffix == ".sh":
    command = ["bash", "-n", "--", str(path)]
elif path.suffix in {".yml", ".yaml"}:
    if importlib.util.find_spec("yaml"):
        command = [
            sys.executable, "-c",
            "import sys, yaml; from pathlib import Path; "
            "list(yaml.compose_all(Path(sys.argv[1]).read_text(encoding='utf-8'), Loader=yaml.SafeLoader))",
            str(path),
        ]
    elif shutil.which("ruby"):
        command = ["ruby", "-rpsych", "-e", "Psych.parse_stream(File.read(ARGV.fetch(0)))", "--", str(path)]
    else:
        print("YAML check needs PyYAML or Ruby with Psych.", file=sys.stderr)
        sys.exit(2)
else:
    sys.exit(0)

try:
    result = subprocess.run(command, stdout=sys.stderr, check=False)
except OSError as error:
    print(f"Could not check {path.name}: {error}", file=sys.stderr)
    sys.exit(2)
if result.returncode:
    print(f"Check failed for {path.name}. Correct the issue and check again.", file=sys.stderr)
    sys.exit(2)
PY
