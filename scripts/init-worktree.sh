#!/usr/bin/env bash
# scripts/init-worktree.sh — Zero-Token Android Worktree Initializer
#
# Creates an isolated git worktree for parallel agent sessions (.worktrees/<TICKET>), links the
# local-only files (local.properties, keystore.properties, google-services.json, .agents/, .claude/,
# .cursor/, memory-bank/ ...) and sets org.gradle.workers.max=2. No tracked file is changed.
#
# Usage:
#   ./scripts/init-worktree.sh <TICKET> [-b|--branch <name>] [--from <ref>] [--workers <N>] [--dir <path>]
#
# The work is done by init_worktree.py next to this file; this wrapper only keeps the old command working.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
command -v python3 >/dev/null 2>&1 || { echo "❌ Error: python3 is required (3.9 or newer)." >&2; exit 1; }
exec python3 "$SCRIPT_DIR/init_worktree.py" "$@"
