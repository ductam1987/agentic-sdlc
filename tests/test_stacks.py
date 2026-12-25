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


class Targets(ProjectCase):
    config = {"stack": "android", "tasks": {"lint": "echo root-lint"}, "targets": [
        {"name": "app", "path": "android", "stack": "android", "tasks": {"unit_test": "echo APP-TESTS"}},
        {"name": "ios", "path": "ios/", "stack": "ios", "tasks": {"unit_test": "echo IOS-TESTS"}},
        {"name": "web", "path": "web", "stack": "web", "tasks": {"unit_test": "pwd; echo WEB-TESTS", "e2e": "git push"}},
        {"name": "api", "path": "server/api", "tasks": {"assemble": "echo API-BUILD"}},
        {"name": "bad name", "path": "x"}, {"name": "out", "path": "../elsewhere"}, {"name": "web", "path": "dup"}, "junk",
    ]}

    def setUp(self):
        super().setUp()
        for folder in ("android", "ios", "web", "server/api"):
            (self.root / folder).mkdir(parents=True)

    def run_task(self, *args):
        return subprocess.run([sys.executable, "-I", str(RUN_TASK), *args], cwd=self.root, capture_output=True, text=True,
                              env={k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"})

    def log(self, pattern):
        return next((self.root / ".agentic/runs").glob(pattern)).read_text()

    def test_target_task_runs_in_the_target_folder_with_its_own_log(self):
        proc = self.run_task("unit_test", "--target", "web")
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertRegex(proc.stdout.strip(), r"^PASS web:unit_test \(\d+s\) · log: \.agentic/runs/web-unit_test-[\d-]+\.log$")
        log = self.log("web-unit_test-*.log")
        self.assertIn(str(self.root / "web") + "\n", log)
        self.assertIn("WEB-TESTS", log)
        self.assertEqual(self.run_task("unit_test", "--target", "ios").returncode, 0)
        self.assertIn("IOS-TESTS", self.log("ios-unit_test-*.log"))

    def test_target_build_falls_back_to_assemble(self):
        self.assertEqual(self.run_task("build", "--target", "api").returncode, 0)

    def test_target_never_borrows_a_command_from_the_top_level_or_another_target(self):
        proc = self.run_task("lint", "--target", "web")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("`tasks.lint` is empty for target `web`", proc.stdout)

    def test_top_level_task_still_runs_without_a_target(self):
        proc = self.run_task("lint")
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertIn("PASS lint", proc.stdout)

    def test_missing_top_level_task_names_the_targets(self):
        proc = self.run_task("unit_test")
        self.assertEqual(proc.returncode, 2)
        for word in ("--target", "app", "ios", "web", "api"):
            self.assertIn(word, proc.stdout)

    def test_unknown_target_is_refused(self):
        proc = self.run_task("unit_test", "--target", "desktop")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("no target named `desktop`", proc.stdout)
        self.assertEqual(self.run_task("unit_test", "--target", "out").returncode, 2)

    def test_guard_still_vets_a_target_command(self):
        self.assertEqual(self.run_task("e2e", "--target", "web").returncode, 3)

    def test_targets_lists_stacks_and_owners_of_named_files(self):
        proc = self.run_task("targets", "web/src/a.ts", "server/api/main.go", "ios/App.swift", "docs/x.md",
                             str(self.root / "android/app/Main.kt"))
        self.assertEqual(proc.returncode, 0, proc.stdout)
        lines = {line.split(" · ")[0]: line for line in proc.stdout.splitlines()}
        self.assertIn("stack android · path android/ · 1 file: android/app/Main.kt", lines["app"])
        self.assertIn("stack ios · path ios/ · 1 file: ios/App.swift", lines["ios"])
        self.assertIn("stack web · path web/ · 1 file: web/src/a.ts", lines["web"])
        self.assertIn("stack android · path server/api/ · 1 file: server/api/main.go", lines["api"])  # inherits the top-level stack
        self.assertIn("docs/x.md", lines["(no target)"])
        self.assertEqual(proc.stdout.count("skipped"), 4, proc.stdout)

    def test_targets_defaults_to_the_changed_files(self):
        git(self.root, "init", "-q")
        (self.root / "web" / "a.ts").write_text("x")
        (self.root / "plans").mkdir()
        (self.root / "plans" / "note.md").write_text("x")
        proc = self.run_task("targets")
        self.assertIn("1 file: web/a.ts", proc.stdout)
        self.assertNotIn("(no target)", proc.stdout)

    def test_nested_target_wins_over_its_parent(self):
        (self.root / ".agentic" / "project.json").write_text(json.dumps({"targets": [
            {"name": "all", "path": ".", "stack": "backend"}, {"name": "web", "path": "web", "stack": "web"}]}))
        out = self.run_task("targets", "web/a.ts", "main.go").stdout
        self.assertIn("web · stack web · path web/ · 1 file: web/a.ts", out)
        self.assertIn("all · stack backend · path ./ · 1 file: main.go", out)

    def test_project_without_targets_reports_one_default_line(self):
        (self.root / ".agentic" / "project.json").write_text(json.dumps({"stack": "ios"}))
        proc = self.run_task("targets")
        self.assertEqual(proc.returncode, 0)
        self.assertIn("default · stack ios · path ./", proc.stdout)
        (self.root / ".agentic" / "project.json").write_text("{}")
        self.assertIn("default · stack android", self.run_task("targets").stdout)


class SharedCodeAndSizeGroups(ProjectCase):
    config = {"size_groups": ["app/src/main/res/values*/strings.xml", "ios/*.lproj/Localizable.strings", 7, ""],
              "targets": [
                  {"name": "shared", "path": "shared", "stack": "other", "also_verify": ["android", "ios", "desktop"]},
                  {"name": "android", "path": "app", "stack": "android", "also_verify": "ios"},
                  {"name": "ios", "path": "ios", "stack": "ios"},
              ]}

    def run_task(self, *args):
        return subprocess.run([sys.executable, "-I", str(RUN_TASK), *args], cwd=self.root, capture_output=True, text=True,
                              env={k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"})

    def put(self, rel, lines):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("".join(f"line {n}\n" for n in range(lines)))

    def test_also_verify_is_printed_for_the_target_that_owns_changed_files(self):
        out = self.run_task("targets", "shared/src/Money.kt").stdout
        lines = {line.split(" · ")[0]: line for line in out.splitlines()}
        self.assertTrue(lines["shared"].endswith("1 file: shared/src/Money.kt · also verify: android, ios"), out)
        self.assertNotIn("also verify", lines["android"])
        self.assertNotIn("also verify", lines["ios"])

    def test_also_verify_is_silent_when_the_target_owns_nothing(self):
        out = self.run_task("targets", "ios/App.swift").stdout
        self.assertNotIn("also verify", out)

    def test_unknown_also_verify_names_are_reported(self):
        out = self.run_task("targets", "ios/App.swift").stdout
        self.assertIn("run-task: target `shared`: `also_verify` names no target `desktop`", out)
        self.assertIn("run-task: target `android`: `also_verify` must be a list of target names", out)

    def test_size_counts_a_group_as_one_file_and_its_largest_member(self):
        git(self.root, "init", "-q")
        self.put("app/src/main/res/values/strings.xml", 2)
        self.put("app/Main.kt", 10)
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", "base")
        self.put("app/src/main/res/values/strings.xml", 42)        # 40 added
        self.put("app/src/main/res/values-vi/strings.xml", 30)     # untracked, 30 lines
        self.put("app/src/main/res/values-ja/strings.xml", 35)     # untracked, 35 lines
        self.put("app/Main.kt", 15)                                # 5 added
        self.put("shared/src/Money.kt", 20)                        # untracked, 20 lines
        self.put("plans/T-1/flow-task.md", 99)                     # workflow file: not counted
        proc = self.run_task("size")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        first = proc.stdout.splitlines()[0]
        self.assertEqual(first, "size · 3 files · 65 lines (5 files, 130 lines before size_groups)")
        self.assertIn("group `app/src/main/res/values*/strings.xml` · 3 files count as 1 · 40 lines "
                      "(largest: app/src/main/res/values/strings.xml)", proc.stdout)

    def test_size_of_named_files_only(self):
        git(self.root, "init", "-q")
        self.put("app/Main.kt", 15)
        self.put("shared/src/Money.kt", 20)
        proc = self.run_task("size", "app/Main.kt")
        self.assertEqual(proc.stdout.splitlines()[0], "size · 1 file · 15 lines")

    def test_size_without_groups_or_changes(self):
        git(self.root, "init", "-q")
        (self.root / ".agentic" / "project.json").write_text("{}")
        self.assertEqual(self.run_task("size").stdout.strip(), "size · 0 files · 0 lines")

    def test_size_outside_git_says_so(self):
        proc = self.run_task("size")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("not a git work tree", proc.stdout)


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
        for stack in ("ios", "other"):
            with tempfile.TemporaryDirectory() as d:
                self.assertEqual(self.install(pathlib.Path(d), "--stack", stack).returncode, 0, stack)
                config = json.loads((pathlib.Path(d) / ".agentic/project.json").read_text())
                self.assertEqual((config["stack"], config["targets"]), (stack, []))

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
            for phrase in ("## Stack", "run-task.py build|unit_test|lint|e2e", "never guess a command",
                           "run-task.py targets", "--target <name>", "`ios`", "run-task.py size", "size_groups",
                           "also verify", "not run"):
                self.assertIn(phrase, text, name)
        self.assertIn("## Not an Android project?", (ROOT / "skills/test-runner/SKILL.md").read_text(encoding="utf-8"))
        self.assertIn("domain_rules", (ROOT / "skills/code-domain/SKILL.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
