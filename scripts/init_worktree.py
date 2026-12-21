#!/usr/bin/env python3
"""scripts/init_worktree.py — Zero-Token Android Worktree Initializer for Parallel Agent Sessions.

Automates the creation of git worktrees under `.worktrees/<TICKET>`, symlinks critical Android
and Agent config files (local.properties, keystore.properties, google-services.json, .agents/, .claude/,
local-only instruction files and memory-bank/),
and enforces `org.gradle.workers.max=2` in `gradle.properties` to prevent Mac RAM exhaustion.
"""

from __future__ import annotations

import argparse
import pathlib
import subprocess
import sys


def run_cmd(cmd: list[str], check: bool = True, cwd: str | None = None) -> str:
    res = subprocess.run(cmd, capture_output=True, text=True, check=check, cwd=cwd)
    return res.stdout.strip()


def get_repo_root() -> pathlib.Path:
    try:
        toplevel = run_cmd(["git", "rev-parse", "--show-toplevel"])
        common_dir = run_cmd(["git", "rev-parse", "--git-common-dir"])
        if common_dir and common_dir != ".git":
            return pathlib.Path(common_dir).resolve().parent
        return pathlib.Path(toplevel).resolve()
    except Exception as e:
        sys.exit(f"❌ Error: Not inside a git repository ({e}).")


def ensure_ignored(repo_root: pathlib.Path) -> None:
    """Keeps `.worktrees/` out of git through the local exclude file, so no tracked file changes."""
    if subprocess.run(["git", "check-ignore", "-q", ".worktrees/x"], cwd=repo_root).returncode == 0:
        return
    exclude = repo_root / ".git" / "info" / "exclude"
    exclude.parent.mkdir(parents=True, exist_ok=True)
    with open(exclude, "a", encoding="utf-8") as f:
        f.write("\n# Git worktrees for parallel agent sessions\n.worktrees/\n")
    print("📝 Added .worktrees/ to .git/info/exclude")


def is_tracked(path: pathlib.Path, worktree_dir: pathlib.Path) -> bool:
    """True for a tracked file, or a folder with at least one tracked file in it."""
    res = subprocess.run(["git", "ls-files", "--", str(path)], cwd=worktree_dir, capture_output=True, text=True)
    return bool(res.stdout.strip())


def symlink_item(src: pathlib.Path, dst: pathlib.Path, repo_root: pathlib.Path, worktree_dir: pathlib.Path) -> None:
    if not src.exists() and not src.is_symlink():
        return
    # Tracked content is already checked out here; replacing it with a link would show up as a change.
    if dst.exists() and not dst.is_symlink() and is_tracked(dst, worktree_dir):
        print(f"   ↪︎ Kept tracked: {dst.relative_to(worktree_dir)}")
        return
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.is_symlink() or dst.exists():
        if dst.is_dir() and not dst.is_symlink():
            import shutil
            shutil.rmtree(dst)
        else:
            dst.unlink(missing_ok=True)
    dst.symlink_to(src.resolve())
    try:
        rel_dst = dst.relative_to(repo_root)
    except ValueError:
        rel_dst = dst
    print(f"   🔗 Symlinked: {src.name} -> {rel_dst}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Zero-Token Android Worktree Initializer for Parallel Agent Sessions")
    parser.add_argument("ticket", help="Ticket identifier (e.g. PAY-101, PROJ-123, BUG-404)")
    parser.add_argument("-b", "--branch", help="Custom branch name (default: feature/<TICKET> or fix/<TICKET>)")
    parser.add_argument("--from-ref", dest="from_ref", default="HEAD", help="Base commit/branch reference (default: HEAD)")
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
            run_cmd(["git", "worktree", "add", str(worktree_dir), branch], cwd=repo_root)
        elif has_remote:
            print(f"🌿 Checking out remote branch 'origin/{branch}'...")
            run_cmd(["git", "worktree", "add", str(worktree_dir), "-b", branch, f"origin/{branch}"], cwd=repo_root)
        else:
            print(f"🌿 Creating new branch '{branch}' from '{args.from_ref}'...")
            run_cmd(["git", "worktree", "add", str(worktree_dir), "-b", branch, args.from_ref], cwd=repo_root)

    # 3. Symlink essential Android and Agent files
    print("\n🔗 Symlinking vital Android and Agent configs...")
    for prop_name in ("local.properties", "keystore.properties", "secrets.properties", "local.defaults.properties", ".env", ".env.local"):
        symlink_item(repo_root / prop_name, worktree_dir / prop_name, repo_root, worktree_dir)

    # Google Services JSON (root & modules)
    symlink_item(repo_root / "google-services.json", worktree_dir / "google-services.json", repo_root, worktree_dir)
    for p in repo_root.glob("**/google-services.json"):
        if ".worktrees" in p.parts or "build" in p.parts or p == repo_root / "google-services.json":
            continue
        rel_path = p.relative_to(repo_root)
        symlink_item(p, worktree_dir / rel_path, repo_root, worktree_dir)

    # Agent configs
    for name in (".agents", ".claude", ".agentic", "CLAUDE.md", "AGENTS.md", "GEMINI.md", "memory-bank"):
        symlink_item(repo_root / name, worktree_dir / name, repo_root, worktree_dir)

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
        print(f"   🛡️ Set {worker_line} in gradle.properties")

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
