#!/usr/bin/env python3
"""Pre-release fixes: guard false positives and gaps, odd payloads, --check from a subfolder, the settings merger."""
from __future__ import annotations

import json
import os
import pathlib
import stat
import subprocess
import sys
import tempfile
import unittest

from test_pre_tool_guard import GUARD, REGISTER, ROOT, claude, decision, run_guard

ANDROID_DOMAIN = "package a.domain\nimport android.os.Bundle\nclass Foo\n"


def git(cwd, *args):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", *args],
                          cwd=cwd, check=True, capture_output=True, text=True)


def bash(cmd):
    return decision(run_guard(claude("Bash", command=cmd)))


class CommandRules(unittest.TestCase):
    def test_a_folder_named_maestro_is_not_the_maestro_command(self):
        self.assertIsNone(bash("cat maestro/test/login.yaml"))
        self.assertIsNone(bash("ls tools/maestro/test"))
        self.assertEqual(bash("maestro test flows/"), "deny")

    def test_destructive_git_with_options_before_the_subcommand_asks(self):
        for cmd in ("git -C ../repo push --force", "git --no-pager reset --hard HEAD~3", "git -C sub clean -fdx",
                    "git -c core.pager=cat push origin main"):
            self.assertEqual(bash(cmd), "ask", cmd)
        for cmd in ("git -C sub status", "git --no-pager log -3", "git reset HEAD file.kt", "git clean -n"):
            self.assertIsNone(bash(cmd), cmd)

    def test_the_pre_commit_check_cannot_be_switched_off_silently(self):
        for cmd in ("rm .git/hooks/pre-commit", "git config core.hooksPath /dev/null",
                    "git config --local core.hooksPath x", "chmod -x .git/hooks/pre-commit"):
            self.assertEqual(bash(cmd), "ask", cmd)
        self.assertIsNone(bash("git config --get core.hooksPath"))
        payload = claude("Write", file_path="/p/.git/hooks/pre-commit", content="#!/bin/sh\nexit 0\n")
        self.assertEqual(decision(run_guard(payload)), "ask")

    def test_public_keys_and_patch_display_are_not_flagged(self):
        self.assertIsNone(bash("cat ~/.ssh/id_rsa.pub"))
        self.assertIsNone(decision(run_guard(claude("Read", file_path="/home/u/.ssh/id_ed25519.pub"))))
        self.assertEqual(decision(run_guard(claude("Read", file_path="/home/u/.ssh/id_rsa"))), "deny")
        self.assertIsNone(bash("git am --show-current-patch"))
        self.assertEqual(bash("git am 0001.patch"), "deny")


class FileRules(unittest.TestCase):
    def test_maestro_workspace_config_is_allowed(self):
        payload = claude("Write", file_path="/p/.maestro/config.yaml", content="flows:\n  - '*'\n")
        self.assertIsNone(decision(run_guard(payload)))
        payload = claude("Write", file_path="/p/.maestro/01-a/config.yaml", content="- tapOn: x\n")
        self.assertEqual(decision(run_guard(payload)), "deny", "only the workspace root config is special")


class OddPayloads(unittest.TestCase):
    def test_wrong_types_never_crash_the_hook(self):
        raws = [
            {"tool_name": "Read", "tool_input": {"file_path": 123}},
            {"tool_name": "Bash", "tool_input": {"command": ["git", "commit", "-m", "x"]}},
            {"tool_name": "MultiEdit", "tool_input": {"file_path": "/p/a.kt", "edits": 5}},
            {"tool_name": "Write", "tool_input": {"file_path": "/p/a.kt", "content": None}},
            {"toolCall": "x"},
            {"toolCall": {"name": "run_command", "args": {"CommandLine": 7}}},
            {"tool_name": 5, "tool_input": []},
        ]
        for raw in raws:
            proc = run_guard(raw)
            self.assertEqual(proc.returncode, 0, f"{raw}: {proc.stderr}")
            self.assertNotIn("Traceback", proc.stderr, raw)

    def test_a_list_command_is_still_checked(self):
        payload = {"tool_name": "Bash", "tool_input": {"command": ["git", "commit", "-m", "x"]}}
        self.assertEqual(decision(run_guard(payload)), "deny")


class CheckFromSubfolder(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = pathlib.Path(self.tmp.name).resolve()
        git(self.repo, "init", "-q")
        (self.repo / ".agentic").mkdir()
        (self.repo / ".agentic/project.json").write_text(json.dumps({
            "secret_paths": ["*.secret"],
            "domain_rules": [{"path": "src/domain/", "forbid_imports": ["express"]}],
        }))
        (self.repo / "src/domain").mkdir(parents=True)
        (self.repo / "src/domain/a.ts").write_text("import express from 'express'\n")
        (self.repo / "src/x.secret").write_text("k\n")

    def tearDown(self):
        self.tmp.cleanup()

    def check(self, cwd, *files):
        return subprocess.run([sys.executable, "-I", str(GUARD), "--check", *files], cwd=cwd, capture_output=True, text=True)

    def test_named_files_use_the_repo_config_and_repo_relative_paths(self):
        src = self.repo / "src"
        proc = self.check(src, "x.secret", "domain/a.ts")
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        self.assertIn("x.secret", proc.stdout)
        self.assertIn("express", proc.stdout)

    def test_a_staged_type_change_is_checked(self):
        os.symlink("elsewhere", self.repo / ".env")
        git(self.repo, "add", ".env")
        git(self.repo, "commit", "-qm", "link", "--no-verify")
        (self.repo / ".env").unlink()
        (self.repo / ".env").write_text("TOKEN=abc\n")
        git(self.repo, "add", ".env")
        proc = self.check(self.repo)
        self.assertEqual(proc.returncode, 1, proc.stdout)
        self.assertIn(".env", proc.stdout)

    def test_many_staged_files_are_checked_quickly(self):
        for i in range(300):
            (self.repo / f"src/f{i}.ts").write_text("export const a = 1\n")
        git(self.repo, "add", "src")
        git(self.repo, "reset", "-q", "src/domain/a.ts", "src/x.secret")
        import time
        start = time.perf_counter()
        proc = self.check(self.repo)
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertLess(time.perf_counter() - start, 3.0)


class SettingsMerger(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = pathlib.Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def register(self, path, *extra):
        return subprocess.run([sys.executable, "-I", str(REGISTER), str(path), *extra], capture_output=True, text=True)

    def test_file_mode_is_kept(self):
        settings = self.dir / "settings.json"
        settings.write_text('{"env": {"API_KEY": "x"}}')
        settings.chmod(0o600)
        self.assertEqual(self.register(settings).returncode, 0)
        self.assertEqual(stat.S_IMODE(settings.stat().st_mode), 0o600)

    def test_a_symlinked_settings_file_updates_its_target(self):
        real = self.dir / "dotfiles" / "settings.json"
        real.parent.mkdir()
        real.write_text('{"model": "opus"}')
        link = self.dir / "settings.json"
        link.symlink_to(real)
        self.assertEqual(self.register(link).returncode, 0)
        self.assertTrue(link.is_symlink())
        data = json.loads(real.read_text())
        self.assertEqual(data["model"], "opus")
        self.assertIn("PreToolUse", data["hooks"])

    def test_other_hooks_in_the_guard_group_are_kept(self):
        settings = self.dir / "settings.json"
        settings.write_text(json.dumps({"hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [
            {"type": "command", "command": "my-audit.sh"},
            {"type": "command", "command": "python3 old/pre-tool-guard.py"},
        ]}]}}))
        self.assertEqual(self.register(settings).returncode, 0)
        commands = [h["command"] for g in json.loads(settings.read_text())["hooks"]["PreToolUse"] for h in g["hooks"]]
        self.assertIn("my-audit.sh", commands)
        self.assertEqual(sum("pre-tool-guard.py" in c for c in commands), 1)

    def test_null_hooks_in_a_group_do_not_crash(self):
        settings = self.dir / "settings.json"
        settings.write_text(json.dumps({"hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": None}]}}))
        proc = self.register(settings)
        self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_two_runs_in_one_second_keep_the_original_backup(self):
        settings = self.dir / "settings.json"
        settings.write_text('{"model": "original"}')
        self.assertEqual(self.register(settings).returncode, 0)
        self.assertEqual(self.register(settings).returncode, 0)
        backups = [json.loads(p.read_text()) for p in self.dir.glob("settings.json.bak-*")]
        self.assertIn({"model": "original"}, backups)


class AntigravityHookCommand(unittest.TestCase):
    def test_missing_guard_is_reported_not_silent(self):
        command = json.loads((ROOT / "hooks/hooks.json").read_text())["mobile-skills-guard"]["PreToolUse"][0]["hooks"][0]["command"]
        with tempfile.TemporaryDirectory() as d:
            proc = subprocess.run(["bash", "-c", command], cwd=d, input="{}", capture_output=True, text=True,
                                  env={**os.environ, "HOME": d})
        self.assertIn("NOT active", proc.stderr)


if __name__ == "__main__":
    unittest.main()
