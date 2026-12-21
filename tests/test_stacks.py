#!/usr/bin/env python3
"""Stacks other than Android: shared secrets, configurable domain rules, the task runner, installer and worktrees."""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

from test_pre_tool_guard import GUARD, ROOT, claude, decision, run_guard

RUN_TASK = ROOT / "skills" / "test-runner" / "scripts" / "run-task.py"
DOMAIN_RULES = [
    {"path": "src/domain/", "forbid_imports": ["express", "react", "@nestjs", "django", "sqlalchemy"]},
    {"path": "internal/domain", "forbid_imports": ["github.com/gin-gonic/gin", "database/sql"]},
    {"path": "core/domain/", "forbid_imports": ["org.springframework", "jakarta.persistence.", "UIKit"]},
]


def git(cwd, *args):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=cwd, check=True, capture_output=True)


class ProjectCase(unittest.TestCase):
    config: dict = {}

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name).resolve()
        (self.root / ".agentic").mkdir()
        (self.root / ".agentic" / "project.json").write_text(json.dumps(self.config))

    def tearDown(self):
        self.tmp.cleanup()

    def guard(self, payload):
        env = {**os.environ, "CLAUDE_PROJECT_DIR": str(self.root)}
        return decision(subprocess.run([sys.executable, "-I", str(GUARD)], input=json.dumps(payload),
                                       capture_output=True, text=True, env=env))

    def write(self, path, content):
        return self.guard(claude("Write", file_path=f"{self.root}/{path}", content=content))


class SharedSecrets(unittest.TestCase):
    def test_backend_web_and_ios_credential_files_are_denied(self):
        for name in (".npmrc", "infra/prod.tfvars", "infra/terraform.tfstate", "infra/terraform.tfstate.backup",
                     ".netrc", ".pypirc", "deploy/kubeconfig", "keys/id_ed25519", "ios/GoogleService-Info.plist",
                     "ios/AuthKey_ABC123.p8", "ios/dist.mobileprovision", "server/credentials.json"):
            self.assertEqual(decision(run_guard(claude("Read", file_path="/p/" + name))), "deny", name)

    def test_ordinary_config_and_source_stay_readable(self):
        for name in ("package.json", "tsconfig.json", "src/application.yml", "infra/main.tf", "pyproject.toml", "go.mod",
                     "appsettings.json", "ios/Info.plist", "src/credentials.ts", ".env.example", "Dockerfile"):
            self.assertIsNone(decision(run_guard(claude("Read", file_path="/p/" + name))), name)


class DomainRules(ProjectCase):
    config = {"stack": "backend", "domain_rules": DOMAIN_RULES}

    def test_forbidden_imports_are_denied_in_each_language(self):
        cases = (
            ("src/domain/order.ts", "import express from 'express';\n"),
            ("src/domain/order.ts", "import { Injectable } from '@nestjs/common';\n"),
            ("src/domain/order.js", "const React = require('react');\n"),
            ("src/domain/order.ts", "export { Router } from 'express';\n"),
            ("src/domain/order.py", "from django.db import models\n"),
            ("src/domain/order.py", "import sqlalchemy as sa\n"),
            ("internal/domain/order.go", 'import (\n\t"fmt"\n\t"github.com/gin-gonic/gin"\n)\n'),
            ("internal/domain/order.go", 'import (\n\tsql "database/sql"\n)\n'),
            ("core/domain/Order.java", "import org.springframework.stereotype.Service;\n"),
            ("core/domain/Order.kt", "import jakarta.persistence.Entity\n"),
            ("core/domain/Order.swift", "import UIKit\n"),
        )
        for path, text in cases:
            self.assertEqual(self.write(path, text), "deny", f"{path}: {text!r}")

    def test_edit_and_multiedit_are_covered(self):
        path = f"{self.root}/src/domain/a.ts"
        self.assertEqual(self.guard(claude("Edit", file_path=path, new_string="import x from 'react'")), "deny")
        self.assertEqual(self.guard(claude("MultiEdit", file_path=path, edits=[{"new_string": "import x from 'express'"}])), "deny")

    def test_similar_names_other_folders_and_plain_text_pass(self):
        cases = (
            ("src/domain/order.ts", "import { body } from 'express-validator';\n"),
            ("src/domain/order.ts", "import { z } from 'zod';\nconst note = 'works with express and react';\n"),
            ("src/domain/order.ts", "// we do not import react here\n"),
            ("src/domain/order.py", "from app.django_utils import slugify\n"),
            ("src/api/server.ts", "import express from 'express';\n"),
            ("internal/domain/order.go", 'import (\n\t"fmt"\n\t"errors"\n)\n'),
            ("core/domain/Order.java", "import java.util.List;\n"),
            ("core/domain/Order.swift", "import Foundation\n"),
        )
        for path, text in cases:
            self.assertIsNone(self.write(path, text), f"{path}: {text!r}")

    def test_android_rule_still_applies_without_any_config(self):
        self.assertEqual(self.write("app/domain/A.kt", "import android.os.Bundle\n"), "deny")

    def test_malformed_rules_are_ignored(self):
        (self.root / ".agentic" / "project.json").write_text(json.dumps(
            {"domain_rules": ["x", {"path": ""}, {"path": 3}, {"path": "src/", "forbid_imports": "react"}, {"forbid_imports": ["a"]}]}))
        self.assertIsNone(self.write("src/domain/a.ts", "import x from 'react'\n"))


class RunTask(ProjectCase):
    config = {"stack": "web", "tasks": {
        "unit_test": "echo 12 passed", "lint": "printf 'line1\\nline2\\nboom\\n'; exit 3", "assemble": "echo built",
        "e2e": "git commit -m x", "build": ""}}

    def run_task(self, *args):
        return subprocess.run([sys.executable, "-I", str(RUN_TASK), *args], cwd=self.root, capture_output=True, text=True,
                              env={k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"})

    def test_pass_prints_one_line_and_keeps_the_output_in_a_log(self):
        proc = self.run_task("unit_test")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertRegex(proc.stdout.strip(), r"^PASS unit_test \(\d+s\) · log: \.agentic/runs/unit_test-[\d-]+\.log$")
        self.assertNotIn("12 passed", proc.stdout)
        log = next((self.root / ".agentic/runs").glob("unit_test-*.log")).read_text()
        self.assertEqual(log, "$ echo 12 passed\n12 passed\n")

    def test_failure_shows_only_the_tail(self):
        proc = self.run_task("lint", "--tail", "2")
        self.assertEqual(proc.returncode, 1)
        self.assertIn("FAIL lint (exit 3", proc.stdout)
        self.assertIn("line2\nboom", proc.stdout)
        self.assertNotIn("line1", proc.stdout)

    def test_build_falls_back_to_the_assemble_key(self):
        self.assertEqual(self.run_task("build").returncode, 0)

    def test_extra_arguments_are_appended_quoted(self):
        proc = self.run_task("unit_test", "--", "--filter", "a b; exit 9")
        self.assertEqual(proc.returncode, 0, proc.stdout)
        log = next((self.root / ".agentic/runs").glob("unit_test-*.log")).read_text()
        self.assertIn("12 passed --filter a b; exit 9", log)

    def test_unconfigured_task_is_reported_not_guessed(self):
        (self.root / ".agentic" / "project.json").write_text("{}")
        proc = self.run_task("e2e")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("`tasks.e2e` is empty", proc.stdout)

    def test_a_command_the_guard_rejects_is_not_run(self):
        proc = self.run_task("e2e")
        self.assertEqual(proc.returncode, 3)
        self.assertIn("git-ownership-guard", proc.stdout)
        self.assertFalse((self.root / ".agentic/runs").exists())

    def test_timeout_stops_the_command(self):
        (self.root / ".agentic" / "project.json").write_text(json.dumps({"tasks": {"e2e": "sleep 5"}}))
        proc = self.run_task("e2e", "--timeout", "1")
        self.assertEqual(proc.returncode, 4)
        self.assertIn("timed out after 1s", proc.stdout)


class InstallerAndWorktree(unittest.TestCase):
    def install(self, project, *flags):
        return subprocess.run(["bash", str(ROOT / "install.sh"), "--project", str(project), "--target", "claude",
                               "--no-gitignore", *flags], capture_output=True, text=True)

    def test_stack_flag_is_written_and_validated(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(self.install(pathlib.Path(d), "--stack", "web").returncode, 0)
            config = json.loads((pathlib.Path(d) / ".agentic/project.json").read_text())
            self.assertEqual(config["stack"], "web")
            self.assertEqual(config["tasks"], {"build": "", "unit_test": "", "lint": "", "e2e": ""})
            self.assertTrue((pathlib.Path(d) / ".claude/skills/test-runner/scripts/run-task.py").is_file())
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(self.install(pathlib.Path(d)).returncode, 0)
            self.assertEqual(json.loads((pathlib.Path(d) / ".agentic/project.json").read_text())["stack"], "android")
        with tempfile.TemporaryDirectory() as d:
            self.assertNotEqual(self.install(pathlib.Path(d), "--stack", "cobol").returncode, 0)

    def test_installed_runner_finds_the_installed_guard(self):
        with tempfile.TemporaryDirectory() as d:
            project = pathlib.Path(d).resolve()
            self.assertEqual(self.install(project).returncode, 0)
            (project / ".agentic/project.json").write_text(json.dumps({"tasks": {"e2e": "git push origin main"}}))
            proc = subprocess.run([sys.executable, "-I", str(project / ".claude/skills/test-runner/scripts/run-task.py"), "e2e"],
                                  cwd=project, capture_output=True, text=True)
            self.assertEqual(proc.returncode, 3, proc.stdout)

    def test_worktree_of_a_non_gradle_repo_gets_env_links_and_no_gradle_file(self):
        with tempfile.TemporaryDirectory() as d:
            repo = pathlib.Path(d).resolve() / "repo"
            repo.mkdir()
            (repo / "package.json").write_text("{}")
            (repo / ".gitignore").write_text(".env\n")
            git(repo, "init", "-q")
            git(repo, "add", "-A")
            git(repo, "commit", "-qm", "init")
            (repo / ".env").write_text("X=1\n")
            proc = subprocess.run([sys.executable, str(ROOT / "scripts/init_worktree.py"), "T-1"], cwd=repo,
                                  capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            wt = repo / ".worktrees" / "T-1"
            self.assertTrue((wt / ".env").is_symlink())
            self.assertFalse((wt / "gradle.properties").exists())
            status = subprocess.run(["git", "status", "--porcelain"], cwd=wt, capture_output=True, text=True).stdout
            self.assertEqual(status, "")


class SkillWording(unittest.TestCase):
    def test_flow_skills_branch_on_stack(self):
        for name in ("flow-task", "flow-bug"):
            text = (ROOT / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
            for phrase in ("## Stack", "run-task.py build|unit_test|lint|e2e", "never guess a command"):
                self.assertIn(phrase, text, name)
        self.assertIn("## Not an Android project?", (ROOT / "skills/test-runner/SKILL.md").read_text(encoding="utf-8"))
        self.assertIn("domain_rules", (ROOT / "skills/code-domain/SKILL.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
