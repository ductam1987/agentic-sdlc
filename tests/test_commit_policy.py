#!/usr/bin/env python3
"""Only the human creates commits: guard behaviour, Claude settings and skill wording."""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

from test_pre_tool_guard import GUARD, REGISTER, ROOT, claude, decision, run_guard


def bash(cmd):
    return decision(run_guard(claude("Bash", command=cmd)))


class GitOwnershipGuard(unittest.TestCase):
    def test_commit_creating_commands_are_denied(self):
        for cmd in (
            "git commit -m 'x'", "git commit", "git -C /tmp/repo commit -am x", "git -c user.name=a commit -m x",
            "git --no-pager commit", "/usr/bin/git commit --amend --no-edit", "cd app && git commit -m x",
            "git add -A; git commit -m x", "ls\ngit commit -m x", "ls # note\ngit commit -m x",
            "bash -c \"git commit -m x\"", "sh -lc 'cd a && git commit -m x'", "echo \"$(git commit -m x)\"",
            "GIT_AUTHOR_NAME=a git commit -m x", "timeout 5 git commit -m x", "(git commit -m x)",
            "git commit -m \"$(cat <<'EOF'\nfix: it's done\nEOF\n)\"", "git commit-tree HEAD^{tree} -m x",
            "git merge feature/x", "git cherry-pick abc123", "git revert abc123", "git am 0001.patch",
            "git commit -m x && git push",
        ):
            self.assertEqual(bash(cmd), "deny", cmd)

    def test_history_rewriting_or_pulling_asks(self):
        for cmd in ("git rebase main", "git pull", "git pull --rebase origin main"):
            self.assertEqual(bash(cmd), "ask", cmd)

    def test_read_only_and_no_commit_variants_pass(self):
        for cmd in (
            "git status", "git diff --stat HEAD", "git log --grep commit", "git log --oneline -5",
            "git show HEAD", "git merge-base --is-ancestor a b", "git add app/src/Foo.kt",
            "git merge --no-commit --no-ff x", "git merge --abort", "git revert --no-commit abc",
            "git cherry-pick -n abc", "git pull --ff-only", "git stash push -- a.kt", "git stash pop",
            "grep -r \"git commit\" skills/", "git help commit", "cat plans/commit-notes.md",
        ):
            self.assertIsNone(bash(cmd), cmd)

    def test_reason_tells_agent_to_report_instead(self):
        out = json.loads(run_guard(claude("Bash", command="git commit -m x")).stdout)
        reason = out["hookSpecificOutput"]["permissionDecisionReason"]
        self.assertIn("git-ownership-guard", reason)
        self.assertIn("user", reason)

    def test_legacy_protocol_denies_too(self):
        proc = run_guard({"toolCall": {"name": "run_command", "args": {"CommandLine": "git commit -m x"}}})
        self.assertEqual(json.loads(proc.stdout)["decision"], "deny")


class AgentCommitPolicy(unittest.TestCase):
    """`"commit_policy": "agent"` in .agentic/project.json: the agent may commit; everything riskier still asks."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.project = pathlib.Path(self.tmp.name)
        (self.project / ".agentic").mkdir()
        self.set_policy("agent")

    def tearDown(self):
        self.tmp.cleanup()

    def set_policy(self, value):
        (self.project / ".agentic" / "project.json").write_text(json.dumps({"commit_policy": value}))

    def bash(self, cmd):
        proc = subprocess.run([sys.executable, "-I", str(GUARD)], input=json.dumps(claude("Bash", command=cmd)),
                              capture_output=True, text=True, env={**os.environ, "CLAUDE_PROJECT_DIR": str(self.project)})
        return decision(proc)

    def test_plain_commit_passes(self):
        for cmd in ("git commit -m 'x'", "git add app/Foo.kt && git commit -m x", "git -C sub commit -m x",
                    "git commit -m \"$(cat <<'EOF'\nfix: it's done\nEOF\n)\""):
            self.assertIsNone(self.bash(cmd), cmd)

    def test_rewriting_merging_and_pushing_still_ask(self):
        for cmd in ("git commit --amend --no-edit", "git commit --amend", "git merge feature/x", "git cherry-pick abc",
                    "git revert abc", "git am 0001.patch", "git commit-tree HEAD^{tree} -m x", "git rebase main",
                    "git push", "git commit -m x && git push", "git commit --amend -m 'unbalanced"):
            self.assertEqual(self.bash(cmd), "ask", cmd)

    def test_any_other_value_keeps_the_default(self):
        for value in ("user", "", "Agent ", "yes", True, ["agent"], None):
            self.set_policy(value)
            self.assertEqual(self.bash("git commit -m x"), "deny", repr(value))

    def test_registering_hooks_follows_the_policy(self):
        target = self.project / ".claude" / "settings.json"
        target.parent.mkdir()
        target.write_text(json.dumps({"permissions": {"deny": ["Bash(git commit *)", "Read(x)"]}}))
        subprocess.run([sys.executable, str(REGISTER), str(target)], check=True, capture_output=True)
        deny = json.loads(target.read_text())["permissions"]["deny"]
        self.assertNotIn("Bash(git commit *)", deny)
        self.assertIn("Read(x)", deny)
        self.assertIn("Read(**/.env)", deny)
        self.assertEqual(json.loads(target.read_text())["attribution"]["commit"], "")
        self.set_policy("user")
        subprocess.run([sys.executable, str(REGISTER), str(target)], check=True, capture_output=True)
        self.assertIn("Bash(git commit *)", json.loads(target.read_text())["permissions"]["deny"])

    def test_installer_writes_the_policy(self):
        run = lambda d, *flags: subprocess.run(["bash", str(ROOT / "install.sh"), "--project", d, "--target", "claude",
                                                "--no-gitignore", *flags], capture_output=True, text=True)
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(run(d, "--commit-policy", "agent").returncode, 0)
            self.assertEqual(json.loads((pathlib.Path(d) / ".agentic/project.json").read_text())["commit_policy"], "agent")
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(run(d).returncode, 0)
            self.assertEqual(json.loads((pathlib.Path(d) / ".agentic/project.json").read_text())["commit_policy"], "user")
        with tempfile.TemporaryDirectory() as d:
            self.assertNotEqual(run(d, "--commit-policy", "everyone").returncode, 0)


class AttributionSettings(unittest.TestCase):
    def test_register_disables_attribution_and_denies_commit(self):
        with tempfile.TemporaryDirectory() as d:
            target = pathlib.Path(d) / "settings.json"
            target.write_text(json.dumps({"model": "m", "attribution": {"commit": "Co-Authored-By: x"}}))
            subprocess.run([sys.executable, str(REGISTER), str(target)], check=True, capture_output=True)
            data = json.loads(target.read_text())
            self.assertEqual(data["attribution"], {"commit": "", "pr": "", "sessionUrl": False})
            self.assertEqual(data["model"], "m")
            self.assertIn("Bash(git commit *)", data["permissions"]["deny"])


class SkillWording(unittest.TestCase):
    def read(self, rel):
        return (ROOT / rel).read_text(encoding="utf-8")

    def test_no_skill_tells_the_agent_to_commit_or_sign(self):
        for path in (ROOT / "skills").rglob("*.md"):
            text = path.read_text(encoding="utf-8")
            for banned in ("1. Commit (", "1. **Commit:**", "commit and proceed", "attribution per session",
                           "create new commit", "then a new commit", "Commit/ship MR"):
                self.assertNotIn(banned, text, f"{path}: {banned}")

    def test_always_on_rule_states_ownership(self):
        rule = self.read("rules/code-hygiene.md")
        self.assertIn("Never create commits", rule)
        self.assertIn("Co-Authored-By", rule)

    def test_always_on_rule_keeps_think_first_and_surgical_principles(self):
        rule = self.read("rules/code-hygiene.md")
        for phrase in ("## 0. Always: Think First", "Surgical changes", "mention them, do not fix", "step → verify"):
            self.assertIn(phrase, rule)
        for ref in ("§3", "§0"):  # flow-bug cites §3; renumbering would silently break it
            self.assertIn(ref, self.read("skills/flow-bug/SKILL.md") + rule)

    def test_commit_policy_is_stated_wherever_commits_are_forbidden(self):
        self.assertIn("commit_policy", self.read("rules/code-hygiene.md"))
        for rel in ("skills/flow-bug/SKILL.md", "skills/flow-task/SKILL.md", "skills/ship-mr/SKILL.md",
                    "skills/plan-slicing/SKILL.md", "skills/context-init/references/instruction-file-template.md"):
            self.assertIn("commit_policy", self.read(rel), rel)
        for rel in ("skills/flow-bug/SKILL.md", "skills/flow-task/SKILL.md"):
            self.assertIn("## Commit policy", self.read(rel), rel)

    def test_negative_control_does_not_use_the_shared_stash(self):
        text = self.read("skills/flow-bug/SKILL.md")
        for banned in ("git stash push", "git stash pop"):
            self.assertNotIn(banned, text)
        for phrase in ("git apply -R", "git rev-parse --git-dir", "Never `git stash`"):
            self.assertIn(phrase, text)

    def test_both_flows_ask_for_an_independent_review_and_say_when_it_did_not_run(self):
        for rel in ("skills/flow-bug/SKILL.md", "skills/flow-task/SKILL.md"):
            text = self.read(rel)
            for phrase in ("**Independent**", "fresh context", "Independent review: not run"):
                self.assertIn(phrase, text, f"{rel}: {phrase}")

    def test_audits_include_uncommitted_work(self):
        for rel in ("skills/ship-mr/SKILL.md", "skills/flow-bug/SKILL.md", "skills/flow-task/SKILL.md"):
            text = self.read(rel)
            self.assertNotIn("...HEAD", text, rel)  # committed-only range would audit an empty diff
            self.assertIn("git ls-files --others --exclude-standard", text, rel)


if __name__ == "__main__":
    unittest.main()
