#!/usr/bin/env python3
"""conflicts.py — do other branches or worktrees change the same files as this work?

  conflicts.py [--base BRANCH] [--days N] [--fetch] [FILE ...]

Compares the files of this work with what other people and parallel agents are changing, before the merge
request finds out. The files are the ones named, or else the changed and untracked files plus the files this
branch already committed since the base (agent and plan folders left out).

It reports, one line each:
  - every other local or remote-tracking branch that is ahead of the base and changes one of those files,
    with the result of a trial merge against HEAD (nothing is written to the work tree or the index);
  - every other worktree of this repository with uncommitted changes to one of those files;
  - the base branch, when it changed one of those files after this branch started.

It reads local git data only. A branch nobody pushed, or one not fetched yet, is not seen: pass `--fetch`
to run `git fetch --all --prune` first (network). The trial merge uses committed work; uncommitted edits are
compared by file name only. "No overlap" is not proof that the merge will be clean.

Exit codes: 0 no overlap found · 1 overlap found · 2 usage / not a git repository
"""

from __future__ import annotations

import argparse
import os
import pathlib
import subprocess
import sys
import time

# Agent and workflow files belong to no feature; they are left out of the default file list.
TOOLING_PREFIXES = (".agentic/", ".claude/", ".agents/", ".cursor/", ".codex/", ".gemini/", ".maestro/", "plans/", "memory-bank/")
BASE_CANDIDATES = ("origin/main", "origin/master", "origin/develop", "main", "master", "develop")
MAX_BRANCHES = 200


def git(root: str, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", root, *args], capture_output=True, text=True)


def lines(root: str, *args: str) -> list[str]:
    proc = git(root, *args)
    return [line for line in proc.stdout.splitlines() if line] if proc.returncode == 0 else []


def exists(root: str, ref: str) -> bool:
    return git(root, "rev-parse", "--verify", "--quiet", ref + "^{commit}").returncode == 0


def find_base(root: str, wanted: str | None) -> str:
    if wanted:
        return wanted if exists(root, wanted) else ""
    head = git(root, "symbolic-ref", "--short", "-q", "refs/remotes/origin/HEAD").stdout.strip()
    return next((ref for ref in (head, *BASE_CANDIDATES) if ref and exists(root, ref)), "")


def strip_remote(short: str, remotes: list[str]) -> str:
    return next((short[len(r) + 1:] for r in remotes if short.startswith(r + "/")), short)


def working_files(root: str) -> set[str]:
    """Uncommitted and untracked files of a work tree."""
    return set(lines(root, "diff", "--name-only", "HEAD")) | set(lines(root, "ls-files", "--others", "--exclude-standard"))


def our_files(root: str, base: str, named: list[str]) -> set[str]:
    if named:
        top = pathlib.Path(root).resolve()
        found = set()
        for name in named:
            path = (pathlib.Path.cwd() / name).resolve()
            try:
                found.add(path.relative_to(top).as_posix())
            except ValueError:
                found.add(pathlib.PurePosixPath(name).as_posix())
        return found
    files = working_files(root)
    if base:
        files |= set(lines(root, "diff", "--name-only", f"{base}...HEAD"))
    return {f for f in files if not f.startswith(TOOLING_PREFIXES)}


def trial_merge(root: str, ref: str) -> str:
    """'conflict in a, b', 'clean', or '' when this git cannot tell (older than 2.38)."""
    proc = git(root, "merge-tree", "--write-tree", "--name-only", "--no-messages", "HEAD", ref)
    if proc.returncode == 0:
        return "clean"
    if proc.returncode == 1:
        return "conflict in " + shorten(sorted(set(proc.stdout.splitlines()[1:])))
    return ""


def shorten(files: list[str], limit: int = 6) -> str:
    return ", ".join(files[:limit]) + (f", +{len(files) - limit} more" if len(files) > limit else "")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--base", help="branch this work will merge into (default: origin/HEAD, then main / master / develop)")
    ap.add_argument("--days", type=int, default=60, help="ignore branches whose last commit is older (default 60)")
    ap.add_argument("--fetch", action="store_true", help="run `git fetch --all --prune` first")
    ap.add_argument("files", nargs="*")
    opts = ap.parse_args()

    top = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    if top.returncode != 0:
        print("conflicts: not inside a git repository.")
        return 2
    root = top.stdout.strip()
    if opts.fetch and git(root, "fetch", "--all", "--prune", "--quiet").returncode != 0:
        print("conflicts: `git fetch` failed; comparing with the branches already here.")
    base = find_base(root, opts.base)
    if opts.base and not base:
        print(f"conflicts: no branch or ref named `{opts.base}`.")
        return 2
    files = our_files(root, base, opts.files)
    if not files:
        print("conflicts · 0 files to check (nothing changed, and no file named)")
        return 0

    remotes = lines(root, "remote")
    current = git(root, "symbolic-ref", "--short", "-q", "HEAD").stdout.strip()
    head = git(root, "rev-parse", "HEAD").stdout.strip()
    same_work = {current, strip_remote(base, remotes)} - {""}
    cutoff = time.time() - opts.days * 86400
    seen, branches, old = {head}, [], 0
    refs = lines(root, "for-each-ref", "--sort=-committerdate",
                 "--format=%(refname)%09%(refname:short)%09%(objectname)%09%(committerdate:unix)%09%(committerdate:relative)",
                 "refs/heads", "refs/remotes")
    for row in sorted(refs, key=lambda r: not r.startswith("refs/heads/")):  # a local branch wins over its remote twin
        refname, short, sha, stamp, age = row.split("\t")
        if refname.endswith("/HEAD") or sha in seen or strip_remote(short, remotes) in same_work or short == base:
            continue
        seen.add(sha)
        if int(stamp) < cutoff:
            old += 1
        elif not base or lines(root, "rev-list", "--count", f"{base}..{short}") != ["0"]:
            branches.append((short, age))
    branches = branches[:MAX_BRANCHES]

    found = []
    for short, age in branches:
        changed = set(lines(root, "diff", "--name-only", f"{base or 'HEAD'}...{short}"))
        overlap = sorted(changed & files)
        if overlap:
            merge = trial_merge(root, short)
            found.append(f"branch {short} ({age}) · {len(overlap)} shared file{'s' if len(overlap) != 1 else ''}: "
                         f"{shorten(overlap)}" + (f" · trial merge: {merge}" if merge else ""))

    trees, here = 0, os.path.realpath(root)
    path, branch = "", ""
    for row in lines(root, "worktree", "list", "--porcelain") + ["worktree "]:
        if row.startswith("worktree "):
            if path and os.path.realpath(path) != here and os.path.isdir(path):
                trees += 1
                overlap = sorted(working_files(path) & files)
                if overlap:
                    found.append(f"worktree {os.path.relpath(path, root)} ({branch or 'detached'}) · uncommitted: {shorten(overlap)}")
            path, branch = row[len("worktree "):], ""
        elif row.startswith("branch "):
            branch = row[len("branch refs/heads/"):]

    if base:
        start = git(root, "merge-base", "HEAD", base).stdout.strip()
        moved = sorted(set(lines(root, "diff", "--name-only", start, base)) & files) if start else []
        if moved:
            found.append(f"base {base} · changed since this branch started: {shorten(moved)}")

    skipped = f", {old} older than {opts.days} days skipped" if old else ""
    print(f"conflicts · {len(files)} file{'s' if len(files) != 1 else ''} checked · base {base or 'not found'} · "
          f"{len(branches)} branch{'es' if len(branches) != 1 else ''}{skipped}, {trees} other worktree{'s' if trees != 1 else ''} compared")
    if not found:
        print("No overlap found — not proof of a clean merge: unpushed or unfetched branches are not seen.")
        return 0
    print("\n".join(found))
    return 1


if __name__ == "__main__":
    sys.exit(main())
