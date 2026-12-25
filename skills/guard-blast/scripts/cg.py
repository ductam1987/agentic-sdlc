#!/usr/bin/env python3
"""cg.py — the only way agents use CodeGraph (call graph for blast-radius analysis).

  cg.py index                                   build or refresh the local index
  cg.py impact <symbol> [--file F] [--depth N]  what is affected by changing a symbol
  cg.py callers <symbol> [--file F]             direct callers
  cg.py affected [files...]                     test files affected (default: uncommitted + untracked files)
  cg.py find <name or words> [--kind K] [--limit N]   existing symbols, to reuse one before adding a duplicate

Why a wrapper: the raw tool can print file contents (`node`, `explore`), edit agent configs (`install`),
send telemetry and download binaries. This runs one pinned version with those off and prints only
names, paths and line numbers.

Exit codes: 0 ok · 1 no usable result · 2 usage / no index · 3 CodeGraph unavailable (continue with grep)
"""

from __future__ import annotations

import argparse
import json
import os
import pathlib
import shutil
import subprocess
import sys

PINNED_VERSION = "1.6.4"
PACKAGE = "@colbymchenry/codegraph"
EXIT_NO_RESULT, EXIT_USAGE, EXIT_UNAVAILABLE = 1, 2, 3
OFFLINE_ENV = {
    "CODEGRAPH_TELEMETRY": "0",
    "DO_NOT_TRACK": "1",
    "CODEGRAPH_NO_UPDATE_CHECK": "1",
    "CODEGRAPH_NO_DAEMON": "1",  # no background watcher: every query syncs explicitly
    "CODEGRAPH_NO_DOWNLOAD": "1",  # the npm launcher would otherwise fetch a binary from GitHub
}
# Agent tooling and worktree copies are not part of the app.
SKIPPED_PREFIXES = (".claude/", ".agents/", ".worktrees/", ".maestro/")
NOT_A_SYMBOL = {"file", "import", "export", "module", "namespace", "package"}
HINT = f"Continue with grep. (Install: npm install -g {PACKAGE}@{PINNED_VERSION})"


def fail(code: int, message: str) -> None:
    print(f"cg: {message}", file=sys.stderr)
    sys.exit(code)


def git_lines(root: str, *args: str) -> list[str]:
    proc = subprocess.run(["git", "-C", root, *args, "-z"], capture_output=True, text=True)
    return [p for p in proc.stdout.split("\0") if p] if proc.returncode == 0 else []


class CodeGraph:
    def __init__(self) -> None:
        # `~/.local/node/bin` is often missing from the non-interactive PATH agents run with.
        fallback = os.path.expanduser("~/.local/node/bin/codegraph")
        binary = os.environ.get("CODEGRAPH_BIN") or shutil.which("codegraph") or fallback
        if not os.path.isfile(binary):
            fail(EXIT_UNAVAILABLE, f"CodeGraph is not installed. {HINT}")
        top = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
        if top.returncode != 0:
            fail(EXIT_UNAVAILABLE, "not inside a git repository. Continue with grep.")
        self.binary = binary
        self.root = top.stdout.strip()
        path = os.environ.get("PATH", "") + os.pathsep + os.path.dirname(os.path.abspath(binary))  # for `env node`
        self.env = {**os.environ, **OFFLINE_ENV, "PATH": path}
        version = self.run("--version").stdout.strip()
        if version != PINNED_VERSION:
            fail(EXIT_UNAVAILABLE, f"found CodeGraph '{version}', only {PINNED_VERSION} has been reviewed. {HINT}")

    def run(self, *args: str) -> subprocess.CompletedProcess:
        try:
            return subprocess.run(
                [self.binary, *args], cwd=self.root, env=self.env, capture_output=True, text=True, timeout=600
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            fail(EXIT_UNAVAILABLE, f"could not run CodeGraph ({exc}). Continue with grep.")

    @property
    def indexed(self) -> bool:
        return (pathlib.Path(self.root) / ".codegraph" / "codegraph.db").is_file()

    def refresh(self) -> None:
        # --local-only keeps .codegraph/ out of git without touching the project's own files
        proc = self.run("sync") if self.indexed else self.run("init", "--local-only", "--yes")
        if proc.returncode != 0:
            fail(EXIT_UNAVAILABLE, f"indexing failed. Continue with grep.\n{(proc.stderr or proc.stdout)[-1500:]}")

    def query(self, *args: str, shape: type = dict):
        if not self.indexed:
            fail(EXIT_USAGE, "no index. Run `cg.py index` first.")
        self.refresh()
        proc = self.run(*args, "--json", "--path", self.root)
        try:
            data = json.loads(proc.stdout)
        except ValueError:
            data = None
        if proc.returncode != 0 or not isinstance(data, shape):
            fail(EXIT_NO_RESULT, f"{proc.stdout.strip()[:200] or 'no usable result'} — fall back to grep.")
        return data


def format_rows(rows: list) -> list[str]:
    """Name, kind and location only — never source text, whatever the tool returns."""
    lines = []
    for row in rows:
        path = str(row.get("filePath", ""))
        if path.startswith(SKIPPED_PREFIXES):
            continue
        links = ",".join(row.get("relationships") or [])
        lines.append(f"{row.get('name')}  [{row.get('kind')}]  {path}:{row.get('startLine')}  {links}".rstrip())
    return lines


def format_found(rows: list) -> list[str]:
    """Search hits as name, kind, location and signature. Files, imports and agent tooling are left out."""
    lines = []
    for row in rows:
        node = row.get("node") if isinstance(row, dict) else None
        if not isinstance(node, dict) or node.get("kind") in NOT_A_SYMBOL:
            continue
        path = str(node.get("filePath", ""))
        if path.startswith(SKIPPED_PREFIXES):
            continue
        signature = str(node.get("signature") or "").splitlines()[0:1]
        lines.append(f"{node.get('name')}  [{node.get('kind')}]  {path}:{node.get('startLine')}  {''.join(signature)}".rstrip())
    return lines


def print_symbol_result(data: dict, key: str) -> None:
    lines = format_rows(data.get(key) or [])
    if data.get("ambiguous"):
        print("NOTE: several definitions share this name and are merged; pass --file to narrow.")
    print("\n".join(lines) if lines else "No results — not proof of no impact. Search the text (XML, DI, navigation).")
    if data.get("truncated"):
        print("NOTE: result list truncated.")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="command", required=True)
    sub.add_parser("index")
    for name in ("impact", "callers"):
        p = sub.add_parser(name)
        p.add_argument("symbol")
        p.add_argument("--file")
        if name == "impact":
            p.add_argument("--depth", type=int, default=3)
    sub.add_parser("affected").add_argument("files", nargs="*")
    p = sub.add_parser("find")
    p.add_argument("search")
    p.add_argument("--kind")
    p.add_argument("--limit", type=int, default=15)
    opts = ap.parse_args()

    cg = CodeGraph()
    if opts.command == "index":
        cg.refresh()
        print("cg: index ready")
        return

    if opts.command == "affected":
        files = opts.files or sorted(
            set(git_lines(cg.root, "diff", "--name-only", "HEAD"))
            | set(git_lines(cg.root, "ls-files", "--others", "--exclude-standard"))
        )
        files = [f for f in files if not f.startswith(SKIPPED_PREFIXES + ("-",))]
        if not files:
            print("No changed files.")
            return
        tests = cg.query("affected", *files).get("affectedTests") or []
        print("\n".join(tests) if tests else "No test found — not proof that none is needed.")
        return

    if opts.command == "find":
        args = ["query", opts.search, "--limit", str(opts.limit)] + (["--kind", opts.kind] if opts.kind else [])
        lines = format_found(cg.query(*args, shape=list))
        print("\n".join(lines) if lines else
              "No existing symbol matches — not proof that none exists. Try other words, then search the text.")
        return

    args = [opts.command, opts.symbol]
    if opts.file:
        args += ["--file", opts.file]
    if opts.command == "impact":
        args += ["--depth", str(opts.depth)]
    print_symbol_result(cg.query(*args), "affected" if opts.command == "impact" else "callers")


if __name__ == "__main__":
    main()
