#!/usr/bin/env python3
"""High-volume E2E test suite runner for Android Maestro flows.

Designed for Dev & QC to execute large suites (~270 test cases) efficiently:
- Native Maestro execution (fast, headless, 0 LLM token waste on passing tests)
- Preflight health checks (device online, package installed, tokens/env, GPS mock)
- Real-time live console monitoring: `[n/total] AC-x: <title> - verified - m/total [time]`
- Instant on-failure defect reporting (with screenshot, UI hierarchy, and logcat)
- Automatic state teardown / reset hook (force-stop & relaunch) between tests
- Robust pass/fail detection (immune to Maestro shutdown/logging crashes)
- Checkpoint persistence and resume (`--resume`)
- Fail-fast support (`--fail-fast [N]`)
- Tag and keyword filtering (`--filter <tag>`)
- Semantic folder and flow naming support (e.g., `03-checkout-payment/ac-01-submit-disabled.yaml`)
"""
import argparse
import atexit
import datetime as dt
import json
import os
import re
import hashlib
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Optional, Dict, Any

# Android SDK & Maestro path resolution (respects ANDROID_HOME / ANDROID_SDK_ROOT with macOS/Linux fallbacks)
SDK_ROOT = (
    os.environ.get("ANDROID_HOME")
    or os.environ.get("ANDROID_SDK_ROOT")
    or os.path.expanduser("~/Library/Android/sdk" if sys.platform == "darwin" else "~/Android/Sdk")
)
PLATFORM_TOOLS = os.path.join(SDK_ROOT, "platform-tools")
MAESTRO_BIN_DIR = os.path.expanduser("~/.maestro/bin")

# Ensure adb and maestro are in PATH for child subprocesses
os.environ["PATH"] = f"{PLATFORM_TOOLS}:{MAESTRO_BIN_DIR}:{os.environ.get('PATH', '')}"

# ADB fallback path
ADB = shutil.which("adb") or os.path.join(PLATFORM_TOOLS, "adb")

# Maestro fallback path
MAESTRO = shutil.which("maestro") or os.path.join(MAESTRO_BIN_DIR, "maestro")


PROJECT_CONFIG = ".agentic/project.json"


def load_project_config(root: Optional[Path] = None) -> Dict[str, Any]:
    """Per-project defaults (app_pkg, splash_activity, apk_glob, tasks). Missing or broken file -> {}."""
    try:
        data = json.loads(((root or Path.cwd()) / PROJECT_CONFIG).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def assemble_hint() -> str:
    tasks = load_project_config().get("tasks") or {}
    task = tasks.get("build") or tasks.get("assemble")
    return f"'{task}'" if task else "'./gradlew assembleDebug'"


def run_adb(*args, binary=False, check=True):
    """Executes an adb command."""
    cmd = [ADB, *args]
    res = subprocess.run(cmd, capture_output=True)
    if check and res.returncode != 0:
        err = res.stderr.decode("utf-8", "replace")
        raise RuntimeError(f"ADB command failed ({' '.join(args)}): {err}")
    return res.stdout if binary else res.stdout.decode("utf-8", "replace")


# Device Mutex Lock Constants & Helpers
# Per-user dir under the OS temp root (private on macOS) instead of a fixed world-writable /tmp path,
# so another local user cannot pre-create or tamper with lock files.
DEVICE_LOCK_DIR = Path(tempfile.gettempdir()) / f"android_device_locks_{os.getuid() if hasattr(os, 'getuid') else 'user'}"
LOCK_TIMEOUT_SECONDS = 30  # Max wait time for a busy device to become free
STALE_LOCK_AGE_SECONDS = 3600  # 1 hour max age before auto-clearing stale lock
UNREADABLE_LOCK_GRACE_SECONDS = 5  # an unreadable lock younger than this may still be being written
HANDOFF_GRACE_SECONDS = 60  # --open-terminal: how long the lock waits for the Terminal child to take it over
# A device serial reaches adb, a shell command and AppleScript: allow only what real serials use.
DEVICE_ID_RE = re.compile(r"^[A-Za-z0-9._:-]+$")


def _is_pid_alive(pid: int) -> bool:
    """Checks if a process ID is currently running on the system."""
    if not isinstance(pid, int) or pid <= 0:
        return False
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False


def _file_identity(path: Path):
    st = path.stat()
    return st.st_ino, st.st_mtime_ns


def _read_lock(lock_file: Path):
    """(identity, data) of an existing lock, data None when unreadable; None when there is no lock."""
    try:
        ident = _file_identity(lock_file)
        data = json.loads(lock_file.read_text(encoding="utf-8"))
        return ident, (data if isinstance(data, dict) else None)
    except FileNotFoundError:
        return None
    except Exception:
        try:
            return _file_identity(lock_file), None
        except OSError:
            return None


def _lock_is_stale(lock_file: Path, data) -> bool:
    now = time.time()
    if data is None:  # unreadable: corrupt only once old enough not to be a lock that is still being written
        try:
            return now - lock_file.stat().st_mtime > UNREADABLE_LOCK_GRACE_SECONDS
        except OSError:
            return False
    handoff_until = data.get("handoff_until")
    if isinstance(handoff_until, (int, float)) and now < handoff_until:
        return False  # the parent exited on purpose; its --open-terminal child is about to take the lock over
    acquired_at = data.get("acquired_at")
    acquired_at = acquired_at if isinstance(acquired_at, (int, float)) else 0
    return now - acquired_at > STALE_LOCK_AGE_SECONDS or not _is_pid_alive(data.get("pid"))


def _remove_if_same(lock_file: Path, ident) -> None:
    """Removes the lock only while it is still the file judged stale, never a fresh lock taken meanwhile."""
    try:
        if _file_identity(lock_file) == ident:
            lock_file.unlink()
    except OSError:
        pass


def _write_lock_tmp(device_id: str, data: Dict[str, Any]) -> Path:
    """Writes the lock JSON completely to a temp file next to the lock, so the lock never appears half-written."""
    fd, tmp = tempfile.mkstemp(prefix=f".{device_id}.", suffix=".tmp", dir=str(DEVICE_LOCK_DIR))
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    return Path(tmp)


def get_device_lock_info(device_id: str) -> Optional[Dict[str, Any]]:
    """Reads lock info for device if active. Cleans up stale locks automatically."""
    lock_file = DEVICE_LOCK_DIR / f"{device_id}.lock"
    found = _read_lock(lock_file)
    if found is None:
        return None
    ident, data = found
    if _lock_is_stale(lock_file, data):
        _remove_if_same(lock_file, ident)
        return None
    return data if data is not None else {"pid": None, "target": "lock being written"}


def acquire_device_lock(device_id: str, target: str = "", take_handoff: bool = False) -> bool:
    """Atomically acquires the lock for device_id under the current PID; False while another live run holds it.

    The lock is written to a temp file and hard-linked into place, so of several runners racing for one device
    exactly one wins. A lock already held by this PID counts as acquired. `take_handoff` (the --open-terminal
    child) takes over the lock its parent left in handoff.
    """
    lock_file = DEVICE_LOCK_DIR / f"{device_id}.lock"
    data = {
        "device_id": device_id,
        "pid": os.getpid(),
        "target": target,
        "acquired_at": time.time(),
    }
    tmp = None
    try:
        DEVICE_LOCK_DIR.mkdir(parents=True, exist_ok=True, mode=0o700)
        tmp = _write_lock_tmp(device_id, data)
        for attempt in range(2):  # the second attempt follows the removal of a stale lock
            try:
                os.link(tmp, lock_file)
                return True
            except FileExistsError:
                pass
            found = _read_lock(lock_file)
            if found is None:
                continue  # released meanwhile
            ident, current = found
            if current is not None and current.get("pid") == os.getpid():
                return True
            handoff_until = (current or {}).get("handoff_until")
            if take_handoff and isinstance(handoff_until, (int, float)) and time.time() < handoff_until:
                os.replace(tmp, lock_file)
                tmp = None
                return True
            if attempt or not _lock_is_stale(lock_file, current):
                return False
            _remove_if_same(lock_file, ident)
        return False
    except Exception as e:
        print(f"Warning: Failed to write lock file for {device_id}: {e}")
        return False
    finally:
        if tmp is not None:
            try:
                tmp.unlink()
            except OSError:
                pass


def mark_lock_handoff(device_id: str, grace: int = HANDOFF_GRACE_SECONDS) -> None:
    """Before exiting on purpose (--open-terminal), keeps our lock valid for `grace` seconds so the child can take it."""
    lock_file = DEVICE_LOCK_DIR / f"{device_id}.lock"
    found = _read_lock(lock_file)
    if not found or not found[1] or found[1].get("pid") != os.getpid():
        return
    tmp = None
    try:
        tmp = _write_lock_tmp(device_id, dict(found[1], handoff_until=time.time() + grace))
        os.replace(tmp, lock_file)
    except Exception as e:
        print(f"Warning: Failed to hand the lock for {device_id} over: {e}")
        if tmp is not None:
            tmp.unlink(missing_ok=True)


def release_device_lock(device_id: str):
    """Releases lock for device_id if held by current process."""
    lock_file = DEVICE_LOCK_DIR / f"{device_id}.lock"
    if not lock_file.exists():
        return
    try:
        data = json.loads(lock_file.read_text(encoding="utf-8"))
        if data.get("pid") == os.getpid():
            lock_file.unlink(missing_ok=True)
    except Exception:
        pass


def setup_lock_cleanup(device_id: str):
    """Registers atexit and signal handlers to release device lock upon process exit."""
    atexit.register(lambda: release_device_lock(device_id))

    def _sig_handler(signum, frame):
        # Take main()'s interrupt path, so the summary, checkpoint and final progress line are still written.
        # The lock is released at the end of main(), or by the atexit hook if the interrupt lands elsewhere.
        raise KeyboardInterrupt

    try:
        signal.signal(signal.SIGINT, _sig_handler)
        signal.signal(signal.SIGTERM, _sig_handler)
    except Exception:
        pass


def _lock_holder(device_id: str) -> str:
    info = get_device_lock_info(device_id)
    if not info:
        return "another run"
    target_desc = f" ({info.get('target')})" if info.get("target") else ""
    return f"PID {info.get('pid')}{target_desc}"


def detect_device(device_arg=None, target="", enable_lock=True, take_handoff=False):
    """Detects connected device ID, auto-leases a free device if multiple exist, or validates the provided one."""
    env_serial = os.environ.get("ANDROID_SERIAL")
    explicit_device = device_arg or (env_serial.strip() if env_serial else None)
    if explicit_device and not DEVICE_ID_RE.match(explicit_device):
        sys.exit(f"BLOCKED: Invalid device serial {explicit_device!r} (--device / ANDROID_SERIAL): "
                 "only letters, digits and . _ : - are allowed.")

    try:
        out = run_adb("devices")
    except Exception as e:
        sys.exit(f"BLOCKED: Failed to run adb devices ({e}). Ensure adb is accessible.")
    lines = [l.strip() for l in out.splitlines() if l.strip() and not l.startswith("List of devices")]
    devices = [l.split()[0] for l in lines if "\tdevice" in l]
    if not devices:
        sys.exit("BLOCKED: No Android device/emulator found via `adb devices`. Please start one.")

    # Auto-selection only ever picks emulators. A physical phone is touched (force-stop, reinstall, settings)
    # only when named explicitly via --device / ANDROID_SERIAL.
    pool = devices
    if not explicit_device:
        pool = [d for d in devices if d.startswith("emulator-")]
        if not pool:
            sys.exit(
                f"BLOCKED: Only physical device(s) connected {devices}. Refusing to auto-select a real phone — "
                "start an emulator, or pass the serial explicitly with --device <serial> (or ANDROID_SERIAL)."
            )

    if not enable_lock:
        if explicit_device:
            return explicit_device
        return pool[0]

    # Every check below is the atomic acquire itself: a device is ours only once the lock was actually taken.
    # Case 1: Explicit device specified by user / flag / ANDROID_SERIAL
    if explicit_device:
        if explicit_device not in devices:
            sys.exit(f"BLOCKED: Specified device '{explicit_device}' not found in active devices: {devices}")
        if acquire_device_lock(explicit_device, target, take_handoff):
            return explicit_device
        print(f"⚠️  Specified device '{explicit_device}' is currently locked by {_lock_holder(explicit_device)}.")
        waited = 0
        while waited < LOCK_TIMEOUT_SECONDS:
            time.sleep(2)
            waited += 2
            if acquire_device_lock(explicit_device, target, take_handoff):
                return explicit_device
            print(f"⏳ Waiting for device '{explicit_device}' to be released ({waited}/{LOCK_TIMEOUT_SECONDS}s)...")
        sys.exit(f"BLOCKED: Device '{explicit_device}' is busy ({_lock_holder(explicit_device)}). Please wait or use another emulator.")

    # Case 2: Only 1 candidate device connected
    if len(pool) == 1:
        dev = pool[0]
        if acquire_device_lock(dev, target, take_handoff):
            return dev
        print(f"⏳ Single device '{dev}' is currently busy ({_lock_holder(dev)}). Waiting for release...")
        waited = 0
        while waited < LOCK_TIMEOUT_SECONDS:
            time.sleep(2)
            waited += 2
            if acquire_device_lock(dev, target, take_handoff):
                return dev
        sys.exit(f"BLOCKED: Device '{dev}' is busy ({_lock_holder(dev)}). Please wait or start a second emulator.")

    # Case 3: Multiple devices connected -> Smart Auto-Lease!
    # Try every available device and take the first one whose lock we get
    start_wait = time.time()
    first_attempt = True
    while True:
        for dev in pool:
            if acquire_device_lock(dev, target, take_handoff):
                if not first_attempt:
                    print(f"✅ Device released! Auto-leased: {dev}")
                else:
                    print(f"🤖 Multiple emulators detected {pool}. Auto-leased available device: {dev}")
                return dev

        first_attempt = False
        elapsed = int(time.time() - start_wait)
        if elapsed >= LOCK_TIMEOUT_SECONDS:
            holders = {d: get_device_lock_info(d) for d in pool}  # read once: a lock may go away between reads
            busy_summary = ", ".join(f"{d} (PID {info.get('pid')})" for d, info in holders.items() if info)
            sys.exit(f"BLOCKED: All connected emulators are busy: [{busy_summary}]. Timed out after {LOCK_TIMEOUT_SECONDS}s.")

        print(f"⏳ All emulators busy ({pool}). Waiting for a free device ({elapsed}/{LOCK_TIMEOUT_SECONDS}s)...")
        time.sleep(2)


def run_preflight_checks(device_id, package_name, required_envs=None, mock_gps=None):
    """Validates device, package installation, required tokens, and GPS before test execution.
    
    Prevents burning tokens or execution time when the environment or preconditions are broken.
    """
    print("\n🔍 Running Preflight Health Checks...")
    errors = []
    
    # 1. Device responsiveness
    try:
        state = run_adb("-s", device_id, "get-state").strip()
        if state != "device":
            errors.append(f"Device '{device_id}' is in '{state}' state (expected 'device').")
        else:
            print(f"  ✅ Device online & ready: {device_id}")
    except Exception as e:
        errors.append(f"Cannot communicate with device '{device_id}': {e}")

    # 2. Package installation check
    try:
        pm_path = run_adb("-s", device_id, "shell", "pm", "path", package_name).strip()
        if not pm_path:
            errors.append(
                f"Package '{package_name}' is NOT installed on {device_id}.\n"
                f"   👉 Decoupled solution: Build with {assemble_hint()}, then run suite-runner with '--install'\n"
                f"      (e.g., `python3 {sys.argv[0]} <target> -m step --install`),\n"
                f"      which isolates the installation onto locked device {device_id} without colliding with other emulators."
            )
        else:
            print(f"  ✅ App package installed: {package_name}")
    except Exception as e:
        errors.append(f"Failed to check package '{package_name}': {e}")

    # 3. Required Environment Variables / Tokens
    if required_envs:
        for var in required_envs:
            val = os.environ.get(var)
            if not val:
                errors.append(f"Missing required environment variable/token: '{var}' (e.g. export {var}=...)")
            else:
                # Never echo any part of a secret: this output is read by the agent and sent to the LLM provider.
                print(f"  ✅ Environment variable found: {var} (set, {len(val)} chars)")

    # 4. GPS / Location mock check & configuration
    if mock_gps:
        try:
            # Enable location services
            run_adb("-s", device_id, "shell", "settings", "put", "secure", "location_mode", "3", check=False)
            lat, lon = [x.strip() for x in mock_gps.split(",")]
            # Emulate geo fix
            run_adb("-s", device_id, "emu", "geo", "fix", lon, lat, check=False)
            print(f"  ✅ Mock GPS configured: Lat {lat}, Lon {lon}")
        except Exception as e:
            print(f"  ⚠️ Warning: Failed to set mock GPS: {e}")

    # 5. Device Lockout Warning to prevent manual interference
    print("  🔒 Warning: Do NOT touch or interact with device screen during execution.")

    if errors:
        print("\n" + "!" * 70)
        print("❌ PREFLIGHT CHECKS FAILED:")
        for err in errors:
            print(f"   • {err}")
        print("!" * 70)
        sys.exit(1)

    print("✅ All Preflight Checks Passed!\n")


def find_debug_apk(
    explicit_path: Optional[str] = None, search_dir: Optional[Path] = None, apk_glob: Optional[str] = None
) -> Optional[Path]:
    """Finds target APK for installation: explicit path, then the project's `apk_glob`, then build outputs."""
    if explicit_path:
        p = Path(explicit_path)
        if p.exists() and p.is_file():
            return p.resolve()
        return None

    root = search_dir or Path.cwd()
    if apk_glob:
        matches = [p for p in root.glob(apk_glob) if p.is_file()]
        return max(matches, key=lambda f: f.stat().st_mtime).resolve() if matches else None

    candidates = []

    # Priority search locations for Android Gradle builds
    search_globs = [
        "app/build/outputs/apk/**/*.apk",
        "*/build/outputs/apk/**/*.apk",
        "build/outputs/apk/**/*.apk",
    ]
    for pattern in search_globs:
        for p in root.glob(pattern):
            if p.is_file():
                candidates.append(p)

    # Fallback search if standard build folders differ
    if not candidates:
        for p in root.rglob("*.apk"):
            parts = set(p.parts)
            if {".git", ".worktrees", "e2e-runs", "issues", "node_modules"}.intersection(parts):
                continue
            candidates.append(p)

    # Filter out test and unaligned APKs
    filtered = []
    for c in candidates:
        name_lower = c.name.lower()
        if "test" in name_lower or "unaligned" in name_lower:
            continue
        filtered.append(c)

    if not filtered:
        filtered = [c for c in candidates if "test" not in c.name.lower()]

    if not filtered:
        return None

    # Prefer APKs with 'debug' in name
    debug_apks = [c for c in filtered if "debug" in c.name.lower()]
    pool = debug_apks if debug_apks else filtered

    # One variant folder per flavor/build type: "newest" across several could install a production-pointing build.
    folders = sorted({str(c.parent) for c in pool})
    if len(folders) > 1:
        sys.exit(
            "BLOCKED: APKs of several variants were found, so the right one cannot be guessed:\n"
            + "".join(f"   • {f}\n" for f in folders)
            + f"Pass '--apk <path>' or set \"apk_glob\" in {PROJECT_CONFIG}."
        )

    # Return newest modified file
    return max(pool, key=lambda f: f.stat().st_mtime).resolve()


def install_apk_on_device(
    device_id: str, apk_arg: Optional[str] = None, explicit_apk: Optional[str] = None, apk_glob: Optional[str] = None
) -> str:
    """Installs the target APK onto the locked device via ADB using isolated serial."""
    target_path = explicit_apk or (apk_arg if apk_arg and apk_arg != "auto" else None)
    apk_file = find_debug_apk(target_path, apk_glob=apk_glob)
    if not apk_file or not apk_file.exists():
        if target_path:
            sys.exit(f"BLOCKED: Specified APK not found at '{target_path}'. Please verify the path or build first with {assemble_hint()}.")
        else:
            where = f"matching apk_glob '{apk_glob}'" if apk_glob else "in build outputs"
            sys.exit(
                f"BLOCKED: No debug APK found {where}. "
                f"Please build with {assemble_hint()} first, or pass explicit path via '--install <path>'."
            )

    print(f"\n📦 Installing APK onto locked device [{device_id}]...")
    print(f"   • APK: {apk_file}")
    try:
        # `-d` (allow version downgrade) only on emulators; never silently downgrade a real phone's app.
        flags = ["-r", "-t"] + (["-d"] if device_id.startswith("emulator-") else [])
        out = run_adb("-s", device_id, "install", *flags, str(apk_file))
        if "Success" not in out:
            print(f"   ⚠️ ADB Output: {out.strip()}")
        print(f"   ✅ Successfully installed APK onto [{device_id}]!\n")
        return str(apk_file)
    except Exception as e:
        sys.exit(f"BLOCKED: Failed to install APK onto device '{device_id}': {e}")


def format_semantic_name(raw_name):
    """Converts a kebab-case or snake_case name into a clean title."""
    cleaned = raw_name.replace("-", " ").replace("_", " ").strip()
    return cleaned.title()


def parse_flow_metadata(yaml_path):
    """Extracts AC code, title, step title, and tags from YAML comments and path.
    
    Supports both semantic naming (e.g. 03-checkout-payment/ac-01-submit-disabled.yaml)
    and legacy formats (e.g. s3/ac-1.yaml).
    """
    ac_code = ""
    title = ""
    step_title = ""
    tags = []
    
    # 1. Extract AC/R code and fallback title from filename
    # e.g. ac-01-submit-disabled-look.yaml -> code="AC-01", slug="submit-disabled-look"
    base = os.path.basename(yaml_path)
    m_file = re.match(r"^((?:ac|r|smoke|test)[-_]?\d+)[-_]?(.*)\.(?:yaml|yml)$", base, re.IGNORECASE)
    fallback_title = ""
    if m_file:
        ac_code = m_file.group(1).upper().replace("_", "-")
        raw_slug = m_file.group(2)
        if raw_slug:
            fallback_title = format_semantic_name(raw_slug)
    else:
        ac_code = os.path.splitext(base)[0]

    # 2. Extract semantic step / category from folder hierarchy
    for part in Path(yaml_path).parts[:-1]:
        # Skip top-level generic folders
        if part in (".maestro", "plans", "regression", "e2e-runs", "debug"):
            if part == "regression":
                step_title = "Regression Suite"
            continue

        # Semantic pattern: 03-checkout-payment or 01-auth-login
        m_num_sem = re.match(r"^(\d{2})[-_](.+)$", part)
        if m_num_sem:
            s_num = m_num_sem.group(1)
            s_name = format_semantic_name(m_num_sem.group(2))
            step_title = f"{s_num}: {s_name}"
            break

        # Semantic pattern: slice-03-checkout-payment or step-02-order-summary or fix-01-auth
        m_prefix = re.match(r"^(slice|step|fix)[-_]?(\d+)[-_]?(.*)$", part, re.IGNORECASE)
        if m_prefix:
            p_type = m_prefix.group(1).capitalize()
            p_num = m_prefix.group(2)
            p_name = format_semantic_name(m_prefix.group(3))
            step_title = f"{p_type} {p_num}: {p_name}" if p_name else f"{p_type} {p_num}"
            break

        # Legacy shorthand patterns: s3, f3, s2s4
        m_legacy_multi = re.match(r"^s(\d+)s(\d+)$", part, re.IGNORECASE)
        if m_legacy_multi:
            step_title = f"Slice {m_legacy_multi.group(1)}-{m_legacy_multi.group(2)}"
            break
        m_legacy_s = re.match(r"^s(\d+)$", part, re.IGNORECASE)
        if m_legacy_s:
            step_title = f"Slice {int(m_legacy_s.group(1)):02d}"
            break
        m_legacy_f = re.match(r"^f(\d+)$", part, re.IGNORECASE)
        if m_legacy_f:
            step_title = f"Fix {int(m_legacy_f.group(1)):02d}"
            break

        # Named feature folders: checkout, order-history, etc.
        if not re.match(r"^[A-Z]+-\d+$", part, re.IGNORECASE) and not part.startswith("26"):
            step_title = format_semantic_name(part)

    # 3. Read YAML header comments for explicit AC, title, or tags
    try:
        with open(yaml_path, "r", encoding="utf-8", errors="replace") as f:
            lines = f.readlines()[:25]
    except Exception:
        lines = []

    for line in lines:
        line_clean = line.strip()
        if not line_clean.startswith("#"):
            continue
        comment = line_clean.lstrip("#").strip()
        
        # Tags: @smoke, @regression, etc.
        found_tags = re.findall(r"@[\w-]+", comment)
        if found_tags:
            tags.extend(found_tags)

        # Step annotation in comment: # Step 02: Order Summary
        m_step_comment = re.search(r"(?:[A-Z]+-\d+\s+)?(?:step\s*(\d+)[:—\-]\s*(.+)|step[:—\-]\s*(.+))", comment, re.IGNORECASE)
        if m_step_comment:
            if m_step_comment.group(1) and m_step_comment.group(2):
                step_title = f"Step {m_step_comment.group(1)}: {m_step_comment.group(2).strip()}"
            elif m_step_comment.group(3):
                step_title = m_step_comment.group(3).strip()
            continue
            
        # Explicit AC match: # AC-1: Title or # R-1: Title or # PROJ-123 AC-1 — Title
        ac_match = re.search(r"((?:AC|R)-\d+)\s*[:—\-]\s*(.+)", comment, re.IGNORECASE)
        if ac_match:
            ac_code = ac_match.group(1).upper()
            title = ac_match.group(2).strip()
            continue

        # General Title: ...
        if comment.lower().startswith("title:"):
            title = comment[6:].strip()
            continue

        if not title and len(comment) > 3 and not comment.startswith("@") and not comment.lower().startswith("step"):
            # Avoid using file headers that are purely instructions
            if not re.match(r"^[a-z]+-\d+", comment.lower()) and not comment.lower().startswith("needs:"):
                title = comment

    if not title:
        title = fallback_title or base
        
    return {
        "ac": ac_code,
        "title": title,
        "step_title": step_title,
        "tags": tags,
        "path": yaml_path,
    }


def find_flows(target_path, filter_pattern=None):
    """Recursively finds all YAML flows, excluding helper folders like _nav."""
    flows = []
    target = Path(target_path)
    
    if target.is_file():
        if target.suffix in (".yaml", ".yml"):
            flows.append(str(target.resolve()))
    elif target.is_dir():
        for p in sorted(target.rglob("*")):  # one walk for both suffixes
            if p.suffix not in (".yaml", ".yml") or "_nav" in p.parts or p.name.startswith("_") or not p.is_file():
                continue
            flows.append(str(p.resolve()))

    parsed_flows = [parse_flow_metadata(f) for f in flows]

    if filter_pattern:
        filt = filter_pattern.lower()
        parsed_flows = [
            f for f in parsed_flows
            if filt in f["path"].lower() or filt in f["title"].lower() or filt in f["step_title"].lower() or any(filt in t.lower() for t in f["tags"])
        ]

    # Sort naturally by step title then AC number
    def sort_key(item):
        m_step = re.search(r"(\d+)", item["step_title"])
        step_num = int(m_step.group(1)) if m_step else 0
        m_ac = re.search(r"(\d+)", item["ac"])
        ac_num = int(m_ac.group(1)) if m_ac else 999999
        return (step_num, ac_num, item["path"])

    parsed_flows.sort(key=sort_key)
    return parsed_flows


def reset_app_state(package_name, splash_activity, device_id):
    """Resets application state to ensure a clean screen between flows."""
    try:
        # Dismiss any lingering popups or software keyboard before stopping
        run_adb("-s", device_id, "shell", "input", "keyevent", "KEYCODE_BACK", check=False)
        run_adb("-s", device_id, "shell", "am", "force-stop", package_name, check=False)
        time.sleep(0.5)
        if splash_activity:
            run_adb("-s", device_id, "shell", "am", "start", "-n", f"{package_name}/{splash_activity}", check=False)
        else:
            # No activity configured: start whatever the package's launcher entry is.
            run_adb("-s", device_id, "shell", "monkey", "-p", package_name,
                    "-c", "android.intent.category.LAUNCHER", "1", check=False)
        time.sleep(1.0)
    except Exception:
        pass


# Best-effort scrubbing of secrets/PII before text is written to disk (and later read by the agent / committed).
# Screenshots and UI-hierarchy dumps cannot be scrubbed — that is why e2e-runs/ and issues/ are self-gitignored.
_REDACTIONS = [
    (re.compile(r"(?i)(authorization\s*[:=]\s*)(?:bearer|basic)?\s*[A-Za-z0-9._~+/=-]{8,}"), r"\1[REDACTED]"),
    (re.compile(r"(?i)\b(bearer)\s+[A-Za-z0-9._~+/=-]{12,}"), r"\1 [REDACTED]"),
    (re.compile(r"(?i)\b((?:set-)?cookie\s*:\s*)[^\r\n=]*=[^\r\n]*"), r"\1[REDACTED]"),
    (re.compile(
        r"(?i)([?&][\w.-]*?(?:token|secret|password|passwd|pwd|key|sig|signature|auth|code|session|sid|jwt|ticket"
        r"|credential)=)[^&#\s\"'<>]+"
    ), r"\1[REDACTED]"),
    (re.compile(
        r"(?i)(?<![A-Za-z0-9])((?:access|refresh|id|auth|api|session|client)?[_-]?(?:token|secret|password|passwd|pwd|api[_-]?key|otp))"
        r"(\"?\s*[:=]\s*\"?)[^\s\"',&}]+"
    ), r"\1\2[REDACTED]"),
    (re.compile(r"eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}"), "[REDACTED-JWT]"),
    (re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"), "[REDACTED-EMAIL]"),
]


def redact(text):
    for pattern, repl in _REDACTIONS:
        text = pattern.sub(repl, text)
    return text


def ensure_private_dir(path, ignore_all=True):
    """Creates `path`; when `ignore_all`, drops a `.gitignore` containing `*` so its contents can never be committed."""
    os.makedirs(path, exist_ok=True)
    if ignore_all:
        gi = os.path.join(path, ".gitignore")
        if not os.path.exists(gi):
            with open(gi, "w", encoding="utf-8") as f:
                f.write("# Test artifacts (logcat, screenshots, UI dumps, reports) may hold tokens/PII — never commit.\n*\n")


def _run_git(*args):
    res = subprocess.run(["git", *args], capture_output=True)
    return res.stdout if res.returncode == 0 else b""


def run_fingerprint(package_name, device_id, exclude_dirs=()):
    """Identity of 'what is being tested': source tree state + the build currently installed on the device.

    Resume is only valid while this is unchanged — otherwise a stale PASSED would be reported for code that
    was never re-tested. Test assets (.maestro, plans, agent config) are excluded: flows are hashed per case.
    `exclude_dirs` (the run's own output and issue folders) are left out too: the run itself writes there.
    """
    excl = [":(exclude).maestro", ":(exclude)plans", ":(exclude).claude", ":(exclude).agents", ":(exclude).worktrees"]
    for d in exclude_dirs:
        rel = os.path.relpath(os.path.abspath(d))
        if rel != "." and not rel.startswith(".."):  # a pathspec outside the repo would make git fail
            excl.append(f":(exclude){rel}")
    head = _run_git("rev-parse", "HEAD").strip().decode("utf-8", "replace")
    h = hashlib.sha1()
    h.update(_run_git("diff", "HEAD", "--", ".", *excl))
    for rel in sorted(_run_git("ls-files", "-o", "--exclude-standard", "-z", "--", ".", *excl).split(b"\0")):
        if not rel:
            continue
        try:
            st = os.stat(rel.decode("utf-8", "replace"))
            h.update(rel + f":{st.st_size}:{st.st_mtime_ns}".encode())
        except OSError:
            pass
    git_part = f"{head}+{h.hexdigest()[:12]}" if head else ""
    try:
        dump = run_adb("-s", device_id, "shell", "dumpsys", "package", package_name, check=False)
        m = re.search(r"lastUpdateTime=([^\n]+)", dump)
        build_part = m.group(1).strip() if m else ""
    except Exception:
        build_part = ""
    return f"{git_part}|{build_part}"


def write_json_atomic(path, data):
    """Writes JSON to a temp file in the same folder, then renames it over `path`: a crash or Ctrl+C mid-write
    leaves the previous file intact instead of a truncated one."""
    path = Path(path)
    fd, tmp = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def file_sha1(path):
    try:
        with open(path, "rb") as f:
            return hashlib.sha1(f.read()).hexdigest()
    except OSError:
        return ""


def capture_failure_artifacts(device_id, output_debug_dir, ac_code):
    """Captures screenshot (with fallback), UI hierarchy, and logcat upon test failure.
    
    Guarantees zero lost failure evidence across long-running suites.
    """
    os.makedirs(output_debug_dir, exist_ok=True)  # parent e2e-runs/ is self-gitignored (see ensure_private_dir)
    ts = dt.datetime.now().strftime("%H%M%S")
    screenshot_path = os.path.join(output_debug_dir, f"screenshot_{ac_code}_{ts}.png")
    hierarchy_path = os.path.join(output_debug_dir, f"hierarchy_{ac_code}_{ts}.xml")
    logcat_path = os.path.join(output_debug_dir, f"logcat_{ac_code}_{ts}.txt")

    img_captured = False
    # The device paths go through the device shell: keep only characters that need no quoting there.
    device_name = re.sub(r"[^A-Za-z0-9._-]", "_", f"{ac_code}_{ts}")

    # 1. Primary: Direct screencap binary stream via ADB
    try:
        raw_img = run_adb("-s", device_id, "exec-out", "screencap", "-p", binary=True, check=False)
        if raw_img and len(raw_img) > 1000 and raw_img.startswith(b"\x89PNG"):
            with open(screenshot_path, "wb") as f:
                f.write(raw_img)
            img_captured = True
    except Exception:
        pass

    # 2. Fallback: On-device screencap & pull (solves corrupted stream or slow pipe)
    if not img_captured:
        try:
            device_tmp = f"/sdcard/fail_{device_name}.png"
            run_adb("-s", device_id, "shell", "screencap", "-p", device_tmp, check=False)
            run_adb("-s", device_id, "pull", device_tmp, screenshot_path, check=False)
            run_adb("-s", device_id, "shell", "rm", "-f", device_tmp, check=False)
            if os.path.exists(screenshot_path) and os.path.getsize(screenshot_path) > 1000:
                img_captured = True
        except Exception:
            pass

    # 3. Capture View Hierarchy via uiautomator dump for instant selector analysis
    try:
        device_dump = f"/sdcard/dump_{device_name}.xml"
        run_adb("-s", device_id, "shell", "uiautomator", "dump", device_dump, check=False)
        run_adb("-s", device_id, "pull", device_dump, hierarchy_path, check=False)
        run_adb("-s", device_id, "shell", "rm", "-f", device_dump, check=False)
    except Exception:
        hierarchy_path = ""

    # 4. Dump Logcat (last 250 lines)
    try:
        logcat_out = run_adb("-s", device_id, "logcat", "-d", "-t", "250", check=False)
        with open(logcat_path, "w", encoding="utf-8") as f:
            f.write(redact(logcat_out))
    except Exception:
        logcat_path = ""

    return {
        "screenshot": screenshot_path if img_captured else "",
        "hierarchy": hierarchy_path if os.path.exists(hierarchy_path) else "",
        "logcat": logcat_path if os.path.exists(logcat_path) else "",
    }


def parse_yaml_steps_to_reproduce(yaml_path):
    """Translates Maestro YAML commands into human-readable steps to reproduce."""
    steps = ["Launch the application"]
    try:
        with open(yaml_path, "r", encoding="utf-8") as f:
            lines = f.readlines()
        for line in lines:
            line = line.strip()
            if not line.startswith("- "):
                continue
            cmd = line[2:].strip()
            if cmd.startswith("tapOn:"):
                target = cmd[6:].strip().strip("\"'")
                steps.append(f"Tap on element: {target}")
            elif cmd.startswith("inputText:"):
                # The typed value may be a password/OTP of a test account: never copy it into a report.
                steps.append("Input text: '<redacted>'")
            elif cmd.startswith("scrollUntilVisible:"):
                steps.append(f"Scroll until visible: {cmd[19:].strip()}")
            elif cmd.startswith("assertVisible:"):
                target = cmd[14:].strip().strip("\"'")
                steps.append(f"Assert visible: '{target}'")
            elif cmd.startswith("back"):
                steps.append("Tap Back button")
            elif cmd.startswith("runFlow:"):
                steps.append(f"Execute subflow: {cmd[8:].strip()}")
            else:
                steps.append(f"Step: {cmd}")
            if len(steps) >= 8:
                break
    except Exception:
        steps.append("Follow the interactions specified in the test flow")
    return [redact(s) for s in steps]


def generate_issue_report(flow_meta, error_msg, artifacts, issues_dir):
    """Creates a markdown defect report matching issue-report-template.md immediately."""
    ensure_private_dir(issues_dir)

    existing_nums = [int(m.group(1)) for f in os.listdir(issues_dir) if (m := re.match(r"^(\d+)-", f))]
    next_num = max(existing_nums, default=0) + 1
    slug = re.sub(r"[^a-z0-9]+", "-", flow_meta["title"].lower()).strip("-")
    slug = slug[:40] if slug else "defect"

    steps = parse_yaml_steps_to_reproduce(flow_meta["path"])
    steps_formatted = "\n".join([f"{i}. {s}" for i, s in enumerate(steps, start=1)])
    error_msg = redact(error_msg or "")
    summary_error = error_msg.splitlines()[0] if error_msg else "Assertion failed or element missing."

    screenshot = artifacts.get("screenshot", "")
    hierarchy = artifacts.get("hierarchy", "")
    logcat = artifacts.get("logcat", "")

    evidence_parts = []
    if screenshot:
        evidence_parts.append(f"- Screenshot: `{screenshot}`")
    if hierarchy:
        evidence_parts.append(f"- UI Hierarchy: `{hierarchy}`")
    if logcat:
        evidence_parts.append(f"- Logcat slice: `{logcat}`")
    evidence_block = "\n".join(evidence_parts) if evidence_parts else "None captured"

    report_content = f"""# Issue Report

## Title
[Android] {flow_meta['title']} fails assertion on device

### Summary
During automated E2E execution of `{flow_meta['ac']}`, the flow encountered an assertion error: {summary_error}.
Flow file: `{flow_meta['path']}`.

### Steps to reproduce
{steps_formatted}

### Expected result
The flow should complete with all UI assertions passing per requirement `{flow_meta['ac']}` ({flow_meta['title']}).

### Actual result
Test failed at assertion:
```text
{error_msg}
```

### Evidence
{evidence_block}
"""

    # Exclusive create: parallel runs can never overwrite each other's report.
    while True:
        issue_filepath = os.path.join(issues_dir, f"{next_num:02d}-{slug}.md")
        try:
            with open(issue_filepath, "x", encoding="utf-8") as f:
                f.write(report_content)
            break
        except FileExistsError:
            next_num += 1

    return issue_filepath


def run_maestro_flow(maestro_bin, device_id, flow_path, debug_dir):
    """Runs a single flow with Maestro CLI and detects pass/fail robustly.
    
    Prevents false negatives when Maestro passes assertions but crashes during shutdown/logging.
    """
    os.makedirs(debug_dir, exist_ok=True)
    cmd = [maestro_bin, "--device", device_id, "test", flow_path, "--debug-output", debug_dir]
    start = time.time()
    res = subprocess.run(cmd, capture_output=True, text=True)
    duration = time.time() - start
    output = (res.stdout or "") + "\n" + (res.stderr or "")

    # Robust pass/fail parsing
    has_passed_count = bool(re.search(r"Passed:\s*([1-9]\d*)", output, re.IGNORECASE))
    has_failed_count = bool(re.search(r"Failed:\s*([1-9]\d*)", output, re.IGNORECASE))
    if res.returncode == 0:
        # Exit 0: only a Maestro step status line ending in FAILED counts; a label such as
        # `Assert that "Upload FAILED" is visible... COMPLETED` must not turn a pass into a failure.
        has_failed_word = bool(re.search(r"\bFAILED(?:\x1b\[[0-9;]*m)?[ \t\r]*$", output, re.MULTILINE))
    else:
        has_failed_word = "FAILED" in output
    has_failed_marker = has_failed_word or "✗" in output or "Assertion error" in output

    if res.returncode == 0:
        passed = not has_failed_count and not has_failed_marker
        warning = ""
    else:
        # Exit code != 0: forgive it only with an explicit "Passed: N" summary and no failure signal.
        # A bare "✓"/"PASSED"/"COMPLETED" is NOT enough: those lines also appear for the early steps of a flow
        # that fails later, which would turn a real failure into a false PASS (and false MR "evidence").
        if has_passed_count and not has_failed_count and not has_failed_marker:
            passed = True
            warning = f"⚠️ Assertions passed, but Maestro exited with code {res.returncode} (runner log crash ignored)."
        else:
            passed = False
            warning = ""

    # Extract clean error message if failed
    error_summary = ""
    if not passed:
        lines = [l.strip() for l in output.splitlines() if l.strip()]
        err_lines = [l for l in lines if "error" in l.lower() or "fail" in l.lower() or "not found" in l.lower() or "timed out" in l.lower()]
        error_summary = "\n".join(err_lines[-4:]) if err_lines else output[-300:]

    return {
        "passed": passed,
        "warning": warning,
        "duration": duration,
        "output": output,
        "error_summary": error_summary,
    }


def start_token_tracking(track_enabled=True):
    """Starts or validates token tracking after all preconditions (flows, device, preflight, Maestro) pass.

    Returns a list of warning strings to be logged into progress.log.
    """
    if not track_enabled:
        return []
    mark = Path(".maestro/.run/token-start.json")
    # If spawned in an external Terminal by a parent suite-runner, reuse the fresh mark it just wrote
    if os.environ.get("MAESTRO_TOKEN_MARK_INHERITED") == "1" and mark.exists():
        try:
            data = json.loads(mark.read_text(encoding="utf-8"))
            if data.get("created_at"):
                return []
        except Exception:
            pass

    token_script = Path(__file__).with_name("token-usage.py")
    if not token_script.exists():
        msg = f"⚠️ Token tracking not started: script not found at {token_script}"
        print(msg)
        return [msg]

    warnings = []
    try:
        r = subprocess.run([sys.executable, str(token_script), "start"], capture_output=True, text=True)
        out_text = (r.stdout or "") + "\n" + (r.stderr or "")
        if r.returncode != 0:
            msg = f"⚠️ Token tracking failed to start (exit {r.returncode}): {out_text.strip()}"
            print(msg)
            warnings.append(msg)
        else:
            for line in out_text.splitlines():
                line_s = line.strip()
                if line_s.startswith("WARNING:"):
                    w_msg = f"⚠️ {line_s}"
                    print(w_msg)
                    warnings.append(w_msg)
    except Exception as e:
        msg = f"⚠️ Token tracking failed to start: {e}"
        print(msg)
        warnings.append(msg)
    return warnings


def write_token_report(out_dir, track_enabled=True):
    """Writes the token report at suite end when a session ran `token-usage.py start`.

    Done here rather than left to the session: a backgrounded or --open-terminal run returns at once,
    and the session moves on before the suite ends, so a report left to it gets skipped.
    """
    if not track_enabled:
        return ""
    mark = Path(".maestro/.run/token-start.json")
    if not mark.exists():
        line = "⚠️ No token-start mark — token usage not measured"
        print(line)
        return line
    out = out_dir / f"{dt.datetime.now().strftime('%y%m%d-%H%M')}-token-usage.md"
    until = dt.datetime.now(dt.timezone.utc).isoformat().replace("+00:00", "Z")
    script = Path(__file__).with_name("token-usage.py")
    r = subprocess.run([sys.executable, str(script), "report", str(out), "--until", until],
                       capture_output=True, text=True)
    text = (r.stdout + r.stderr).strip()
    line = f"🪙 Token usage: {text}" if r.returncode == 0 else f"⚠️ Token report not written: {text}"
    print(line)
    if r.returncode == 0:
        mark.unlink()  # one report per start; a second suite needs its own start
    return line


USER_HEADLESS_INTENT_RE = re.compile(r"(--headless|--no-terminal|\bheadless\b|\bno[- ]terminal\b)", re.IGNORECASE)


def _user_requested_headless():
    """Returns True if the user's latest chat prompt explicitly requested --headless / --no-terminal,
    False if the user prompt did not request it, or None if no session transcript is active."""
    if os.environ.get("SUITE_RUNNER_ALLOW_HEADLESS") == "1":
        return True
    try:
        import glob as _glob
        path, fmt = None, "unknown"
        env_path = os.environ.get("CLAUDE_TRANSCRIPT_PATH")
        if env_path and os.path.isfile(env_path):
            path, fmt = env_path, "claude"
        elif os.environ.get("CLAUDECODE") == "1":
            proj = os.path.expanduser("~/.claude/projects/" + re.sub(r"[^A-Za-z0-9]", "-", os.getcwd()))
            for k in ("CLAUDE_SESSION_ID", "CLAUDE_CODE_SESSION_ID"):
                sid = os.environ.get(k)
                if sid and os.path.isfile(os.path.join(proj, f"{sid}.jsonl")):
                    path, fmt = os.path.join(proj, f"{sid}.jsonl"), "claude"
                    break
            if not path:
                files = _glob.glob(proj + "/*.jsonl")
                if files:
                    path, fmt = max(files, key=os.path.getmtime), "claude"
        if not path:
            conv_id = os.environ.get("ANTIGRAVITY_CONVERSATION_ID")
            app_dir = os.environ.get("ANTIGRAVITY_APP_DATA_DIR", os.path.expanduser("~/.gemini/antigravity"))
            if conv_id and app_dir:
                cand = os.path.join(app_dir, "brain", conv_id, ".system_generated", "logs", "transcript.jsonl")
                if os.path.isfile(cand):
                    path, fmt = cand, "antigravity"
        if not path:
            brain_glob = _glob.glob(os.path.expanduser("~/.gemini/antigravity/brain/*/.system_generated/logs/transcript.jsonl"))
            if brain_glob:
                newest = max(brain_glob, key=os.path.getmtime)
                if (dt.datetime.now().timestamp() - os.path.getmtime(newest)) / 60.0 < 30:
                    path, fmt = newest, "antigravity"
        if not path or not os.path.isfile(path):
            return None

        latest_user_text = ""
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                try:
                    o = json.loads(line)
                except Exception:
                    continue
                if fmt == "antigravity":
                    if o.get("type") == "USER_INPUT":
                        raw = o.get("content") or ""
                        m = re.search(r"<USER_REQUEST>(.*?)</USER_REQUEST>", raw, re.DOTALL)
                        latest_user_text = m.group(1).strip() if m else raw.strip()
                else:
                    if o.get("type") != "user":
                        continue
                    msg = o.get("message") or {}
                    c = msg.get("content")
                    text = (
                        c if isinstance(c, str)
                        else " ".join(b.get("text", "") for b in (c or []) if isinstance(b, dict) and b.get("type") == "text")
                    ).strip()
                    if not text:
                        continue
                    if text.startswith("Base directory for this skill"):
                        m_arg = re.search(r"^ARGUMENTS:\s*(.+)$", text, re.MULTILINE)
                        if m_arg:
                            latest_user_text = f"{latest_user_text} {m_arg.group(1)}".strip()
                        continue
                    if not o.get("isMeta") and ("<command-name>" in text or "<command-message>" in text or not text.startswith("<")):
                        latest_user_text = text
        if not latest_user_text:
            return None
        return bool(USER_HEADLESS_INTENT_RE.search(latest_user_text))
    except Exception:
        return None


def main():
    parser = argparse.ArgumentParser(description="High-Volume E2E Test Suite Runner for Dev & QC")
    parser.add_argument("target", help="Folder of YAML flows, ticket folder, or single YAML file")
    parser.add_argument("-m", "--mode", choices=["repro", "step", "regression", "smoke"], help="Execution mode preset (repro, step, regression, smoke)")
    parser.add_argument("--device", help="ADB device ID")
    parser.add_argument("--resume", action="store_true", help="Resume from previous checkpoint")
    parser.add_argument("--fail-fast", nargs="?", const=1, type=int, help="Stop after N failures (default 1)")
    parser.add_argument("--filter", help="Filter flows by keyword or tag (e.g. @smoke)")
    parser.add_argument("--repro", action="store_true", help="Shortcut for '-m repro' — runs only reproduction flows (ac-01-repro.yaml)")
    parser.add_argument("--no-reset", action="store_true", help="Skip app force-stop and relaunch between tests")
    parser.add_argument("--app-pkg", default=os.environ.get("ANDROID_APP_PKG"),
                        help="Target app package (or env ANDROID_APP_PKG). Required unless --no-reset and --skip-preflight")
    parser.add_argument("--splash-activity", default=os.environ.get("ANDROID_SPLASH_ACTIVITY"),
                        help="Launch activity for the between-flow reset (or env ANDROID_SPLASH_ACTIVITY); "
                             "omitted -> the package's launcher entry is started")
    parser.add_argument("--require-env", help="Comma-separated list of required env variables/tokens (e.g. API_AUTH_TOKEN)")
    parser.add_argument("--mock-gps", help="Mock GPS latitude and longitude (e.g. '37.4220,-122.0841')")
    parser.add_argument("--skip-preflight", action="store_true", help="Skip preflight environment checks")
    parser.add_argument("--output-dir", help="Output directory for reports and logs")
    parser.add_argument("--dry-run", action="store_true", help="List flows that would be executed and exit")
    parser.add_argument("--open-terminal", action="store_true", help="Launch suite in a new external macOS Terminal window for real-time live monitoring")
    parser.add_argument("--new-terminal", action="store_true", help="Force opening a new external Terminal window instead of reusing existing monitor window")
    parser.add_argument("--headless", "--no-terminal", dest="headless", action="store_true", help="Run directly in current shell without opening an external Terminal window (only when explicitly requested by user)")
    parser.add_argument("--_terminal-child", dest="terminal_child", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--no-token-track", action="store_true", help="Skip automatic token usage tracking")
    parser.add_argument("--no-device-lock", action="store_true", help="Bypass automatic device locking and leasing")
    parser.add_argument(
        "--install",
        nargs="?",
        const="auto",
        default=None,
        metavar="APK_PATH",
        help="Install APK onto the locked device before running tests (auto-detects debug APK in build outputs if path is omitted)",
    )
    parser.add_argument("--apk", dest="apk_path", help="Explicit APK file path to install (used with or as alternative to --install)")

    args = parser.parse_args()

    # Guard against unprompted AI Agent `--headless` calls (honor `--headless` when run directly by user in TTY or requested in prompt)
    if args.headless and not args.dry_run and not args.terminal_child:
        is_agent_call = (
            os.environ.get("CLAUDECODE") == "1"
            or bool(os.environ.get("ANTIGRAVITY_CONVERSATION_ID"))
            or not sys.stdout.isatty()
        )
        if is_agent_call and _user_requested_headless() is False:
            print("⚠️ [guard] Ignoring unrequested `--headless` flag (user prompt did not request headless). Enforcing live Terminal window...")
            args.headless = False

    # 1. Resolve Mode & Preset Defaults
    mode = args.mode
    if not mode and args.repro:
        mode = "repro"

    is_auto_detected = False
    if not mode:
        # Context-aware fallback: auto-detect from target if no mode was explicitly passed
        target_lower = args.target.lower()
        if "regression" in target_lower:
            mode = "regression"
            is_auto_detected = True
        elif "repro" in target_lower:
            mode = "repro"
            is_auto_detected = True
        else:
            mode = "step"
            is_auto_detected = True

    # Apply Mode Presets (explicit user flags always have higher precedence)
    if mode == "repro":
        if args.filter is None:
            args.filter = "repro"
        if args.fail_fast is None:
            args.fail_fast = 1
        if not args.headless and not args.terminal_child and not args.open_terminal:
            args.open_terminal = True
    elif mode == "regression":
        args.resume = True
        if not args.headless and not args.terminal_child and not args.open_terminal:
            args.open_terminal = True
    elif mode == "step":
        if args.fail_fast is None:
            args.fail_fast = 1
        if not args.headless and not args.terminal_child and not args.open_terminal:
            args.open_terminal = True
    elif mode == "smoke":
        if args.filter is None:
            args.filter = "@smoke"
        if args.fail_fast is None:
            args.fail_fast = 1
        if not args.headless and not args.terminal_child and not args.open_terminal:
            args.open_terminal = True

    # If --headless or internal --_terminal-child is active, disable --open-terminal
    if args.headless or args.terminal_child:
        args.open_terminal = False

    # Print Configuration Banner for complete visibility
    mode_label = (mode.upper() + (" (auto-detected)" if is_auto_detected else "")) if mode else "CUSTOM"
    if args.open_terminal:
        term_label = "EXTERNAL TERMINAL"
    elif args.terminal_child:
        term_label = "LIVE TERMINAL MONITOR"
    else:
        term_label = "IN-PROCESS (CURRENT SHELL)"
    ff_label = f"STOP AFTER {args.fail_fast} FAILURE(S)" if args.fail_fast else "RUN ALL"
    filter_label = f"'{args.filter}'" if args.filter else "NONE (ALL FLOWS)"
    install_target = args.apk_path or args.install
    install_label = f"YES ({install_target})" if install_target else "NO (PRE-INSTALLED)"
    run_time_str = dt.datetime.now().strftime("%H:%M:%S")

    print("=" * 70)
    print(f"⚙️  SUITE CONFIGURATION [{run_time_str}]:")
    print(f"   • Target:    {args.target}")
    print(f"   • Mode:      {mode_label}")
    print(f"   • Terminal:  {term_label}")
    print(f"   • Fail-Fast: {ff_label}")
    print(f"   • Filter:    {filter_label}")
    print(f"   • Install:   {install_label}")
    print("=" * 70)

    # Smart target resolution (e.g. plans/<TICKET>/REGRESSION.md -> .maestro/<TICKET>/regression)
    target_str = args.target
    p_target = Path(target_str)
    if p_target.suffix == ".md" or "plans" in p_target.parts or re.match(r"^[A-Z]+-\d+$", target_str, re.IGNORECASE):
        m_epic = re.search(r"([A-Z]+-\d+)", target_str, re.IGNORECASE)
        if m_epic:
            epic_code = m_epic.group(1).upper()
            cand_reg = Path(f".maestro/{epic_code}/regression")
            cand_epic = Path(f".maestro/{epic_code}")
            if "regression" in target_str.lower() and cand_reg.exists():
                target_str = str(cand_reg)
                print(f"💡 Resolved plan target to regression suite: {target_str}")
            elif cand_epic.exists():
                target_str = str(cand_epic)
                print(f"💡 Resolved plan target to epic folder: {target_str}")

    # Discover flows before starting token tracking or opening external Terminal
    flows = find_flows(target_str, args.filter)
    if not flows:
        sys.exit(f"No valid YAML flows found in '{args.target}' (resolved='{target_str}', filter='{args.filter or ''}')")

    if args.dry_run:
        print(f"Discovered {len(flows)} flows in {args.target}:")
        for i, f in enumerate(flows, start=1):
            tag_str = f" [{' '.join(f['tags'])}]" if f["tags"] else ""
            step_str = f" [{f['step_title']}]" if f.get("step_title") else ""
            print(f"  {i:03d}.{step_str} {f['ac']}: {f['title']}{tag_str} ({f['path']})")
        sys.exit(0)

    # Detect device & run preflight before starting token tracking or spawning external Terminal
    enable_lock = not args.no_device_lock
    project = load_project_config()
    args.app_pkg = args.app_pkg or project.get("app_pkg")
    args.splash_activity = args.splash_activity or project.get("splash_activity")
    if not args.app_pkg and not (args.no_reset and args.skip_preflight):
        sys.exit(
            "BLOCKED: no app package configured. Pass --app-pkg <applicationId> (and optionally --splash-activity), "
            f"export ANDROID_APP_PKG / ANDROID_SPLASH_ACTIVITY, or set \"app_pkg\" in {PROJECT_CONFIG}. "
            "A placeholder default would reset the wrong app."
        )

    # The Terminal child takes over the lock its parent left in handoff (see mark_lock_handoff below).
    device_id = detect_device(args.device, target=str(args.target), enable_lock=enable_lock,
                              take_handoff=args.terminal_child)
    os.environ["ANDROID_SERIAL"] = device_id

    lock_handed_off = False
    if enable_lock:
        atexit.register(lambda: release_device_lock(device_id) if not lock_handed_off else None)

    # Isolated APK installation on locked device if requested
    if args.install or args.apk_path:
        install_apk_on_device(device_id, args.install, args.apk_path, project.get("apk_glob"))

    if not args.skip_preflight:
        req_envs = [e.strip() for e in args.require_env.split(",")] if args.require_env else None
        run_preflight_checks(device_id, args.app_pkg, req_envs, args.mock_gps)

    # Determine Maestro binary
    maestro_bin = MAESTRO
    if not os.path.exists(maestro_bin) and not shutil.which("maestro"):
        sys.exit(f"BLOCKED: Maestro CLI binary not found at '{maestro_bin}' or on PATH. Please install Maestro or verify ~/.maestro/bin/maestro.")

    # Auto token tracking: start only AFTER flows, device, preflight, and Maestro are verified,
    # and BEFORE spawning external Terminal so CLAUDECODE / ANTIGRAVITY_CONVERSATION_ID env vars are captured.
    track_tokens = not args.no_token_track
    token_start_warnings = start_token_tracking(track_tokens)

    # If --open-terminal is requested, spawn or reuse an external Terminal window on macOS and exit
    if args.open_terminal:
        # Build child arguments using internal --_terminal-child to prevent recursive window spawns
        # Omit --install and --apk since APK was already installed onto the locked device above
        remaining_args = []
        skip_next = False
        raw_argv = sys.argv[1:]
        for i, a in enumerate(raw_argv):
            if skip_next:
                skip_next = False
                continue
            if a in ("--open-terminal", "--new-terminal", "--headless", "--no-terminal"):
                continue
            if a in ("--apk",):
                skip_next = True
                continue
            if a.startswith("--apk="):
                continue
            if a == "--install":
                if i + 1 < len(raw_argv) and not raw_argv[i + 1].startswith("-"):
                    skip_next = True
                continue
            if a.startswith("--install="):
                continue
            remaining_args.append(a)

        if "--_terminal-child" not in remaining_args:
            remaining_args.append("--_terminal-child")
        if "--skip-preflight" not in remaining_args:
            remaining_args.append("--skip-preflight")
        if "--device" not in remaining_args:
            remaining_args.extend(["--device", device_id])
        # The new Terminal does not inherit this process's env: pass the resolved app config explicitly.
        if args.app_pkg and not any(a == "--app-pkg" or a.startswith("--app-pkg=") for a in remaining_args):
            remaining_args.extend(["--app-pkg", args.app_pkg])
        if args.splash_activity and not any(a == "--splash-activity" or a.startswith("--splash-activity=") for a in remaining_args):
            remaining_args.extend(["--splash-activity", args.splash_activity])
        script_path = os.path.abspath(sys.argv[0])
        cwd = os.getcwd()

        # Everything below is interpolated into a shell command run in a separate Terminal, outside the agent's
        # permission checks. Quote every value with shlex and refuse control characters outright.
        for value in [*remaining_args, str(args.target), cwd, script_path]:
            if re.search(r"[\x00-\x1f\x7f]", str(value)):
                sys.exit("BLOCKED: control characters in arguments/paths are not allowed with --open-terminal.")
        quoted_args = " ".join(shlex.quote(a) for a in remaining_args)

        # Clear screen and show a timestamped divider banner in the monitor terminal
        run_time = dt.datetime.now().strftime("%H:%M:%S")
        divider = "═" * 70
        monitor_title = f"Test Monitor [{device_id}]"
        as_title = monitor_title.replace('\\', '\\\\').replace('"', '\\"')  # AppleScript string literal
        banner_text = f"🔄 [{run_time}] E2E RUN ({device_id}): {args.target}"
        banner_cmd = (
            f"printf '\\033]0;%s\\007' {shlex.quote(monitor_title)} && "
            f"clear && "
            f"printf '\\033[1;36m%s\\n%s\\n%s\\033[0m\\n\\n' "
            f"{shlex.quote(divider)} {shlex.quote(banner_text)} {shlex.quote(divider)} && "
        )

        full_cmd = (
            f'{banner_cmd}'
            f'export MAESTRO_TOKEN_MARK_INHERITED=1 && '
            f'export ANDROID_SERIAL={shlex.quote(device_id)} && '
            f'export PATH={shlex.quote(PLATFORM_TOOLS + ":" + MAESTRO_BIN_DIR)}:"$PATH" && '
            f'cd {shlex.quote(cwd)} && python3 {shlex.quote(script_path)} {quoted_args}'
        )

        # Support iTerm2 or macOS Terminal.app based on active environment
        term_program = os.environ.get("TERM_PROGRAM", "").lower()
        launched = False
        force_new_term = "true" if args.new_terminal else "false"
        if enable_lock:
            # This process exits once the Terminal is launched: keep the lock valid until the child takes it over.
            mark_lock_handoff(device_id)

        if "iterm" in term_program:
            escaped_cmd = full_cmd.replace('\\', '\\\\').replace('"', '\\"')
            iterm_script = f'''
            tell application "iTerm"
                activate
                set targetSession to missing value
                if not {force_new_term} then
                    repeat with w in windows
                        repeat with t in tabs of w
                            repeat with s in sessions of t
                                try
                                    if name of s contains "{as_title}" or name of w contains "{as_title}" then
                                        set targetSession to s
                                        select w
                                        select t
                                        select s
                                        exit repeat
                                    end if
                                end try
                            end repeat
                            if targetSession is not missing value then exit repeat
                        end repeat
                        if targetSession is not missing value then exit repeat
                    end repeat
                end if

                if targetSession is not missing value then
                    tell targetSession
                        write text "{escaped_cmd}"
                    end tell
                else
                    set newWindow to (create window with default profile)
                    tell current session of newWindow
                        write text "{escaped_cmd}"
                    end tell
                end if
            end tell
            '''
            try:
                subprocess.run(["osascript", "-e", iterm_script], check=True)
                launched = True
            except Exception:
                launched = False

        if not launched:
            escaped_cmd = full_cmd.replace('\\', '\\\\').replace('"', '\\"')
            terminal_script = f'''
            tell application "Terminal"
                activate
                set targetTab to missing value
                if not {force_new_term} then
                    repeat with w in windows
                        try
                            if name of w contains "{as_title}" then
                                set targetTab to selected tab of w
                                set index of w to 1
                                exit repeat
                            end if
                        end try
                    end repeat
                end if

                if targetTab is not missing value then
                    do script "{escaped_cmd}" in targetTab
                else
                    do script "{escaped_cmd}"
                end if
            end tell
            '''
            try:
                subprocess.run(["osascript", "-e", terminal_script], check=True)
                launched = True
            except Exception as e:
                print(f"Warning: Could not launch Terminal window ({e}). Running in current process instead...")

        if launched:
            lock_handed_off = True
            reused_str = "reused existing" if not args.new_terminal else "new window"
            print(f"🚀 Successfully launched live monitor in external Terminal ({reused_str}) [{monitor_title}]!")
            print(f"👉 Command executing: {full_cmd}")
            print("⏳ Tests are now running live in the external Terminal window.")
            print("⛔ DO NOT re-run with --headless. Wait for `🏁 COMPLETED` in the progress log.")
            return 0
        if enable_lock:
            mark_lock_handoff(device_id, grace=0)  # no Terminal: the suite runs here, nothing is handed off

    # For in-process or terminal-child runs, ensure lock is refreshed with current PID and cleanup registered
    if enable_lock:
        if not acquire_device_lock(device_id, str(args.target), take_handoff=args.terminal_child):
            sys.exit(f"BLOCKED: Lost the lock on device '{device_id}' to another run ({_lock_holder(device_id)}).")
        setup_lock_cleanup(device_id)

    # Output directory setup
    if args.output_dir:
        out_dir = Path(args.output_dir)
    else:
        target_p = Path(target_str)
        base_dir = target_p if target_p.is_dir() else target_p.parent
        out_dir = base_dir / "e2e-runs"

    # Default artifact dir is dedicated to this tool, so it is made self-gitignored (logcat/screenshots/UI dumps).
    # A user-chosen --output-dir may hold other files: never hide those behind a blanket ignore.
    ensure_private_dir(str(out_dir), ignore_all=(out_dir.name == "e2e-runs"))
    if out_dir.name != "e2e-runs":
        print(f"⚠️  Custom --output-dir '{out_dir}': add it to .gitignore — it will contain logcat, screenshots and UI dumps.")
    issues_dir = out_dir.parent / "issues" if out_dir.name == "e2e-runs" else out_dir / "issues"
    checkpoint_file = out_dir / "checkpoint.json"
    progress_log = out_dir / f"{dt.datetime.now().strftime('%y%m%d-%H%M')}-progress.log"
    if token_start_warnings:
        with open(progress_log, "a", encoding="utf-8") as f:
            for w in token_start_warnings:
                f.write(f"{w}\n")

    # Checkpoint handling
    # A checkpoint is only valid for the exact code + installed build it was produced against. Without this, a
    # PASSED recorded before a fix would be skipped (never re-run) and reported as verified after it.
    current_fp = run_fingerprint(args.app_pkg, device_id, exclude_dirs=[out_dir, issues_dir]) if args.app_pkg else ""
    flow_paths = {f["path"] for f in flows}
    checkpoint_data = {"completed": {}, "passed": 0, "failed": 0, "fingerprint": current_fp}
    if args.resume and checkpoint_file.exists():
        try:
            with open(checkpoint_file, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            old_fp = loaded.get("fingerprint")
            if old_fp is None or old_fp != current_fp:
                print("⚠️  Checkpoint is from different code/build (or an older format): ignoring it and re-running "
                      "every flow so no stale PASSED is reported.")
            else:
                checkpoint_data = loaded
                # Keep only still-valid PASSED entries (flow file unchanged). FAILED entries and edited flows are
                # re-run, so they must not stay in the counters (previously they were counted twice).
                completed = checkpoint_data.setdefault("completed", {})
                for p in list(completed):
                    d = completed[p]
                    if d.get("status") != "PASSED" or d.get("flow_sha1") != file_sha1(p):
                        del completed[p]
                # Entries of flows outside this run (another --filter) stay for later resumes but are not counted.
                checkpoint_data["passed"] = sum(1 for p in completed if p in flow_paths)
                checkpoint_data["failed"] = 0
                print(f"Resuming from checkpoint: {checkpoint_data['passed']} already verified.")
        except Exception as e:
            print(f"Warning: could not read checkpoint ({e}), starting clean.")
    if args.resume and not current_fp.strip("|"):
        print("⚠️  Could not fingerprint the code/build (not a git repo, or no --app-pkg): resume cannot detect staleness.")

    total = len(flows)
    verified_count = checkpoint_data.get("passed", 0)
    failed_count = checkpoint_data.get("failed", 0)

    print("=" * 70)
    print(f"🚀 E2E SUITE RUNNER: {total} flows loaded on [{device_id}]")
    if args.filter:
        print(f"🎯 Filter: '{args.filter}'")
    if args.resume:
        print(f"🔄 Resume enabled: skipping already verified cases")
    if args.fail_fast:
        print(f"🛑 Fail-fast enabled: will stop after {args.fail_fast} failure(s)")
    print("=" * 70)

    start_suite_time = time.time()
    is_tty = sys.stdout.isatty()
    current_step = ""
    interrupted = False

    # ANSI color codes for rich live Terminal streaming
    CLR_LINE = "\033[2K\r"
    C_RESET = "\033[0m" if is_tty else ""
    C_GREEN = "\033[1;32m" if is_tty else ""
    C_RED = "\033[1;31m" if is_tty else ""
    C_YELLOW = "\033[1;33m" if is_tty else ""
    C_CYAN = "\033[1;36m" if is_tty else ""
    C_DIM = "\033[2m" if is_tty else ""

    try:
        for idx, flow in enumerate(flows, start=1):
            ac = flow["ac"]
            title = flow["title"]
            step_title = flow.get("step_title", "")
            flow_path = flow["path"]

            # Step header banner whenever step/category changes
            if step_title and step_title != current_step:
                current_step = step_title
                banner = f"\n━━━ 📌 {current_step} ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
                print(f"{C_CYAN}{banner}{C_RESET}" if is_tty else banner, flush=True)
                with open(progress_log, "a", encoding="utf-8") as f:
                    f.write(f"\n{banner}\n")

            step_prefix = f"[{current_step}] " if current_step else ""

            # Check if already completed in resume mode
            prev_result = checkpoint_data.get("completed", {}).get(flow_path)
            if (
                args.resume
                and prev_result
                and prev_result.get("status") == "PASSED"
                and prev_result.get("flow_sha1") == file_sha1(flow_path)  # an edited flow must run again
            ):
                skip_msg = f"{step_prefix}[{idx:03d}/{total:03d}] ⏩ {ac}: {title} - skipped (already verified)"
                print(f"{C_DIM}{skip_msg}{C_RESET}" if is_tty else skip_msg, flush=True)
                continue

            # Real-time ANSI stream: running status
            if is_tty:
                print(f"{CLR_LINE}{step_prefix}[{idx:03d}/{total:03d}] {C_YELLOW}🔄 Running {ac}: {title}...{C_RESET}", end="", flush=True)
            else:
                print(f"{step_prefix}[{idx:03d}/{total:03d}] 🔄 Running {ac}: {title}...", flush=True)

            # Teardown / Reset before executing flow
            if not args.no_reset:
                reset_app_state(args.app_pkg, args.splash_activity, device_id)

            debug_dir = os.path.join(out_dir, "debug", f"{idx:03d}_{ac}")
            run_res = run_maestro_flow(maestro_bin, device_id, flow_path, debug_dir)
            duration_s = int(round(run_res["duration"]))

            if run_res["passed"]:
                verified_count += 1
                warn_extra = f" {run_res['warning']}" if run_res.get("warning") else ""
                log_line = f"{step_prefix}[{idx:03d}/{total:03d}] ✅ {ac}: {title} - verified - {verified_count}/{total} [{duration_s}s]{warn_extra}"
                if is_tty:
                    print(f"{CLR_LINE}{C_GREEN}{log_line}{C_RESET}", flush=True)
                else:
                    print(f"{log_line}", flush=True)
                checkpoint_data.setdefault("completed", {})[flow_path] = {
                    "status": "PASSED",
                    "step": current_step,
                    "ac": ac,
                    "title": title,
                    "duration": duration_s,
                    "flow_sha1": file_sha1(flow_path),
                }
                checkpoint_data["passed"] = verified_count
            else:
                failed_count += 1
                log_line = f"{step_prefix}[{idx:03d}/{total:03d}] ❌ {ac}: {title} - FAILED [{duration_s}s]"
                if is_tty:
                    print(f"{CLR_LINE}{C_RED}{log_line}{C_RESET}", flush=True)
                else:
                    print(f"{log_line}", flush=True)
                
                # Robust evidence capture & instant issue report generation
                artifacts = capture_failure_artifacts(device_id, debug_dir, ac)
                issue_path = generate_issue_report(flow, run_res["error_summary"], artifacts, str(issues_dir))
                
                if artifacts.get("screenshot"):
                    print(f"          ├── 📸 Snapshot: {artifacts['screenshot']}")
                if artifacts.get("hierarchy"):
                    print(f"          ├── 🔍 UI Hierarchy: {artifacts['hierarchy']}")
                print(f"          └── 📝 ISSUE LOGGED: {issue_path}", flush=True)

                checkpoint_data.setdefault("completed", {})[flow_path] = {
                    "status": "FAILED",
                    "step": current_step,
                    "ac": ac,
                    "title": title,
                    "duration": duration_s,
                    "issue": issue_path,
                    "evidence": artifacts,
                    "flow_sha1": file_sha1(flow_path),
                }
                checkpoint_data["failed"] = failed_count

            # Append to progress log
            with open(progress_log, "a", encoding="utf-8") as f:
                f.write(f"{log_line}\n")

            # Save checkpoint atomically
            write_json_atomic(checkpoint_file, checkpoint_data)

            # Check fail-fast condition
            if args.fail_fast and failed_count >= args.fail_fast:
                print("\n" + "!" * 70)
                print(f"🛑 Fail-fast threshold reached ({failed_count} failure(s)). Stopping suite early.")
                print("!" * 70)
                break
    except KeyboardInterrupt:
        interrupted = True
        msg = "\n🛑 Suite interrupted (Ctrl+C / SIGTERM). Writing summary and token report..."
        print(msg, flush=True)
        with open(progress_log, "a", encoding="utf-8") as f:
            f.write(f"{msg.strip()}\n")
        write_json_atomic(checkpoint_file, checkpoint_data)  # everything finished so far stays resumable

    total_suite_duration = time.time() - start_suite_time
    mins, secs = divmod(int(total_suite_duration), 60)

    # Print Final Summary Banner
    print("\n" + "=" * 70)
    status_label = "INTERRUPTED" if interrupted else "COMPLETED"
    final_banner = f"🏁 {status_label}: ✅ {verified_count} Passed | ❌ {failed_count} Failed | Total: {total} | Duration: {mins}m {secs}s"
    if is_tty:
        c_final = C_GREEN if (failed_count == 0 and not interrupted) else C_RED
        print(f"{c_final}{final_banner}{C_RESET}")
    else:
        print(final_banner)
    print(f"📁 Checkpoint: {checkpoint_file}")
    print(f"📝 Issues: {issues_dir}")
    print("=" * 70)

    # Write Markdown Summary Report
    summary_md_path = out_dir / f"{dt.datetime.now().strftime('%y%m%d-%H%M')}-epic-summary.md"
    with open(summary_md_path, "w", encoding="utf-8") as f:
        f.write(f"## E2E Suite Run — ✅ {verified_count} passed · ❌ {failed_count} failed · Total {total}\n\n")
        f.write(f"Device: `{device_id}` · Duration: {mins}m {secs}s\n\n")
        f.write("| Step | AC | Title | Result | Duration | Evidence / Issue |\n")
        f.write("|---|---|---|---|---|---|\n")
        for p, d in checkpoint_data.get("completed", {}).items():
            if p not in flow_paths:
                continue
            status_icon = "✅ Passed" if d["status"] == "PASSED" else "❌ FAILED"
            step_col = d.get("step") or "—"
            issue_link = f"[{os.path.basename(d['issue'])}]({d['issue']})" if "issue" in d else f"`{os.path.basename(p)}`"
            f.write(f"| {step_col} | {d['ac']} | {d['title']} | {status_icon} | {d['duration']}s | {issue_link} |\n")
    
    print(f"📊 Summary report: {summary_md_path}")
    token_line = write_token_report(out_dir, track_tokens)

    # The session waits on this file, not on stdout: with --open-terminal stdout is another window.
    with open(progress_log, "a", encoding="utf-8") as f:
        if token_line:
            f.write(f"{token_line}\n")
        f.write(f"{final_banner}\n")
        f.write(f"📊 Summary report: {summary_md_path}\n")
    if enable_lock:
        release_device_lock(device_id)
    if interrupted:
        return 130
    return 0 if failed_count == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
