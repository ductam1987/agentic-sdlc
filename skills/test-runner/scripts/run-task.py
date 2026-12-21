#!/usr/bin/env python3
"""run-task.py — run a project command from `.agentic/project.json` and report only what matters.

  run-task.py build | unit_test | lint | e2e [--tail N] [--timeout SECONDS] [-- extra args]

Works for any stack (Gradle, npm, pytest, go, mvn, xcodebuild ...): the command is whatever `tasks.<name>`
says. The full output goes to `.agentic/runs/<task>-<stamp>.log`; the agent sees one summary line, plus the
last lines when the command fails. `build` falls back to the older key `tasks.assemble`.

The configured command is first shown to the installed guard hook. If the guard would deny it or ask about it
(commit, push, secret file, download piped into a shell ...), it is not run here.

Exit codes: 0 passed · 1 command failed · 2 usage / task not configured · 3 refused by the guard · 4 timed out
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import pathlib
import shlex
import subprocess
import sys
import time

PROJECT_CONFIG = ".agentic/project.json"
TASKS = ("build", "unit_test", "lint", "e2e")
FALLBACK_KEYS = {"build": ("build", "assemble")}
GUARD = pathlib.Path(__file__).resolve().parents[3] / "hooks" / "scripts" / "pre-tool-guard.py"


def project_root() -> pathlib.Path:
    return pathlib.Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()).resolve()


def configured_command(root: pathlib.Path, task: str) -> str:
    try:
        tasks = json.loads((root / PROJECT_CONFIG).read_text(encoding="utf-8")).get("tasks") or {}
    except (OSError, ValueError, AttributeError):
        tasks = {}
    for key in FALLBACK_KEYS.get(task, (task,)):
        value = tasks.get(key) if isinstance(tasks, dict) else None
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ""


def guard_objection(root: pathlib.Path, command: str) -> str:
    """The guard's reason for refusing or asking about `command`, or '' when it has none (or is not installed)."""
    if not GUARD.is_file():
        return ""
    payload = json.dumps({"tool_name": "Bash", "tool_input": {"command": command}})
    proc = subprocess.run([sys.executable, "-I", str(GUARD)], input=payload, capture_output=True, text=True,
                          env={**os.environ, "CLAUDE_PROJECT_DIR": str(root)})
    if not proc.stdout.strip():
        return ""
    try:
        return json.loads(proc.stdout)["hookSpecificOutput"]["permissionDecisionReason"]
    except (ValueError, KeyError):
        return "the guard returned an unreadable answer"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("task", choices=TASKS)
    parser.add_argument("--tail", type=int, default=40, help="lines of output shown when the command fails (default 40)")
    parser.add_argument("--timeout", type=int, default=1800, help="seconds before the command is stopped (default 1800)")
    parser.add_argument("extra", nargs="*", help="after `--`: arguments appended to the configured command")
    args = parser.parse_args()

    root = project_root()
    command = configured_command(root, args.task)
    if not command:
        print(f"run-task: `tasks.{args.task}` is empty in {PROJECT_CONFIG}. Ask the user for the command; do not guess one.")
        return 2
    if args.extra:
        command += " " + " ".join(shlex.quote(a) for a in args.extra)

    objection = guard_objection(root, command)
    if objection:
        print(f"run-task: not running `tasks.{args.task}`: {objection}")
        return 3

    log_dir = root / ".agentic" / "runs"
    log_dir.mkdir(parents=True, exist_ok=True)
    log = log_dir / f"{args.task}-{dt.datetime.now().strftime('%Y%m%d-%H%M%S')}.log"
    started = time.monotonic()
    timed_out = False
    with open(log, "w", encoding="utf-8") as handle:
        handle.write(f"$ {command}\n")
        handle.flush()
        try:
            code = subprocess.run(command, shell=True, cwd=root, stdout=handle, stderr=subprocess.STDOUT,
                                  timeout=args.timeout).returncode
        except subprocess.TimeoutExpired:
            code, timed_out = 4, True
    seconds = time.monotonic() - started
    rel_log = log.relative_to(root)

    if code == 0:
        print(f"PASS {args.task} ({seconds:.0f}s) · log: {rel_log}")
        return 0
    reason = f"timed out after {args.timeout}s" if timed_out else f"exit {code}"
    print(f"FAIL {args.task} ({reason}, {seconds:.0f}s) · log: {rel_log}")
    lines = log.read_text(encoding="utf-8", errors="replace").splitlines()[1:]
    if args.tail > 0 and lines:
        print(f"--- last {min(args.tail, len(lines))} of {len(lines)} lines ---")
        print("\n".join(lines[-args.tail:]))
    return 4 if timed_out else 1


if __name__ == "__main__":
    sys.exit(main())
