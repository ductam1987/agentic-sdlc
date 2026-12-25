# Instruction file template

Skeleton for the file the agent loads at every session start (`CLAUDE.md`, `AGENTS.md` or `GEMINI.md`). It fixes the **order and density** of the sections; every word of content comes from the target project. Replace each `{{...}}`, and delete a section that has no real content. Do not leave a placeholder and do not invent content to fill one.

Keep it short: this file costs context in every session. One line per fact, tables for lists.

---

```markdown
# {{file name}}

{{One paragraph: what the app is, what it runs on, the main user flow. What is NOT verified here (for example: no real hardware).}}

## Hard constraints

1. **{{Rule}}** *why:* {{one line}}.

## Repo layout

| Entry | What it is | Notes |
|---|---|---|
| `{{module or folder}}` | {{role}} | {{flavors, generated code, symlink, submodule}} |

## Commands

The build, unit-test and lint commands are the `tasks.*` values in `.agentic/project.json`. Read them there; they are not repeated here.

| Command | What it does |
|---|---|
| `{{any other command a session needs}}` | {{effect}} |

## Architecture

- {{Layers, entry points, main data flow, DI. Bullets, not prose.}}

## Start of task

1. Read all six memory-bank files (see "Memory bank").
2. Run `git status` and `git log --oneline -5`.
3. Open the doc that matches the task ("Read when") before reading code broadly.

## Verification (Definition of Done)

Check in layers, in order. Do not move on while one fails.

1. **Build:** `tasks.assemble`.
2. **Unit:** `tasks.unit_test`.
3. **Lint:** `tasks.lint`.
4. **Device:** {{the E2E flows that cover the change, run through `/test-runner`}}.

Report what passed, what failed and what was not run (and why).

## End of task

- No debug leftovers.
- Update the memory bank if the task changed what works, what is open or a decision.
- Report the changed files and a suggested commit message. The user commits.

## Read when

| Doc | Read when |
|---|---|
| `{{path}}` | {{situation}} |

## Memory bank

Six files in `memory-bank/`. They are ignored by git here, so search tools skip them: open each one directly by path.

- `memory-bank/projectbrief.md` (≤3 KB), `memory-bank/productContext.md` (≤4 KB), `memory-bank/systemPatterns.md` (≤8 KB), `memory-bank/techContext.md` (≤4 KB), `memory-bank/activeContext.md` (≤6 KB), `memory-bank/progress.md` (≤6 KB).
- **Read all six at the start of every task.** "update memory bank" means review all six.
- Together under 30 KB. After every update run `python3 skills/context-init/scripts/context.py check`.
- Current state, not a changelog. Done items are dropped; durable knowledge moves to `systemPatterns` / `techContext` / `productContext`.
- Never a secret or credential, never an absolute home path.
- A new pattern goes in `activeContext.md` → "Patterns & preferences". A new working rule goes in this file, only after the user confirms it.

## Gotchas

- {{Real traps: code generation steps, build flags, version pins, flavor-specific behaviour.}}
```

---

## Section rules

- **Hard constraints:** only rules whose violation breaks the build, the tests or data, and that have evidence in the repo (lint rule, CI check, README note) or the user's confirmation. A single technical trap goes in Gotchas. No evidence → no section.
- **Repo layout:** only when the repo has several modules, flavors, symlinks or submodules.
- **End of task:** when `commit_policy` in `.agentic/project.json` is `agent`, replace "The user commits." with "After the user approves the report, commit the reported files with that message. The user pushes."
- **Commands:** never copy the Gradle commands out of `.agentic/project.json`; two copies drift apart.
- **Verification:** list only the layers the repo really has.
- **Read when:** only docs that exist and have real content. Memory-bank files are not listed here.
- **Memory bank:** if the files are tracked in git rather than kept local, replace the second sentence with "They are tracked in git."
- If the file already holds a block managed by another tool (fenced by markers such as `<!-- X_START -->` / `<!-- X_END -->`), keep it unchanged unless the user asked to remove it.
