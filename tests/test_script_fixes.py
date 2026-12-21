#!/usr/bin/env python3
"""Pre-release fixes in the helper scripts: suite-runner locking, interrupts, resume, reports; run-task; context; validate-flow.

Run:  python3 -m unittest discover -s tests -v        (stdlib only; adb / maestro / osascript are faked)
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import pathlib
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

from test_pre_tool_guard import ROOT, RUNNER, load_runner

RUN_TASK = ROOT / "skills" / "test-runner" / "scripts" / "run-task.py"
CONTEXT = ROOT / "skills" / "context-init" / "scripts" / "context.py"
VALIDATE = ROOT / "skills" / "test-author" / "scripts" / "validate-flow.py"
DEVICE = "emulator-5554"

FAKE_ADB = """#!/bin/sh
case "$*" in
  devices) printf 'List of devices attached\\nemulator-5554\\tdevice\\n';;
  *get-state*) echo device;;
  *"pm path"*) echo package:/data/app/x.apk;;
  *dumpsys*) echo "lastUpdateTime=2026-01-01 10:00:00";;
esac
exit 0
"""
# A flow whose path contains "slow" blocks (so the run can be interrupted); every other flow passes.
FAKE_MAESTRO = """#!/bin/sh
case "$*" in
  *slow*) touch "$FAKE_MAESTRO_MARK"; exec sleep 30;;
esac
echo "Passed: 1"
exit 0
"""


def dead_pid() -> int:
    proc = subprocess.Popen(["true"])
    proc.wait()
    return proc.pid


def git(cwd, *args):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=cwd, check=True, capture_output=True)


class Harness:
    """Fake SDK (adb), fake maestro, private HOME and TMPDIR (so the device lock dir is private too)."""

    def __init__(self, base: pathlib.Path):
        self.base = base
        tools = base / "sdk" / "platform-tools"
        tools.mkdir(parents=True)
        (tools / "adb").write_text(FAKE_ADB)
        (tools / "adb").chmod(0o755)
        mbin = base / "home" / ".maestro" / "bin"
        mbin.mkdir(parents=True)
        (mbin / "maestro").write_text(FAKE_MAESTRO)
        (mbin / "maestro").chmod(0o755)
        self.tmpdir = base / "tmpdir"
        self.tmpdir.mkdir()
        self.mark = base / "maestro-started"
        drop = ("CLAUDECODE", "ANTIGRAVITY_CONVERSATION_ID", "ANDROID_SERIAL", "ANDROID_APP_PKG",
                "ANDROID_SPLASH_ACTIVITY", "ANDROID_SDK_ROOT", "CLAUDE_TRANSCRIPT_PATH")
        self.env = {k: v for k, v in os.environ.items() if k not in drop}
        self.env.update(HOME=str(base / "home"), ANDROID_HOME=str(base / "sdk"), TMPDIR=str(self.tmpdir),
                        SUITE_RUNNER_ALLOW_HEADLESS="1", FAKE_MAESTRO_MARK=str(self.mark))

    def argv(self, *args):
        return [sys.executable, "-I", str(RUNNER), *args, "--headless", "--app-pkg", "com.x", "--skip-preflight",
                "--no-token-track", "--no-reset"]

    def run(self, *args, cwd=None):
        return subprocess.run(self.argv(*args), cwd=cwd or self.base, env=self.env, capture_output=True, text=True,
                              timeout=60)

    def lock_files(self):
        return list(self.tmpdir.glob("android_device_locks_*/*.lock"))


class LockCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = load_runner()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.lock_dir = pathlib.Path(self.tmp.name) / "locks"
        patcher = mock.patch.object(self.m, "DEVICE_LOCK_DIR", self.lock_dir)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self.tmp.cleanup)

    def lock_file(self):
        return self.lock_dir / f"{DEVICE}.lock"

    def write_lock(self, **data):
        self.lock_dir.mkdir(parents=True, exist_ok=True)
        self.lock_file().write_text(json.dumps({"device_id": DEVICE, "acquired_at": time.time(), **data}))

    def read_lock(self):
        return json.loads(self.lock_file().read_text())


class DeviceLockIsAtomic(LockCase):
    def test_lock_of_a_live_process_is_not_overwritten(self):
        self.write_lock(pid=os.getppid(), target="other")
        self.assertFalse(self.m.acquire_device_lock(DEVICE, "mine"))
        self.assertEqual(self.read_lock()["pid"], os.getppid())

    def test_own_lock_counts_as_acquired(self):
        self.assertTrue(self.m.acquire_device_lock(DEVICE, "a"))
        self.assertTrue(self.m.acquire_device_lock(DEVICE, "a"))
        self.assertEqual(self.read_lock()["pid"], os.getpid())

    def test_stale_lock_is_reclaimed(self):
        self.write_lock(pid=dead_pid())
        self.assertTrue(self.m.acquire_device_lock(DEVICE))
        self.assertEqual(self.read_lock()["pid"], os.getpid())
        self.write_lock(pid=os.getppid(), acquired_at=time.time() - self.m.STALE_LOCK_AGE_SECONDS - 5)
        self.assertTrue(self.m.acquire_device_lock(DEVICE))

    def test_half_written_lock_is_not_treated_as_corrupt(self):
        self.lock_dir.mkdir(parents=True)
        self.lock_file().write_text('{"pid": 12')
        self.assertFalse(self.m.acquire_device_lock(DEVICE))
        self.assertTrue(self.lock_file().exists(), "a fresh unreadable lock may still be being written")
        old = time.time() - 120
        os.utime(self.lock_file(), (old, old))
        self.assertTrue(self.m.acquire_device_lock(DEVICE), "an old unreadable lock is corrupt and reclaimed")

    def test_concurrent_runners_get_one_lock(self):
        code = (
            "import importlib.util, pathlib, sys, time\n"
            "spec = importlib.util.spec_from_file_location('r', sys.argv[1])\n"
            "m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)\n"
            "m.DEVICE_LOCK_DIR = pathlib.Path(sys.argv[2])\n"
            "go, done = pathlib.Path(sys.argv[3]), pathlib.Path(sys.argv[4])\n"
            "print('ready', flush=True)\n"
            "while not go.exists(): time.sleep(0.001)\n"
            "print(m.acquire_device_lock('emulator-5554'), flush=True)\n"
            "while not done.exists(): time.sleep(0.01)\n"
        )
        go, done = pathlib.Path(self.tmp.name) / "go", pathlib.Path(self.tmp.name) / "done"
        procs = [subprocess.Popen([sys.executable, "-I", "-c", code, str(RUNNER), str(self.lock_dir), str(go), str(done)],
                                  stdout=subprocess.PIPE, text=True) for _ in range(8)]
        try:
            for p in procs:
                self.assertEqual(p.stdout.readline().strip(), "ready")
            go.touch()
            results = [p.stdout.readline().strip() for p in procs]
        finally:
            done.touch()
            for p in procs:
                p.wait(timeout=30)
                p.stdout.close()
        self.assertEqual(results.count("True"), 1, results)

    def test_detect_device_trusts_only_the_atomic_result(self):
        """A device that looks free but is taken by someone else between the check and the write is not ours."""
        devices = f"List of devices attached\n{DEVICE}\tdevice\n"
        env = {k: v for k, v in os.environ.items() if k != "ANDROID_SERIAL"}
        for explicit in (DEVICE, None):
            with mock.patch.dict(os.environ, env, clear=True), \
                 mock.patch.object(self.m, "run_adb", return_value=devices), \
                 mock.patch.object(self.m, "get_device_lock_info", return_value=None), \
                 mock.patch.object(self.m, "acquire_device_lock", return_value=False), \
                 mock.patch.object(self.m.time, "sleep"), \
                 contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaises(SystemExit) as cm:
                    self.m.detect_device(explicit, target="t")
                self.assertIn("BLOCKED", str(cm.exception))

    def test_busy_summary_survives_a_lock_released_meanwhile(self):
        devices = "List of devices attached\nemulator-5554\tdevice\nemulator-5556\tdevice\n"
        seen = set()

        def info(dev):  # held on the first look, gone on any later one
            if dev in seen:
                return None
            seen.add(dev)
            return {"pid": 4242}

        env = {k: v for k, v in os.environ.items() if k != "ANDROID_SERIAL"}
        with mock.patch.dict(os.environ, env, clear=True), \
             mock.patch.object(self.m, "run_adb", return_value=devices), \
             mock.patch.object(self.m, "get_device_lock_info", side_effect=info), \
             mock.patch.object(self.m, "acquire_device_lock", return_value=False), \
             mock.patch.object(self.m, "LOCK_TIMEOUT_SECONDS", 0), \
             contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaises(SystemExit) as cm:
                self.m.detect_device(None)
        self.assertIn("busy", str(cm.exception))


class LockHandoff(LockCase):
    def test_handoff_keeps_the_lock_until_the_child_takes_it(self):
        self.assertTrue(self.m.acquire_device_lock(DEVICE, "t"))
        self.m.mark_lock_handoff(DEVICE)
        self.assertGreater(self.read_lock()["handoff_until"], time.time())

        self.write_lock(pid=dead_pid(), handoff_until=time.time() + 60)  # parent already exited
        self.assertIsNotNone(self.m.get_device_lock_info(DEVICE), "a lock in handoff is not stale")
        self.assertFalse(self.m.acquire_device_lock(DEVICE, "intruder"))
        self.assertTrue(self.m.acquire_device_lock(DEVICE, "t", take_handoff=True))
        data = self.read_lock()
        self.assertEqual(data["pid"], os.getpid())
        self.assertNotIn("handoff_until", data)

    def test_expired_handoff_is_stale(self):
        self.write_lock(pid=dead_pid(), handoff_until=time.time() - 1)
        self.assertTrue(self.m.acquire_device_lock(DEVICE))

    def test_open_terminal_leaves_the_lock_in_handoff(self):
        with tempfile.TemporaryDirectory() as d:
            flows = pathlib.Path(d) / "flows"
            flows.mkdir()
            (flows / "ac-01-a.yaml").write_text("- assertVisible: a\n")
            argv = ["suite-runner.py", str(flows), "--open-terminal", "--app-pkg", "com.x", "--no-token-track",
                    "--skip-preflight", "--device", DEVICE]
            with mock.patch.dict(os.environ, {"TERM_PROGRAM": "Apple_Terminal"}), \
                 mock.patch.object(sys, "argv", argv), \
                 mock.patch.object(self.m, "run_adb", return_value=f"List of devices attached\n{DEVICE}\tdevice\n"), \
                 mock.patch.object(self.m, "MAESTRO", "/bin/echo"), \
                 mock.patch.object(self.m.subprocess, "run", return_value=mock.Mock(returncode=0)), \
                 contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(self.m.main(), 0)
        data = self.read_lock()
        self.assertEqual(data["pid"], os.getpid())
        self.assertGreater(data["handoff_until"], time.time())


class DeviceIdIsValidated(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = load_runner()

    def test_hostile_device_id_is_blocked_even_without_lock(self):
        devices = f"List of devices attached\n{DEVICE}\tdevice\n"
        env = {k: v for k, v in os.environ.items() if k != "ANDROID_SERIAL"}
        for bad in ('emu"; do shell script "touch /tmp/x', "a b", "x;rm -rf ~"):
            with mock.patch.dict(os.environ, env, clear=True), mock.patch.object(self.m, "run_adb", return_value=devices):
                with self.assertRaises(SystemExit) as cm:
                    self.m.detect_device(bad, enable_lock=False)
                self.assertIn("BLOCKED", str(cm.exception))
            with mock.patch.dict(os.environ, {**env, "ANDROID_SERIAL": bad}, clear=True), \
                 mock.patch.object(self.m, "run_adb", return_value=devices):
                with self.assertRaises(SystemExit):
                    self.m.detect_device(None, enable_lock=False)
        with mock.patch.dict(os.environ, env, clear=True), mock.patch.object(self.m, "run_adb", return_value=devices):
            for good in ("emulator-5554", "192.168.0.5:5555", "R58M12345", "adb-XYZ._adb-tls-connect._tcp"):
                self.assertEqual(self.m.detect_device(good, enable_lock=False), good)

    def test_monitor_title_is_escaped_for_applescript(self):
        with tempfile.TemporaryDirectory() as d:
            flows = pathlib.Path(d) / "flows"
            flows.mkdir()
            (flows / "ac-01-a.yaml").write_text("- assertVisible: a\n")
            for term in ("Apple_Terminal", "iTerm.app"):
                argv = ["suite-runner.py", str(flows), "--open-terminal", "--app-pkg", "com.x", "--no-token-track",
                        "--skip-preflight", "--no-device-lock"]
                run = mock.Mock(return_value=mock.Mock(returncode=0))
                with mock.patch.dict(os.environ, {"TERM_PROGRAM": term}), \
                     mock.patch.object(sys, "argv", argv), \
                     mock.patch.object(self.m, "detect_device", return_value='emu"x'), \
                     mock.patch.object(self.m, "MAESTRO", "/bin/echo"), \
                     mock.patch.object(self.m.subprocess, "run", run), \
                     contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(self.m.main(), 0)
                scripts = [c.args[0][2] for c in run.call_args_list if c.args and c.args[0][0] == "osascript"]
                self.assertTrue(scripts, term)
                for script in scripts:
                    self.assertNotIn('[emu"x', script, term)
                    self.assertIn('Test Monitor [emu\\"x]', script, term)


class SuiteRunnerEndToEnd(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = pathlib.Path(self.tmp.name).resolve()
        self.h = Harness(self.base)

    def test_sigterm_still_writes_the_summary_and_releases_the_lock(self):
        flows = self.base / "flows" / "01-x"
        flows.mkdir(parents=True)
        (flows / "ac-01-slow.yaml").write_text("- assertVisible: a\n")
        proc = subprocess.Popen(self.h.argv(str(flows.parent)), cwd=self.base, env=self.h.env,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        try:
            deadline = time.time() + 30
            while not self.h.mark.exists() and time.time() < deadline and proc.poll() is None:
                time.sleep(0.05)
            self.assertTrue(self.h.mark.exists(), "the flow never started")
            self.assertEqual(len(self.h.lock_files()), 1, "the device must be locked while the flow runs")
            proc.send_signal(signal.SIGTERM)
            out, _ = proc.communicate(timeout=30)
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.communicate()
        self.assertEqual(proc.returncode, 130, out)
        log = next((flows.parent / "e2e-runs").glob("*-progress.log")).read_text(encoding="utf-8")
        self.assertIn("🏁 INTERRUPTED", log)
        self.assertEqual(json.loads((flows.parent / "e2e-runs" / "checkpoint.json").read_text())["completed"], {})
        self.assertEqual(self.h.lock_files(), [], "the lock must be released")

    def test_resume_counts_only_flows_of_this_run(self):
        flows = self.base / "flows" / "01-x"
        flows.mkdir(parents=True)
        (flows / "ac-01-alpha.yaml").write_text("- assertVisible: a\n")
        (flows / "ac-02-beta.yaml").write_text("- assertVisible: b\n")
        first = self.h.run(str(flows.parent))
        self.assertIn("✅ 2 Passed", first.stdout, first.stdout + first.stderr)
        second = self.h.run(str(flows.parent), "--resume", "--filter", "alpha")
        self.assertIn("skipped (already verified)", second.stdout, second.stdout + second.stderr)
        self.assertIn("✅ 1 Passed | ❌ 0 Failed | Total: 1", second.stdout)
        summary = next((flows.parent / "e2e-runs").glob("*-epic-summary.md")).read_text(encoding="utf-8")
        self.assertIn("1 passed", summary)
        self.assertIn("Alpha", summary)
        self.assertNotIn("Beta", summary)

    def test_resume_with_custom_output_dir_inside_the_repo(self):
        repo = self.base / "repo"
        flows = repo / ".maestro" / "01-x"
        flows.mkdir(parents=True)
        (flows / "ac-01-alpha.yaml").write_text("- assertVisible: a\n")
        (repo / "app.txt").write_text("code\n")
        git(repo, "init", "-q")
        git(repo, "add", "-A")
        git(repo, "commit", "-qm", "init")
        first = self.h.run(".maestro", "--output-dir", "qa-out", cwd=repo)
        self.assertIn("✅ 1 Passed", first.stdout, first.stdout + first.stderr)
        second = self.h.run(".maestro", "--output-dir", "qa-out", "--resume", cwd=repo)
        self.assertIn("skipped (already verified)", second.stdout, second.stdout + second.stderr)


class SuiteRunnerUnits(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = load_runner()

    def test_fingerprint_ignores_the_output_and_issue_dirs(self):
        with tempfile.TemporaryDirectory() as d:
            repo = pathlib.Path(d).resolve()
            (repo / "app.txt").write_text("code\n")
            git(repo, "init", "-q")
            git(repo, "add", "-A")
            git(repo, "commit", "-qm", "init")
            out = repo / "qa-out"
            before = os.getcwd()
            os.chdir(repo)
            try:
                with mock.patch.object(self.m, "run_adb", return_value=""):
                    fp = lambda: self.m.run_fingerprint("com.x", DEVICE, exclude_dirs=[out, out / "issues"])
                    first = fp()
                    (out / "issues").mkdir(parents=True)
                    (out / "checkpoint.json").write_text("{}")
                    (out / "issues" / "01-x.md").write_text("x")
                    self.assertEqual(fp(), first)
                    (repo / "new.txt").write_text("changed")
                    self.assertNotEqual(fp(), first, "a real source change still changes the fingerprint")
                    outside = pathlib.Path(d).parent  # outside the repo: must not break git
                    self.assertTrue(self.m.run_fingerprint("com.x", DEVICE, exclude_dirs=[outside]).split("|")[0])
            finally:
                os.chdir(before)

    def test_checkpoint_write_is_atomic(self):
        with tempfile.TemporaryDirectory() as d:
            path = pathlib.Path(d) / "checkpoint.json"
            self.m.write_json_atomic(path, {"a": 1})
            self.assertEqual(json.loads(path.read_text()), {"a": 1})
            with self.assertRaises(TypeError):
                self.m.write_json_atomic(path, {"a": object()})
            self.assertEqual(json.loads(path.read_text()), {"a": 1}, "a failed write keeps the old checkpoint")
            self.assertEqual([p.name for p in pathlib.Path(d).iterdir()], ["checkpoint.json"], "no temp file left")

    def _fake_maestro(self, d, body, code):
        script = pathlib.Path(d) / "fake-maestro"
        script.write_text(f"#!/bin/sh\ncat <<'EOF'\n{body}\nEOF\nexit {code}\n")
        script.chmod(0o755)
        return str(script)

    def test_failed_inside_a_label_is_not_a_failure(self):
        cases = [
            ('Launch app "com.x"... COMPLETED\nAssert that "Upload FAILED" is visible... COMPLETED', 0, True),
            ('Tap on "Retry"... COMPLETED\nAssert that "Home" is visible... FAILED', 0, False),
            ('Assert that "Home" is visible... FAILED  ', 0, False),
            ('Assert that "Upload FAILED" is visible... COMPLETED\nPassed: 1', 1, False),  # non-zero exit: unchanged
        ]
        for body, code, expect in cases:
            with tempfile.TemporaryDirectory() as d:
                res = self.m.run_maestro_flow(self._fake_maestro(d, body, code), DEVICE, "x.yaml", os.path.join(d, "dbg"))
                self.assertEqual(res["passed"], expect, (body, code))

    def test_redact_cookies_and_url_tokens(self):
        secrets = {
            "Cookie: JSESSIONID=abcdef123456; theme=dark": "abcdef123456",
            "Set-Cookie: sid=31d4d96e407aad42; Path=/; HttpOnly": "31d4d96e407aad42",
            "GET https://x.io/a?token=abc123secret&x=1": "abc123secret",
            "https://x.io/cb?code=1&access_token=zzzyyyxxx111": "zzzyyyxxx111",
            "https://x.io/s3?X-Amz-Signature=deadbeef0123&key=AAAbbb111222": "deadbeef0123",
            "https://x.io/?sig=abcdef0123456": "abcdef0123456",
            "db_password=hunter2xyz": "hunter2xyz",
        }
        for text, secret in secrets.items():
            self.assertNotIn(secret, self.m.redact(text), text)
        for plain in ("Tap on cookie banner", "Accept cookies to continue", "https://x.io/page?lang=en&page=2",
                      "Assert visible: 'Password reset sent'", "Upload FAILED"):
            self.assertEqual(self.m.redact(plain), plain)

    def test_steps_to_reproduce_are_redacted(self):
        with tempfile.TemporaryDirectory() as d:
            flow = pathlib.Path(d) / "ac-01-a.yaml"
            flow.write_text('- openLink: "https://x.io/cb?access_token=zzz111yyy222"\n'
                            '- tapOn: "jane.doe@example.com"\n'
                            '- assertVisible: "Cookie: sid=abcdef1234567"\n')
            steps = "\n".join(self.m.parse_yaml_steps_to_reproduce(str(flow)))
            for leaked in ("zzz111yyy222", "jane.doe@example.com", "abcdef1234567"):
                self.assertNotIn(leaked, steps)

    def test_device_side_temp_names_are_sanitized(self):
        calls = []

        def adb(*args, binary=False, check=True):
            calls.append(args)
            return b"" if binary else ""

        with tempfile.TemporaryDirectory() as d, mock.patch.object(self.m, "run_adb", side_effect=adb):
            self.m.capture_failure_artifacts(DEVICE, d, "x;rm -rf $(id) `y`")
        device_paths = [a for c in calls for a in c if str(a).startswith("/sdcard/")]
        self.assertTrue(device_paths)
        for p in device_paths:
            self.assertRegex(p, r"^/sdcard/[A-Za-z0-9._-]+$")

    def test_find_flows_walks_the_tree_once(self):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            (root / "01-a").mkdir()
            (root / "01-a" / "ac-01-x.yaml").write_text("- assertVisible: a\n")
            (root / "01-a" / "ac-02-y.yml").write_text("- assertVisible: a\n")
            (root / "01-a" / "_helper.yaml").write_text("- tapOn: a\n")
            (root / "_nav").mkdir()
            (root / "_nav" / "ac-03-z.yaml").write_text("- tapOn: a\n")
            real = pathlib.Path.rglob
            calls = []

            def counting(self_, pattern):
                calls.append(pattern)
                return real(self_, pattern)

            with mock.patch.object(pathlib.Path, "rglob", counting):
                found = [os.path.basename(f["path"]) for f in self.m.find_flows(d)]
            self.assertEqual(found, ["ac-01-x.yaml", "ac-02-y.yml"])
            self.assertLessEqual(len(calls), 1, calls)


class RunTaskFixes(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = pathlib.Path(self.tmp.name).resolve()
        (self.root / ".agentic").mkdir()

    def configure(self, command):
        (self.root / ".agentic" / "project.json").write_text(json.dumps({"tasks": {"e2e": command}}))

    def run_task(self, script=RUN_TASK, *args):
        return subprocess.run([sys.executable, "-I", str(script), "e2e", *args], cwd=self.root, capture_output=True,
                              text=True, env={k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"})

    def test_timeout_kills_the_whole_process_group(self):
        self.configure("sleep 30 & echo $! > child.pid; wait")
        proc = self.run_task(RUN_TASK, "--timeout", "1")
        self.assertEqual(proc.returncode, 4, proc.stdout)
        pid = int((self.root / "child.pid").read_text())
        alive = True
        for _ in range(50):
            try:
                os.kill(pid, 0)
            except ProcessLookupError:
                alive = False
                break
            time.sleep(0.1)
        if alive:
            os.kill(pid, signal.SIGKILL)
        self.assertFalse(alive, "a child of the timed-out command kept running")

    def test_runs_folder_is_self_ignored(self):
        self.configure("echo ok")
        self.assertEqual(self.run_task().returncode, 0)
        self.assertEqual((self.root / ".agentic/runs/.gitignore").read_text().splitlines()[-1], "*")

    def test_a_broken_guard_refuses_to_run(self):
        tree = self.root / "kit"
        scripts = tree / "skills" / "test-runner" / "scripts"
        scripts.mkdir(parents=True)
        shutil.copy(RUN_TASK, scripts / "run-task.py")
        guard = tree / "hooks" / "scripts" / "pre-tool-guard.py"
        guard.parent.mkdir(parents=True)
        self.configure("touch RAN")
        for body in ("import sys; sys.exit(2)", "print('not json')", "print('[]')",
                     "import sys; print('{}'); sys.exit(1)"):
            guard.write_text(body + "\n")
            proc = self.run_task(scripts / "run-task.py")
            self.assertEqual(proc.returncode, 3, (body, proc.stdout, proc.stderr))
            self.assertIn("guard failed", proc.stdout, body)
            self.assertFalse((self.root / "RAN").exists(), body)


class ContextFixes(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = pathlib.Path(self.tmp.name).resolve() / "repo"
        self.root.mkdir()
        git(self.root, "init", "-q")

    def context(self, *args):
        return subprocess.run([sys.executable, "-I", str(CONTEXT), args[0], "--root", str(self.root), *args[1:]],
                              capture_output=True, text=True)

    def test_backup_moves_the_link_not_its_target(self):
        (self.root / "AGENTS.md").write_text("real\n")
        (self.root / "CLAUDE.md").symlink_to("AGENTS.md")
        proc = self.context("backup", "CLAUDE.md")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual((self.root / "AGENTS.md").read_text(), "real\n", "the link target must stay")
        self.assertFalse(os.path.lexists(self.root / "CLAUDE.md"))
        moved = [d / "CLAUDE.md" for d in (self.root / ".git" / "agentic-backup").iterdir()]
        self.assertEqual(len(moved), 1)
        self.assertTrue(moved[0].is_symlink(), "the link itself is backed up")

    def test_backup_rejects_escapes(self):
        (self.root / "sub").mkdir()
        proc = self.context("backup", "sub/..", "../repo", "..")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertTrue((self.root / "sub").is_dir())
        self.assertTrue((self.root / ".git").is_dir())
        self.assertEqual(proc.stdout.count("skipped"), 3, proc.stdout)

    def test_exclude_hides_a_linked_memory_bank(self):
        bank = pathlib.Path(self.tmp.name) / "main-bank"
        bank.mkdir()
        (bank / "progress.md").write_text("p\n")
        (self.root / "memory-bank").symlink_to(bank)
        (self.root / "CLAUDE.md").write_text("c\n")
        self.assertEqual(self.context("exclude").returncode, 0)
        exclude = (self.root / ".git/info/exclude").read_text()
        self.assertIn("/memory-bank\n", exclude)
        status = subprocess.run(["git", "status", "--porcelain"], cwd=self.root, capture_output=True, text=True).stdout
        self.assertEqual(status, "")
        self.context("exclude")
        self.assertEqual((self.root / ".git/info/exclude").read_text(), exclude, "a second run must not add lines")


class ValidateFlowYml(unittest.TestCase):
    def validate(self, target):
        return subprocess.run([sys.executable, "-I", str(VALIDATE), str(target)], capture_output=True, text=True)

    def test_yml_flows_are_validated_like_the_guard_judges_them(self):
        with tempfile.TemporaryDirectory() as d:
            folder = pathlib.Path(d) / "01-login"
            folder.mkdir()
            (folder / "ac-01-ok.yaml").write_text("- assertVisible: a\n")
            (folder / "ac-02-other.yml").write_text("- assertVisible: a\n")
            proc = self.validate(d)
            self.assertEqual(proc.returncode, 1, proc.stdout)
            self.assertIn("Invalid filename 'ac-02-other.yml'", proc.stdout)
            self.assertIn("2 files scanned", proc.stdout)
            (folder / "ac-02-other.yml").unlink()
            self.assertEqual(self.validate(d).returncode, 0)


if __name__ == "__main__":
    unittest.main()
