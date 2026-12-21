#!/usr/bin/env python3
"""scripts/register-claude-hooks.py — Register the PreToolUse guard, deny-list and no-attribution setting in settings.json.

Claude Code only loads hooks from `settings.json` (key "hooks"); it does NOT read `.claude/hooks.json`.
This merges `hooks/claude-settings.snippet.json` into the target file:

  - idempotent: a previous guard hook (command containing `pre-tool-guard.py`) is replaced, never duplicated
  - non-destructive: every other key/hook/permission already in the file is kept, including other hooks that
    share a group with an old guard entry (except `attribution`, set to empty so commits/PRs carry no AI signature)
  - safe: the original is copied to `<file>.bak-<timestamp>` first; invalid JSON aborts with no change; the file
    keeps its permissions, and a symlinked settings file is updated through the link

Usage:
  register-claude-hooks.py <settings.json> [--global] [--dry-run]
    --global   guard path points at $HOME/.claude/... instead of $CLAUDE_PROJECT_DIR/.claude/...
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import pathlib
import shutil
import sys

MARKER = "pre-tool-guard.py"
SNIPPET = pathlib.Path(__file__).resolve().parent.parent / "hooks" / "claude-settings.snippet.json"


def load_json(path: pathlib.Path) -> dict:
    if not path.exists() or not path.read_text(encoding="utf-8").strip():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        sys.exit(f"❌ {path} is not valid JSON ({exc}). Nothing was changed; fix or move the file first.")
    if not isinstance(data, dict):
        sys.exit(f"❌ {path} must contain a JSON object. Nothing was changed.")
    return data


def is_guard_hook(hook: object) -> bool:
    return isinstance(hook, dict) and MARKER in str(hook.get("command", ""))


def without_guard(groups: list) -> list:
    """Drops old guard hooks; a group keeps its other hooks and goes only when nothing else is left in it."""
    kept = []
    for group in groups:
        hooks = group.get("hooks") if isinstance(group, dict) else None
        if not isinstance(hooks, list) or not any(is_guard_hook(h) for h in hooks):
            kept.append(group)
            continue
        rest = [h for h in hooks if not is_guard_hook(h)]
        if rest:
            kept.append({**group, "hooks": rest})
    return kept


def merge(settings: dict, snippet: dict, global_scope: bool) -> dict:
    hooks = settings.setdefault("hooks", {})
    if not isinstance(hooks, dict):
        sys.exit("❌ settings.json has a non-object \"hooks\" value. Nothing was changed.")
    pre = hooks.setdefault("PreToolUse", [])
    if not isinstance(pre, list):
        sys.exit("❌ settings.json \"hooks.PreToolUse\" is not a list. Nothing was changed.")
    pre[:] = without_guard(pre)

    for group in snippet["hooks"]["PreToolUse"]:
        group = json.loads(json.dumps(group))
        if global_scope:
            for h in group["hooks"]:
                h["command"] = h["command"].replace("$CLAUDE_PROJECT_DIR/.claude", "$HOME/.claude")
        pre.append(group)

    perms = settings.setdefault("permissions", {})
    if not isinstance(perms, dict):
        sys.exit("❌ settings.json has a non-object \"permissions\" value. Nothing was changed.")
    deny = perms.setdefault("deny", [])
    if not isinstance(deny, list):
        sys.exit("❌ settings.json \"permissions.deny\" is not a list. Nothing was changed.")
    for rule in snippet["permissions"]["deny"]:
        if rule not in deny:
            deny.append(rule)
    settings["attribution"] = dict(snippet["attribution"])
    return settings


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("settings", help="path to .claude/settings.json (project) or ~/.claude/settings.json (global)")
    ap.add_argument("--global", dest="global_scope", action="store_true")
    ap.add_argument("--dry-run", action="store_true", help="print the merged result, write nothing")
    args = ap.parse_args()

    target = pathlib.Path(args.settings).expanduser().resolve()  # through a symlink to the real file
    snippet = json.loads(SNIPPET.read_text(encoding="utf-8"))
    merged = merge(load_json(target), snippet, args.global_scope)
    text = json.dumps(merged, indent=2, ensure_ascii=False) + "\n"

    if args.dry_run:
        print(text, end="")
        return

    target.parent.mkdir(parents=True, exist_ok=True)
    mode = None
    if target.exists():
        mode = target.stat().st_mode & 0o777
        stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
        backup = target.with_name(f"{target.name}.bak-{stamp}")
        n = 1
        while backup.exists():  # two runs in the same second must not overwrite the first backup
            backup = target.with_name(f"{target.name}.bak-{stamp}-{n}")
            n += 1
        shutil.copy2(target, backup)
        print(f"   💾 Backup: {backup}")
    tmp = target.with_name(target.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    if mode is not None:
        os.chmod(tmp, mode)  # settings can hold API keys in `env`: never widen a 600 file
    os.replace(tmp, target)
    print(f"   🛡️  Guard hook + deny-list registered, commit/PR attribution disabled, in {target}")
    print("      Verify inside Claude Code with `/hooks` and `/permissions`.")


if __name__ == "__main__":
    main()
