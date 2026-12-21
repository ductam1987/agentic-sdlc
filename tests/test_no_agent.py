#!/usr/bin/env python3
"""Use without Claude Code or Antigravity: the guard's `--check` mode, the git pre-commit hook and the
Cursor / Codex install targets."""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

from test_pre_tool_guard import GUARD, ROOT

ANDROID_DOMAIN = "package a.domain\nimport android.os.Bundle\nclass Foo\n"
PURE_DOMAIN = "package a.domain\nclass Foo\n"


def git(cwd, *args, check=True):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", *args],
                          cwd=cwd, check=check, capture_output=True, text=True)


def write(root: pathlib.Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def check(cwd, *files):
    return subprocess.run([sys.executable, "-I", str(GUARD), "--check", *files], cwd=cwd, capture_output=True, text=True)


def install(project, *flags):
    return subprocess.run(["bash", str(ROOT / "install.sh"), "--project", str(project), "--no-gitignore", *flags],
                          capture_output=True, text=True)


class CheckMode(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = pathlib.Path(self.tmp.name).resolve()
        git(self.repo, "init", "-q")

    def tearDown(self):
        self.tmp.cleanup()

    def stage(self, rel, text):
        write(self.repo, rel, text)
        git(self.repo, "add", "--", rel)

    def test_clean_staged_files_pass(self):
        self.stage("app/domain/Foo.kt", PURE_DOMAIN)
        self.stage(".maestro/01-login/ac-01-login.yaml", "appId: a\n---\n- assertVisible: Hi\n")
        proc = check(self.repo)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_android_import_in_domain_fails_and_names_the_file(self):
        self.stage("app/domain/Foo.kt", ANDROID_DOMAIN)
        proc = check(self.repo)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("app/domain/Foo.kt", proc.stdout)
        self.assertIn("[domain-purity-guard]", proc.stdout)

    def test_staged_secret_file_fails(self):
        self.stage("local.properties", "sdk.dir=/x\n")
        proc = check(self.repo)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("[secrets-guard]", proc.stdout)
        self.assertIn("local.properties", proc.stdout)

    def test_maestro_rules_apply_to_whole_files(self):
        self.stage(".maestro/01-login/login.yaml", "appId: a\n---\n- assertVisible: Hi\n")
        self.stage(".maestro/01-login/ac-02-tap.yaml", "appId: a\n---\n- tapOn:\n    point: 10, 20\n- assertVisible: Hi\n")
        self.stage(".maestro/01-login/ac-03-none.yaml", "appId: a\n---\n- tapOn: Login\n")
        proc = check(self.repo)
        self.assertEqual(proc.returncode, 1)
        for name in ("login.yaml", "ac-02-tap.yaml", "ac-03-none.yaml"):
            self.assertIn(name, proc.stdout)

    def test_reads_the_staged_version_not_the_working_tree(self):
        self.stage("app/domain/Foo.kt", ANDROID_DOMAIN)
        write(self.repo, "app/domain/Foo.kt", PURE_DOMAIN)  # fixed on disk, but not staged
        self.assertEqual(check(self.repo).returncode, 1)

    def test_deleted_files_and_agent_settings_are_not_reported(self):
        self.stage("app/domain/Old.kt", ANDROID_DOMAIN)
        git(self.repo, "commit", "-qm", "old", "--no-verify")
        git(self.repo, "rm", "-q", "app/domain/Old.kt")
        self.stage(".claude/settings.json", "{}")  # an "ask" for agents, nothing for a person committing
        proc = check(self.repo)
        self.assertEqual(proc.returncode, 0, proc.stdout)

    def test_project_domain_rules_are_used(self):
        write(self.repo, ".agentic/project.json", json.dumps(
            {"domain_rules": [{"path": "src/domain/", "forbid_imports": ["express"]}]}))
        self.stage("src/domain/order.ts", "import express from 'express'\n")
        proc = check(self.repo)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("express", proc.stdout)

    def test_runs_from_a_subfolder(self):
        self.stage("app/domain/Foo.kt", ANDROID_DOMAIN)
        self.assertEqual(check(self.repo / "app").returncode, 1)

    def test_named_files_are_read_from_disk_without_git(self):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            write(root, "app/domain/Foo.kt", ANDROID_DOMAIN)
            write(root, "app/domain/Bar.kt", PURE_DOMAIN)
            self.assertEqual(check(root, "app/domain/Bar.kt").returncode, 0)
            proc = check(root, "app/domain/Foo.kt", "app/domain/Bar.kt")
            self.assertEqual(proc.returncode, 1)
            self.assertIn("Foo.kt", proc.stdout)
            self.assertNotIn("Bar.kt", proc.stdout)

    def test_outside_git_without_files_is_a_usage_error(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(check(d).returncode, 2)


class CursorAndCodexTargets(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.project = pathlib.Path(self.tmp.name).resolve()

    def tearDown(self):
        self.tmp.cleanup()

    def test_cursor_gets_skills_an_always_on_mdc_rule_and_the_guard(self):
        proc = install(self.project, "--target", "cursor")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        skill = (self.project / ".cursor/skills/test-runner/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("python3 .cursor/skills/test-runner/scripts/suite-runner.py", skill)
        rule = (self.project / ".cursor/rules/code-hygiene.mdc").read_text(encoding="utf-8")
        self.assertTrue(rule.startswith("---\n"))
        front, body = rule[4:].split("\n---\n", 1)
        self.assertIn("alwaysApply: true", front)
        self.assertNotIn("trigger:", front)
        self.assertIn("# Core Rule: Code Hygiene", body)
        self.assertFalse((self.project / ".cursor/rules/code-hygiene.md").exists())
        self.assertTrue((self.project / ".cursor/hooks/scripts/pre-tool-guard.py").is_file())
        self.assertFalse((self.project / ".claude").exists())
        self.assertFalse((self.project / ".agents").exists())

        self.assertEqual(install(self.project, "--target", "cursor").returncode, 0)
        self.assertFalse((self.project / ".agentic-install-backups").exists(), "an unchanged reinstall must not back up")

    def test_codex_uses_agents_skills_and_an_agents_md_block(self):
        (self.project / "AGENTS.md").write_text("# My project\n\nKeep this.\n")
        proc = install(self.project, "--target", "codex")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        skill = (self.project / ".agents/skills/test-runner/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("python3 .agents/skills/test-runner/scripts/suite-runner.py", skill)
        self.assertTrue((self.project / ".agents/rules/code-hygiene.md").is_file())
        self.assertFalse((self.project / ".agents/hooks.json").exists(), "hooks.json is for Antigravity / Gemini only")
        agents = (self.project / "AGENTS.md").read_text()
        self.assertTrue(agents.startswith("# My project\n\nKeep this.\n"))
        self.assertIn(".agents/rules/code-hygiene.md", agents)

        self.assertEqual(install(self.project, "--target", "codex").returncode, 0)
        self.assertEqual((self.project / "AGENTS.md").read_text(), agents, "a second install must not add the block again")

    def test_targets_can_be_combined(self):
        proc = install(self.project, "--target", "cursor,codex")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertTrue((self.project / ".cursor/skills/flow-bug/SKILL.md").is_file())
        self.assertTrue((self.project / ".agents/skills/flow-bug/SKILL.md").is_file())
        self.assertFalse((self.project / ".claude").exists())

    def test_unknown_target_is_refused(self):
        self.assertNotEqual(install(self.project, "--target", "cursor,vim").returncode, 0)
        self.assertFalse((self.project / ".cursor").exists())


class GitHook(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = pathlib.Path(self.tmp.name).resolve()
        git(self.repo, "init", "-q")

    def tearDown(self):
        self.tmp.cleanup()

    def commit(self, rel, text):
        write(self.repo, rel, text)
        git(self.repo, "add", "--", rel)
        return git(self.repo, "commit", "-qm", rel, check=False)

    def test_pre_commit_blocks_violations_and_lets_clean_commits_through(self):
        proc = install(self.repo, "--target", "codex", "--git-hook")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        hook = self.repo / ".git/hooks/pre-commit"
        self.assertTrue(os.access(hook, os.X_OK))

        bad = self.commit("app/domain/Foo.kt", ANDROID_DOMAIN)
        self.assertNotEqual(bad.returncode, 0)
        self.assertIn("[domain-purity-guard]", bad.stdout + bad.stderr)

        self.assertEqual(self.commit("app/domain/Foo.kt", PURE_DOMAIN).returncode, 0)

    def test_an_existing_pre_commit_hook_is_left_alone(self):
        hook = self.repo / ".git/hooks/pre-commit"
        hook.parent.mkdir(parents=True, exist_ok=True)
        hook.write_text("#!/bin/sh\nexit 0\n")
        proc = install(self.repo, "--target", "codex", "--git-hook")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(hook.read_text(), "#!/bin/sh\nexit 0\n")
        self.assertIn("--check", proc.stdout)

    def test_reinstall_replaces_our_own_hook(self):
        self.assertEqual(install(self.repo, "--target", "codex", "--git-hook").returncode, 0)
        proc = install(self.repo, "--target", "codex", "--git-hook")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertNotIn("left alone", proc.stdout)

    def test_global_scope_refuses_git_hook(self):
        proc = subprocess.run(["bash", str(ROOT / "install.sh"), "--global", "--target", "codex", "--git-hook"],
                              capture_output=True, text=True, env={**os.environ, "HOME": str(self.repo)})
        self.assertNotEqual(proc.returncode, 0)
        self.assertFalse((self.repo / ".agents").exists())


if __name__ == "__main__":
    unittest.main()
