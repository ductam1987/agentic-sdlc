#!/usr/bin/env python3
"""
pre-tool-guard.py — Zero-token PreToolUse mechanical guardrails for Mobile Agent Skills.

Enforces hard rules before a tool executes:
1. [domain-purity-guard] Blocks `import android.*` / `import androidx.*` inside `/domain/` Kotlin files, and the
   imports a project lists under `domain_rules` in `.agentic/project.json` (any language).
2. [maestro-static-gate] Blocks invalid Maestro YAML filenames, coordinate taps (`point:`), and missing assertions.
3. [command-safety-guard] Blocks raw `maestro test` CLI calls (enforces `suite-runner.py`) and asks before
   destructive/outward commands (`git push`, `git reset --hard`, `git clean -f`, `adb uninstall`).
4. [multi-device-guard] Blocks un-isolated `./gradlew ... install...` when 2+ emulators/devices are active
   without ANDROID_SERIAL.
5. [secrets-guard] Blocks reading/editing signing & credential files (keystore/secrets/google-services/.env/...)
   and asks before any shell command that mentions them. `secret_paths` in `.agentic/project.json` adds more.
6. [git-ownership-guard] Only the human creates commits: denies `git commit` and other commit-creating
   commands, asks before `git rebase` / `git pull`. With `"commit_policy": "agent"` in `.agentic/project.json`
   a plain `git commit` of files staged by name passes. Staging everything (`git commit -a`, `git add -A|-u|.`)
   is denied; `--amend`, merge, cherry-pick, revert, am, `--no-verify`, `-c core.hooksPath=`,
   `git reset --soft|--mixed <ref>` and `git branch -D` ask.
7. [codegraph-guard] Denies the raw `codegraph` CLI; agents go through `skills/guard-blast/scripts/cg.py`.
8. [agent-config-guard] Asks before the agent edits what controls it: settings, hooks, MCP lists, installed rules
   and skill scripts, git hooks (and `core.hooksPath`); [project-config-guard] the same for `.agentic/project.json`.
   Shell commands that write those files (`sed -i`, `>`, `tee`, `cp`, `mv`, `rm`) ask too; reading them does not.
9. [global-change-guard] Asks before `curl ... | sh` and before `git config --global|--system` writes.
10. [attribution-guard] Denies `git commit`, `gh pr create|edit` and `glab mr create|update` whose message, title
   or body carries AI attribution (an AI `Co-Authored-By:` trailer, a "Generated with <tool>" line, a session link).

Output protocol (auto-detected from the payload):
  - Claude Code (`tool_name` / `tool_input`): documented PreToolUse protocol. A veto is
    `hookSpecificOutput.permissionDecision` = "deny" | "ask". "No objection" prints NOTHING and exits 0,
    because "allow" would skip the user's normal permission prompt.
  - Antigravity / Gemini CLI (`toolCall`): legacy `{"decision": "allow|deny|force_ask"}`.

Without an agent: `pre-tool-guard.py --check [FILE ...]` applies the file rules (secrets, domain imports, Maestro
flows) to the staged files, or to the named files, prints one line per problem and exits 1 if there is any. The git
pre-commit hook from `install.sh --git-hook` runs it. Questions the guard asks an agent (agent settings) are skipped.
`pre-tool-guard.py --strip-attribution <message file>` removes AI attribution lines from a commit message; the
commit-msg hook from `install.sh --git-hook` runs it, so it also covers `git commit -F <file>` and reused messages.

Limits (regex guard, not a sandbox): obfuscated shell (`eval`, base64, variable indirection) and indirect reads
(`grep -r` over a directory containing secrets) are not detected, nor are git aliases or `$VAR commit`.
The attribution guard reads the command line only: a message in a file (`-F`, `--body-file`) or a reused one
(`-C`, `--fill`) is not seen here. A script that writes agent settings (`python3 -c ...`) is not seen either.
Pair it with `permissions.deny` rules.
"""

from __future__ import annotations

import fnmatch
import functools
import json
import os
import pathlib
import re
import shlex
import sys

# subprocess, shutil, glob and datetime are imported where they are used: the hook runs before every tool call,
# and most calls never need them.

# --- Regex patterns aligned with skills/test-author/scripts/validate-flow.py ---
ANDROID_IMPORT_RE = re.compile(r"^\s*import\s+android(x)?\.", re.MULTILINE)
MAESTRO_FILE_RE = re.compile(r"^(ac-\d{2}-[a-z0-9-]+\.yaml|_.*\.yaml)$")
COORD_TAP_RE = re.compile(r"point:\s*[\"']?\s*\d+\s*,\s*\d+", re.IGNORECASE)
ASSERTION_RE = re.compile(r"^\s*-\s*(assertVisible|assertTrue|assertNotVisible):", re.MULTILINE)

# `maestro` as a command word (also path-qualified, inside `bash -c "..."`, `sh -c '...'`, after `--device X`),
# followed by `test`. `.maestro/` and `maestro/` directories and `maestro-foo` binaries do not match.
RAW_MAESTRO_TEST_RE = re.compile(r"(?:^|[^\w.-])maestro(?![\w/-])[^;&|\n]*?\btest\b")
HEADLESS_RUNNER_RE = re.compile(r"suite-runner\.py\b.*(?:\s|^)(--headless|--no-terminal)\b")
DRY_RUN_RE = re.compile(r"(?:\s|^)--dry-run\b")
USER_HEADLESS_INTENT_RE = re.compile(r"(--headless|--no-terminal|\bheadless\b|\bno[- ]terminal\b)", re.IGNORECASE)
DESTRUCTIVE_CMD_RE = re.compile(
    r"\b(git\s+reset\s+--hard|git\s+push\s+(?:-f|--force)|git\s+clean\s+-[a-z]*f[a-z]*"
    r"|git\s+push|adb\s+(?:-s\s+\S+\s+)?uninstall)\b"
)
GRADLE_INSTALL_RE = re.compile(r"(?:^|[;&|\s])(?:\./)?gradlew\b.*?\binstall[A-Za-z0-9_:]*", re.IGNORECASE)
ANDROID_SERIAL_IN_CMD_RE = re.compile(r"\bANDROID_SERIAL=\S+")
ADB_UNINSTALL_RE = re.compile(r"\badb\s+(?:-s\s+\S+\s+)?uninstall\b")

# --- Git ownership guard -------------------------------------------------------------------------------
GIT_VALUE_OPTS = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env"}
SHELL_NAMES = {"sh", "bash", "zsh", "dash", "eval"}
SHELL_OPERATORS = "();<>|&\n`"
UNPARSEABLE_COMMIT_RE = re.compile(r"\bgit\b[^;&|\n]*?\s(?:commit|commit-tree)(?![\w-])")
ASSIGNMENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
COMMAND_WRAPPERS = {"env", "sudo", "time", "nohup", "command", "exec", "timeout"}
PACKAGE_RUNNERS = {"npx", "bunx", "pnpm", "yarn", "npm", "bun"}
CODEGRAPH_SPEC_RE = re.compile(r"^(@colbymchenry/)?codegraph(@[\w.^~-]+)?$")
# subcommand -> flags with which it creates no commit
COMMIT_CREATING = {
    "commit": set(),
    "commit-tree": set(),
    "am": {"--abort", "--quit", "--show-current-patch"},
    "merge": {"--no-commit", "--squash", "--ff-only", "--abort", "--quit"},
    "cherry-pick": {"--no-commit", "-n", "--abort", "--quit"},
    "revert": {"--no-commit", "-n", "--abort", "--quit"},
}

# `git commit` options whose value is the next word (so a message is never read as a flag)
COMMIT_SHORT_VALUE_FLAGS = "mFCct"
COMMIT_LONG_VALUE_FLAGS = {
    "--message", "--trailer", "--author", "--date", "--file", "--reuse-message", "--reedit-message", "--fixup",
    "--squash", "--cleanup", "--template", "--pathspec-from-file",
}
STAGE_ALL_PATHS = {".", "./", ":/", "*"}
REV_EXPRESSION_RE = re.compile(r"[~^]|@\{")

# --- Attribution guard ---------------------------------------------------------------------------------
# One pattern list for the guard (deny) and for the commit-msg hook (strip). Every pattern must match a whole line.
AI_TOOL = (r"(?:claude(?:[ -]code)?|(?:openai[ -])?codex|chatgpt|gemini(?:[ -]cli)?|(?:github[ -])?copilot"
           r"|cursor(?:[ -]agent)?|antigravity)")
# A tool name, optionally with a model and a version: `Claude`, `Claude Sonnet 5.6`, `Claude Opus 4.7 (1M context)`.
AI_NAME = (AI_TOOL + r"(?:[ -](?:opus|sonnet|haiku|fable|mythos|pro|flash|ultra|gpt))?"
           r"(?:[ -]?v?\d+(?:[.-]\d+)*)?(?:\s*\([^)]*\))?")
AI_EMAIL = (r"(?:noreply@anthropic\.com|noreply@openai\.com|cursoragent@cursor\.com|copilot@github\.com"
            r"|(?:\d+\+)?copilot(?:\[bot\])?@users\.noreply\.github\.com)")
AI_TRAILER_RE = re.compile(
    r"co-authored-by:\s*(?:[^<]*<\s*" + AI_EMAIL + r"\s*>|" + AI_NAME + r"\s*(?:<[^>]*>)?)", re.IGNORECASE)
AI_TRAILER_ANYWHERE_RE = re.compile(r"co-authored-by:[^<\n]*<\s*" + AI_EMAIL + r"\s*>", re.IGNORECASE)
AI_GENERATED_RE = re.compile(
    r"[^\w\n]*generated (?:with|by)\s+\[?" + AI_NAME + r"\]?(?:\([^)]*\)?)?[\s.!]*", re.IGNORECASE)
AI_SESSION_LINK_RE = re.compile(
    r"(?:[\w-]+(?: [\w-]+)?:\s*)?<?https?://(?:claude\.ai/code/|chatgpt\.com/codex/|cursor\.com/agents)\S*",
    re.IGNORECASE)
REQUEST_COMMANDS = {"gh": ("pr", {"create", "edit"}), "glab": ("mr", {"create", "update"})}
UNPARSEABLE_REQUEST_RE = re.compile(
    r"\bgh\b[^;&|\n]*?\spr\s+(?:create|edit)\b|\bglab\b[^;&|\n]*?\smr\s+(?:create|update)\b")

# --- Secrets guard -------------------------------------------------------------------------------------
SENSITIVE_NAMES = {
    "keystore.properties",
    "secrets.properties",
    "local.properties",
    "local.defaults.properties",
    "google-services.json",
    "service-account.json",
    "gradle.properties.local",
    "newrelic.properties",
    "fabric.properties",
    # not Android-specific: package registry / cloud / SSH credentials, iOS Firebase config
    ".npmrc",
    ".pypirc",
    ".netrc",
    "kubeconfig",
    "credentials.json",
    "id_rsa",
    "id_ed25519",
    "id_ecdsa",
    "googleservice-info.plist",
}
SENSITIVE_SUFFIXES = (
    ".jks", ".keystore", ".p12", ".pfx", ".pem", ".key",
    ".tfvars", ".tfstate", ".tfstate.backup", ".mobileprovision", ".p8",
)
# A line that pulls in a module, in the languages a `domain_rules` entry may cover:
# import / from / using / use / #include / require(...) / a bare quoted path inside a Go import block.
IMPORT_LINE_RE = re.compile(r"^\s*(?:import|from|using|use|#include|export\b.*\bfrom)\b|\brequire\(|^\s*(?:[\w.]+\s+)?\"[^\"]+\"\s*$")
ENV_FILE_RE = re.compile(r"^\.env(\..+)?$", re.IGNORECASE)
ENV_TEMPLATE_SUFFIXES = (".example", ".sample", ".template", ".dist")
# Per-project settings. `secret_paths` adds names the built-in list cannot know (see README).
PROJECT_CONFIG = ".agentic/project.json"

# --- Agent config guard --------------------------------------------------------------------------------
# Files that can switch this guard off, grant permissions, add an MCP server or change always-on instructions.
AGENT_CONFIG_RE = re.compile(
    r"(?:^|/)(?:\.claude|\.agents|\.gemini(?:/config)?|\.cursor|\.codex)/"
    r"(?:settings(?:\.local)?\.json|hooks\.json|mcp\.json|config\.toml|hooks/.+|rules/.+|skills/[^/]+/scripts/.+)$"
    r"|(?:^|/)(?:\.claude\.json|\.mcp\.json)$"
    r"|(?:^|/)\.git/hooks/[^/]+$"
)
# A shell command that removes, replaces or disables a git hook (the pre-commit check from `install.sh --git-hook`).
GIT_HOOK_TAMPER_RE = re.compile(
    r"(?:\b(?:rm|mv|cp|ln|chmod|tee|truncate|unlink|install)\b|\bsed\s+-i|>)[^;&|\n]*\.git/hooks\b"
)
# A shell command that writes what decides the agent's permissions: `.agentic/project.json`, agent settings,
# installed hooks and rules. Reading them (`cat`, `jq`, `grep`, copying them elsewhere) does not match.
_ARG_END = r"(?=[\"'\s;&|)]|$)"
_CONFIG_PATH = (
    r"(?:[^\s\"';&|>]*/)?(?:\.agentic(?:/project\.json|/)?"
    r"|(?:\.claude|\.agents|\.gemini|\.cursor|\.codex)(?:/config)?"
    r"(?:/(?:settings(?:\.local)?\.json|hooks\.json|mcp\.json|config\.toml|(?:hooks|rules)(?:/[^\s\"';&|)]*)?)|/)?"
    r"|\.claude\.json|\.mcp\.json)" + _ARG_END
)
_BEFORE_ARG = r"[^;&|\n]*?[\s\"']"
AGENT_CONFIG_WRITE_RE = re.compile(
    r">>?\s*[\"']?(" + _CONFIG_PATH + r")"
    r"|\b(?:rm|mv|tee|truncate|unlink)\b" + _BEFORE_ARG + r"(" + _CONFIG_PATH + r")"
    r"|\b(?:sed|perl)\b[^;&|\n]*?\s-[A-Za-z]*i" + _BEFORE_ARG + r"(" + _CONFIG_PATH + r")"
    r"|\b(?:cp|install|ln|rsync)\b" + _BEFORE_ARG + r"(" + _CONFIG_PATH + r")[\"']?\s*(?=[;&|\n)]|$)"
)
PIPE_TO_SHELL_RE = re.compile(r"\b(?:curl|wget)\b[^;&\n]*\|\s*(?:sudo\s+)?(?:ba|z|da)?sh\b")
GIT_CONFIG_READ_WORDS = {"get", "list", "get-regexp", "get-all", "get-urlmatch"}
GIT_CONFIG_WRITE_FLAGS = {"--add", "--unset", "--unset-all", "--replace-all", "--edit", "-e", "--rename-section", "--remove-section"}

READ_TOOLS = ("Read", "read_file", "view_file")
WRITE_TOOLS = ("write_file", "edit_file", "Write", "Edit", "MultiEdit")
SHELL_TOOLS = ("run_command", "Bash")

# Set by main(): "claude" (hookSpecificOutput protocol) or "legacy" (Antigravity / Gemini CLI).
OUTPUT_STYLE = "legacy"


def skills_dir() -> str:
    """Where the skills sit next to this installed hook (`skills`, `.claude/skills`, `.agents/skills`, ...)."""
    path = pathlib.Path(__file__).resolve().parents[2] / "skills"
    try:
        return os.path.relpath(path)
    except ValueError:
        return str(path)


class Verdict(Exception):
    """The first check that has an answer stops the rest; main() or --check turns it into output."""

    def __init__(self, decision: str, reason: str = "") -> None:
        super().__init__(reason)
        self.decision, self.reason = decision, reason


def reply(decision: str, reason: str = "") -> None:
    """decision: allow | deny | force_ask."""
    raise Verdict(decision, reason)


def emit(decision: str, reason: str = "") -> None:
    """Hook output. Always exits 0 (JSON protocol)."""
    if OUTPUT_STYLE == "claude":
        if decision == "allow":
            sys.exit(0)  # silence = no objection; "allow" would auto-approve and skip the user's prompt
        payload = {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny" if decision == "deny" else "ask",
                "permissionDecisionReason": reason,
            }
        }
    else:
        payload = {"decision": decision}
        if reason:
            payload["reason"] = reason
    print(json.dumps(payload))
    sys.exit(0)


@functools.lru_cache(maxsize=1)
def project_root() -> pathlib.Path:
    """CLAUDE_PROJECT_DIR / GEMINI_PROJECT_DIR when set, else the nearest folder up from here that holds
    `.agentic/project.json`, stopping at the repository top (`.git`)."""
    env = os.environ.get("CLAUDE_PROJECT_DIR") or os.environ.get("GEMINI_PROJECT_DIR")
    if env:
        return pathlib.Path(env)
    here = pathlib.Path.cwd()
    for folder in (here, *here.parents):
        if (folder / PROJECT_CONFIG).is_file() or (folder / ".git").exists():
            return folder
    return here


@functools.lru_cache(maxsize=1)
def project_config() -> dict:
    root = project_root()
    try:
        data = json.loads((pathlib.Path(root) / PROJECT_CONFIG).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def project_secret_patterns() -> tuple[str, ...]:
    patterns = project_config().get("secret_paths")
    if not isinstance(patterns, list):
        return ()
    return tuple(p.strip().lower() for p in patterns if isinstance(p, str) and p.strip())


def domain_rule_violation(norm_path: str, new_text: str) -> tuple[str, str] | None:
    """(forbidden module, folder) when new text imports something a `domain_rules` entry bans for that folder.

    An entry is {"path": "src/domain/", "forbid_imports": ["express", "org.springframework"]}. A name matches as a
    whole module or as a prefix before `.` or `/`: `express` does not match `express-validator`.
    """
    rules = project_config().get("domain_rules")
    if not isinstance(rules, list):
        return None
    import_lines = [line for line in new_text.splitlines() if IMPORT_LINE_RE.search(line)]
    for rule in rules:
        if not isinstance(rule, dict) or not isinstance(rule.get("path"), str) or not rule["path"].strip("/"):
            continue
        folder = "/" + rule["path"].strip("/") + "/"
        if folder not in "/" + norm_path:
            continue
        for name in rule.get("forbid_imports") or []:
            if not isinstance(name, str) or not name.strip():
                continue
            pattern = re.compile(r"(?<![\w.@/-])" + re.escape(name.strip().rstrip(".")) + r"(?![\w-])")
            if any(pattern.search(line) for line in import_lines):
                return name.strip(), rule["path"]
    return None


def matches_project_secret(norm_path: str, base: str) -> bool:
    """`dir/` entries match that folder anywhere in the path; other entries are globs on the file name."""
    wrapped = "/" + norm_path.strip("/") + "/"
    for pattern in project_secret_patterns():
        if pattern.endswith("/"):
            if "/" + pattern.strip("/") + "/" in wrapped:
                return True
        elif fnmatch.fnmatchcase(base, pattern):
            return True
    return False


def is_sensitive_path(path: str) -> bool:
    norm = path.replace("\\", "/").lower()
    base = pathlib.PurePosixPath(norm).name
    if not base:
        return False
    if base.endswith(ENV_TEMPLATE_SUFFIXES):
        return False
    if base.endswith(".pub"):  # id_rsa.pub: a public key, not a copy of the private one
        return matches_project_secret(norm, base)
    if base in SENSITIVE_NAMES or base.endswith(SENSITIVE_SUFFIXES) or ENV_FILE_RE.match(base):
        return True
    # Copies kept next to the original: `local.properties.txt`, `google-services.json.bak`.
    if any(base.startswith(name + ".") for name in SENSITIVE_NAMES):
        return True
    return matches_project_secret(norm, base)


def command_mentions_sensitive_file(cmd: str) -> str | None:
    try:
        tokens = shlex.split(cmd, posix=True)
    except ValueError:
        tokens = cmd.split()
    for tok in tokens:
        for part in re.split(r"[=:;|&<>()`]", tok):
            if part and is_sensitive_path(part):
                return part
    return None


def shell_segments(cmd: str) -> list[list[str]]:
    """Splits a command line into simple commands, keeping quoted strings as single tokens."""
    lex = shlex.shlex(cmd, posix=True, punctuation_chars=SHELL_OPERATORS)
    lex.whitespace = " \t\r"
    lex.whitespace_split = True
    lex.commenters = ""  # a comment would otherwise swallow the newline and glue the next command onto it
    segments: list[list[str]] = [[]]
    for tok in lex:
        if tok and all(ch in SHELL_OPERATORS for ch in tok):
            segments.append([])
        else:
            segments[-1].append(tok)
    return [s for s in segments if s]


def all_segments(cmd: str, depth: int = 0):
    """Every simple command, including those nested in `sh -c "..."` and `$(...)` strings."""
    for seg in shell_segments(cmd):
        yield seg
        runs_shell = any(os.path.basename(t) in SHELL_NAMES for t in seg)
        for tok in seg:
            if depth < 3 and " " in tok and (runs_shell or "$(" in tok or "`" in tok):
                yield from all_segments(tok, depth + 1)


def runs_raw_codegraph(cmd: str) -> bool:
    try:
        segments = list(all_segments(cmd))
    except ValueError:
        segments = [cmd.split()]
    for seg in segments:
        words = [t for t in seg if not ASSIGNMENT_RE.match(t)]
        while words and (os.path.basename(words[0]) in COMMAND_WRAPPERS or words[0].isdigit()):
            words = words[1:]
        if not words:
            continue
        if os.path.basename(words[0]) == "codegraph" or (words[0].endswith("node") and any("colbymchenry/codegraph" in t for t in words)):
            return True
        # package runners: `npx @colbymchenry/codegraph@x`, `pnpm dlx ...`
        if os.path.basename(words[0]) in PACKAGE_RUNNERS and ({"npx", "bunx"} & {words[0]} or "dlx" in words or "exec" in words):
            if any(CODEGRAPH_SPEC_RE.match(t) for t in words[1:]):
                return True
    return False


def segment_git_calls(seg: list[str]):
    """Yields (options before the subcommand, subcommand, args) for every git invocation in one simple command."""
    for i, tok in enumerate(seg):
        if os.path.basename(tok) != "git":
            continue
        j = i + 1
        while j < len(seg) and seg[j].startswith("-"):
            j += 2 if seg[j] in GIT_VALUE_OPTS else 1
        if j < len(seg):
            yield seg[i + 1 : j], seg[j], seg[j + 1 :]


def git_calls(cmd: str):
    """Yields (subcommand, args) for every git invocation."""
    for seg in all_segments(cmd):
        for _, sub, rest in segment_git_calls(seg):
            yield sub, rest


def coarse_git_calls(cmd: str):
    """For a command shlex cannot parse (an apostrophe in a heredoc): the words of each line before its first quote."""
    for line in re.split(r"[;&|\n]", cmd):
        yield from segment_git_calls(re.split(r"[\"'`$]", line, maxsplit=1)[0].split())


def option_names(args: list[str], value_flags: str = "", long_value_flags=frozenset()) -> set[str]:
    """Options before `--`: long names without `=value`, short ones letter by letter (`-am` gives `-a`, `-m`).
    A letter in `value_flags` takes the rest of its word, or the next word, as its value."""
    found: set[str] = set()
    skip = False
    for arg in args:
        if skip:
            skip = False
        elif arg == "--":
            break
        elif arg.startswith("--"):
            found.add(arg.split("=", 1)[0])
            skip = arg in long_value_flags
        elif arg.startswith("-"):
            for pos, letter in enumerate(arg[1:], start=2):
                found.add("-" + letter)
                if letter in value_flags:
                    skip = pos == len(arg)
                    break
                if letter in "Su":  # -S<keyid>, -u<mode>: the value, when there is one, is attached
                    break
    return found


def attribution_line(text: str, loose: bool = False) -> str:
    """The first line of `text` that is AI attribution, or ''. `loose` is for raw shell text: quotes around the
    line are ignored and an AI trailer counts wherever it sits on the line."""
    for line in text.splitlines():
        probe = line.strip(" \t\r\"')" if loose else None)
        if probe and any(p.fullmatch(probe) for p in (AI_TRAILER_RE, AI_GENERATED_RE, AI_SESSION_LINK_RE)):
            return probe
        if loose and (found := AI_TRAILER_ANYWHERE_RE.search(line)):
            return found.group(0)
    return ""


def message_words(seg: list[str], commits: bool):
    """The words of a simple command that may hold a commit message or a pull request title/body."""
    if commits:
        for _, sub, rest in segment_git_calls(seg):
            if sub in ("commit", "commit-tree"):
                yield from rest
    for i, tok in enumerate(seg):
        noun, verbs = REQUEST_COMMANDS.get(os.path.basename(tok), ("", ()))
        rest = seg[i + 1 :]
        if noun in rest and rest[rest.index(noun) + 1 : rest.index(noun) + 2] and rest[rest.index(noun) + 1] in verbs:
            yield from rest


def check_attribution(cmd: str, commits: bool) -> None:
    """Commit messages (when the agent may commit at all) and pull/merge request text carry no AI attribution."""
    try:
        hit = ""
        for seg in all_segments(cmd):
            for word in message_words(seg, commits):
                hit = hit or attribution_line(re.sub(r"^--[\w-]+=", "", word))
    except ValueError:
        relevant = UNPARSEABLE_REQUEST_RE.search(cmd) or (commits and UNPARSEABLE_COMMIT_RE.search(cmd))
        hit = attribution_line(cmd, loose=True) if relevant else ""
    if hit:
        reply(
            "deny",
            f"[attribution-guard] The message carries AI attribution (`{hit}`). Commits and pull requests in this "
            "project name no AI tool: no `Co-Authored-By` for one, no \"Generated with\" line, no session link. "
            "Remove that line and retry.",
        )


def strip_attribution(path: str) -> int:
    """`--strip-attribution <file>` (commit-msg hook): removes AI attribution lines. Never blocks the commit."""
    try:
        with open(path, encoding="utf-8", errors="surrogateescape", newline="") as handle:
            lines = handle.read().splitlines(keepends=True)
        kept = [line for line in lines if not attribution_line(line)]
        if len(kept) == len(lines):
            return 0
        text = re.sub(r"\n{3,}", "\n\n", "".join(kept)).rstrip() + "\n"  # no gap where the lines were
        with open(path, "w", encoding="utf-8", errors="surrogateescape", newline="") as handle:
            handle.write(text)
    except OSError as exc:
        print(f"agentic-sdlc: commit message not checked for AI attribution ({exc.strerror})", file=sys.stderr)
        return 0
    removed = len(lines) - len(kept)
    print(f"agentic-sdlc: removed {removed} AI attribution line{'s' if removed != 1 else ''} from the commit message",
          file=sys.stderr)
    return 0


def agent_may_commit() -> bool:
    """`"commit_policy": "agent"` in the project config. Anything else, or no config, keeps commits with the user."""
    return project_config().get("commit_policy") == "agent"


def check_git_ownership(cmd: str) -> None:
    deny_reason = (
        "[git-ownership-guard] Only the user creates commits (blocked: `git {}`). Do not retry or work around it. "
        "Report the changed files, test results and a suggested commit message; the user runs the commit."
    )
    ask_reason = (
        "[git-ownership-guard] `git {}` rewrites history or creates a commit the agent did not write "
        "(commit_policy is `agent`: only a plain `git commit` passes). Requires explicit user confirmation."
    )
    agent = agent_may_commit()
    try:
        calls = [(opts, sub, rest) for seg in all_segments(cmd) for opts, sub, rest in segment_git_calls(seg)]
    except ValueError:  # unbalanced quotes: fall back to a coarse match rather than let it through
        if not agent:
            if UNPARSEABLE_COMMIT_RE.search(cmd):
                reply("deny", deny_reason.format("commit"))
            return
        calls = list(coarse_git_calls(cmd))  # an apostrophe in a heredoc message lands here
    if agent:
        check_agent_staging(calls)
    for _, sub, rest in calls:
        flags = {a.split("=", 1)[0] for a in rest}
        if sub not in COMMIT_CREATING or COMMIT_CREATING[sub].intersection(flags):
            continue
        if not agent:
            reply("deny", deny_reason.format(sub))
        if sub != "commit" or "--amend" in flags:
            reply("force_ask", ask_reason.format(f"{sub} --amend" if sub == "commit" else sub))
    if agent:
        check_agent_bypass(calls)
    for _, sub, rest in calls:
        if sub == "rebase" or (sub == "pull" and "--ff-only" not in rest):
            reply(
                "force_ask",
                f"[git-ownership-guard] `git {sub}` can create or rewrite commits. Requires explicit user confirmation.",
            )


def check_agent_staging(calls: list) -> None:
    """commit_policy `agent`: the agent stages the files it changed by name, never everything that happens to differ."""
    for _, sub, rest in calls:
        staged_all = ""
        if sub == "commit":
            names = option_names(rest, COMMIT_SHORT_VALUE_FLAGS, COMMIT_LONG_VALUE_FLAGS)
            staged_all = next((flag for flag in ("-a", "--all") if flag in names), "")
        elif sub == "add":
            names = option_names(rest)
            staged_all = next((flag for flag in ("-A", "--all", "-u", "--update") if flag in names), "")
            staged_all = staged_all or next((a for a in rest if a in STAGE_ALL_PATHS), "")
        if staged_all:
            reply(
                "deny",
                f"[git-ownership-guard] `git {sub} {staged_all}` stages every changed file, including ones this task "
                "did not touch (commit_policy is `agent`). Stage the files of this step by name "
                "(`git add <file> ...`), then `git commit -m ...`.",
            )


def check_agent_bypass(calls: list) -> None:
    """commit_policy `agent`: skipping the hooks, moving a branch back or deleting one needs the user's yes."""
    reason = ""
    for opts, sub, rest in calls:
        words = [a for a in rest[: rest.index("--")] if not a.startswith("-")] if "--" in rest else [
            a for a in rest if not a.startswith("-")]
        if any("core.hookspath" in opt.lower() for opt in opts):
            reason = "`git -c core.hooksPath=...` runs the command without this repository's git hooks"
        elif sub == "commit" and {"-n", "--no-verify"} & option_names(rest, COMMIT_SHORT_VALUE_FLAGS, COMMIT_LONG_VALUE_FLAGS):
            reason = "`git commit --no-verify` skips the pre-commit and commit-msg hooks"
        elif sub == "reset" and "--hard" not in rest and words and (
            ({"--soft", "--mixed"} & set(rest) and words[0] != "HEAD") or REV_EXPRESSION_RE.search(words[0])
        ):
            reason = f"`git reset {words[0]}` moves the branch back and drops commits from it"
        elif sub == "branch":
            names = option_names(rest)
            if "-D" in names or ({"-d", "--delete"} & names and {"-f", "--force"} & names):
                reason = "`git branch -D` deletes a branch even when its commits are not merged"
        if reason:
            reply("force_ask", f"[git-ownership-guard] {reason} (commit_policy is `agent`: only a plain "
                               "`git commit` passes). Requires explicit user confirmation.")


def destructive_command(cmd: str) -> str:
    """The destructive or outward command in `cmd` (`git push`, `git reset --hard`, `git clean -f`, `adb uninstall`)."""
    try:
        calls = list(git_calls(cmd))
    except ValueError:
        match = DESTRUCTIVE_CMD_RE.search(cmd)
        return match.group(1) if match else ""
    for sub, rest in calls:
        if sub == "push":
            return "git push --force" if {"-f", "--force", "--force-with-lease"} & set(rest) else "git push"
        if sub == "reset" and "--hard" in rest:
            return "git reset --hard"
        if sub == "clean" and any(a == "--force" or (re.match(r"^-[a-z]*f", a) is not None) for a in rest):
            return "git clean -f"
    match = ADB_UNINSTALL_RE.search(cmd)
    return match.group(0) if match else ""


def changes_hooks_path(cmd: str) -> bool:
    """`git config [--local|--global] core.hooksPath <dir>` (or --unset): it would switch the pre-commit check off."""
    try:
        calls = list(git_calls(cmd))
    except ValueError:
        return "hookspath" in cmd.lower()
    for sub, rest in calls:
        if sub != "config" or not any(a.lower() == "core.hookspath" for a in rest):
            continue
        words = [a for a in rest if not a.startswith("-")]
        if words and words[0] in GIT_CONFIG_READ_WORDS:
            continue
        if len(words) >= 2 or GIT_CONFIG_WRITE_FLAGS & set(rest):
            return True
    return False


def writes_global_git_config(cmd: str) -> bool:
    try:
        calls = list(git_calls(cmd))
    except ValueError:
        return False
    for sub, rest in calls:
        if sub != "config" or not {"--global", "--system"} & set(rest):
            continue
        words = [a for a in rest if not a.startswith("-")]
        if words and words[0] in GIT_CONFIG_READ_WORDS:
            continue
        if len(words) >= 2 or GIT_CONFIG_WRITE_FLAGS & set(rest):
            return True
    return False


def collect_new_text(args: dict) -> str:
    parts = [
        args.get("Content"),
        args.get("Replacement"),
        args.get("content"),
        args.get("new_string"),
    ]
    # MultiEdit carries its payload in `edits[].new_string`
    edits = args.get("edits")
    for edit in edits if isinstance(edits, list) else []:
        if isinstance(edit, dict):
            parts.append(edit.get("new_string"))
    return "\n".join(p for p in parts if isinstance(p, str))


def tool_path(args: dict) -> str:
    for key in ("Path", "TargetFile", "AbsolutePath", "file_path", "path"):
        value = args.get(key)
        if isinstance(value, str) and value:
            return value
    return ""


def check_file_access(tool_name: str, args: dict) -> None:
    raw_path = tool_path(args)
    if not raw_path:
        reply("allow")

    # 0. Secrets guard (read or write)
    if is_sensitive_path(raw_path):
        verb = "read" if tool_name in READ_TOOLS else "modify"
        reply(
            "deny",
            f"[secrets-guard] Refusing to {verb} '{raw_path}': signing/credential files must not enter the agent "
            "context or be edited by it. Ask the user to run the step themselves or to share a redacted copy.",
        )

    if tool_name in READ_TOOLS:
        reply("allow")

    norm_path = raw_path.replace("\\", "/")
    if norm_path.endswith(PROJECT_CONFIG):
        reply(
            "force_ask",
            f"[project-config-guard] '{PROJECT_CONFIG}' decides which app is reset/installed and which extra files "
            "count as secrets. Confirm the change.",
        )
    if AGENT_CONFIG_RE.search(norm_path):
        reply(
            "force_ask",
            f"[agent-config-guard] '{raw_path}' controls the agent itself (permissions, hooks, MCP servers, always-on "
            "rules or guard scripts). Confirm only if you asked for this change.",
        )
    new_text = collect_new_text(args)

    # 1. Domain Purity Guard (for `code-domain` skill)
    if norm_path.endswith(".kt") and "/domain/" in "/" + norm_path:
        if ANDROID_IMPORT_RE.search(new_text):
            reply(
                "deny",
                "[domain-purity-guard] Prohibited `import android.*` or `import androidx.*` detected in "
                f"'{raw_path}'. Files inside `/domain/` must remain 100% pure Kotlin.",
            )

    violation = domain_rule_violation(norm_path, new_text)
    if violation:
        reply(
            "deny",
            f"[domain-purity-guard] '{raw_path}' imports `{violation[0]}`, which `domain_rules` in {PROJECT_CONFIG} "
            f"forbids under `{violation[1]}`. Keep this layer free of framework code.",
        )

    # 2. Maestro Static Gate (for `test-author` skill)
    if "/.maestro/" in norm_path or norm_path.startswith(".maestro/"):
        if norm_path.endswith((".yaml", ".yml")):
            filename = pathlib.PurePosixPath(norm_path).name
            is_helper = filename.startswith("_")
            if pathlib.PurePosixPath(norm_path).parent.name == ".maestro" and filename in ("config.yaml", "config.yml"):
                reply("allow")  # Maestro's own workspace config, not a flow

            # 2a. Enforce naming convention on creation/edit
            if not MAESTRO_FILE_RE.match(filename):
                reply(
                    "deny",
                    f"[maestro-static-gate] Invalid Maestro filename '{filename}'. "
                    "Test flows must match 'ac-NN-<slug>.yaml' (e.g. 'ac-01-apply-discount.yaml') "
                    "and reusable helpers must start with '_' (e.g. '_login.yaml').",
                )

            # 2b. Prohibit hardcoded coordinate taps (`point: x, y`)
            if COORD_TAP_RE.search(new_text):
                reply(
                    "deny",
                    f"[maestro-static-gate] Hardcoded coordinate tap (`point:`) detected in '{filename}'. "
                    "Use semantic selectors (`id:` or `text:`) instead.",
                )

            # 2c. On full file write (`write_file` / `Write`), require at least 1 assertion in non-helper flows
            if tool_name in ("write_file", "Write") and not is_helper and new_text.strip():
                if not ASSERTION_RE.search(new_text):
                    reply(
                        "deny",
                        f"[maestro-static-gate] Missing assertion in '{filename}'. "
                        "Every non-helper Maestro flow must include at least one "
                        "`assertVisible`, `assertTrue`, or `assertNotVisible`.",
                    )

    reply("allow")


def _detect_transcript_path(hook_data: dict) -> tuple[str | None, str]:
    """Locates the active session transcript for Claude Code or Antigravity."""
    import datetime as dt
    import glob

    t_path = hook_data.get("transcript_path") or os.environ.get("CLAUDE_TRANSCRIPT_PATH")
    if t_path and os.path.isfile(t_path):
        return t_path, "claude"

    if os.environ.get("CLAUDECODE") == "1":
        proj = os.path.expanduser("~/.claude/projects/" + re.sub(r"[^A-Za-z0-9]", "-", os.getcwd()))
        for env_key in ("CLAUDE_SESSION_ID", "CLAUDE_CODE_SESSION_ID"):
            sid = os.environ.get(env_key)
            if sid:
                cand = os.path.join(proj, f"{sid}.jsonl")
                if os.path.isfile(cand):
                    return cand, "claude"
        files = glob.glob(proj + "/*.jsonl")
        if files:
            return max(files, key=os.path.getmtime), "claude"

    conv_id = os.environ.get("ANTIGRAVITY_CONVERSATION_ID")
    app_dir = os.environ.get("ANTIGRAVITY_APP_DATA_DIR", os.path.expanduser("~/.gemini/antigravity"))
    if conv_id and app_dir:
        cand = os.path.join(app_dir, "brain", conv_id, ".system_generated", "logs", "transcript.jsonl")
        if os.path.isfile(cand):
            return cand, "antigravity"

    brain_glob = glob.glob(os.path.expanduser("~/.gemini/antigravity/brain/*/.system_generated/logs/transcript.jsonl"))
    if brain_glob:
        newest = max(brain_glob, key=os.path.getmtime)
        if (dt.datetime.now().timestamp() - os.path.getmtime(newest)) / 60.0 < 30:
            return newest, "antigravity"

    proj = os.path.expanduser("~/.claude/projects/" + re.sub(r"[^A-Za-z0-9]", "-", os.getcwd()))
    files = glob.glob(proj + "/*.jsonl")
    if files:
        return max(files, key=os.path.getmtime), "claude"

    return None, "unknown"


def _user_requested_headless(hook_data: dict) -> bool | None:
    """Returns True if the user's latest prompt explicitly requested --headless / --no-terminal,
    False if the user prompt did not request it, or None if transcript could not be read."""
    if os.environ.get("SUITE_RUNNER_ALLOW_HEADLESS") == "1":
        return True

    path, fmt = _detect_transcript_path(hook_data)
    if not path or not os.path.isfile(path):
        return None

    latest_user_text = ""
    try:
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
                        c
                        if isinstance(c, str)
                        else " ".join(
                            b.get("text", "") for b in (c or []) if isinstance(b, dict) and b.get("type") == "text"
                        )
                    ).strip()
                    if not text:
                        continue
                    if text.startswith("Base directory for this skill"):
                        m_arg = re.search(r"^ARGUMENTS:\s*(.+)$", text, re.MULTILINE)
                        if m_arg:
                            latest_user_text = f"{latest_user_text} {m_arg.group(1)}".strip()
                        continue
                    if not o.get("isMeta") and (
                        "<command-name>" in text or "<command-message>" in text or not text.startswith("<")
                    ):
                        latest_user_text = text
    except Exception:
        return None

    if not latest_user_text:
        return None
    return bool(USER_HEADLESS_INTENT_RE.search(latest_user_text))


def _count_active_devices() -> int:
    """Returns number of online Android devices/emulators via adb devices. Fast (<15ms)."""
    import shutil
    import subprocess

    adb_bin = shutil.which("adb")
    if not adb_bin:
        sdk_root = (
            os.environ.get("ANDROID_HOME")
            or os.environ.get("ANDROID_SDK_ROOT")
            or os.path.expanduser("~/Library/Android/sdk" if sys.platform == "darwin" else "~/Android/Sdk")
        )
        cand = os.path.join(sdk_root, "platform-tools", "adb")
        if os.path.isfile(cand):
            adb_bin = cand
    if not adb_bin:
        return 0

    try:
        res = subprocess.run([adb_bin, "devices"], capture_output=True, text=True, timeout=0.15)
        if res.returncode != 0:
            return 0
        lines = [line.strip() for line in res.stdout.splitlines() if line.strip() and not line.startswith("List of devices")]
        devices = [line.split()[0] for line in lines if "\tdevice" in line]
        return len(devices)
    except Exception:
        return 0


def check_run_command(args: dict, hook_data: dict) -> None:
    cmd = args.get("CommandLine") or args.get("command") or ""
    if isinstance(cmd, list):  # an argv list is still a command
        cmd = " ".join(shlex.quote(str(part)) for part in cmd)
    if not isinstance(cmd, str) or not cmd:
        reply("allow")

    # 10. No AI attribution in a commit message or a pull request. Under the default policy a commit is refused
    # below with its own reason, so only pull requests are read here.
    check_attribution(cmd, commits=agent_may_commit())

    # 6. Commits belong to the user (checked first: a deny must win over any later "ask")
    check_git_ownership(cmd)

    # 7. CodeGraph only through the pinned wrapper
    if runs_raw_codegraph(cmd):
        reply(
            "deny",
            "[codegraph-guard] Do not run `codegraph` directly: it can print file contents, edit agent configs and "
            f"send telemetry. Use `python3 {skills_dir()}/guard-blast/scripts/cg.py index|impact|callers|affected`.",
        )

    # 3a. Block raw `maestro test` to prevent context/token bleed (enforce `test-runner`)
    if RAW_MAESTRO_TEST_RE.search(cmd) and "suite-runner.py" not in cmd:
        reply(
            "deny",
            "[command-safety-guard] Do not run raw `maestro test` directly in the shell — it floods "
            "the context window with verbose logs. Use `suite-runner.py` from `test-runner` instead "
            f"(e.g., `python3 {skills_dir()}/test-runner/scripts/suite-runner.py <target> -m step`).",
        )

    # 3b. Block unrequested `--headless` / `--no-terminal` on `suite-runner.py` (allow when user requested it)
    if HEADLESS_RUNNER_RE.search(cmd) and not DRY_RUN_RE.search(cmd) and "--_terminal-child" not in cmd:
        user_asked = _user_requested_headless(hook_data)
        if user_asked is False:
            reply(
                "deny",
                "[command-safety-guard] Do not pass `--headless` or `--no-terminal` to `suite-runner.py` "
                "unless the user explicitly requested headless execution in their prompt. "
                "Re-run `suite-runner.py` without `--headless` so the live monitoring Terminal window opens.",
            )
        elif user_asked is None:
            reply(
                "force_ask",
                "[command-safety-guard] `--headless` / `--no-terminal` suppresses the live monitoring Terminal window. "
                "Requires explicit user confirmation unless requested in prompt.",
            )

    # 3c. Force user confirmation on destructive / outward git & adb commands
    destructive = destructive_command(cmd)
    if destructive:
        reply(
            "force_ask",
            f"[command-safety-guard] Destructive or outward command detected (`{destructive}`). "
            "Requires explicit user confirmation before executing.",
        )

    # 8. The pre-commit check is part of the guard: removing it or redirecting core.hooksPath needs a human yes
    if GIT_HOOK_TAMPER_RE.search(cmd) or changes_hooks_path(cmd):
        reply(
            "force_ask",
            "[agent-config-guard] This changes or disables a git hook (the pre-commit check runs the guard's file "
            "rules). Confirm only if you asked for this change.",
        )

    config_write = AGENT_CONFIG_WRITE_RE.search(cmd)
    if config_write:
        reply(
            "force_ask",
            f"[agent-config-guard] This command writes to `{next(g for g in config_write.groups() if g)}`, which "
            "controls the agent itself (commit policy, permissions, hooks, always-on rules). Confirm only if you "
            "asked for this change.",
        )

    # 9. Changes that reach beyond this project
    if PIPE_TO_SHELL_RE.search(cmd):
        reply(
            "force_ask",
            "[global-change-guard] This pipes a download straight into a shell, so unreviewed code runs with your "
            "rights. Prefer a pinned package or download, read, then run. Confirm only if intended.",
        )
    if writes_global_git_config(cmd):
        reply(
            "force_ask",
            "[global-change-guard] This changes git configuration for every repository on the machine. "
            "Use a per-project setting (`.git/info/exclude`, `git config --local`) or confirm.",
        )

    # 3d. Block un-isolated `./gradlew ... install...` when 2+ emulators/devices are active without ANDROID_SERIAL
    if GRADLE_INSTALL_RE.search(cmd):
        has_serial = bool(ANDROID_SERIAL_IN_CMD_RE.search(cmd)) or bool(os.environ.get("ANDROID_SERIAL", "").strip())
        if not has_serial:
            active_devices = _count_active_devices()
            if active_devices >= 2:
                reply(
                    "deny",
                    f"[multi-device-guard] Blocked: Detected {active_devices} active emulators/devices without ANDROID_SERIAL.\n"
                    "Running './gradlew ... install...' without device binding deploys simultaneously to ALL emulators, "
                    "corrupting parallel agent sessions.\n"
                    "Resolution:\n"
                    "1. (Recommended) Decouple Build & Install: Build with './gradlew assembleDebug', then pass '--install' to suite-runner.py "
                    "(which locks an idle emulator and installs safely via mutex lock).\n"
                    "2. Or specify target device explicitly: 'ANDROID_SERIAL=<device_id> ./gradlew ...'",
                )

    # 5. Secrets guard for shell: any mention of a credential file needs an explicit human yes
    hit = command_mentions_sensitive_file(cmd)
    if hit:
        reply(
            "force_ask",
            f"[secrets-guard] The command references a signing/credential file (`{hit}`). "
            "Its contents would enter the agent context (and the LLM provider). Confirm only if intended.",
        )

    reply("allow")


def git_out(*args: str):
    import subprocess

    return subprocess.run(["git", *args], capture_output=True)


def git_top() -> pathlib.Path | None:
    top = git_out("rev-parse", "--show-toplevel")
    return pathlib.Path(top.stdout.decode().strip()) if top.returncode == 0 else None


def content_matters(path: str) -> bool:
    """Whether any file rule reads this file's text; the rest are judged by their path alone."""
    wrapped = "/" + path.replace("\\", "/")
    if "/.maestro/" in wrapped and wrapped.endswith((".yaml", ".yml")):
        return True
    if wrapped.endswith(".kt") and "/domain/" in wrapped:
        return True
    rules = project_config().get("domain_rules")
    return isinstance(rules, list) and any(
        isinstance(r, dict) and isinstance(r.get("path"), str) and r["path"].strip("/")
        and "/" + r["path"].strip("/") + "/" in wrapped
        for r in rules
    )


def staged_files() -> list[tuple[str, str]] | None:
    """(path, staged text) for every added, copied, modified, renamed or type-changed file; None outside git."""
    top = git_top()
    if top is None:
        return None
    os.chdir(top)  # index paths and .agentic/project.json are relative to the top
    names = git_out("diff", "--cached", "--name-only", "-z", "--diff-filter=ACMRT").stdout.decode("utf-8", "replace")
    files = []
    for name in filter(None, names.split("\0")):
        if not content_matters(name):
            files.append((name, ""))
            continue
        blob = git_out("show", f":{name}")
        files.append((name, blob.stdout.decode("utf-8", "replace") if blob.returncode == 0 else ""))
    return files


def disk_files(paths: list[str]) -> list[tuple[str, str]]:
    """Named files, reported relative to the repository top when they are inside it (so config and rules apply)."""
    absolute = [pathlib.Path(name).resolve() for name in paths]
    top = git_top()
    if top is not None:
        top = top.resolve()
        os.chdir(top)
    files = []
    for name, path in zip(paths, absolute):
        shown = name
        if top is not None:
            try:
                shown = path.relative_to(top).as_posix()
            except ValueError:
                pass
        try:
            files.append((shown, path.read_text(encoding="utf-8", errors="replace")))
        except OSError as exc:
            files.append((shown, f"\0unreadable: {exc.strerror}"))
    return files


def file_problem(path: str, text: str) -> str:
    """The reason a person should not commit this file as it is, or ''. Agent-only questions ("ask") are skipped."""
    if text.startswith("\0unreadable: "):
        return text[1:]
    if is_sensitive_path(path):
        return (f"[secrets-guard] '{path}' is a signing/credential file. Keep it out of git: add it to .gitignore "
                "and run `git rm --cached` on it.")
    try:
        check_file_access("Write", {"file_path": path, "content": text})
    except Verdict as verdict:
        return verdict.reason if verdict.decision == "deny" else ""
    return ""


def check_files(paths: list[str]) -> int:
    """`--check [FILE ...]`: the file rules without any agent. No files = the staged files (pre-commit hook)."""
    files = disk_files(paths) if paths else staged_files()
    if files is None:
        print("pre-tool-guard --check: not inside a git work tree; name the files to check.", file=sys.stderr)
        return 2
    problems = [(path, reason) for path, text in files if (reason := file_problem(path, text))]
    for path, reason in problems:
        print(f"{path}: {reason}")
    if problems:
        where = "the given files" if paths else "the staged files"
        print(f"pre-tool-guard: {len(problems)} problem(s) in {where}. Fix them; `git commit --no-verify` skips this once.")
        return 1
    return 0


def main() -> None:
    if sys.argv[1:2] == ["--check"]:
        sys.exit(check_files(sys.argv[2:]))
    if sys.argv[1:2] == ["--strip-attribution"]:
        sys.exit(strip_attribution(sys.argv[2]) if len(sys.argv) == 3 else 2)
    try:
        hook()
    except Verdict as verdict:
        emit(verdict.decision, verdict.reason)


def hook() -> None:
    global OUTPUT_STYLE
    try:
        data = json.load(sys.stdin)
        if not isinstance(data, dict):
            raise ValueError("payload is not an object")
    except Exception as exc:
        # Fail-open so a malformed payload never deadlocks the agent loop — but say so, never silently.
        print(f"pre-tool-guard: unreadable hook payload ({exc}); guard skipped", file=sys.stderr)
        sys.exit(0)

    # Support both Antigravity/Gemini (`toolCall`) and Claude Code (`tool_name` / `tool_input`) payloads
    tool_call = data.get("toolCall")
    OUTPUT_STYLE = "legacy" if tool_call else ("claude" if "tool_name" in data else "legacy")
    if not isinstance(tool_call, dict):
        tool_call = {}
    tool_name = tool_call.get("name") or data.get("tool_name") or ""
    args = tool_call.get("args") or data.get("tool_input") or {}
    if not isinstance(tool_name, str) or not isinstance(args, dict):
        reply("allow")

    if tool_name in WRITE_TOOLS or tool_name in READ_TOOLS:
        check_file_access(tool_name, args)
    elif tool_name in SHELL_TOOLS:
        check_run_command(args, data)
    else:
        reply("allow")


if __name__ == "__main__":
    main()
