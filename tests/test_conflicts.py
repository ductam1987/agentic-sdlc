#!/usr/bin/env python3
"""conflicts.py: other branches and worktrees that change the same files as this work."""
from __future__ import annotations

import pathlib
import subprocess
import sys
import tempfile
import unittest

from test_pre_tool_guard import ROOT, claude, decision, run_guard

SCRIPT = ROOT / "skills" / "guard-blast" / "scripts" / "conflicts.py"


def git(cwd, *args):
    return subprocess.run(["git", "-c", "user.name=T", "-c", "user.email=t@example.invalid", *args], cwd=cwd,
                          capture_output=True, text=True, check=True)


class Overlap(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = pathlib.Path(self.tmp.name).resolve() / "repo"
        self.repo.mkdir()
        git(self.repo, "init", "-q", "-b", "main")
        self.commit("main", {"app/Cart.kt": "one\ntwo\nthree\n", "app/Price.kt": "p\n", "docs/a.md": "a\n"}, "base")
        # another ticket edits Cart.kt (same line we will edit) and Price.kt
        self.commit("feature/other", {"app/Cart.kt": "one\nOTHER\nthree\n", "app/Price.kt": "p2\n"}, "other", start="main")
        # an unrelated branch, and one that is already merged
        self.commit("feature/docs", {"docs/a.md": "b\n"}, "docs", start="main")
        git(self.repo, "branch", "merged", "main")
        git(self.repo, "checkout", "-q", "-b", "feat/T-1", "main")

    def tearDown(self):
        self.tmp.cleanup()

    def commit(self, branch, files, message, start=None):
        if start:
            git(self.repo, "checkout", "-q", "-b", branch, start)
        for rel, text in files.items():
            path = self.repo / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", message)

    def run_script(self, *args, cwd=None):
        return subprocess.run([sys.executable, "-I", str(SCRIPT), *args], cwd=cwd or self.repo, capture_output=True,
                              text=True, stdin=subprocess.DEVNULL)

    def test_named_files_find_the_branch_that_also_changes_them(self):
        proc = self.run_script("app/Cart.kt", "app/New.kt")
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        self.assertIn("conflicts · 2 files checked · base main · 2 branches, 0 other worktrees compared", proc.stdout)
        self.assertRegex(proc.stdout, r"branch feature/other \(.+\) · 1 shared file: app/Cart\.kt · trial merge: clean")
        self.assertNotIn("feature/docs", proc.stdout)
        self.assertNotIn("merged", proc.stdout.split("\n", 1)[1])

    def test_committed_work_gets_a_real_trial_merge(self):
        self.commit("feat/T-1", {"app/Cart.kt": "one\nMINE\nthree\n"}, "mine")
        proc = self.run_script()
        self.assertEqual(proc.returncode, 1, proc.stdout)
        self.assertIn("1 shared file: app/Cart.kt · trial merge: conflict in app/Cart.kt", proc.stdout)
        self.assertEqual(git(self.repo, "status", "--porcelain").stdout, "")  # nothing written

    def test_uncommitted_and_untracked_files_are_the_default(self):
        (self.repo / "app/Price.kt").write_text("mine\n")
        (self.repo / "app/New.kt").write_text("n\n")
        (self.repo / "plans").mkdir()
        (self.repo / "plans/note.md").write_text("x\n")
        proc = self.run_script()
        self.assertIn("conflicts · 2 files checked", proc.stdout)
        self.assertIn("1 shared file: app/Price.kt", proc.stdout)

    def test_no_overlap_is_not_proof(self):
        proc = self.run_script("app/Unrelated.kt")
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertIn("No overlap found — not proof", proc.stdout)
        clean = self.run_script()
        self.assertEqual(clean.returncode, 0)
        self.assertIn("0 files to check", clean.stdout)

    def test_another_worktree_with_uncommitted_changes_is_reported(self):
        tree = pathlib.Path(self.tmp.name).resolve() / "wt"
        git(self.repo, "worktree", "add", "-q", str(tree), "-b", "feat/T-2", "main")
        (tree / "app/Cart.kt").write_text("parallel agent\n")
        proc = self.run_script("app/Cart.kt")
        self.assertEqual(proc.returncode, 1)
        self.assertRegex(proc.stdout, r"worktree \S*wt \(feat/T-2\) · uncommitted: app/Cart\.kt")
        self.assertIn("1 other worktree compared", proc.stdout)

    def test_the_base_moving_under_this_branch_is_reported(self):
        git(self.repo, "checkout", "-q", "main")
        self.commit("main", {"app/Cart.kt": "one\ntwo\nthree\nfour\n"}, "main moved")
        git(self.repo, "checkout", "-q", "feat/T-1")
        proc = self.run_script("app/Cart.kt")
        self.assertIn("base main · changed since this branch started: app/Cart.kt", proc.stdout)

    def test_old_branches_are_skipped_and_counted(self):
        proc = self.run_script("--days", "0", "app/Cart.kt")
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertIn("0 branches, 2 older than 0 days skipped", proc.stdout)

    def test_runs_from_a_subfolder_and_takes_a_base(self):
        proc = self.run_script("--base", "main", "Cart.kt", cwd=self.repo / "app")
        self.assertEqual(proc.returncode, 1, proc.stdout)
        self.assertIn("app/Cart.kt", proc.stdout)
        self.assertEqual(self.run_script("--base", "nope", "app/Cart.kt").returncode, 2)

    def test_outside_git_is_a_usage_error(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(self.run_script("a.kt", cwd=d).returncode, 2)

    def test_the_guard_lets_the_script_run(self):
        self.assertIsNone(decision(run_guard(claude("Bash", command="python3 skills/guard-blast/scripts/conflicts.py app/Cart.kt"))))
        self.assertEqual(decision(run_guard(claude("Bash", command="python3 skills/guard-blast/scripts/conflicts.py --fetch"))), None)


class SkillWording(unittest.TestCase):
    def test_flows_check_other_branches_before_and_after_the_change(self):
        for rel in ("skills/guard-blast/SKILL.md", "skills/flow-task/SKILL.md", "skills/flow-bug/SKILL.md"):
            text = (ROOT / rel).read_text(encoding="utf-8")
            for phrase in ("conflicts.py", "Conflict check", "Conflicts:", "not proof"):
                self.assertIn(phrase, text, f"{rel}: {phrase}")
        for rel in ("skills/flow-task/SKILL.md", "skills/flow-bug/SKILL.md"):
            text = (ROOT / rel).read_text(encoding="utf-8")
            self.assertGreaterEqual(text.count("conflicts.py"), 2, rel)  # at planning time and before the report


if __name__ == "__main__":
    unittest.main()
