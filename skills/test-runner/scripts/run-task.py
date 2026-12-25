#!/usr/bin/env python3
"""run-task.py — run a project command from `.agentic/project.json` and report only what matters.

  run-task.py build | unit_test | lint | e2e [--target NAME] [--tail N] [--timeout SECONDS] [-- extra args]
  run-task.py targets [FILE ...]
  run-task.py size [FILE ...]

Works for any stack (Gradle, npm, pytest, go, mvn, xcodebuild ...): the command is whatever `tasks.<name>`
says. The full output goes to `.agentic/runs/<task>-<stamp>.log`; the agent sees one summary line, plus the
last lines when the command fails. `build` falls back to the older key `tasks.assemble`.

A project that holds several platforms lists them under `targets`, each {"name", "path", "stack", "tasks"}.
`--target NAME` runs that target's command inside its folder; it never borrows a command from the top level
or from another target. `targets` prints every target with its stack and the files it owns: the files named,
or the changed and untracked files when none are named (agent and plan folders left out). The deepest
matching folder owns a file. A target may list `also_verify: ["<target>", ...]`: code it owns runs on those
targets too (a shared module), so `targets` prints them when that target owns changed files.

`size` counts the changed files and changed lines (added + deleted; every line of an untracked file) the flow
size limits apply to. Files matching one glob under `size_groups` (one string catalog per language) count as
one file, and only the largest member's lines count. `*` in a glob also crosses folders.

The configured command is first shown to the installed guard hook. If the guard would deny it or ask about it
(commit, push, secret file, download piped into a shell ...), it is not run here.

Exit codes: 0 passed · 1 command failed · 2 usage / task not configured · 3 refused by the guard · 4 timed out
"""

from __future__ import annotations

import argparse
import datetime as dt
import fnmatch
import json
import os
import pathlib
import re
import shlex
import signal
import subprocess
import sys
import time

PROJECT_CONFIG = ".agentic/project.json"
TASKS = ("build", "unit_test", "lint", "e2e")
LIST_TARGETS = "targets"
SIZE = "size"
DEFAULT_STACK = "android"
TARGET_NAME_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*")  # the name becomes part of a log file name
# Agent and workflow files belong to no platform; they are left out of the changed-file listing.
TOOLING_PREFIXES = (".agentic/", ".claude/", ".agents/", ".cursor/", ".codex/", ".gemini/", ".maestro/", "plans/", "memory-bank/")
FALLBACK_KEYS = {"build": ("build", "assemble")}
GUARD = pathlib.Path(__file__).resolve().parents[3] / "hooks" / "scripts" / "pre-tool-guard.py"


def project_root() -> pathlib.Path:
    return pathlib.Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()).resolve()


def load_config(root: pathlib.Path) -> dict:
    try:
        data = json.loads((root / PROJECT_CONFIG).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def project_stack(config: dict) -> str:
    stack = config.get("stack")
    return stack.strip() if isinstance(stack, str) and stack.strip() else DEFAULT_STACK


def load_targets(root: pathlib.Path, config: dict) -> tuple[list[dict], list[str]]:
    """(usable targets, one line per skipped entry). A target without `stack` takes the top-level one."""
    entries = config.get("targets")
    targets: list[dict] = []
    problems: list[str] = []
    for index, entry in enumerate(entries if isinstance(entries, list) else [], start=1):
        name = entry.get("name") if isinstance(entry, dict) else None
        path = entry.get("path") if isinstance(entry, dict) else None
        if not (isinstance(name, str) and TARGET_NAME_RE.fullmatch(name) and isinstance(path, str) and path.strip()):
            problems.append(f"skipped targets[{index}]: needs a `name` (letters, digits, `_`, `.`, `-`) and a `path`")
            continue
        if any(t["name"] == name for t in targets):
            problems.append(f"skipped targets[{index}]: the name `{name}` is already used")
            continue
        folder = (root / path).resolve()
        if folder != root and root not in folder.parents:
            problems.append(f"skipped targets[{index}] `{name}`: `path` points outside the project")
            continue
        stack = entry.get("stack")
        tasks = entry.get("tasks")
        also = entry.get("also_verify", [])
        if not (isinstance(also, list) and all(isinstance(a, str) for a in also)):
            problems.append(f"target `{name}`: `also_verify` must be a list of target names")
            also = []
        targets.append({
            "name": name,
            "also_verify": also,
            "path": folder.relative_to(root).as_posix(),  # "." for the project root
            "stack": stack.strip() if isinstance(stack, str) and stack.strip() else project_stack(config),
            "tasks": tasks if isinstance(tasks, dict) else {},
        })
    names = {t["name"] for t in targets}
    for target in targets:
        for unknown in [a for a in target["also_verify"] if a not in names]:
            problems.append(f"target `{target['name']}`: `also_verify` names no target `{unknown}`")
        target["also_verify"] = [a for a in target["also_verify"] if a in names and a != target["name"]]
    return targets, problems


def configured_command(tasks: object, task: str) -> str:
    for key in FALLBACK_KEYS.get(task, (task,)):
        value = tasks.get(key) if isinstance(tasks, dict) else None
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ""


def changed_files(root: pathlib.Path) -> list[str]:
    """Changed and untracked files relative to `root`; empty outside a repository."""
    found: list[str] = []
    for cmd in (["git", "diff", "--name-only", "--relative", "HEAD"], ["git", "ls-files", "--others", "--exclude-standard"]):
        try:
            proc = subprocess.run(cmd, cwd=root, capture_output=True, text=True)
        except OSError:
            return []
        if proc.returncode == 0:  # `git diff HEAD` fails before the first commit; untracked files still count
            found += [line for line in proc.stdout.splitlines()
                      if line and line not in found and not line.startswith(TOOLING_PREFIXES)]
    return found


def owner(targets: list[dict], rel_file: str) -> dict | None:
    """The target whose folder holds the file; the deepest folder wins."""
    holding = [t for t in targets if t["path"] == "." or rel_file == t["path"] or rel_file.startswith(t["path"] + "/")]
    return max(holding, key=lambda t: 0 if t["path"] == "." else len(t["path"]), default=None)


def describe_files(files: list[str], limit: int = 8) -> str:
    if not files:
        return "0 files"
    more = f", +{len(files) - limit} more" if len(files) > limit else ""
    return f"{len(files)} file{'s' if len(files) != 1 else ''}: {', '.join(files[:limit])}{more}"


def list_targets(root: pathlib.Path, config: dict, named: list[str]) -> int:
    targets, problems = load_targets(root, config)
    files = []
    for name in named or changed_files(root):
        path = pathlib.Path(name)
        if path.is_absolute():
            try:
                path = path.resolve().relative_to(root)
            except ValueError:
                pass
        files.append(path.as_posix())
    if not targets:
        print(f"default · stack {project_stack(config)} · path ./ · {describe_files(files)}"
              f" (no `targets` in {PROJECT_CONFIG}: one stack for the whole project)")
    owned: dict[str, list[str]] = {t["name"]: [] for t in targets}
    orphans: list[str] = []
    for rel_file in files if targets else []:
        target = owner(targets, rel_file)
        (owned[target["name"]] if target else orphans).append(rel_file)
    for target in targets:
        also = target["also_verify"] if owned[target["name"]] else []
        print(f"{target['name']} · stack {target['stack']} · path {target['path']}/ · {describe_files(owned[target['name']])}"
              + (f" · also verify: {', '.join(also)}" if also else ""))
    if orphans:
        print(f"(no target) · {describe_files(orphans)}")
    for problem in problems:
        print(f"run-task: {problem}")
    return 0


def changed_lines(root: pathlib.Path) -> dict[str, int] | None:
    """{file: added + deleted lines} for changed files, every line for untracked ones; None outside a repository."""
    try:
        inside = subprocess.run(["git", "rev-parse", "--is-inside-work-tree"], cwd=root, capture_output=True, text=True)
        diff = subprocess.run(["git", "diff", "--numstat", "--relative", "HEAD"], cwd=root, capture_output=True, text=True)
    except OSError:
        return None
    if inside.returncode != 0:
        return None
    sizes: dict[str, int] = {}
    for line in diff.stdout.splitlines() if diff.returncode == 0 else []:
        added, deleted, name = line.split("\t", 2)
        sizes[name] = sum(int(n) for n in (added, deleted) if n.isdigit())  # a binary file shows "-"
    for name in changed_files(root):
        if name not in sizes:
            try:
                sizes[name] = len((root / name).read_text(encoding="utf-8", errors="replace").splitlines())
            except OSError:
                sizes[name] = 0
    return {name: count for name, count in sizes.items() if not name.startswith(TOOLING_PREFIXES)}


def report_size(root: pathlib.Path, config: dict, named: list[str]) -> int:
    sizes = changed_lines(root)
    if sizes is None:
        print(f"run-task: {root} is not a git work tree; `size` counts the changes since the last commit.")
        return 2
    if named:
        wanted = {pathlib.Path(n).resolve().relative_to(root).as_posix() if pathlib.Path(n).is_absolute() else
                  pathlib.PurePosixPath(n).as_posix() for n in named}
        sizes = {name: count for name, count in sizes.items() if name in wanted}
    globs = [g for g in config.get("size_groups") or [] if isinstance(g, str) and g.strip()] \
        if isinstance(config.get("size_groups"), list) else []
    groups: dict[str, list[str]] = {}
    files, lines = 0, 0
    for name, count in sizes.items():
        glob = next((g for g in globs if fnmatch.fnmatchcase(name, g)), None)
        if glob is None:
            files, lines = files + 1, lines + count
        else:
            groups.setdefault(glob, []).append(name)
    notes = []
    for glob, members in groups.items():
        largest = max(members, key=lambda m: sizes[m])
        files, lines = files + 1, lines + sizes[largest]
        if len(members) > 1:
            notes.append(f"group `{glob}` · {len(members)} files count as 1 · {sizes[largest]} lines (largest: {largest})")
    plural = lambda n, word: f"{n} {word}{'' if n == 1 else 's'}"
    before = f" ({plural(len(sizes), 'file')}, {plural(sum(sizes.values()), 'line')} before size_groups)" if notes else ""
    print(f"size · {plural(files, 'file')} · {plural(lines, 'line')}{before}")
    print("\n".join(notes), end="\n" if notes else "")
    return 0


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
    """SIGTERM to the command's whole process group, SIGKILL to whatever is left after `grace` seconds.
    macOS answers EPERM, not ESRCH, for a group that holds only exited processes: both mean it is gone."""
    if not hasattr(os, "killpg"):  # Windows: no process groups here
        proc.kill()
        proc.wait()
        return
    try:
        os.killpg(proc.pid, signal.SIGTERM)
    except (ProcessLookupError, PermissionError):
        pass
    deadline = time.monotonic() + grace
    while time.monotonic() < deadline:
        proc.poll()  # reap the shell so it does not linger as a zombie member of the group
        try:
            os.killpg(proc.pid, 0)
        except (ProcessLookupError, PermissionError):
            break
        time.sleep(0.1)
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass
    proc.wait()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("task", choices=(*TASKS, LIST_TARGETS, SIZE))
    parser.add_argument("--target", help=f"name of an entry under `targets` in {PROJECT_CONFIG}; its command runs in its folder")
    parser.add_argument("--tail", type=int, default=40, help="lines of output shown when the command fails (default 40)")
    parser.add_argument("--timeout", type=int, default=1800, help="seconds before the command is stopped (default 1800)")
    parser.add_argument("extra", nargs="*", help="after `--`: arguments appended to the configured command; "
                                                         "for `targets` and `size`: the files to look at")
    args = parser.parse_args()

    root = project_root()
    config = load_config(root)
    if args.task == LIST_TARGETS:
        return list_targets(root, config, args.extra)
    if args.task == SIZE:
        return report_size(root, config, args.extra)

    targets, _ = load_targets(root, config)
    names = ", ".join(t["name"] for t in targets)
    label, cwd = args.task, root
    if args.target:
        target = next((t for t in targets if t["name"] == args.target), None)
        if target is None:
            print(f"run-task: no target named `{args.target}` in {PROJECT_CONFIG} (configured: {names or 'none'}). "
                  f"`run-task.py targets` lists them with any entry that was skipped.")
            return 2
        command = configured_command(target["tasks"], args.task)
        label, cwd = f"{target['name']}:{args.task}", root / target["path"]
        if not cwd.is_dir():
            print(f"run-task: the folder of target `{target['name']}` does not exist: {target['path']}/")
            return 2
        if not command:
            print(f"run-task: `tasks.{args.task}` is empty for target `{target['name']}` in {PROJECT_CONFIG}. "
                  f"Ask the user for the command; do not guess one or borrow another target's.")
            return 2
    else:
        command = configured_command(config.get("tasks"), args.task)
        if not command and targets:
            print(f"run-task: `tasks.{args.task}` is empty at the top level of {PROJECT_CONFIG}. This project has targets "
                  f"({names}): pass --target <name>. `run-task.py targets` shows which target owns the changed files.")
            return 2
        if not command:
            print(f"run-task: `tasks.{args.task}` is empty in {PROJECT_CONFIG}. Ask the user for the command; do not guess one.")
            return 2
    if args.extra:
        command += " " + " ".join(shlex.quote(a) for a in args.extra)

    objection = guard_objection(root, command)
    if objection:
        print(f"run-task: not running `tasks.{args.task}`{f' of target `{args.target}`' if args.target else ''}: {objection}")
        return 3

    log_dir = root / ".agentic" / "runs"
    log_dir.mkdir(parents=True, exist_ok=True)
    ignore = log_dir / ".gitignore"
    if not ignore.exists():  # build logs can hold tokens and paths: never committable, installer or not
        ignore.write_text("# run-task.py logs — never commit.\n*\n", encoding="utf-8")
    log = log_dir / f"{label.replace(':', '-')}-{dt.datetime.now().strftime('%Y%m%d-%H%M%S')}.log"
    started = time.monotonic()
    timed_out = False
    with open(log, "w", encoding="utf-8") as handle:
        handle.write(f"$ {command}\n")
        handle.flush()
        # Own session = own process group, so a timeout stops the whole command tree, not just /bin/sh.
        proc = subprocess.Popen(command, shell=True, cwd=cwd, stdout=handle, stderr=subprocess.STDOUT,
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
        print(f"PASS {label} ({seconds:.0f}s) · log: {rel_log}")
        return 0
    reason = f"timed out after {args.timeout}s" if timed_out else f"exit {code}"
    print(f"FAIL {label} ({reason}, {seconds:.0f}s) · log: {rel_log}")
    lines = log.read_text(encoding="utf-8", errors="replace").splitlines()[1:]
    if args.tail > 0 and lines:
        print(f"--- last {min(args.tail, len(lines))} of {len(lines)} lines ---")
        print("\n".join(lines[-args.tail:]))
    return 4 if timed_out else 1


if __name__ == "__main__":
    sys.exit(main())
