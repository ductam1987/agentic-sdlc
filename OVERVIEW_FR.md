# Vue d'ensemble architecturale et études de cas : Agentic SDLC (`agentic-sdlc`)

> 🌐 **Langue :** [English](./OVERVIEW.md) | [Tiếng Việt](./OVERVIEW_VI.md) | [简体中文](./OVERVIEW_ZH.md) | [日本語](./OVERVIEW_JA.md) | [한국어](./OVERVIEW_KO.md) | **Français** | [Deutsch](./OVERVIEW_DE.md)  
> 📖 **README:** [English](./README.md) | [Tiếng Việt](./README_VI.md) | [简体中文](./README_ZH.md) | [日本語](./README_JA.md) | [한국어](./README_KO.md) | [Français](./README_FR.md) | [Deutsch](./README_DE.md)

## 1. Introduction

À mesure que les assistants de code IA ont évolué de la simple complétion de code vers des agents autonomes multi-étapes, les équipes d'ingénierie mobile se heurtent à des frictions opérationnelles bien particulières. Sans règles propres au domaine, les grands modèles de langage (LLM) peinent à saisir les subtilités du cycle de vie mobile, génèrent des abstractions spéculatives, refactorisent par accident des fichiers voisins et livrent des correctifs non vérifiés.

Pour maximiser le pragmatisme et éliminer le surcoût des appels d'outils, ce dépôt sépare **les garde-fous de code toujours actifs (règles)**, **les vérifications mécaniques à zéro jeton (hooks)** et **les workflows propres à chaque tâche (skills)** :

- **1 règle de base toujours active (`rules/code-hygiene.md`)** : impose une conception Lean SOLID (avant le code), une documentation limitée à l'intention (pendant le code) et une simplification YAGNI (après le code) sur chaque ligne de code, sans aucune invocation manuelle.
- **1 hook PreToolUse à zéro jeton (`hooks/hooks.json` et `hooks/scripts/pre-tool-guard.py`)** : s'exécute en moins de 0,1 s avant les écritures de fichiers ou les commandes shell pour bloquer mécaniquement `import android.*` dans `/domain/`, les flows Maestro YAML invalides (taps `point:` ou assertions manquantes) et les commandes brutes `maestro test` qui font fuir les jetons.
- **11 Agent Skills spécialisées (`skills/`)**, organisées par phase du SDLC :
  - **`plan-*`** : normalisation des exigences et découpage architectural (`plan-feature`, `plan-slicing`).
  - **`code-*`** : extraction de la logique de domaine pure (`code-domain`).
  - **`guard-*`** : confinement du rayon d'impact et listes blanches de sécurité (`guard-blast`).
  - **`test-*`** : investigation des défauts, rédaction des tests et exécution sur appareil (`test-hunter`, `test-author`, `test-runner`).
  - **`flow-*`** : orchestration multi-skills en boucle fermée (`flow-bug`, `flow-task`).
  - **`ship-*`** : audit des diffs et livraison en production (`ship-mr`).
  - **`context-*`** : fichier d'instructions du projet et memory bank à taille plafonnée (`context-init`).

---

## 2. Pourquoi l'hygiène du code est une règle toujours active (et non 3 skills séparées)

### `rules/code-hygiene.md` — Lean SOLID · documentation « pourquoi » uniquement · simplification YAGNI
- **Problème rencontré sur le terrain :** les premières itérations répartissaient la qualité du code entre trois skills distinctes (`code-solid`, `code-doc`, `code-simplify`). Au quotidien, les développeurs invoquaient rarement trois commandes slash différentes simplement pour écrire du code propre, et les orchestrateurs gaspillaient plusieurs appels d'outil `read_file` à charger de maigres checklists.
- **Pourquoi elle est devenue une règle unique :** la qualité du code est un **invariant**, pas une étape facultative du workflow. Chaque ligne de code écrite par l'agent doit, par défaut, respecter Lean SOLID, comporter des commentaires à forte valeur informative et rester allégée selon YAGNI.
- **Solution concrète et valeur :** regroupe les trois phases en une seule règle toujours active (`rules/code-hygiene.md`) :
  1. **Avant le code (Lean SOLID) :** remet en cause les abstractions inutiles (*« Cette interface a-t-elle vraiment 2 implémentations ou plus ? »*).
  2. **Pendant le code (documentation « pourquoi » uniquement) :** proscrit les commentaires qui paraphrasent la syntaxe ; exige que chaque affirmation causale d'un commentaire soit vérifiée par rapport aux lignes de code réelles.
  3. **Après le code (simplification YAGNI) :** aplatit les imbrications profondes avec des clauses de garde, supprime les logs de débogage (`Log.d`) et interdit d'élargir la visibilité à `public` uniquement pour les tests.

---

## 3. Études de cas approfondies : les skills principales

### 3.1. `plan-feature` — Maîtriser les spécifications ambiguës
- **Problème rencontré sur le terrain :** les exigences produit arrivent éparpillées entre tickets Jira, fichiers de design Figma et discussions Slack. Lorsqu'on demande à un agent IA d'« implémenter cette fonctionnalité », il commence souvent à coder immédiatement sur des hypothèses non vérifiées, ou génère 4–5 documents de planification fragmentés qui imposent une fatigue cognitive à l'équipe.
- **Pourquoi la skill est née :** pour imposer une architecture de planification légère en 1 seul fichier (`plans/<EPIC>/PLAN.md`).
- **Solution concrète et valeur :** réconcilie en amont les sources contradictoires, documente des questions ouvertes explicites et autonomes avec des extraits Slack prêts à copier-coller, normalise les User Stories en critères d'acceptation selon le Triangle d'anomalies et recense les risques techniques avant toute génération de code.

### 3.2. `plan-slicing` — Éliminer les PR monolithiques et les hallucinations de planification (découpage JIT en 3 niveaux)
- **Problème rencontré sur le terrain :** les gros epics confiés à l'IA échouent de deux façons : (1) en générant des PR massives de plusieurs milliers de lignes, impossibles à relire, ou (2) en demandant à l'IA d'analyser toute la base de code et de planifier d'emblée, en une seule session, les micro-détails de plus de 20 étapes, ce qui dilue son attention et provoque de graves hallucinations.
- **Pourquoi la skill est née :** pour découper les fonctionnalités complexes en slices verticales indépendantes grâce à une **planification progressive Just-In-Time (JIT) en 3 niveaux** répartie sur des sessions isolées (`init <EPIC>` $\to$ `plan <slice-id>` $\to$ `step <slice-id> <step-id>`).
- **Solution concrète et valeur :**
  1. **Niveau 1 (`init <EPIC>` — session du Lead) :** génère un `CONTRACT.md` figé (interfaces/mocks partagés) et un tableau de synthèse des slices de haut niveau dans `PLAN.md §4` (`NOT PLANNED`), puis efface le contexte (`/clear`).
  2. **Niveau 2 (`plan <slice-id>` — session du responsable de la slice) :** la personne qui prend en charge une slice ouvre une session neuve pour découper *uniquement cette slice* en un plan de 3–5 étapes (`step-01..step-05` : objectif + AC uniquement), puis efface le contexte (`/clear`).
  3. **Niveau 3 (`step <slice-id> <step-id>` — 1 étape = 1 session neuve = 1 MR) :** chaque étape s'exécute dans sa propre session vierge, qui analyse la base de code juste à temps pour micro-planifier et coder uniquement cette étape ($\le 300$ lignes par MR).

### 3.3. `code-domain` — Isoler les règles métier du code legacy
- **Problème rencontré sur le terrain :** les bases de code Android legacy contiennent souvent des « God Activities » de plus de 1 500 lignes ou des ViewModels obèses dans lesquels requêtes de base de données, appels au SDK Android (`Context`, `SharedPreferences`) et calculs métier cruciaux sont enchevêtrés. Lorsqu'on leur demande de modifier ou de refactoriser ce code, les agents IA hallucinent souvent des API Android inexistantes, interprètent mal les états du cycle de vie Android ou introduisent des régressions subtiles.
- **Pourquoi la skill est née :** conçue à l'origine pour **isoler les règles métier pures de l'architecture Android legacy dans une couche de domaine en Kotlin pur**, tout en sachant quand se passer entièrement de cette couche pour un simple CRUD.
- **Solution concrète et évolution :** extrait la logique dans des Entities, des UseCases et des Sealed Class Errors en Kotlin pur, sans aucune dépendance au framework Android, après le passage d'une porte d'approbation humaine explicite. Elle constitue la colonne vertébrale architecturale du pipeline : elle fournit des contrats propres à `plan-slicing`, des frontières déterministes à `guard-blast` et des scénarios explicites à `test-author`.

### 3.4. `test-hunter` — Investigation des défauts disciplinée et en lecture seule
- **Problème rencontré sur le terrain :** face à un rapport de bug ou à une stack trace, la plupart des agents IA commencent immédiatement à modifier des fichiers sur la base de suppositions superficielles. Ces modifications par tâtonnement polluent l'historique git et introduisent de nouveaux bugs.
- **Pourquoi la skill est née :** pour imposer une séparation stricte entre le *diagnostic* et l'*implémentation*.
- **Solution concrète et valeur :** un agent d'investigation strictement en lecture seule. Il analyse les tickets Jira, les stack traces, les logs et le flux du code sans toucher à un seul fichier, et produit un rapport `DIAGNOSIS` formel qui identifie le mécanisme à l'origine du problème, les conditions de déclenchement et les fichiers concernés.

### 3.5. `guard-blast` — Maîtrise du rayon d'impact et prévention des régressions
- **Problème rencontré sur le terrain :** lors de la correction d'un défaut ou de l'adaptation à un delta de PRD en cours de sprint, les agents modifient souvent des modules voisins qui n'étaient pas censés être touchés, ce qui provoque des régressions silencieuses dans toute l'application.
- **Pourquoi la skill est née :** pour empêcher la dérive du périmètre et établir un périmètre de sécurité déterministe autour des modifications.
- **Solution concrète et valeur :** fonctionne selon deux modes :
  - *Mode 1 (delta de spécification/design) :* analyse les changements entre versions des exigences et revérifie le travail déjà terminé.
  - *Mode 2 (rayon d'impact d'un correctif de bug) :* établit une **liste blanche (Allowlist)** stricte de fichiers modifiables (en interdisant toute modification ailleurs) et en déduit une matrice de tests de régression à forte valeur, fondée sur les niveaux de risque réels (niveau 1 direct $\to$ niveau 3 système).

### 3.6. `test-author` — Rédaction déterministe de tests Maestro
- **Problème rencontré sur le terrain :** écrire manuellement des tests mobiles de bout en bout est lent, et les tests bruts générés par l'IA échouent souvent à cause de coordonnées de tap codées en dur, de sélecteurs d'accessibilité manquants ou de délais fragiles (`sleep`).
- **Pourquoi la skill est née :** pour générer des flows de test d'UI Maestro robustes et déterministes à partir des critères d'acceptation du PRD ou des étapes de reproduction d'un bug.
- **Solution concrète et valeur :** impose des répertoires de domaine sémantiques (par ex. `01-order-list/`), un nommage standardisé (`ac-01-display-all-orders.yaml`), des hiérarchies de sélecteurs robustes (en privilégiant les ID d'accessibilité et le texte plutôt que les coordonnées), et valide les flows statiquement via `validate-flow.py`.

### 3.7. `test-runner` — Automatisation à grand volume sur appareil et retour en temps réel
- **Problème rencontré sur le terrain :** les vraies suites de régression mobiles contiennent des centaines de tests (~270 éléments). Les exécuter via des appels d'outils LLM séquentiels brûle des centaines de milliers de jetons, et les exécutions en arrière-plan sans sortie de terminal en direct laissent les développeurs se demander si les tests sont bloqués.
- **Pourquoi la skill est née :** pour fournir un exécuteur natif unifié (`suite-runner.py`) sans aucune fuite de jetons LLM, avec des presets de mode et un retour visuel en direct.
- **Solution concrète et valeur :** introduit 4 presets simplifiés (`-m repro`, `step`, `regression`, `smoke`), diffuse des mises à jour ANSI en temps réel directement dans un terminal externe, capture automatiquement les captures d'écran et les hiérarchies d'UI en cas d'échec, mesure les dp/couleurs Figma via `device.py` et suit la consommation de jetons de l'IA via `token-usage.py`.

### 3.8. `flow-bug` — Orchestrateur en boucle fermée du cycle de vie d'un bug
- **Problème rencontré sur le terrain :** le processus traditionnel de correction de bugs est fragmenté : un développeur diagnostique dans un outil, teste sur un appareil, écrit le code dans un IDE, effectue des vérifications manuelles et rédige une description de PR. Le contexte se perd à chaque passage d'une étape manuelle à l'autre.
- **Pourquoi la skill est née :** un orchestrateur en une seule commande qui automatise tout le cycle de vie d'un bug (Comprendre $\to$ Corriger $\to$ Prouver $\to$ Rapporter ; c'est l'utilisateur qui commite).
- **Solution concrète et valeur :** enchaîne 5 skills (`test-hunter` $\to$ `guard-blast` $\to$ `test-author` $\to$ `test-runner` $\to$ `ship-mr`) sous la règle toujours active `code-hygiene`, dans un workflow avec état et reprenable (`plans/<TICKET>/flow-bug.md`), en ne sollicitant une revue humaine qu'à 3 portes critiques.

### 3.9. `ship-mr` — Audit rigoureux des Merge Requests et constitution des preuves
- **Problème rencontré sur le terrain :** les développeurs comme les agents IA produisent souvent des descriptions de PR vagues (par ex. « Fix ticket 123 ») sans confronter les diffs git aux exigences du ticket, ce qui ralentit les revues et laisse passer des affirmations non vérifiées.
- **Pourquoi la skill est née :** pour garantir que chaque Merge Request est minutieusement auditée et étayée par des preuves de test concrètes avant sa soumission.
- **Solution concrète et valeur :** audite le diff git de l'arbre de travail (≤300 lignes), vérifie les affirmations causales des commentaires/commits par rapport au code inspecté, contrôle la couverture de tests et le respect de la liste blanche, et rédige des messages de commit conventionnels (c'est l'utilisateur qui commite) accompagnés d'une documentation de MR structurée.

---

## 4. L'évolution synergique

Si chaque composant a d'abord été développé pour résoudre un goulot d'étranglement isolé, leur véritable puissance est apparue une fois qu'ils ont été connectés :
- `code-hygiene` agit comme une conscience toujours active qui garde chaque diff léger, auto-documenté et exempt de surcharge spéculative.
- Une fois les règles métier isolées dans des UseCases en Kotlin pur via `code-domain`, `guard-blast` calcule des rayons d'impact sans aucune fuite, `plan-slicing` définit des contrats de mock propres, et `test-author` + `test-runner` vérifient le comportement sur appareil sans gaspiller le moindre jeton.
