#!/usr/bin/env python3
"""Per-project config (.agentic/project.json), installed script paths and the worktree initializer."""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

from test_pre_tool_guard import GUARD, ROOT, claude, decision, load_runner, run_guard

SECRET_PATHS = ["release_key/", "Release Key Backup/", "keyinfo.txt", "*.rtf"]


def git(cwd, *args):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=cwd, check=True, capture_output=True)


def guard_in(project, payload):
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(project)}
    return decision(subprocess.run([sys.executable, "-I", str(GUARD)], input=json.dumps(payload),
                                   capture_output=True, text=True, env=env))


class SecretsGuard(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.project = pathlib.Path(self.tmp.name)
        (self.project / ".agentic").mkdir()
        (self.project / ".agentic" / "project.json").write_text(json.dumps({"secret_paths": SECRET_PATHS}))

    def tearDown(self):
        self.tmp.cleanup()

    def test_builtin_list_covers_copies_and_vendor_property_files(self):
        for name in ("local.properties.txt", "app/google-services.json.bak", "app/newrelic.properties", "app/fabric.properties"):
            self.assertEqual(decision(run_guard(claude("Read", file_path="/p/" + name))), "deny", name)
        for name in (".env.example", "app/build.gradle", "gradle.properties"):
            self.assertIsNone(decision(run_guard(claude("Read", file_path="/p/" + name))), name)

    def test_project_secret_paths_deny_reads_and_ask_in_shell(self):
        for name in ("release_key/keyinfo.txt", "release_key/notes.md", "docs/keyinfo.txt", "release_key/SHA1 key.rtf",
                     "app/release key backup/readme.md"):
            self.assertEqual(guard_in(self.project, claude("Read", file_path=f"{self.project}/{name}")), "deny", name)
        for cmd in ("cat release_key/keyinfo.txt", "grep -r password release_key/", "ls release_key",
                    "cat 'app/release key backup/readme.md'"):
            self.assertEqual(guard_in(self.project, claude("Bash", command=cmd)), "ask", cmd)
        self.assertIsNone(guard_in(self.project, claude("Read", file_path=f"{self.project}/app/Main.kt")))

    def test_without_config_project_names_are_not_special(self):
        with tempfile.TemporaryDirectory() as empty:
            self.assertIsNone(guard_in(empty, claude("Read", file_path="/p/release_key/keyinfo.txt")))

    def test_broken_config_does_not_break_the_guard(self):
        (self.project / ".agentic" / "project.json").write_text("{ not json")
        self.assertIsNone(guard_in(self.project, claude("Read", file_path="/p/a.kt")))
        self.assertEqual(guard_in(self.project, claude("Read", file_path="/p/local.properties")), "deny")

    def test_editing_the_config_asks(self):
        payload = claude("Write", file_path=f"{self.project}/.agentic/project.json", content="{}")
        self.assertEqual(guard_in(self.project, payload), "ask")

    def test_deny_message_names_the_installed_skill_path(self):
        dest = self.project / ".claude" / "hooks" / "scripts"
        dest.mkdir(parents=True)
        (dest / "pre-tool-guard.py").write_text(GUARD.read_text())
        proc = subprocess.run([sys.executable, "-I", str(dest / "pre-tool-guard.py")], cwd=self.project, text=True,
                              input=json.dumps(claude("Bash", command="maestro test a.yaml")), capture_output=True)
        reason = json.loads(proc.stdout)["hookSpecificOutput"]["permissionDecisionReason"]
        self.assertIn("python3 .claude/skills/test-runner/scripts/suite-runner.py", reason)


class ApkSelection(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = load_runner()

    def make(self, root, *rel_paths):
        for i, rel in enumerate(rel_paths):
            p = pathlib.Path(root) / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(b"x")
            os.utime(p, (1000 + i, 1000 + i))

    def test_single_variant_is_picked(self):
        with tempfile.TemporaryDirectory() as d:
            self.make(d, "mobile/build/outputs/apk/dev/debug/My App - 1.0 (10).apk")
            self.assertEqual(self.m.find_debug_apk(search_dir=pathlib.Path(d)).name, "My App - 1.0 (10).apk")

    def test_several_variants_block_instead_of_guessing(self):
        with tempfile.TemporaryDirectory() as d:
            self.make(d, "mobile/build/outputs/apk/dev/debug/a.apk", "mobile/build/outputs/apk/production/debug/a.apk")
            with self.assertRaises(SystemExit) as ctx:
                self.m.find_debug_apk(search_dir=pathlib.Path(d))
            self.assertIn("apk_glob", str(ctx.exception))

    def test_apk_glob_selects_the_configured_variant(self):
        with tempfile.TemporaryDirectory() as d:
            self.make(d, "mobile/build/outputs/apk/dev/debug/a.apk", "mobile/build/outputs/apk/production/debug/a.apk")
            found = self.m.find_debug_apk(search_dir=pathlib.Path(d), apk_glob="mobile/build/outputs/apk/dev/debug/*.apk")
            self.assertEqual(found.parent.parent.name, "dev")
            self.assertIsNone(self.m.find_debug_apk(search_dir=pathlib.Path(d), apk_glob="nope/*.apk"))

    def test_config_is_read_and_tolerates_garbage(self):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            self.assertEqual(self.m.load_project_config(root), {})
            (root / ".agentic").mkdir()
            (root / ".agentic" / "project.json").write_text('{"app_pkg": "com.acme"}')
            self.assertEqual(self.m.load_project_config(root)["app_pkg"], "com.acme")
            (root / ".agentic" / "project.json").write_text("[1]")
            self.assertEqual(self.m.load_project_config(root), {})


class Installer(unittest.TestCase):
    def install(self, project, *flags):
        return subprocess.run(["bash", str(ROOT / "install.sh"), "--project", str(project), "--target", "claude",
                               "--no-gitignore", *flags], capture_output=True, text=True)

    def test_copied_skills_point_at_installed_scripts_and_reinstall_is_quiet(self):
        with tempfile.TemporaryDirectory() as d:
            project = pathlib.Path(d)
            self.assertEqual(self.install(project).returncode, 0)
            skill = (project / ".claude/skills/test-runner/SKILL.md").read_text(encoding="utf-8")
            self.assertIn("python3 .claude/skills/test-runner/scripts/suite-runner.py", skill)
            self.assertIn("Bash(python3 .claude/skills/test-runner/scripts/*)", skill)
            self.assertNotIn("python3 skills/", skill)
            self.assertTrue((project / ".claude/skills/test-runner/scripts/suite-runner.py").is_file())

            config = project / ".agentic/project.json"
            self.assertEqual(json.loads(config.read_text())["secret_paths"], [])
            config.write_text('{"app_pkg": "com.acme"}')
            self.assertEqual(self.install(project).returncode, 0)
            self.assertEqual(json.loads(config.read_text()), {"app_pkg": "com.acme"})
            self.assertFalse((project / ".agentic-install-backups").exists(), "an unchanged reinstall must not back up")

    def test_gitignore_block_is_written_once_and_a_pre_rename_block_counts(self):
        run = lambda p: subprocess.run(["bash", str(ROOT / "install.sh"), "--project", str(p), "--target", "claude"],
                                       capture_output=True, text=True)
        with tempfile.TemporaryDirectory() as d:
            project = pathlib.Path(d)
            self.assertEqual(run(project).returncode, 0)
            gi = (project / ".gitignore").read_text()
            self.assertIn("# >>> agentic-sdlc >>>", gi)
            self.assertEqual(run(project).returncode, 0)
            self.assertEqual((project / ".gitignore").read_text(), gi, "a second install must not add the block again")
        with tempfile.TemporaryDirectory() as d:
            project = pathlib.Path(d)
            legacy = "# >>> android-agentic-sdlc >>>\n.worktrees/\n# <<< android-agentic-sdlc <<<\n"
            (project / ".gitignore").write_text(legacy)
            self.assertEqual(run(project).returncode, 0)
            self.assertEqual((project / ".gitignore").read_text(), legacy, "a block from before the rename is kept as is")

    def test_symlink_mode_leaves_sources_untouched(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(self.install(pathlib.Path(d), "--symlink").returncode, 0)
            self.assertTrue((pathlib.Path(d) / ".claude/skills/test-runner").is_symlink())
        self.assertIn("python3 skills/test-runner", (ROOT / "skills/test-runner/SKILL.md").read_text(encoding="utf-8"))


class WorktreeInitializer(unittest.TestCase):
    def test_tracked_files_are_left_alone(self):
        with tempfile.TemporaryDirectory() as d:
            repo = pathlib.Path(d).resolve() / "repo"
            (repo / "app").mkdir(parents=True)
            (repo / "app" / "google-services.json").write_text("{}")
            (repo / "gradle.properties").write_text("org.gradle.daemon=true\n")
            (repo / ".gitignore").write_text("local.properties\n")
            git(repo, "init", "-q")
            git(repo, "add", "-A")
            git(repo, "commit", "-qm", "init")
            (repo / "local.properties").write_text("sdk.dir=/x\n")

            proc = subprocess.run([sys.executable, str(ROOT / "scripts/init_worktree.py"), "T-1"], cwd=repo,
                                  capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            wt = repo / ".worktrees" / "T-1"
            status = lambda cwd: subprocess.run(["git", "status", "--porcelain"], cwd=cwd, capture_output=True, text=True).stdout
            self.assertEqual(status(wt), "", "worktree must start clean")
            self.assertEqual(status(repo), "", "main checkout must stay clean")
            self.assertFalse((wt / "app" / "google-services.json").is_symlink())
            self.assertTrue((wt / "local.properties").is_symlink())
            self.assertEqual((repo / ".gitignore").read_text(), "local.properties\n")


if __name__ == "__main__":
    unittest.main()
