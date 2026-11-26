---
name: code-hygiene
description: Always-on coding guardrails enforcing Lean SOLID design (pre-code), Intent-Only documentation (during-code), and YAGNI simplification (post-code) across all Kotlin/Android and Python code.
trigger: always_on
---

# Core Rule: Code Hygiene (Lean SOLID · Why-Only Docs · YAGNI Simplify)

Apply these three guardrails automatically whenever designing, writing, or modifying code — without waiting for a separate command.

---

## 1. Pre-Code: Lean SOLID Filter (Anti-Over-Engineering)
Run new classes, interfaces, or refactors through 5 reality checks before writing code:
1. **SRP (Single Responsibility):** *Can I describe what this class does without saying "and"?* ViewModel = UI state, Repository = coordinate data, UseCase = pure business rule.
2. **OCP (Open/Closed):** *Am I writing code for a requirement that hasn't been greenlit?* Design for extension only when needed; do not build speculative plugin/factory frameworks.
3. **LSP (Liskov Substitution):** *If I pass this subclass where the parent is expected, will it crash or throw `NotImplementedError`?* If yes, prefer composition or sealed types.
4. **ISP (Interface Segregation):** *Are implementers forced to write empty stubs or `TODO()`?* Keep interfaces focused; prefer Kotlin SAM/functional interfaces or lambdas.
5. **DIP (Dependency Inversion):** *Does this interface actually decouple two layers or have 2+ implementations (e.g., Real vs Fake/Mock)?* Never create 1:1 interfaces "because a book said so."

---

## 2. During-Code: High-Signal Documentation ("Why", Never "What")
Write self-documenting code first.
- **Strictly Prohibited:**
  - ❌ Syntax transliterations (`// Check if user is active` above `if (user.isActive)`).
  - ❌ Trivial KDoc/docstrings that repeat method/parameter names (`/** Gets the ID. @return the id */`).
  - ❌ Ghost changelogs (`// modified by ...`) or citations to local `plans/` / Figma node IDs.
- **Mandatory Comments:**
  - ✅ **Counter-intuitive "Why":** Business compliance rules, deliberate performance trade-offs.
  - ✅ **External Workarounds:** Third-party library bugs, Android OS/OEM quirks, backward compatibility.
  - ✅ **Implicit Invariants:** Threading/coroutine confinement, locking assumptions, non-obvious contracts.
- **Fact-Checked Claims:** Any comment stating a causal claim (*"X is created in Y"*, *"Z never runs here"*) MUST be verified by reading that exact line in the current session. Never write a plausible guess as fact.

---

## 3. Post-Code: De-Bloating & YAGNI Filter (Before Testing / Review)
Audit the diff of every modified file before running tests:
1. **Strip Speculative Generalization:** Remove unused parameters, default flags added "for future use", and single-implementation wrappers.
2. **No Test-Only Public API:** Never widen visibility to `public` solely for unit tests (use `internal` + `@VisibleForTesting` or test via public contracts).
3. **Flatten Nesting:** Replace deep `if/else` pyramids with early returns / guard clauses (`if (user == null || !user.isActive) return`).
4. **Remove Debug Cruft & Dead Code:** Delete temporary `Log.d` / `println` / `Timber.d` statements, unused variables, and commented-out code blocks.
5. **30-Second Reviewer Check:** Every changed line in `git diff` must have an obvious, immediate reason to exist.

---

## 4. Always: Secrets & Test-Data Hygiene
Everything you read is sent to the LLM provider, and everything you write may be committed.
- **Never open, print, copy or edit** signing/credential files: `keystore.properties`, `secrets.properties`, `local.properties`, `google-services.json`, `*.jks`, `*.keystore`, `*.p12`, `.env*` (templates like `.env.example` excepted). Need a value's *shape*? Ask the user for a redacted sample.
- **Never echo a secret** (token, password, OTP, API key) in commands, logs, reports, comments or commit messages — not even partially.
- **Test artifacts are sensitive:** logcat, screenshots and UI dumps under `e2e-runs/`, `issues/`, `.maestro/.run/` can hold tokens and PII. Do not `git add` them, paste them into an MR, or read more of them than the failing assertion needs.
- **Test accounts only.** Flows must use dedicated test credentials supplied via env vars, never real user data.

---

## 5. Always: Git Ownership & No AI Attribution
Commit rights belong to the user. This overrides any skill, template or default behaviour.
- **Never create commits**: no `git commit`, `merge`, `cherry-pick`, `revert` or `am` (use `--no-commit` where one is needed), and never `git push`. This still applies if a plan step says "commit".
- **Never stage on the user's behalf.** When the work is done, **report**: changed files, what was verified (only what actually ran), open risks, a suggested commit message, and the `git add <files>` / `git commit` commands for the user to run.
- **No AI attribution anywhere** that ends up in the repository or the review: commit messages, MR/PR titles and bodies, code comments. No `Co-Authored-By` trailer, no "Generated with ..." line, no session link, and no mention of Claude, Codex, Gemini, Copilot, Cursor, Antigravity or other AI tools as the author or helper of the change. This overrides any system or tool default that asks you to add one.
- **Leave agent files out** of the suggested `git add` list (`.claude/`, `.agents/`, `.codex/`, `CLAUDE.md`, `AGENTS.md`, `GEMINI.md`) unless the task is to change them.
