#!/usr/bin/env bash
# install.sh — installer for agentic-sdlc (Antigravity, Gemini CLI, Claude Code)
#
# Usage:
#   ./install.sh --project /path/to/repo [--stack android|backend|web] [--target agy|claude|all] [--symlink] [--register-hooks] [--no-gitignore]
#   ./install.sh --global [--target agy|claude|all] [--symlink] [--register-hooks]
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
UPDATE_GITIGNORE="true"
STACK=""
STAMP="$(date +%Y%m%d-%H%M%S)"
BACKUP_ROOT=""
BACKUP_BASE=""   # backups mirror each file's path relative to this (project dir or $HOME)

usage() {
  cat <<EOF
Usage:
  ./install.sh --project <path-to-android-repo> [--target agy|claude|all] [options]
  ./install.sh --global [--target agy|claude|all] [options]

Options:
  --project <dir>     Install into a specific Android project workspace (.agents/ and/or .claude/)
  --global            Install globally (~/.gemini/config/ and/or ~/.claude/)
  --target <name>     Platform: 'agy' (Antigravity & Gemini CLI), 'claude' (Claude Code), or 'all' (default: all)
  --copy              Copy files (default)
  --symlink           Symlink instead of copying (auto-updates on 'git pull' — trust this repo first)
  --register-hooks    Claude Code only: merge the guard hook + secret deny-list into settings.json
                      (project: <dir>/.claude/settings.json, global: ~/.claude/settings.json; backed up first).
                      Without it Claude Code does NOT run the guard — see README §4.2.
  --no-gitignore      --project only: do not append the artifact/secret ignore block to <dir>/.gitignore
  --stack <name>      --project only: android (default), backend or web. Written to .agentic/project.json when
                      that file is created; it tells the flow skills which build and test tools apply.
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
    --no-gitignore)
      UPDATE_GITIGNORE="false"
      shift
      ;;
    --stack)
      STACK="${2:-}"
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

case "$TARGET" in
  agy|claude|all) ;;
  *) echo "Error: --target must be agy, claude or all (got '$TARGET')."; exit 1 ;;
esac

case "$STACK" in
  ""|android|backend|web) ;;
  *) echo "Error: --stack must be android, backend or web (got '$STACK')."; exit 1 ;;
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

install_into_dir() {
  local base_dir="$1"
  local include_hooks_json="$2"
  local skills_prefix="$3"   # how an agent reaches the skills from the project root

  mkdir -p "$base_dir/skills" "$base_dir/rules" "$base_dir/hooks/scripts" "$base_dir/scripts"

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

  link_or_copy "$REPO_DIR/rules/code-hygiene.md" "$base_dir/rules/code-hygiene.md"
  link_or_copy "$REPO_DIR/hooks/scripts/pre-tool-guard.py" "$base_dir/hooks/scripts/pre-tool-guard.py"

  if [[ -f "$REPO_DIR/scripts/init-worktree.sh" ]]; then
    link_or_copy "$REPO_DIR/scripts/init-worktree.sh" "$base_dir/scripts/init-worktree.sh"
    link_or_copy "$REPO_DIR/scripts/init_worktree.py" "$base_dir/scripts/init_worktree.py"
  fi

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

  if [[ "$TARGET" == "agy" || "$TARGET" == "all" ]]; then
    install_into_dir "$PROJECT_DIR/.agents" "true" ".agents/skills"
    echo "✅ Installed for Antigravity & Gemini CLI -> $PROJECT_DIR/.agents/ ($MODE)"
  fi

  if [[ "$TARGET" == "claude" || "$TARGET" == "all" ]]; then
    install_into_dir "$PROJECT_DIR/.claude" "false" ".claude/skills"
    echo "✅ Installed for Claude Code              -> $PROJECT_DIR/.claude/ ($MODE)"
    claude_hooks_step "$PROJECT_DIR/.claude/settings.json"
  fi

  mkdir -p "$PROJECT_DIR/scripts"
  link_or_copy "$REPO_DIR/scripts/init-worktree.sh" "$PROJECT_DIR/scripts/init-worktree.sh"
  link_or_copy "$REPO_DIR/scripts/init_worktree.py" "$PROJECT_DIR/scripts/init_worktree.py"
  echo "✅ Installed Worktree Initializer         -> $PROJECT_DIR/scripts/init-worktree.sh ($MODE)"

  if [[ ! -e "$PROJECT_DIR/.agentic/project.json" ]]; then
    mkdir -p "$PROJECT_DIR/.agentic"
    sed "s/\"stack\": \"\"/\"stack\": \"${STACK:-android}\"/" "$REPO_DIR/templates/project.example.json" > "$PROJECT_DIR/.agentic/project.json"
    echo "📝 Created $PROJECT_DIR/.agentic/project.json (stack: ${STACK:-android}) — fill in tasks and, for Android, app_pkg and apk_glob (README §4.4)."
  fi

  if [[ "$UPDATE_GITIGNORE" == "true" ]]; then
    update_project_gitignore "$PROJECT_DIR"
  fi
elif [[ "$SCOPE" == "global" ]]; then
  BACKUP_BASE="$HOME"
  BACKUP_ROOT="$HOME/.agentic-install-backups/$STAMP"

  if [[ "$TARGET" == "agy" || "$TARGET" == "all" ]]; then
    install_into_dir "$HOME/.gemini/config" "true" "$HOME/.gemini/config/skills"
    echo "✅ Installed globally for Antigravity & Gemini CLI -> $HOME/.gemini/config/ ($MODE)"
  fi

  if [[ "$TARGET" == "claude" || "$TARGET" == "all" ]]; then
    install_into_dir "$HOME/.claude" "false" "$HOME/.claude/skills"
    echo "✅ Installed globally for Claude Code              -> $HOME/.claude/ ($MODE)"
    claude_hooks_step "$HOME/.claude/settings.json" "--global"
  fi
fi

if [[ "$MODE" == "symlink" ]]; then
  echo "ℹ️  Symlink mode: edits or 'git pull' in $REPO_DIR change agent behaviour in every installed location."
fi
if [[ -d "${BACKUP_ROOT:-/nonexistent}" ]]; then
  echo "ℹ️  Replaced files were backed up under $BACKUP_ROOT"
fi
