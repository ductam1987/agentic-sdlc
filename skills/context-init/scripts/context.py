#!/usr/bin/env python3
"""context.py — deterministic helpers for the project context files (`context-init` skill).

  context.py check   [--root DIR] [--forbid WORD ...]  six memory-bank files, size budgets, nothing secret or machine-specific
  context.py exclude [--root DIR] [PATH ...]           keep the files local through .git/info/exclude (no tracked file changes)
  context.py backup  [--root DIR] PATH ...             move existing files into <git-dir>/agentic-backup/<stamp>/

Nothing here writes outside the project: no global git config, no agent settings, no network.
Exit codes: 0 ok · 1 check failed · 2 usage
"""

from __future__ import annotations

import argparse
import datetime as dt
import pathlib
import re
import shutil
import subprocess
import sys

MEMORY_DIR = "memory-bank"
# file -> budget in KB (1 KB = 1024 bytes). Small enough that an agent can read all six at every task start.
BUDGETS_KB = {
    "projectbrief.md": 3,
    "productContext.md": 4,
    "systemPatterns.md": 8,
    "techContext.md": 4,
    "activeContext.md": 6,
    "progress.md": 6,
}
TOTAL_KB = 30
INSTRUCTION_FILES = ("CLAUDE.md", "AGENTS.md", "GEMINI.md")
EXCLUDE_MARK = "# agentic-sdlc: project context kept local"
LEGACY_EXCLUDE_MARK = "# android-agentic-sdlc: project context kept local"  # before the rename

# These files are loaded into every session and may be committed, so a credential in them leaks twice.
SECRET_ASSIGNMENT_RE = re.compile(
    r"(?i)\b([\w.-]*(?:password|passwd|pwd|secret|token|api[_-]?key|private[_-]?key)[\w.-]*)\s*[:=]\s*[\"'`]?"
    r"([^\s\"'`<>{}$]{6,})"
)
SECRET_LITERAL_RES = (
    ("private key block", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("AWS access key id", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("GitHub token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}")),
    ("Slack token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}")),
    ("JWT", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.")),
)
HOME_PATH_RE = re.compile(r"(?:/Users/|/home/)[^/\s`\"')]+/|[A-Za-z]:\\Users\\")
PLACEHOLDER_RE = re.compile(r"\{\{[^}]*\}\}")


def git(root: pathlib.Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)


def looks_like_a_value(value: str) -> bool:
    """Prose after `token:` is not a credential; a mixed letters-and-digits/symbols word probably is."""
    return bool(re.search(r"[A-Za-z]", value)) and bool(re.search(r"[^A-Za-z]", value.strip(".,;:")))


def scan_line(line: str, forbidden: list[str]) -> list[str]:
    """Findings for one line. Never returns the secret value itself."""
    found = []
    for label, pattern in SECRET_LITERAL_RES:
        if pattern.search(line):
            found.append(f"looks like a {label}")
    for match in SECRET_ASSIGNMENT_RE.finditer(line):
        if looks_like_a_value(match.group(2)):
            found.append(f"value assigned to `{match.group(1)}`")
    if HOME_PATH_RE.search(line):
        found.append("absolute home path (use a path relative to the repo, or `~`)")
    if PLACEHOLDER_RE.search(line):
        found.append("template placeholder left in")
    lowered = line.lower()
    found.extend(f"forbidden word `{w}`" for w in forbidden if w.lower() in lowered)
    return found


def cmd_check(root: pathlib.Path, forbidden: list[str]) -> int:
    bank = root / MEMORY_DIR
    failed = False
    total = 0
    print(f"{'FILE':<20} {'BYTES':>8} {'BUDGET':>8}  STATUS")
    for name, kb in BUDGETS_KB.items():
        path, limit = bank / name, kb * 1024
        if not path.is_file():
            print(f"{name:<20} {'-':>8} {limit:>8}  MISSING")
            failed = True
            continue
        size = path.stat().st_size
        total += size
        over = size > limit
        failed |= over
        print(f"{name:<20} {size:>8} {limit:>8}  {'OVER' if over else 'ok'}")
    total_over = total >= TOTAL_KB * 1024
    failed |= total_over
    print(f"{'TOTAL':<20} {total:>8} {TOTAL_KB * 1024:>8}  {'OVER' if total_over else 'ok'}")

    if bank.is_dir():
        extra = sorted(p.name for p in bank.iterdir() if p.name not in BUDGETS_KB and p.name != ".DS_Store")
        if extra:
            print(f"WARNING: extra files in {MEMORY_DIR}/ (only the six are read): {', '.join(extra)}")

    scanned = [root / name for name in INSTRUCTION_FILES] + [bank / name for name in BUDGETS_KB]
    for path in scanned:
        if not path.is_file():
            continue
        for number, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            for finding in scan_line(line, forbidden):
                print(f"FAIL {path.relative_to(root)}:{number}: {finding}")
                failed = True

    print("project context: " + ("FAIL" if failed else "PASS"))
    return 1 if failed else 0


def cmd_exclude(root: pathlib.Path, paths: list[str]) -> int:
    if git(root, "rev-parse", "--is-inside-work-tree").returncode != 0:
        print(f"{root} is not a git work tree; nothing to exclude.")
        return 0
    if not paths:
        paths = [MEMORY_DIR] + [name for name in INSTRUCTION_FILES if (root / name).exists()]
    exclude = root / git(root, "rev-parse", "--git-path", "info/exclude").stdout.strip()
    exclude.parent.mkdir(parents=True, exist_ok=True)
    current = exclude.read_text(encoding="utf-8") if exclude.exists() else ""

    added, tracked = [], []
    for raw in paths:
        rel = raw.strip().lstrip("/")
        if not rel or ".." in pathlib.PurePosixPath(rel).parts:
            print(f"skipped (not a path inside the project): {raw}")
            continue
        already_tracked = git(root, "ls-files", "--", rel.rstrip("/")).stdout.splitlines()
        if already_tracked:  # an ignore rule would not hide it, so do not pretend to
            tracked.extend(already_tracked)
        elif any(git(root, "check-ignore", "-q", probe).returncode == 0
                 for probe in (rel.rstrip("/"), rel.rstrip("/") + "/x")):  # "/x": a `dir/` rule, folder not made yet
            print(f"already ignored: {rel}")
        else:
            # No trailing slash: `/memory-bank/` matches only a real folder, not the symlink a worktree gets.
            added.append("/" + rel.rstrip("/"))
    if added:
        with open(exclude, "a", encoding="utf-8") as handle:
            if current and not current.endswith("\n"):
                handle.write("\n")
            if EXCLUDE_MARK not in current and LEGACY_EXCLUDE_MARK not in current:
                handle.write(EXCLUDE_MARK + "\n")
            handle.write("\n".join(added) + "\n")
        print(f"added to {exclude.relative_to(root) if exclude.is_relative_to(root) else exclude}: {', '.join(added)}")
    if tracked:
        print("WARNING: already tracked, so the ignore rule does not hide them:")
        print("".join(f"    {name}\n" for name in tracked), end="")
        print("    Untracking is the user's decision: git rm --cached -r -- <path>  (files stay on disk)")
    return 0


def cmd_backup(root: pathlib.Path, paths: list[str]) -> int:
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    git_dir = git(root, "rev-parse", "--absolute-git-dir")
    # Inside the git dir a backup can never be staged or show up in `git status`.
    base = pathlib.Path(git_dir.stdout.strip()) / "agentic-backup" if git_dir.returncode == 0 else root / ".agentic-backup"
    for raw in paths:
        path = root / raw
        # Resolve only the folder: a symlink (CLAUDE.md -> AGENTS.md) is moved itself, never its target.
        src = path.parent.resolve() / path.name
        if path.name in ("", ".", "..") or root not in src.parents:
            print(f"skipped (outside the project): {raw}")
            continue
        if not (src.exists() or src.is_symlink()):
            print(f"skipped (does not exist): {raw}")
            continue
        dst = base / stamp / src.relative_to(root)
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), str(dst))
        print(f"moved {src.relative_to(root)} -> {dst}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("check", "exclude", "backup"):
        p = sub.add_parser(name)
        p.add_argument("--root", default=".")
        if name == "check":
            p.add_argument("--forbid", action="append", default=[], metavar="WORD",
                           help="fail when this word appears (e.g. a client or internal code name)")
        else:
            p.add_argument("paths", nargs="+" if name == "backup" else "*")
    args = parser.parse_args()
    root = pathlib.Path(args.root).resolve()
    if not root.is_dir():
        parser.error(f"not a directory: {root}")
    if args.command == "check":
        return cmd_check(root, args.forbid)
    if args.command == "exclude":
        return cmd_exclude(root, args.paths)
    return cmd_backup(root, args.paths)


if __name__ == "__main__":
    sys.exit(main())
