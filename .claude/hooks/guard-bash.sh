#!/usr/bin/env bash
exec python3 - 3<&0 <<'PY'
import json
import os
from pathlib import PurePosixPath
import re
import shlex
import subprocess
import sys


SHELL_TOKEN = re.compile(
    r"(?P<boundary>[;&|()\n]+)|(?P<comment>\#[^\n]*)|"
    r"""(?P<word>(?:'[^']*'|"(?:\\.|[^"\\])*"|\\.|[^ \t\r\n;&|()'"\\])+)"""
)


def command_segments(command):
    segment = []
    for token in SHELL_TOKEN.finditer(command.replace("\\\n", "")):
        if token.lastgroup == "boundary" and segment:
            yield segment
            segment = []
        elif token.lastgroup == "word":
            segment.extend(shlex.split(token.group()))
    if segment:
        yield segment


def subcommand(args, value_options):
    args = iter(args)
    for arg in args:
        if arg in value_options:
            next(args, None)
        elif not arg.startswith("-"):
            return arg, list(args)
    return "", []


def flags_and_operands(args):
    flags = set()
    operands = []
    after_options = False
    for arg in args:
        if arg == "--":
            after_options = True
        elif not after_options and arg.startswith("--"):
            flags.add(arg)
        elif not after_options and arg.startswith("-"):
            flags.update(f"-{flag}" for flag in arg[1:])
        else:
            operands.append(arg)
    return flags, operands


def pushes_to_main(args, cwd):
    flags, operands = flags_and_operands(args)
    if not flags.intersection({"--force", "-f"}):
        return False
    refspecs = operands[1:]
    if any(ref.lstrip("+").rsplit(":", 1)[-1] in {"main", "refs/heads/main"} for ref in refspecs):
        return True
    if refspecs:
        return False
    try:
        branch = subprocess.run(
            ["git", "symbolic-ref", "--quiet", "--short", "HEAD"],
            cwd=cwd, capture_output=True, text=True, timeout=2, check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return branch.stdout.strip() == "main"


with os.fdopen(3) as stream:
    event = json.load(stream)

for segment in command_segments(event.get("tool_input", {}).get("command", "")):
    while segment and (
        segment[0] in {"sudo", "command", "env"} or re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", segment[0])
    ):
        segment = segment[1:]
    if not segment:
        continue

    program = PurePosixPath(segment[0]).name
    args = segment[1:]
    reason = None

    if program == "rm":
        flags, operands = flags_and_operands(args)
        if (flags & {"-r", "-R", "--recursive"} and flags & {"-f", "--force"}
                and any(path.startswith("/") and os.path.normpath(path) in {"/", "//", "/*"}
                        for path in operands)):
            reason = "Recursive forced removal of the filesystem root is blocked."
    elif program in {"docker", "docker-compose"}:
        if program == "docker":
            docker_command, args = subcommand(args, {"--context", "-c", "--host", "-H", "--config"})
            if docker_command != "compose":
                continue
        compose_command, args = subcommand(args, {
            "-f", "--file", "-p", "--project-name", "--profile", "--env-file",
            "--project-directory", "--parallel", "--ansi", "--progress",
        })
        flags, _ = flags_and_operands(args)
        if compose_command == "down" and flags & {"-v", "--volumes"}:
            reason = "Compose volume removal must go through an explicit level script."
    elif program == "git":
        git_command, args = subcommand(args, {"-C", "-c", "--git-dir", "--work-tree", "--namespace"})
        if git_command == "reset" and "--hard" in flags_and_operands(args)[0]:
            reason = "Hard Git resets are blocked."
        elif git_command == "push" and pushes_to_main(args, event.get("cwd")):
            reason = "Force pushes to main are blocked."

    if reason:
        print(reason, file=sys.stderr)
        sys.exit(2)
PY
