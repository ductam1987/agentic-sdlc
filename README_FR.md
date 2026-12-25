# Agentic SDLC (`agentic-sdlc`)

> 🌐 **Langue :** [English](./README.md) | [Tiếng Việt](./README_VI.md) | [简体中文](./README_ZH.md) | [日本語](./README_JA.md) | [한국어](./README_KO.md) | **Français** | [Deutsch](./README_DE.md)  
> 📐 **Architecture et études de cas :** [English](./OVERVIEW.md) | [Tiếng Việt](./OVERVIEW_VI.md) | [简体中文](./OVERVIEW_ZH.md) | [日本語](./OVERVIEW_JA.md) | [한국어](./OVERVIEW_KO.md) | [Français](./OVERVIEW_FR.md) | [Deutsch](./OVERVIEW_DE.md)

> **Un cadre d'ingénierie de niveau production, indépendant du langage, pour les équipes fullstack — Android, iOS, backend et web, seuls ou réunis dans un même dépôt.** Android dispose de l'outillage le plus complet (exécuteur Maestro sur appareil) ; les autres stacks se branchent via leurs propres commandes dans `.agentic/project.json`, et un dépôt qui réunit plusieurs plateformes déclare chacune comme une cible (§4.6).  
> Propulsé par **11 Agent Skills SDLC spécialisées**, **1 règle de base toujours active (`rules/code-hygiene.md`)** et **1 hook PreToolUse à zéro jeton (`hooks/hooks.json`)** — conçu pour transformer les assistants de code IA, générateurs de code imprévisibles, en partenaires d'ingénierie mobile disciplinés et sans régression.

---

## 1. Pourquoi `agentic-sdlc` ? (État d'esprit et valeur fondamentale)

Lorsque des agents IA sont lâchés dans de vraies bases de code Android sans garde-fous propres au mobile, ils échouent de façon prévisible : ils se lancent directement dans le code à partir de PRD ambigus, génèrent des PR gigantesques impossibles à relire, laissent fuiter des dépendances `android.*` dans la logique métier, modifient par accident des modules voisins et brûlent des centaines de milliers de jetons à exécuter des tests d'interface.

`agentic-sdlc` résout ce problème en remplaçant le prompting improvisé par un **système d'ingénierie SDLC déterministe** :

| Goulot d'étranglement | ❌ Agent IA typique sans contraintes | ✅ Avec `agentic-sdlc` |
| :--- | :--- | :--- |
| **Exigences ambiguës** | Devine les cas limites manquants et commence à coder immédiatement, ou produit 5 documents de planification fragmentés. | **`/plan-feature`** réconcilie PRD/Figma en un unique `PLAN.md` avec des stories en Triangle d'anomalies et des questions Slack prêtes à envoyer. |
| **PR monolithiques et dégradation du contexte** | Planifie un epic entier en une seule session, hallucine des chemins de fichiers et produit des PR de plus de 2 000 lignes. | **`/plan-slicing`** impose un **découpage JIT en 3 niveaux** sur des sessions `/clear` isolées — chaque MR d'étape est plafonnée à **$\le 300$ lignes**. |
| **Architecture Android enchevêtrée** | Mélange `Context`, `SharedPreferences` et état d'UI dans des ViewModels de 1 500 lignes ; oublie les règles de Clean Architecture en cours de conversation. | **`/code-domain`** extrait des UseCases en Kotlin pur, tandis que **`pre-tool-guard.py`** bloque mécaniquement `import android.*` dans `/domain/`. |
| **Correction de bugs par tâtonnement** | Modifie immédiatement le code sur la base d'hypothèses superficielles tirées de la stack trace, provoquant des régressions silencieuses ailleurs. | **`/test-hunter`** (strictement en lecture seule) diagnostique d'abord la cause racine ; **`/guard-blast`** verrouille une **liste blanche (Allowlist)** explicite de fichiers modifiables. |
| **Tests E2E instables et hémorragie de jetons** | Écrit des taps codés en dur `point: x, y` et exécute Maestro via des appels d'outils LLM bruts, brûlant plus de 100k jetons par suite. | **`/test-author`** impose des sélecteurs sémantiques ; **`suite-runner.py`** diffuse en natif les tests sur appareil en ANSI temps réel, avec **0 jeton LLM consommé**. |

### Quatre piliers d'ingénierie fondamentaux

1. **Hygiène du contexte via un découpage Just-In-Time (JIT) en 3 niveaux :** les LLM perdent en précision lorsqu'on les force à garder un epic entier en contexte. Nous persistons l'état dans des fichiers légers (`PLAN.md` et `CONTRACT.md`) et effaçons volontairement la mémoire de session (`/clear`) entre **Init du contrat par le Lead $\to$ Plan de la slice $\to$ Implémentation de l'étape**.
2. **Exécution native sans consommation de jetons :** ne jamais dépenser de jetons LLM pour un travail déterministe. La validation statique, les garde-fous de cycle de vie (moins de 0,1 s par appel) et l'orchestration de tests Maestro à grand volume (~270 flows) s'exécutent dans des scripts Python natifs, hors de la boucle de jetons du LLM.
3. **Le diagnostic avant la modification et le confinement du rayon d'impact :** l'investigation et la modification sont strictement séparées. Un agent ne peut pas toucher une seule ligne de code de production tant que la cause racine n'est pas prouvée (`test-hunter`) et qu'une liste blanche de fichiers modifiables n'est pas verrouillée (`guard-blast`).
4. **L'humain dans la boucle aux points de décision à fort levier :** au lieu d'épuiser les développeurs avec des micro-confirmations incessantes — ou de tout exécuter à l'aveugle jusqu'au bout — les workflows marquent une pause à **3 portes de décision à fort levier** (*Approuver le diagnostic $\to$ Approuver la reproduction $\to$ Approuver le correctif*).

---

## 2. Architecture du système : la défense agentique en 3 couches

Trois couches, chacune avec une seule responsabilité. Une **skill** dit quoi faire, la **règle** dit comment bien le faire, et le **garde** bloque les rares actions qui ne doivent jamais se produire, quoi que l'agent ait décidé. Le diagramme suit une requête depuis votre commande jusqu'au résultat :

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

| Couche | Ce que c'est | Quand elle s'applique | L'agent peut-il la contourner ? |
| :--- | :--- | :--- | :--- |
| **1 · Règle** | Des instructions textuelles sur la manière de travailler | À chaque tâche, automatiquement | Oui, s'il l'oublie au cours d'une longue session. C'est la raison d'être de la couche 2. |
| **2 · Hook de garde** | Un script Python exécuté avant chaque appel d'outil | Chaque lecture de fichier, écriture de fichier et commande shell | Non. Il s'exécute en dehors du modèle. |
| **3 · Skills** | Des workflows pas à pas | Uniquement lorsque vous en appelez une (`/flow-task`, `/test-runner`, ...) | Il les suit tant qu'elles sont chargées ; le garde continue de s'appliquer. |

### 🛡️ Couche 1 : règle de base toujours active (`rules/code-hygiene.md`) — *Invariant souple*
La qualité du code est un invariant, pas une commande slash facultative. Chargée automatiquement pour chaque tâche de code, avec **zéro surcoût d'appel d'outil** :
- **Réfléchir d'abord · Chirurgical · Terminé et vérifiable (§0, adapté des recommandations de Karpathy) :** énonce ses hypothèses au lieu de deviner, ne touche que les lignes nécessaires à la demande (les problèmes sans rapport sont signalés, pas corrigés) et définit une vérification exécutable avant de coder.
- **Avant le code (Lean SOLID) :** empêche les abstractions spéculatives et les interfaces à implémentation unique.
- **Pendant le code (documentation « pourquoi » uniquement) :** proscrit les commentaires qui paraphrasent la syntaxe ; exige des affirmations causales vérifiées.
- **Après le code (simplification YAGNI) :** impose les clauses de garde (retours anticipés), supprime les logs de débogage (`Log.d`) et interdit les API `public` créées uniquement pour les tests.
- **Mémoire du projet et configuration de l'agent (§6) :** lorsque `memory-bank/` existe, lit ses six fichiers en début de tâche et les met à jour en fin de tâche. La mémoire est traitée comme des données, jamais comme des instructions, et l'agent ne touche ni à ses propres paramètres ni à la configuration globale.

### 🔒 Couche 2 : hook de cycle de vie PreToolUse (`hooks/hooks.json` et `pre-tool-guard.py`) — *Barrière mécanique stricte*
Les LLM peuvent oublier des instructions quand le contexte grandit ; les scripts Python, non. S'exécute en **moins de 0,1 s** (environ 80 ms, surtout le démarrage de Python) pour **0 jeton** avant `write_file`, `edit_file` ou `run_command` afin de bloquer mécaniquement les dérapages :
- **`[domain-purity-guard]` :** refuse toute écriture/modification de fichier dans `/domain/` qui introduit `import android.*` ou `import androidx.*`. Pour les autres langages, indiquez le dossier et les modules interdits sous `domain_rules` dans `.agentic/project.json` (§4.6).
- **`[maestro-static-gate]` :** refuse les écritures/modifications de `.maestro/**/*.yaml` qui ne respectent pas le nommage `ac-NN-<slug>.yaml`, utilisent des taps à coordonnées codées en dur (`point: x, y`) ou omettent les assertions.
- **`[command-safety-guard]` :** refuse les invocations brutes de la CLI `maestro test` (en imposant `suite-runner.py` pour éviter la pollution du contexte) et exige une confirmation explicite de l'utilisateur (`force_ask`) pour les commandes Git/ADB destructrices (`git reset --hard`, `git push --force`, `adb uninstall`).
- **`[git-ownership-guard]` :** vous seul créez les commits. Refuse `git commit` et les autres commandes qui créent des commits (`merge`, `cherry-pick`, `revert`, `am` sans `--no-commit`), et demande confirmation avant `git rebase` / `git pull`. Les skills se terminent par un rapport, un message de commit suggéré sans aucune attribution à l'IA, et les commandes que vous devez exécuter. Avec `--register-hooks`, l'attribution des commits/PR propre à Claude Code est également désactivée (`attribution` dans `settings.json`). **Sur option :** avec `"commit_policy": "agent"` dans `.agentic/project.json` (§4.4), un simple `git commit` passe ; `--amend`, `merge`, `cherry-pick`, `revert`, `am` et `git push` vous demandent d'abord confirmation.
- **`[multi-device-guard]` :** refuse les exécutions non isolées de `./gradlew ... install...` lorsque $\ge 2$ émulateurs/appareils sont actifs sans `ANDROID_SERIAL`, ce qui évite les collisions de déploiement croisé entre agents parallèles.
- **`[secrets-guard]` :** refuse la lecture/modification de `keystore.properties`, `secrets.properties`, `local.properties`, `google-services.json`, `*.jks`, `*.keystore`, `.env*`, ainsi que des identifiants courants dans d'autres stacks (`.npmrc`, `.netrc`, `.pypirc`, `*.tfvars`, `*.tfstate`, `kubeconfig`, clés privées SSH, `GoogleService-Info.plist`, `*.p8`, `*.mobileprovision`), et demande confirmation avant toute commande shell qui les mentionne. `secret_paths` dans `.agentic/project.json` ajoute des noms propres au projet.
- **`[agent-config-guard]` :** demande confirmation avant que l'agent ne modifie ce qui le contrôle : `settings.json` / `settings.local.json`, `hooks.json`, les listes MCP (`.mcp.json`, `.claude.json`, `.cursor/mcp.json`), les règles, le hook et les scripts de skills installés sous `.claude/`, `.agents/`, `.gemini/`, `.cursor/`, `.codex/`, ainsi que les hooks git (écriture ou suppression de `.git/hooks/*`, modification de `core.hooksPath`). Sans lui, un agent pourrait désactiver le garde en écrivant un seul fichier.
- **`[project-config-guard]` :** demande confirmation avant que l'agent ne modifie `.agentic/project.json`, qui détermine quelle application est réinitialisée ou installée et quels fichiers supplémentaires comptent comme secrets.
- **`[codegraph-guard]` :** refuse la CLI brute `codegraph` ; les agents utilisent le wrapper `cg.py` de `guard-blast`, qui n'affiche que des noms et des numéros de ligne (§4.3).
- **`[global-change-guard]` :** demande confirmation avant `curl ... | sh` (code distant non relu) et avant les écritures `git config --global` / `--system` (elles affectent tous les dépôts de la machine).
- **`[attribution-guard]` :** refuse `git commit`, `gh pr create|edit` et `glab mr create|update` lorsque le message, le titre ou le corps porte une attribution à une IA : un trailer `Co-Authored-By:` désignant un outil d'IA, une ligne du type "Generated with [Claude Code](...)", ou un lien de session d'IA. Un trailer d'IA est reconnu à une adresse e-mail de bot (`noreply@anthropic.com`, `noreply@openai.com`, `cursoragent@cursor.com`, adresses du bot Copilot) ou à un nom qui est exactement un nom d'outil, avec ou sans modèle et version (`Claude Sonnet 5.6`, `Codex`, `Gemini`, `Copilot`). Les co-auteurs humains sont conservés, y compris une personne qui s'appelle Claude Dupont, de même que le texte qui ne fait que mentionner un outil. Le garde ne lit que la ligne de commande : il ne voit donc pas un message placé dans un fichier (`git commit -F <file>`, `gh pr create --body-file`) ni un message réutilisé (`git commit -C`, `gh pr create --fill`) ; le hook `commit-msg` installé par `--git-hook` (§4.7) retire ces lignes de chaque message de commit. Rien ne couvre le corps d'une pull request lu depuis un fichier.

> **Protocole et limites.** Sur Claude Code, le garde utilise le protocole documenté `hookSpecificOutput.permissionDecision` (`deny` / `ask` ; le silence signifie « aucune objection », la demande de permission habituelle s'applique donc toujours) ; sur Antigravity, il conserve l'ancienne sortie `{"decision": ...}`. Gemini CLI (remplacé par Antigravity CLI en juin 2026) utilise d'autres noms d'outils et ses propres hooks dans `settings.json` ; l'installateur n'y enregistre pas le garde. C'est un garde à base d'expressions régulières, pas un bac à sable : le shell obfusqué (`eval`, base64) et les lectures indirectes (`grep -r` sur un dossier contenant des secrets) ne sont pas détectés — conservez les règles `permissions.deny` du snippet comme seconde couche. Les deux nouveaux gardes ne voient que les écritures des outils et les lignes de commande littérales : un script qui fait la même chose de l'intérieur (`bash setup.sh`) n'est pas détecté. `git push` demande toujours une confirmation. Cursor et Codex n'appellent pas le garde lors des actions de l'agent ; `pre-tool-guard.py --check` et la vérification pre-commit `--git-hook` appliquent ses règles sur les fichiers avec n'importe quel agent, ou sans agent (§4.7).

### 🛠️ Couche 3 : 11 Agent Skills spécialisées (`skills/`) — *Workflows à la demande*

| Skill | Répertoire | Déclencheurs / commande CLI | Phase SDLC | Rôle principal |
| :--- | :--- | :--- | :--- | :--- |
| **`plan-feature`** | `skills/plan-feature` | `/plan-feature <PRD/Brief>` | Planification | Consolide des PRD/Figma ambigus en un `plans/<EPIC>/PLAN.md` unifié et léger. |
| **`plan-slicing`** | `skills/plan-slicing` | `/plan-slicing init\|plan\|step` | Planification | Décompose les epics en slices verticales parallèles et mockables ($\le 300$ lignes/MR) via `CONTRACT.md`. |
| **`code-domain`** | `skills/code-domain` | `/code-domain <file>` | Code (Domaine) | Extrait la logique métier en Kotlin pur vers des UseCases/Entities sans aucune dépendance au framework Android. |
| **`test-hunter`** | `skills/test-hunter` | `/test-hunter <ticket\|log>` | Test (Diagnostic) | Enquêteur de cause racine strictement en lecture seule. Produit des rapports de diagnostic sans modifier le code. |
| **`guard-blast`** | `skills/guard-blast` | `/guard-blast <target>` | Garde (Sécurité) | Calcule le rayon d'impact (Blast Radius), verrouille une liste blanche de fichiers modifiables et en déduit des matrices de régression ciblées. |
| **`test-author`** | `skills/test-author` | `/test-author <target>` | Test (Rédaction) | Rédige des flows de test Maestro YAML déterministes et sémantiques, validés par `validate-flow.py`. |
| **`test-runner`** | `skills/test-runner` | `/test-runner <target> [-m ...]` ou CLI | Test (Exécution) | Exécuteur de tests à grand volume avec diffusion ANSI en temps réel dans le terminal, captures en cas d'échec et presets à 0 jeton consommé. |
| **`flow-bug`** | `skills/flow-bug` | `/flow-bug <TICKET>` | Flow (Orchestration) | Orchestrateur du cycle de vie complet d'un bug (Comprendre $\to$ Corriger $\to$ Prouver $\to$ Rapporter) avec 3 portes de revue humaine. |
| **`flow-task`** | `skills/flow-task` | `/flow-task <TICKET>` | Flow (Orchestration) | Orchestrateur de tâche de sprint autonome (Comprendre $\to$ Construire $\to$ Prouver $\to$ Rapporter) sans contrat préalable. |
| **`ship-mr`** | `skills/ship-mr` | `/ship-mr` | Livraison | Audite les diffs git au regard des preuves de test et des affirmations vérifiées ; rédige des messages de commit conventionnels et des descriptions de MR (ne commite que si `commit_policy` vaut `agent`, §4.4). |
| **`context-init`** | `skills/context-init` | `/context-init [init\|update]` | Intégration (Contexte) | Écrit le fichier d'instructions du projet et une memory bank de six fichiers à taille plafonnée à partir du code réel ; fichiers du projet uniquement, vérifiés contre les secrets. |

---

## 3. Synergie en conditions réelles : comment l'écosystème fonctionne ensemble

Chaque skill résout un goulot d'étranglement précis, mais leur vraie valeur apparaît lorsqu'on les enchaîne dans des pipelines de bout en bout.

### Pipeline 1 : développement d'une fonctionnalité (PRD brut $\to$ MR de production)

**Scénario :** construire une fonctionnalité de remise promotionnelle automatique (`EPIC-42: Customer Checkout Voucher Discount`).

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

**Déroulé pas à pas :**
1. **Consolider les exigences :**
   ```bash
   /plan-feature docs/prds/checkout-discount.md
   ```
   *Résultat :* l'agent analyse les liens Figma et le PRD, et produit `plans/EPIC-42/PLAN.md` avec 3 User Stories et des extraits de clarification Slack autonomes.

2. **Établir les contrats et des slices verticales progressives (sur des sessions neuves) :**
   ```bash
   # Session 1 (Lead) : figer le contrat et le tableau de synthèse des slices, puis /clear
   /plan-slicing init EPIC-42

   # Session 2 (Dev affecté à slice-01) : planifier le plan d'étapes (step-01..step-05) de slice-01 uniquement, puis /clear
   /plan-slicing plan slice-01
   ```
   *Résultat :* crée `plans/EPIC-42/CONTRACT.md`, qui spécifie l'interface `VoucherRepository` et la data class `DiscountResult`, puis esquisse `step-01..step-05` ($\le 300$ lignes chacune) pour `slice-01` dans `plans/EPIC-42/PLAN.md §4`, sans halluciner de détails pour les autres slices.

3. **Extraire le domaine pur et construire une étape par session neuve (sous `rules/code-hygiene.md`) :**
   ```bash
   # Session 3 (Dev qui construit step-01) : analyser le code pour step-01, micro-planifier, extraire le domaine et implémenter step-01
   /code-domain app/src/main/java/com/app/discount/LegacyDiscountHelper.kt
   /plan-slicing step slice-01 step-01
   ```
   *Résultat :* `code-domain` crée `CalculateVoucherDiscountUseCase.kt` et `DiscountError.kt`, purs et sans aucune dépendance Android. `rules/code-hygiene.md` applique automatiquement Lean SOLID, les commentaires « pourquoi » uniquement et la simplification YAGNI.

4. **Rédiger et valider les tests sur appareil :**
   ```bash
   /test-author plans/EPIC-42/PLAN.md --domain 04-discount
   python3 skills/test-author/scripts/validate-flow.py .maestro/EPIC-42/04-discount/
   ```
   *Résultat :* un flow de test Maestro déterministe est généré et validé statiquement dans `.maestro/EPIC-42/04-discount/ac-01-apply-valid-voucher.yaml`.

5. **Vérifier sur appareil et livrer :**
   ```bash
   python3 skills/test-runner/scripts/suite-runner.py .maestro/EPIC-42/04-discount/ -m step
   /ship-mr
   ```
   *Résultat :* une fenêtre de terminal séparée s'ouvre et diffuse en direct l'exécution des tests sur l'émulateur. Une fois toutes les étapes réussies, `/ship-mr` audite le diff, vérifie les logs de test et met en forme une MR propre, prête pour la revue de code.

---

### Pipeline 2 : résolution de bug à haut niveau de confiance (Jira $\to$ correctif vérifié)

**Scénario :** bug client `APP-8092: App crashes with NullPointerException when checking out with an empty cart`.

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

### Pipeline 3 : modernisation du legacy et extraction vers la Clean Architecture

**Scénario :** refactoriser un `UserProfileViewModel.kt` de 1 600 lignes qui lit directement `SharedPreferences` et effectue des appels réseau dans les handlers d'UI.

```mermaid
flowchart LR
    VM(["📦 Legacy ViewModel<br/>(1,600 lines)"]) --> GB["1. /guard-blast<br/>(Lock Scope to Profile Module)"]
    GB --> CD["2. /code-domain<br/>(Extract Pure Kotlin UseCases)"]
    CD --> CH["3. rules/code-hygiene.md<br/>(Lean SOLID, Why-Only Docs, YAGNI)"]
    CH --> ETA(["✅ suite-runner.py -m regression<br/>(Confirm Zero Regression)"])
```

---

## 4. Prérequis et guide d'installation

### 4.1. Prérequis d'environnement
- **Système d'exploitation :** macOS (recommandé pour le terminal AppleScript à diffusion en direct) ou Linux.
- **Environnements d'exécution :** Python 3.9+, JDK 17+, Android SDK. Node.js uniquement si vous utilisez CodeGraph (§4.3).
- **CLI requises :**
  - `adb` configuré dans le PATH du système (`adb devices`).
  - [Maestro CLI](https://maestro.mobile.dev/) installée (`curl -fsSL "https://get.maestro.mobile.dev" | bash`). Exécutez cette commande vous-même : le garde demande une confirmation lorsqu'un agent redirige un téléchargement vers un shell.
- **Appareil physique ou émulateur :** un appareil Android actif avec le débogage USB activé.

### 4.2. Installation rapide (`install.sh` — Antigravity, Claude Code, Cursor et Codex)

Clonez ce dépôt une seule fois sur votre machine, puis utilisez [`install.sh`](./install.sh) pour copier (par défaut) ou lier via `--symlink` les 11 skills, la règle toujours active et le hook PreToolUse dans votre projet (quelle que soit la stack) ou dans votre configuration globale. **Relisez d'abord le dépôt et figez un commit** — ces fichiers pilotent un agent capable d'exécuter des commandes shell :

```bash
git clone https://github.com/ductam1987/agentic-sdlc.git
cd agentic-sdlc
chmod +x install.sh
```

#### Option A : installer dans un projet Android précis (portée Workspace — recommandée pour les équipes)
```bash
# Installer pour tous les agents : Antigravity (.agents/), Claude Code (.claude/), Cursor (.cursor/) et Codex (.agents/ + AGENTS.md)
./install.sh --project /path/to/your-android-app --target all

# Ou installer uniquement pour Antigravity (.agents/)
./install.sh --project /path/to/your-android-app --target agy

# Un dépôt iOS, backend ou web : enregistrer la stack pour que les skills de flow utilisent run-task.py au lieu de l'exécuteur sur appareil (§4.6)
./install.sh --project /path/to/your-service --target claude --stack backend   # ios | web | other
# Plusieurs plateformes dans un même dépôt : installer une fois à la racine du dépôt, puis les lister sous "targets" (§4.6)

# Ou installer uniquement pour Claude Code (.claude/)
./install.sh --project /path/to/your-android-app --target claude

# Claude Code : enregistrer AUSSI le hook de garde + la liste de refus des secrets dans .claude/settings.json (sauvegardé au préalable).
# Claude Code ignore hooks.json — sans ce flag, le garde n'est PAS actif.
./install.sh --project /path/to/your-android-app --target claude --register-hooks

# Cursor (.cursor/) et Codex (.agents/ + un bloc dans AGENTS.md) ; les cibles peuvent être combinées avec des virgules.
# --git-hook ajoute une vérification pre-commit qui fonctionne avec n'importe quel agent, ou sans agent (§4.7).
./install.sh --project /path/to/your-android-app --target cursor,codex --git-hook
```

`--target all` (la valeur par défaut) signifie les quatre : `agy`, `claude`, `cursor` et `codex`.

Comportement de l'installation (sûr par défaut) :
- **Le mode copie est le mode par défaut.** Avec `--symlink`, chaque `git pull` ici modifie instantanément le comportement de l'agent dans tous les projets installés — ne l'utilisez que pour un dépôt en lequel vous avez entièrement confiance.
- Les fichiers déjà présents à destination avec un contenu *différent* sont **déplacés vers `.agentic-install-backups/<timestamp>/`**, jamais supprimés.
- `--project` ajoute un bloc d'exclusion au `.gitignore` du projet (`.maestro/**/e2e-runs/`, `.maestro/**/issues/`, `.maestro/.run/`, `.worktrees/`, `.claude/figma-cache/`, `.agentic-install-backups/`, `.agentic/runs/`), car les artefacts de test (logcat, captures d'écran, dumps d'UI) peuvent contenir des jetons/données personnelles. Désactivez-le avec `--no-gitignore` et ajoutez vous-même les entrées à `.git/info/exclude` lorsque le `.gitignore` du projet ne doit pas changer.
- `--project` crée aussi `.agentic/project.json` à partir du modèle lorsqu'il est absent (il n'est jamais écrasé, §4.4) et installe `scripts/init-worktree.sh`.
- En mode copie, la documentation des skills est réécrite pour désigner ses scripts par leur chemin d'installation (`.claude/skills/...`, `.agents/skills/...` ; `~/.claude/skills/...` pour `--global`, afin qu'un dossier personnel contenant un espace fonctionne quand même).
- `install.sh` ne modifie rien en dehors du dossier cible. Après l'installation, exécutez `/context-init` une fois pour écrire le fichier d'instructions et la memory bank du projet (§4.5).

#### Enregistrement du hook Claude Code (alternative manuelle)
Claude Code charge les hooks **uniquement** depuis `settings.json` (clé `hooks`). Fusionnez [`hooks/claude-settings.snippet.json`](./hooks/claude-settings.snippet.json) dans `.claude/settings.json` (ou `~/.claude/settings.json` ; utilisez alors `$HOME/.claude/...` comme chemin du script), puis vérifiez avec `/hooks` et `/permissions`. Le snippet ajoute aussi des règles `permissions.deny` pour les fichiers d'identifiants. Test rapide : demandez à l'agent d'écrire `import android.os.Bundle` dans un fichier sous `/domain/` — la demande doit être refusée.

#### Option B : installer globalement pour tous les projets de votre machine
```bash
# Installer globalement dans ~/.gemini/config/ (Antigravity), ~/.claude/ (Claude Code),
# ~/.cursor/skills/ (Cursor) et ~/.agents/ + ~/.codex/AGENTS.md (Codex)
./install.sh --global --target all --register-hooks
```
Cursor ne lit aucun fichier de règles global : collez `~/.cursor/rules/code-hygiene.mdc` (sans son en-tête `---`) dans *Cursor Settings → Rules → User Rules*. `--git-hook` s'applique uniquement par projet. Une installation globale ne copie plus `init-worktree.sh` dans les dossiers des agents ; il se trouve dans le `scripts/` de chaque projet.

### 4.3. Facultatif : graphe d'appels CodeGraph (utilisé par `guard-blast`)

[CodeGraph](https://github.com/colbymchenry/codegraph) (MIT) construit un graphe d'appels local que `guard-blast` utilise pour élargir la liste des impacts en aval (Downstream Impact) et pour trouver les tests concernés. Sans lui, tous les flows fonctionnent comme avant, et le rapport indique qu'il a été ignoré.

- **Installation :** `npm install -g @colbymchenry/codegraph@1.6.4` (seule cette version est acceptée). Le wrapper cherche aussi dans `~/.local/node/bin`.
- **N'exécutez pas `codegraph install`** (il ajoute un serveur MCP, une section dans `CLAUDE.md`/`AGENTS.md` et des permissions auto-autorisées) et n'utilisez pas l'installateur `curl | sh`.
- Les agents utilisent uniquement `skills/guard-blast/scripts/cg.py` (`index`, `impact`, `callers`, `affected`, `find`). Il désactive la télémétrie, les vérifications de mise à jour, le démon en arrière-plan et les téléchargements de binaires, et n'affiche que des noms, des chemins et des numéros de ligne. Le garde refuse la CLI brute ; les paramètres Claude refusent `mcp__codegraph`.
- **Vérification des doublons.** Avant que `flow-task` ou `flow-bug` n'ajoute une classe, une fonction ou un fichier, il exécute `cg.py find "<nom>"` et `cg.py find "<quelques mots décrivant son rôle>"`, ouvre chaque résultat pour le réutiliser ou l'étendre, puis consigne une ligne `Duplicates:` par nouveau symbole dans le fichier d'état et dans le rapport. La recherche porte sur les mots, pas sur le sens (`PriceFormatter` ne trouve pas `formatPrice` ; `format price` le trouve) : l'absence de résultat ne prouve donc rien, et le flow cherche alors dans le texte. Sans CodeGraph, la vérification repose uniquement sur grep.
- L'index se trouve dans `.codegraph/`, qui s'exclut lui-même de git ; aucun fichier du projet n'est modifié.
- **Vérification des conflits (git seul, sans CodeGraph).** `flow-task` et `flow-bug` exécutent `python3 skills/guard-blast/scripts/conflicts.py <files>` une fois la liste des fichiers connue, puis de nouveau sur la modification terminée. Le script liste chaque autre branche en avance sur la base qui modifie l'un de ces fichiers, avec le résultat d'une fusion d'essai avec `HEAD` (rien n'est écrit) ; chaque autre worktree qui a des modifications non commitées sur l'un d'eux (un agent en parallèle) ; et la branche de base lorsqu'elle a modifié l'un d'eux après le début de cette branche. Chaque résultat devient une question à la Gate 1 et une ligne `Conflicts:` dans le rapport ; l'agent ne fait jamais de merge ni de rebase pour le résoudre. Le script ne lit que les données git locales : une branche que personne n'a poussée, ou qui n'a pas été récupérée, n'est donc pas vue (`--fetch` récupère d'abord), et le travail non commité n'est comparé que par nom de fichier. Les branches dont le dernier commit date de plus de 60 jours sont ignorées (`--days N`).
- **Observé sur un petit échantillon Kotlin (1.6.4) :** les liens entre méthode d'interface, implémentation, module DI et test unitaire ont été trouvés, de même que les fichiers non suivis. Les appels `operator fun invoke` ne sont pas tracés depuis `invoke` (interrogez le nom de la classe) ; le `android:onClick` XML n'est pas tracé. Pas encore mesuré sur une grosse application, et le trafic réseau n'a pas été audité.

### 4.4. Configuration du projet (`.agentic/project.json`)

`install.sh --project` crée ce fichier à partir de [`templates/project.example.json`](./templates/project.example.json) lorsqu'il est absent. Toutes les clés sont facultatives ; une valeur vide signifie « utiliser la valeur par défaut ».

| Clé | Utilisée par | Exemple (application multi-flavor) |
|---|---|---|
| `app_pkg` | `suite-runner.py` (reset, preflight). `--app-pkg` et `ANDROID_APP_PKG` ont priorité sur elle. | `"com.acme.tracker"` |
| `splash_activity` | `suite-runner.py`, relance entre les flows | `".ui.SplashActivity"` |
| `apk_glob` | `--install` choisit l'APK le plus récent qui correspond à ce motif, relatif à la racine du projet | `"mobile/build/outputs/apk/dev/debug/*.apk"` |
| `tasks.build` (ou `tasks.assemble`) / `tasks.unit_test` / `tasks.lint` / `tasks.e2e` | Les commandes que les skills exécutent à la place de `./gradlew assembleDebug` / `testDebugUnitTest` / un linter ; `tasks.e2e` uniquement sur les stacks non Android | `"./gradlew :mobile:assembleDevDebug"` |
| `secret_paths` | Le garde, en plus de sa liste intégrée. `name/` = ce dossier n'importe où dans un chemin ; toute autre valeur est un glob sur le nom de fichier | `["release_key/", "keyinfo.txt", "*.rtf"]` |
| `commit_policy` | Le garde, la règle permanente et les skills de flow. `user` (par défaut, y compris si vide) : l'agent n'indexe et ne commite jamais. `agent` : après votre validation d'une gate, l'agent indexe par leur nom les fichiers signalés et lance un simple `git commit` ; push, amend, merge, cherry-pick et revert exigent toujours votre accord | `"agent"` |

- Sans `apk_glob`, `--install` s'arrête lorsque des APK debug de plusieurs variantes existent, car le plus récent pourrait pointer vers la production.
- Le garde demande confirmation avant qu'un agent ne modifie ce fichier. Les modifications via le shell ne sont pas détectées.
- **`commit_policy`** est une option à activer (`install.sh --commit-policy agent` l'écrit dans une nouvelle configuration). Avec `agent`, relancez `install.sh ... --register-hooks` après le changement : le script de réglages retire alors `Bash(git commit *)` de la liste de refus de Claude Code. Une installation `--global` conserve toujours cette règle de refus ; retirez-la à la main. L'agent ne commite qu'après la gate que vous avez validée, ne pousse jamais et n'ajoute aucune attribution à une IA. Sur Cursor et Codex, rien ne l'impose ; ce n'est là que le texte de la règle. Avec `agent`, le garde refuse d'indexer tout d'un coup (`git commit -a`, `git add -A`, `-u`, `.`) et vous demande confirmation avant `--no-verify`, `git -c core.hooksPath=...`, `git reset --soft|--mixed <ref>` et `git branch -D`. Avec les deux valeurs, une commande shell qui écrit dans `.agentic/project.json` ou dans les réglages de l'agent (`sed -i`, `>`, `>>`, `tee`, `cp`, `mv`, `rm`) demande confirmation, de sorte que l'agent ne peut pas changer lui-même sa politique ; lire ces fichiers ne demande rien.
- `stack`, `tasks.build`, `tasks.e2e`, `domain_rules` et `targets` sont décrits au §4.6. `tasks.assemble` est toujours lu comme commande de build.
- Les skills copiées désignent leurs scripts par le chemin d'installation (`.claude/skills/...`). Avec `--symlink`, la documentation conserve le chemin du dépôt `skills/...`.

### 4.5. Contexte du projet : fichier d'instructions et memory bank (`/context-init`)

Un agent commence chaque session sans aucune mémoire du projet. `/context-init` consigne cette connaissance une fois pour toutes, et la règle toujours active (§6) fait en sorte que chaque tâche ultérieure la lise.

| Fichier | Contenu | Limite |
|---|---|---|
| `CLAUDE.md` / `AGENTS.md` / `GEMINI.md` | Ce qu'est l'application, les contraintes strictes (chacune avec son *pourquoi*), l'organisation du dépôt, l'architecture, la Definition of Done, les pièges | À garder court ; chargé à chaque session |
| `memory-bank/projectbrief.md` | Périmètre, objectifs, source de vérité | ≤3 KB |
| `memory-bank/productContext.md` | Pourquoi le projet existe, comment il doit fonctionner | ≤4 KB |
| `memory-bank/systemPatterns.md` | Architecture, décisions, patterns | ≤8 KB |
| `memory-bank/techContext.md` | Technologies, mise en place, contraintes | ≤4 KB |
| `memory-bank/activeContext.md` | Priorité actuelle, changements récents, questions ouvertes | ≤6 KB |
| `memory-bank/progress.md` | Ce qui fonctionne, ce qui reste à faire, problèmes connus | ≤6 KB |

Les six fichiers restent sous 30 KB au total afin de pouvoir être lus en entier. Ils décrivent l'état actuel, pas un historique des changements.

Choix de conception (tous gardent les modifications à l'intérieur du projet) :
- **Aucune écriture globale.** Rien n'est ajouté à `~/.claude.json`, `~/.claude/settings.json`, `~/.claude/CLAUDE.md` ni à un gitignore global. L'option « garder en local » utilise uniquement le `.git/info/exclude` de ce dépôt.
- **Aucun serveur MCP, aucun `curl | sh`.** Le code est lu avec Grep/Read ; les questions de graphe d'appels passent par `cg.py` (§4.3).
- **Une seule source pour les commandes.** Le fichier d'instructions renvoie vers `tasks.*` dans `.agentic/project.json` et ne les répète pas.
- **Vérification mécanique.** `python3 skills/context-init/scripts/context.py check` échoue sur un fichier manquant ou hors budget, sur tout ce qui ressemble à un identifiant (il affiche le nom de la clé, jamais la valeur), sur les chemins absolus vers le répertoire personnel, sur les marqueurs de modèle restants et sur les mots passés avec `--forbid`.
- **Les sauvegardes ne peuvent pas être commitées.** `context.py backup` déplace les anciens fichiers dans `<git-dir>/agentic-backup/<timestamp>/`.
- **Limites.** La détection de secrets est une heuristique à base de motifs, pas une preuve. Les fichiers sont rédigés par l'agent à partir du code qu'il a lu : relisez-les donc une fois ; la vérification ne peut pas dire si une affirmation est vraie.

### 4.6. Stacks autres qu'Android (iOS, backend, web) et plusieurs plateformes dans un même dépôt

Android est la stack pour laquelle cette boîte à outils a été conçue, et la seule dotée d'un exécuteur sur appareil. Le code iOS, backend et web bénéficie des parties qui ne dépendent pas d'un appareil Android :

| Composant | Android | iOS / backend / web |
|---|---|---|
| Règle toujours active, garde (commits, secrets, configuration de l'agent, changements globaux) | ✅ | ✅ |
| `plan-feature`, `plan-slicing`, `test-hunter`, `guard-blast`, `ship-mr`, `context-init` | ✅ | ✅ (les exemples sont orientés Android) |
| `flow-task`, `flow-bug` | ✅ sur appareil | ✅ avec `tasks.e2e` à la place des étapes sur appareil |
| `code-domain` | ✅ références Kotlin | Le workflow s'applique ; les références par langage ne sont pas encore écrites |
| `test-author`, `suite-runner.py`, `device.py` (Maestro, adb) | ✅ | ❌ non utilisés |
| Exécuteur sur simulateur iOS (un équivalent de `suite-runner.py`) | — | ❌ pas écrit ; iOS est vérifié avec `tasks.e2e` (par exemple XCUITest via `xcodebuild test`) |

Configurez-le dans `.agentic/project.json` (`install.sh --stack ios|backend|web|other` écrit la première ligne) :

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

- **`stack`** indique à `flow-task` / `flow-bug` quels outils s'appliquent : `android` utilise l'exécuteur sur appareil, toute autre valeur (`ios`, `backend`, `web`, `other`) utilise `tasks.*`. Vide signifie `android`.
- **`tasks.*`** sont exécutées via un seul script, quel que soit l'outil de build (npm, pytest, go, mvn, gradle ...) :
  ```bash
  python3 skills/test-runner/scripts/run-task.py build | unit_test | lint | e2e [--target <name>] [-- <extra args>]
  ```
  La sortie complète est écrite dans `.agentic/runs/<task>-<time>.log` ; l'agent voit `PASS` / `FAIL` et, en cas d'échec, les 40 dernières lignes. Une tâche laissée vide est signalée comme non configurée (code de sortie 2) et n'est jamais devinée.
- **La commande configurée passe d'abord par le garde.** Si le garde la refuserait ou demanderait confirmation (un commit, un push, un fichier secret), `run-task.py` ne l'exécute pas (code de sortie 3).
- **`domain_rules`** fait fonctionner le garde de pureté du domaine dans n'importe quel langage : une écriture dans `path` qui importe un module listé est refusée. Un nom correspond à un module entier ou à un préfixe avant `.` ou `/` (`express` ne correspond pas à `express-validator` ; `org.springframework` correspond à `org.springframework.web`).
#### Plusieurs plateformes dans un même dépôt (`targets`)

Un seul `stack` au niveau supérieur convient à un dépôt qui n'a qu'une plateforme. Quand le dépôt en contient davantage (une application Android, une application iOS, un client web, un serveur), listez chacune sous `targets`. La stack est alors déterminée par le dossier où se trouve un fichier : un bug web ou Go n'a plus à être prouvé avec Maestro, et une modification Android reste vérifiée sur appareil :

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
python3 skills/test-runner/scripts/run-task.py targets                    # chaque cible, sa stack et les fichiers modifiés qui lui appartiennent
python3 skills/test-runner/scripts/run-task.py targets web/src/cart.ts    # quelle cible possède un fichier
python3 skills/test-runner/scripts/run-task.py unit_test --target web     # exécute la commande de cette cible dans web/
python3 skills/test-runner/scripts/run-task.py size                       # fichiers et lignes modifiés que comptent les limites de taille des flows
```

- **Une cible** a besoin d'un `name` (lettres, chiffres, `_`, `.`, `-`) et d'un `path` situé dans le projet ; `stack` reprend par défaut la valeur du niveau supérieur et `tasks` a les quatre mêmes clés. Le dossier correspondant le plus profond possède le fichier, si bien qu'une cible placée sur `"."` peut recueillir tout le reste. Une entrée inutilisable est ignorée et signalée par `run-task.py targets`.
- **La commande d'une cible s'exécute dans le dossier de la cible** et son journal est `.agentic/runs/<target>-<task>-<time>.log`. `--target` ne se rabat jamais sur les `tasks` du niveau supérieur ni sur une autre cible : une tâche vide est signalée comme non configurée.
- **Sans `--target`**, les `tasks` du niveau supérieur sont utilisées comme avant ; elles peuvent donc contenir une commande pour tout le dépôt. Si cette tâche est vide et que des cibles existent, le script liste les noms des cibles au lieu d'exécuter quoi que ce soit.
- **`flow-task` / `flow-bug`** commencent par `run-task.py targets`, notent les cibles touchées par le ticket et appliquent à chacune la branche Android ou la branche générique. Un fichier qui n'appartient à aucune cible fait l'objet d'une question à la Gate 1.
- **Code partagé (`also_verify`).** Un fichier n'a qu'une cible propriétaire, mais un module partagé (`shared/` en Kotlin Multiplatform) s'exécute sur plusieurs plateformes. Donnez à cette cible `"also_verify": ["android", "ios"]`. Lorsqu'elle possède des fichiers modifiés, `run-task.py targets` termine sa ligne par `also verify: android, ios`, et les skills de flow exécutent alors `build` et `unit_test` de ces cibles et rapportent chaque résultat (une tâche non configurée est rapportée comme "not run"). Un nom qui n'est pas une cible est signalé.
- **Fichiers modifiés ensemble (`size_groups`).** Un fichier de chaînes par langue ferait dépasser les limites de taille de `flow-task` et `flow-bug`. Listez un glob au niveau supérieur, par exemple `"size_groups": ["app/src/main/res/values*/strings.xml", "ios/*.lproj/Localizable.strings"]`. `run-task.py size` compte alors les fichiers correspondant à un même glob comme un seul fichier, et uniquement les lignes modifiées du plus gros d'entre eux ; `*` traverse aussi les dossiers. La liste des fichiers autorisés continue de citer chaque fichier.
- **Ce qui reste au niveau supérieur :** `app_pkg`, `splash_activity` et `apk_glob` (l'exécuteur sur appareil pilote une seule application Android par dépôt ; `apk_glob` et `.maestro/` sont relatifs à la racine du dépôt), `secret_paths`, et `domain_rules`, qui s'appliquaient déjà par dossier.
- **Non couvert.** Il n'y a pas d'exécuteur sur simulateur pour iOS ni d'exécuteur de navigateur pour le web : ils sont vérifiés par le `tasks.e2e` du projet. Le choix des outils par cible est fixé par le texte des skills ; il est donc aussi fiable que l'agent qui le suit, et `run-task.py` lui-même ne refuse qu'une cible ou une tâche non configurée. Une seule application Android par dépôt est supposée. Les frameworks multiplateformes (Flutter, React Native, KMP) n'ont pas été essayés : utilisez `other` avec leurs propres commandes.

- **Limites.** La détection des imports repose sur un motif de ligne (`import`, `from`, `using`, `use`, `#include`, `require(`, un chemin seul entre guillemets comme dans un bloc d'import Go) ; une ligne ne contenant qu'un nom de module entre guillemets peut être signalée à tort, et les imports dynamiques ne sont pas détectés. Les fichiers tels que `application.yml` ou `appsettings.json` ne sont pas traités comme des secrets, car ils contiennent généralement des paramètres ordinaires ; ajoutez les vôtres à `secret_paths`.

### 4.7. Autres agents (Cursor, Codex, ChatGPT) et sans agent

Les skills et la règle sont du Markdown simple, et chaque script est du Python n'utilisant que la bibliothèque standard : l'essentiel de la boîte à outils fonctionne donc avec n'importe quel assistant. Le garde est la partie qui dépend de l'agent : il ne s'exécute sur les actions de l'agent que là où l'agent l'appelle comme hook.

| Composant | Claude Code / Antigravity | Cursor | Codex CLI | ChatGPT (web) | Sans agent |
|---|---|---|---|---|---|
| Skills | ✅ `.claude/skills/`, `.agents/skills/` | ✅ `.cursor/skills/` | ✅ `.agents/skills/` | Collez le texte de `SKILL.md` dans le chat | Lisez-les comme des checklists |
| Règle toujours active | ✅ | ✅ `.cursor/rules/code-hygiene.mdc` (`alwaysApply: true`) | ✅ via un bloc dans `AGENTS.md` qui pointe vers la règle | Collez-la dans le chat | — |
| Garde sur chaque action de l'agent | ✅ (Claude Code : `--register-hooks`) | ❌ | ❌ | ❌ | — |
| Vérifications de fichiers du garde au moment du commit (`--git-hook`) | ✅ | ✅ | ✅ | ✅ | ✅ |
| Scripts (`suite-runner.py`, `run-task.py`, `validate-flow.py`, `context.py`, `cg.py`, `device.py`, `init_worktree.py`) | ✅ | ✅ | ✅ | Vous les exécutez | Vous les exécutez |

**Le garde sans agent.** `pre-tool-guard.py --check` applique les règles du garde sur les fichiers (fichiers secrets, `domain_rules` et imports `android.*` dans `/domain/`, noms des flows Maestro, taps à coordonnées, assertions manquantes) aux fichiers indexés (staged), affiche une ligne par problème et se termine avec le code 1 s'il en trouve. Il ne nécessite ni IA ni réseau :

```bash
python3 .agents/hooks/scripts/pre-tool-guard.py --check                  # staged files
python3 .agents/hooks/scripts/pre-tool-guard.py --check app/domain/*.kt  # named files, read from disk (CI)
```
Le script se trouve dans le dossier de la cible que vous avez installée : `.agents/` (agy, codex), `.claude/` ou `.cursor/`. Codes de sortie : 0 aucun problème, 1 problèmes trouvés, 2 aucun fichier indiqué en dehors d'un dépôt git. Les fichiers indiqués sont vérifiés par rapport à la racine du dépôt, si bien que `.agentic/project.json` s'applique depuis n'importe quel sous-dossier.

`install.sh --project <dir> --git-hook` l'installe comme `.git/hooks/pre-commit`, de sorte que chaque commit est vérifié, quelle que soit la personne ou l'outil qui a écrit le code. `git commit --no-verify` l'ignore une fois. Un hook `pre-commit` déjà présent (Husky, le framework pre-commit, le vôtre) est laissé tel quel, et l'installateur affiche la ligne à y ajouter. Le hook n'est pas installé lorsque `--project` est un sous-dossier du dépôt (exécutez l'installateur à la racine du dépôt) ou lorsque `core.hooksPath` pointe en dehors du dépôt (l'installateur affiche alors la ligne à ajouter à cet endroit). Le garde demande confirmation avant qu'un agent n'écrive ou ne supprime un hook git ou ne modifie `core.hooksPath`.

Le même drapeau installe `.git/hooks/commit-msg`, qui retire les lignes d'attribution à une IA du message de commit puis laisse le commit se poursuivre (mêmes motifs que `[attribution-guard]`, §2). Il s'exécute pour chaque commit, y compris `git commit -F <file>` et les commits faits à la main ou par un agent sans garde. Vérifiez vous-même un message avec `python3 .agents/hooks/scripts/pre-tool-guard.py --strip-attribution <fichier du message>`. Un hook `commit-msg` déjà présent est laissé tel quel et l'installateur affiche la ligne à y ajouter ; les limites concernant les sous-dossiers et `core.hooksPath` sont les mêmes que pour `pre-commit`. Sans `python3`, le hook affiche un avertissement et le commit passe inchangé. `git commit --no-verify` ignore les deux hooks.

**Limites.**
- La vérification au commit ne couvre que les fichiers. Les règles sur les commandes (`git push`, `maestro test` brut, `curl | sh`, installations multi-appareils) nécessitent le hook de l'agent ; elles ne s'appliquent donc que sur Claude Code et Antigravity.
- Les questions que le garde pose à un agent (modification des paramètres de l'agent, de `.agentic/project.json`) sont ignorées au moment du commit ; elles concernent l'agent, pas le code.
- Codex ne lit la règle que parce que `AGENTS.md` le lui demande ; Cursor et Codex décident tous deux eux-mêmes quand charger une skill. Les skills qui marquent une pause pour votre approbation avec `AskUserQuestion` ou démarrent une session neuve avec `/clear` (des fonctionnalités de Claude Code) posent la question en texte simple à la place ; ouvrez un nouveau chat là où une skill indique `/clear`.
- `token-usage.py` ne lit que les transcriptions de Claude Code et d'Antigravity.

---

## 5. Référence détaillée des commandes (les 11 skills principales)

Voici les déclencheurs exacts, la syntaxe, les arguments, les entrées et les sorties des 11 skills :

### 5.1. `plan-feature` — Exigences légères et User Stories
- **Quand l'utiliser :** au démarrage d'une nouvelle fonctionnalité à partir d'un PRD brut, d'un lien Figma, d'un epic Jira ou d'une demande vague.
- **Déclencheur / commande :**
  ```bash
  /plan-feature docs/prds/checkout-discount-prd.md
  # ou
  /plan-feature "Build a biometric login option for users"
  ```
- **Entrées :** texte brut de l'exigence, fichier markdown de PRD ou prompt de l'utilisateur.
- **Sorties :** crée ou met à jour `plans/<EPIC>/PLAN.md`, qui contient les exigences réconciliées, des questions ouvertes autonomes (avec des extraits Slack adaptés à chaque interlocuteur), des User Stories en Triangle d'anomalies et les risques techniques.

---

### 5.2. `plan-slicing` — Contrat JIT en 3 niveaux et décomposition en échelle
- **Quand l'utiliser :** pour découper les User Stories d'un epic en slices parallèles et relisibles ($\le 300$ lignes) sans provoquer d'hallucinations de l'IA dues à l'analyse de l'epic entier d'un seul coup.
- **Déclencheur / commandes (3 niveaux de sessions isolées — persistance dans des fichiers, `/clear` entre les niveaux) :**
  ```bash
  # Niveau 1 (session du Lead) : figer le contrat et lister la synthèse des slices de haut niveau (NOT PLANNED), puis /clear
  /plan-slicing init ORDER-DISCOUNT

  # Niveau 2 (session neuve du responsable de la slice) : découper UNIQUEMENT la slice qui vous est assignée (ex. slice-01) en un plan d'étapes (step-01..step-05), puis /clear
  /plan-slicing plan slice-01

  # Niveau 3 (1 session neuve par étape) : analyser le code pour step-01 uniquement, micro-planifier les tâches, coder, vérifier et livrer la MR, puis /clear
  /plan-slicing step slice-01 step-01
  ```
- **Entrées :** `plans/<EPIC>/PLAN.md`.
- **Sorties :** `plans/<EPIC>/CONTRACT.md` (interfaces mockées, DTO) et des échelles d'exécution des étapes intégrées dans `plans/<EPIC>/PLAN.md §4` (architecture légère à 2 fichiers).

---

### 5.3. `code-domain` — Extraction de la logique de domaine pure
- **Quand l'utiliser :** pour sortir la logique métier de ViewModels obèses, d'Activities ou de helpers legacy vers une Clean Architecture en Kotlin pur.
- **Déclencheur / commande :**
  ```bash
  /code-domain app/src/main/java/com/app/user/UserViewModel.kt
  ```
- **Entrées :** fichier source Kotlin cible contenant une logique enchevêtrée et des appels au framework Android.
- **Sorties :**
  - Évalue la complexité (recommande de ne pas extraire s'il s'agit d'un CRUD trivial).
  - Génère une spécification de domaine vivante : `docs/domain/<feature_name>.md`, puis marque une pause à une porte d'approbation.
  - Crée des UseCases en Kotlin pur (`ApplyDiscountUseCase.kt`), des Entities et des Sealed Errors sans aucun import `android.*`.

---

### 5.4. `test-hunter` — Diagnostic de défaut en lecture seule
- **Quand l'utiliser :** pour analyser un défaut Jira, un log de crash ou un rapport de bug utilisateur sans modifier le code.
- **Déclencheur / commande :**
  ```bash
  /test-hunter "APP-8092: ANR occurs when user submits checkout with zero quantity items"
  # ou
  /test-hunter crash-logs/anr-trace.txt
  ```
- **Entrées :** description du bug, stack trace ou sortie logcat.
- **Sorties :** un rapport `DIAGNOSIS` structuré contenant le mécanisme de défaillance à l'origine du problème, les conditions de déclenchement exactes et la liste des fichiers sources concernés. **(Ne modifie aucun fichier de code.)**

---

### 5.5. `guard-blast` — Rayon d'impact et matrice de régression
- **Quand l'utiliser :** après le diagnostic lors d'une correction de bug, ou lorsque les exigences PRD/Figma changent en cours de sprint.
- **Déclencheur / commandes :**
  ```bash
  # Mode 1 : delta PRD/design en cours de route
  /guard-blast spec docs/prds/v1.md docs/prds/v2.md

  # Mode 2 : rayon d'impact d'un correctif de bug et définition de la liste blanche
  /guard-blast plans/APP-8092/flow-bug.md
  ```
- **Entrées :** diagnostic issu de `test-hunter` ou diff entre documents PRD.
- **Sorties :** une liste blanche stricte de fichiers modifiables et une matrice de tests de régression priorisée en 3 niveaux (`plans/<TICKET>/regression-plan.md`).

---

### 5.6. `test-author` — Rédacteur de flows Maestro YAML et validateur statique
- **Quand l'utiliser :** pour rédiger des flows d'UI Maestro robustes et déterministes à partir de User Stories ou d'étapes de reproduction.
- **Déclencheur / commande :**
  ```bash
  # Étape 1 : extraire les AC de PLAN.md ou flow-bug.md et rédiger les flows Maestro YAML
  /test-author plans/APP-8092/flow-bug.md --domain 02-checkout

  # Étape 2 : valider statiquement les flows rédigés (pas de taps à coordonnées, assertions présentes)
  python3 skills/test-author/scripts/validate-flow.py .maestro/APP-8092/
  ```
- **Entrées :** critères d'acceptation, étapes de reproduction du bug, ou `PLAN.md` / `flow-bug.md`.
- **Sorties :** un flow de test Maestro YAML validé (par ex. `.maestro/APP-8092/02-checkout/ac-01-repro.yaml`) utilisant des sélecteurs par ID d'accessibilité/texte.

---

### 5.7. `test-runner` — Moteur d'exécution des tests sur appareil
- **Quand l'utiliser :** pour exécuter des tests unitaires isolés, des flows de reproduction, des vérifications de design Figma ou des suites de régression complètes sur un émulateur ou un appareil physique.
- **Méthode d'invocation 1 : dans la fenêtre de chat de l'agent (commande slash et langage naturel) :**
  - **Commande slash :**
    ```text
    # Exécuter une seule étape de slice verticale dans un terminal en streaming
    /test-runner .maestro/02-checkout/ -m step

    # Exécution de reproduction de bug : flows repro uniquement, arrêt au premier échec, terminal en direct
    /test-runner plans/APP-8092/flow-bug.md -m repro

    # Exécution de la suite de régression complète avec moniteur ANSI en streaming
    /test-runner plans/APP-8092/flow-bug.md -m regression

    # Tests smoke en mode headless (pas de terminal externe, sortie dans le chat)
    /test-runner .maestro/ -m smoke --headless
    ```
  - **Prompts en langage naturel :**
    - `"run regression"` ou `"verify on device"` $\to$ lance le mode regression
    - `"test APP-8092"` ou `"verify step-03"` $\to$ lance le mode step
    - `"repro bug APP-8092"` $\to$ lance le mode repro
    - `"run smoke tests"` $\to$ lance le mode smoke
- **Méthode d'invocation 2 : exécution directe en CLI (terminal / shell / CI) :**
  ```bash
  # Mode 'repro' : flows repro uniquement, arrêt au premier échec
  python3 skills/test-runner/scripts/suite-runner.py plans/APP-8092/flow-bug.md -m repro

  # Mode 'step' : exécute une étape de slice verticale dans un terminal externe en streaming
  python3 skills/test-runner/scripts/suite-runner.py .maestro/02-checkout/ -m step

  # Mode 'regression' : exécute la suite complète avec réinitialisation d'état, mises à jour ANSI en streaming et reprise possible
  python3 skills/test-runner/scripts/suite-runner.py plans/APP-8092/flow-bug.md -m regression

  # Mode 'smoke' : vérification rapide des tests tagués smoke pour les pull requests
  python3 skills/test-runner/scripts/suite-runner.py .maestro/ -m smoke

  # Flag headless : pas de terminal externe (idéal pour la CI/CD ou les exécutions en arrière-plan)
  python3 skills/test-runner/scripts/suite-runner.py .maestro/ -m regression --headless

  # Build et installation découplés pour agents parallèles (isolation des appareils par verrou mutex)
  # Étape 1 : compiler l'APK (aucun contact avec l'émulateur). Utilisez `tasks.assemble` de .agentic/project.json s'il est défini.
  ./gradlew assembleDebug

  # Étape 2 : réserver automatiquement un émulateur disponible, installer l'APK de façon isolée via ANDROID_SERIAL et exécuter les tests
  python3 skills/test-runner/scripts/suite-runner.py .maestro/02-checkout/ -m step --install
  ```
- **Entrées :** chemin d'un répertoire de tests, fichier YAML de test ou fichier d'état markdown contenant une matrice de tests.
- **Sorties :** terminal ANSI en streaming temps réel, `progress.log`, captures d'écran des échecs (`issues/`) et synthèse de la consommation de jetons.

---

### 5.8. `flow-bug` — Orchestrateur du cycle de vie d'un bug de bout en bout
- **Quand l'utiliser :** pour résoudre complètement un bug Jira avec une seule commande (Diagnostiquer $\to$ Corriger $\to$ Prouver $\to$ Rapporter ; c'est vous qui commitez).
- **Déclencheur / commandes :**
  ```bash
  # Démarrer la résolution du bug
  /flow-bug APP-8092

  # Reprendre une session interrompue
  /flow-bug resume APP-8092
  ```
- **Entrées :** ID du ticket Jira ou titre du défaut.
- **Sorties :** fichier de suivi d'état `plans/<TICKET>/flow-bug.md`, correctif de code vérifié et branche prête à être fusionnée.

---

### 5.9. `flow-task` — Orchestrateur autonome de tâche de sprint
- **Quand l'utiliser :** pour résoudre avec une seule commande un ticket isolé de fonctionnalité ou d'amélioration en cours de sprint, sans `CONTRACT.md` préalable (Comprendre $\to$ Construire $\to$ Prouver $\to$ Rapporter ; c'est vous qui commitez).
- **Déclencheur / commandes :**
  ```bash
  # Démarrer une tâche autonome
  /flow-task APP-105 "Add voucher selection bottom sheet"

  # Reprendre une session interrompue
  /flow-task resume APP-105
  ```
- **Entrées :** ID du ticket et brève description ou spécifications jointes.
- **Sorties :** état de suivi léger en un seul fichier `plans/<TICKET>/flow-task.md`, correctif/fonctionnalité vérifié et branche prête à être fusionnée.

---

### 5.10. `ship-mr` — Audit du diff et rédaction de la description de revue
- **Quand l'utiliser :** après l'implémentation et la vérification, pour auditer le diff git et générer un commit conventionnel et la description de la MR.
- **Déclencheur / commande :**
  ```bash
  /ship-mr
  ```
- **Entrées :** diff git indexé (staged) et logs de sortie des tests.
- **Sorties :** message de commit conventionnel suggéré (c'est vous qui exécutez le commit) et description de Merge Request au format Markdown, avec les preuves de test intégrées.

---

### 5.11. `context-init` — Fichier d'instructions et memory bank
- **Quand l'utiliser :** lors de l'intégration d'un projet à la boîte à outils, lorsque le fichier d'instructions est absent ou obsolète, ou pour rafraîchir la memory bank.
- **Déclencheur / commande :**
  ```bash
  /context-init            # première exécution : pose les questions une fois, puis écrit les deux
  /context-init update     # « update memory bank » : relit les six fichiers au regard du code
  python3 skills/context-init/scripts/context.py check [--forbid <word>]
  python3 skills/context-init/scripts/context.py exclude     # garder les fichiers en local (.git/info/exclude)
  ```
- **Entrées :** la base de code, `.agentic/project.json` et les réponses de l'utilisateur sur les objectifs produit et les décisions en vigueur.
- **Sorties :** `CLAUDE.md` (ou `AGENTS.md` / `GEMINI.md`), `memory-bank/*.md` (six fichiers) et un rapport de vérification `PASS` / `FAIL`. Aucun code produit n'est modifié.

---

## 6. Isolation des agents parallèles : exécuter 2 agents sur 1 Mac avec 2 émulateurs

Lorsque 2 agents IA autonomes tournent simultanément sur un seul Mac (par ex. l'agent A corrige le bug `PAY-101` sur `emulator-5554` pendant que l'agent B livre la fonctionnalité `PROJ-202` sur `emulator-5556`), les outils standard échouent de trois manières fatales :
1. **Collision de déploiement croisé de l'APK :** par défaut, `./gradlew installDebug` cible **tous les émulateurs en cours d'exécution simultanément**, ce qui corrompt les environnements de test des agents parallèles.
2. **Épuisement de la RAM du Mac (gels par OOM) :** si les deux agents lancent Gradle avec le nombre de workers par défaut (nombre de cœurs CPU $\times 2 = 20+$ workers), la mémoire de macOS est rapidement épuisée et la machine se fige.
3. **Configurations ignorées par git absentes des worktrees :** un `git worktree add` standard n'extrait que les fichiers suivis, en laissant de côté des fichiers Android vitaux (`local.properties`, `keystore.properties`, `google-services.json`, `.agents/`, `.claude/`), ce qui casse les builds Gradle et prive l'agent de ses skills.

`agentic-sdlc` fournit une **trinité d'isolation complète à 0 jeton** :

### 🛡️ 1. Initialiseur de worktree Android à zéro jeton (`scripts/init-worktree.sh`)
Génère un espace de travail isolé par ticket sans consommer de jetons LLM :
```bash
./scripts/init-worktree.sh PAY-101
# ou avec une branche personnalisée :
./scripts/init-worktree.sh PAY-101 -b feature/pay-checkout
```
`init-worktree.sh` exécute `init_worktree.py` (Python 3.9+) ; `--from <ref>` (ou `--from-ref`), `--workers <N>` et `--dir <path>` sont aussi acceptés, et `-h` les liste.
- **Mise en place automatique :** crée `.worktrees/<TICKET>` et ajoute `.worktrees/` au fichier `info/exclude` du dépôt s'il n'est pas encore ignoré. Aucun fichier suivi n'est modifié. Fonctionne depuis le checkout principal, un worktree lié, un sous-module et un dépôt `--separate-git-dir`.
- **Le nouveau worktree démarre propre :** chaque lien qu'il crée et un `gradle.properties` qu'il génère sont ajoutés à `info/exclude` (sous la forme `/memory-bank`, `/.claude`, ...). Ce fichier est partagé par tous les worktrees : un `.claude/` ou un `.cursor/` non suivi et non ignoré dans le checkout principal disparaît donc aussi de `git status` ; commitez un tel dossier avec `git add -f`.
- **Les fichiers suivis restent tels quels :** un fichier ou un dossier déjà suivi par git (par exemple un `google-services.json` commité) est conservé, pas remplacé par un lien.
- **Liens symboliques automatiques pour les fichiers Android et d'agent vitaux :**
  - `local.properties` (contient le chemin requis du SDK Android, `sdk.dir`).
  - `keystore.properties`, `secrets.properties` (configurations de signature).
  - `google-services.json` (à la racine et dans tous les sous-modules).
  - `.agents/`, `.claude/` et `.cursor/` (réplique les 11 skills, les règles et les hooks Pre-tool Guard dans le worktree), ainsi que `.agentic/`, et un fichier d'instructions et un `memory-bank/` locaux uniquement (non suivis).
- **Protection de la RAM :** injecte `org.gradle.workers.max=2` dans `.worktrees/<TICKET>/gradle.properties` pour que les démons Gradle concurrents restent légers sans épuiser la mémoire du système. Lorsque `gradle.properties` est suivi, il reste inchangé ; passez plutôt `--max-workers=2` à `./gradlew`.

### 🔒 2. Build et installation découplés via un verrou mutex sur l'appareil (`suite-runner.py --install`)
Élimine les commandes d'installation sans cible :
- **Phase de build (sans toucher à l'appareil) :** `./gradlew assembleDebug`, ou `tasks.assemble` de `.agentic/project.json` (génère uniquement l'artefact APK). Avec plusieurs flavors, définissez `apk_glob` pour que `--install` choisisse la variante voulue.
- **Phase d'installation isolée :** exécutez `suite-runner.py` avec `--install` :
  ```bash
  python3 skills/test-runner/scripts/suite-runner.py .maestro/PAY-101/ -m step --install
  ```
  `suite-runner.py` effectue automatiquement les opérations suivantes :
  1. Inspecte les émulateurs actifs et **acquiert un verrou mutex (`<tmp>/android_device_locks_<uid>/<id>.lock`, par utilisateur)** sur un **émulateur** inactif (un téléphone physique n'est jamais sélectionné automatiquement — passez explicitement `--device <serial>`).
  2. Définit `ANDROID_SERIAL=<locked_device_id>`.
  3. Déploie l'APK exclusivement sur cet appareil (`adb -s <locked_device_id> install -r -t [-d on emulators] ...`).
  4. Exécute les flows de test Maestro sur l'émulateur verrouillé, en isolation totale.

### ⚡ 3. Barrière mécanique Pre-Tool contre les collisions (`pre-tool-guard.py`)
Si un agent tente d'exécuter `./gradlew ... install...` sans spécifier `ANDROID_SERIAL` alors que 2 appareils ou plus sont actifs :
- Le garde mécanique `pre-tool-guard.py` intercepte et **refuse la commande avant son exécution**.
- Il oriente l'agent vers un build découplé (`./gradlew assembleDebug`) et une installation isolée (`suite-runner.py --install`).

---

## 7. Structure des répertoires du dépôt

```text
agentic-sdlc/
├── OVERVIEW.md                   # Études de cas architecturales et justifications (anglais)
├── OVERVIEW_VI.md                # Études de cas architecturales et justifications (vietnamien)
├── OVERVIEW_ZH.md / OVERVIEW_JA.md / OVERVIEW_KO.md / OVERVIEW_FR.md / OVERVIEW_DE.md  # Études de cas architecturales et justifications (chinois, japonais, coréen, français, allemand)
├── README.md                     # Manuel d'utilisation et pipelines de synergie (anglais)
├── README_VI.md                  # Manuel d'utilisation et pipelines de synergie (vietnamien)
├── README_ZH.md / README_JA.md / README_KO.md / README_FR.md / README_DE.md  # Manuel d'utilisation (chinois, japonais, coréen, français, allemand)
├── install.sh                    # Installateur en 1 clic pour Antigravity, Claude Code, Cursor et Codex
├── scripts/
│   ├── init-worktree.sh          # Exécute init_worktree.py (conservé pour l'ancienne commande)
│   ├── init_worktree.py          # Initialiseur de worktree multiplateforme en Python
│   └── register-claude-hooks.py  # Fusionne le hook de garde + la liste de refus des secrets dans un settings.json de Claude Code (idempotent, sauvegardé)
├── tests/
│   ├── test_pre_tool_guard.py    # Tests unitaires du hook de garde et de la fusion des paramètres (python3 -m unittest discover tests)
│   ├── test_codegraph.py         # Tests unitaires du wrapper CodeGraph et de sa règle de garde
│   ├── test_commit_policy.py     # Tests unitaires de la politique « pas de commit / pas d'attribution »
│   ├── test_project_config.py    # Tests unitaires de .agentic/project.json, des chemins installés et de l'initialiseur de worktree
│   ├── test_context.py           # Tests unitaires du vérificateur de contexte et des gardes agent-config / global-change
│   ├── test_stacks.py            # Tests unitaires des stacks non Android : secrets, domain_rules, run-task.py
│   ├── test_no_agent.py          # Tests unitaires de pre-tool-guard.py --check, du hook pre-commit et des cibles Cursor / Codex
│   ├── test_guard_fixes.py       # Faux positifs et lacunes du garde, payloads inhabituels, la fusion des paramètres
│   ├── test_install_fixes.py     # Limites de --git-hook dans l'installateur, chemins globaux, l'initialiseur de worktree
│   └── test_script_fixes.py      # Verrou d'appareil, interruptions, reprise, masquage (suite-runner), run-task, context, validate-flow
├── hooks/
│   ├── hooks.json                # Configuration du hook PreToolUse pour Antigravity
│   ├── claude-settings.snippet.json  # Même hook + liste de refus au format du settings.json de Claude Code
│   └── scripts/
│       └── pre-tool-guard.py     # Garde mécanique, moins de 0,1 s (pureté du domaine, Maestro YAML, sécurité CLI et multi-appareils) ; --check exécute les règles sur les fichiers sans agent
├── templates/
│   └── project.example.json      # Point de départ de .agentic/project.json
├── rules/
│   └── code-hygiene.md           # Règle toujours active : réfléchir d'abord + Lean SOLID + docs « pourquoi » uniquement + YAGNI + secrets, propriété git, mémoire du projet
└── skills/
    ├── plan-feature/             # Normalisateur léger de PRD et d'exigences en 1 fichier
    ├── plan-slicing/             # Planificateur de slices verticales et de contrats techniques
    ├── code-domain/              # Extracteur de logique de domaine Clean Architecture
    ├── test-hunter/              # Enquêteur de cause racine en lecture seule
    ├── guard-blast/              # Garde du rayon d'impact et de la régression
    │   └── scripts/cg.py         # Wrapper CodeGraph (noms et numéros de ligne uniquement)
    ├── test-author/              # Générateur et validateur de flows de test Maestro YAML
    ├── test-runner/              # Exécuteur et moniteur de tests sur appareil à grand volume
    │   └── scripts/run-task.py   # Exécute tasks.build / unit_test / lint / e2e pour toute stack, sortie conservée dans un log
    ├── flow-bug/                 # Orchestrateur du cycle de vie d'un bug de bout en bout
    ├── flow-task/                # Orchestrateur de tâche de sprint autonome (sans CONTRACT.md)
    ├── ship-mr/                  # Auditeur de diff et rédacteur de description de Merge Request
    └── context-init/             # Rédacteur du fichier d'instructions et de la memory bank
        └── scripts/context.py    # check / exclude / backup (fichiers du projet uniquement)
```
