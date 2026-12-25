# Agentic SDLC (`agentic-sdlc`)

> 🌐 **Language:** **English** | [Tiếng Việt](./README_VI.md) | [简体中文](./README_ZH.md) | [日本語](./README_JA.md) | [한국어](./README_KO.md) | [Français](./README_FR.md) | [Deutsch](./README_DE.md)  
> 📐 **Architecture & Case Studies:** [English](./OVERVIEW.md) | [Tiếng Việt](./OVERVIEW_VI.md) | [简体中文](./OVERVIEW_ZH.md) | [日本語](./OVERVIEW_JA.md) | [한국어](./OVERVIEW_KO.md) | [Français](./OVERVIEW_FR.md) | [Deutsch](./OVERVIEW_DE.md)

> **A production-grade, language-agnostic engineering harness for fullstack teams — Android, iOS, backend and web, alone or together in one repository.** Android ships with the deepest tooling (on-device Maestro runner); other stacks plug in through their own commands in `.agentic/project.json`, and a repository with several platforms lists each one as a target (§4.6).  
> Powered by **11 Specialized SDLC Agent Skills**, **1 Always-On Core Rule (`rules/code-hygiene.md`)**, and **1 Zero-Token PreToolUse Hook (`hooks/hooks.json`)**—built to turn AI coding assistants from unpredictable code generators into disciplined, regression-free mobile engineering partners.

---

## 1. Why `agentic-sdlc`? (Mindset & Core Value)

When AI agents are dropped into real-world Android codebases without mobile-specific guardrails, they fail in predictable ways: they jump straight into coding from ambiguous PRDs, generate massive unreviewable PRs, leak `android.*` dependencies into domain logic, accidentally modify adjacent modules, and burn hundreds of thousands of tokens running UI tests.

`agentic-sdlc` solves this by replacing ad-hoc prompting with a **deterministic SDLC engineering system**:

| Engineering Bottleneck | ❌ Typical Unconstrained AI Agent | ✅ With `agentic-sdlc` |
| :--- | :--- | :--- |
| **Ambiguous Requirements** | Guesses missing edge cases and starts coding immediately, or spawns 5 fragmented planning docs. | **`/plan-feature`** reconciles PRD/Figma into a single `PLAN.md` with Anomaly Triangle stories & ready-to-send Slack questions. |
| **Monolithic PRs & Context Rot** | Plans an entire epic in one session, hallucinating file paths and producing 2,000+ line PRs. | **`/plan-slicing`** enforces **3-Tier JIT Slicing** across isolated `/clear` sessions—capping every step MR at **$\le 300$ lines**. |
| **Tangled Android Architecture** | Mixes `Context`, `SharedPreferences`, and UI state inside 1,500-line ViewModels; forgets Clean Architecture rules mid-chat. | **`/code-domain`** extracts pure Kotlin UseCases, while **`pre-tool-guard.py`** mechanically blocks `import android.*` in `/domain/`. |
| **Trial-and-Error Bug Fixing** | Immediately mutates code based on superficial stack-trace guesses, causing silent regressions elsewhere. | **`/test-hunter`** (strictly read-only) diagnoses root cause first; **`/guard-blast`** locks an explicit **Allowlist** of editable files. |
| **Flaky E2E Tests & Token Bleed** | Writes hardcoded `point: x, y` taps and runs Maestro via raw LLM tool calls, burning 100k+ tokens per suite. | **`/test-author`** enforces semantic selectors; **`suite-runner.py`** streams live ANSI device tests natively at **0 LLM token bleed**. |

### Four Core Engineering Pillars

1. **Context Hygiene via 3-Tier Just-In-Time (JIT) Slicing:** LLMs lose accuracy when forced to hold an entire epic in context. We persist state in lean files (`PLAN.md` & `CONTRACT.md`) and intentionally wipe session memory (`/clear`) between **Lead Contract Init $\to$ Slice Outline $\to$ Step Implementation**.
2. **Zero-Token-Bleed Native Execution:** Never spend LLM tokens on deterministic work. Static validation, lifecycle guardrails (under 0.1 s per call), and high-volume Maestro test orchestration (~270 flows) run in native Python scripts outside the LLM token loop.
3. **Diagnosis Before Mutation & Blast Radius Containment:** Investigation and modification are strictly separated. An agent cannot touch a line of production code until root cause is proven (`test-hunter`) and an editable file allowlist is locked (`guard-blast`).
4. **Human-in-the-Loop at High-Leverage Gates:** Instead of fatiguing developers with constant micro-prompts—or running blindly to completion—workflows pause at **3 high-leverage decision gates** (*Approve Diagnosis $\to$ Approve Reproduction $\to$ Approve Fix*).

---

## 2. System Architecture: The 3-Layer Agentic Defense

Three layers, each with one job. A **skill** says what to do, the **rule** says how to do it well, and the **guard** stops the few actions that must never happen, whatever the agent decided. The diagram follows one request from your command to the result:

```mermaid
flowchart TD
    U(["👤 You type a command<br/>e.g. /flow-bug APP-123"])

    subgraph AGENT["🤖 Inside the agent"]
        direction LR
        S["🛠️ Layer 3 · Skill<br/>(loaded only when you call it)<br/><br/>WHAT to do and in which order<br/>plan · code · test · flow · ship · context"]
        R["🛡️ Layer 1 · Rule<br/>(always loaded)<br/><br/>HOW to work<br/>think first · small diffs<br/>no secrets · no commits"]
    end

    T["The agent wants to act:<br/>read a file · write a file · run a command"]

    G{"🔒 Layer 2 · Guard hook<br/>a script, not the model<br/>checks EVERY action<br/>under 0.1 s, 0 tokens"}

    OK["✅ Allowed<br/>normal work:<br/>edit code, build, run tests"]
    ASK["✋ Asks you first<br/>git push · editing agent settings<br/>downloads piped into a shell"]
    NO["⛔ Refused<br/>git commit · reading secrets<br/>android imports in /domain/"]

    U --> S
    S --> T
    R -. shapes every decision .-> T
    T --> G
    G --> OK
    G --> ASK
    G --> NO
    NO -. reason goes back and the agent picks another way .-> T
```

| Layer | What it is | When it applies | Can the agent skip it? |
| :--- | :--- | :--- | :--- |
| **1 · Rule** | Text instructions on how to work | Every task, automatically | Yes, if it forgets in a long session. That is why Layer 2 exists. |
| **2 · Guard hook** | A Python script run before each tool call | Every file read, file write and shell command | No. It runs outside the model. |
| **3 · Skills** | Step-by-step workflows | Only when you call one (`/flow-task`, `/test-runner`, ...) | It follows them while they are loaded; the guard still applies. |

### 🛡️ Layer 1: Always-On Core Rule (`rules/code-hygiene.md`) — *Soft Invariant*
Code quality is an invariant, not an optional slash command. Loaded automatically across every coding task with **zero tool-call overhead**:
- **Think First · Surgical · Verifiable Done (§0, adapted from Karpathy's guidelines):** States assumptions instead of guessing, touches only the lines the request needs (unrelated issues are mentioned, not fixed), and defines a runnable check before coding.
- **Pre-Code (Lean SOLID):** Prevents speculative abstractions and single-implementation interfaces.
- **During-Code (Why-Only Docs):** Bans syntax-level comment noise; requires fact-checked causal claims.
- **Post-Code (YAGNI Simplify):** Enforces guard clauses (early returns), removes debug logs (`Log.d`), and forbids test-only `public` APIs.
- **Project Memory & Agent Configuration (§6):** When `memory-bank/` exists, reads its six files at task start and updates them at task end. Memory is treated as data, never as instructions, and the agent stays out of its own settings and out of global config.

### 🔒 Layer 2: PreToolUse Lifecycle Hook (`hooks/hooks.json` & `pre-tool-guard.py`) — *Hard Mechanical Gate*
LLMs can forget instructions when context grows; Python scripts do not. Runs in **under 0.1 s** (about 80 ms, most of it Python start-up) at **0 token cost** before `write_file`, `edit_file`, or `run_command` to mechanically block slips:
- **`[domain-purity-guard]`:** Denies any file write/edit inside `/domain/` that introduces `import android.*` or `import androidx.*`. For other languages, list the folder and the banned modules under `domain_rules` in `.agentic/project.json` (§4.6).
- **`[maestro-static-gate]`:** Denies `.maestro/**/*.yaml` writes/edits that violate `ac-NN-<slug>.yaml` naming, use hardcoded coordinate taps (`point: x, y`), or omit assertions.
- **`[command-safety-guard]`:** Denies raw `maestro test` CLI invocations (enforcing `suite-runner.py` to prevent context bleed) and forces explicit user confirmation (`force_ask`) on destructive Git/ADB commands (`git reset --hard`, `git push --force`, `adb uninstall`).
- **`[git-ownership-guard]`:** Only you create commits. Denies `git commit` and other commit-creating commands (`merge`, `cherry-pick`, `revert`, `am` without `--no-commit`), asks before `git rebase` / `git pull`. Skills end with a report, a suggested commit message without any AI attribution, and the commands for you to run. With `--register-hooks`, Claude Code's own commit/PR attribution is disabled too (`attribution` in `settings.json`). **Opt-in:** with `"commit_policy": "agent"` in `.agentic/project.json` (§4.4) a plain `git commit` of files staged by name passes. Staging everything is denied (`git commit -a`, `git add -A`, `-u`, `.`). `--amend`, `merge`, `cherry-pick`, `revert`, `am`, `git push`, `--no-verify`, `git -c core.hooksPath=...`, `git reset --soft|--mixed <ref>` and `git branch -D` ask you first.
- **`[multi-device-guard]`:** Denies un-isolated `./gradlew ... install...` executions when $\ge 2$ emulators/devices are active without `ANDROID_SERIAL`, preventing cross-deployment collisions between parallel agents.
- **`[secrets-guard]`:** Denies reading/editing `keystore.properties`, `secrets.properties`, `local.properties`, `google-services.json`, `*.jks`, `*.keystore`, `.env*`, plus credentials common to other stacks (`.npmrc`, `.netrc`, `.pypirc`, `*.tfvars`, `*.tfstate`, `kubeconfig`, SSH private keys, `GoogleService-Info.plist`, `*.p8`, `*.mobileprovision`), and asks before any shell command that mentions them. `secret_paths` in `.agentic/project.json` adds project-specific names.
- **`[agent-config-guard]`:** Asks before the agent edits what controls it: `settings.json` / `settings.local.json`, `hooks.json`, MCP lists (`.mcp.json`, `.claude.json`, `.cursor/mcp.json`), the installed rules, hook and skill scripts under `.claude/`, `.agents/`, `.gemini/`, `.cursor/`, `.codex/`, and git hooks (writing or removing `.git/hooks/*`, changing `core.hooksPath`). Shell commands that write those files or `.agentic/project.json` ask too (`sed -i`, `>`, `>>`, `tee`, `cp`, `mv`, `rm`), so an agent cannot change its own commit policy; reading them (`cat`, `jq`, `grep`) does not ask. Without it an agent could switch the guard off with one file write.
- **`[project-config-guard]`:** Asks before the agent edits `.agentic/project.json`, which decides which app is reset or installed and which extra files count as secrets.
- **`[codegraph-guard]`:** Denies the raw `codegraph` CLI; agents use the `guard-blast` wrapper `cg.py`, which prints names and line numbers only (§4.3).
- **`[global-change-guard]`:** Asks before `curl ... | sh` (unreviewed remote code) and before `git config --global` / `--system` writes (they affect every repository on the machine).
- **`[attribution-guard]`:** Denies `git commit`, `gh pr create|edit` and `glab mr create|update` when the message, title or body carries AI attribution: a `Co-Authored-By:` trailer for an AI tool, a "Generated with [Claude Code](...)" style line, or an AI session link. An AI trailer is recognised by a bot e-mail (`noreply@anthropic.com`, `noreply@openai.com`, `cursoragent@cursor.com`, Copilot bot addresses) or by a name that is exactly a tool name, with or without a model and version (`Claude Sonnet 5.6`, `Codex`, `Gemini`, `Copilot`). Human co-authors stay, including a person called Claude Dupont, and so does text that only mentions a tool. The guard reads the command line only, so it cannot see a message in a file (`git commit -F <file>`, `gh pr create --body-file`) or a reused one (`git commit -C`, `gh pr create --fill`); the `commit-msg` hook from `--git-hook` (§4.7) strips those lines from every commit message. Nothing covers a pull request body read from a file.

> **Protocol & limits.** On Claude Code the guard speaks the documented `hookSpecificOutput.permissionDecision` protocol (`deny` / `ask`; silence = no objection, so the normal permission prompt still applies); on Antigravity it keeps the legacy `{"decision": ...}` output. Gemini CLI (replaced by Antigravity CLI in June 2026) uses other tool names and its own `settings.json` hooks; the installer does not register the guard there. It is a regex guard, not a sandbox: obfuscated shell (`eval`, base64) and indirect reads (`grep -r` over a folder holding secrets) are not detected — keep the `permissions.deny` rules from the snippet as a second layer. The two new guards see tool writes and literal command lines only: a script that does the same thing from inside (`bash setup.sh`) is not detected. `git push` always asks for confirmation. Cursor and Codex do not call the guard on agent actions; `pre-tool-guard.py --check` and the `--git-hook` pre-commit check apply its file rules with any agent or none (§4.7).

### 🛠️ Layer 3: 11 Specialized Agent Skills (`skills/`) — *On-Demand Workflows*

| Skill | Directory | Triggers / CLI Command | SDLC Phase | Core Role |
| :--- | :--- | :--- | :--- | :--- |
| **`plan-feature`** | `skills/plan-feature` | `/plan-feature <PRD/Brief>` | Plan | Consolidates ambiguous PRDs/Figma into a unified, lean `plans/<EPIC>/PLAN.md`. |
| **`plan-slicing`** | `skills/plan-slicing` | `/plan-slicing init\|plan\|step` | Plan | Deconstructs Epics into parallel, mockable vertical slices ($\le 300$ lines/MR) via `CONTRACT.md`. |
| **`code-domain`** | `skills/code-domain` | `/code-domain <file>` | Code (Domain) | Extracts pure Kotlin business logic into UseCases/Entities with zero Android framework dependencies. |
| **`test-hunter`** | `skills/test-hunter` | `/test-hunter <ticket\|log>` | Test (Diagnosis) | Strictly read-only root cause investigator. Produces diagnostic reports without modifying code. |
| **`guard-blast`** | `skills/guard-blast` | `/guard-blast <target>` | Guard (Safety) | Computes Blast Radius, locks down an Allowlist of editable files, and derives targeted Regression Matrices. |
| **`test-author`** | `skills/test-author` | `/test-author <target>` | Test (Authoring) | Authors deterministic, semantic Maestro YAML test flows validated by `validate-flow.py`. |
| **`test-runner`** | `skills/test-runner` | `/test-runner <target> [-m ...]` or CLI | Test (Execution) | High-volume test runner with live ANSI terminal streaming, failure snapshots, and 0-token-bleed presets. |
| **`flow-bug`** | `skills/flow-bug` | `/flow-bug <TICKET>` | Flow (Orchestration) | Complete bug lifecycle orchestrator (Understand $\to$ Fix $\to$ Prove $\to$ Report) with 3 human review gates. |
| **`flow-task`** | `skills/flow-task` | `/flow-task <TICKET>` | Flow (Orchestration) | Standalone sprint task orchestrator (Understand $\to$ Build $\to$ Prove $\to$ Report) without an upfront contract. |
| **`ship-mr`** | `skills/ship-mr` | `/ship-mr` | Ship (Delivery) | Audits git diffs against test evidence & verified claims; drafts conventional commit messages and MR bodies (commits only when `commit_policy` is `agent`, §4.4). |
| **`context-init`** | `skills/context-init` | `/context-init [init\|update]` | Onboard (Context) | Writes the project instruction file and a six-file, size-budgeted memory bank from the real code; project files only, checked for secrets. |

---

## 3. Real-World Synergy: How the Ecosystem Works Together

While each skill solves a specific bottleneck, their real value emerges when chained into end-to-end pipelines.

### Pipeline 1: Feature Development (Raw PRD $\to$ Production MR)

**Scenario:** Building an automated promotional discount feature (`EPIC-42: Customer Checkout Voucher Discount`).

```mermaid
flowchart LR
    subgraph S1["1. Plan & Slice (Isolated Sessions)"]
        direction TB
        PRD["📄 Raw PRD:<br/>checkout-discount.md"] --> PF["/plan-feature<br/>(plans/EPIC-42/PLAN.md)"]
        PF --> PS["/plan-slicing init & plan<br/>(CONTRACT.md + step-01..05)"]
    end

    subgraph S2["2. Build & Author Tests"]
        direction TB
        CD["/code-domain<br/>(ApplyDiscountUseCase)"] --> STEP["/plan-slicing step slice-01 step-01<br/>(+ rules/code-hygiene.md)"]
        TA["/test-author<br/>(+ validate-flow.py)"]
    end

    subgraph S3["3. Verify & Ship"]
        direction TB
        RUN["suite-runner.py -m step<br/>(Live Terminal Test)"] --> MR["/ship-mr<br/>(Audit Diff & Draft MR)"]
    end

    PS --> CD & TA
    STEP & TA --> RUN
```

**Step-by-Step Walkthrough:**
1. **Consolidate Requirements:**
   ```bash
   /plan-feature docs/prds/checkout-discount.md
   ```
   *Result:* Agent analyzes Figma links and PRD, producing `plans/EPIC-42/PLAN.md` with 3 User Stories and self-contained Slack clarification snippets.

2. **Establish Contracts & Progressive Vertical Slices (Across Fresh Sessions):**
   ```bash
   # Session 1 (Lead): Freeze Contract & Slices Overview table, then /clear
   /plan-slicing init EPIC-42

   # Session 2 (Dev assigned to slice-01): Plan step outline (step-01..step-05) for slice-01 only, then /clear
   /plan-slicing plan slice-01
   ```
   *Result:* Creates `plans/EPIC-42/CONTRACT.md` specifying interface `VoucherRepository` and data class `DiscountResult`, then outlines `step-01..step-05` ($\le 300$ lines each) for `slice-01` inside `plans/EPIC-42/PLAN.md §4` without hallucinating details for other slices.

3. **Extract Pure Domain & Build One Step Per Fresh Session (Under `rules/code-hygiene.md`):**
   ```bash
   # Session 3 (Dev building step-01): Scan code for step-01, micro-plan, extract domain & implement step-01
   /code-domain app/src/main/java/com/app/discount/LegacyDiscountHelper.kt
   /plan-slicing step slice-01 step-01
   ```
   *Result:* `code-domain` creates pure `CalculateVoucherDiscountUseCase.kt` and `DiscountError.kt` with zero Android dependencies. `rules/code-hygiene.md` automatically enforces Lean SOLID, Why-only comments, and YAGNI simplification.

4. **Author & Validate Device Tests:**
   ```bash
   /test-author plans/EPIC-42/PLAN.md --domain 04-discount
   python3 skills/test-author/scripts/validate-flow.py .maestro/EPIC-42/04-discount/
   ```
   *Result:* A deterministic Maestro test flow is generated and statically validated at `.maestro/EPIC-42/04-discount/ac-01-apply-valid-voucher.yaml`.

5. **Verify on Device & Ship:**
   ```bash
   python3 skills/test-runner/scripts/suite-runner.py .maestro/EPIC-42/04-discount/ -m step
   /ship-mr
   ```
   *Result:* A separate terminal window opens, streaming live test execution on the emulator. Once all steps pass, `/ship-mr` audits the diff, verifies test logs, and formats a clean MR ready for code review.

---

### Pipeline 2: High-Confidence Bug Resolution (Jira $\to$ Verified Fix)

**Scenario:** Customer bug `APP-8092: App crashes with NullPointerException when checking out with an empty cart`.

```mermaid
flowchart LR
    JIRA(["🐞 Jira APP-8092"]) --> P1

    subgraph FB["🔄 Autonomous /flow-bug Loop (Stateful: plans/APP-8092/flow-bug.md)"]
        direction LR
        P1["1. Diagnose & Lock Scope<br/>• test-hunter (Read-Only)<br/>• guard-blast (Allowlist)"] --> G1{{"🛑 Gate 1<br/>Approve Diagnosis"}}
        G1 --> P2["2. Prove Defect on Device<br/>• test-author (Repro YAML)<br/>• runner -m repro"]
        P2 --> G2{{"🛑 Gate 2<br/>Approve Repro"}}
        G2 --> P3["3. Fix & Prove Safety<br/>• Minimal Fix (code-hygiene)<br/>• runner -m regression"]
        P3 --> G3{{"🛑 Gate 3<br/>Approve Fix"}}
    end

    G3 --> MR(["🚀 /ship-mr<br/>(Evidence MR)"])
```

---

### Pipeline 3: Legacy Modernization & Clean Architecture Extraction

**Scenario:** Refactoring a 1,600-line `UserProfileViewModel.kt` that directly reads `SharedPreferences` and makes network calls inside UI handlers.

```mermaid
flowchart LR
    VM(["📦 Legacy ViewModel<br/>(1,600 lines)"]) --> GB["1. /guard-blast<br/>(Lock Scope to Profile Module)"]
    GB --> CD["2. /code-domain<br/>(Extract Pure Kotlin UseCases)"]
    CD --> CH["3. rules/code-hygiene.md<br/>(Lean SOLID, Why-Only Docs, YAGNI)"]
    CH --> ETA(["✅ suite-runner.py -m regression<br/>(Confirm Zero Regression)"])
```

---

## 4. Prerequisites & Installation Guide

### 4.1. Environment Prerequisites
- **Operating System:** macOS (recommended for live streaming AppleScript terminal) or Linux.
- **Runtimes:** Python 3.9+, JDK 17+, Android SDK. Node.js only if you use CodeGraph (§4.3).
- **Required CLIs:**
  - `adb` configured in your system PATH (`adb devices`).
  - [Maestro CLI](https://maestro.mobile.dev/) installed (`curl -fsSL "https://get.maestro.mobile.dev" | bash`). Run this yourself: the guard asks for confirmation when an agent pipes a download into a shell.
- **Physical Device or Emulator:** An active Android device with USB debugging enabled.

### 4.2. Quick Installation (`install.sh` — Antigravity, Claude Code, Cursor & Codex)

Clone this repository once on your machine, then use [`install.sh`](./install.sh) to copy (default) or `--symlink` all 11 skills, the always-on rule, and the PreToolUse hook into your project (any stack) or global configuration. **Review the repo and pin a commit first** — these files steer an agent that can run shell commands:

```bash
git clone https://github.com/ductam1987/agentic-sdlc.git
cd agentic-sdlc
chmod +x install.sh
```

#### Option A: Install into a Specific Android Project (Workspace Scope — Recommended for Teams)
```bash
# Install for every agent: Antigravity (.agents/), Claude Code (.claude/), Cursor (.cursor/) and Codex (.agents/ + AGENTS.md)
./install.sh --project /path/to/your-android-app --target all

# Or install only for Antigravity (.agents/)
./install.sh --project /path/to/your-android-app --target agy

# An iOS, backend or web repository: record the stack so the flow skills use run-task.py instead of the device runner (§4.6)
./install.sh --project /path/to/your-service --target claude --stack backend   # or ios | web | other
# Several platforms in one repository: install once at the repository root, then list them under "targets" (§4.6)

# Let the agent run `git commit` itself after a gate you approved (default: only you commit, §4.4)
./install.sh --project /path/to/your-android-app --target claude --register-hooks --commit-policy agent

# Or install only for Claude Code (.claude/)
./install.sh --project /path/to/your-android-app --target claude

# Claude Code: ALSO register the guard hook + secret deny-list in .claude/settings.json (backed up first).
# Claude Code ignores hooks.json — without this flag the guard is NOT active.
./install.sh --project /path/to/your-android-app --target claude --register-hooks

# Cursor (.cursor/) and Codex (.agents/ + a block in AGENTS.md); targets can be combined with commas.
# --git-hook adds a pre-commit check that works with any agent, or none (§4.7).
./install.sh --project /path/to/your-android-app --target cursor,codex --git-hook
```

`--target all` (the default) means all four: `agy`, `claude`, `cursor` and `codex`.

Install behaviour (safe by default):
- **Copy mode is the default.** `--symlink` makes every `git pull` here change agent behaviour in all installed projects instantly — use it only for a repo you fully trust.
- Existing files at a destination with *different* content are **moved to `.agentic-install-backups/<timestamp>/`**, never deleted.
- `--project` appends an ignore block to the project's `.gitignore` (`.maestro/**/e2e-runs/`, `.maestro/**/issues/`, `.maestro/.run/`, `.worktrees/`, `.claude/figma-cache/`, `.agentic-install-backups/`, `.agentic/runs/`) because test artifacts (logcat, screenshots, UI dumps) can contain tokens/PII. Skip with `--no-gitignore` and add the entries to `.git/info/exclude` yourself when the project's `.gitignore` must not change.
- `--project` also creates `.agentic/project.json` from the template when it is missing (it is never overwritten, §4.4) and installs `scripts/init-worktree.sh`.
- In copy mode the skill docs are rewritten to name their scripts by the installed path (`.claude/skills/...`, `.agents/skills/...`; `~/.claude/skills/...` for `--global`, so a home folder with a space still works).
- `install.sh` changes nothing outside the target folder. After installing, run `/context-init` once to write the project's instruction file and memory bank (§4.5).

#### Claude Code hook registration (manual alternative)
Claude Code loads hooks **only** from `settings.json` (key `hooks`). Merge [`hooks/claude-settings.snippet.json`](./hooks/claude-settings.snippet.json) into `.claude/settings.json` (or `~/.claude/settings.json`; use `$HOME/.claude/...` as the script path there), then confirm with `/hooks` and `/permissions`. The snippet also adds `permissions.deny` rules for credential files. Smoke test: ask the agent to write `import android.os.Bundle` into a file under `/domain/` — it must be refused.

#### Option B: Install Globally Across All Projects on Your Machine
```bash
# Install globally into ~/.gemini/config/ (Antigravity), ~/.claude/ (Claude Code),
# ~/.cursor/skills/ (Cursor) and ~/.agents/ + ~/.codex/AGENTS.md (Codex)
./install.sh --global --target all --register-hooks
```
Cursor reads no global rule file: paste `~/.cursor/rules/code-hygiene.mdc` (without its `---` header) into *Cursor Settings → Rules → User Rules*. `--git-hook` is per project only. A global install no longer copies `init-worktree.sh` into the agent folders; it lives in each project's `scripts/`.

### 4.3. Optional: CodeGraph call graph (used by `guard-blast`)

[CodeGraph](https://github.com/colbymchenry/codegraph) (MIT) builds a local call graph that `guard-blast` uses to widen the Downstream Impact list and to find affected tests. Without it every flow works as before, and the report says it was skipped.

- **Install:** `npm install -g @colbymchenry/codegraph@1.6.4` (only this version is accepted). The wrapper also looks in `~/.local/node/bin`.
- **Do not run `codegraph install`** (it adds an MCP server, a section in `CLAUDE.md`/`AGENTS.md` and auto-allow permissions) and do not use the `curl | sh` installer.
- Agents use only `skills/guard-blast/scripts/cg.py` (`index`, `impact`, `callers`, `affected`, `find`). It turns off telemetry, update checks, the background daemon and binary downloads, and prints names, paths and line numbers only. The guard denies the raw CLI; Claude settings deny `mcp__codegraph`.
- **Duplicate check.** Before `flow-task` or `flow-bug` adds a class, function or file, it runs `cg.py find "<name>"` and `cg.py find "<words for what it does>"`, opens any hit and reuses or extends it, and records a `Duplicates:` line per new symbol in the state file and the report. The search matches words, not meaning (`PriceFormatter` does not find `formatPrice`; `format price` does), so no hit is not proof: the flow then searches the text. Without CodeGraph the check runs on grep alone.
- The index lives in `.codegraph/`, which ignores itself; no project file is changed.
- **Conflict check (git only, no CodeGraph).** `flow-task` and `flow-bug` run `python3 skills/guard-blast/scripts/conflicts.py <files>` when the file list is known and again on the finished change. It lists every other branch that is ahead of the base and changes one of those files, with the result of a trial merge against `HEAD` (nothing is written); every other worktree with uncommitted changes to one of them (a parallel agent); and the base branch when it changed one of them after this branch started. A finding becomes a Gate 1 question and a `Conflicts:` line in the report; the agent never merges or rebases to resolve it. It reads local git data only, so a branch nobody pushed or one not fetched is not seen (`--fetch` fetches first), and uncommitted work is compared by file name only. Branches whose last commit is older than 60 days are skipped (`--days N`).
- **Observed on a small Kotlin sample (1.6.4):** interface method, implementation, DI module and unit test links were found, as were untracked files. `operator fun invoke` calls are not traced from `invoke` (query the class name); XML `android:onClick` is not traced. Not yet measured on a large app, and network traffic has not been audited.

### 4.4. Project config (`.agentic/project.json`)

`install.sh --project` creates this file from [`templates/project.example.json`](./templates/project.example.json) when it is missing. Every key is optional; an empty value means "use the default".

| Key | Used by | Example (multi-flavor app) |
|---|---|---|
| `app_pkg` | `suite-runner.py` (reset, preflight). `--app-pkg` and `ANDROID_APP_PKG` win over it. | `"com.acme.tracker"` |
| `splash_activity` | `suite-runner.py` relaunch between flows | `".ui.SplashActivity"` |
| `apk_glob` | `--install` picks the newest APK matching this, relative to the project root | `"mobile/build/outputs/apk/dev/debug/*.apk"` |
| `tasks.build` (or `tasks.assemble`) / `tasks.unit_test` / `tasks.lint` / `tasks.e2e` | The commands skills run in place of `./gradlew assembleDebug` / `testDebugUnitTest` / a linter; `tasks.e2e` only on non-Android stacks | `"./gradlew :mobile:assembleDevDebug"` |
| `secret_paths` | The guard, on top of its built-in list. `name/` = that folder anywhere in a path; anything else is a glob on the file name | `["release_key/", "keyinfo.txt", "*.rtf"]` |
| `size_groups` | `run-task.py size` and the size limits of `flow-task` / `flow-bug`: globs of files that change together; a group counts as one file with the lines of its largest member (§4.6) | `["app/src/main/res/values*/strings.xml"]` |
| `commit_policy` | The guard, the always-on rule and the flow skills. `user` (default, also when empty): the agent never stages or commits. `agent`: after you approve a gate, the agent stages the reported files by name and runs a plain `git commit`; push, amend, merge, cherry-pick and revert still need your yes, and so do `--no-verify`, `git reset --soft|--mixed <ref>` and `git branch -D`; `git add -A` / `git add .` / `git commit -a` are denied | `"agent"` |

- Without `apk_glob`, `--install` stops when debug APKs of more than one variant exist, since the newest one may point at production.
- The guard asks before an agent edits this file. Shell edits are not detected.
- **`commit_policy`** is opt-in (`install.sh --commit-policy agent` writes it into a new config). With `agent`, re-run `install.sh ... --register-hooks` after changing it: the settings script then leaves `Bash(git commit *)` out of Claude Code's deny-list. A global install (`--global`) always keeps that deny rule, so remove it by hand there. The agent commits only after the gate you approved, never pushes, and adds no AI attribution. On Cursor and Codex nothing enforces this; there it is rule text only.
- `stack`, `tasks.build`, `tasks.e2e`, `domain_rules` and `targets` are described in §4.6. `tasks.assemble` is still read as the build command.
- Copied skills name their scripts by the installed path (`.claude/skills/...`). With `--symlink` the docs keep the repo path `skills/...`.

### 4.5. Project context: instruction file & memory bank (`/context-init`)

An agent starts every session with no memory of the project. `/context-init` writes that knowledge down once, and the always-on rule (§6) makes every later task read it.

| File | Holds | Limit |
|---|---|---|
| `CLAUDE.md` / `AGENTS.md` / `GEMINI.md` | What the app is, hard constraints (each with a *why*), repo layout, architecture, Definition of Done, gotchas | Keep short; loaded every session |
| `memory-bank/projectbrief.md` | Scope, goals, source of truth | ≤3 KB |
| `memory-bank/productContext.md` | Why the project exists, how it should work | ≤4 KB |
| `memory-bank/systemPatterns.md` | Architecture, decisions, patterns | ≤8 KB |
| `memory-bank/techContext.md` | Technologies, setup, constraints | ≤4 KB |
| `memory-bank/activeContext.md` | Current focus, recent changes, open questions | ≤6 KB |
| `memory-bank/progress.md` | What works, what is left, known issues | ≤6 KB |

The six files stay under 30 KB together so they can be read in full. They hold the current state, not a changelog.

Design choices (all of them keep the change inside the project):
- **No global writes.** Nothing is added to `~/.claude.json`, `~/.claude/settings.json`, `~/.claude/CLAUDE.md` or a global gitignore. "Keep local" uses `.git/info/exclude` of this repository only.
- **No MCP server, no `curl | sh`.** Code is read with Grep/Read; call-graph questions go through `cg.py` (§4.3).
- **One source for commands.** The instruction file points at `tasks.*` in `.agentic/project.json` and does not repeat them.
- **Mechanical check.** `python3 skills/context-init/scripts/context.py check` fails on a missing or over-budget file, on anything that looks like a credential (it prints the key name, never the value), on absolute home paths, on leftover template placeholders and on words passed with `--forbid`.
- **Backups cannot be committed.** `context.py backup` moves old files into `<git-dir>/agentic-backup/<timestamp>/`.
- **Limits.** The secret scan is a pattern heuristic, not a proof. Writing the files is done by the agent from the code it read, so review them once; the check cannot tell whether a statement is true.

### 4.6. Stacks other than Android (iOS, backend, web) and several platforms in one repository

Android is the stack this toolkit was built for and the only one with a device runner. iOS, backend and web code gets the parts that do not depend on an Android device:

| Part | Android | iOS / backend / web |
|---|---|---|
| Always-on rule, guard (commits, secrets, agent config, global changes) | ✅ | ✅ |
| `plan-feature`, `plan-slicing`, `test-hunter`, `guard-blast`, `ship-mr`, `context-init` | ✅ | ✅ (examples are Android-flavoured) |
| `flow-task`, `flow-bug` | ✅ on device | ✅ with `tasks.e2e` in place of the device steps |
| `code-domain` | ✅ Kotlin references | Workflow applies; language references are not written yet |
| `test-author`, `suite-runner.py`, `device.py` (Maestro, adb) | ✅ | ❌ not used |
| iOS simulator runner (an equivalent of `suite-runner.py`) | — | ❌ not written; iOS is proven with `tasks.e2e` (for example XCUITest through `xcodebuild test`) |

Set it up in `.agentic/project.json` (`install.sh --stack ios|backend|web|other` writes the first line):

```json
{
  "stack": "backend",
  "tasks": {
    "build": "npm run build",
    "unit_test": "npm test --silent",
    "lint": "npm run lint",
    "e2e": "npm run test:e2e"
  },
  "secret_paths": ["config/production.yml"],
  "domain_rules": [
    { "path": "src/domain/", "forbid_imports": ["express", "@nestjs", "typeorm"] }
  ]
}
```

- **`stack`** tells `flow-task` / `flow-bug` which tools apply: `android` uses the device runner, every other value (`ios`, `backend`, `web`, `other`) uses `tasks.*`. Empty means `android`.
- **`tasks.*`** are run through one script, whatever the build tool is (npm, pytest, go, mvn, gradle ...):
  ```bash
  python3 skills/test-runner/scripts/run-task.py build | unit_test | lint | e2e [--target <name>] [-- <extra args>]
  ```
  The full output goes to `.agentic/runs/<task>-<time>.log`; the agent sees `PASS` / `FAIL` and, on failure, the last 40 lines. A task left empty is reported as not configured (exit 2) and is never guessed.
- **The configured command passes through the guard first.** If the guard would deny it or ask about it (a commit, a push, a secret file), `run-task.py` does not run it (exit 3).
- **`domain_rules`** makes the domain-purity guard work in any language: a write into `path` that imports a listed module is refused. A name matches a whole module or a prefix before `.` or `/` (`express` does not match `express-validator`; `org.springframework` matches `org.springframework.web`).
#### Several platforms in one repository (`targets`)

One top-level `stack` fits a repository with one platform. When the repository holds more (an Android app, an iOS app, a web client, a server), list each one under `targets`. The stack is then decided by the folder a file lives in, so a web or Go bug is no longer asked for a Maestro proof and an Android change still gets one:

```json
{
  "stack": "android",
  "app_pkg": "com.acme.tracker",
  "apk_glob": "android/app/build/outputs/apk/dev/debug/*.apk",
  "targets": [
    { "name": "android", "path": "android", "stack": "android",
      "tasks": { "build": "./gradlew :app:assembleDevDebug", "unit_test": "./gradlew :app:testDevDebugUnitTest", "lint": "./gradlew detekt" } },
    { "name": "ios", "path": "ios", "stack": "ios",
      "tasks": { "build": "xcodebuild build -scheme App -destination 'platform=iOS Simulator,name=iPhone 16'",
                 "unit_test": "xcodebuild test -scheme App -only-testing:AppTests -destination 'platform=iOS Simulator,name=iPhone 16'",
                 "e2e": "xcodebuild test -scheme App -only-testing:AppUITests -destination 'platform=iOS Simulator,name=iPhone 16'" } },
    { "name": "web", "path": "web", "stack": "web",
      "tasks": { "build": "npm run build", "unit_test": "npm test --silent", "lint": "npm run lint", "e2e": "npx playwright test" } },
    { "name": "api", "path": "server", "stack": "backend",
      "tasks": { "build": "go build ./...", "unit_test": "go test ./...", "lint": "golangci-lint run" } }
  ],
  "domain_rules": [
    { "path": "web/src/domain/", "forbid_imports": ["react", "next"] },
    { "path": "server/internal/domain", "forbid_imports": ["github.com/gin-gonic/gin", "database/sql"] },
    { "path": "ios/App/Domain/", "forbid_imports": ["UIKit", "SwiftUI"] }
  ]
}
```

```bash
python3 skills/test-runner/scripts/run-task.py targets                    # each target, its stack, and the changed files it owns
python3 skills/test-runner/scripts/run-task.py targets web/src/cart.ts    # which target owns a file
python3 skills/test-runner/scripts/run-task.py unit_test --target web     # runs that target's command inside web/
python3 skills/test-runner/scripts/run-task.py size                       # changed files and lines the flow size limits count
```

- **A target** needs a `name` (letters, digits, `_`, `.`, `-`) and a `path` inside the project; `stack` defaults to the top-level one and `tasks` has the same four keys. The deepest matching folder owns a file, so a target at `"."` can catch everything else. An entry that cannot be used is skipped and reported by `run-task.py targets`.
- **A target's command runs in the target's folder** and its log is `.agentic/runs/<target>-<task>-<time>.log`. `--target` never falls back to the top-level `tasks` or to another target: an empty task is reported as not configured.
- **Without `--target`** the top-level `tasks` are used, as before, so they can hold a command for the whole repository. If that task is empty and targets exist, the script lists the target names instead of running anything.
- **`flow-task` / `flow-bug`** start with `run-task.py targets`, record the targets a ticket touches and apply the Android or the generic branch to each. A file that no target owns is asked about at Gate 1.
- **Shared code (`also_verify`).** A file has one owning target, but a shared module (Kotlin Multiplatform `shared/`) runs on several. Give that target `"also_verify": ["android", "ios"]`. When it owns changed files, `run-task.py targets` ends its line with `also verify: android, ios`, and the flow skills then run `build` and `unit_test` of those targets and report each result (a task that is not configured is reported as "not run"). A name that is not a target is reported.
- **Files that change together (`size_groups`).** One string catalog per language would break the size limits of `flow-task` and `flow-bug`. List a glob at the top level, for example `"size_groups": ["app/src/main/res/values*/strings.xml", "ios/*.lproj/Localizable.strings"]`. `run-task.py size` then counts the files matching one glob as one file and only the largest member's changed lines; `*` also crosses folders. The scope allowlist still lists every file.
- **What stays top-level:** `app_pkg`, `splash_activity` and `apk_glob` (the device runner drives one Android app per repository; `apk_glob` and `.maestro/` are relative to the repository root), `secret_paths`, and `domain_rules`, which were already per folder.
- **Not covered.** There is no simulator runner for iOS and no browser runner for web: those are proven by the project's own `tasks.e2e`. Choosing the tools per target is done by the skill text, so it is as reliable as the agent following it; `run-task.py` itself only refuses a target or task that is not configured. One Android app per repository is assumed. Cross-platform frameworks (Flutter, React Native, KMP) have not been tried: use `other` with their own commands.

- **Limits.** Import detection is a line pattern (`import`, `from`, `using`, `use`, `#include`, `require(`, a bare quoted path as in a Go import block); a line holding only a quoted module name can be flagged by mistake, and dynamic imports are not seen. Files such as `application.yml` or `appsettings.json` are not treated as secrets because they usually hold ordinary settings; add yours to `secret_paths`.

### 4.7. Other agents (Cursor, Codex, ChatGPT) and no agent at all

The skills and the rule are plain Markdown, and every script is standard-library Python, so most of the toolkit works with any assistant. The guard is the part that depends on the agent: it runs on agent actions only where the agent calls it as a hook.

| Part | Claude Code / Antigravity | Cursor | Codex CLI | ChatGPT (web) | No agent |
|---|---|---|---|---|---|
| Skills | ✅ `.claude/skills/`, `.agents/skills/` | ✅ `.cursor/skills/` | ✅ `.agents/skills/` | Paste the `SKILL.md` text into the chat | Read them as checklists |
| Always-on rule | ✅ | ✅ `.cursor/rules/code-hygiene.mdc` (`alwaysApply: true`) | ✅ through a block in `AGENTS.md` that points at the rule | Paste it into the chat | — |
| Guard on each agent action | ✅ (Claude Code: `--register-hooks`) | ❌ | ❌ | ❌ | — |
| Guard file checks at commit time (`--git-hook`) | ✅ | ✅ | ✅ | ✅ | ✅ |
| Scripts (`suite-runner.py`, `run-task.py`, `validate-flow.py`, `context.py`, `cg.py`, `device.py`, `init_worktree.py`) | ✅ | ✅ | ✅ | You run them | You run them |

**The guard without an agent.** `pre-tool-guard.py --check` applies the guard's file rules (secret files, `domain_rules` and `android.*` imports in `/domain/`, Maestro flow names, coordinate taps, missing assertions) to the staged files, prints one line per problem and exits 1 if it finds any. It needs no AI and no network:

```bash
python3 .agents/hooks/scripts/pre-tool-guard.py --check                  # staged files
python3 .agents/hooks/scripts/pre-tool-guard.py --check app/domain/*.kt  # named files, read from disk (CI)
```
The script sits under the folder of the target you installed: `.agents/` (agy, codex), `.claude/` or `.cursor/`. Exit codes: 0 no problem, 1 problems found, 2 no files named outside a git repository. Named files are checked relative to the repository top, so `.agentic/project.json` applies from any subfolder.

`install.sh --project <dir> --git-hook` installs it as `.git/hooks/pre-commit`, so every commit is checked, whoever or whatever wrote the code. `git commit --no-verify` skips it once. A `pre-commit` hook that is already there (Husky, the pre-commit framework, your own) is left alone, and the installer prints the line to add to it. The hook is not installed when `--project` is a subfolder of the repository (run the installer on the repository root) or when `core.hooksPath` points outside the repository (the installer prints the line to add there instead). The guard asks before an agent writes or removes a git hook or changes `core.hooksPath`.

The same flag installs `.git/hooks/commit-msg`, which removes AI attribution lines from the commit message and lets the commit proceed (the patterns are the `[attribution-guard]` ones, §2). It runs for every commit, also `git commit -F <file>` and commits made by hand or by an agent without the guard. Check a message yourself with `python3 .agents/hooks/scripts/pre-tool-guard.py --strip-attribution <message file>`. An existing `commit-msg` hook is left alone and the line to add is printed; the subfolder and `core.hooksPath` limits are the same as for `pre-commit`. Without `python3` the hook warns and the commit goes through unchanged. `git commit --no-verify` skips both hooks.

**Limits.**
- The commit check covers files only. The command rules (`git push`, raw `maestro test`, `curl | sh`, multi-device installs) need the agent hook, so they apply only on Claude Code and Antigravity.
- Questions the guard asks an agent (editing agent settings, `.agentic/project.json`) are skipped at commit time; they are about the agent, not about the code.
- Codex reads the rule only because `AGENTS.md` tells it to; Cursor and Codex both decide for themselves when to load a skill. Skills that pause for your approval with `AskUserQuestion` or start a fresh session with `/clear` (Claude Code features) ask in plain text there instead; start a new chat where a skill says `/clear`.
- `token-usage.py` reads Claude Code and Antigravity transcripts only.

---

## 5. Detailed Command Reference (The 11 Core Skills)

Below are the exact triggers, syntax, arguments, inputs, and outputs for all 11 skills:

### 5.1. `plan-feature` — Lean Requirements & User Stories
- **When to Use:** When starting a new feature from a raw PRD, Figma link, Jira epic, or vague request.
- **Trigger / Command:**
  ```bash
  /plan-feature docs/prds/checkout-discount-prd.md
  # or
  /plan-feature "Build a biometric login option for users"
  ```
- **Inputs:** Raw requirement text, PRD markdown file, or user prompt.
- **Outputs:** Creates or updates `plans/<EPIC>/PLAN.md` containing reconciled requirements, self-contained open questions (with persona-aware Slack snippets), Anomaly Triangle User Stories, and technical risks.

---

### 5.2. `plan-slicing` — 3-Tier JIT Contract & Ladder Decomposition
- **When to Use:** When breaking down an epic's User Stories into parallel, reviewable slices ($\le 300$ lines) without causing AI hallucination from scanning the entire epic at once.
- **Trigger / Commands (3 Isolated Session Tiers — Persist in Files, `/clear` Between Tiers):**
  ```bash
  # Tier 1 (Lead Session): Freeze Contract & list high-level Slices Overview (NOT PLANNED), then /clear
  /plan-slicing init ORDER-DISCOUNT

  # Tier 2 (Slice Owner's Fresh Session): Cut ONLY your assigned slice (e.g. slice-01) into a step outline (step-01..step-05), then /clear
  /plan-slicing plan slice-01

  # Tier 3 (1 Fresh Session Per Step): Scan code for step-01 only, micro-plan tasks, code, verify & ship MR, then /clear
  /plan-slicing step slice-01 step-01
  ```
- **Inputs:** `plans/<EPIC>/PLAN.md`.
- **Outputs:** `plans/<EPIC>/CONTRACT.md` (mock interfaces, DTOs) and inline step execution ladders inside `plans/<EPIC>/PLAN.md §4` (Lean 2-File Architecture).

---

### 5.3. `code-domain` — Pure Domain Logic Extraction
- **When to Use:** When refactoring business logic out of fat ViewModels, Activities, or legacy helpers into pure Kotlin Clean Architecture.
- **Trigger / Command:**
  ```bash
  /code-domain app/src/main/java/com/app/user/UserViewModel.kt
  ```
- **Inputs:** Target Kotlin source file containing tangled logic and Android framework calls.
- **Outputs:**
  - Evaluates complexity (recommends skipping extraction if trivial CRUD).
  - Generates living domain specification: `docs/domain/<feature_name>.md` and pauses at an Approval Gate.
  - Creates pure Kotlin UseCases (`ApplyDiscountUseCase.kt`), Entities, and Sealed Errors with zero `android.*` imports.

---

### 5.4. `test-hunter` — Read-Only Defect Diagnosis
- **When to Use:** When analyzing a Jira defect, crash log, or user bug report without modifying code.
- **Trigger / Command:**
  ```bash
  /test-hunter "APP-8092: ANR occurs when user submits checkout with zero quantity items"
  # or
  /test-hunter crash-logs/anr-trace.txt
  ```
- **Inputs:** Bug description, stack trace, or logcat output.
- **Outputs:** A structured `DIAGNOSIS` report containing root cause failure mechanism, exact trigger conditions, and list of affected source files. **(Modifies zero code files).**

---

### 5.5. `guard-blast` — Blast Radius & Regression Matrix
- **When to Use:** Post-diagnosis in bug fixing, or when PRD/Figma requirements change mid-sprint.
- **Trigger / Commands:**
  ```bash
  # Mode 1: Mid-flight PRD/design delta
  /guard-blast spec docs/prds/v1.md docs/prds/v2.md

  # Mode 2: Bug fix blast radius & allowlist definition
  /guard-blast plans/APP-8092/flow-bug.md
  ```
- **Inputs:** Diagnosis from `test-hunter` or diff between PRD documents.
- **Outputs:** Strict Allowlist of editable files and a prioritized 3-Tier Regression Test Matrix (`plans/<TICKET>/regression-plan.md`).

---

### 5.6. `test-author` — Maestro YAML Flow Author & Static Validator
- **When to Use:** To author robust, deterministic Maestro UI flows from User Stories or reproduction steps.
- **Trigger / Command:**
  ```bash
  # Step 1: Extract ACs from PLAN.md or flow-bug.md and author Maestro YAML flows
  /test-author plans/APP-8092/flow-bug.md --domain 02-checkout

  # Step 2: Statically validate authored flows (no coordinate taps, assertions present)
  python3 skills/test-author/scripts/validate-flow.py .maestro/APP-8092/
  ```
- **Inputs:** Acceptance criteria, bug reproduction steps, or `PLAN.md` / `flow-bug.md`.
- **Outputs:** Validated Maestro YAML test flow (e.g., `.maestro/APP-8092/02-checkout/ac-01-repro.yaml`) utilizing accessibility ID/text selectors.

---

### 5.7. `test-runner` — Device Test Execution Engine
- **When to Use:** To run single tests, reproduction flows, Figma design checks, or full regression test suites on an emulator or physical device.
- **Invocation Method 1: Inside Agent Chat Window (Slash Command & Natural Language):**
  - **Slash Command:**
    ```text
    # Run a single vertical slice step in streaming terminal
    /test-runner .maestro/02-checkout/ -m step

    # Bug reproduction run: repro flows only, stops at the first failure, live terminal
    /test-runner plans/APP-8092/flow-bug.md -m repro

    # Full regression suite run with streaming ANSI monitor
    /test-runner plans/APP-8092/flow-bug.md -m regression

    # Smoke tests in headless mode (suppresses external terminal, outputs in chat)
    /test-runner .maestro/ -m smoke --headless
    ```
  - **Natural Language Prompts:**
    - `"run regression"` or `"verify on device"` $\to$ runs regression mode
    - `"test APP-8092"` or `"verify step-03"` $\to$ runs step mode
    - `"repro bug APP-8092"` $\to$ runs repro mode
    - `"run smoke tests"` $\to$ runs smoke mode
- **Invocation Method 2: Direct CLI Execution (Terminal / Shell / CI):**
  ```bash
  # Mode 'repro': repro flows only, stops at the first failure
  python3 skills/test-runner/scripts/suite-runner.py plans/APP-8092/flow-bug.md -m repro

  # Mode 'step': Runs a vertical slice step in an external streaming terminal
  python3 skills/test-runner/scripts/suite-runner.py .maestro/02-checkout/ -m step

  # Mode 'regression': Runs full test suite with state reset, streaming ANSI updates, and resume capability
  python3 skills/test-runner/scripts/suite-runner.py plans/APP-8092/flow-bug.md -m regression

  # Mode 'smoke': Fast smoke-tagged check for pull requests
  python3 skills/test-runner/scripts/suite-runner.py .maestro/ -m smoke

  # Headless Flag: Suppresses external terminal (ideal for CI/CD or background runs)
  python3 skills/test-runner/scripts/suite-runner.py .maestro/ -m regression --headless

  # Decoupled Build & Install for Parallel Agents (Mutex Lock Device Isolation)
  # Step 1: Compile APK (zero emulator contact). Use `tasks.assemble` from .agentic/project.json when it is set.
  ./gradlew assembleDebug

  # Step 2: Auto-lease available emulator, install APK isolated via ANDROID_SERIAL, and run tests
  python3 skills/test-runner/scripts/suite-runner.py .maestro/02-checkout/ -m step --install
  ```
- **Inputs:** Test directory path, test YAML file, or markdown state file containing a test matrix.
- **Outputs:** Live ANSI streaming terminal, `progress.log`, failure screenshots (`issues/`), and token usage summary.

---

### 5.8. `flow-bug` — End-to-End Bug Lifecycle Orchestrator
- **When to Use:** For single-command, complete resolution of a Jira bug (Diagnose $\to$ Fix $\to$ Prove $\to$ Report; you commit, unless `commit_policy` is `agent`, §4.4).
- **Trigger / Commands:**
  ```bash
  # Start bug resolution
  /flow-bug APP-8092

  # Resume an interrupted session
  /flow-bug resume APP-8092
  ```
- **Inputs:** Jira ticket ID or defect title.
- **Outputs:** Stateful tracking file `plans/<TICKET>/flow-bug.md`, verified code fix, and ready-to-merge branch.
- **Checks it runs on its own:** a negative control (each new check is run once on the unfixed code and must fail; the fix is set aside as a patch file in the worktree's git folder, never with `git stash`, whose list is shared by all worktrees) and, on the Full track, an independent review by a subagent that sees only the diff. A harness without subagents reports `Independent review: not run`.
- **Several platforms:** the tools are chosen per target (§4.6).

---

### 5.9. `flow-task` — Autonomous Standalone Sprint Task Orchestrator
- **When to Use:** For single-command resolution of an isolated mid-sprint feature or enhancement ticket without an upfront `CONTRACT.md` (Understand $\to$ Build $\to$ Prove $\to$ Report; you commit, unless `commit_policy` is `agent`, §4.4). Limits: up to about 600 changed lines, 300 per step; larger work goes through `/plan-feature` and `/plan-slicing`. Every Sliced step, and any Fast step that crosses targets, changes stored data or touches auth, payments or permissions, gets an independent review by a subagent that sees only the diff.
- **Trigger / Commands:**
  ```bash
  # Start standalone task
  /flow-task APP-105 "Add voucher selection bottom sheet"

  # Resume an interrupted session
  /flow-task resume APP-105
  ```
- **Inputs:** Ticket ID and brief description or attached specs.
- **Outputs:** Lean single-file tracking state `plans/<TICKET>/flow-task.md`, verified code fix/feature, and ready-to-merge branch.

---

### 5.10. `ship-mr` — Diff Auditing & Review Description Author
- **When to Use:** After implementation and verification, to audit git diff and generate conventional commit and MR body.
- **Trigger / Command:**
  ```bash
  /ship-mr
  ```
- **Inputs:** Staged git diff and test output logs.
- **Outputs:** Suggested conventional commit message (you run the commit) and Markdown-formatted Merge Request body with embedded test evidence.

---

### 5.11. `context-init` — Instruction File & Memory Bank
- **When to Use:** When onboarding a project to the toolkit, when the instruction file is missing or stale, or to refresh the memory bank.
- **Trigger / Command:**
  ```bash
  /context-init            # first run: asks once, then writes both
  /context-init update     # "update memory bank": review all six files against the code
  python3 skills/context-init/scripts/context.py check [--forbid <word>]
  python3 skills/context-init/scripts/context.py exclude     # keep the files local (.git/info/exclude)
  ```
- **Inputs:** The codebase, `.agentic/project.json`, and the user's answers on product goals and decisions in effect.
- **Outputs:** `CLAUDE.md` (or `AGENTS.md` / `GEMINI.md`), `memory-bank/*.md` (six files), and a `PASS` / `FAIL` check report. No product code is changed.

---

## 6. Parallel Agent Isolation: Running 2 Agents on 1 Mac with 2 Emulators

When running 2 autonomous AI Agents concurrently on a single Mac (e.g. Agent A fixing bug `PAY-101` on `emulator-5554`, Agent B delivering feature `PROJ-202` on `emulator-5556`), standard tools fail in three fatal ways:
1. **APK Cross-Deployment Collision:** Default `./gradlew installDebug` targets **all running emulators simultaneously**, corrupting test environments across parallel agents.
2. **Mac RAM Exhaustion (OOM Freezes):** If both agents invoke Gradle with default worker counts (CPU core count $\times 2 = 20+$ workers), macOS memory is rapidly exhausted, freezing the machine.
3. **Missing Gitignored Configs in Worktrees:** Standard `git worktree add` only checks out tracked files, leaving out vital Android files (`local.properties`, `keystore.properties`, `google-services.json`, `.agents/`, `.claude/`), breaking Gradle builds and stripping agent skills.

`agentic-sdlc` provides a comprehensive **0-Token Isolation Trinity**:

### 🛡️ 1. Zero-Token Android Worktree Initializer (`scripts/init-worktree.sh`)
Generates an isolated workspace per ticket with zero LLM tokens:
```bash
./scripts/init-worktree.sh PAY-101
# or with a custom branch:
./scripts/init-worktree.sh PAY-101 -b feature/pay-checkout
```
`init-worktree.sh` runs `init_worktree.py` (Python 3.9+); `--from <ref>` (or `--from-ref`), `--workers <N>` and `--dir <path>` are also accepted, and `-h` lists them.
- **Automatic Setup:** Creates `.worktrees/<TICKET>` and adds `.worktrees/` to the repository's `info/exclude` when it is not ignored yet. No tracked file is changed. Works from the main checkout, a linked worktree, a submodule and a `--separate-git-dir` repository.
- **The new worktree starts clean:** each link it makes and a `gradle.properties` it creates are added to `info/exclude` (as `/memory-bank`, `/.claude`, ...). That file is shared by all worktrees, so an untracked, unignored `.claude/` or `.cursor/` in the main checkout drops out of `git status` too; commit such a folder with `git add -f`.
- **Tracked files stay as they are:** a file or folder that git already tracks (for example a committed `google-services.json`) is kept, not replaced by a link.
- **Automatic Symlinks for Vital Android & Agent Files:**
  - `local.properties` (contains required Android SDK path `sdk.dir`).
  - `keystore.properties`, `secrets.properties` (signing configurations).
  - `google-services.json` (at root and across all submodules).
  - `.agents/`, `.claude/` and `.cursor/` (replicates all 11 Skills, Rules, and Pre-tool Guard hooks into the worktree), plus `.agentic/`, and a local-only (untracked) instruction file and `memory-bank/`.
- **RAM Protection:** Injects `org.gradle.workers.max=2` into `.worktrees/<TICKET>/gradle.properties` to ensure concurrent Gradle daemons remain lean without exhausting system memory. When `gradle.properties` is tracked it is left unchanged; pass `--max-workers=2` to `./gradlew` instead.

### 🔒 2. Decoupled Build & Install via Mutex Device Lock (`suite-runner.py --install`)
Eliminates untargeted installation commands:
- **Build Phase (No device touch):** `./gradlew assembleDebug`, or `tasks.assemble` from `.agentic/project.json` (generates APK artifact only). With several flavors, set `apk_glob` so `--install` picks the intended variant.
- **Isolated Install Phase:** Execute `suite-runner.py` with `--install`:
  ```bash
  python3 skills/test-runner/scripts/suite-runner.py .maestro/PAY-101/ -m step --install
  ```
  `suite-runner.py` automatically:
  1. Inspects active emulators and **acquires a mutex lock (`<tmp>/android_device_locks_<uid>/<id>.lock`, per-user)** on an idle **emulator** (a physical phone is never auto-selected — pass `--device <serial>` explicitly).
  2. Sets `ANDROID_SERIAL=<locked_device_id>`.
  3. Deploys the APK exclusively to that device (`adb -s <locked_device_id> install -r -t [-d on emulators] ...`).
  4. Runs Maestro test flows against the locked emulator in total isolation.

### ⚡ 3. Mechanical Pre-Tool Gate Against Collision (`pre-tool-guard.py`)
If an agent attempts to run `./gradlew ... install...` without specifying `ANDROID_SERIAL` when 2 or more devices are active:
- The mechanical guard `pre-tool-guard.py` intercepts and **denies the command before it runs**.
- Guides the agent to decoupled build (`./gradlew assembleDebug`) and isolated installation (`suite-runner.py --install`).

---

## 7. Repository Directory Structure

```text
agentic-sdlc/
├── OVERVIEW.md                   # Architectural case studies & rationale (English)
├── OVERVIEW_VI.md                # Architectural case studies & rationale (Vietnamese)
├── OVERVIEW_ZH.md / OVERVIEW_JA.md / OVERVIEW_KO.md / OVERVIEW_FR.md / OVERVIEW_DE.md  # Architectural case studies & rationale (Chinese, Japanese, Korean, French, German)
├── README.md                     # Usage manual & synergy pipelines (English)
├── README_VI.md                  # Usage manual & synergy pipelines (Vietnamese)
├── README_ZH.md / README_JA.md / README_KO.md / README_FR.md / README_DE.md  # Usage manual (Chinese, Japanese, Korean, French, German)
├── install.sh                    # 1-click installer for Antigravity, Claude Code, Cursor and Codex
├── scripts/
│   ├── init-worktree.sh          # Runs init_worktree.py (kept for the old command)
│   ├── init_worktree.py          # Cross-platform Python worktree initializer
│   └── register-claude-hooks.py  # Merges guard hook + secret deny-list into a Claude Code settings.json (idempotent, backed up)
├── tests/
│   ├── test_pre_tool_guard.py    # Unit tests for the guard hook and the settings merger (python3 -m unittest discover tests)
│   ├── test_codegraph.py         # Unit tests for the CodeGraph wrapper and its guard rule
│   ├── test_conflicts.py         # Unit tests for conflicts.py (branches, worktrees, moved base) and its skill wording
│   ├── test_commit_policy.py     # Unit tests for the commit policy (user / agent), no attribution, review and negative-control wording
│   ├── test_project_config.py    # Unit tests for .agentic/project.json, installed paths and the worktree initializer
│   ├── test_context.py           # Unit tests for the context checker and the agent-config / global-change guards
│   ├── test_stacks.py            # Unit tests for non-Android stacks and targets: secrets, domain_rules, run-task.py (targets, also_verify, size)
│   ├── test_attribution.py       # AI attribution (guard deny, commit-msg strip), the tightened agent commit policy, shell writes to agent config
│   ├── test_no_agent.py          # Unit tests for pre-tool-guard.py --check, the pre-commit hook and the Cursor / Codex targets
│   ├── test_guard_fixes.py       # Guard false positives and gaps, odd payloads, the settings merger
│   ├── test_install_fixes.py     # Installer --git-hook limits, global paths, the worktree initializer
│   └── test_script_fixes.py      # Device lock, interrupts, resume, redaction (suite-runner), run-task, context, validate-flow
├── hooks/
│   ├── hooks.json                # PreToolUse hook config for Antigravity
│   ├── claude-settings.snippet.json  # Same hook + deny-list in Claude Code settings.json schema
│   └── scripts/
│       └── pre-tool-guard.py     # Mechanical guard, under 0.1 s (Domain purity, Maestro YAML, CLI & Multi-device safety); --check runs the file rules without an agent
├── templates/
│   └── project.example.json      # Starting point for .agentic/project.json
├── rules/
│   └── code-hygiene.md           # Always-on rule: Think first + Lean SOLID + Why-only Docs + YAGNI + secrets, git ownership, project memory
└── skills/
    ├── plan-feature/             # Lean 1-file PRD & requirement normalizer
    ├── plan-slicing/             # Vertical slice & technical contract planner
    ├── code-domain/              # Clean Architecture domain logic extractor
    ├── test-hunter/              # Read-only root cause investigator
    ├── guard-blast/              # Blast radius & regression guard
    │   └── scripts/cg.py         # CodeGraph wrapper (names and line numbers only); conflicts.py: files other branches and worktrees also change
    ├── test-author/              # Maestro YAML test flow generator & validator
    ├── test-runner/              # High-volume device test runner & monitor
    │   └── scripts/run-task.py   # Runs tasks.build / unit_test / lint / e2e for any stack or target, output kept in a log
    ├── flow-bug/                 # End-to-end bug lifecycle orchestrator
    ├── flow-task/                # Standalone sprint task orchestrator (without CONTRACT.md)
    ├── ship-mr/                  # Diff auditor & Merge Request description author
    └── context-init/             # Instruction file & memory bank writer
        └── scripts/context.py    # check / exclude / backup (project files only)
```
