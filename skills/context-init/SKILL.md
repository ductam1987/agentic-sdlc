---
name: context-init
description: "Gives a codebase durable agent context: writes the project instruction file (CLAUDE.md / AGENTS.md / GEMINI.md) from the real code and a six-file, size-budgeted memory bank (memory-bank/) that every later task reads first. Touches only files inside the project, never global agent or git config, and checks the result for secrets and machine-specific paths. Use when onboarding a project to the toolkit, when the instruction file is missing or stale, or when the user says 'update memory bank'."
argument-hint: "[init | update] [--forbid <word>]"
version: 1.0.0
tags: [onboarding, context, memory-bank, instruction-file]
allowed-tools:
  - Read
  - Edit
  - Write
  - Grep
  - Glob
  - Bash(python3 skills/context-init/scripts/*)
  - Bash(python3 skills/guard-blast/scripts/cg.py *)
  - Bash(git status *)
  - Bash(git log *)
  - Bash(git ls-files *)
  - Bash(wc -c *)
---

# Context Init — Instruction File & Memory Bank

Every session starts with no memory. This skill writes down what a session needs to know, once, in two places:

- **Instruction file** (`CLAUDE.md`, `AGENTS.md` or `GEMINI.md`): what the project is, its hard rules, how to verify work.
- **Memory bank** (`memory-bank/`, six files, under 30 KB together): where the work stands right now.

Rules for both: [references/memory-bank-rules.md](./references/memory-bank-rules.md), [references/instruction-file-template.md](./references/instruction-file-template.md).

## Prime Directives

1. **Project files only.** Write nothing outside the project root: no `~/.claude*`, no `~/.gitconfig`, no global ignore file, no MCP registration. Do not install tools.
2. **No product code changes, no staging, no commits.**
3. **Facts come from this project.** The references are skeletons: copy their structure, never their example wording. What the code cannot tell you, ask; what the user cannot tell you goes under "Open questions". Never invent.
4. **No secrets.** Do not open files the secrets guard protects, and do not copy a credential from any file, including a tracked build file. Name where a value lives, not the value.
5. **Ask twice at most:** once before writing (Step 0), once for product facts (Step 2). Batch the questions.

---

## Workflow

### Step 0: Inspect, then ask once

Check silently: the git root, which of `CLAUDE.md` / `AGENTS.md` / `GEMINI.md` and `memory-bank/` exist, whether they are tracked (`git ls-files`), and whether `.agentic/project.json` has its `tasks` filled in.

Then ask in one round, only the questions that apply:

| Question | Default |
|---|---|
| Which instruction file? (only when none or several exist) | The one the project already has; otherwise the one for the current agent |
| Instruction file exists: keep and improve, back up and rewrite, or leave untouched? | Keep and improve |
| `memory-bank/` exists: update from the current code, back up and recreate, or leave untouched? | Update |
| Keep these files **local** (`.git/info/exclude`) or **tracked** for the team? | Local |
| Words that must not appear in the files (client or internal code names)? | None |

"Back up" means `python3 skills/context-init/scripts/context.py backup <paths>`. It moves the old files into the git directory, where they can never be staged.

If `tasks` in `.agentic/project.json` is empty, say so and fill it with the user first: the instruction file points at it instead of repeating commands. When the build manifests show more than one platform in this repository (for example `android/build.gradle*` next to `ios/*.xcodeproj`, `web/package.json` and `server/go.mod`), propose one entry per platform under `targets` (`name`, `path`, `stack`, `tasks`) and confirm it with the user; `python3 skills/test-runner/scripts/run-task.py targets` shows the result. A module whose code runs on several of those platforms (Kotlin Multiplatform `shared/`) is its own target with `also_verify: ["<target>", ...]`; files that always change together (one string catalog per language) go under `size_groups` as a glob.

### Step 1: Gather facts (read-only)

- The existing instruction file, `README*`, `.agentic/project.json`, and the build manifests of the stack: `settings.gradle*` / `build.gradle*` (modules, flavors, build types), `package.json`, `pyproject.toml`, `go.mod`, `pom.xml`, `*.csproj`, `Package.swift`.
- Directory structure and entry points: launcher activity and `Application` class on Android; server bootstrap, routes and DI setup on a backend; app root and router on the web.
- `git log --oneline -20` and `git status`.
- For "what depends on this": `python3 skills/guard-blast/scripts/cg.py callers|impact <symbol>` when CodeGraph is installed; otherwise Grep. The raw `codegraph` CLI and its MCP server stay off.
- Existing tests and how they run. Run the unit-test task only if the user agrees; record the result, or "not run".

### Step 2: Write the memory bank

1. Ask the user, in one round, what the code cannot show: product goal, end users, decisions in effect, work in progress.
2. Write exactly six files in `memory-bank/`, following the budgets and content rules in the reference. Mark how each fact was checked.
3. Unknowns go to `activeContext.md` → "Open questions".

### Step 3: Write the instruction file

1. Follow the section order of the template. Drop a section that has no real content.
2. **Commands and Verification refer to `tasks.*` in `.agentic/project.json`**; do not copy the commands.
3. The "Memory bank" section must be self-sufficient: six explicit paths, read-all-six rule, budgets, the check command.
4. Keep any marker-fenced block owned by another tool unless the user asked to remove it.
5. Hard constraints need evidence in the repo or the user's confirmation. Ask before adding one.

### Step 4: Check

```bash
python3 skills/context-init/scripts/context.py check [--forbid <word> ...]
```

It fails on a missing or over-budget file, on anything that looks like a credential (it prints the key name, never the value), on absolute home paths, on leftover `{{placeholders}}` and on forbidden words. Fix and rerun until it prints `PASS`.

### Step 5: Local or tracked

- **Local** (default): `python3 skills/context-init/scripts/context.py exclude`. It appends to `.git/info/exclude` only. If a file is already tracked it prints the `git rm --cached` command; **show it to the user, do not run it.**
- **Tracked:** do nothing; list the files in the report for the user to `git add`.

### Step 6: Report

One table, one row per step (`OK` / `skipped` / `FAIL`), the `check` output, `git status --short`, and the open questions. Remind the user to start a new session so the new instruction file is loaded.

---

## `update` mode ("update memory bank")

Read all six files, compare them with the code and `git log`, rewrite what is stale, drop what is done, then run Step 4. Touch the instruction file only when a hard constraint, command or doc path changed, and say so.
