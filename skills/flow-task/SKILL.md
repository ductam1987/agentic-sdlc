---
name: flow-task
description: One-command workflow for a standalone Jira/sprint feature or enhancement task without an upfront contract — Understand (Implicit Contract) → Build → Prove on Device → Report, with the user speaking only at 3 gates. Never commits unless the project's commit_policy is agent. Bridges the gap between full epic slicing and bug fixing. Chains existing skills (code-domain, guard-blast, test-author, test-runner, ship-mr) under code-hygiene.md and suite-runner.py --install. Resumable from plans/<TICKET>/flow-task.md.
when_to_use: Invoke explicitly with /flow-task <TICKET> [description/brief] (or "/flow-task resume <TICKET>"). Use for single mid-sprint tasks without an upfront CONTRACT.md. Do NOT auto-trigger.
disable-model-invocation: true
---

# Flow Task — Understand → Build → Prove on Device → Report (→ Feedback)

This skill owns the **order**, the **gates**, and the **state file** for a standalone feature or enhancement task. Every phase delegates to an existing skill or tool; do not reinvent their rules.

The user speaks at **3 gates**. Everything between gates executes autonomously.

## Stack

Run `python3 skills/test-runner/scripts/run-task.py targets <files this ticket touches>` first (no files = the changed files). It reads `.agentic/project.json` and prints one line per target: its name, `stack`, folder and the files it owns.

- **One stack for the whole project:** a single `default` line; its stack is the top-level `stack` (empty = `android`).
- **Several platforms in one repository** (`targets`: an Android app, an iOS app, a web client, a server ...): the stack is decided per file, never per repository. Record the targets this ticket touches in the state file (`Targets: <name> (<stack>), ...`) and apply the matching branch below to each one separately. A file listed under `(no target)` is a Gate 1 question; do not pick a stack for it.

Then, for each target:

- **`android`:** follow this skill as written.
- **Any other stack (`ios`, `backend`, `web`, `other` ...):** the phases, gates and state file stay the same; only the tools change.
  - Build, unit tests, lint and end-to-end tests run through `python3 skills/test-runner/scripts/run-task.py build|unit_test|lint|e2e`, with `--target <name>` when the project has targets. It runs `tasks.<name>` of that target inside its folder and prints one line, plus the tail of the output on failure. A task that is not configured is reported as "not run"; never guess a command, and never borrow another target's.
  - Where this skill says "on device", prove with `tasks.e2e` instead: write the test in the project's own framework (XCUITest, Playwright, an API test ...), next to the existing tests, one test per acceptance line, and run it with `run-task.py e2e`. Skip `test-author`, `suite-runner.py`, Maestro and every APK or emulator step.
  - The fail-first reproduction, the negative control and the loop limit still apply.
- **A ticket that crosses targets** (an API change plus its clients): every target is proven with its own tools, the provider before its consumers, and the report lists the result per target. The size limits of this skill count the whole diff, not each target.
- **Shared code** (a target whose line ends with `also verify: <names>`, such as a Kotlin Multiplatform module): its files have one owner but run on those targets too. After the owner's own checks, run `run-task.py build --target <name>` and `run-task.py unit_test --target <name>` for each name listed, and report each result. A task that is not configured there is reported as "not run", never guessed.
- **Size limits:** count with `python3 skills/test-runner/scripts/run-task.py size` (no files = the changed files). Files that match one glob under `size_groups` in `.agentic/project.json` (one string catalog per language) count as one file, and only the largest member's changed lines count. The scope allowlist still lists every file.

## Commit policy

Read `commit_policy` in `.agentic/project.json` (`rules/code-hygiene.md` §5).

- **Empty or `user` (default):** this skill never stages or commits. Follow it as written: where it says "the user commits", print the commands and stop.
- **`agent`:** the gates and the report stay the same. Where this skill says "the user commits" (Gate 3, a finished step on the Sliced track, and Phase 5), wait for the user's approval at that point, then stage the reported files by name, run a plain `git commit` with the drafted message yourself and show `git log -1 --stat`. Never commit before that approval, never with AI attribution, and never push, amend, merge or rebase: print the push command for the user. The guard denies `git add -A`, `git add .` and `git commit -a`, and denies a message that carries AI attribution: fix the command and retry. It asks the user before `--no-verify`, `git reset --soft|--mixed <ref>` and `git branch -D`; do not use them to get a commit through.

## State — `plans/<TICKET>/flow-task.md`

Created on first run; read first on every resume. Format:

```markdown
# <TICKET> flow task
Phase: 1|2|3|4|5   Gate passed: 0|1|2|3   Track: fast|sliced   Step: 1/1 (or 1/2)   Branch: <name>   Base: <branch>
Targets: <name> (<stack>), ...            ← only when the project has `targets` (see Stack)
## Implicit Contract (Codebase Grounding) ← phase 1 (read-only): existing ViewModels/UseCases/State/Routes
## Blast Radius & Allowlist               ← phase 1: Direct Allowlist | Downstream Consumers | Explicit Non-Impact
## Anomaly Triangle & Acceptance          ← phase 1: 1-line happy path formula + AC-n bullets (safe fallback, errors, lifecycle)
## Open Questions & Assumptions           ← phase 1: resolved ones struck through
## Decision & Step Ladder                 ← gate 1: user approval + step outline (step-01..step-03 if sliced)
## Baseline                               ← unit test classes that ran + counts, before the change
## Loop Log                               ← phases 3 and 5, one line per round: findings kept / dropped / re-test result
```

`/flow-task resume <TICKET>` continues from the recorded phase. Never redo a passed gate.

---

## Phase 1 — Understand & Ground (Read-Only, Zero Code Changes)

1. **Ticket & Inputs:** Read ticket, description, and attached specs/Figma/API.
   - Missing Figma or API? Never halt. Adopt Mock-First / Skeleton mode; document assumptions in `Open Questions`.
2. **Codebase Grounding & Implicit Contract (Anti-Hallucination):**
   - Read-only scan of the target area in the repository.
   - Extract the **Implicit Contract**: exact class names, methods, ViewModels, `UiState`, `Intent`, UseCases, Repositories, and Navigation routes already in the codebase.
   - **Iron Rule:** Never invent duplicate abstractions or new wrapper interfaces when existing signatures suffice.
   - **Duplicate check** (`guard-blast` → Duplicate check): for every class, function or file this ticket plans to add, run `python3 skills/guard-blast/scripts/cg.py index`, then `cg.py find "<name>"` and `cg.py find "<words for what it does>"`. A hit is opened and reused or extended; no hit is not proof, so search the text too. Record one `Duplicates:` line per planned symbol under **Implicit Contract**.
3. **Blast Radius & Scope Lock (via `guard-blast`):**
   - **🟢 Direct Impact (Strict Allowlist):** 2–5 files directly created or modified. Any file outside this list fails the scope check.
   - **🟡 Downstream Impact (Consumers):** Adjacent screens/observers that consume modified state/classes.
   - **🔴 Explicit Non-Impact:** Unrelated modules strictly forbidden from refactoring.
   - **Conflict check** (`guard-blast` → Conflict check): run `python3 skills/guard-blast/scripts/conflicts.py <allowlist files>`. A branch or worktree that also changes one of those files, or a base that moved under them, goes under **Open Questions** with its `Conflicts:` line; the user decides the order at Gate 1. No finding is not proof of a clean merge. Never merge or rebase to resolve it.
4. **Acceptance & Anomaly Triangle:**
   - Happy path is a 1-line formula: `[Current State] + [Event] -> [Target State]`.
   - Acceptance criteria (`AC-01`..`AC-n`) focus 100% on the **Anomaly Triangle**:
     - *Missing/Null Backend Data:* Map to safe state (`UNKNOWN`/empty), never optimistic.
     - *Errors & Resiliency:* Timeouts, 4xx/5xx, offline fallback, retry.
     - *Lifecycle & Stored Invariants:* Process death (`adb shell am kill`), configuration change / rotate, back/reopen.
5. **Track Selection:**
   - **Fast:** Diff ≤ 150 lines, ≤ 4 files, 1 self-contained step (`step-01`). Lines and files are the ones `run-task.py size` prints (see Stack: `size_groups`).
   - **Sliced:** Diff 150–600 lines → split into 2–3 lightweight steps (≤ 300 lines each):
     - `step-01`: Domain/business logic & validation (no-UI).
     - `step-02`: UI layout, MVI wiring, and mock integration.
     - `step-03`: Real integration, error handling, and polish.
6. **Open Questions:** List ambiguities with persona-aware Slack snippets (`👉 [A]` vs `👉 [B]`) and safe default assumptions.

### 🚦 Gate 1 — Direction & Scope

Present: Implicit Contract summary with its `Duplicates:` lines, Allowlist files, selected Track, Step Ladder, Acceptance lines, and Open Questions.
Wait for user decision. Record user response under **Decision & Step Ladder**.

---

## Phase 2 — Build (Scoped & Decoupled)

1. **Branch & Workspace:** Branch `feat/<TICKET>-<slug>` from base. When running in parallel agents, execute inside `.worktrees/<TICKET>` (initialized via `scripts/init-worktree.sh`).
2. **Baseline:** Run project unit tests with `--tests '*<feature>*'` to capture baseline count.
3. **Pure Domain Extraction (if business logic is non-trivial):**
   - Invoke `code-domain` to extract pure Kotlin UseCases into `/domain/` (enforced pure by `pre-tool-guard.py`). Skip for pure UI/CRUD tasks.
4. **Implementation under `rules/code-hygiene.md`:**
   - Code strictly the current step.
   - A class or function that was not in the Gate 1 plan gets the Duplicate check before you write it; add its `Duplicates:` line to the state file.
   - Apply YAGNI & Simplify: flatten nesting with guard clauses, strip debug logs and speculative params.
5. **Scope Check:** Run `git diff --name-only HEAD` plus `git ls-files --others --exclude-standard` (ignore `plans/`, `.maestro/`) against the Direct Impact Allowlist. Max 300 lines diff (excluding `res/`), counted with `run-task.py size`.
6. **Unit Tests & Decoupled Compile:**
   - Add unit tests for new logic (at most 1 test file per step).
   - Run the project linter: `tasks.lint` from `.agentic/project.json`, else whichever of `ktlintCheck`, `spotlessCheck`, `detekt` the build defines. None defined → say so and continue.
   - **Decoupled Compile:** Run `tasks.assemble` from `.agentic/project.json` (default `./gradlew assembleDebug`; generates APK artifact only, zero device touch). Build failure → fix once; if it fails again, stop.

---

## Phase 3 — Prove on Device (Isolated Execution)

Repeat until a round keeps no finding (max 3 rounds):

1. **Device Execution (Parallel-Safe):**
   - Author Maestro YAML flows via `test-author` (`.maestro/<TICKET>/.../ac-NN-<slug>.yaml`) and validate with `validate-flow.py`.
   - **Isolated Install & Run:** Execute `test-runner` with `--install`:
     ```bash
     python3 skills/test-runner/scripts/suite-runner.py .maestro/<TICKET>/ -m step --install
     ```
     *(Auto-leases idle emulator via mutex lock, sets `ANDROID_SERIAL`, installs APK exclusively to locked device, and streams live ANSI terminal).*
   - AC-01 through AC-n must pass.
   - **Negative Control:** For safety guards, verify failure on invalid state or inverted condition.
2. **Review & Diff Audit:**
   - Audit diff against ≤ 300-line budget via `ship-mr` Step 1–2.
   - **Claim Check:** Every comment or commit message stating a cause cites a line read in this session.
   - **Duplicate audit:** every class or function the diff adds has a `Duplicates:` line. One without it is checked now with `cg.py find`; a real duplicate is a kept finding.
   - **Independent** (every step on the Sliced track, and any Fast step that crosses targets, changes stored data or its format, or touches auth, payments or permissions): spawn a reviewer subagent with a fresh context (the `code-reviewer` agent when the harness has one, otherwise a general-purpose subagent given this brief: "review this diff for correctness bugs against the expected result; report each finding with file, line and a failing scenario; do not edit files") with only the diff (`git diff "$(git merge-base <base> HEAD)"` plus the content of new files from `git ls-files --others --exclude-standard`) and the **Acceptance** lines. Do not give it the Implicit Contract or the Decision, so it is not anchored on them. Each finding gets the two questions before any change: *who needs this and what breaks without it?* (no concrete answer → drop it, log why) and *what is the risk of changing it?* (high → carry to Gate 2). No subagent tool in this harness → write `Independent review: not run (<reason>)` in the Loop Log and the report; never present the self-review as independent.
3. **Finding Resolution:** Fix kept findings, re-run unit tests, and append to **Loop Log**.
   *(Sliced track: when a step passes, report it with a suggested commit message and stop. Start the next step only after the user says it is committed and `git status` confirms it; under `commit_policy: agent`, after the user approves the step and you committed it.)*

### 🚦 Gate 2 — Approvals

Present: Diff line count, unit test results, live test proof from `suite-runner.py`, the independent review result (or `not run` with the reason), and remaining steps. Stop until answered.

---

## Phase 4 — Report (no staging, no commit)

1. **Report:** Changed files, test results, open risks, the `Duplicates:` lines, the `Conflicts:` line (first run `python3 skills/guard-blast/scripts/conflicts.py` again with no files, so it compares what was actually changed; a new finding is an open risk, not something to fix by merging), and the `guard-blast` line `CodeGraph: used ...` / `CodeGraph: skipped (<reason>)`.
2. **Draft Text:** Via `ship-mr` Step 3: suggested commit message scoped to ticket (e.g. `feat(checkout): add voucher bottom sheet (#APP-105)`) and MR body with testing checkboxes filled with device proof. No AI attribution.
3. **State Update:** Mark Phase 4, Gate 2 passed in `plans/<TICKET>/flow-task.md`.
4. **Retro:** For unexpected gotchas, record candidate in `.agents/gotcha-candidates.md`.

### 🚦 Gate 3 — Hand-off

Print, for the user to run: `git add <files>`, `git commit` (with the suggested message), `git push -u origin <branch>`; then the MR body. The user commits and pushes (`commit_policy: agent`: see Commit policy; the push is still the user's).

---

## Phase 5 — Review Feedback (Post-Hand-off)

1. Parse reviewer comments; log valid / invalid in Loop Log.
2. Fix valid feedback, re-test on device (`suite-runner.py -m step --install`), report with a suggested message for a follow-up commit (not amend). The user commits.

---

## Hard Rules

- **Zero Code Before Gate 1:** Phase 1 is strictly read-only.
- **No Commits:** Never stage, commit or push; report and let the user do it. The only exception is staging and a plain commit under `commit_policy: agent` (see Commit policy).
- **Allowlist Scope Enforcement:** Changed and new files must never exceed Direct Impact files. Max 300 lines diff per step.
- **Decoupled Build & Install:** Use `./gradlew assembleDebug` to compile; use `suite-runner.py --install` to deploy to device. Raw `./gradlew installDebug` without `ANDROID_SERIAL` is mechanically blocked.
- **Single-File State Tracking:** All status lives in `plans/<TICKET>/flow-task.md`. Never generate redundant markdown files.
- **Strict Selector Quality:** Author Maestro flows using semantic selectors (`id:` / `text:`). Coordinate taps (`point:`) are blocked by `pre-tool-guard.py`.
