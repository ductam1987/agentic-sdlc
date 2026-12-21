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
import signal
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
    # A guard that crashed has not checked the command: refuse rather than read its silence as "no objection".
    if proc.returncode != 0:
        detail = (proc.stderr.strip().splitlines() or [""])[-1]
        return f"the guard failed (exit {proc.returncode}){': ' + detail if detail else ''}"
    if not proc.stdout.strip():
        return ""
    try:
        return str(json.loads(proc.stdout)["hookSpecificOutput"]["permissionDecisionReason"])
    except (ValueError, KeyError, TypeError):
        return "the guard failed: it returned an unreadable answer"


def stop_process_group(proc: subprocess.Popen, grace: float = 5.0) -> None:
    """SIGTERM to the command's whole process group, SIGKILL to whatever is left after `grace` seconds."""
    if not hasattr(os, "killpg"):  # Windows: no process groups here
        proc.kill()
        proc.wait()
        return
    try:
        os.killpg(proc.pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    deadline = time.monotonic() + grace
    while time.monotonic() < deadline:
        proc.poll()  # reap the shell so it does not linger as a zombie member of the group
        try:
            os.killpg(proc.pid, 0)
        except ProcessLookupError:
            break
        time.sleep(0.1)
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    proc.wait()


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
    ignore = log_dir / ".gitignore"
    if not ignore.exists():  # build logs can hold tokens and paths: never committable, installer or not
        ignore.write_text("# run-task.py logs — never commit.\n*\n", encoding="utf-8")
    log = log_dir / f"{args.task}-{dt.datetime.now().strftime('%Y%m%d-%H%M%S')}.log"
    started = time.monotonic()
    timed_out = False
    with open(log, "w", encoding="utf-8") as handle:
        handle.write(f"$ {command}\n")
        handle.flush()
        # Own session = own process group, so a timeout stops the whole command tree, not just /bin/sh.
        proc = subprocess.Popen(command, shell=True, cwd=root, stdout=handle, stderr=subprocess.STDOUT,
                                start_new_session=True)
        try:
            code = proc.wait(timeout=args.timeout)
        except subprocess.TimeoutExpired:
            stop_process_group(proc)
            code, timed_out = 4, True
        except KeyboardInterrupt:  # the new session no longer receives the terminal's Ctrl+C itself
            stop_process_group(proc)
            raise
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
