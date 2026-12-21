#!/usr/bin/env python3
"""Worktree initializer and installer edge cases: submodules, separate git dirs, symlinks that must stay
ignored, git hooks outside the repository and global installs under a HOME with spaces."""
from __future__ import annotations

import contextlib
import importlib.util
import io
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from test_no_agent import git, write
from test_pre_tool_guard import ROOT

INIT_PY = ROOT / "scripts" / "init_worktree.py"
INIT_SH = ROOT / "scripts" / "init-worktree.sh"


def status(cwd) -> str:
    return subprocess.run(["git", "status", "--porcelain"], cwd=cwd, capture_output=True, text=True).stdout


def make_repo(repo: pathlib.Path, files: dict) -> pathlib.Path:
    repo.mkdir(parents=True, exist_ok=True)
    for rel, text in files.items():
        write(repo, rel, text)
    git(repo, "init", "-q")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "init")
    return repo


def init_worktree(cwd, *args):
    return subprocess.run([sys.executable, str(INIT_PY), *args], cwd=cwd, capture_output=True, text=True)


class WorktreeInitializerFixes(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = pathlib.Path(self.tmp.name).resolve()

    def tearDown(self):
        self.tmp.cleanup()

    def test_shell_wrapper_runs_the_python_initializer_and_keeps_its_flags(self):
        repo = make_repo(self.base / "repo", {".gitignore": "local.properties\n", "settings.gradle": ""})
        (repo / "local.properties").write_text("sdk.dir=/x\n")
        proc = subprocess.run(["bash", str(INIT_SH), "T-1", "--from", "HEAD", "-b", "feature/x", "--workers", "3"],
                              cwd=repo, capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        wt = repo / ".worktrees" / "T-1"
        self.assertTrue((wt / "local.properties").is_symlink())
        self.assertIn("org.gradle.workers.max=3", (wt / "gradle.properties").read_text())
        self.assertEqual(git(wt, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip(), "feature/x")
        self.assertEqual((repo / ".gitignore").read_text(), "local.properties\n", "no tracked file may change")
        self.assertEqual(status(repo), "")
        self.assertEqual(status(wt), "")

    def test_shell_wrapper_rejects_unknown_options(self):
        repo = make_repo(self.base / "repo", {"a": "1"})
        proc = subprocess.run(["bash", str(INIT_SH), "T-1", "--bogus"], cwd=repo, capture_output=True, text=True)
        self.assertNotEqual(proc.returncode, 0)
        self.assertFalse((repo / ".worktrees").exists())

    def test_inside_a_submodule_the_submodule_is_the_root(self):
        make_repo(self.base / "lib", {"f": "1"})
        sup = make_repo(self.base / "sup", {"g": "1"})
        git(sup, "-c", "protocol.file.allow=always", "submodule", "add", "-q", str(self.base / "lib"), "sub")
        git(sup, "commit", "-qm", "sub")
        sub = sup / "sub"
        proc = init_worktree(sub, "T-1")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertTrue((sub / ".worktrees" / "T-1" / "f").is_file())
        self.assertFalse((sup / ".git" / "modules" / ".worktrees").exists(), "no stray folder in the git dir")
        self.assertFalse((sup / ".git" / "modules" / ".git").exists())
        self.assertEqual(status(sub), "")

        linked = init_worktree(sub / ".worktrees" / "T-1", "T-2")  # run again from the linked worktree
        self.assertEqual(linked.returncode, 0, linked.stdout + linked.stderr)
        self.assertTrue((sub / ".worktrees" / "T-2" / "f").is_file())

    def test_separate_git_dir_repo(self):
        repo = self.base / "repo"
        git(self.base, "init", "-q", "--separate-git-dir", str(self.base / "repo.git"), str(repo))
        write(repo, "f", "1")
        git(repo, "add", "-A")
        git(repo, "commit", "-qm", "init")
        proc = init_worktree(repo, "T-1")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)
        self.assertTrue((repo / ".worktrees" / "T-1" / "f").is_file())
        self.assertFalse((self.base / ".worktrees").exists(), "no stray folder next to the repo")
        self.assertEqual(status(repo), "")

    def test_google_services_is_linked_when_the_repo_sits_under_a_build_folder(self):
        repo = make_repo(self.base / "build" / "repo", {".gitignore": "google-services.json\nbuild/\n", "app/a.kt": ""})
        write(repo, "app/google-services.json", "{}")
        write(repo, "app/build/google-services.json", "{}")
        proc = init_worktree(repo, "T-1")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        wt = repo / ".worktrees" / "T-1"
        self.assertTrue((wt / "app" / "google-services.json").is_symlink())
        self.assertFalse((wt / "app" / "build").exists(), "build outputs are not linked")

    def test_cursor_folder_is_linked_like_claude_and_agents(self):
        repo = make_repo(self.base / "repo", {"a": "1"})
        for name in (".cursor", ".claude", ".agents"):
            write(repo, f"{name}/rules/x.md", "x")
        (repo / ".git" / "info" / "exclude").write_text("/.cursor/\n/.claude/\n/.agents/\n")
        proc = init_worktree(repo, "T-1")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        for name in (".cursor", ".claude", ".agents"):
            self.assertTrue((repo / ".worktrees" / "T-1" / name).is_symlink(), name)

    def test_links_do_not_show_as_untracked(self):
        repo = make_repo(self.base / "repo", {".gitignore": ".agentic/\n", "a": "1"})
        write(repo, "memory-bank/progress.md", "x")
        write(repo, ".agentic/project.json", "{}")
        write(repo, "CLAUDE.md", "x")
        (repo / ".git" / "info" / "exclude").write_text("/memory-bank/\n/CLAUDE.md\n")  # as context.py writes it
        proc = init_worktree(repo, "T-1")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        wt = repo / ".worktrees" / "T-1"
        self.assertTrue((wt / "memory-bank").is_symlink())
        self.assertTrue((wt / ".agentic").is_symlink())
        self.assertEqual(status(wt), "")
        self.assertEqual(status(repo), "")
        again = init_worktree(repo, "T-1")
        self.assertEqual(again.returncode, 0, again.stdout + again.stderr)
        exclude = (repo / ".git" / "info" / "exclude").read_text()
        self.assertEqual(exclude.count("/memory-bank\n"), 1, "a second run must not repeat the patterns")

    def test_created_gradle_properties_is_excluded(self):
        repo = make_repo(self.base / "repo", {"settings.gradle": ""})
        proc = init_worktree(repo, "T-1")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        wt = repo / ".worktrees" / "T-1"
        self.assertIn("org.gradle.workers.max=2", (wt / "gradle.properties").read_text())
        self.assertEqual(status(wt), "")

    def test_failed_worktree_add_shows_gits_error_without_a_traceback(self):
        repo = make_repo(self.base / "repo", {"a": "1"})
        current = git(repo, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
        proc = init_worktree(repo, "T-1", "-b", current)  # already checked out in the main worktree
        self.assertNotEqual(proc.returncode, 0)
        self.assertNotIn("Traceback", proc.stderr)
        self.assertIn(current, proc.stderr)
        self.assertIn("fatal:", proc.stderr)


class WindowsSymlinks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("init_worktree", INIT_PY)
        cls.m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.m)

    def test_directory_links_say_so_and_a_refused_link_is_explained(self):
        with tempfile.TemporaryDirectory() as d:
            base = pathlib.Path(d)
            (base / "src" / ".claude").mkdir(parents=True)
            (base / "wt").mkdir()
            calls = []

            def refuse(self, target, target_is_directory=False):
                calls.append(target_is_directory)
                raise OSError(1314, "A required privilege is not held by the client")

            out = io.StringIO()
            with mock.patch.object(pathlib.Path, "symlink_to", refuse), contextlib.redirect_stderr(out):
                with self.assertRaises(SystemExit) as caught:
                    self.m.symlink_item(base / "src" / ".claude", base / "wt" / ".claude", base, base / "wt")
            self.assertEqual(calls, [True])
            self.assertNotEqual(caught.exception.code, 0)
            self.assertIn("Developer Mode", str(caught.exception.code) + out.getvalue())


def run_install(*args, env=None):
    return subprocess.run(["bash", str(ROOT / "install.sh"), *args], capture_output=True, text=True,
                          env={**os.environ, **(env or {})})


class InstallerFixes(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = pathlib.Path(self.tmp.name).resolve()
        self.gitconfig = self.base / "gitconfig"
        self.gitconfig.write_text("")
        self.env = {"GIT_CONFIG_GLOBAL": str(self.gitconfig)}

    def tearDown(self):
        self.tmp.cleanup()

    def test_git_hook_from_a_subfolder_is_not_installed(self):
        repo = make_repo(self.base / "repo", {"app/a.kt": ""})
        proc = run_install("--project", str(repo / "app"), "--target", "codex", "--no-gitignore", "--git-hook",
                           env=self.env)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertFalse((repo / ".git" / "hooks" / "pre-commit").exists())
        self.assertIn("repository root", proc.stdout)
        self.assertIn(str(repo), proc.stdout)

    def test_git_hook_is_not_written_to_a_global_hooks_path(self):
        repo = make_repo(self.base / "repo", {"a": "1"})
        shared = self.base / "shared-hooks"
        self.gitconfig.write_text(f"[core]\n\thooksPath = {shared}\n")
        proc = run_install("--project", str(repo), "--target", "codex", "--no-gitignore", "--git-hook", env=self.env)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertFalse((shared / "pre-commit").exists())
        self.assertFalse((repo / ".git" / "hooks" / "pre-commit").exists())
        self.assertIn("python3 -I .agents/hooks/scripts/pre-tool-guard.py --check || exit 1", proc.stdout)

    def test_git_hook_inside_the_repo_hooks_path_is_still_installed(self):
        repo = make_repo(self.base / "repo", {"a": "1"})
        git(repo, "config", "core.hooksPath", ".githooks")
        proc = run_install("--project", str(repo), "--target", "codex", "--no-gitignore", "--git-hook", env=self.env)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertTrue((repo / ".githooks" / "pre-commit").is_file())

    def test_global_install_writes_home_relative_paths(self):
        home = self.base / "home dir"
        home.mkdir()
        proc = run_install("--global", "--target", "codex,claude", env={"HOME": str(home)})
        self.assertEqual(proc.returncode, 0, proc.stderr)
        skill = (home / ".agents/skills/test-runner/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("python3 ~/.agents/skills/test-runner/scripts/suite-runner.py", skill)
        self.assertNotIn(str(home), skill)
        claude_skill = (home / ".claude/skills/test-runner/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("python3 ~/.claude/skills/test-runner/scripts/suite-runner.py", claude_skill)
        agents = (home / ".codex/AGENTS.md").read_text(encoding="utf-8")
        self.assertIn("`~/.agents/rules/code-hygiene.md`", agents)
        self.assertNotIn(str(home), agents)
        # The copied command works in a shell even though HOME has a space in it.
        found = subprocess.run(["bash", "-c", "test -f ~/.agents/skills/test-runner/scripts/suite-runner.py"],
                               env={**os.environ, "HOME": str(home)})
        self.assertEqual(found.returncode, 0)

    def test_worktree_scripts_go_to_the_project_only(self):
        project = self.base / "proj"
        project.mkdir()
        proc = run_install("--project", str(project), "--no-gitignore", env=self.env)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertTrue((project / "scripts" / "init-worktree.sh").is_file())
        self.assertTrue((project / "scripts" / "init_worktree.py").is_file())
        for agent in (".agents", ".claude", ".cursor"):
            self.assertTrue((project / agent / "skills").is_dir(), agent)
            self.assertFalse((project / agent / "scripts").exists(), agent)
        home = self.base / "home"
        home.mkdir()
        self.assertEqual(run_install("--global", env={"HOME": str(home)}).returncode, 0)
        for agent in (".gemini/config", ".claude", ".cursor", ".agents"):
            self.assertFalse((home / agent / "scripts").exists(), agent)


if __name__ == "__main__":
    unittest.main()
