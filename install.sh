#!/usr/bin/env bash
# install.sh — installer for agentic-sdlc (Antigravity, Claude Code, Cursor, Codex)
#
# Usage:
#   ./install.sh --project /path/to/repo [--stack android|ios|backend|web|other] [--commit-policy user|agent] [--target <list>] [--symlink] [--register-hooks] [--git-hook] [--no-gitignore]
#   ./install.sh --global [--target <list>] [--symlink] [--register-hooks]
#   <list>: agy, claude, cursor, codex or all, comma-separated (e.g. cursor,codex)
#
# Defaults are conservative:
#   * COPY mode (reviewed, pinned files). `--symlink` makes `git pull` of this repo change agent behaviour
#     in every installed project immediately — only use it for a repo you fully trust.
#   * Anything already at a destination whose content differs is moved to a backup folder, never deleted.

set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TARGET="all"
MODE="copy"
SCOPE=""
PROJECT_DIR=""
REGISTER_HOOKS="false"
GIT_HOOK="false"
UPDATE_GITIGNORE="true"
STACK=""
COMMIT_POLICY=""
STAMP="$(date +%Y%m%d-%H%M%S)"
BACKUP_ROOT=""
BACKUP_BASE=""   # backups mirror each file's path relative to this (project dir or $HOME)

usage() {
  cat <<EOF
Usage:
  ./install.sh --project <path-to-repo> [--target <list>] [options]
  ./install.sh --global [--target <list>] [options]

Options:
  --project <dir>     Install into a project (.agents/, .claude/, .cursor/, AGENTS.md, by target)
  --global            Install globally (~/.gemini/config/, ~/.claude/, ~/.cursor/, ~/.agents/ + ~/.codex/AGENTS.md)
  --target <list>     Comma-separated: 'agy' (Antigravity), 'claude' (Claude Code), 'cursor' (Cursor),
                      'codex' (Codex CLI), or 'all' (default: all four)
  --copy              Copy files (default)
  --symlink           Symlink instead of copying (auto-updates on 'git pull' — trust this repo first)
  --register-hooks    Claude Code only: merge the guard hook + secret deny-list into settings.json
                      (project: <dir>/.claude/settings.json, global: ~/.claude/settings.json; backed up first).
                      Without it Claude Code does NOT run the guard — see README §4.2.
  --git-hook          --project only: add a git pre-commit hook that runs the guard's file checks
                      (secrets, domain imports, Maestro flows) on staged files, and a commit-msg hook
                      that strips AI attribution lines from the message. Needs no AI agent.
                      An existing hook of either name is left alone; the line to add is printed.
  --no-gitignore      --project only: do not append the artifact/secret ignore block to <dir>/.gitignore
  --stack <name>      --project only: android (default), ios, backend, web or other. Written to
                      .agentic/project.json when that file is created; it tells the flow skills which build and
                      test tools apply. A repository with several platforms lists them under "targets" there.
  --commit-policy <p> --project only: user (default) or agent. Written to .agentic/project.json when that file is
                      created. user: the agent never commits and reports the commands for you to run.
                      agent: the agent may run a plain 'git commit' after a gate you approved; push, amend,
                      merge, cherry-pick and revert still need your yes.
  -h, --help          Show this help message
EOF
  exit 1
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --project)
      SCOPE="project"
      PROJECT_DIR="${2:-}"
      [[ $# -ge 2 ]] || usage
      shift 2
      ;;
    --global)
      SCOPE="global"
      shift
      ;;
    --target)
      TARGET="${2:-}"
      [[ $# -ge 2 ]] || usage
      shift 2
      ;;
    --copy)
      MODE="copy"
      shift
      ;;
    --symlink)
      MODE="symlink"
      shift
      ;;
    --register-hooks)
      REGISTER_HOOKS="true"
      shift
      ;;
    --git-hook)
      GIT_HOOK="true"
      shift
      ;;
    --no-gitignore)
      UPDATE_GITIGNORE="false"
      shift
      ;;
    --stack)
      STACK="${2:-}"
      [[ $# -ge 2 ]] || usage
      shift 2
      ;;
    --commit-policy)
      COMMIT_POLICY="${2:-}"
      [[ $# -ge 2 ]] || usage
      shift 2
      ;;
    -h|--help)
      usage
      ;;
    *)
      echo "Unknown option: $1"
      usage
      ;;
  esac
done

if [[ -z "$SCOPE" ]]; then
  usage
fi

WANT_AGY="false"; WANT_CLAUDE="false"; WANT_CURSOR="false"; WANT_CODEX="false"
[[ -n "$TARGET" ]] || { echo "Error: --target needs a value (agy, claude, cursor, codex or all)."; exit 1; }
IFS=',' read -r -a TARGET_LIST <<< "$TARGET"
for t in "${TARGET_LIST[@]}"; do
  case "$t" in
    agy) WANT_AGY="true" ;;
    claude) WANT_CLAUDE="true" ;;
    cursor) WANT_CURSOR="true" ;;
    codex) WANT_CODEX="true" ;;
    all) WANT_AGY="true"; WANT_CLAUDE="true"; WANT_CURSOR="true"; WANT_CODEX="true" ;;
    *) echo "Error: --target takes agy, claude, cursor, codex or all, comma-separated (got '$t')."; exit 1 ;;
  esac
done

if [[ "$GIT_HOOK" == "true" && "$SCOPE" != "project" ]]; then
  echo "Error: --git-hook works with --project only (a pre-commit hook belongs to one repository)."
  exit 1
fi

case "$STACK" in
  ""|android|ios|backend|web|other) ;;
  *) echo "Error: --stack must be android, ios, backend, web or other (got '$STACK')."; exit 1 ;;
esac

case "$COMMIT_POLICY" in
  ""|user|agent) ;;
  *) echo "Error: --commit-policy must be user or agent (got '$COMMIT_POLICY')."; exit 1 ;;
esac

# Replace $dst with a copy/symlink of $src. A differing existing file/dir is backed up, never deleted.
link_or_copy() {
  local src="$1"
  local dst="$2"

  if [[ -L "$dst" ]]; then
    rm -f "$dst"
  elif [[ -e "$dst" ]]; then
    if diff -rq "$src" "$dst" >/dev/null 2>&1; then
      rm -rf "$dst"
    else
      local rel="${dst#"$BACKUP_BASE"/}"
      mkdir -p "$(dirname "$BACKUP_ROOT/$rel")"
      mv "$dst" "$BACKUP_ROOT/$rel"
      echo "   💾 Existing '$dst' differed -> backed up to $BACKUP_ROOT/$rel"
    fi
  fi

  if [[ "$MODE" == "copy" ]]; then
    cp -R "$src" "$dst"
  else
    ln -s "$src" "$dst"
  fi
}

# Skill docs name their scripts as `skills/<name>/scripts/...`, which only exists in this repo.
# Point a copied skill at where it was installed (a symlinked skill cannot be rewritten).
rewrite_script_paths() {
  python3 - "$1" "$2" <<'PY'
import pathlib, re, sys
root, prefix = pathlib.Path(sys.argv[1]), sys.argv[2]
for md in root.rglob("*.md"):
    text = md.read_text(encoding="utf-8")
    new = re.sub(r"(?<![\w./-])skills/([a-z-]+)/scripts/", lambda m: f"{prefix}/{m.group(1)}/scripts/", text)
    if new != text:
        md.write_text(new, encoding="utf-8")
PY
}

# Cursor loads always-on rules only from `.mdc` files whose frontmatter says `alwaysApply: true`.
write_cursor_rule() {
  python3 - "$1" "$2" <<'PY'
import pathlib, re, sys
src, dst = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
text = src.read_text(encoding="utf-8")
m = re.match(r"---\n(.*?)\n---\n", text, re.S)
front, body = (m.group(1), text[m.end():]) if m else ("", text)
desc = next((line for line in front.splitlines() if line.startswith("description:")), "description: Always-on rule")
dst.write_text(f"---\n{desc}\nalwaysApply: true\n---\n{body}", encoding="utf-8")
PY
}

install_into_dir() {
  local base_dir="$1"
  local include_hooks_json="$2"
  local skills_prefix="$3"   # how an agent reaches the skills from the project root
  local rule_format="${4:-md}"   # md, or mdc for Cursor

  mkdir -p "$base_dir/skills" "$base_dir/rules" "$base_dir/hooks/scripts"

  for skill_path in "$REPO_DIR"/skills/*; do
    [[ -d "$skill_path" ]] || continue
    skill_name="$(basename "$skill_path")"
    if [[ "$MODE" == "copy" ]]; then
      local stage
      stage="$(mktemp -d)"
      cp -R "$skill_path" "$stage/$skill_name"
      rewrite_script_paths "$stage/$skill_name" "$skills_prefix"
      link_or_copy "$stage/$skill_name" "$base_dir/skills/$skill_name"
      rm -rf "$stage"
    else
      link_or_copy "$skill_path" "$base_dir/skills/$skill_name"
    fi
  done

  if [[ "$rule_format" == "mdc" ]]; then
    # A converted file cannot be a symlink, so the Cursor rule is always a copy.
    local rule_stage saved_mode="$MODE"
    rule_stage="$(mktemp -d)"
    write_cursor_rule "$REPO_DIR/rules/code-hygiene.md" "$rule_stage/code-hygiene.mdc"
    MODE="copy"
    link_or_copy "$rule_stage/code-hygiene.mdc" "$base_dir/rules/code-hygiene.mdc"
    MODE="$saved_mode"
    rm -rf "$rule_stage"
  else
    link_or_copy "$REPO_DIR/rules/code-hygiene.md" "$base_dir/rules/code-hygiene.md"
  fi
  link_or_copy "$REPO_DIR/hooks/scripts/pre-tool-guard.py" "$base_dir/hooks/scripts/pre-tool-guard.py"

  if [[ "$include_hooks_json" == "true" ]]; then
    link_or_copy "$REPO_DIR/hooks/hooks.json" "$base_dir/hooks.json"
  fi
}

# Claude Code only reads hooks from settings.json, so registration is a separate, explicit, backed-up step.
claude_hooks_step() {
  local settings_file="$1"
  local scope_flag="${2:-}"
  if [[ "$REGISTER_HOOKS" == "true" ]]; then
    # shellcheck disable=SC2086
    python3 "$REPO_DIR/scripts/register-claude-hooks.py" "$settings_file" $scope_flag
  else
    echo "⚠️  Claude Code guard hook is NOT active yet (Claude Code ignores hooks.json)."
    echo "   Re-run with --register-hooks, or merge hooks/claude-settings.snippet.json into $settings_file."
  fi
}

# Codex reads instructions from AGENTS.md only, so it gets a short marked block that points at the rule and skills.
AGENTS_MD_MARK="<!-- >>> agentic-sdlc >>> -->"
add_agents_md_block() {
  local file="$1"
  local base="$2"   # where the rule and skills sit, as the agent should read the path
  if [[ -f "$file" ]] && grep -qF "$AGENTS_MD_MARK" "$file"; then
    return 0
  fi
  mkdir -p "$(dirname "$file")"
  {
    [[ -f "$file" && -s "$file" ]] && echo ""
    cat <<EOF
$AGENTS_MD_MARK
## Agentic SDLC
- At the start of every coding task, read \`$base/rules/code-hygiene.md\` and follow it for the whole task.
- Workflows are skills in \`$base/skills/\` (plan-feature, flow-bug, flow-task, test-runner, ship-mr ...).
  When the user names one, read its \`SKILL.md\` and follow it step by step.
<!-- <<< agentic-sdlc <<< -->
EOF
  } >> "$file"
  echo "📝 Added the agentic-sdlc block to $file"
}

# Physical absolute path, also for a path that does not exist yet.
real_path() {
  python3 -c 'import os, sys; print(os.path.realpath(sys.argv[1]))' "$1"
}

# The pre-commit hook runs the guard's file checks with no agent involved. Paths are relative to the repo top.
GIT_HOOK_MARK="# agentic-sdlc pre-commit"
install_git_hook() {
  local project="$1" guard_rel="$2" top git_dir hooks_dir hook real_project real_hooks
  if ! top="$(git -C "$project" rev-parse --show-toplevel 2>/dev/null)" || [[ -z "$top" ]]; then
    echo "⚠️  --git-hook: $project is not a git work tree; no pre-commit hook installed."
    return 0
  fi
  real_project="$(real_path "$project")"
  if [[ "$(real_path "$top")" != "$real_project" ]]; then
    # git runs hooks from the repository root, where the guard paths installed here would not resolve.
    echo "⚠️  --git-hook: $project is not the root of its git repository; no pre-commit hook installed."
    echo "   The hook must be installed from the repository root (git rev-parse --show-toplevel):"
    echo "      ./install.sh --project \"$top\" --git-hook"
    return 0
  fi
  hooks_dir="$(git -C "$project" rev-parse --git-path hooks)"   # honours core.hooksPath
  git_dir="$(git -C "$project" rev-parse --git-common-dir)"
  [[ "$hooks_dir" == /* ]] || hooks_dir="$project/$hooks_dir"
  [[ "$git_dir" == /* ]] || git_dir="$project/$git_dir"
  real_hooks="$(real_path "$hooks_dir")"
  git_dir="$(real_path "$git_dir")"
  if [[ "$real_hooks" != "$real_project"/* && "$real_hooks" != "$git_dir" && "$real_hooks" != "$git_dir"/* ]]; then
    echo "⚠️  --git-hook: git hooks for this repository live in $hooks_dir (core.hooksPath),"
    echo "   outside the project, so nothing was written there. To add the guard check, put this line in its pre-commit:"
    echo "      python3 -I $guard_rel --check || exit 1"
    echo "   and, to strip AI attribution from commit messages, this line in its commit-msg:"
    echo "      python3 -I $guard_rel --strip-attribution \"\$1\""
    return 0
  fi
  mkdir -p "$hooks_dir"
  install_commit_msg_hook "$hooks_dir/commit-msg" "$guard_rel"
  hook="$hooks_dir/pre-commit"
  if [[ -e "$hook" ]] && ! grep -qF "$GIT_HOOK_MARK" "$hook"; then
    echo "⚠️  $hook already exists and was left alone. To add the guard check, put this line in it:"
    echo "      python3 -I $guard_rel --check || exit 1"
    return 0
  fi
  cat > "$hook" <<'EOF'
#!/bin/sh
# agentic-sdlc pre-commit: the guard's file checks (secrets, domain imports, Maestro flows) on the staged files.
# No AI agent involved. Skip once with: git commit --no-verify
command -v python3 >/dev/null 2>&1 || { echo "agentic-sdlc: python3 not found; pre-commit check skipped" >&2; exit 0; }
for guard in .agents/hooks/scripts/pre-tool-guard.py .claude/hooks/scripts/pre-tool-guard.py .cursor/hooks/scripts/pre-tool-guard.py; do
  if [ -f "$guard" ]; then
    exec python3 -I "$guard" --check
  fi
done
echo "agentic-sdlc: guard script not found (re-run install.sh); pre-commit check skipped" >&2
exit 0
EOF
  chmod +x "$hook"
  echo "✅ Installed git pre-commit check            -> $hook"
}

# The commit-msg hook removes AI attribution lines (Co-Authored-By for an AI tool, "Generated with ...", session
# links) from the message and lets the commit proceed. It covers what the guard cannot see: `-F <file>`, an editor.
COMMIT_MSG_MARK="# agentic-sdlc commit-msg"
install_commit_msg_hook() {
  local hook="$1" guard_rel="$2"
  if [[ -e "$hook" ]] && ! grep -qF "$COMMIT_MSG_MARK" "$hook"; then
    echo "⚠️  $hook already exists and was left alone. To strip AI attribution, put this line in it:"
    echo "      python3 -I $guard_rel --strip-attribution \"\$1\""
    return 0
  fi
  cat > "$hook" <<'EOF'
#!/bin/sh
# agentic-sdlc commit-msg: removes AI attribution lines from the commit message; the commit then proceeds.
command -v python3 >/dev/null 2>&1 || { echo "agentic-sdlc: python3 not found; AI attribution not stripped" >&2; exit 0; }
for guard in .agents/hooks/scripts/pre-tool-guard.py .claude/hooks/scripts/pre-tool-guard.py .cursor/hooks/scripts/pre-tool-guard.py; do
  if [ -f "$guard" ]; then
    exec python3 -I "$guard" --strip-attribution "$1"
  fi
done
echo "agentic-sdlc: guard script not found (re-run install.sh); AI attribution not stripped" >&2
exit 0
EOF
  chmod +x "$hook"
  echo "✅ Installed git commit-msg hook             -> $hook"
}

# Build artifacts (logcat, screenshots, UI dumps, issue reports) and secrets-adjacent caches must never be committed.
GITIGNORE_MARK="# >>> agentic-sdlc >>>"
LEGACY_GITIGNORE_MARK="# >>> android-agentic-sdlc >>>"  # written by installs made before the rename
update_project_gitignore() {
  local gi="$1/.gitignore"
  if [[ -f "$gi" ]] && grep -qF -e "$GITIGNORE_MARK" -e "$LEGACY_GITIGNORE_MARK" "$gi"; then
    return 0
  fi
  {
    [[ -f "$gi" && -s "$gi" ]] && echo ""
    cat <<'EOF'
# >>> agentic-sdlc >>>
# Test artifacts may contain logcat/screenshots/UI dumps with tokens or PII — keep them out of git.
.maestro/**/e2e-runs/
.maestro/**/issues/
.maestro/.run/
.worktrees/
.claude/figma-cache/
.agentic-install-backups/
.agentic/runs/
# <<< agentic-sdlc <<<
EOF
  } >> "$gi"
  echo "📝 Appended artifact/secret ignore block to $gi"
}

if [[ "$SCOPE" == "project" ]]; then
  if [[ -z "$PROJECT_DIR" || ! -d "$PROJECT_DIR" ]]; then
    echo "Error: Project directory '$PROJECT_DIR' does not exist."
    exit 1
  fi
  PROJECT_DIR="$(cd "$PROJECT_DIR" && pwd)"
  BACKUP_BASE="$PROJECT_DIR"
  BACKUP_ROOT="$PROJECT_DIR/.agentic-install-backups/$STAMP"

  # Before the targets: registering Claude hooks reads commit_policy from this file.
  if [[ ! -e "$PROJECT_DIR/.agentic/project.json" ]]; then
    mkdir -p "$PROJECT_DIR/.agentic"
    sed -e "s/\"stack\": \"\"/\"stack\": \"${STACK:-android}\"/" \
        -e "s/\"commit_policy\": \"\"/\"commit_policy\": \"${COMMIT_POLICY:-user}\"/" \
        "$REPO_DIR/templates/project.example.json" > "$PROJECT_DIR/.agentic/project.json"
    echo "📝 Created $PROJECT_DIR/.agentic/project.json (stack: ${STACK:-android}, commit_policy: ${COMMIT_POLICY:-user}) — fill in tasks and, for Android, app_pkg and apk_glob (README §4.4); several platforms in one repository go under targets (§4.6)."
  fi

  GUARD_REL=""
  if [[ "$WANT_AGY" == "true" || "$WANT_CODEX" == "true" ]]; then
    # Antigravity and Codex both read skills from .agents/; hooks.json is for Antigravity only.
    install_into_dir "$PROJECT_DIR/.agents" "$WANT_AGY" ".agents/skills"
    GUARD_REL=".agents/hooks/scripts/pre-tool-guard.py"
    if [[ "$WANT_AGY" == "true" ]]; then
      echo "✅ Installed for Antigravity              -> $PROJECT_DIR/.agents/ ($MODE)"
    fi
    if [[ "$WANT_CODEX" == "true" ]]; then
      echo "✅ Installed for Codex                    -> $PROJECT_DIR/.agents/ ($MODE)"
      add_agents_md_block "$PROJECT_DIR/AGENTS.md" ".agents"
    fi
  fi

  if [[ "$WANT_CLAUDE" == "true" ]]; then
    install_into_dir "$PROJECT_DIR/.claude" "false" ".claude/skills"
    GUARD_REL="${GUARD_REL:-.claude/hooks/scripts/pre-tool-guard.py}"
    echo "✅ Installed for Claude Code              -> $PROJECT_DIR/.claude/ ($MODE)"
    claude_hooks_step "$PROJECT_DIR/.claude/settings.json"
  fi

  if [[ "$WANT_CURSOR" == "true" ]]; then
    install_into_dir "$PROJECT_DIR/.cursor" "false" ".cursor/skills" "mdc"
    GUARD_REL="${GUARD_REL:-.cursor/hooks/scripts/pre-tool-guard.py}"
    echo "✅ Installed for Cursor                   -> $PROJECT_DIR/.cursor/ ($MODE; the rule is a copy)"
  fi
  if [[ "$WANT_CURSOR" == "true" || "$WANT_CODEX" == "true" ]]; then
    echo "ℹ️  Cursor and Codex do not run the guard on agent actions. --git-hook checks files at commit time."
  fi

  mkdir -p "$PROJECT_DIR/scripts"
  link_or_copy "$REPO_DIR/scripts/init-worktree.sh" "$PROJECT_DIR/scripts/init-worktree.sh"
  link_or_copy "$REPO_DIR/scripts/init_worktree.py" "$PROJECT_DIR/scripts/init_worktree.py"
  echo "✅ Installed Worktree Initializer         -> $PROJECT_DIR/scripts/init-worktree.sh ($MODE)"

  if [[ "$UPDATE_GITIGNORE" == "true" ]]; then
    update_project_gitignore "$PROJECT_DIR"
  fi

  if [[ "$GIT_HOOK" == "true" ]]; then
    install_git_hook "$PROJECT_DIR" "$GUARD_REL"
  fi
elif [[ "$SCOPE" == "global" ]]; then
  BACKUP_BASE="$HOME"
  BACKUP_ROOT="$HOME/.agentic-install-backups/$STAMP"
  # Docs written into global installs say `~/...`, not the expanded $HOME: a copied command then still
  # works when HOME has a space in it. The quotes are on purpose (shellcheck SC2088).

  if [[ "$WANT_AGY" == "true" ]]; then
    install_into_dir "$HOME/.gemini/config" "true" '~/.gemini/config/skills'
    echo "✅ Installed globally for Antigravity              -> $HOME/.gemini/config/ ($MODE)"
  fi

  if [[ "$WANT_CLAUDE" == "true" ]]; then
    install_into_dir "$HOME/.claude" "false" '~/.claude/skills'
    echo "✅ Installed globally for Claude Code              -> $HOME/.claude/ ($MODE)"
    claude_hooks_step "$HOME/.claude/settings.json" "--global"
  fi

  if [[ "$WANT_CURSOR" == "true" ]]; then
    install_into_dir "$HOME/.cursor" "false" '~/.cursor/skills' "mdc"
    echo "✅ Installed globally for Cursor                   -> $HOME/.cursor/skills/ ($MODE)"
    echo "ℹ️  Cursor reads no global rule files: paste $HOME/.cursor/rules/code-hygiene.mdc (without the --- header)"
    echo "   into Cursor Settings > Rules > User Rules."
  fi

  if [[ "$WANT_CODEX" == "true" ]]; then
    install_into_dir "$HOME/.agents" "false" '~/.agents/skills'
    echo "✅ Installed globally for Codex                    -> $HOME/.agents/ ($MODE)"
    add_agents_md_block "$HOME/.codex/AGENTS.md" '~/.agents'
  fi
fi

if [[ "$MODE" == "symlink" ]]; then
  echo "ℹ️  Symlink mode: edits or 'git pull' in $REPO_DIR change agent behaviour in every installed location."
fi
if [[ -d "${BACKUP_ROOT:-/nonexistent}" ]]; then
  echo "ℹ️  Replaced files were backed up under $BACKUP_ROOT"
fi
