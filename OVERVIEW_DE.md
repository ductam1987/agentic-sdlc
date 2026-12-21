# Architekturüberblick & Fallstudien: Agentic SDLC (`agentic-sdlc`)

> 🌐 **Sprache:** [English](./OVERVIEW.md) | [Tiếng Việt](./OVERVIEW_VI.md) | [简体中文](./OVERVIEW_ZH.md) | [日本語](./OVERVIEW_JA.md) | [한국어](./OVERVIEW_KO.md) | [Français](./OVERVIEW_FR.md) | **Deutsch**  
> 📖 **README:** [English](./README.md) | [Tiếng Việt](./README_VI.md) | [简体中文](./README_ZH.md) | [日本語](./README_JA.md) | [한국어](./README_KO.md) | [Français](./README_FR.md) | [Deutsch](./README_DE.md)

## 1. Einführung

Seit sich KI-Coding-Assistenten von einfacher Codevervollständigung zu autonomen, mehrstufig arbeitenden Agenten entwickelt haben, stoßen Mobile-Engineering-Teams auf ganz eigene Reibungspunkte im Betrieb. Ohne spezialisierte Domänenregeln tun sich Large Language Models (LLMs) schwer mit den Feinheiten des mobilen Lebenszyklus, erzeugen spekulative Abstraktionen, refaktorieren versehentlich benachbarte Dateien und liefern unverifizierte Patches aus.

Um maximale Pragmatik zu erreichen und den Overhead von Tool-Calls zu vermeiden, trennt dieses Repository **stets aktive Coding-Leitplanken (Regeln)**, **mechanische Prüfungen ohne Token-Verbrauch (Hooks)** und **aufgabenspezifische Workflows (Skills)**:

- **1 stets aktive Kernregel (`rules/code-hygiene.md`)**: Erzwingt Lean-SOLID-Design (vor dem Coden), Intent-Only-Dokumentation (während des Codens) und YAGNI-Vereinfachung (nach dem Coden) für jede Codezeile, ohne dass ein manueller Aufruf nötig ist.
- **1 Zero-Token-PreToolUse-Hook (`hooks/hooks.json` & `hooks/scripts/pre-tool-guard.py`)**: Läuft in unter 0,1 s vor Dateischreibvorgängen oder Shell-Befehlen und blockiert mechanisch `import android.*` in `/domain/`, ungültige Maestro-YAML-Flows (`point:`-Taps oder fehlende Assertions) sowie rohe `maestro test`-Befehle, die Tokens verschwenden.
- **11 spezialisierte Agent-Skills (`skills/`)**, gegliedert nach SDLC-Phase:
  - **`plan-*`**: Normalisierung von Anforderungen & architektonisches Slicing (`plan-feature`, `plan-slicing`).
  - **`code-*`**: Extraktion reiner Domänenlogik (`code-domain`).
  - **`guard-*`**: Eindämmung des Blast Radius & Sicherheits-Allowlists (`guard-blast`).
  - **`test-*`**: Fehleruntersuchung, Testerstellung & Ausführung auf dem Gerät (`test-hunter`, `test-author`, `test-runner`).
  - **`flow-*`**: Orchestrierung mehrerer Skills im geschlossenen Regelkreis (`flow-bug`, `flow-task`).
  - **`ship-*`**: Diff-Audit & Auslieferung in die Produktion (`ship-mr`).
  - **`context-*`**: Projekt-Instruktionsdatei & Memory Bank mit Größenbudget (`context-init`).

---

## 2. Warum Code-Hygiene eine stets aktive Regel ist (und nicht 3 separate Skills)

### `rules/code-hygiene.md` — Lean SOLID · Why-Only Docs · YAGNI Simplify
- **Problem aus der Praxis:** Frühere Iterationen teilten Codequalität auf drei separate Skills auf (`code-solid`, `code-doc`, `code-simplify`). Im Alltag riefen Entwickler selten drei separate Slash-Befehle auf, nur um sauberen Code zu schreiben, und Orchestratoren verschwendeten mehrere `read_file`-Tool-Calls, um dünne Checklisten zu laden.
- **Warum daraus eine einzige Regel wurde:** Codequalität ist eine **Invariante**, kein optionaler Workflow-Schritt. Jede Codezeile, die der Agent schreibt, muss standardmäßig Lean SOLID, aussagekräftige Kommentare und YAGNI-Entschlackung einhalten.
- **Konkrete Lösung & Nutzen:** Fasst alle drei Phasen in einer einzigen stets aktiven Regel (`rules/code-hygiene.md`) zusammen:
  1. **Vor dem Coden (Lean SOLID):** Hinterfragt unnötige Abstraktionen (*„Hat dieses Interface tatsächlich 2+ Implementierungen?“*).
  2. **Während des Codens (Why-Only Docs):** Untersagt Kommentare, die nur die Syntax nacherzählen; verlangt, dass jede Kausalaussage in Kommentaren anhand der tatsächlichen Codezeilen überprüft wird.
  3. **Nach dem Coden (YAGNI Simplify):** Glättet tiefe Verschachtelungen mit Guard Clauses, entfernt Debug-Logs (`Log.d`) und verbietet, die Sichtbarkeit nur für Tests auf `public` zu erweitern.

---

## 3. Ausführliche Fallstudien: Die Kern-Skills

### 3.1. `plan-feature` — Mehrdeutige Spezifikationen bändigen
- **Problem aus der Praxis:** Produktanforderungen kommen verstreut über Jira-Tickets, Figma-Designdateien und Slack-Diskussionen an. Wird ein KI-Agent gebeten, „dieses Feature zu implementieren“, beginnt er oft sofort auf Basis ungeprüfter Annahmen mit dem Coden oder erzeugt 4–5 zersplitterte Planungsdokumente, die das Team kognitiv ermüden.
- **Warum der Skill entstand:** Um eine schlanke Planungsarchitektur mit nur einer Datei (`plans/<EPIC>/PLAN.md`) zu erzwingen.
- **Konkrete Lösung & Nutzen:** Gleicht widersprüchliche Quellen von vornherein ab, dokumentiert explizite, in sich geschlossene offene Fragen mit Slack-Snippets zum Kopieren und Einfügen, überführt User Stories in standardisierte Anomaly-Triangle-Akzeptanzkriterien und katalogisiert technische Risiken, bevor auch nur eine Zeile Code entsteht.

### 3.2. `plan-slicing` — Monolithische PRs & Planungshalluzinationen beseitigen (3-Tier JIT Slicing)
- **Problem aus der Praxis:** Große Epics, die einer KI übergeben werden, scheitern auf zwei Arten: (1) Es entstehen riesige, nicht mehr reviewbare PRs mit mehreren Tausend Zeilen, oder (2) die KI soll die gesamte Codebasis scannen und alle 20+ Steps vorab in einer einzigen Session bis ins Detail planen, was die Aufmerksamkeit verwässert und zu schweren Halluzinationen führt.
- **Warum der Skill entstand:** Um komplexe Features mithilfe von **dreistufiger Just-In-Time-(JIT-)Planung** über isolierte Sessions hinweg in unabhängige vertikale Slices zu zerlegen (`init <EPIC>` $\to$ `plan <slice-id>` $\to$ `step <slice-id> <step-id>`).
- **Konkrete Lösung & Nutzen:**
  1. **Stufe 1 (`init <EPIC>` — Lead-Session):** Erzeugt einen eingefrorenen `CONTRACT.md` (gemeinsame Interfaces/Mocks) und eine grobe Slices-Übersichtstabelle in `PLAN.md §4` (`NOT PLANNED`) und leert anschließend den Kontext (`/clear`).
  2. **Stufe 2 (`plan <slice-id>` — Session des Slice-Verantwortlichen):** Wer einen Slice übernimmt, öffnet eine frische Session, um *nur diesen Slice* in eine Gliederung aus 3–5 Steps zu zerlegen (`step-01..step-05`: nur Ziel + AC), und leert anschließend den Kontext (`/clear`).
  3. **Stufe 3 (`step <slice-id> <step-id>` — 1 Step = 1 frische Session = 1 MR):** Jeder Step läuft in einer eigenen, sauberen Session, die die Codebasis just-in-time scannt, um nur diesen Step mikrozuplanen und zu coden ($\le 300$ Zeilen pro MR).

### 3.3. `code-domain` — Geschäftsregeln aus Legacy-Code herauslösen
- **Problem aus der Praxis:** Legacy-Android-Codebasen enthalten häufig „God Activities“ mit über 1.500 Zeilen oder aufgeblähte ViewModels, in denen Datenbankabfragen, Aufrufe des Android SDK (`Context`, `SharedPreferences`) und zentrale Domänenberechnungen ineinander verwoben sind. Sollen KI-Agenten solchen Code ändern oder refaktorieren, halluzinieren sie oft nicht existierende Android-APIs, interpretieren Zustände des Android-Lebenszyklus falsch oder führen subtile Regressionen ein.
- **Warum der Skill entstand:** Ursprünglich konzipiert, um **reine Geschäftsregeln aus der Legacy-Android-Architektur in eine reine Kotlin-Domänenschicht herauszulösen** – mit dem Wissen, wann diese Schicht bei einfachem CRUD ganz entfallen kann.
- **Konkrete Lösung & Weiterentwicklung:** Extrahiert die Logik nach einem expliziten menschlichen Freigabe-Gate in reine Kotlin-Entities, UseCases und Sealed-Class-Errors ohne jegliche Abhängigkeit vom Android-Framework. Der Skill bildet das architektonische Rückgrat der Pipeline: Er liefert saubere Contracts für `plan-slicing`, deterministische Grenzen für `guard-blast` und explizite Szenarien für `test-author`.

### 3.4. `test-hunter` — Disziplinierte Read-only-Fehleruntersuchung
- **Problem aus der Praxis:** Bei einem Fehlerbericht oder Stacktrace beginnen die meisten KI-Agenten sofort, Dateien auf Basis oberflächlicher Vermutungen zu ändern. Dieses Bearbeiten nach dem Trial-and-Error-Prinzip verschmutzt die Git-Historie und führt neue Bugs ein.
- **Warum der Skill entstand:** Um eine strikte Trennung zwischen *Diagnose* und *Implementierung* durchzusetzen.
- **Konkrete Lösung & Nutzen:** Ein strikt read-only arbeitender Untersuchungsagent. Er analysiert Jira-Tickets, Stacktraces, Logs und den Codefluss, ohne eine einzige Datei anzufassen, und erstellt einen formalen `DIAGNOSIS`-Bericht, der den Mechanismus der Grundursache, die Auslösebedingungen und die betroffenen Dateien benennt.

### 3.5. `guard-blast` — Kontrolle des Blast Radius & Vermeidung von Regressionen
- **Problem aus der Praxis:** Beim Beheben eines Defekts oder beim Anpassen an eine PRD-Änderung mitten im Sprint ändern Agenten oft benachbarte Module, die nie angefasst werden sollten, und verursachen so stille Regressionen in der gesamten Anwendung.
- **Warum der Skill entstand:** Um Scope Creep zu verhindern und einen deterministischen Sicherheitsbereich um Änderungen zu ziehen.
- **Konkrete Lösung & Nutzen:** Arbeitet in zwei Modi:
  - *Modus 1 (Spezifikations-/Design-Änderung):* Analysiert Änderungen zwischen Anforderungsversionen und überprüft bereits abgeschlossene Arbeit erneut.
  - *Modus 2 (Blast Radius eines Bugfixes):* Legt eine strikte **Allowlist** editierbarer Dateien fest (Änderungen an anderer Stelle sind verboten) und leitet eine aussagekräftige Regressionstest-Matrix auf Basis tatsächlicher Risikostufen ab (Stufe 1 Direkt $\to$ Stufe 3 System).

### 3.6. `test-author` — Deterministische Erstellung von Maestro-Tests
- **Problem aus der Praxis:** End-to-End-Tests für Mobile-Apps von Hand zu schreiben ist langsam, und rohe, von KI generierte Tests scheitern häufig an hartcodierten Tap-Koordinaten, fehlenden Accessibility-Selektoren oder fragilen Wartezeiten (`sleep`).
- **Warum der Skill entstand:** Um aus PRD-Akzeptanzkriterien oder Schritten zur Fehlerreproduktion robuste, deterministische Maestro-UI-Testflows zu erzeugen.
- **Konkrete Lösung & Nutzen:** Erzwingt semantische Domänenverzeichnisse (z. B. `01-order-list/`), eine standardisierte Benennung (`ac-01-display-all-orders.yaml`) und robuste Selektor-Hierarchien (Accessibility-IDs und Text haben Vorrang vor Koordinaten) und validiert die Flows statisch über `validate-flow.py`.

### 3.7. `test-runner` — Geräteautomatisierung für große Testmengen & Echtzeit-Feedback
- **Problem aus der Praxis:** Echte mobile Regressions-Suites umfassen Hunderte von Tests (~270 Einträge). Sie über sequenzielle LLM-Tool-Calls auszuführen, verbrennt Hunderttausende Tokens, und Hintergrundläufe ohne Live-Ausgabe im Terminal lassen Entwickler rätseln, ob Tests hängen.
- **Warum der Skill entstand:** Um einen einheitlichen nativen Runner (`suite-runner.py`) bereitzustellen – ohne LLM-Token-Verbrauch, mit Modus-Presets und visuellem Live-Feedback.
- **Konkrete Lösung & Nutzen:** Führt 4 schlanke Presets ein (`-m repro`, `step`, `regression`, `smoke`), streamt ANSI-Updates in Echtzeit direkt in ein externes Terminal, erfasst bei Fehlern automatisch Screenshots/UI-Hierarchien, misst Figma-dp-Werte/-Farben über `device.py` und erfasst den KI-Token-Verbrauch über `token-usage.py`.

### 3.8. `flow-bug` — Orchestrator für den Bug-Lebenszyklus im geschlossenen Regelkreis
- **Problem aus der Praxis:** Der klassische Bugfixing-Prozess ist zersplittert: Ein Entwickler diagnostiziert in einem Tool, testet auf einem Gerät, schreibt Code in einer IDE, führt manuelle Prüfungen durch und verfasst eine PR-Beschreibung. Zwischen diesen manuellen Schritten geht immer wieder Kontext verloren.
- **Warum der Skill entstand:** Ein Orchestrator mit einem einzigen Befehl, der den gesamten Bug-Lebenszyklus automatisiert (Verstehen $\to$ Beheben $\to$ Nachweisen $\to$ Berichten; den Commit erstellen Sie).
- **Konkrete Lösung & Nutzen:** Verkettet 5 Skills (`test-hunter` $\to$ `guard-blast` $\to$ `test-author` $\to$ `test-runner` $\to$ `ship-mr`) unter der stets aktiven Regel `code-hygiene` zu einem zustandsbehafteten, fortsetzbaren Workflow (`plans/<TICKET>/flow-bug.md`) und fordert ein menschliches Review nur an 3 kritischen Gates an.

### 3.9. `ship-mr` — Gründliches Audit von Merge Requests & Bündelung der Nachweise
- **Problem aus der Praxis:** Entwickler und KI-Agenten verfassen oft vage PR-Beschreibungen (z. B. „Fix ticket 123“), ohne Git-Diffs gegen die Ticket-Anforderungen zu prüfen – das führt zu langsamen Reviews und unbelegten Aussagen.
- **Warum der Skill entstand:** Um sicherzustellen, dass jeder Merge Request vor dem Einreichen gründlich geprüft und durch konkrete Testnachweise belegt ist.
- **Konkrete Lösung & Nutzen:** Prüft den Git-Diff des Working Tree (≤300 Zeilen), verifiziert Kausalaussagen in Kommentaren/Commits anhand des untersuchten Codes, prüft Testabdeckung und Einhaltung der Allowlist und entwirft Conventional-Commit-Nachrichten (den Commit erstellen Sie) samt strukturierter MR-Dokumentation.

---

## 4. Die synergetische Weiterentwicklung

Auch wenn jede Komponente ursprünglich entwickelt wurde, um einen einzelnen Engpass zu beseitigen, zeigte sich ihre eigentliche Stärke erst, als sie miteinander verbunden wurden:
- `code-hygiene` wirkt als stets aktives Gewissen, das jeden Diff schlank, selbstdokumentierend und frei von spekulativem Ballast hält.
- Sobald Geschäftsregeln über `code-domain` in reine Kotlin-UseCases herausgelöst sind, berechnet `guard-blast` Blast Radien ohne Streuverluste, `plan-slicing` definiert saubere Mock-Contracts, und `test-author` + `test-runner` verifizieren das Verhalten auf dem Gerät ganz ohne Token-Verschwendung.
