#!/usr/bin/env python3
"""Tests for the guard hook, the Claude settings merger and the hardened bits of suite-runner.py.

Run:  python3 -m unittest discover -s tests -v        (stdlib only, no device / adb / maestro needed)
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parent.parent
GUARD = ROOT / "hooks" / "scripts" / "pre-tool-guard.py"
REGISTER = ROOT / "scripts" / "register-claude-hooks.py"
RUNNER = ROOT / "skills" / "test-runner" / "scripts" / "suite-runner.py"


def run_guard(payload, raw: str | None = None):
    proc = subprocess.run(
        [sys.executable, "-I", str(GUARD)],
        input=raw if raw is not None else json.dumps(payload),
        capture_output=True,
        text=True,
        env={k: v for k, v in os.environ.items() if k != "SUITE_RUNNER_ALLOW_HEADLESS"},
    )
    return proc


def claude(tool, **tool_input):
    return {"tool_name": tool, "tool_input": tool_input}


def decision(proc):
    """None when the guard stayed silent (= no objection), else the permissionDecision."""
    assert proc.returncode == 0, proc.stderr
    if not proc.stdout.strip():
        return None
    return json.loads(proc.stdout)["hookSpecificOutput"]["permissionDecision"]


class GuardClaudeProtocol(unittest.TestCase):
    def test_silence_means_no_objection(self):
        for p in (claude("Bash", command="ls -la"), claude("Bash", command="./gradlew assembleDebug"),
                  claude("Bash", command="git status"), claude("Glob", pattern="*.kt")):
            self.assertIsNone(decision(run_guard(p)), p)

    def test_output_uses_documented_schema(self):
        proc = run_guard(claude("Write", file_path="/p/app/domain/Foo.kt", content="import android.os.Bundle\n"))
        out = json.loads(proc.stdout)
        self.assertEqual(set(out), {"hookSpecificOutput"})
        self.assertEqual(out["hookSpecificOutput"]["hookEventName"], "PreToolUse")
        self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "deny")
        self.assertIn("domain-purity-guard", out["hookSpecificOutput"]["permissionDecisionReason"])

    def test_domain_purity(self):
        self.assertEqual(decision(run_guard(claude("Write", file_path="/p/domain/A.kt", content="import androidx.core.X"))), "deny")
        self.assertEqual(decision(run_guard(claude("Edit", file_path="/p/domain/A.kt", new_string="import android.os.X"))), "deny")
        self.assertIsNone(decision(run_guard(claude("Write", file_path="/p/domain/A.kt", content="import kotlin.math.abs"))))
        self.assertIsNone(decision(run_guard(claude("Write", file_path="/p/ui/A.kt", content="import android.os.Bundle"))))

    def test_multiedit_cannot_bypass_domain_purity(self):
        p = claude("MultiEdit", file_path="/p/domain/A.kt", edits=[
            {"old_string": "a", "new_string": "ok"}, {"old_string": "b", "new_string": "import android.os.Bundle"}])
        self.assertEqual(decision(run_guard(p)), "deny")

    def test_maestro_static_gate(self):
        good = "appId: x\n---\n- assertVisible: \"Hi\"\n"
        self.assertIsNone(decision(run_guard(claude("Write", file_path="/p/.maestro/01-a/ac-01-login.yaml", content=good))))
        self.assertEqual(decision(run_guard(claude("Write", file_path="/p/.maestro/01-a/bad.yaml", content=good))), "deny")
        self.assertEqual(decision(run_guard(claude("Write", file_path="/p/.maestro/01-a/ac-01-x.yaml",
                                                   content="- tapOn:\n    point: 10, 20\n- assertVisible: a\n"))), "deny")
        self.assertEqual(decision(run_guard(claude("Write", file_path="/p/.maestro/01-a/ac-01-x.yaml", content="- tapOn: a\n"))), "deny")
        self.assertIsNone(decision(run_guard(claude("Write", file_path="/p/.maestro/_login.yaml", content="- tapOn: a\n"))))

    def test_raw_maestro_test_blocked_even_when_wrapped(self):
        for cmd in ("maestro test x.yaml", "bash -c \"maestro test x.yaml\"", "sh -c 'maestro test x.yaml'",
                    "~/.maestro/bin/maestro --device emulator-5554 test x.yaml", "cd a && maestro test .maestro/"):
            self.assertEqual(decision(run_guard(claude("Bash", command=cmd))), "deny", cmd)

    def test_runner_and_maestro_paths_not_false_positive(self):
        for cmd in ("python3 skills/test-runner/scripts/suite-runner.py .maestro/PAY-1/ -m step",
                    "ls .maestro/PAY-1/test", "cat .maestro/01-a/ac-01-x.yaml", "maestro --version"):
            self.assertIsNone(decision(run_guard(claude("Bash", command=cmd))), cmd)

    def test_destructive_and_outward_commands_ask(self):
        for cmd in ("git push", "git push origin fix/PAY-1", "git push -f", "git push --force-with-lease",
                    "git reset --hard HEAD~1", "git clean -fd", "adb uninstall com.x", "adb -s emulator-5554 uninstall com.x"):
            self.assertEqual(decision(run_guard(claude("Bash", command=cmd))), "ask", cmd)

    def test_secrets_guard_file_tools(self):
        for path in ("/p/keystore.properties", "/p/app/google-services.json", "/p/release.jks", "/p/.env", "/p/.env.production",
                     "/p/secrets.properties", "/p/local.properties"):
            self.assertEqual(decision(run_guard(claude("Read", file_path=path))), "deny", path)
            self.assertEqual(decision(run_guard(claude("Edit", file_path=path, new_string="x"))), "deny", path)
        self.assertIsNone(decision(run_guard(claude("Read", file_path="/p/.env.example"))))
        self.assertIsNone(decision(run_guard(claude("Read", file_path="/p/app/src/Main.kt"))))

    def test_secrets_guard_shell_asks(self):
        for cmd in ("cat keystore.properties", "grep -n key ./app/google-services.json", "cp secrets.properties /tmp/x",
                    "head -3 \"signing/release.jks\"", "source .env"):
            self.assertEqual(decision(run_guard(claude("Bash", command=cmd))), "ask", cmd)
        self.assertIsNone(decision(run_guard(claude("Bash", command="cat .env.example"))))
        self.assertIsNone(decision(run_guard(claude("Bash", command="cat .gitignore README.md"))))

    def test_malformed_payload_fails_open_but_not_silently(self):
        proc = run_guard(None, raw="garbage")
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(proc.stdout.strip(), "")
        self.assertIn("guard skipped", proc.stderr)


class GuardLegacyProtocol(unittest.TestCase):
    def test_antigravity_payload_keeps_legacy_decision_field(self):
        deny = run_guard({"toolCall": {"name": "write_file", "args": {"Path": "/p/domain/A.kt", "Content": "import android.os.X"}}})
        self.assertEqual(json.loads(deny.stdout)["decision"], "deny")
        allow = run_guard({"toolCall": {"name": "run_command", "args": {"CommandLine": "ls"}}})
        self.assertEqual(json.loads(allow.stdout), {"decision": "allow"})
        ask = run_guard({"toolCall": {"name": "run_command", "args": {"CommandLine": "git push -f"}}})
        self.assertEqual(json.loads(ask.stdout)["decision"], "force_ask")


class RegisterClaudeHooks(unittest.TestCase):
    def run_register(self, settings: pathlib.Path, *extra):
        return subprocess.run([sys.executable, "-I", str(REGISTER), str(settings), *extra], capture_output=True, text=True)

    def test_merge_is_nondestructive_idempotent_and_backed_up(self):
        with tempfile.TemporaryDirectory() as d:
            f = pathlib.Path(d) / ".claude" / "settings.json"
            f.parent.mkdir()
            original = {
                "model": "sonnet",
                "permissions": {"allow": ["Bash(ls)"], "deny": ["Read(./x)"]},
                "hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "echo mine"}]}],
                          "Stop": [{"hooks": [{"type": "command", "command": "echo done"}]}]},
            }
            f.write_text(json.dumps(original))
            self.assertEqual(self.run_register(f).returncode, 0)
            once = json.loads(f.read_text())
            self.assertEqual(self.run_register(f).returncode, 0)
            twice = json.loads(f.read_text())
            self.assertEqual(once, twice, "second run must not duplicate anything")

            self.assertEqual(once["model"], "sonnet")
            self.assertEqual(once["permissions"]["allow"], ["Bash(ls)"])
            self.assertIn("Read(./x)", once["permissions"]["deny"])
            self.assertIn("Read(**/keystore.properties)", once["permissions"]["deny"])
            self.assertEqual(once["hooks"]["Stop"], original["hooks"]["Stop"])
            groups = once["hooks"]["PreToolUse"]
            self.assertEqual(len(groups), 2)
            self.assertEqual(groups[0]["hooks"][0]["command"], "echo mine")
            self.assertIn("pre-tool-guard.py", groups[1]["hooks"][0]["command"])
            self.assertIn("$CLAUDE_PROJECT_DIR/.claude", groups[1]["hooks"][0]["command"])
            self.assertTrue(list(f.parent.glob("settings.json.bak-*")), "original must be backed up")

    def test_global_scope_points_to_home(self):
        with tempfile.TemporaryDirectory() as d:
            f = pathlib.Path(d) / "settings.json"
            self.assertEqual(self.run_register(f, "--global").returncode, 0)
            cmd = json.loads(f.read_text())["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
            self.assertIn("$HOME/.claude/hooks/scripts/pre-tool-guard.py", cmd)
            self.assertNotIn("CLAUDE_PROJECT_DIR", cmd)

    def test_invalid_json_aborts_without_touching_file(self):
        with tempfile.TemporaryDirectory() as d:
            f = pathlib.Path(d) / "settings.json"
            f.write_text("{ not json")
            proc = self.run_register(f)
            self.assertNotEqual(proc.returncode, 0)
            self.assertEqual(f.read_text(), "{ not json")

    def test_dry_run_writes_nothing(self):
        with tempfile.TemporaryDirectory() as d:
            f = pathlib.Path(d) / "settings.json"
            self.assertEqual(self.run_register(f, "--dry-run").returncode, 0)
            self.assertFalse(f.exists())

    def test_snippet_command_never_blocks_when_script_missing(self):
        """A missing script must give exit 1 (non-blocking), never python's exit 2 (which would block every tool call)."""
        snippet = json.loads((ROOT / "hooks" / "claude-settings.snippet.json").read_text())
        cmd = snippet["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
        with tempfile.TemporaryDirectory() as d:
            proc = subprocess.run(["bash", "-c", cmd], capture_output=True, text=True, env={**os.environ, "CLAUDE_PROJECT_DIR": d})
            self.assertEqual(proc.returncode, 1)
            self.assertIn("NOT active", proc.stderr)

    def test_snippet_command_runs_installed_guard(self):
        snippet = json.loads((ROOT / "hooks" / "claude-settings.snippet.json").read_text())
        cmd = snippet["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
        with tempfile.TemporaryDirectory() as d:
            dest = pathlib.Path(d) / ".claude" / "hooks" / "scripts"
            dest.mkdir(parents=True)
            (dest / "pre-tool-guard.py").write_text(GUARD.read_text())
            payload = json.dumps(claude("Read", file_path="/p/keystore.properties"))
            proc = subprocess.run(["bash", "-c", cmd], input=payload, capture_output=True, text=True,
                                  env={**os.environ, "CLAUDE_PROJECT_DIR": d})
            self.assertEqual(json.loads(proc.stdout)["hookSpecificOutput"]["permissionDecision"], "deny")


def load_runner():
    spec = importlib.util.spec_from_file_location("suite_runner_under_test", RUNNER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class SuiteRunnerHardening(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = load_runner()

    def test_redact_scrubs_common_secrets(self):
        src = ("Authorization: Bearer abcDEF1234567890xyz\n"
               "token=sk_live_1234567890 password: hunter2 \"api_key\":\"AKIA1234567890\"\n"
               "user jane.doe@example.com jwt eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.dBjftJeZ4CVPmB92K27uhbUJU1p1r_wW1gFWFOEjXk\n"
               "plain line stays")
        out = self.m.redact(src)
        for leaked in ("abcDEF1234567890xyz", "sk_live_1234567890", "hunter2", "AKIA1234567890", "jane.doe@example.com", "dBjftJeZ4CVP"):
            self.assertNotIn(leaked, out)
        self.assertIn("plain line stays", out)

    def test_issue_report_redacts_input_text_and_never_overwrites(self):
        with tempfile.TemporaryDirectory() as d:
            flow = pathlib.Path(d) / "ac-01-login.yaml"
            flow.write_text("- tapOn: Login\n- inputText: \"S3cretPassw0rd!\"\n- assertVisible: Home\n")
            meta = {"ac": "AC-01", "title": "Login", "path": str(flow)}
            issues = os.path.join(d, "issues")
            err = "Assertion failed token=abc123456789 for jane@example.com"
            paths = {self.m.generate_issue_report(meta, err, {}, issues) for _ in range(3)}
            self.assertEqual(len(paths), 3, "each report needs its own file")
            body = pathlib.Path(sorted(paths)[0]).read_text()
            self.assertNotIn("S3cretPassw0rd!", body)
            self.assertNotIn("abc123456789", body)
            self.assertNotIn("jane@example.com", body)
            self.assertIn("<redacted>", body)
            self.assertEqual((pathlib.Path(issues) / ".gitignore").read_text().splitlines()[-1], "*")

    def test_ensure_private_dir_ignore_flag(self):
        with tempfile.TemporaryDirectory() as d:
            self.m.ensure_private_dir(os.path.join(d, "e2e-runs"))
            self.m.ensure_private_dir(os.path.join(d, "custom"), ignore_all=False)
            self.assertTrue(os.path.exists(os.path.join(d, "e2e-runs", ".gitignore")))
            self.assertFalse(os.path.exists(os.path.join(d, "custom", ".gitignore")))

    def _fake_maestro(self, d, body, code):
        script = pathlib.Path(d) / "fake-maestro"
        script.write_text(f"#!/bin/sh\ncat <<'EOF'\n{body}\nEOF\nexit {code}\n")
        script.chmod(0o755)
        return str(script)

    def test_pass_fail_detection(self):
        cases = [
            # (stdout, exit code, expected pass)
            ("Flow passed\n[Passed] ac-01 (1s)", 0, True),
            ("✓ Launch app\n✓ Tap on Login\n❌ Assertion is false: Home is visible", 1, False),   # early ✓ must not rescue it
            ("✓ Launch app\nPASSED step 1\nelement not found", 1, False),
            ("Passed: 1\nFailed: 0", 1, True),                                                        # crash on shutdown only
            ("Passed: 1\nFailed: 1", 1, False),
            ("COMPLETED", 1, False),
        ]
        for body, code, expect in cases:
            with tempfile.TemporaryDirectory() as d:
                res = self.m.run_maestro_flow(self._fake_maestro(d, body, code), "emulator-5554", "x.yaml", os.path.join(d, "dbg"))
                self.assertEqual(res["passed"], expect, (body, code))

    def test_never_auto_selects_physical_device(self):
        env = {k: v for k, v in os.environ.items() if k != "ANDROID_SERIAL"}  # a serial in the env would count as explicit
        with mock.patch.dict(os.environ, env, clear=True), \
             mock.patch.object(self.m, "run_adb", return_value="List of devices attached\nR58M12345\tdevice\n"):
            with self.assertRaises(SystemExit) as cm:
                self.m.detect_device(None, enable_lock=False)
            self.assertIn("physical", str(cm.exception))
        both = "List of devices attached\nR58M12345\tdevice\nemulator-5556\tdevice\n"
        with mock.patch.dict(os.environ, env, clear=True), mock.patch.object(self.m, "run_adb", return_value=both):
            self.assertEqual(self.m.detect_device(None, enable_lock=False), "emulator-5556")
            self.assertEqual(self.m.detect_device("R58M12345", enable_lock=False), "R58M12345")  # explicit is honoured

    def test_lock_dir_is_per_user(self):
        self.assertNotEqual(str(self.m.DEVICE_LOCK_DIR), "/tmp/android_device_locks")
        self.assertIn("android_device_locks_", self.m.DEVICE_LOCK_DIR.name)

    def test_app_pkg_is_required(self):
        with tempfile.TemporaryDirectory() as d:
            flows = pathlib.Path(d) / "flows"
            flows.mkdir()
            (flows / "ac-01-a.yaml").write_text("- assertVisible: a\n")
            env = {k: v for k, v in os.environ.items() if not k.startswith("ANDROID_APP") and k != "ANDROID_SPLASH_ACTIVITY"}
            proc = subprocess.run([sys.executable, "-I", str(RUNNER), str(flows), "--headless"], capture_output=True, text=True, env=env, cwd=d)
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("no app package configured", proc.stdout + proc.stderr)

    def test_open_terminal_command_is_injection_safe(self):
        """Hostile target name must reach the child as ONE argv item and must not execute anything."""
        with tempfile.TemporaryDirectory() as d:
            # Injected commands use relative names; the test runs with cwd=d so a successful injection would land here.
            hostile = "fl ows;touch PWNED;$(touch PWNED2)`touch PWNED3`;echo $HOME"
            flows = pathlib.Path(d) / hostile
            flows.mkdir()
            (flows / "ac-01-a.yaml").write_text("- assertVisible: a\n")

            argv = ["suite-runner.py", str(flows), "--open-terminal", "--app-pkg", "com.x", "--no-token-track", "--skip-preflight"]
            buf = io.StringIO()
            before = os.getcwd()
            os.chdir(d)
            try:
                with mock.patch.object(sys, "argv", argv), \
                     mock.patch.object(self.m, "detect_device", return_value="emulator-5554"), \
                     mock.patch.object(self.m, "MAESTRO", "/bin/echo"), \
                     mock.patch.object(self.m.subprocess, "run", return_value=mock.Mock(returncode=0)), \
                     contextlib.redirect_stdout(buf):
                    self.assertEqual(self.m.main(), 0)
            finally:
                os.chdir(before)

            line = next(l for l in buf.getvalue().splitlines() if "Command executing:" in l)
            cmd = line.split("Command executing: ", 1)[1]
            # Execute the exact string the Terminal would run, with `python3` replaced by an argv printer.
            shell = 'python3() { printf "ARG<%s>\\n" "$@"; }\n' + cmd
            proc = subprocess.run(["bash", "-c", shell], capture_output=True, text=True, cwd=d)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            args_out = [l[4:-1] for l in proc.stdout.splitlines() if l.startswith("ARG<")]
            self.assertIn(str(flows), args_out[1:], "hostile path must arrive intact as a single argument")
            self.assertEqual([p.name for p in pathlib.Path(d).iterdir() if p.name.startswith("PWNED")], [],
                             "shell metacharacters were executed")

    def test_control_characters_rejected_for_terminal(self):
        with tempfile.TemporaryDirectory() as d:
            flows = pathlib.Path(d) / "flows"
            flows.mkdir()
            (flows / "ac-01-a.yaml").write_text("- assertVisible: a\n")
            argv = ["suite-runner.py", str(flows), "--open-terminal", "--app-pkg", "com.x\nboom", "--no-token-track", "--skip-preflight"]
            with mock.patch.object(sys, "argv", argv), \
                 mock.patch.object(self.m, "detect_device", return_value="emulator-5554"), \
                 mock.patch.object(self.m, "MAESTRO", "/bin/echo"), \
                 contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaises(SystemExit) as cm:
                    self.m.main()
            self.assertIn("control characters", str(cm.exception))

    def test_file_sha1_tracks_content(self):
        with tempfile.TemporaryDirectory() as d:
            f = pathlib.Path(d) / "a.yaml"
            f.write_text("one")
            h1 = self.m.file_sha1(str(f))
            f.write_text("two")
            self.assertNotEqual(h1, self.m.file_sha1(str(f)))
            self.assertEqual(self.m.file_sha1(str(f) + ".missing"), "")


if __name__ == "__main__":
    unittest.main()
