#!/usr/bin/env python3
"""scripts/init_worktree.py — Zero-Token Android Worktree Initializer for Parallel Agent Sessions.

Automates the creation of git worktrees under `.worktrees/<TICKET>`, symlinks critical Android
and Agent config files (local.properties, keystore.properties, google-services.json, .agents/, .claude/,
.cursor/, local-only instruction files and memory-bank/),
and enforces `org.gradle.workers.max=2` in `gradle.properties` to prevent Mac RAM exhaustion.
Every link and file it creates is kept out of `git status` through the repository's info/exclude,
so no tracked file changes and the new worktree starts clean.
"""

from __future__ import annotations

import argparse
import pathlib
import re
import subprocess
import sys

EXCLUDE_MARK = "# agentic-sdlc: worktree links and generated files"


def run_cmd(cmd: list[str], check: bool = True, cwd: str | None = None) -> str:
    res = subprocess.run(cmd, capture_output=True, text=True, check=check, cwd=cwd)
    return res.stdout.strip()


def get_repo_root() -> pathlib.Path:
    """The main worktree, also inside a submodule, a --separate-git-dir repo or a linked worktree."""
    try:
        toplevel, git_dir, common_dir = run_cmd(
            ["git", "rev-parse", "--show-toplevel", "--absolute-git-dir", "--git-common-dir"]).splitlines()
    except (subprocess.CalledProcessError, ValueError, OSError) as e:
        sys.exit(f"❌ Error: Not inside a git work tree ({getattr(e, 'stderr', '') or e}).".replace("\n", " "))
    common = pathlib.Path(common_dir).resolve()
    if pathlib.Path(git_dir).resolve() == common:  # already in the main worktree
        return pathlib.Path(toplevel).resolve()
    # A linked worktree: the first `git worktree list` entry is the main one, but for submodules and
    # --separate-git-dir repos git prints the git dir there, so ask that entry for its work tree.
    first = run_cmd(["git", "worktree", "list", "--porcelain"]).splitlines()[0][len("worktree "):]
    res = subprocess.run(["git", "-C", first, "rev-parse", "--show-toplevel", "--absolute-git-dir"],
                         capture_output=True, text=True)
    lines = res.stdout.split("\n")
    if res.returncode == 0 and len(lines) >= 2 and pathlib.Path(lines[1]).resolve() == common:
        return pathlib.Path(lines[0]).resolve()
    sys.exit("❌ Error: cannot find the main checkout of this repository from a linked worktree. "
             "Run this script from the main checkout.")


def exclude_file(repo_root: pathlib.Path) -> pathlib.Path:
    """The repository's info/exclude, shared by all its worktrees (also for submodules and separate git dirs)."""
    return repo_root / run_cmd(["git", "rev-parse", "--git-path", "info/exclude"], cwd=str(repo_root))


def add_excludes(repo_root: pathlib.Path, patterns: list[str]) -> list[str]:
    exclude = exclude_file(repo_root)
    current = exclude.read_text(encoding="utf-8") if exclude.exists() else ""
    new = [p for p in dict.fromkeys(patterns) if p not in current.splitlines()]
    if new:
        exclude.parent.mkdir(parents=True, exist_ok=True)
        with open(exclude, "a", encoding="utf-8") as f:
            if current and not current.endswith("\n"):
                f.write("\n")
            if EXCLUDE_MARK not in current:
                f.write(EXCLUDE_MARK + "\n")
            f.write("\n".join(new) + "\n")
    return new


def ensure_ignored(repo_root: pathlib.Path) -> None:
    """Keeps `.worktrees/` out of git through the local exclude file, so no tracked file changes."""
    if subprocess.run(["git", "check-ignore", "-q", ".worktrees/x"], cwd=repo_root).returncode == 0:
        return
    add_excludes(repo_root, [".worktrees/"])
    print("📝 Added .worktrees/ to the repository's info/exclude")


def exclude_untracked(repo_root: pathlib.Path, worktree_dir: pathlib.Path, rel_paths: list[str]) -> None:
    """Excludes what this script created that would show as untracked. A pattern with a trailing slash
    does not match a symlink, so every pattern names the path itself."""
    if not rel_paths:
        return
    res = subprocess.run(["git", "--literal-pathspecs", "ls-files", "-z", "-o", "--exclude-standard", "--", *rel_paths],
                         cwd=worktree_dir, capture_output=True, text=True)
    shown = [p for p in res.stdout.split("\0") if p]
    added = add_excludes(repo_root, ["/" + re.sub(r"([*?\[\\])", r"\\\1", p) for p in shown])
    if added:
        print(f"   📝 Kept out of git status (info/exclude): {', '.join(added)}")


def ignored_google_services(repo_root: pathlib.Path) -> list[str]:
    """google-services.json files of the main checkout that git does not track, outside build output.
    `--directory` lists an ignored folder (build/, node_modules/) once instead of walking it."""
    found = []
    for extra in (["-i", "--directory"], []):
        res = subprocess.run(["git", "ls-files", "-z", "-o", "--exclude-standard", *extra, "--",
                              ":(glob)**/google-services.json"], cwd=repo_root, capture_output=True, text=True)
        found += [p for p in res.stdout.split("\0") if p.endswith("google-services.json")]
    return sorted(p for p in set(found)
                  if not {"build", ".worktrees"} & set(pathlib.PurePosixPath(p).parts) and p != "google-services.json")


def is_tracked(path: pathlib.Path, worktree_dir: pathlib.Path) -> bool:
    """True for a tracked file, or a folder with at least one tracked file in it."""
    res = subprocess.run(["git", "ls-files", "--", str(path)], cwd=worktree_dir, capture_output=True, text=True)
    return bool(res.stdout.strip())


def symlink_item(src: pathlib.Path, dst: pathlib.Path, repo_root: pathlib.Path, worktree_dir: pathlib.Path) -> bool:
    """Links dst to src; True when the link is in place."""
    if not src.exists() and not src.is_symlink():
        return False
    # Tracked content is already checked out here; replacing it with a link would show up as a change.
    if dst.exists() and not dst.is_symlink() and is_tracked(dst, worktree_dir):
        print(f"   ↪︎ Kept tracked: {dst.relative_to(worktree_dir)}")
        return False
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.is_symlink() or dst.exists():
        if dst.is_dir() and not dst.is_symlink():
            import shutil
            shutil.rmtree(dst)
        else:
            dst.unlink(missing_ok=True)
    try:
        dst.symlink_to(src.resolve(), target_is_directory=src.is_dir())
    except OSError as e:
        sys.exit(f"❌ Could not create the link {dst} -> {src.resolve()} ({e}).\n"
                 "   On Windows, symlinks need Developer Mode (Settings > System > For developers) "
                 "or a terminal run as administrator.")
    try:
        rel_dst = dst.relative_to(repo_root)
    except ValueError:
        rel_dst = dst
    print(f"   🔗 Symlinked: {src.name} -> {rel_dst}")
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description="Zero-Token Android Worktree Initializer for Parallel Agent Sessions")
    parser.add_argument("ticket", help="Ticket identifier (e.g. PAY-101, PROJ-123, BUG-404)")
    parser.add_argument("-b", "--branch", help="Custom branch name (default: feature/<TICKET> or fix/<TICKET>)")
    parser.add_argument("--from-ref", "--from", dest="from_ref", default="HEAD", help="Base commit/branch reference (default: HEAD)")
    parser.add_argument("--workers", type=int, default=2, help="Max Gradle workers limit in gradle.properties (default: 2)")
    parser.add_argument("--dir", dest="custom_dir", help="Custom worktree destination path")

    args = parser.parse_args()
    ticket = args.ticket.strip()
    repo_root = get_repo_root()

    branch = args.branch
    if not branch:
        ticket_upper = ticket.upper()
        if ticket_upper.startswith("BUG") or ticket_upper.startswith("FIX"):
            branch = f"fix/{ticket}"
        else:
            branch = f"feature/{ticket}"

    worktree_dir = pathlib.Path(args.custom_dir).resolve() if args.custom_dir else repo_root / ".worktrees" / ticket

    print("=" * 70)
    print(f"🚀 Initializing Android Worktree for [{ticket}]...")
    print("=" * 70)

    # 1. Keep the worktrees folder out of git
    ensure_ignored(repo_root)

    # 2. Add git worktree
    if worktree_dir.exists():
        print(f"ℹ️  Worktree folder already exists at: {worktree_dir}")
    else:
        worktree_dir.parent.mkdir(parents=True, exist_ok=True)
        # Check if branch exists locally or remotely
        has_local = subprocess.run(["git", "show-ref", "--verify", "--quiet", f"refs/heads/{branch}"], cwd=repo_root).returncode == 0
        has_remote = subprocess.run(["git", "show-ref", "--verify", "--quiet", f"refs/remotes/origin/{branch}"], cwd=repo_root).returncode == 0

        if has_local:
            print(f"🌿 Checking out existing local branch '{branch}'...")
            add = [branch]
        elif has_remote:
            print(f"🌿 Checking out remote branch 'origin/{branch}'...")
            add = ["-b", branch, f"origin/{branch}"]
        else:
            print(f"🌿 Creating new branch '{branch}' from '{args.from_ref}'...")
            add = ["-b", branch, args.from_ref]
        res = subprocess.run(["git", "worktree", "add", str(worktree_dir), *add], cwd=repo_root,
                             capture_output=True, text=True)
        if res.returncode != 0:
            sys.exit(f"❌ git worktree add failed:\n{(res.stderr or res.stdout).strip()}")

    # 3. Symlink essential Android and Agent files
    print("\n🔗 Symlinking vital Android and Agent configs...")
    names = ["local.properties", "keystore.properties", "secrets.properties", "local.defaults.properties", ".env",
             ".env.local", "google-services.json"]
    names += ignored_google_services(repo_root)  # module-level google-services.json
    names += [".agents", ".claude", ".cursor", ".agentic", "CLAUDE.md", "AGENTS.md", "GEMINI.md", "memory-bank"]
    created = [rel for rel in names if symlink_item(repo_root / rel, worktree_dir / rel, repo_root, worktree_dir)]

    # 4. Limit Gradle max-workers to prevent Mac RAM exhaustion
    gradle_props = worktree_dir / "gradle.properties"
    worker_line = f"org.gradle.workers.max={args.workers}"
    is_gradle = any((worktree_dir / name).exists() for name in
                    ("gradlew", "settings.gradle", "settings.gradle.kts", "build.gradle", "build.gradle.kts", "gradle.properties"))
    if not is_gradle:
        print("\nℹ️  Not a Gradle project: no gradle.properties written.")
    elif gradle_props.exists() and is_tracked(gradle_props, worktree_dir):
        print(f"   ↪︎ gradle.properties is tracked, left unchanged. Pass `--max-workers={args.workers}` to ./gradlew instead.")
    elif gradle_props.exists():
        lines = gradle_props.read_text(encoding="utf-8").splitlines()
        found = False
        new_lines = []
        for line in lines:
            if line.strip().startswith("org.gradle.workers.max="):
                new_lines.append(worker_line)
                found = True
            else:
                new_lines.append(line)
        if not found:
            new_lines.extend(["", "# Agentic SDLC: RAM protection for parallel agents", worker_line])
        gradle_props.write_text("\n".join(new_lines) + "\n", encoding="utf-8")
        print(f"   🛡️ Set {worker_line} in gradle.properties")
    else:
        content = (
            f"# Agentic SDLC: RAM protection for parallel agents\n"
            f"{worker_line}\n"
            f"org.gradle.jvmargs=-Xmx2048m -XX:MaxMetaspaceSize=512m\n"
        )
        gradle_props.write_text(content, encoding="utf-8")
        created.append("gradle.properties")
        print(f"   🛡️ Set {worker_line} in gradle.properties")

    exclude_untracked(repo_root, worktree_dir, created)

    print("\n" + "=" * 70)
    print(f"✅ ANDROID WORKTREE READY: {worktree_dir}")
    print(f"   • Ticket:         {ticket}")
    print(f"   • Branch:         {branch}")
    if is_gradle:
        print(f"   • Gradle Workers: {args.workers}")
    print("   • Zero-Token init completed in <0.2s")
    print("=" * 70)
    print(f"👉 To begin work in this isolated workspace:")
    print(f"   cd \"{worktree_dir}\"")
    print("=" * 70)


if __name__ == "__main__":
    main()
