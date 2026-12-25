#!/usr/bin/env python3
"""CodeGraph integration: the pinned CLI wrapper and the guard around the raw tool (no CodeGraph needed)."""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

from test_pre_tool_guard import ROOT, claude, decision, run_guard

WRAPPER = ROOT / "skills" / "guard-blast" / "scripts" / "cg.py"

# Stand-in mimicking CodeGraph 1.6.4: JSON results; "not found" is plain text with exit 0.
FAKE = """#!{python}
import json, os, pathlib, sys
args = sys.argv[1:]
with open(os.environ["FAKE_LOG"], "a") as f:
    f.write(json.dumps({{"args": args, "env": {{k: v for k, v in os.environ.items() if k.startswith(("CODEGRAPH_", "DO_NOT"))}}}}) + "\\n")
def hit(name, path, **extra):
    return dict({{"name": name, "kind": "method", "filePath": path, "startLine": 3, "source": "SECRET-SOURCE"}}, **extra)
if args == ["--version"]:
    print(os.environ.get("FAKE_VERSION", "1.6.4"))
elif args[0] == "init":
    os.makedirs(".codegraph", exist_ok=True); pathlib.Path(".codegraph/codegraph.db").touch()
elif args[0] == "sync":
    sys.exit(int(os.environ.get("FAKE_SYNC_EXIT", "0")))
elif args[0] == "query":
    found = lambda kind, name, path, **extra: {{"node": dict(hit(name, path), kind=kind, qualifiedName="app::" + name, **extra), "score": 9.0}}
    rows = [] if "Nothing" in args else [
        found("class", "DiscountCalculator", "app/pricing/DiscountCalculator.kt"),
        found("file", "DiscountCalculator.kt", "app/pricing/DiscountCalculator.kt"),
        found("method", "applyDiscount", "app/pricing/DiscountCalculator.kt", signature="(total: Double): Double"),
        found("function", "helper", ".claude/skills/x.py"), found("import", "Discount", "app/cart/Cart.kt")]
    print("not json" if "Broken" in args else json.dumps(rows))
elif "Missing" in args:
    print('Symbol "Missing" not found')
elif args[0] == "affected":
    print(json.dumps({{"changedFiles": args[1:], "affectedTests": ["app/src/test/FooTest.kt"]}}))
elif "Empty" in args:
    print(json.dumps({{"callers": [], "ambiguous": False}}))
else:
    rows = [hit("invoke", "app/UseCase.kt"), hit("helper", ".claude/skills/x.py"), hit("copy", ".worktrees/w/A.kt")]
    key = "affected" if args[0] == "impact" else args[0]
    print(json.dumps({{key: rows, "ambiguous": "Twice" in args, "truncated": False}}))
"""


class Wrapper(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = pathlib.Path(self.tmp.name)
        self.repo = base / "app"
        self.repo.mkdir()
        subprocess.run(["git", "init", "-q", str(self.repo)], check=True)
        self.fake = base / "codegraph"
        self.fake.write_text(FAKE.format(python=sys.executable))
        self.fake.chmod(0o755)
        self.log = base / "calls.jsonl"

    def tearDown(self):
        self.tmp.cleanup()

    def cg(self, *args, **env):
        full = {**os.environ, "CODEGRAPH_BIN": str(self.fake), "FAKE_LOG": str(self.log), **env}
        return subprocess.run([sys.executable, str(WRAPPER), *args], cwd=self.repo, env=full, capture_output=True, text=True)

    def calls(self):
        return [json.loads(l) for l in self.log.read_text().splitlines()] if self.log.exists() else []

    def commands(self):
        return [c["args"][0] for c in self.calls() if c["args"] != ["--version"]]

    def test_index_stays_local_and_offline(self):
        self.assertEqual(self.cg("index").returncode, 0)
        init = [c for c in self.calls() if c["args"][0] == "init"][0]
        self.assertIn("--local-only", init["args"])
        for key, value in (("CODEGRAPH_TELEMETRY", "0"), ("DO_NOT_TRACK", "1"), ("CODEGRAPH_NO_UPDATE_CHECK", "1"),
                           ("CODEGRAPH_NO_DAEMON", "1"), ("CODEGRAPH_NO_DOWNLOAD", "1")):
            self.assertEqual(init["env"].get(key), value, key)
        self.cg("index")
        self.assertEqual(self.commands(), ["init", "sync"])

    def test_query_syncs_first_and_never_prints_source(self):
        self.cg("index")
        proc = self.cg("impact", "find", "--file", "a/Repo.kt")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(self.commands()[-2:], ["sync", "impact"])
        self.assertIn("invoke", proc.stdout)
        self.assertIn("app/UseCase.kt:3", proc.stdout)
        self.assertNotIn("SECRET-SOURCE", proc.stdout)
        self.assertNotIn(".claude/", proc.stdout)
        self.assertNotIn(".worktrees/", proc.stdout)
        self.assertEqual(self.cg("callers", "find").returncode, 0)

    def test_stale_index_is_not_queried(self):
        self.cg("index")
        self.assertEqual(self.cg("impact", "find", FAKE_SYNC_EXIT="1").returncode, 3)
        self.assertNotIn("impact", self.commands())

    def test_not_found_empty_and_ambiguous_are_explicit(self):
        self.cg("index")
        self.assertEqual(self.cg("impact", "Missing").returncode, 1)
        empty = self.cg("callers", "Empty")
        self.assertEqual(empty.returncode, 0)
        self.assertIn("not proof", empty.stdout)
        self.assertIn("--file", self.cg("impact", "Twice").stdout)

    def test_affected_defaults_to_uncommitted_and_untracked_files(self):
        git = ["git", "-C", str(self.repo), "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
        (self.repo / "A.kt").write_text("a\n")
        (self.repo / "B.kt").write_text("b\n")
        subprocess.run(git + ["add", "."], check=True)
        subprocess.run(git + ["commit", "-qm", "fixture"], check=True)
        (self.repo / "A.kt").write_text("changed\n")
        (self.repo / "B.kt").write_text("changed\n")
        subprocess.run(git + ["add", "B.kt"], check=True)
        (self.repo / "New.kt").write_text("n\n")
        self.cg("index")
        proc = self.cg("affected")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        sent = [c["args"] for c in self.calls() if c["args"][0] == "affected"][0]
        for name in ("A.kt", "B.kt", "New.kt"):
            self.assertIn(name, sent)
        self.assertIn("FooTest.kt", proc.stdout)

    def test_find_lists_existing_symbols_without_source(self):
        self.cg("index")
        proc = self.cg("find", "discount calculator", "--kind", "class", "--limit", "5")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(self.commands()[-2:], ["sync", "query"])
        sent = [c["args"] for c in self.calls() if c["args"][0] == "query"][0]
        self.assertEqual(sent[:2], ["query", "discount calculator"])
        for flag, value in (("--kind", "class"), ("--limit", "5")):
            self.assertEqual(sent[sent.index(flag) + 1], value)
        self.assertIn("--json", sent)
        lines = proc.stdout.splitlines()
        self.assertIn("DiscountCalculator  [class]  app/pricing/DiscountCalculator.kt:3", lines)
        self.assertIn("applyDiscount  [method]  app/pricing/DiscountCalculator.kt:3  (total: Double): Double", lines)
        self.assertEqual(len(lines), 2, proc.stdout)  # no file / import rows, no agent tooling
        self.assertNotIn("SECRET-SOURCE", proc.stdout)

    def test_find_without_a_match_is_not_proof(self):
        self.cg("index")
        proc = self.cg("find", "Nothing")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("not proof", proc.stdout)
        self.assertEqual(self.cg("find", "Broken").returncode, 1)
        self.assertEqual(self.cg("find", "Nothing", FAKE_SYNC_EXIT="1").returncode, 3)

    def test_only_graph_subcommands_exist(self):
        for sub in ("node", "explore", "context", "query", "install", "upgrade", "telemetry"):
            self.assertEqual(self.cg(sub, "x").returncode, 2, sub)
        self.assertEqual(self.calls(), [])

    def test_unavailable_is_a_soft_failure(self):
        missing = self.cg("index", CODEGRAPH_BIN="/nonexistent/codegraph")
        self.assertEqual(missing.returncode, 3)
        self.assertIn("grep", missing.stderr)
        self.assertEqual(self.cg("index", FAKE_VERSION="9.9.9").returncode, 3)
        self.assertNotIn("init", self.commands())

    def test_query_without_index(self):
        self.assertEqual(self.cg("impact", "Foo").returncode, 2)


class RawToolGuard(unittest.TestCase):
    def test_raw_cli_is_denied(self):
        for cmd in ("codegraph node app/build.gradle.kts", "codegraph install", "codegraph explore x",
                    "npx @colbymchenry/codegraph", "npx -y @colbymchenry/codegraph@latest init",
                    "cd a && ~/.local/node/bin/codegraph node x", "bash -c 'codegraph upgrade'",
                    "node ./node_modules/@colbymchenry/codegraph/npm-shim.js node x"):
            self.assertEqual(decision(run_guard(claude("Bash", command=cmd))), "deny", cmd)

    def test_wrapper_and_mentions_pass(self):
        for cmd in ("python3 skills/guard-blast/scripts/cg.py index", "ls -a .codegraph", "grep -r codegraph README.md",
                    "echo codegraph", "npm view @colbymchenry/codegraph version", "gitnexus --version"):
            self.assertIsNone(decision(run_guard(claude("Bash", command=cmd))), cmd)

    def test_claude_settings_deny_mcp_server(self):
        deny = json.loads((ROOT / "hooks" / "claude-settings.snippet.json").read_text())["permissions"]["deny"]
        self.assertIn("mcp__codegraph", deny)
        self.assertNotIn("mcp__gitnexus", deny)


class SkillWording(unittest.TestCase):
    def test_gitnexus_is_fully_replaced(self):
        for path in ("skills", "hooks", "README.md", "README_VI.md"):
            root = ROOT / path
            files = [root] if root.is_file() else [p for p in root.rglob("*") if p.is_file() and p.suffix != ".pyc"]
            for f in files:
                self.assertNotIn("gitnexus", f.read_text(encoding="utf-8").lower(), str(f))

    def test_flows_check_for_an_existing_symbol_before_adding_one(self):
        for rel in ("skills/guard-blast/SKILL.md", "skills/flow-task/SKILL.md", "skills/flow-bug/SKILL.md"):
            text = (ROOT / rel).read_text(encoding="utf-8")
            for phrase in ("cg.py find", "Duplicate check", "not proof"):
                self.assertIn(phrase, text, f"{rel}: {phrase}")
        for rel in ("skills/flow-task/SKILL.md", "skills/flow-bug/SKILL.md"):
            self.assertIn("Duplicates:", (ROOT / rel).read_text(encoding="utf-8"), rel)

    def test_reports_state_whether_codegraph_ran(self):
        for rel in ("skills/guard-blast/SKILL.md", "skills/flow-task/SKILL.md", "skills/flow-bug/SKILL.md"):
            self.assertIn("CodeGraph:", (ROOT / rel).read_text(encoding="utf-8"), rel)


if __name__ == "__main__":
    unittest.main()
