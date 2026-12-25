# Agentic SDLC (`agentic-sdlc`)

> 🌐 **Sprache:** [English](./README.md) | [Tiếng Việt](./README_VI.md) | [简体中文](./README_ZH.md) | [日本語](./README_JA.md) | [한국어](./README_KO.md) | [Français](./README_FR.md) | **Deutsch**  
> 📐 **Architektur & Fallstudien:** [English](./OVERVIEW.md) | [Tiếng Việt](./OVERVIEW_VI.md) | [简体中文](./OVERVIEW_ZH.md) | [日本語](./OVERVIEW_JA.md) | [한국어](./OVERVIEW_KO.md) | [Français](./OVERVIEW_FR.md) | [Deutsch](./OVERVIEW_DE.md)

> **Ein produktionsreifes, sprachunabhängiges Engineering-Harness für Fullstack-Teams – für Android, iOS, Backend und Web, einzeln oder gemeinsam in einem Repository.** Android bringt das umfangreichste Tooling mit (On-Device-Maestro-Runner); andere Stacks werden über ihre eigenen Befehle in `.agentic/project.json` angebunden, und ein Repository mit mehreren Plattformen führt jede als Target auf (§4.6).  
> Angetrieben von **11 spezialisierten SDLC-Agent-Skills**, **1 stets aktiven Kernregel (`rules/code-hygiene.md`)** und **1 Zero-Token-PreToolUse-Hook (`hooks/hooks.json`)** – entwickelt, um KI-Coding-Assistenten von unberechenbaren Codegeneratoren in disziplinierte, regressionsfreie Engineering-Partner für Mobile-Entwicklung zu verwandeln.

---

## 1. Warum `agentic-sdlc`? (Denkweise & Kernnutzen)

Wenn KI-Agenten ohne mobilspezifische Leitplanken auf reale Android-Codebasen losgelassen werden, scheitern sie auf vorhersehbare Weise: Sie beginnen auf Basis mehrdeutiger PRDs sofort mit dem Coden, erzeugen riesige, nicht mehr reviewbare PRs, schleppen `android.*`-Abhängigkeiten in die Domänenlogik ein, ändern versehentlich benachbarte Module und verbrennen Hunderttausende Tokens beim Ausführen von UI-Tests.

`agentic-sdlc` löst dieses Problem, indem es Ad-hoc-Prompting durch ein **deterministisches SDLC-Engineering-System** ersetzt:

| Engineering-Engpass | ❌ Typischer KI-Agent ohne Leitplanken | ✅ Mit `agentic-sdlc` |
| :--- | :--- | :--- |
| **Mehrdeutige Anforderungen** | Rät fehlende Randfälle und beginnt sofort mit dem Coden – oder erzeugt 5 zersplitterte Planungsdokumente. | **`/plan-feature`** führt PRD/Figma in einer einzigen `PLAN.md` zusammen, mit Anomaly-Triangle-Stories & versandfertigen Slack-Rückfragen. |
| **Monolithische PRs & Context Rot** | Plant ein komplettes Epic in einer einzigen Session, halluziniert Dateipfade und produziert PRs mit über 2.000 Zeilen. | **`/plan-slicing`** erzwingt **3-Tier JIT Slicing** über isolierte `/clear`-Sessions hinweg – jede Step-MR ist auf **$\le 300$ Zeilen** begrenzt. |
| **Verworrene Android-Architektur** | Vermischt `Context`, `SharedPreferences` und UI-State in 1.500-Zeilen-ViewModels; vergisst mitten im Chat die Clean-Architecture-Regeln. | **`/code-domain`** extrahiert reine Kotlin-UseCases, während **`pre-tool-guard.py`** `import android.*` in `/domain/` mechanisch blockiert. |
| **Bugfixing nach Trial-and-Error** | Ändert Code sofort auf Basis oberflächlicher Vermutungen aus dem Stacktrace und verursacht an anderer Stelle stille Regressionen. | **`/test-hunter`** (strikt read-only) ermittelt zuerst die Grundursache; **`/guard-blast`** legt eine explizite **Allowlist** editierbarer Dateien fest. |
| **Instabile E2E-Tests & Token-Verschwendung** | Schreibt hartcodierte `point: x, y`-Taps und führt Maestro über rohe LLM-Tool-Calls aus – über 100.000 Tokens pro Suite. | **`/test-author`** erzwingt semantische Selektoren; **`suite-runner.py`** streamt Gerätetests live per ANSI, nativ und mit **0 LLM-Token-Verbrauch**. |

### Vier zentrale Engineering-Säulen

1. **Kontexthygiene durch 3-Tier Just-In-Time (JIT) Slicing:** LLMs verlieren an Genauigkeit, wenn sie ein ganzes Epic im Kontext halten müssen. Wir speichern den Zustand in schlanken Dateien (`PLAN.md` & `CONTRACT.md`) und leeren den Session-Speicher (`/clear`) bewusst zwischen **Lead Contract Init $\to$ Slice Outline $\to$ Step Implementation**.
2. **Native Ausführung ohne Token-Verbrauch:** Keine LLM-Tokens für deterministische Arbeit. Statische Validierung, Lifecycle-Leitplanken (unter 0,1 s pro Aufruf) und die Orchestrierung großer Maestro-Testmengen (~270 Flows) laufen in nativen Python-Skripten außerhalb der LLM-Token-Schleife.
3. **Diagnose vor Änderung & Eindämmung des Blast Radius:** Untersuchung und Änderung sind strikt getrennt. Ein Agent darf keine einzige Zeile Produktionscode anfassen, bevor die Grundursache belegt (`test-hunter`) und eine Allowlist editierbarer Dateien festgelegt ist (`guard-blast`).
4. **Human-in-the-Loop an wirkungsvollen Entscheidungspunkten:** Statt Entwickler mit ständigen Mikro-Rückfragen zu ermüden – oder blind bis zum Ende durchzulaufen – pausieren die Workflows an **3 wirkungsvollen Entscheidungs-Gates** (*Diagnose freigeben $\to$ Reproduktion freigeben $\to$ Fix freigeben*).

---

## 2. Systemarchitektur: Die dreischichtige agentische Verteidigung

Drei Schichten mit jeweils genau einer Aufgabe. Ein **Skill** legt fest, was zu tun ist, die **Regel** legt fest, wie es gut gemacht wird, und der **Guard** verhindert die wenigen Aktionen, die niemals passieren dürfen – egal, was der Agent entschieden hat. Das Diagramm verfolgt eine Anfrage von Ihrem Befehl bis zum Ergebnis:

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

| Schicht | Was sie ist | Wann sie greift | Kann der Agent sie umgehen? |
| :--- | :--- | :--- | :--- |
| **1 · Regel** | Textanweisungen zur Arbeitsweise | Bei jeder Aufgabe, automatisch | Ja, wenn er sie in einer langen Session vergisst. Genau deshalb gibt es Schicht 2. |
| **2 · Guard-Hook** | Ein Python-Skript, das vor jedem Tool-Call läuft | Bei jedem Lesen und Schreiben einer Datei und jedem Shell-Befehl | Nein. Es läuft außerhalb des Modells. |
| **3 · Skills** | Schritt-für-Schritt-Workflows | Nur wenn Sie einen aufrufen (`/flow-task`, `/test-runner`, ...) | Er befolgt sie, solange sie geladen sind; der Guard gilt trotzdem. |

### 🛡️ Schicht 1: Stets aktive Kernregel (`rules/code-hygiene.md`) — *Weiche Invariante*
Codequalität ist eine Invariante, kein optionaler Slash-Befehl. Sie wird bei jeder Coding-Aufgabe automatisch geladen, **ganz ohne Tool-Call-Overhead**:
- **Erst denken · Chirurgisch · Prüfbar fertig (§0, angelehnt an Karpathys Richtlinien):** Benennt Annahmen, statt zu raten, ändert nur die Zeilen, die die Anfrage erfordert (fremde Probleme werden erwähnt, nicht behoben), und definiert vor dem Coden eine ausführbare Prüfung.
- **Vor dem Coden (Lean SOLID):** Verhindert spekulative Abstraktionen und Interfaces mit nur einer Implementierung.
- **Während des Codens (Why-Only Docs):** Untersagt Kommentarrauschen auf Syntaxebene; verlangt faktengeprüfte Kausalaussagen.
- **Nach dem Coden (YAGNI Simplify):** Erzwingt Guard Clauses (Early Returns), entfernt Debug-Logs (`Log.d`) und verbietet `public`-APIs, die nur für Tests existieren.
- **Projektgedächtnis & Agentenkonfiguration (§6):** Wenn `memory-bank/` existiert, werden dessen sechs Dateien zu Beginn einer Aufgabe gelesen und am Ende aktualisiert. Das Gedächtnis wird als Daten behandelt, niemals als Anweisungen, und der Agent hält sich aus seinen eigenen Einstellungen und aus der globalen Konfiguration heraus.

### 🔒 Schicht 2: PreToolUse-Lifecycle-Hook (`hooks/hooks.json` & `pre-tool-guard.py`) — *Hartes mechanisches Gate*
LLMs können Anweisungen vergessen, wenn der Kontext wächst; Python-Skripte nicht. Läuft in **unter 0,1 s** (etwa 80 ms, der Großteil davon ist der Python-Start) zu **0 Token-Kosten** vor `write_file`, `edit_file` oder `run_command` und blockiert Fehltritte mechanisch:
- **`[domain-purity-guard]`:** Verweigert jedes Schreiben/Bearbeiten einer Datei in `/domain/`, das `import android.*` oder `import androidx.*` einführt. Für andere Sprachen tragen Sie den Ordner und die verbotenen Module unter `domain_rules` in `.agentic/project.json` ein (§4.6).
- **`[maestro-static-gate]`:** Verweigert Schreib-/Bearbeitungsvorgänge an `.maestro/**/*.yaml`, die gegen die Namenskonvention `ac-NN-<slug>.yaml` verstoßen, hartcodierte Koordinaten-Taps (`point: x, y`) verwenden oder keine Assertions enthalten.
- **`[command-safety-guard]`:** Verweigert direkte Aufrufe der `maestro test`-CLI (erzwingt `suite-runner.py`, um Kontextverschwendung zu vermeiden) und verlangt bei destruktiven Git-/ADB-Befehlen (`git reset --hard`, `git push --force`, `adb uninstall`) eine ausdrückliche Bestätigung durch den Benutzer (`force_ask`).
- **`[git-ownership-guard]`:** Commits erstellen ausschließlich Sie. Verweigert `git commit` und andere Befehle, die Commits erzeugen (`merge`, `cherry-pick`, `revert`, `am` ohne `--no-commit`), und fragt vor `git rebase` / `git pull` nach. Skills enden mit einem Bericht, einer vorgeschlagenen Commit-Nachricht ohne jede KI-Attribution und den Befehlen, die Sie selbst ausführen. Mit `--register-hooks` wird auch die eigene Commit-/PR-Attribution von Claude Code deaktiviert (`attribution` in `settings.json`). **Optional:** Mit `"commit_policy": "agent"` in `.agentic/project.json` (§4.4) wird ein einfaches `git commit` durchgelassen; bei `--amend`, `merge`, `cherry-pick`, `revert`, `am` und `git push` wird zuerst bei Ihnen nachgefragt.
- **`[multi-device-guard]`:** Verweigert nicht isolierte `./gradlew ... install...`-Ausführungen, wenn $\ge 2$ Emulatoren/Geräte ohne `ANDROID_SERIAL` aktiv sind, und verhindert so Kollisionen zwischen parallelen Agenten beim Deployment.
- **`[secrets-guard]`:** Verweigert das Lesen/Bearbeiten von `keystore.properties`, `secrets.properties`, `local.properties`, `google-services.json`, `*.jks`, `*.keystore`, `.env*` sowie von Zugangsdaten, die in anderen Stacks üblich sind (`.npmrc`, `.netrc`, `.pypirc`, `*.tfvars`, `*.tfstate`, `kubeconfig`, private SSH-Schlüssel, `GoogleService-Info.plist`, `*.p8`, `*.mobileprovision`), und fragt vor jedem Shell-Befehl nach, der sie erwähnt. `secret_paths` in `.agentic/project.json` ergänzt projektspezifische Namen.
- **`[agent-config-guard]`:** Fragt nach, bevor der Agent bearbeitet, was ihn selbst steuert: `settings.json` / `settings.local.json`, `hooks.json`, MCP-Listen (`.mcp.json`, `.claude.json`, `.cursor/mcp.json`), die installierten Regeln, Hook- und Skill-Skripte unter `.claude/`, `.agents/`, `.gemini/`, `.cursor/`, `.codex/` sowie Git-Hooks (Schreiben oder Entfernen von `.git/hooks/*`, Ändern von `core.hooksPath`). Ohne diesen Guard könnte ein Agent den Guard mit einem einzigen Dateischreibvorgang abschalten.
- **`[project-config-guard]`:** Fragt nach, bevor der Agent `.agentic/project.json` bearbeitet; diese Datei legt fest, welche App zurückgesetzt oder installiert wird und welche zusätzlichen Dateien als Secrets gelten.
- **`[codegraph-guard]`:** Verweigert die direkte `codegraph`-CLI; Agenten verwenden den `guard-blast`-Wrapper `cg.py`, der nur Namen und Zeilennummern ausgibt (§4.3).
- **`[global-change-guard]`:** Fragt nach vor `curl ... | sh` (ungeprüfter Remote-Code) und vor Schreibvorgängen mit `git config --global` / `--system` (sie wirken sich auf jedes Repository auf dem Rechner aus).
- **`[attribution-guard]`:** Verweigert `git commit`, `gh pr create|edit` und `glab mr create|update`, wenn Nachricht, Titel oder Text einen KI-Urhebervermerk enthält: einen `Co-Authored-By:`-Trailer für ein KI-Werkzeug, eine Zeile wie "Generated with [Claude Code](...)" oder einen Link zu einer KI-Sitzung. Ein KI-Trailer wird an einer Bot-E-Mail-Adresse erkannt (`noreply@anthropic.com`, `noreply@openai.com`, `cursoragent@cursor.com`, Copilot-Bot-Adressen) oder an einem Namen, der genau ein Werkzeugname ist, mit oder ohne Modell und Version (`Claude Sonnet 5.6`, `Codex`, `Gemini`, `Copilot`). Menschliche Mitautoren bleiben erhalten, auch eine Person namens Claude Dupont, ebenso Text, der ein Werkzeug nur erwähnt. Der Guard liest nur die Befehlszeile und sieht daher weder eine Nachricht in einer Datei (`git commit -F <file>`, `gh pr create --body-file`) noch eine wiederverwendete (`git commit -C`, `gh pr create --fill`); der `commit-msg`-Hook aus `--git-hook` (§4.7) entfernt solche Zeilen aus jeder Commit-Nachricht. Den Text eines Pull Requests, der aus einer Datei gelesen wird, prüft nichts.

> **Protokoll & Grenzen.** Unter Claude Code verwendet der Guard das dokumentierte Protokoll `hookSpecificOutput.permissionDecision` (`deny` / `ask`; keine Ausgabe = kein Einwand, die normale Berechtigungsabfrage gilt also weiterhin); unter Antigravity behält er die bisherige Ausgabe `{"decision": ...}` bei. Gemini CLI (im Juni 2026 durch Antigravity CLI ersetzt) verwendet andere Tool-Namen und eigene Hooks in `settings.json`; der Installer registriert den Guard dort nicht. Der Guard arbeitet mit regulären Ausdrücken und ist keine Sandbox: Verschleierte Shell-Befehle (`eval`, base64) und indirekte Lesezugriffe (`grep -r` über einen Ordner mit Secrets) werden nicht erkannt – behalten Sie die `permissions.deny`-Regeln aus dem Snippet als zweite Schicht bei. Die beiden neuen Guards sehen nur Schreibvorgänge von Tools und wörtliche Befehlszeilen: Ein Skript, das dasselbe intern erledigt (`bash setup.sh`), wird nicht erkannt. `git push` fragt immer nach einer Bestätigung. Cursor und Codex rufen den Guard bei Agentenaktionen nicht auf; `pre-tool-guard.py --check` und die Pre-Commit-Prüfung `--git-hook` wenden seine Dateiregeln mit jedem Agenten oder ganz ohne Agent an (§4.7).

### 🛠️ Schicht 3: 11 spezialisierte Agent-Skills (`skills/`) — *Workflows auf Abruf*

| Skill | Verzeichnis | Auslöser / CLI-Befehl | SDLC-Phase | Kernaufgabe |
| :--- | :--- | :--- | :--- | :--- |
| **`plan-feature`** | `skills/plan-feature` | `/plan-feature <PRD/Brief>` | Plan | Führt mehrdeutige PRDs/Figma-Entwürfe in einer einheitlichen, schlanken `plans/<EPIC>/PLAN.md` zusammen. |
| **`plan-slicing`** | `skills/plan-slicing` | `/plan-slicing init\|plan\|step` | Plan | Zerlegt Epics über `CONTRACT.md` in parallele, mockbare vertikale Slices ($\le 300$ Zeilen/MR). |
| **`code-domain`** | `skills/code-domain` | `/code-domain <file>` | Code (Domain) | Extrahiert reine Kotlin-Geschäftslogik in UseCases/Entities ohne jegliche Abhängigkeit vom Android-Framework. |
| **`test-hunter`** | `skills/test-hunter` | `/test-hunter <ticket\|log>` | Test (Diagnose) | Strikt read-only arbeitender Ursachenermittler. Erstellt Diagnoseberichte, ohne Code zu ändern. |
| **`guard-blast`** | `skills/guard-blast` | `/guard-blast <target>` | Guard (Sicherheit) | Berechnet den Blast Radius, legt eine Allowlist editierbarer Dateien fest und leitet gezielte Regressionsmatrizen ab. |
| **`test-author`** | `skills/test-author` | `/test-author <target>` | Test (Erstellung) | Erstellt deterministische, semantische Maestro-YAML-Testflows, validiert durch `validate-flow.py`. |
| **`test-runner`** | `skills/test-runner` | `/test-runner <target> [-m ...]` oder CLI | Test (Ausführung) | Testrunner für große Testmengen mit Live-ANSI-Streaming im Terminal, Fehler-Snapshots und Presets ohne Token-Verbrauch. |
| **`flow-bug`** | `skills/flow-bug` | `/flow-bug <TICKET>` | Flow (Orchestrierung) | Orchestriert den kompletten Bug-Lebenszyklus (Verstehen $\to$ Beheben $\to$ Nachweisen $\to$ Berichten) mit 3 menschlichen Review-Gates. |
| **`flow-task`** | `skills/flow-task` | `/flow-task <TICKET>` | Flow (Orchestrierung) | Orchestriert eigenständige Sprint-Aufgaben (Verstehen $\to$ Bauen $\to$ Nachweisen $\to$ Berichten) ohne vorab festgelegten Contract. |
| **`ship-mr`** | `skills/ship-mr` | `/ship-mr` | Ship (Auslieferung) | Prüft Git-Diffs gegen Testnachweise & verifizierte Aussagen; entwirft Conventional-Commit-Nachrichten und MR-Beschreibungen (committet nur, wenn `commit_policy` auf `agent` steht, §4.4). |
| **`context-init`** | `skills/context-init` | `/context-init [init\|update]` | Onboarding (Kontext) | Schreibt aus dem echten Code die Projekt-Instruktionsdatei und eine Memory Bank aus sechs Dateien mit Größenbudget; nur Projektdateien, auf Secrets geprüft. |

---

## 3. Synergie in der Praxis: So greift das Ökosystem ineinander

Jeder Skill löst einen bestimmten Engpass, doch ihr eigentlicher Wert entsteht erst, wenn sie zu durchgängigen Pipelines verkettet werden.

### Pipeline 1: Feature-Entwicklung (Rohes PRD $\to$ Produktions-MR)

**Szenario:** Entwicklung einer automatischen Rabattaktion (`EPIC-42: Customer Checkout Voucher Discount`).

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

**Schritt-für-Schritt-Anleitung:**
1. **Anforderungen konsolidieren:**
   ```bash
   /plan-feature docs/prds/checkout-discount.md
   ```
   *Ergebnis:* Der Agent analysiert Figma-Links und PRD und erzeugt `plans/EPIC-42/PLAN.md` mit 3 User Stories und in sich geschlossenen Slack-Snippets für Rückfragen.

2. **Contracts & schrittweise vertikale Slices festlegen (über frische Sessions hinweg):**
   ```bash
   # Session 1 (Lead): Contract & Slices-Übersichtstabelle einfrieren, dann /clear
   /plan-slicing init EPIC-42

   # Session 2 (Entwickler für slice-01): Step-Gliederung (step-01..step-05) nur für slice-01 planen, dann /clear
   /plan-slicing plan slice-01
   ```
   *Ergebnis:* Erstellt `plans/EPIC-42/CONTRACT.md` mit dem Interface `VoucherRepository` und der Data Class `DiscountResult` und gliedert anschließend `step-01..step-05` (je $\le 300$ Zeilen) für `slice-01` in `plans/EPIC-42/PLAN.md §4` – ohne Details für andere Slices zu halluzinieren.

3. **Reine Domain extrahieren & einen Step pro frischer Session bauen (unter `rules/code-hygiene.md`):**
   ```bash
   # Session 3 (Entwickler baut step-01): Code für step-01 scannen, Mikroplan erstellen, Domain extrahieren & step-01 implementieren
   /code-domain app/src/main/java/com/app/discount/LegacyDiscountHelper.kt
   /plan-slicing step slice-01 step-01
   ```
   *Ergebnis:* `code-domain` erstellt reine `CalculateVoucherDiscountUseCase.kt` und `DiscountError.kt` ohne jegliche Android-Abhängigkeiten. `rules/code-hygiene.md` erzwingt automatisch Lean SOLID, Why-only-Kommentare und YAGNI-Vereinfachung.

4. **Gerätetests erstellen & validieren:**
   ```bash
   /test-author plans/EPIC-42/PLAN.md --domain 04-discount
   python3 skills/test-author/scripts/validate-flow.py .maestro/EPIC-42/04-discount/
   ```
   *Ergebnis:* Ein deterministischer Maestro-Testflow wird erzeugt und unter `.maestro/EPIC-42/04-discount/ac-01-apply-valid-voucher.yaml` statisch validiert.

5. **Auf dem Gerät verifizieren & ausliefern:**
   ```bash
   python3 skills/test-runner/scripts/suite-runner.py .maestro/EPIC-42/04-discount/ -m step
   /ship-mr
   ```
   *Ergebnis:* Ein separates Terminalfenster öffnet sich und streamt die Testausführung auf dem Emulator live. Sobald alle Steps bestanden sind, prüft `/ship-mr` den Diff, verifiziert die Testlogs und formatiert eine saubere MR, bereit für das Code-Review.

---

### Pipeline 2: Bugbehebung mit hoher Sicherheit (Jira $\to$ verifizierter Fix)

**Szenario:** Kundenbug `APP-8092: App crashes with NullPointerException when checking out with an empty cart`.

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

### Pipeline 3: Modernisierung von Legacy-Code & Extraktion nach Clean Architecture

**Szenario:** Refactoring eines 1.600 Zeilen langen `UserProfileViewModel.kt`, das direkt `SharedPreferences` liest und Netzwerkaufrufe in UI-Handlern ausführt.

```mermaid
flowchart LR
    VM(["📦 Legacy ViewModel<br/>(1,600 lines)"]) --> GB["1. /guard-blast<br/>(Lock Scope to Profile Module)"]
    GB --> CD["2. /code-domain<br/>(Extract Pure Kotlin UseCases)"]
    CD --> CH["3. rules/code-hygiene.md<br/>(Lean SOLID, Why-Only Docs, YAGNI)"]
    CH --> ETA(["✅ suite-runner.py -m regression<br/>(Confirm Zero Regression)"])
```

---

## 4. Voraussetzungen & Installationsanleitung

### 4.1. Systemvoraussetzungen
- **Betriebssystem:** macOS (empfohlen für das Live-Streaming-Terminal per AppleScript) oder Linux.
- **Laufzeitumgebungen:** Python 3.9+, JDK 17+, Android SDK. Node.js nur, wenn Sie CodeGraph verwenden (§4.3).
- **Erforderliche CLIs:**
  - `adb`, eingerichtet im System-PATH (`adb devices`).
  - [Maestro CLI](https://maestro.mobile.dev/) installiert (`curl -fsSL "https://get.maestro.mobile.dev" | bash`). Führen Sie dies selbst aus: Der Guard fragt nach einer Bestätigung, wenn ein Agent einen Download direkt in eine Shell leitet.
- **Physisches Gerät oder Emulator:** Ein aktives Android-Gerät mit aktiviertem USB-Debugging.

### 4.2. Schnellinstallation (`install.sh` — Antigravity, Claude Code, Cursor & Codex)

Klonen Sie dieses Repository einmalig auf Ihren Rechner und verwenden Sie dann [`install.sh`](./install.sh), um alle 11 Skills, die stets aktive Regel und den PreToolUse-Hook in Ihr Projekt (beliebiger Stack) oder in die globale Konfiguration zu kopieren (Standard) oder per `--symlink` zu verlinken. **Prüfen Sie das Repository vorher und pinnen Sie einen Commit** – diese Dateien steuern einen Agenten, der Shell-Befehle ausführen kann:

```bash
git clone https://github.com/ductam1987/agentic-sdlc.git
cd agentic-sdlc
chmod +x install.sh
```

#### Option A: Installation in ein bestimmtes Android-Projekt (Workspace-Scope — empfohlen für Teams)
```bash
# Installation für alle Agenten: Antigravity (.agents/), Claude Code (.claude/), Cursor (.cursor/) und Codex (.agents/ + AGENTS.md)
./install.sh --project /path/to/your-android-app --target all

# Oder nur für Antigravity (.agents/) installieren
./install.sh --project /path/to/your-android-app --target agy

# Ein iOS-, Backend- oder Web-Repository: Stack hinterlegen, damit die Flow-Skills run-task.py statt des Geräte-Runners verwenden (§4.6)
./install.sh --project /path/to/your-service --target claude --stack backend   # ios | web | other
# Mehrere Plattformen in einem Repository: einmal im Wurzelverzeichnis des Repositorys installieren, dann unter "targets" auflisten (§4.6)

# Oder nur für Claude Code (.claude/) installieren
./install.sh --project /path/to/your-android-app --target claude

# Claude Code: ZUSÄTZLICH den Guard-Hook + die Secret-Deny-List in .claude/settings.json registrieren (vorher wird ein Backup angelegt).
# Claude Code ignoriert hooks.json — ohne dieses Flag ist der Guard NICHT aktiv.
./install.sh --project /path/to/your-android-app --target claude --register-hooks

# Cursor (.cursor/) und Codex (.agents/ + ein Block in AGENTS.md); Targets lassen sich mit Kommas kombinieren.
# --git-hook fügt eine Pre-Commit-Prüfung hinzu, die mit jedem Agenten oder ganz ohne Agent funktioniert (§4.7).
./install.sh --project /path/to/your-android-app --target cursor,codex --git-hook
```

`--target all` (der Standard) bedeutet alle vier: `agy`, `claude`, `cursor` und `codex`.

Verhalten bei der Installation (standardmäßig sicher):
- **Der Kopiermodus ist der Standard.** Mit `--symlink` ändert jedes `git pull` hier sofort das Agentenverhalten in allen installierten Projekten – verwenden Sie dies nur für ein Repository, dem Sie voll vertrauen.
- Vorhandene Dateien am Zielort mit *abweichendem* Inhalt werden **nach `.agentic-install-backups/<timestamp>/` verschoben**, niemals gelöscht.
- `--project` hängt einen Ignore-Block an die `.gitignore` des Projekts an (`.maestro/**/e2e-runs/`, `.maestro/**/issues/`, `.maestro/.run/`, `.worktrees/`, `.claude/figma-cache/`, `.agentic-install-backups/`, `.agentic/runs/`), da Testartefakte (Logcat, Screenshots, UI-Dumps) Tokens/personenbezogene Daten enthalten können. Mit `--no-gitignore` überspringen Sie dies; tragen Sie die Einträge dann selbst in `.git/info/exclude` ein, wenn die `.gitignore` des Projekts nicht verändert werden darf.
- `--project` erstellt außerdem `.agentic/project.json` aus der Vorlage, falls die Datei fehlt (sie wird nie überschrieben, §4.4), und installiert `scripts/init-worktree.sh`.
- Im Kopiermodus werden die Skill-Dokumente so umgeschrieben, dass sie ihre Skripte über den installierten Pfad benennen (`.claude/skills/...`, `.agents/skills/...`; `~/.claude/skills/...` bei `--global`, damit auch ein Home-Ordner mit Leerzeichen funktioniert).
- `install.sh` ändert nichts außerhalb des Zielordners. Führen Sie nach der Installation einmal `/context-init` aus, um die Instruktionsdatei und die Memory Bank des Projekts zu schreiben (§4.5).

#### Hook-Registrierung für Claude Code (manuelle Alternative)
Claude Code lädt Hooks **ausschließlich** aus `settings.json` (Schlüssel `hooks`). Führen Sie [`hooks/claude-settings.snippet.json`](./hooks/claude-settings.snippet.json) mit `.claude/settings.json` zusammen (oder mit `~/.claude/settings.json`; verwenden Sie dort `$HOME/.claude/...` als Skriptpfad) und prüfen Sie das Ergebnis anschließend mit `/hooks` und `/permissions`. Das Snippet ergänzt außerdem `permissions.deny`-Regeln für Dateien mit Zugangsdaten. Smoke-Test: Bitten Sie den Agenten, `import android.os.Bundle` in eine Datei unter `/domain/` zu schreiben – dies muss abgelehnt werden.

#### Option B: Globale Installation für alle Projekte auf Ihrem Rechner
```bash
# Globale Installation in ~/.gemini/config/ (Antigravity), ~/.claude/ (Claude Code),
# ~/.cursor/skills/ (Cursor) und ~/.agents/ + ~/.codex/AGENTS.md (Codex)
./install.sh --global --target all --register-hooks
```
Cursor liest keine globale Regeldatei: Fügen Sie `~/.cursor/rules/code-hygiene.mdc` (ohne den `---`-Header) unter *Cursor Settings → Rules → User Rules* ein. `--git-hook` gilt nur pro Projekt. Eine globale Installation kopiert `init-worktree.sh` nicht mehr in die Agentenordner; das Skript liegt im `scripts/` jedes Projekts.

### 4.3. Optional: CodeGraph-Aufrufgraph (verwendet von `guard-blast`)

[CodeGraph](https://github.com/colbymchenry/codegraph) (MIT) erstellt einen lokalen Aufrufgraphen, mit dem `guard-blast` die Liste der Downstream-Auswirkungen erweitert und betroffene Tests findet. Ohne CodeGraph funktioniert jeder Flow wie bisher, und der Bericht vermerkt, dass der Schritt übersprungen wurde.

- **Installation:** `npm install -g @colbymchenry/codegraph@1.6.4` (nur diese Version wird akzeptiert). Der Wrapper sucht zusätzlich in `~/.local/node/bin`.
- **Führen Sie `codegraph install` nicht aus** (es fügt einen MCP-Server, einen Abschnitt in `CLAUDE.md`/`AGENTS.md` und automatisch erteilte Berechtigungen hinzu), und verwenden Sie nicht den `curl | sh`-Installer.
- Agenten verwenden ausschließlich `skills/guard-blast/scripts/cg.py` (`index`, `impact`, `callers`, `affected`, `find`). Es deaktiviert Telemetrie, Update-Prüfungen, den Hintergrund-Daemon und Binär-Downloads und gibt nur Namen, Pfade und Zeilennummern aus. Der Guard verweigert die direkte CLI; die Claude-Einstellungen verweigern `mcp__codegraph`.
- **Duplikatprüfung.** Bevor `flow-task` oder `flow-bug` eine Klasse, Funktion oder Datei hinzufügt, führt es `cg.py find "<Name>"` und `cg.py find "<einige Wörter für die Aufgabe>"` aus, öffnet jeden Treffer, verwendet ihn wieder oder erweitert ihn, und hält pro neuem Symbol eine Zeile `Duplicates:` in der Statusdatei und im Bericht fest. Die Suche vergleicht Wörter, nicht Bedeutung (`PriceFormatter` findet `formatPrice` nicht, `format price` schon). Kein Treffer ist daher kein Beweis; der Flow durchsucht dann zusätzlich den Text. Ohne CodeGraph stützt sich die Prüfung allein auf grep.
- Der Index liegt in `.codegraph/`, das sich selbst ignoriert; keine Projektdatei wird verändert.
- **Konfliktprüfung (nur git, kein CodeGraph).** `flow-task` und `flow-bug` führen `python3 skills/guard-blast/scripts/conflicts.py <files>` aus, sobald die Dateiliste feststeht, und noch einmal auf der fertigen Änderung. Das Skript listet jeden anderen Branch auf, der der Basis voraus ist und eine dieser Dateien ändert, samt Ergebnis eines Probe-Merges mit `HEAD` (es wird nichts geschrieben); jeden anderen Worktree mit nicht committeten Änderungen an einer dieser Dateien (ein parallel laufender Agent); und den Basis-Branch, wenn er eine dieser Dateien geändert hat, nachdem dieser Branch begonnen wurde. Jeder Fund wird zu einer Frage an Gate 1 und zu einer Zeile `Conflicts:` im Bericht; der Agent führt nie einen Merge oder Rebase aus, um ihn aufzulösen. Das Skript liest nur lokale git-Daten. Ein Branch, den niemand gepusht hat oder der nicht gefetcht wurde, wird daher nicht gesehen (`--fetch` holt zuerst ab), und nicht committete Arbeit wird nur nach Dateinamen verglichen. Branches, deren letzter Commit älter als 60 Tage ist, werden übersprungen (`--days N`).
- **Beobachtet an einem kleinen Kotlin-Beispiel (1.6.4):** Verknüpfungen zwischen Interface-Methode, Implementierung, DI-Modul und Unit-Test wurden gefunden, ebenso nicht getrackte Dateien. Aufrufe von `operator fun invoke` werden ab `invoke` nicht verfolgt (fragen Sie den Klassennamen ab); XML-`android:onClick` wird nicht verfolgt. An einer großen App noch nicht gemessen, und der Netzwerkverkehr wurde noch nicht geprüft.

### 4.4. Projektkonfiguration (`.agentic/project.json`)

`install.sh --project` erstellt diese Datei aus [`templates/project.example.json`](./templates/project.example.json), wenn sie fehlt. Jeder Schlüssel ist optional; ein leerer Wert bedeutet „Standard verwenden“.

| Schlüssel | Verwendet von | Beispiel (App mit mehreren Flavors) |
|---|---|---|
| `app_pkg` | `suite-runner.py` (Reset, Preflight). `--app-pkg` und `ANDROID_APP_PKG` haben Vorrang. | `"com.acme.tracker"` |
| `splash_activity` | `suite-runner.py`, Neustart zwischen Flows | `".ui.SplashActivity"` |
| `apk_glob` | `--install` wählt die neueste APK, die diesem Muster entspricht, relativ zum Projektstamm | `"mobile/build/outputs/apk/dev/debug/*.apk"` |
| `tasks.build` (oder `tasks.assemble`) / `tasks.unit_test` / `tasks.lint` / `tasks.e2e` | Die Befehle, die Skills anstelle von `./gradlew assembleDebug` / `testDebugUnitTest` / einem Linter ausführen; `tasks.e2e` nur bei Nicht-Android-Stacks | `"./gradlew :mobile:assembleDevDebug"` |
| `secret_paths` | Der Guard, zusätzlich zu seiner eingebauten Liste. `name/` = dieser Ordner an beliebiger Stelle in einem Pfad; alles andere ist ein Glob auf den Dateinamen | `["release_key/", "keyinfo.txt", "*.rtf"]` |
| `commit_policy` | Der Guard, die Always-on-Regel und die Flow-Skills. `user` (Standard, auch wenn leer): Der Agent staged und committet nie. `agent`: Nachdem Sie ein Gate freigegeben haben, staged der Agent die gemeldeten Dateien namentlich und führt ein einfaches `git commit` aus; Push, Amend, Merge, Cherry-pick und Revert brauchen weiterhin Ihre Zustimmung | `"agent"` |

- Ohne `apk_glob` bricht `--install` ab, wenn Debug-APKs mehrerer Varianten vorhanden sind, da die neueste auf die Produktion zeigen könnte.
- Der Guard fragt nach, bevor ein Agent diese Datei bearbeitet. Bearbeitungen über die Shell werden nicht erkannt.
- **`commit_policy`** ist optional (`install.sh --commit-policy agent` schreibt es in eine neue Konfiguration). Mit `agent` führen Sie nach der Änderung `install.sh ... --register-hooks` erneut aus: Das Einstellungsskript lässt dann `Bash(git commit *)` aus der Deny-Liste von Claude Code weg. Eine `--global`-Installation behält diese Deny-Regel immer; entfernen Sie sie dort von Hand. Der Agent committet erst nach dem von Ihnen freigegebenen Gate, pusht nie und fügt keine KI-Attribution hinzu. Unter Cursor und Codex erzwingt das nichts; dort ist es nur Regeltext. Mit `agent` verweigert der Guard das Stagen aller Dateien (`git commit -a`, `git add -A`, `-u`, `.`) und fragt Sie vor `--no-verify`, `git -c core.hooksPath=...`, `git reset --soft|--mixed <ref>` und `git branch -D`. Bei beiden Werten fragt er nach, wenn ein Shell-Befehl in `.agentic/project.json` oder in die Agent-Einstellungen schreibt (`sed -i`, `>`, `>>`, `tee`, `cp`, `mv`, `rm`), sodass der Agent seine Richtlinie nicht selbst ändern kann; das Lesen dieser Dateien löst keine Rückfrage aus.
- `stack`, `tasks.build`, `tasks.e2e`, `domain_rules` und `targets` werden in §4.6 beschrieben. `tasks.assemble` wird weiterhin als Build-Befehl gelesen.
- Kopierte Skills benennen ihre Skripte über den installierten Pfad (`.claude/skills/...`). Mit `--symlink` behalten die Dokumente den Repository-Pfad `skills/...`.

### 4.5. Projektkontext: Instruktionsdatei & Memory Bank (`/context-init`)

Ein Agent beginnt jede Session ohne Erinnerung an das Projekt. `/context-init` schreibt dieses Wissen einmalig auf, und die stets aktive Regel (§6) sorgt dafür, dass jede spätere Aufgabe es liest.

| Datei | Inhalt | Limit |
|---|---|---|
| `CLAUDE.md` / `AGENTS.md` / `GEMINI.md` | Was die App ist, harte Vorgaben (jeweils mit einem *Warum*), Repository-Aufbau, Architektur, Definition of Done, Stolperfallen | Kurz halten; wird in jeder Session geladen |
| `memory-bank/projectbrief.md` | Umfang, Ziele, maßgebliche Quelle | ≤3 KB |
| `memory-bank/productContext.md` | Warum das Projekt existiert, wie es funktionieren soll | ≤4 KB |
| `memory-bank/systemPatterns.md` | Architektur, Entscheidungen, Muster | ≤8 KB |
| `memory-bank/techContext.md` | Technologien, Setup, Einschränkungen | ≤4 KB |
| `memory-bank/activeContext.md` | Aktueller Fokus, jüngste Änderungen, offene Fragen | ≤6 KB |
| `memory-bank/progress.md` | Was funktioniert, was noch fehlt, bekannte Probleme | ≤6 KB |

Die sechs Dateien bleiben zusammen unter 30 KB, damit sie vollständig gelesen werden können. Sie enthalten den aktuellen Stand, kein Änderungsprotokoll.

Designentscheidungen (alle halten die Änderung innerhalb des Projekts):
- **Keine globalen Schreibvorgänge.** Nichts wird zu `~/.claude.json`, `~/.claude/settings.json`, `~/.claude/CLAUDE.md` oder einer globalen Gitignore hinzugefügt. „Lokal behalten“ verwendet ausschließlich `.git/info/exclude` dieses Repositorys.
- **Kein MCP-Server, kein `curl | sh`.** Code wird mit Grep/Read gelesen; Fragen zum Aufrufgraphen laufen über `cg.py` (§4.3).
- **Eine einzige Quelle für Befehle.** Die Instruktionsdatei verweist auf `tasks.*` in `.agentic/project.json` und wiederholt sie nicht.
- **Mechanische Prüfung.** `python3 skills/context-init/scripts/context.py check` schlägt fehl bei einer fehlenden oder das Budget überschreitenden Datei, bei allem, was nach Zugangsdaten aussieht (es gibt den Schlüsselnamen aus, niemals den Wert), bei absoluten Home-Pfaden, bei übrig gebliebenen Vorlagen-Platzhaltern und bei Wörtern, die mit `--forbid` übergeben werden.
- **Backups können nicht committet werden.** `context.py backup` verschiebt alte Dateien nach `<git-dir>/agentic-backup/<timestamp>/`.
- **Grenzen.** Der Secret-Scan ist eine musterbasierte Heuristik, kein Beweis. Die Dateien schreibt der Agent aus dem Code, den er gelesen hat; prüfen Sie sie daher einmal – die Prüfung kann nicht feststellen, ob eine Aussage zutrifft.

### 4.6. Stacks außer Android (iOS, Backend, Web) und mehrere Plattformen in einem Repository

Android ist der Stack, für den dieses Toolkit entwickelt wurde, und der einzige mit einem Geräte-Runner. iOS-, Backend- und Web-Code erhält die Teile, die nicht von einem Android-Gerät abhängen:

| Teil | Android | iOS / Backend / Web |
|---|---|---|
| Stets aktive Regel, Guard (Commits, Secrets, Agentenkonfiguration, globale Änderungen) | ✅ | ✅ |
| `plan-feature`, `plan-slicing`, `test-hunter`, `guard-blast`, `ship-mr`, `context-init` | ✅ | ✅ (Beispiele sind Android-geprägt) |
| `flow-task`, `flow-bug` | ✅ auf dem Gerät | ✅ mit `tasks.e2e` anstelle der Geräteschritte |
| `code-domain` | ✅ Kotlin-Referenzen | Workflow anwendbar; sprachspezifische Referenzen sind noch nicht geschrieben |
| `test-author`, `suite-runner.py`, `device.py` (Maestro, adb) | ✅ | ❌ nicht verwendet |
| iOS-Simulator-Runner (ein Gegenstück zu `suite-runner.py`) | — | ❌ nicht geschrieben; iOS wird mit `tasks.e2e` nachgewiesen (zum Beispiel XCUITest über `xcodebuild test`) |

Die Einrichtung erfolgt in `.agentic/project.json` (`install.sh --stack ios|backend|web|other` schreibt die erste Zeile):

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

- **`stack`** teilt `flow-task` / `flow-bug` mit, welche Werkzeuge zum Einsatz kommen: `android` nutzt den Geräte-Runner, jeder andere Wert (`ios`, `backend`, `web`, `other`) nutzt `tasks.*`. Leer bedeutet `android`.
- **`tasks.*`** werden über ein einziges Skript ausgeführt, unabhängig vom Build-Tool (npm, pytest, go, mvn, gradle ...):
  ```bash
  python3 skills/test-runner/scripts/run-task.py build | unit_test | lint | e2e [--target <name>] [-- <extra args>]
  ```
  Die vollständige Ausgabe landet in `.agentic/runs/<task>-<time>.log`; der Agent sieht `PASS` / `FAIL` und bei einem Fehler die letzten 40 Zeilen. Eine leer gelassene Task wird als nicht konfiguriert gemeldet (Exit-Code 2) und niemals geraten.
- **Der konfigurierte Befehl durchläuft zuerst den Guard.** Würde der Guard ihn verweigern oder nachfragen (ein Commit, ein Push, eine Secret-Datei), führt `run-task.py` ihn nicht aus (Exit-Code 3).
- **`domain_rules`** sorgt dafür, dass der Domain-Purity-Guard in jeder Sprache funktioniert: Ein Schreibvorgang in `path`, der ein aufgelistetes Modul importiert, wird abgelehnt. Ein Name passt auf ein vollständiges Modul oder auf ein Präfix vor `.` oder `/` (`express` passt nicht auf `express-validator`; `org.springframework` passt auf `org.springframework.web`).
#### Mehrere Plattformen in einem Repository (`targets`)

Ein einzelner `stack` auf oberster Ebene passt zu einem Repository mit einer Plattform. Enthält das Repository mehr (eine Android-App, eine iOS-App, einen Web-Client, einen Server), wird jede unter `targets` aufgeführt. Der Stack richtet sich dann nach dem Ordner, in dem eine Datei liegt: Für einen Web- oder Go-Fehler wird kein Maestro-Nachweis mehr verlangt, und eine Android-Änderung wird weiterhin auf dem Gerät geprüft:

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
python3 skills/test-runner/scripts/run-task.py targets                    # jedes Target, sein Stack und die geänderten Dateien, die ihm gehören
python3 skills/test-runner/scripts/run-task.py targets web/src/cart.ts    # welchem Target eine Datei gehört
python3 skills/test-runner/scripts/run-task.py unit_test --target web     # führt den Befehl dieses Targets in web/ aus
python3 skills/test-runner/scripts/run-task.py size                       # geänderte Dateien und Zeilen, die für die Größenlimits der Flows zählen
```

- **Ein Target** braucht einen `name` (Buchstaben, Ziffern, `_`, `.`, `-`) und einen `path` innerhalb des Projekts; `stack` übernimmt standardmäßig den Wert der obersten Ebene, und `tasks` hat dieselben vier Schlüssel. Der tiefste passende Ordner besitzt eine Datei, sodass ein Target auf `"."` alles Übrige auffangen kann. Ein unbrauchbarer Eintrag wird übersprungen und von `run-task.py targets` gemeldet.
- **Der Befehl eines Targets läuft im Ordner des Targets**, und sein Log ist `.agentic/runs/<target>-<task>-<time>.log`. `--target` greift nie auf die `tasks` der obersten Ebene oder auf ein anderes Target zurück: Eine leere Aufgabe wird als nicht konfiguriert gemeldet.
- **Ohne `--target`** werden wie bisher die `tasks` der obersten Ebene verwendet; dort kann also ein Befehl für das ganze Repository stehen. Ist diese Aufgabe leer und gibt es Targets, listet das Skript die Target-Namen auf, statt etwas auszuführen.
- **`flow-task` / `flow-bug`** beginnen mit `run-task.py targets`, halten die Targets fest, die ein Ticket berührt, und wenden auf jedes den Android- oder den allgemeinen Zweig an. Nach einer Datei, die keinem Target gehört, wird an Gate 1 gefragt.
- **Gemeinsamer Code (`also_verify`).** Eine Datei gehört zu genau einem Target, ein gemeinsames Modul (Kotlin Multiplatform `shared/`) läuft aber auf mehreren Plattformen. Geben Sie diesem Target `"also_verify": ["android", "ios"]`. Wenn ihm geänderte Dateien gehören, beendet `run-task.py targets` seine Zeile mit `also verify: android, ios`, und die Flow-Skills führen dann `build` und `unit_test` dieser Targets aus und melden jedes Ergebnis (eine nicht konfigurierte Aufgabe wird als "not run" gemeldet). Ein Name, der kein Target ist, wird gemeldet.
- **Dateien, die sich gemeinsam ändern (`size_groups`).** Eine String-Datei pro Sprache würde die Größenlimits von `flow-task` und `flow-bug` sprengen. Tragen Sie auf oberster Ebene ein Glob ein, zum Beispiel `"size_groups": ["app/src/main/res/values*/strings.xml", "ios/*.lproj/Localizable.strings"]`. `run-task.py size` zählt dann die Dateien, die auf dasselbe Glob passen, als eine Datei und nur die geänderten Zeilen der größten davon; `*` passt auch über Ordnergrenzen hinweg. Die Allowlist des Umfangs führt weiterhin jede Datei auf.
- **Was auf oberster Ebene bleibt:** `app_pkg`, `splash_activity` und `apk_glob` (der Geräte-Runner steuert eine Android-App pro Repository; `apk_glob` und `.maestro/` sind relativ zum Wurzelverzeichnis des Repositorys), `secret_paths` sowie `domain_rules`, die schon bisher pro Ordner galten.
- **Nicht abgedeckt.** Es gibt keinen Simulator-Runner für iOS und keinen Browser-Runner für Web: Diese werden mit dem `tasks.e2e` des Projekts nachgewiesen. Die Wahl der Werkzeuge pro Target legt der Skill-Text fest; sie ist also so verlässlich wie der Agent, der ihm folgt, und `run-task.py` selbst lehnt nur ein nicht konfiguriertes Target oder eine nicht konfigurierte Aufgabe ab. Es wird eine Android-App pro Repository angenommen. Plattformübergreifende Frameworks (Flutter, React Native, KMP) wurden nicht ausprobiert: `other` mit deren eigenen Befehlen verwenden.

- **Grenzen.** Die Import-Erkennung ist ein Zeilenmuster (`import`, `from`, `using`, `use`, `#include`, `require(`, ein bloßer Pfad in Anführungszeichen wie in einem Go-Importblock); eine Zeile, die nur einen Modulnamen in Anführungszeichen enthält, kann fälschlich markiert werden, und dynamische Importe werden nicht erkannt. Dateien wie `application.yml` oder `appsettings.json` werden nicht als Secrets behandelt, da sie in der Regel gewöhnliche Einstellungen enthalten; tragen Sie Ihre eigenen in `secret_paths` ein.

### 4.7. Andere Agenten (Cursor, Codex, ChatGPT) und ganz ohne Agent

Die Skills und die Regel sind einfaches Markdown, und jedes Skript ist Python, das nur die Standardbibliothek nutzt; daher funktioniert der Großteil des Toolkits mit jedem Assistenten. Der Guard ist der Teil, der vom Agenten abhängt: Er läuft bei Agentenaktionen nur dort, wo der Agent ihn als Hook aufruft.

| Teil | Claude Code / Antigravity | Cursor | Codex CLI | ChatGPT (Web) | Ohne Agent |
|---|---|---|---|---|---|
| Skills | ✅ `.claude/skills/`, `.agents/skills/` | ✅ `.cursor/skills/` | ✅ `.agents/skills/` | Den Text von `SKILL.md` in den Chat einfügen | Als Checklisten lesen |
| Stets aktive Regel | ✅ | ✅ `.cursor/rules/code-hygiene.mdc` (`alwaysApply: true`) | ✅ über einen Block in `AGENTS.md`, der auf die Regel verweist | In den Chat einfügen | — |
| Guard bei jeder Agentenaktion | ✅ (Claude Code: `--register-hooks`) | ❌ | ❌ | ❌ | — |
| Dateiprüfungen des Guards beim Commit (`--git-hook`) | ✅ | ✅ | ✅ | ✅ | ✅ |
| Skripte (`suite-runner.py`, `run-task.py`, `validate-flow.py`, `context.py`, `cg.py`, `device.py`, `init_worktree.py`) | ✅ | ✅ | ✅ | Sie führen sie aus | Sie führen sie aus |

**Der Guard ohne Agent.** `pre-tool-guard.py --check` wendet die Dateiregeln des Guards (Secret-Dateien, `domain_rules` und `android.*`-Importe in `/domain/`, Namen von Maestro-Flows, Koordinaten-Taps, fehlende Assertions) auf die gestagten Dateien an, gibt pro Problem eine Zeile aus und endet mit Exit-Code 1, wenn es welche findet. Es braucht weder KI noch Netzwerk:

```bash
python3 .agents/hooks/scripts/pre-tool-guard.py --check                  # staged files
python3 .agents/hooks/scripts/pre-tool-guard.py --check app/domain/*.kt  # named files, read from disk (CI)
```
Das Skript liegt im Ordner des installierten Targets: `.agents/` (agy, codex), `.claude/` oder `.cursor/`. Exit-Codes: 0 kein Problem, 1 Probleme gefunden, 2 keine Dateien angegeben außerhalb eines Git-Repositorys. Angegebene Dateien werden relativ zum Wurzelverzeichnis des Repositorys geprüft, sodass `.agentic/project.json` aus jedem Unterordner heraus gilt.

`install.sh --project <dir> --git-hook` installiert es als `.git/hooks/pre-commit`, sodass jeder Commit geprüft wird, egal wer oder was den Code geschrieben hat. `git commit --no-verify` überspringt die Prüfung einmalig. Ein bereits vorhandener `pre-commit`-Hook (Husky, das pre-commit-Framework, ein eigener) bleibt unangetastet, und der Installer gibt die Zeile aus, die Sie dort ergänzen. Der Hook wird nicht installiert, wenn `--project` ein Unterordner des Repositorys ist (führen Sie den Installer im Wurzelverzeichnis des Repositorys aus) oder wenn `core.hooksPath` außerhalb des Repositorys zeigt (der Installer gibt dann die Zeile aus, die Sie dort ergänzen). Der Guard fragt nach, bevor ein Agent einen Git-Hook schreibt oder entfernt oder `core.hooksPath` ändert.

Dasselbe Flag installiert `.git/hooks/commit-msg`. Dieser Hook entfernt KI-Urhebervermerke aus der Commit-Nachricht und lässt den Commit dann weiterlaufen (dieselben Muster wie bei `[attribution-guard]`, §2). Er läuft bei jedem Commit, auch bei `git commit -F <file>` und bei Commits von Hand oder von einem Agenten ohne Guard. Eine Nachricht prüfen Sie selbst mit `python3 .agents/hooks/scripts/pre-tool-guard.py --strip-attribution <Nachrichtendatei>`. Ein vorhandener `commit-msg`-Hook bleibt unverändert, und das Installationsskript gibt die Zeile aus, die Sie ergänzen müssen; die Einschränkungen zu Unterordnern und `core.hooksPath` sind dieselben wie bei `pre-commit`. Ohne `python3` gibt der Hook eine Warnung aus, und der Commit geht unverändert durch. `git commit --no-verify` überspringt beide Hooks.

**Grenzen.**
- Die Commit-Prüfung deckt nur Dateien ab. Die Befehlsregeln (`git push`, direktes `maestro test`, `curl | sh`, Multi-Device-Installationen) benötigen den Agenten-Hook und gelten daher nur unter Claude Code und Antigravity.
- Rückfragen, die der Guard einem Agenten stellt (Bearbeiten der Agenteneinstellungen, von `.agentic/project.json`), entfallen beim Commit; sie betreffen den Agenten, nicht den Code.
- Codex liest die Regel nur, weil `AGENTS.md` es dazu anweist; Cursor und Codex entscheiden beide selbst, wann sie einen Skill laden. Skills, die mit `AskUserQuestion` für Ihre Freigabe pausieren oder mit `/clear` eine frische Session starten (Funktionen von Claude Code), fragen dort stattdessen in einfachem Text; starten Sie einen neuen Chat, wo ein Skill `/clear` vorgibt.
- `token-usage.py` liest nur Transkripte von Claude Code und Antigravity.

---

## 5. Ausführliche Befehlsreferenz (die 11 Kern-Skills)

Nachfolgend die genauen Auslöser, Syntax, Argumente, Eingaben und Ausgaben aller 11 Skills:

### 5.1. `plan-feature` — Schlanke Anforderungen & User Stories
- **Einsatzzweck:** Beim Start eines neuen Features aus einem rohen PRD, einem Figma-Link, einem Jira-Epic oder einer vagen Anfrage.
- **Auslöser / Befehl:**
  ```bash
  /plan-feature docs/prds/checkout-discount-prd.md
  # oder
  /plan-feature "Build a biometric login option for users"
  ```
- **Eingaben:** Roher Anforderungstext, PRD-Markdown-Datei oder Benutzer-Prompt.
- **Ausgaben:** Erstellt oder aktualisiert `plans/<EPIC>/PLAN.md` mit abgeglichenen Anforderungen, in sich geschlossenen offenen Fragen (mit auf die jeweilige Persona zugeschnittenen Slack-Snippets), Anomaly-Triangle-User-Stories und technischen Risiken.

---

### 5.2. `plan-slicing` — Dreistufiger JIT-Contract & Ladder-Zerlegung
- **Einsatzzweck:** Wenn die User Stories eines Epics in parallele, reviewbare Slices ($\le 300$ Zeilen) zerlegt werden sollen, ohne dass die KI durch das gleichzeitige Scannen des gesamten Epics halluziniert.
- **Auslöser / Befehle (3 isolierte Session-Stufen — Zustand in Dateien speichern, `/clear` zwischen den Stufen):**
  ```bash
  # Stufe 1 (Lead-Session): Contract einfrieren & grobe Slices-Übersicht auflisten (NOT PLANNED), dann /clear
  /plan-slicing init ORDER-DISCOUNT

  # Stufe 2 (frische Session des Slice-Verantwortlichen): NUR den zugewiesenen Slice (z. B. slice-01) in eine Step-Gliederung (step-01..step-05) zerlegen, dann /clear
  /plan-slicing plan slice-01

  # Stufe 3 (1 frische Session pro Step): Nur den Code für step-01 scannen, Aufgaben mikroplanen, coden, verifizieren & MR ausliefern, dann /clear
  /plan-slicing step slice-01 step-01
  ```
- **Eingaben:** `plans/<EPIC>/PLAN.md`.
- **Ausgaben:** `plans/<EPIC>/CONTRACT.md` (Mock-Interfaces, DTOs) und Inline-Ausführungsleitern für die Steps in `plans/<EPIC>/PLAN.md §4` (schlanke Zwei-Datei-Architektur).

---

### 5.3. `code-domain` — Extraktion reiner Domänenlogik
- **Einsatzzweck:** Beim Herauslösen von Geschäftslogik aus überladenen ViewModels, Activities oder Legacy-Helfern in reine Kotlin-Clean-Architecture.
- **Auslöser / Befehl:**
  ```bash
  /code-domain app/src/main/java/com/app/user/UserViewModel.kt
  ```
- **Eingaben:** Kotlin-Zieldatei mit verworrener Logik und Aufrufen des Android-Frameworks.
- **Ausgaben:**
  - Bewertet die Komplexität (empfiehlt, die Extraktion bei trivialem CRUD zu überspringen).
  - Erzeugt eine lebende Domänenspezifikation: `docs/domain/<feature_name>.md` und hält an einem Freigabe-Gate an.
  - Erstellt reine Kotlin-UseCases (`ApplyDiscountUseCase.kt`), Entities und Sealed Errors ohne jegliche `android.*`-Importe.

---

### 5.4. `test-hunter` — Read-only-Fehlerdiagnose
- **Einsatzzweck:** Bei der Analyse eines Jira-Defekts, eines Crash-Logs oder eines Fehlerberichts von Benutzern, ohne Code zu ändern.
- **Auslöser / Befehl:**
  ```bash
  /test-hunter "APP-8092: ANR occurs when user submits checkout with zero quantity items"
  # oder
  /test-hunter crash-logs/anr-trace.txt
  ```
- **Eingaben:** Fehlerbeschreibung, Stacktrace oder Logcat-Ausgabe.
- **Ausgaben:** Ein strukturierter `DIAGNOSIS`-Bericht mit dem Fehlermechanismus der Grundursache, den genauen Auslösebedingungen und einer Liste der betroffenen Quelldateien. **(Ändert keine einzige Codedatei.)**

---

### 5.5. `guard-blast` — Blast Radius & Regressionsmatrix
- **Einsatzzweck:** Nach der Diagnose bei der Bugbehebung oder wenn sich PRD-/Figma-Anforderungen mitten im Sprint ändern.
- **Auslöser / Befehle:**
  ```bash
  # Modus 1: PRD-/Design-Änderung während der laufenden Umsetzung
  /guard-blast spec docs/prds/v1.md docs/prds/v2.md

  # Modus 2: Blast Radius des Bugfixes & Festlegung der Allowlist
  /guard-blast plans/APP-8092/flow-bug.md
  ```
- **Eingaben:** Diagnose von `test-hunter` oder Diff zwischen PRD-Dokumenten.
- **Ausgaben:** Strikte Allowlist editierbarer Dateien und eine priorisierte dreistufige Regressionstest-Matrix (`plans/<TICKET>/regression-plan.md`).

---

### 5.6. `test-author` — Autor & statischer Validator für Maestro-YAML-Flows
- **Einsatzzweck:** Zum Erstellen robuster, deterministischer Maestro-UI-Flows aus User Stories oder Reproduktionsschritten.
- **Auslöser / Befehl:**
  ```bash
  # Schritt 1: ACs aus PLAN.md oder flow-bug.md extrahieren und Maestro-YAML-Flows erstellen
  /test-author plans/APP-8092/flow-bug.md --domain 02-checkout

  # Schritt 2: Erstellte Flows statisch validieren (keine Koordinaten-Taps, Assertions vorhanden)
  python3 skills/test-author/scripts/validate-flow.py .maestro/APP-8092/
  ```
- **Eingaben:** Akzeptanzkriterien, Schritte zur Fehlerreproduktion oder `PLAN.md` / `flow-bug.md`.
- **Ausgaben:** Validierter Maestro-YAML-Testflow (z. B. `.maestro/APP-8092/02-checkout/ac-01-repro.yaml`), der Accessibility-ID-/Text-Selektoren verwendet.

---

### 5.7. `test-runner` — Engine zur Testausführung auf Geräten
- **Einsatzzweck:** Zum Ausführen einzelner Tests, von Reproduktions-Flows, Figma-Designprüfungen oder vollständigen Regressionstest-Suites auf einem Emulator oder physischen Gerät.
- **Aufrufmethode 1: Im Chatfenster des Agenten (Slash-Befehl & natürliche Sprache):**
  - **Slash-Befehl:**
    ```text
    # Einen einzelnen Step eines vertikalen Slices im Streaming-Terminal ausführen
    /test-runner .maestro/02-checkout/ -m step

    # Lauf zur Bugreproduktion: nur Repro-Flows, stoppt beim ersten Fehler, Live-Terminal
    /test-runner plans/APP-8092/flow-bug.md -m repro

    # Vollständiger Lauf der Regressions-Suite mit Streaming-ANSI-Monitor
    /test-runner plans/APP-8092/flow-bug.md -m regression

    # Smoke-Tests im Headless-Modus (kein externes Terminal, Ausgabe im Chat)
    /test-runner .maestro/ -m smoke --headless
    ```
  - **Prompts in natürlicher Sprache:**
    - `"run regression"` oder `"verify on device"` $\to$ startet den Regressionsmodus
    - `"test APP-8092"` oder `"verify step-03"` $\to$ startet den Step-Modus
    - `"repro bug APP-8092"` $\to$ startet den Repro-Modus
    - `"run smoke tests"` $\to$ startet den Smoke-Modus
- **Aufrufmethode 2: Direkte Ausführung über die CLI (Terminal / Shell / CI):**
  ```bash
  # Modus 'repro': nur Repro-Flows, stoppt beim ersten Fehler
  python3 skills/test-runner/scripts/suite-runner.py plans/APP-8092/flow-bug.md -m repro

  # Modus 'step': Führt einen Step eines vertikalen Slices in einem externen Streaming-Terminal aus
  python3 skills/test-runner/scripts/suite-runner.py .maestro/02-checkout/ -m step

  # Modus 'regression': Führt die vollständige Test-Suite mit State-Reset, Streaming-ANSI-Updates und Fortsetzungsmöglichkeit aus
  python3 skills/test-runner/scripts/suite-runner.py plans/APP-8092/flow-bug.md -m regression

  # Modus 'smoke': Schnelle Prüfung der als smoke getaggten Flows für Pull Requests
  python3 skills/test-runner/scripts/suite-runner.py .maestro/ -m smoke

  # Headless-Flag: Unterdrückt das externe Terminal (ideal für CI/CD oder Läufe im Hintergrund)
  python3 skills/test-runner/scripts/suite-runner.py .maestro/ -m regression --headless

  # Entkoppelter Build & Installation für parallele Agenten (Geräteisolation per Mutex-Lock)
  # Schritt 1: APK kompilieren (ohne Emulatorkontakt). Verwenden Sie `tasks.assemble` aus .agentic/project.json, wenn gesetzt.
  ./gradlew assembleDebug

  # Schritt 2: Verfügbaren Emulator automatisch reservieren, APK isoliert über ANDROID_SERIAL installieren und Tests ausführen
  python3 skills/test-runner/scripts/suite-runner.py .maestro/02-checkout/ -m step --install
  ```
- **Eingaben:** Pfad zum Testverzeichnis, Test-YAML-Datei oder Markdown-Zustandsdatei mit einer Testmatrix.
- **Ausgaben:** Live-ANSI-Streaming-Terminal, `progress.log`, Screenshots bei Fehlern (`issues/`) und eine Zusammenfassung des Token-Verbrauchs.

---

### 5.8. `flow-bug` — Orchestrator für den gesamten Bug-Lebenszyklus
- **Einsatzzweck:** Für die vollständige Behebung eines Jira-Bugs mit einem einzigen Befehl (Diagnostizieren $\to$ Beheben $\to$ Nachweisen $\to$ Berichten; den Commit erstellen Sie).
- **Auslöser / Befehle:**
  ```bash
  # Bugbehebung starten
  /flow-bug APP-8092

  # Eine unterbrochene Session fortsetzen
  /flow-bug resume APP-8092
  ```
- **Eingaben:** Jira-Ticket-ID oder Titel des Defekts.
- **Ausgaben:** Zustandsbehaftete Tracking-Datei `plans/<TICKET>/flow-bug.md`, verifizierter Code-Fix und mergebereiter Branch.

---

### 5.9. `flow-task` — Autonomer Orchestrator für eigenständige Sprint-Aufgaben
- **Einsatzzweck:** Für die Umsetzung eines isolierten Feature- oder Verbesserungstickets mitten im Sprint mit einem einzigen Befehl, ohne vorab erstellte `CONTRACT.md` (Verstehen $\to$ Bauen $\to$ Nachweisen $\to$ Berichten; den Commit erstellen Sie).
- **Auslöser / Befehle:**
  ```bash
  # Eigenständige Aufgabe starten
  /flow-task APP-105 "Add voucher selection bottom sheet"

  # Eine unterbrochene Session fortsetzen
  /flow-task resume APP-105
  ```
- **Eingaben:** Ticket-ID und kurze Beschreibung oder angehängte Spezifikationen.
- **Ausgaben:** Schlanker Tracking-Zustand in einer einzigen Datei `plans/<TICKET>/flow-task.md`, verifizierter Code-Fix bzw. verifiziertes Feature und mergebereiter Branch.

---

### 5.10. `ship-mr` — Diff-Audit & Autor der Review-Beschreibung
- **Einsatzzweck:** Nach Implementierung und Verifizierung, um den Git-Diff zu prüfen und einen Conventional Commit sowie die MR-Beschreibung zu erzeugen.
- **Auslöser / Befehl:**
  ```bash
  /ship-mr
  ```
- **Eingaben:** Gestagter Git-Diff und Testausgabe-Logs.
- **Ausgaben:** Vorgeschlagene Conventional-Commit-Nachricht (den Commit führen Sie aus) und eine Markdown-formatierte Merge-Request-Beschreibung mit eingebetteten Testnachweisen.

---

### 5.11. `context-init` — Instruktionsdatei & Memory Bank
- **Einsatzzweck:** Beim Onboarding eines Projekts in das Toolkit, wenn die Instruktionsdatei fehlt oder veraltet ist, oder um die Memory Bank zu aktualisieren.
- **Auslöser / Befehl:**
  ```bash
  /context-init            # erster Lauf: fragt einmal nach, schreibt dann beides
  /context-init update     # "update memory bank": alle sechs Dateien mit dem Code abgleichen
  python3 skills/context-init/scripts/context.py check [--forbid <word>]
  python3 skills/context-init/scripts/context.py exclude     # Dateien lokal halten (.git/info/exclude)
  ```
- **Eingaben:** Die Codebasis, `.agentic/project.json` sowie die Antworten des Benutzers zu Produktzielen und geltenden Entscheidungen.
- **Ausgaben:** `CLAUDE.md` (oder `AGENTS.md` / `GEMINI.md`), `memory-bank/*.md` (sechs Dateien) und ein `PASS` / `FAIL`-Prüfbericht. Kein Produktcode wird verändert.

---

## 6. Isolation paralleler Agenten: 2 Agenten auf 1 Mac mit 2 Emulatoren

Wenn 2 autonome KI-Agenten gleichzeitig auf einem einzigen Mac laufen (z. B. Agent A behebt Bug `PAY-101` auf `emulator-5554`, Agent B liefert Feature `PROJ-202` auf `emulator-5556`), scheitern Standardwerkzeuge auf drei fatale Arten:
1. **Kollision beim APK-Deployment:** Das standardmäßige `./gradlew installDebug` zielt auf **alle laufenden Emulatoren gleichzeitig** und beschädigt so die Testumgebungen paralleler Agenten.
2. **Erschöpfter Arbeitsspeicher auf dem Mac (OOM-Freezes):** Wenn beide Agenten Gradle mit der standardmäßigen Worker-Anzahl aufrufen (Anzahl CPU-Kerne $\times 2 = 20+$ Worker), ist der Arbeitsspeicher von macOS schnell erschöpft und der Rechner friert ein.
3. **Fehlende, per Gitignore ausgeschlossene Konfigurationen in Worktrees:** Ein normales `git worktree add` checkt nur getrackte Dateien aus und lässt wichtige Android-Dateien (`local.properties`, `keystore.properties`, `google-services.json`, `.agents/`, `.claude/`) weg – Gradle-Builds schlagen fehl und die Agent-Skills fehlen.

`agentic-sdlc` bietet eine umfassende **0-Token-Isolations-Trinität**:

### 🛡️ 1. Android-Worktree-Initialisierer ohne Token-Verbrauch (`scripts/init-worktree.sh`)
Erzeugt pro Ticket einen isolierten Workspace, ganz ohne LLM-Tokens:
```bash
./scripts/init-worktree.sh PAY-101
# oder mit einem eigenen Branch:
./scripts/init-worktree.sh PAY-101 -b feature/pay-checkout
```
`init-worktree.sh` führt `init_worktree.py` aus (Python 3.9+); `--from <ref>` (oder `--from-ref`), `--workers <N>` und `--dir <path>` werden ebenfalls akzeptiert, `-h` listet sie auf.
- **Automatische Einrichtung:** Erstellt `.worktrees/<TICKET>` und fügt `.worktrees/` zur `info/exclude` des Repositorys hinzu, sofern es noch nicht ignoriert wird. Keine getrackte Datei wird verändert. Funktioniert aus dem Haupt-Checkout, aus einem verknüpften Worktree, aus einem Submodul und in einem `--separate-git-dir`-Repository.
- **Der neue Worktree startet sauber:** Jeder angelegte Link und eine neu erstellte `gradle.properties` werden in `info/exclude` eingetragen (als `/memory-bank`, `/.claude`, ...). Diese Datei teilen sich alle Worktrees; ein nicht getracktes, nicht ignoriertes `.claude/` oder `.cursor/` im Haupt-Checkout verschwindet daher ebenfalls aus `git status`. Committen Sie einen solchen Ordner mit `git add -f`.
- **Getrackte Dateien bleiben unverändert:** Eine Datei oder ein Ordner, den Git bereits trackt (zum Beispiel eine committete `google-services.json`), bleibt erhalten und wird nicht durch einen Link ersetzt.
- **Automatische Symlinks für wichtige Android- & Agent-Dateien:**
  - `local.properties` (enthält den erforderlichen Android-SDK-Pfad `sdk.dir`).
  - `keystore.properties`, `secrets.properties` (Signierkonfigurationen).
  - `google-services.json` (im Stammverzeichnis und in allen Submodulen).
  - `.agents/`, `.claude/` und `.cursor/` (repliziert alle 11 Skills, Regeln und Pre-Tool-Guard-Hooks in den Worktree), außerdem `.agentic/` sowie eine nur lokal vorhandene (nicht getrackte) Instruktionsdatei und `memory-bank/`.
- **RAM-Schutz:** Schreibt `org.gradle.workers.max=2` in `.worktrees/<TICKET>/gradle.properties`, damit parallele Gradle-Daemons schlank bleiben und den Systemspeicher nicht erschöpfen. Ist `gradle.properties` getrackt, bleibt die Datei unverändert; übergeben Sie stattdessen `--max-workers=2` an `./gradlew`.

### 🔒 2. Entkoppelter Build & Installation per Mutex-Gerätesperre (`suite-runner.py --install`)
Eliminiert Installationsbefehle ohne festgelegtes Ziel:
- **Build-Phase (kein Gerätezugriff):** `./gradlew assembleDebug` oder `tasks.assemble` aus `.agentic/project.json` (erzeugt nur das APK-Artefakt). Bei mehreren Flavors setzen Sie `apk_glob`, damit `--install` die gewünschte Variante wählt.
- **Isolierte Installationsphase:** Führen Sie `suite-runner.py` mit `--install` aus:
  ```bash
  python3 skills/test-runner/scripts/suite-runner.py .maestro/PAY-101/ -m step --install
  ```
  `suite-runner.py` erledigt automatisch Folgendes:
  1. Prüft die aktiven Emulatoren und **setzt eine Mutex-Sperre (`<tmp>/android_device_locks_<uid>/<id>.lock`, pro Benutzer)** auf einen freien **Emulator** (ein physisches Telefon wird nie automatisch ausgewählt — übergeben Sie `--device <serial>` explizit).
  2. Setzt `ANDROID_SERIAL=<locked_device_id>`.
  3. Installiert die APK ausschließlich auf diesem Gerät (`adb -s <locked_device_id> install -r -t [-d on emulators] ...`).
  4. Führt die Maestro-Testflows vollständig isoliert auf dem gesperrten Emulator aus.

### ⚡ 3. Mechanisches Pre-Tool-Gate gegen Kollisionen (`pre-tool-guard.py`)
Versucht ein Agent, `./gradlew ... install...` ohne Angabe von `ANDROID_SERIAL` auszuführen, während 2 oder mehr Geräte aktiv sind:
- Der mechanische Guard `pre-tool-guard.py` fängt den Befehl ab und **verweigert ihn, bevor er ausgeführt wird**.
- Er leitet den Agenten zum entkoppelten Build (`./gradlew assembleDebug`) und zur isolierten Installation (`suite-runner.py --install`) an.

---

## 7. Verzeichnisstruktur des Repositorys

```text
agentic-sdlc/
├── OVERVIEW.md                   # Architektonische Fallstudien & Begründung (Englisch)
├── OVERVIEW_VI.md                # Architektonische Fallstudien & Begründung (Vietnamesisch)
├── OVERVIEW_ZH.md / OVERVIEW_JA.md / OVERVIEW_KO.md / OVERVIEW_FR.md / OVERVIEW_DE.md  # Architektonische Fallstudien & Begründung (Chinesisch, Japanisch, Koreanisch, Französisch, Deutsch)
├── README.md                     # Benutzerhandbuch & Synergie-Pipelines (Englisch)
├── README_VI.md                  # Benutzerhandbuch & Synergie-Pipelines (Vietnamesisch)
├── README_ZH.md / README_JA.md / README_KO.md / README_FR.md / README_DE.md  # Benutzerhandbuch (Chinesisch, Japanisch, Koreanisch, Französisch, Deutsch)
├── install.sh                    # 1-Klick-Installer für Antigravity, Claude Code, Cursor und Codex
├── scripts/
│   ├── init-worktree.sh          # Führt init_worktree.py aus (für den alten Befehl beibehalten)
│   ├── init_worktree.py          # Plattformübergreifender Worktree-Initialisierer in Python
│   └── register-claude-hooks.py  # Führt Guard-Hook + Secret-Deny-List in eine settings.json von Claude Code zusammen (idempotent, mit Backup)
├── tests/
│   ├── test_pre_tool_guard.py    # Unit-Tests für den Guard-Hook und das Zusammenführen der Einstellungen (python3 -m unittest discover tests)
│   ├── test_codegraph.py         # Unit-Tests für den CodeGraph-Wrapper und seine Guard-Regel
│   ├── test_commit_policy.py     # Unit-Tests für die Richtlinie „keine Commits / keine Attribution“
│   ├── test_project_config.py    # Unit-Tests für .agentic/project.json, installierte Pfade und den Worktree-Initialisierer
│   ├── test_context.py           # Unit-Tests für den Kontextprüfer und die Guards für Agentenkonfiguration / globale Änderungen
│   ├── test_stacks.py            # Unit-Tests für Nicht-Android-Stacks: Secrets, domain_rules, run-task.py
│   ├── test_no_agent.py          # Unit-Tests für pre-tool-guard.py --check, den Pre-Commit-Hook und die Cursor- / Codex-Targets
│   ├── test_guard_fixes.py       # Fehlalarme und Lücken des Guards, ungewöhnliche Payloads, das Zusammenführen der Einstellungen
│   ├── test_install_fixes.py     # Grenzen von --git-hook im Installer, globale Pfade, der Worktree-Initialisierer
│   └── test_script_fixes.py      # Gerätesperre, Unterbrechungen, Fortsetzen, Schwärzung (suite-runner), run-task, context, validate-flow
├── hooks/
│   ├── hooks.json                # PreToolUse-Hook-Konfiguration für Antigravity
│   ├── claude-settings.snippet.json  # Derselbe Hook + Deny-List im settings.json-Schema von Claude Code
│   └── scripts/
│       └── pre-tool-guard.py     # Mechanischer Guard, unter 0,1 s (Domain-Reinheit, Maestro-YAML, CLI- & Multi-Device-Sicherheit); --check wendet die Dateiregeln ohne Agent an
├── templates/
│   └── project.example.json      # Ausgangspunkt für .agentic/project.json
├── rules/
│   └── code-hygiene.md           # Stets aktive Regel: Erst denken + Lean SOLID + Why-only Docs + YAGNI + Secrets, Git-Hoheit, Projektgedächtnis
└── skills/
    ├── plan-feature/             # Schlanker Normalisierer für PRDs & Anforderungen in einer Datei
    ├── plan-slicing/             # Planer für vertikale Slices & technische Contracts
    ├── code-domain/              # Extraktor für Domänenlogik nach Clean Architecture
    ├── test-hunter/              # Read-only-Ermittler für Grundursachen
    ├── guard-blast/              # Blast-Radius- & Regressions-Guard
    │   └── scripts/cg.py         # CodeGraph-Wrapper (nur Namen und Zeilennummern)
    ├── test-author/              # Generator & Validator für Maestro-YAML-Testflows
    ├── test-runner/              # Testrunner & Monitor für große Testmengen auf Geräten
    │   └── scripts/run-task.py   # Führt tasks.build / unit_test / lint / e2e für jeden Stack aus, Ausgabe wird in einem Log gespeichert
    ├── flow-bug/                 # Orchestrator für den gesamten Bug-Lebenszyklus
    ├── flow-task/                # Orchestrator für eigenständige Sprint-Aufgaben (ohne CONTRACT.md)
    ├── ship-mr/                  # Diff-Auditor & Autor von Merge-Request-Beschreibungen
    └── context-init/             # Schreibt Instruktionsdatei & Memory Bank
        └── scripts/context.py    # check / exclude / backup (nur Projektdateien)
```
