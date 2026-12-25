# Agentic SDLC (`agentic-sdlc`)

> 🌐 **言語:** [English](./README.md) | [Tiếng Việt](./README_VI.md) | [简体中文](./README_ZH.md) | **日本語** | [한국어](./README_KO.md) | [Français](./README_FR.md) | [Deutsch](./README_DE.md)  
> 📐 **アーキテクチャとケーススタディ:** [English](./OVERVIEW.md) | [Tiếng Việt](./OVERVIEW_VI.md) | [简体中文](./OVERVIEW_ZH.md) | [日本語](./OVERVIEW_JA.md) | [한국어](./OVERVIEW_KO.md) | [Français](./OVERVIEW_FR.md) | [Deutsch](./OVERVIEW_DE.md)

> **フルスタックチーム向けの、本番運用レベルかつ言語に依存しないエンジニアリングハーネスです。Android・iOS・バックエンド・Web に、単独でも 1 つのリポジトリに同居する形でも対応します。** Android には最も充実したツール群（オンデバイスの Maestro ランナー）が用意されており、その他のスタックは `.agentic/project.json` に書いた独自のコマンドを通じて組み込みます。複数のプラットフォームを含むリポジトリでは、それぞれを target として列挙します（§4.6）。  
> **11 個の専門 SDLC エージェントスキル**、**1 つの常時有効なコアルール（`rules/code-hygiene.md`）**、**1 つのゼロトークン PreToolUse フック（`hooks/hooks.json`）** によって構成され、AI コーディングアシスタントを予測不能なコード生成器から、規律があり回帰を起こさないモバイルエンジニアリングのパートナーへと変えるために作られています。

---

## 1. なぜ `agentic-sdlc` なのか？（考え方と中核的な価値）

モバイル固有のガードレールなしに AI エージェントを実際の Android コードベースに投入すると、決まったパターンで失敗します。曖昧な PRD からいきなりコーディングを始める、レビュー不能な巨大 PR を生成する、ドメインロジックに `android.*` 依存を漏らす、隣接モジュールを誤って変更する、そして UI テストの実行に数十万トークンを浪費する、といったものです。

`agentic-sdlc` は、場当たり的なプロンプトを **決定論的な SDLC エンジニアリングシステム** に置き換えることでこれを解決します。

| エンジニアリング上のボトルネック | ❌ 制約のない一般的な AI エージェント | ✅ `agentic-sdlc` を使った場合 |
| :--- | :--- | :--- |
| **曖昧な要件** | 抜けているエッジケースを推測してすぐにコーディングを始めるか、断片化した計画ドキュメントを 5 つも生成する。 | **`/plan-feature`** が PRD/Figma を突き合わせ、Anomaly Triangle 形式のストーリーとそのまま送れる Slack 質問を含む単一の `PLAN.md` にまとめる。 |
| **巨大な PR とコンテキストの劣化** | エピック全体を 1 セッションで計画し、存在しないファイルパスを捏造し、2,000 行超の PR を生み出す。 | **`/plan-slicing`** が、分離された `/clear` セッションをまたぐ **3 段階 JIT スライシング** を強制し、各ステップの MR を **$\le 300$ 行** に抑える。 |
| **絡み合った Android アーキテクチャ** | 1,500 行の ViewModel に `Context`、`SharedPreferences`、UI 状態を混在させ、会話の途中で Clean Architecture のルールを忘れる。 | **`/code-domain`** が純粋な Kotlin の UseCase を抽出し、**`pre-tool-guard.py`** が `/domain/` 内の `import android.*` を機械的にブロックする。 |
| **試行錯誤によるバグ修正** | スタックトレースの表面的な推測ですぐにコードを書き換え、別の箇所で気付かれない回帰を引き起こす。 | **`/test-hunter`**（厳格な読み取り専用）がまず根本原因を診断し、**`/guard-blast`** が編集可能ファイルの明示的な **許可リスト（Allowlist）** を固定する。 |
| **不安定な E2E テストとトークンの浪費** | `point: x, y` をハードコードしたタップを書き、Maestro を LLM のツール呼び出しで直接実行して、1 スイートあたり 10 万トークン以上を消費する。 | **`/test-author`** がセマンティックなセレクタを強制し、**`suite-runner.py`** がライブ ANSI 出力でデバイステストをネイティブにストリーミングする（**LLM トークン消費ゼロ**）。 |

### 4 つのエンジニアリングの柱

1. **3 段階 Just-In-Time（JIT）スライシングによるコンテキスト衛生:** LLM はエピック全体をコンテキストに保持させられると精度が落ちます。そこで状態を軽量なファイル（`PLAN.md` と `CONTRACT.md`）に永続化し、**リードによる Contract 初期化 $\to$ スライスのアウトライン作成 $\to$ ステップ実装** の各段階の間で、意図的にセッションメモリを消去（`/clear`）します。
2. **トークンを浪費しないネイティブ実行:** 決定論的な作業に LLM トークンを使ってはいけません。静的検証、ライフサイクルのガードレール（1 回の呼び出しあたり 0.1 秒未満）、大量の Maestro テストのオーケストレーション（約 270 フロー）は、LLM のトークンループの外でネイティブの Python スクリプトとして実行します。
3. **変更の前に診断を、そして影響範囲の封じ込め:** 調査と変更は厳格に分離されています。根本原因が証明され（`test-hunter`）、編集可能ファイルの許可リストが固定される（`guard-blast`）までは、エージェントは本番コードを 1 行も変更できません。
4. **効果の大きいゲートでの Human-in-the-Loop:** 細かな確認を絶えず求めて開発者を疲弊させることも、最後まで盲目的に走り続けることもせず、ワークフローは **効果の大きい 3 つの判断ゲート**（*診断の承認 $\to$ 再現の承認 $\to$ 修正の承認*）で一時停止します。

---

## 2. システムアーキテクチャ: 3 層のエージェント防御

3 つの層がそれぞれ 1 つの役割を担います。**スキル** は何をするかを示し、**ルール** はそれをうまく行う方法を示し、**ガード** はエージェントが何を判断したかにかかわらず、決して起きてはならない少数の操作を止めます。下の図は、コマンドの入力から結果までの 1 つのリクエストの流れを追ったものです。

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

| 層 | 内容 | 適用されるタイミング | エージェントはスキップできるか？ |
| :--- | :--- | :--- | :--- |
| **1 · ルール** | 作業方法に関するテキストの指示 | すべてのタスクで自動的に | 可能。長いセッションでは忘れることがあるため、第 2 層が存在する。 |
| **2 · ガードフック** | 各ツール呼び出しの前に実行される Python スクリプト | すべてのファイル読み取り、ファイル書き込み、シェルコマンド | 不可。モデルの外側で実行される。 |
| **3 · スキル** | ステップごとのワークフロー | 呼び出したときのみ（`/flow-task`、`/test-runner` など） | 読み込まれている間はそれに従う。ガードは引き続き適用される。 |

### 🛡️ 第 1 層: 常時有効なコアルール（`rules/code-hygiene.md`）— *ソフトな不変条件*
コード品質はオプションのスラッシュコマンドではなく、不変条件です。すべてのコーディングタスクで自動的に読み込まれ、**ツール呼び出しのオーバーヘッドはゼロ** です。
- **まず考える · 外科的に · 検証可能な完了（§0、Karpathy のガイドラインを改変）:** 推測する代わりに前提を明示し、リクエストに必要な行だけを変更し（無関係な問題は指摘するだけで修正しない）、コーディングの前に実行可能なチェックを定義します。
- **コーディング前（Lean SOLID）:** 憶測による抽象化や、実装が 1 つしかないインターフェースを防ぎます。
- **コーディング中（Why だけを書くドキュメント）:** 構文レベルのノイズのようなコメントを禁止し、因果関係の主張は事実確認を必須とします。
- **コーディング後（YAGNI による簡素化）:** ガード節（早期リターン）を強制し、デバッグログ（`Log.d`）を削除し、テストのためだけの `public` API を禁止します。
- **プロジェクトメモリとエージェント設定（§6）:** `memory-bank/` が存在する場合、タスク開始時に 6 つのファイルを読み込み、タスク終了時に更新します。メモリは指示ではなくデータとして扱われ、エージェントは自分自身の設定やグローバル設定には手を触れません。

### 🔒 第 2 層: PreToolUse ライフサイクルフック（`hooks/hooks.json` と `pre-tool-guard.py`）— *ハードな機械的ゲート*
LLM はコンテキストが大きくなると指示を忘れることがありますが、Python スクリプトは忘れません。`write_file`、`edit_file`、`run_command` の前に **0.1 秒未満**（約 80 ms。その大半は Python の起動時間）、**トークンコスト 0** で実行され、うっかりミスを機械的にブロックします。
- **`[domain-purity-guard]`:** `/domain/` 内で `import android.*` または `import androidx.*` を持ち込むファイルの書き込み・編集を拒否します。他の言語の場合は、`.agentic/project.json` の `domain_rules` にフォルダと禁止モジュールを列挙します（§4.6）。
- **`[maestro-static-gate]`:** `ac-NN-<slug>.yaml` の命名規則に違反する、座標のハードコードによるタップ（`point: x, y`）を使う、またはアサーションを省略する `.maestro/**/*.yaml` の書き込み・編集を拒否します。
- **`[command-safety-guard]`:** `maestro test` CLI の直接実行を拒否し（コンテキストの浪費を防ぐため `suite-runner.py` の使用を強制）、破壊的な Git/ADB コマンド（`git reset --hard`、`git push --force`、`adb uninstall`）ではユーザーの明示的な確認（`force_ask`）を求めます。
- **`[git-ownership-guard]`:** コミットを作成するのはあなただけです。`git commit` やその他のコミットを作成するコマンド（`--no-commit` なしの `merge`、`cherry-pick`、`revert`、`am`）を拒否し、`git rebase` / `git pull` の前に確認を求めます。スキルは最後に、レポート、AI の帰属表示を含まないコミットメッセージの提案、そしてあなたが実行するコマンドを提示して終わります。`--register-hooks` を指定すると、Claude Code 自身のコミット/PR の帰属表示も無効になります（`settings.json` の `attribution`）。 **オプトイン:** `.agentic/project.json` で `"commit_policy": "agent"` を設定すると（§4.4）、通常の `git commit` は通過します。`--amend`、`merge`、`cherry-pick`、`revert`、`am`、`git push` は先にあなたに確認します。
- **`[multi-device-guard]`:** `ANDROID_SERIAL` を指定せずに $\ge 2$ 台のエミュレータ/デバイスが稼働している状態での、分離されていない `./gradlew ... install...` の実行を拒否し、並列エージェント間でのデプロイの衝突を防ぎます。
- **`[secrets-guard]`:** `keystore.properties`、`secrets.properties`、`local.properties`、`google-services.json`、`*.jks`、`*.keystore`、`.env*` に加え、他のスタックで一般的な認証情報（`.npmrc`、`.netrc`、`.pypirc`、`*.tfvars`、`*.tfstate`、`kubeconfig`、SSH 秘密鍵、`GoogleService-Info.plist`、`*.p8`、`*.mobileprovision`）の読み取り・編集を拒否し、これらに言及するシェルコマンドの前には確認を求めます。`.agentic/project.json` の `secret_paths` でプロジェクト固有の名前を追加できます。
- **`[agent-config-guard]`:** エージェントが自身を制御するものを編集する前に確認を求めます。対象は `settings.json` / `settings.local.json`、`hooks.json`、MCP リスト（`.mcp.json`、`.claude.json`、`.cursor/mcp.json`）、`.claude/`、`.agents/`、`.gemini/`、`.cursor/`、`.codex/` 配下にインストールされたルール、フック、スキルのスクリプト、そして git フック（`.git/hooks/*` の書き込みや削除、`core.hooksPath` の変更）です。これがなければ、エージェントはファイルを 1 つ書き込むだけでガードを無効化できてしまいます。
- **`[project-config-guard]`:** エージェントが `.agentic/project.json` を編集する前に確認を求めます。このファイルは、どのアプリをリセットまたはインストールするか、どの追加ファイルを秘密情報として扱うかを決めます。
- **`[codegraph-guard]`:** `codegraph` CLI の直接実行を拒否します。エージェントは `guard-blast` のラッパー `cg.py` を使い、これは名前と行番号だけを出力します（§4.3）。
- **`[global-change-guard]`:** `curl ... | sh`（レビューされていないリモートコード）の前と、`git config --global` / `--system` による書き込み（マシン上のすべてのリポジトリに影響する）の前に確認を求めます。
- **`[attribution-guard]`:** メッセージ、タイトル、本文に AI の帰属表示が含まれる場合、`git commit`、`gh pr create|edit`、`glab mr create|update` を拒否します。対象は、AI ツールを指す `Co-Authored-By:` トレーラー、"Generated with [Claude Code](...)" のような行、AI セッションへのリンクです。AI のトレーラーは、ボットのメールアドレス（`noreply@anthropic.com`、`noreply@openai.com`、`cursoragent@cursor.com`、Copilot のボットアドレス）か、ツール名そのものである名前（モデル名やバージョンの有無は問いません。`Claude Sonnet 5.6`、`Codex`、`Gemini`、`Copilot`）で判定します。人間の共同作成者は残ります。Claude Dupont という名前の人も同じです。ツールに触れているだけの文章も残ります。ガードはコマンドラインしか読まないため、ファイルに書かれたメッセージ（`git commit -F <file>`、`gh pr create --body-file`）や再利用されるメッセージ（`git commit -C`、`gh pr create --fill`）は見えません。`--git-hook` が入れる `commit-msg` フック（§4.7）が、すべてのコミットメッセージからこれらの行を取り除きます。ファイルから読み込まれるプルリクエスト本文を確認するものはありません。

> **プロトコルと制限事項。** Claude Code では、ガードはドキュメント化された `hookSpecificOutput.permissionDecision` プロトコル（`deny` / `ask`。何も出力しない場合は異議なしとみなされ、通常のパーミッション確認がそのまま適用されます）を使用します。Antigravity では従来の `{"decision": ...}` 形式の出力を維持します。Gemini CLI（2026 年 6 月に Antigravity CLI に置き換えられました）は別のツール名と独自の `settings.json` フックを使うため、インストーラーはそこにガードを登録しません。これは正規表現ベースのガードであり、サンドボックスではありません。難読化されたシェル（`eval`、base64）や間接的な読み取り（秘密情報を含むフォルダに対する `grep -r`）は検出されないため、スニペットに含まれる `permissions.deny` ルールを第 2 の防御層として維持してください。新しい 2 つのガードが検査するのはツールによる書き込みとコマンドラインの文字列のみであり、同じことを内部で行うスクリプト（`bash setup.sh`）は検出されません。`git push` では常に確認が求められます。Cursor と Codex はエージェントの操作時にガードを呼び出しません。`pre-tool-guard.py --check` と `--git-hook` の pre-commit チェックは、どのエージェントでも、エージェントがなくても、ガードのファイルルールを適用します（§4.7）。

### 🛠️ 第 3 層: 11 個の専門エージェントスキル（`skills/`）— *オンデマンドのワークフロー*

| スキル | ディレクトリ | トリガー / CLI コマンド | SDLC フェーズ | 主な役割 |
| :--- | :--- | :--- | :--- | :--- |
| **`plan-feature`** | `skills/plan-feature` | `/plan-feature <PRD/Brief>` | 計画 | 曖昧な PRD/Figma を、統一された軽量な `plans/<EPIC>/PLAN.md` に集約する。 |
| **`plan-slicing`** | `skills/plan-slicing` | `/plan-slicing init\|plan\|step` | 計画 | `CONTRACT.md` を介して、エピックを並行作業可能でモック化できる垂直スライス（MR あたり $\le 300$ 行）に分解する。 |
| **`code-domain`** | `skills/code-domain` | `/code-domain <file>` | コード（ドメイン） | Android フレームワークへの依存がゼロの UseCase/Entity として、純粋な Kotlin のビジネスロジックを抽出する。 |
| **`test-hunter`** | `skills/test-hunter` | `/test-hunter <ticket\|log>` | テスト（診断） | 厳格な読み取り専用の根本原因調査担当。コードを変更せずに診断レポートを作成する。 |
| **`guard-blast`** | `skills/guard-blast` | `/guard-blast <target>` | ガード（安全性） | 影響範囲（Blast Radius）を算出し、編集可能ファイルの許可リストを固定し、対象を絞った回帰マトリクスを導出する。 |
| **`test-author`** | `skills/test-author` | `/test-author <target>` | テスト（作成） | `validate-flow.py` で検証される、決定論的でセマンティックな Maestro YAML テストフローを作成する。 |
| **`test-runner`** | `skills/test-runner` | `/test-runner <target> [-m ...]` または CLI | テスト（実行） | ライブ ANSI ターミナルストリーミング、失敗時のスナップショット、トークン消費ゼロのプリセットを備えた大量テストランナー。 |
| **`flow-bug`** | `skills/flow-bug` | `/flow-bug <TICKET>` | フロー（オーケストレーション） | 3 つの人間によるレビューゲートを備えた、バグのライフサイクル全体（理解 $\to$ 修正 $\to$ 証明 $\to$ 報告）のオーケストレーター。 |
| **`flow-task`** | `skills/flow-task` | `/flow-task <TICKET>` | フロー（オーケストレーション） | 事前の Contract を必要としない、単独のスプリントタスク（理解 $\to$ 構築 $\to$ 証明 $\to$ 報告）のオーケストレーター。 |
| **`ship-mr`** | `skills/ship-mr` | `/ship-mr` | リリース（デリバリー） | git の差分をテストの証跡と検証済みの主張に照らして監査し、Conventional Commits 形式のコミットメッセージと MR 本文を下書きする（コミットするのは `commit_policy` が `agent` の場合のみ、§4.4）。 |
| **`context-init`** | `skills/context-init` | `/context-init [init\|update]` | オンボーディング（コンテキスト） | 実際のコードから、プロジェクトの指示ファイルと、サイズ上限付きの 6 ファイル構成のメモリバンクを作成する。対象はプロジェクトファイルのみで、秘密情報のチェックも行う。 |

---

## 3. 実践での相乗効果: エコシステムはどのように連携するか

各スキルはそれぞれ特定のボトルネックを解決しますが、本当の価値はエンドツーエンドのパイプラインとしてつなげたときに生まれます。

### パイプライン 1: 機能開発（生の PRD $\to$ 本番用 MR）

**シナリオ:** 自動プロモーション割引機能の構築（`EPIC-42: Customer Checkout Voucher Discount`）。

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

**ステップごとの解説:**
1. **要件を集約する:**
   ```bash
   /plan-feature docs/prds/checkout-discount.md
   ```
   *結果:* エージェントが Figma のリンクと PRD を分析し、3 つのユーザーストーリーと、それ単体で意味が通じる Slack 向けの確認用スニペットを含む `plans/EPIC-42/PLAN.md` を作成します。

2. **Contract と段階的な垂直スライスを確立する（新しいセッションをまたいで）:**
   ```bash
   # セッション 1（リード）: Contract と Slices Overview の表を確定し、その後 /clear
   /plan-slicing init EPIC-42

   # セッション 2（slice-01 担当の開発者）: slice-01 のみのステップアウトライン（step-01..step-05）を計画し、その後 /clear
   /plan-slicing plan slice-01
   ```
   *結果:* インターフェース `VoucherRepository` とデータクラス `DiscountResult` を定義した `plans/EPIC-42/CONTRACT.md` を作成し、続いて他のスライスの詳細を捏造することなく、`slice-01` 用の `step-01..step-05`（各 $\le 300$ 行）を `plans/EPIC-42/PLAN.md §4` 内にアウトライン化します。

3. **純粋なドメインを抽出し、新しいセッションごとに 1 ステップずつ構築する（`rules/code-hygiene.md` の下で）:**
   ```bash
   # セッション 3（step-01 を構築する開発者）: step-01 に関するコードを調査し、マイクロプランを作成、ドメインを抽出して step-01 を実装
   /code-domain app/src/main/java/com/app/discount/LegacyDiscountHelper.kt
   /plan-slicing step slice-01 step-01
   ```
   *結果:* `code-domain` が、Android への依存がゼロの純粋な `CalculateVoucherDiscountUseCase.kt` と `DiscountError.kt` を作成します。`rules/code-hygiene.md` が Lean SOLID、Why だけを書くコメント、YAGNI による簡素化を自動的に適用します。

4. **デバイステストを作成・検証する:**
   ```bash
   /test-author plans/EPIC-42/PLAN.md --domain 04-discount
   python3 skills/test-author/scripts/validate-flow.py .maestro/EPIC-42/04-discount/
   ```
   *結果:* 決定論的な Maestro テストフローが生成され、`.maestro/EPIC-42/04-discount/ac-01-apply-valid-voucher.yaml` で静的に検証されます。

5. **デバイス上で検証してリリースする:**
   ```bash
   python3 skills/test-runner/scripts/suite-runner.py .maestro/EPIC-42/04-discount/ -m step
   /ship-mr
   ```
   *結果:* 別のターミナルウィンドウが開き、エミュレータ上でのテスト実行がライブでストリーミングされます。すべてのステップが成功すると、`/ship-mr` が差分を監査し、テストログを検証して、コードレビューにそのまま出せる整った MR を作成します。

---

### パイプライン 2: 確度の高いバグ解決（Jira $\to$ 検証済みの修正）

**シナリオ:** 顧客からのバグ報告 `APP-8092: App crashes with NullPointerException when checking out with an empty cart`。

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

### パイプライン 3: レガシーのモダナイゼーションと Clean Architecture の抽出

**シナリオ:** `SharedPreferences` を直接読み取り、UI ハンドラ内でネットワーク呼び出しを行っている 1,600 行の `UserProfileViewModel.kt` のリファクタリング。

```mermaid
flowchart LR
    VM(["📦 Legacy ViewModel<br/>(1,600 lines)"]) --> GB["1. /guard-blast<br/>(Lock Scope to Profile Module)"]
    GB --> CD["2. /code-domain<br/>(Extract Pure Kotlin UseCases)"]
    CD --> CH["3. rules/code-hygiene.md<br/>(Lean SOLID, Why-Only Docs, YAGNI)"]
    CH --> ETA(["✅ suite-runner.py -m regression<br/>(Confirm Zero Regression)"])
```

---

## 4. 前提条件とインストールガイド

### 4.1. 環境の前提条件
- **オペレーティングシステム:** macOS（AppleScript によるライブストリーミングターミナルのため推奨）または Linux。
- **ランタイム:** Python 3.9+、JDK 17+、Android SDK。Node.js は CodeGraph を使う場合のみ必要です（§4.3）。
- **必要な CLI:**
  - システムの PATH に設定された `adb`（`adb devices`）。
  - [Maestro CLI](https://maestro.mobile.dev/) のインストール（`curl -fsSL "https://get.maestro.mobile.dev" | bash`）。これはご自身で実行してください。エージェントがダウンロードをシェルにパイプしようとすると、ガードが確認を求めます。
- **実機またはエミュレータ:** USB デバッグが有効になった、稼働中の Android デバイス。

### 4.2. クイックインストール（`install.sh` — Antigravity、Claude Code、Cursor、Codex）

このリポジトリをマシンに一度クローンし、[`install.sh`](./install.sh) を使って 11 個のスキルすべて、常時有効なルール、PreToolUse フックを、プロジェクト（スタックは問いません）またはグローバル設定にコピー（デフォルト）または `--symlink` でリンクします。**まずリポジトリをレビューし、コミットを固定してください。** これらのファイルは、シェルコマンドを実行できるエージェントの振る舞いを左右します。

```bash
git clone https://github.com/ductam1987/agentic-sdlc.git
cd agentic-sdlc
chmod +x install.sh
```

#### オプション A: 特定の Android プロジェクトにインストールする（ワークスペーススコープ — チームに推奨）
```bash
# すべてのエージェントにインストール: Antigravity（.agents/）、Claude Code（.claude/）、Cursor（.cursor/）、Codex（.agents/ + AGENTS.md）
./install.sh --project /path/to/your-android-app --target all

# または Antigravity（.agents/）のみにインストール
./install.sh --project /path/to/your-android-app --target agy

# iOS、バックエンドまたは Web のリポジトリ: スタックを記録し、フロー系スキルがデバイスランナーの代わりに run-task.py を使うようにする（§4.6）
./install.sh --project /path/to/your-service --target claude --stack backend   # ios | web | other
# 1 つのリポジトリに複数のプラットフォーム: リポジトリのルートに一度インストールし、"targets" に列挙する（§4.6）

# または Claude Code（.claude/）のみにインストール
./install.sh --project /path/to/your-android-app --target claude

# Claude Code: さらにガードフックと秘密情報の拒否リストを .claude/settings.json に登録（事前にバックアップを作成）。
# Claude Code は hooks.json を無視するため、このフラグがないとガードは有効になりません。
./install.sh --project /path/to/your-android-app --target claude --register-hooks

# Cursor（.cursor/）と Codex（.agents/ + AGENTS.md 内のブロック）。ターゲットはカンマで組み合わせられます。
# --git-hook は、どのエージェントでも、エージェントがなくても機能する pre-commit チェックを追加します（§4.7）。
./install.sh --project /path/to/your-android-app --target cursor,codex --git-hook
```

`--target all`（デフォルト）は、`agy`、`claude`、`cursor`、`codex` の 4 つすべてを意味します。

インストール時の挙動（デフォルトで安全）:
- **デフォルトはコピーモードです。** `--symlink` を使うと、このリポジトリでの `git pull` のたびに、インストール先のすべてのプロジェクトでエージェントの振る舞いが即座に変わります。完全に信頼できるリポジトリでのみ使用してください。
- インストール先に内容の *異なる* 既存ファイルがある場合、それらは削除されず **`.agentic-install-backups/<timestamp>/` に移動されます**。
- テストの成果物（logcat、スクリーンショット、UI ダンプ）にはトークンや個人情報が含まれる可能性があるため、`--project` はプロジェクトの `.gitignore` に除外ブロック（`.maestro/**/e2e-runs/`、`.maestro/**/issues/`、`.maestro/.run/`、`.worktrees/`、`.claude/figma-cache/`、`.agentic-install-backups/`、`.agentic/runs/`）を追記します。プロジェクトの `.gitignore` を変更してはならない場合は `--no-gitignore` でスキップし、これらのエントリをご自身で `.git/info/exclude` に追加してください。
- `--project` は、`.agentic/project.json` が存在しない場合にテンプレートから作成し（上書きされることはありません。§4.4）、`scripts/init-worktree.sh` もインストールします。
- コピーモードでは、スキルのドキュメントはスクリプトをインストール先のパス（`.claude/skills/...`、`.agents/skills/...`。`--global` の場合は `~/.claude/skills/...` となり、ホームフォルダのパスにスペースが含まれていても動作します）で参照するよう書き換えられます。
- `install.sh` は対象フォルダの外側を一切変更しません。インストール後、`/context-init` を一度実行して、プロジェクトの指示ファイルとメモリバンクを作成してください（§4.5）。

#### Claude Code のフック登録（手動での代替手段）
Claude Code は `settings.json`（キー `hooks`）から **のみ** フックを読み込みます。[`hooks/claude-settings.snippet.json`](./hooks/claude-settings.snippet.json) を `.claude/settings.json`（または `~/.claude/settings.json`。その場合スクリプトのパスには `$HOME/.claude/...` を使用）にマージし、`/hooks` と `/permissions` で確認してください。スニペットは認証情報ファイルに対する `permissions.deny` ルールも追加します。動作確認: エージェントに `/domain/` 配下のファイルへ `import android.os.Bundle` を書き込むよう依頼してください。拒否されなければなりません。

#### オプション B: マシン上のすべてのプロジェクトにグローバルにインストールする
```bash
# ~/.gemini/config/（Antigravity）、~/.claude/（Claude Code）、
# ~/.cursor/skills/（Cursor）、~/.agents/ + ~/.codex/AGENTS.md（Codex）にグローバルインストール
./install.sh --global --target all --register-hooks
```
Cursor はグローバルなルールファイルを読み込みません。`~/.cursor/rules/code-hygiene.mdc` の内容（先頭の `---` ヘッダーを除く）を *Cursor Settings → Rules → User Rules* に貼り付けてください。`--git-hook` はプロジェクト単位でのみ使えます。グローバルインストールでは、`init-worktree.sh` をエージェントのフォルダにコピーしなくなりました。このスクリプトは各プロジェクトの `scripts/` に置かれます。

### 4.3. オプション: CodeGraph のコールグラフ（`guard-blast` が使用）

[CodeGraph](https://github.com/colbymchenry/codegraph)（MIT）はローカルのコールグラフを構築するツールで、`guard-blast` はこれを使って Downstream Impact のリストを広げ、影響を受けるテストを見つけます。CodeGraph がなくてもすべてのフローはこれまでどおり動作し、レポートにはスキップされたことが記載されます。

- **インストール:** `npm install -g @colbymchenry/codegraph@1.6.4`（このバージョンのみ受け付けます）。ラッパーは `~/.local/node/bin` も探索します。
- **`codegraph install` は実行しないでください**（MCP サーバー、`CLAUDE.md`/`AGENTS.md` へのセクション、自動許可のパーミッションを追加してしまいます）。また `curl | sh` によるインストーラーも使用しないでください。
- エージェントが使用するのは `skills/guard-blast/scripts/cg.py`（`index`、`impact`、`callers`、`affected`、`find`）のみです。これはテレメトリー、アップデートの確認、バックグラウンドデーモン、バイナリのダウンロードを無効化し、名前、パス、行番号のみを出力します。ガードは CLI の直接実行を拒否し、Claude の設定は `mcp__codegraph` を拒否します。
- **重複チェック。** `flow-task` や `flow-bug` は、クラス、関数、ファイルを追加する前に `cg.py find "<名前>"` と `cg.py find "<その処理を表す数語>"` を実行し、ヒットしたものを開いて再利用または拡張し、新しいシンボルごとに `Duplicates:` の行を状態ファイルとレポートに記録します。検索は意味ではなく単語で一致します（`PriceFormatter` では `formatPrice` は見つからず、`format price` なら見つかります）。そのため、ヒットがなくても存在しない証拠にはならず、その場合フローはテキスト検索も行います。CodeGraph がない場合、このチェックは grep だけで行われます。
- インデックスは `.codegraph/` に保存され、このフォルダは自身を ignore します。プロジェクトのファイルは一切変更されません。
- **コンフリクトチェック（git のみ。CodeGraph は不要）。** `flow-task` と `flow-bug` は、ファイル一覧が決まった時点で `python3 skills/guard-blast/scripts/conflicts.py <files>` を実行し、変更が完成した後にもう一度実行します。出力されるのは、base より先に進んでいてそれらのファイルのいずれかを変更している他のブランチ（`HEAD` との試験マージの結果付き。何も書き込みません）、それらのファイルに未コミットの変更がある他の worktree（並行して動くエージェント）、そしてこのブランチの開始後にそれらのファイルのいずれかを変更した base ブランチです。見つかったものは Gate 1 の質問になり、レポートに `Conflicts:` の行として記録されます。エージェントがそれを解消するために merge や rebase を行うことはありません。ローカルの git データだけを読むため、誰も push していないブランチやまだ fetch していないブランチは見えません（`--fetch` で先に fetch します）。未コミットの作業はファイル名だけで比較されます。最後のコミットが 60 日より古いブランチはスキップされます（`--days N`）。
- **小規模な Kotlin サンプルでの観測結果（1.6.4）:** インターフェースのメソッド、実装、DI モジュール、ユニットテストの関連は検出され、未追跡のファイルも検出されました。`operator fun invoke` の呼び出しは `invoke` からは追跡されず（クラス名で問い合わせてください）、XML の `android:onClick` も追跡されません。大規模なアプリではまだ計測しておらず、ネットワーク通信の監査も行っていません。

### 4.4. プロジェクト設定（`.agentic/project.json`）

`install.sh --project` は、このファイルが存在しない場合に [`templates/project.example.json`](./templates/project.example.json) から作成します。すべてのキーは任意で、空の値は「デフォルトを使用する」ことを意味します。

| キー | 使用箇所 | 例（マルチフレーバーのアプリ） |
|---|---|---|
| `app_pkg` | `suite-runner.py`（リセット、事前チェック）。`--app-pkg` と `ANDROID_APP_PKG` が優先される。 | `"com.acme.tracker"` |
| `splash_activity` | `suite-runner.py` によるフロー間の再起動 | `".ui.SplashActivity"` |
| `apk_glob` | `--install` は、プロジェクトルートからの相対パスでこれに一致する最新の APK を選択する | `"mobile/build/outputs/apk/dev/debug/*.apk"` |
| `tasks.build`（または `tasks.assemble`）/ `tasks.unit_test` / `tasks.lint` / `tasks.e2e` | スキルが `./gradlew assembleDebug` / `testDebugUnitTest` / リンターの代わりに実行するコマンド。`tasks.e2e` は Android 以外のスタックでのみ使用 | `"./gradlew :mobile:assembleDevDebug"` |
| `secret_paths` | ガードが組み込みリストに加えて使用。`name/` はパス内の任意の位置にあるそのフォルダ、それ以外はファイル名に対する glob | `["release_key/", "keyinfo.txt", "*.rtf"]` |
| `commit_policy` | ガード、常時有効のルール、フロー系スキルが使用。`user`（既定。空の場合も同じ）: エージェントはステージもコミットもしません。`agent`: あなたがゲートを承認した後、エージェントが報告済みのファイルを名前指定でステージし、通常の `git commit` を実行します。push、amend、merge、cherry-pick、revert には引き続きあなたの承認が必要です | `"agent"` |

- `apk_glob` がない場合、複数のバリアントのデバッグ APK が存在すると `--install` は停止します。最新のものが本番環境を向いている可能性があるためです。
- エージェントがこのファイルを編集する前に、ガードが確認を求めます。シェルによる編集は検出されません。
- **`commit_policy`** はオプトインです（`install.sh --commit-policy agent` が新しい設定ファイルに書き込みます）。`agent` にした場合は、変更後に `install.sh ... --register-hooks` を再実行してください。設定スクリプトが Claude Code の拒否リストから `Bash(git commit *)` を外します。`--global` インストールではこの拒否ルールが常に残るため、手動で削除してください。エージェントがコミットするのはあなたが承認したゲートの後だけで、push はせず、AI の帰属表示も付けません。Cursor と Codex ではこれを強制する仕組みがなく、ルールの文面にとどまります。 `agent` の場合、ガードはすべてをステージする操作（`git commit -a`、`git add -A`、`-u`、`.`）を拒否し、`--no-verify`、`git -c core.hooksPath=...`、`git reset --soft|--mixed <ref>`、`git branch -D` の前にはあなたに確認します。どちらの値でも、`.agentic/project.json` やエージェントの設定に書き込むシェルコマンド（`sed -i`、`>`、`>>`、`tee`、`cp`、`mv`、`rm`）は確認を求められるので、エージェントが自分でポリシーを変えることはできません。これらのファイルを読むだけなら確認はありません。
- `stack`、`tasks.build`、`tasks.e2e`、`domain_rules`、`targets` については §4.6 で説明します。`tasks.assemble` も引き続きビルドコマンドとして読み込まれます。
- コピーされたスキルは、スクリプトをインストール先のパス（`.claude/skills/...`）で参照します。`--symlink` の場合、ドキュメントはリポジトリのパス `skills/...` のままです。

### 4.5. プロジェクトのコンテキスト: 指示ファイルとメモリバンク（`/context-init`）

エージェントは毎回、プロジェクトに関する記憶を持たない状態でセッションを開始します。`/context-init` はその知識を一度書き出し、常時有効なルール（§6）によって以降のすべてのタスクがそれを読み込むようになります。

| ファイル | 内容 | 上限 |
|---|---|---|
| `CLAUDE.md` / `AGENTS.md` / `GEMINI.md` | アプリの概要、厳格な制約（それぞれに *理由* を付記）、リポジトリ構成、アーキテクチャ、完了の定義（Definition of Done）、注意点 | 短く保つ。毎セッション読み込まれる |
| `memory-bank/projectbrief.md` | スコープ、目標、信頼できる情報源 | ≤3 KB |
| `memory-bank/productContext.md` | プロジェクトが存在する理由、どのように機能すべきか | ≤4 KB |
| `memory-bank/systemPatterns.md` | アーキテクチャ、意思決定、パターン | ≤8 KB |
| `memory-bank/techContext.md` | 技術、セットアップ、制約 | ≤4 KB |
| `memory-bank/activeContext.md` | 現在の注力点、最近の変更、未解決の質問 | ≤6 KB |
| `memory-bank/progress.md` | 動作しているもの、残っているもの、既知の問題 | ≤6 KB |

6 つのファイルは合計で 30 KB 未満に収まるため、全文を読み込めます。保持するのは現在の状態であり、変更履歴ではありません。

設計上の選択（いずれも変更をプロジェクト内に留めるためのものです）:
- **グローバルな書き込みはしない。** `~/.claude.json`、`~/.claude/settings.json`、`~/.claude/CLAUDE.md`、グローバルな gitignore には何も追加しません。「ローカルに留める」場合は、このリポジトリの `.git/info/exclude` のみを使用します。
- **MCP サーバーも `curl | sh` も使わない。** コードは Grep/Read で読み取り、コールグラフに関する問い合わせは `cg.py` を経由します（§4.3）。
- **コマンドの情報源は 1 つ。** 指示ファイルは `.agentic/project.json` の `tasks.*` を参照し、内容を重複して記載しません。
- **機械的なチェック。** `python3 skills/context-init/scripts/context.py check` は、ファイルの欠落または上限超過、認証情報らしきもの（キー名を出力し、値は決して出力しません）、ホームディレクトリの絶対パス、テンプレートのプレースホルダーの残り、`--forbid` で渡された単語のいずれかがあると失敗します。
- **バックアップはコミットできない。** `context.py backup` は古いファイルを `<git-dir>/agentic-backup/<timestamp>/` に移動します。
- **制限事項。** 秘密情報のスキャンはパターンによるヒューリスティックであり、証明ではありません。ファイルの作成は、エージェントが読んだコードに基づいて行うため、一度レビューしてください。チェックでは記述内容が正しいかどうかは判断できません。

### 4.6. Android 以外のスタック（iOS、バックエンド、Web）と、1 つのリポジトリに複数のプラットフォーム

Android はこのツールキットが作られた対象のスタックであり、デバイスランナーを持つ唯一のスタックです。iOS、バックエンド、Web のコードには、Android デバイスに依存しない部分が提供されます。

| 機能 | Android | iOS / バックエンド / Web |
|---|---|---|
| 常時有効なルール、ガード（コミット、秘密情報、エージェント設定、グローバルな変更） | ✅ | ✅ |
| `plan-feature`、`plan-slicing`、`test-hunter`、`guard-blast`、`ship-mr`、`context-init` | ✅ | ✅（例は Android 寄り） |
| `flow-task`、`flow-bug` | ✅ デバイス上で | ✅ デバイスのステップの代わりに `tasks.e2e` を使用 |
| `code-domain` | ✅ Kotlin のリファレンス | ワークフローは適用可能。各言語のリファレンスは未作成 |
| `test-author`、`suite-runner.py`、`device.py`（Maestro、adb） | ✅ | ❌ 使用しない |
| iOS シミュレータ用ランナー（`suite-runner.py` に相当するもの） | — | ❌ 未実装。iOS は `tasks.e2e` で検証します（例: `xcodebuild test` 経由の XCUITest） |

`.agentic/project.json` で設定します（`install.sh --stack ios|backend|web|other` が最初の行を書き込みます）。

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

- **`stack`** は、`flow-task` / `flow-bug` にどのツールが適用されるかを伝えます。`android` はデバイスランナーを使い、それ以外の値（`ios`、`backend`、`web`、`other`）はすべて `tasks.*` を使います。空の場合は `android` を意味します。
- **`tasks.*`** は、ビルドツールが何であっても（npm、pytest、go、mvn、gradle など）1 つのスクリプトを通じて実行されます。
  ```bash
  python3 skills/test-runner/scripts/run-task.py build | unit_test | lint | e2e [--target <name>] [-- <extra args>]
  ```
  出力全体は `.agentic/runs/<task>-<time>.log` に保存され、エージェントには `PASS` / `FAIL` と、失敗時には最後の 40 行が表示されます。空のままのタスクは未設定として報告され（終了コード 2）、推測で補われることはありません。
- **設定されたコマンドは、まずガードを通過します。** ガードが拒否または確認を求めるコマンド（コミット、プッシュ、秘密情報ファイル）の場合、`run-task.py` はそれを実行しません（終了コード 3）。
- **`domain_rules`** により、ドメイン純粋性のガードがどの言語でも機能します。`path` 内への書き込みで、列挙されたモジュールを import するものは拒否されます。名前はモジュール全体、または `.` や `/` の前までのプレフィックスに一致します（`express` は `express-validator` には一致せず、`org.springframework` は `org.springframework.web` に一致します）。
#### 1 つのリポジトリに複数のプラットフォーム（`targets`）

トップレベルの `stack` 1 つで足りるのは、プラットフォームが 1 つのリポジトリだけです。リポジトリがそれ以上（Android アプリ、iOS アプリ、Web クライアント、サーバー）を含む場合は、それぞれを `targets` に列挙します。スタックはファイルが置かれたフォルダで決まるようになるため、Web や Go のバグに Maestro での証明が求められることはなくなり、Android の変更は引き続きデバイス上で検証されます。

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
python3 skills/test-runner/scripts/run-task.py targets                    # 各 target、そのスタック、その target に属する変更ファイル
python3 skills/test-runner/scripts/run-task.py targets web/src/cart.ts    # あるファイルがどの target に属するか
python3 skills/test-runner/scripts/run-task.py unit_test --target web     # その target のコマンドを web/ の中で実行
python3 skills/test-runner/scripts/run-task.py size                       # フローのサイズ上限に数えられる変更ファイル数と行数
```

- **target** には `name`（英数字、`_`、`.`、`-`）とプロジェクト内の `path` が必要です。`stack` の既定値はトップレベルの値で、`tasks` は同じ 4 つのキーを持ちます。最も深く一致するフォルダがファイルを所有するため、`"."` に置いた target で残りすべてを受けられます。使用できないエントリはスキップされ、`run-task.py targets` が報告します。
- **target のコマンドはその target のフォルダで実行され**、ログは `.agentic/runs/<target>-<task>-<time>.log` です。`--target` がトップレベルの `tasks` や別の target にフォールバックすることはありません。空のタスクは未設定として報告されます。
- **`--target` を付けない場合**はこれまでどおりトップレベルの `tasks` が使われるので、そこにリポジトリ全体向けのコマンドを置けます。そのタスクが空で targets がある場合、スクリプトは何も実行せずに target 名を一覧表示します。
- **`flow-task` / `flow-bug`** は `run-task.py targets` から始まり、チケットが触れる target を記録して、target ごとに Android 用または汎用の分岐を適用します。どの target にも属さないファイルは Gate 1 で質問されます。
- **共有コード（`also_verify`）。** 1 つのファイルを所有する target は 1 つですが、共有モジュール（Kotlin Multiplatform の `shared/`）は複数のプラットフォームで動きます。その target に `"also_verify": ["android", "ios"]` を指定します。その target が変更ファイルを所有していると、`run-task.py targets` は行末に `also verify: android, ios` を出力し、フロー系スキルはそれらの target の `build` と `unit_test` を実行して結果を 1 つずつ報告します（未設定のタスクは "not run" と報告されます）。target ではない名前は報告されます。
- **一緒に変わるファイル（`size_groups`）。** 言語ごとに 1 つある文字列ファイルは、`flow-task` と `flow-bug` のサイズ上限を超えてしまいます。トップレベルに glob を並べます。例: `"size_groups": ["app/src/main/res/values*/strings.xml", "ios/*.lproj/Localizable.strings"]`。すると `run-task.py size` は、同じ glob に一致するファイルを 1 ファイルとして数え、行数は最も大きいメンバーの変更行だけを数えます。`*` はフォルダーをまたいで一致します。スコープの許可リストには、引き続きすべてのファイルを列挙します。
- **トップレベルに残るもの:** `app_pkg`、`splash_activity`、`apk_glob`（デバイスランナーはリポジトリごとに 1 つの Android アプリを操作します。`apk_glob` と `.maestro/` はリポジトリのルートからの相対パスです）、`secret_paths`、そしてもともとフォルダ単位だった `domain_rules`。
- **対象外。** iOS 用のシミュレータランナーも Web 用のブラウザランナーもありません。これらはプロジェクト自身の `tasks.e2e` で検証します。target ごとのツール選択はスキルの文面が定めているため、その確実さはエージェントが従うかどうかに依存します。`run-task.py` 自体は、未設定の target やタスクを拒否するだけです。Android アプリはリポジトリごとに 1 つと想定しています。クロスプラットフォームのフレームワーク（Flutter、React Native、KMP）は試していません。`other` を使い、それぞれのコマンドを設定してください。

- **制限事項。** import の検出は行単位のパターン（`import`、`from`、`using`、`use`、`#include`、`require(`、Go の import ブロックのような引用符付きのパスのみの行）に基づきます。引用符付きのモジュール名だけを含む行が誤って検出されることがあり、動的な import は検出されません。`application.yml` や `appsettings.json` のようなファイルは、通常は一般的な設定を保持しているため秘密情報としては扱われません。必要に応じて `secret_paths` に追加してください。

### 4.7. 他のエージェント（Cursor、Codex、ChatGPT）とエージェントなしでの利用

スキルとルールはプレーンな Markdown で、すべてのスクリプトは標準ライブラリだけを使う Python なので、ツールキットの大部分はどのアシスタントでも動作します。エージェントに依存するのはガードです。ガードがエージェントの操作時に実行されるのは、エージェントがそれをフックとして呼び出す場合だけです。

| 構成要素 | Claude Code / Antigravity | Cursor | Codex CLI | ChatGPT（Web） | エージェントなし |
|---|---|---|---|---|---|
| スキル | ✅ `.claude/skills/`、`.agents/skills/` | ✅ `.cursor/skills/` | ✅ `.agents/skills/` | `SKILL.md` のテキストをチャットに貼り付ける | チェックリストとして読む |
| 常時有効なルール | ✅ | ✅ `.cursor/rules/code-hygiene.mdc`（`alwaysApply: true`） | ✅ ルールを指す `AGENTS.md` 内のブロック経由 | チャットに貼り付ける | — |
| エージェントの各操作に対するガード | ✅（Claude Code: `--register-hooks`） | ❌ | ❌ | ❌ | — |
| コミット時のガードのファイルチェック（`--git-hook`） | ✅ | ✅ | ✅ | ✅ | ✅ |
| スクリプト（`suite-runner.py`、`run-task.py`、`validate-flow.py`、`context.py`、`cg.py`、`device.py`、`init_worktree.py`） | ✅ | ✅ | ✅ | 自分で実行する | 自分で実行する |

**エージェントなしでのガード。** `pre-tool-guard.py --check` は、ガードのファイルルール（秘密情報ファイル、`/domain/` 内の `domain_rules` と `android.*` の import、Maestro フローの名前、座標によるタップ、アサーションの欠落）をステージされたファイルに適用し、問題ごとに 1 行を出力して、問題が 1 つでも見つかれば終了コード 1 で終了します。AI もネットワークも必要ありません。

```bash
python3 .agents/hooks/scripts/pre-tool-guard.py --check                  # ステージされたファイル
python3 .agents/hooks/scripts/pre-tool-guard.py --check app/domain/*.kt  # 指定したファイル。ディスクから読み込む（CI）
```
スクリプトは、インストールしたターゲットのフォルダ配下にあります: `.agents/`（agy、codex）、`.claude/` または `.cursor/`。終了コード: 0 は問題なし、1 は問題あり、2 は git リポジトリの外でファイルが指定されていない場合です。指定したファイルはリポジトリのトップを基準にチェックされるため、どのサブフォルダから実行しても `.agentic/project.json` が適用されます。

`install.sh --project <dir> --git-hook` はこれを `.git/hooks/pre-commit` としてインストールするため、誰が（あるいは何が）コードを書いたかにかかわらず、すべてのコミットがチェックされます。`git commit --no-verify` で 1 回だけスキップできます。すでに `pre-commit` フック（Husky、pre-commit フレームワーク、独自のもの）がある場合はそのまま残され、インストーラーがそこに追加すべき行を表示します。`--project` がリポジトリのサブフォルダである場合（リポジトリのルートに対してインストーラーを実行してください）や、`core.hooksPath` がリポジトリの外を指している場合（代わりにインストーラーがそこに追加すべき行を表示します）は、フックはインストールされません。エージェントが git フックを書き込む・削除する、または `core.hooksPath` を変更する前には、ガードが確認を求めます。

同じフラグで `.git/hooks/commit-msg` もインストールされます。このフックはコミットメッセージから AI の帰属表示の行を取り除き、コミットをそのまま進めます（パターンは `[attribution-guard]` と同じです。§2）。`git commit -F <file>` や、人またはガードのないエージェントによるコミットを含め、すべてのコミットで実行されます。メッセージを自分で確認するには `python3 .agents/hooks/scripts/pre-tool-guard.py --strip-attribution <メッセージファイル>` を使います。既存の `commit-msg` フックには手を加えず、追加すべき行をインストーラーが表示します。サブフォルダーと `core.hooksPath` に関する制限は `pre-commit` と同じです。`python3` がない場合、フックは警告を出し、コミットは変更されずに通ります。`git commit --no-verify` は両方のフックをスキップします。

**制限事項。**
- コミット時のチェックが対象とするのはファイルだけです。コマンドのルール（`git push`、`maestro test` の直接実行、`curl | sh`、マルチデバイスでのインストール）にはエージェントのフックが必要なため、適用されるのは Claude Code と Antigravity だけです。
- ガードがエージェントに求める確認（エージェント設定や `.agentic/project.json` の編集）は、コミット時にはスキップされます。これらはコードではなくエージェントに関するものだからです。
- Codex がルールを読むのは、`AGENTS.md` がそう指示しているからにすぎません。Cursor と Codex はどちらも、スキルをいつ読み込むかを自分で判断します。`AskUserQuestion` で承認を待つスキルや `/clear` で新しいセッションを始めるスキル（Claude Code の機能）は、これらのエージェントでは代わりにプレーンテキストで質問します。スキルが `/clear` と指示する箇所では、新しいチャットを始めてください。
- `token-usage.py` が読み取るのは Claude Code と Antigravity のトランスクリプトだけです。

---

## 5. コマンド詳細リファレンス（11 個のコアスキル）

以下に、11 個すべてのスキルについて、正確なトリガー、構文、引数、入力、出力を示します。

### 5.1. `plan-feature` — 軽量な要件定義とユーザーストーリー
- **使用するタイミング:** 生の PRD、Figma のリンク、Jira のエピック、または曖昧な依頼から新しい機能に着手するとき。
- **トリガー / コマンド:**
  ```bash
  /plan-feature docs/prds/checkout-discount-prd.md
  # または
  /plan-feature "Build a biometric login option for users"
  ```
- **入力:** 生の要件テキスト、PRD の Markdown ファイル、またはユーザーのプロンプト。
- **出力:** 突き合わせ済みの要件、それ単体で意味が通じる未解決の質問（相手に合わせた Slack 用スニペット付き）、Anomaly Triangle 形式のユーザーストーリー、技術的リスクを含む `plans/<EPIC>/PLAN.md` を作成または更新します。

---

### 5.2. `plan-slicing` — 3 段階 JIT の Contract とラダー型分解
- **使用するタイミング:** エピック全体を一度に読み込むことによる AI のハルシネーションを起こさずに、エピックのユーザーストーリーを並行作業可能でレビューしやすいスライス（$\le 300$ 行）に分解するとき。
- **トリガー / コマンド（分離された 3 段階のセッション — ファイルに永続化し、段階の間で `/clear`）:**
  ```bash
  # 段階 1（リードのセッション）: Contract を確定し、概要レベルの Slices Overview（NOT PLANNED）を列挙、その後 /clear
  /plan-slicing init ORDER-DISCOUNT

  # 段階 2（スライス担当者の新しいセッション）: 割り当てられたスライス（例: slice-01）のみをステップアウトライン（step-01..step-05）に分割、その後 /clear
  /plan-slicing plan slice-01

  # 段階 3（ステップごとに 1 つの新しいセッション）: step-01 に関するコードのみを調査し、タスクのマイクロプラン、コーディング、検証、MR のリリースを行い、その後 /clear
  /plan-slicing step slice-01 step-01
  ```
- **入力:** `plans/<EPIC>/PLAN.md`。
- **出力:** `plans/<EPIC>/CONTRACT.md`（モックのインターフェース、DTO）と、`plans/<EPIC>/PLAN.md §4` 内に記載されるステップ実行のラダー（軽量な 2 ファイル構成）。

---

### 5.3. `code-domain` — 純粋なドメインロジックの抽出
- **使用するタイミング:** 肥大化した ViewModel、Activity、レガシーのヘルパーからビジネスロジックを切り出し、純粋な Kotlin の Clean Architecture へリファクタリングするとき。
- **トリガー / コマンド:**
  ```bash
  /code-domain app/src/main/java/com/app/user/UserViewModel.kt
  ```
- **入力:** 絡み合ったロジックと Android フレームワークの呼び出しを含む、対象の Kotlin ソースファイル。
- **出力:**
  - 複雑さを評価します（単純な CRUD であれば抽出をスキップするよう推奨します）。
  - 継続的に更新されるドメイン仕様 `docs/domain/<feature_name>.md` を生成し、承認ゲートで一時停止します。
  - `android.*` の import がゼロの、純粋な Kotlin の UseCase（`ApplyDiscountUseCase.kt`）、Entity、Sealed Error を作成します。

---

### 5.4. `test-hunter` — 読み取り専用の不具合診断
- **使用するタイミング:** コードを変更せずに、Jira の不具合、クラッシュログ、ユーザーからのバグ報告を分析するとき。
- **トリガー / コマンド:**
  ```bash
  /test-hunter "APP-8092: ANR occurs when user submits checkout with zero quantity items"
  # または
  /test-hunter crash-logs/anr-trace.txt
  ```
- **入力:** バグの説明、スタックトレース、または logcat の出力。
- **出力:** 根本原因となる障害のメカニズム、正確な発生条件、影響を受けるソースファイルの一覧を含む、構造化された `DIAGNOSIS` レポート。**（コードファイルは一切変更しません）。**

---

### 5.5. `guard-blast` — 影響範囲と回帰マトリクス
- **使用するタイミング:** バグ修正における診断の後、またはスプリントの途中で PRD/Figma の要件が変更されたとき。
- **トリガー / コマンド:**
  ```bash
  # モード 1: 進行中の PRD/デザインの差分
  /guard-blast spec docs/prds/v1.md docs/prds/v2.md

  # モード 2: バグ修正の影響範囲と許可リストの定義
  /guard-blast plans/APP-8092/flow-bug.md
  ```
- **入力:** `test-hunter` による診断、または PRD ドキュメント間の差分。
- **出力:** 編集可能ファイルの厳格な許可リストと、優先順位付けされた 3 段階の回帰テストマトリクス（`plans/<TICKET>/regression-plan.md`）。

---

### 5.6. `test-author` — Maestro YAML フローの作成と静的検証
- **使用するタイミング:** ユーザーストーリーや再現手順から、堅牢で決定論的な Maestro UI フローを作成するとき。
- **トリガー / コマンド:**
  ```bash
  # ステップ 1: PLAN.md または flow-bug.md から AC を抽出し、Maestro YAML フローを作成
  /test-author plans/APP-8092/flow-bug.md --domain 02-checkout

  # ステップ 2: 作成したフローを静的に検証（座標タップがないこと、アサーションがあること）
  python3 skills/test-author/scripts/validate-flow.py .maestro/APP-8092/
  ```
- **入力:** 受け入れ基準、バグの再現手順、または `PLAN.md` / `flow-bug.md`。
- **出力:** アクセシビリティ ID/テキストのセレクタを利用した、検証済みの Maestro YAML テストフロー（例: `.maestro/APP-8092/02-checkout/ac-01-repro.yaml`）。

---

### 5.7. `test-runner` — デバイステスト実行エンジン
- **使用するタイミング:** エミュレータまたは実機で、単一のテスト、再現フロー、Figma デザインのチェック、または回帰テストスイート全体を実行するとき。
- **呼び出し方法 1: エージェントのチャットウィンドウ内（スラッシュコマンドと自然言語）:**
  - **スラッシュコマンド:**
    ```text
    # 単一の垂直スライスのステップを、ストリーミングターミナルで実行
    /test-runner .maestro/02-checkout/ -m step

    # バグ再現実行: repro フローのみ、最初の失敗で停止、ライブターミナル
    /test-runner plans/APP-8092/flow-bug.md -m repro

    # ANSI ストリーミングモニター付きで回帰スイート全体を実行
    /test-runner plans/APP-8092/flow-bug.md -m regression

    # ヘッドレスモードでのスモークテスト（外部ターミナルを開かず、チャットに出力）
    /test-runner .maestro/ -m smoke --headless
    ```
  - **自然言語のプロンプト:**
    - `"run regression"` または `"verify on device"` $\to$ regression モードで実行
    - `"test APP-8092"` または `"verify step-03"` $\to$ step モードで実行
    - `"repro bug APP-8092"` $\to$ repro モードで実行
    - `"run smoke tests"` $\to$ smoke モードで実行
- **呼び出し方法 2: CLI での直接実行（ターミナル / シェル / CI）:**
  ```bash
  # 'repro' モード: repro フローのみ、最初の失敗で停止
  python3 skills/test-runner/scripts/suite-runner.py plans/APP-8092/flow-bug.md -m repro

  # 'step' モード: 垂直スライスのステップを外部のストリーミングターミナルで実行
  python3 skills/test-runner/scripts/suite-runner.py .maestro/02-checkout/ -m step

  # 'regression' モード: 状態のリセット、ANSI ストリーミングによる更新、再開機能付きでテストスイート全体を実行
  python3 skills/test-runner/scripts/suite-runner.py plans/APP-8092/flow-bug.md -m regression

  # 'smoke' モード: プルリクエスト向けの、smoke タグ付きの高速チェック
  python3 skills/test-runner/scripts/suite-runner.py .maestro/ -m smoke

  # ヘッドレスフラグ: 外部ターミナルを開かない（CI/CD やバックグラウンド実行に最適）
  python3 skills/test-runner/scripts/suite-runner.py .maestro/ -m regression --headless

  # 並列エージェント向けのビルドとインストールの分離（ミューテックスロックによるデバイス分離）
  # ステップ 1: APK をコンパイル（エミュレータには一切触れない）。.agentic/project.json に `tasks.assemble` が設定されていればそれを使用。
  ./gradlew assembleDebug

  # ステップ 2: 空いているエミュレータを自動で確保し、ANDROID_SERIAL で分離して APK をインストールし、テストを実行
  python3 skills/test-runner/scripts/suite-runner.py .maestro/02-checkout/ -m step --install
  ```
- **入力:** テストディレクトリのパス、テストの YAML ファイル、またはテストマトリクスを含む Markdown の状態ファイル。
- **出力:** ライブ ANSI ストリーミングターミナル、`progress.log`、失敗時のスクリーンショット（`issues/`）、トークン使用量のサマリー。

---

### 5.8. `flow-bug` — エンドツーエンドのバグライフサイクルオーケストレーター
- **使用するタイミング:** Jira のバグを 1 つのコマンドで完全に解決するとき（診断 $\to$ 修正 $\to$ 証明 $\to$ 報告。コミットはあなたが行います）。
- **トリガー / コマンド:**
  ```bash
  # バグの解決を開始
  /flow-bug APP-8092

  # 中断されたセッションを再開
  /flow-bug resume APP-8092
  ```
- **入力:** Jira のチケット ID または不具合のタイトル。
- **出力:** 状態を追跡するファイル `plans/<TICKET>/flow-bug.md`、検証済みのコード修正、そのままマージできるブランチ。

---

### 5.9. `flow-task` — 自律的な単独スプリントタスクオーケストレーター
- **使用するタイミング:** 事前の `CONTRACT.md` なしで、スプリント途中の独立した機能追加や改善のチケットを 1 つのコマンドで解決するとき（理解 $\to$ 構築 $\to$ 証明 $\to$ 報告。コミットはあなたが行います）。
- **トリガー / コマンド:**
  ```bash
  # 単独タスクを開始
  /flow-task APP-105 "Add voucher selection bottom sheet"

  # 中断されたセッションを再開
  /flow-task resume APP-105
  ```
- **入力:** チケット ID と簡単な説明、または添付された仕様。
- **出力:** 軽量な単一ファイルの追跡状態 `plans/<TICKET>/flow-task.md`、検証済みのコード修正/機能、そのままマージできるブランチ。

---

### 5.10. `ship-mr` — 差分の監査とレビュー説明文の作成
- **使用するタイミング:** 実装と検証の後に、git の差分を監査し、Conventional Commits 形式のコミットと MR の本文を生成するとき。
- **トリガー / コマンド:**
  ```bash
  /ship-mr
  ```
- **入力:** ステージ済みの git の差分とテスト出力のログ。
- **出力:** Conventional Commits 形式のコミットメッセージの提案（コミットはあなたが実行します）と、テストの証跡を埋め込んだ Markdown 形式のマージリクエスト本文。

---

### 5.11. `context-init` — 指示ファイルとメモリバンク
- **使用するタイミング:** プロジェクトをツールキットに導入するとき、指示ファイルが存在しないか古くなっているとき、またはメモリバンクを更新するとき。
- **トリガー / コマンド:**
  ```bash
  /context-init            # 初回実行: 一度だけ質問し、その後両方を作成
  /context-init update     # "update memory bank": 6 つのファイルすべてをコードと照らし合わせてレビュー
  python3 skills/context-init/scripts/context.py check [--forbid <word>]
  python3 skills/context-init/scripts/context.py exclude     # ファイルをローカルに留める（.git/info/exclude）
  ```
- **入力:** コードベース、`.agentic/project.json`、そしてプロダクトの目標や現在有効な意思決定についてのユーザーの回答。
- **出力:** `CLAUDE.md`（または `AGENTS.md` / `GEMINI.md`）、`memory-bank/*.md`（6 ファイル）、および `PASS` / `FAIL` のチェックレポート。プロダクトのコードは一切変更されません。

---

## 6. 並列エージェントの分離: 1 台の Mac と 2 台のエミュレータで 2 つのエージェントを実行する

1 台の Mac で 2 つの自律 AI エージェントを同時に実行する場合（例: エージェント A が `emulator-5554` でバグ `PAY-101` を修正し、エージェント B が `emulator-5556` で機能 `PROJ-202` を開発する）、標準的なツールは 3 つの致命的な形で破綻します。
1. **APK のデプロイの衝突:** デフォルトの `./gradlew installDebug` は **稼働中のすべてのエミュレータを同時に** 対象とするため、並列エージェント間でテスト環境が壊れます。
2. **Mac の RAM 枯渇（OOM によるフリーズ）:** 両方のエージェントがデフォルトのワーカー数（CPU コア数 $\times 2 = 20+$ ワーカー）で Gradle を起動すると、macOS のメモリが急速に枯渇し、マシンがフリーズします。
3. **ワークツリーで gitignore された設定が欠落する:** 標準の `git worktree add` は追跡対象のファイルしかチェックアウトしないため、重要な Android のファイル（`local.properties`、`keystore.properties`、`google-services.json`、`.agents/`、`.claude/`）が欠落し、Gradle のビルドが壊れ、エージェントのスキルも失われます。

`agentic-sdlc` は、包括的な **トークンゼロの分離トリニティ** を提供します。

### 🛡️ 1. トークンゼロの Android ワークツリー初期化ツール（`scripts/init-worktree.sh`）
LLM トークンを一切使わずに、チケットごとに分離されたワークスペースを生成します。
```bash
./scripts/init-worktree.sh PAY-101
# またはカスタムブランチを指定:
./scripts/init-worktree.sh PAY-101 -b feature/pay-checkout
```
`init-worktree.sh` は `init_worktree.py`（Python 3.9+）を実行します。`--from <ref>`（または `--from-ref`）、`--workers <N>`、`--dir <path>` も指定でき、`-h` で一覧を表示します。
- **自動セットアップ:** `.worktrees/<TICKET>` を作成し、まだ ignore されていない場合は `.worktrees/` をリポジトリの `info/exclude` に追加します。追跡対象のファイルは一切変更されません。メインのチェックアウト、リンクされたワークツリー、サブモジュール、`--separate-git-dir` のリポジトリのいずれからでも動作します。
- **新しいワークツリーはクリーンな状態で始まります:** 作成した各リンクと、作成した `gradle.properties` は `info/exclude` に追加されます（`/memory-bank`、`/.claude` など）。このファイルはすべてのワークツリーで共有されるため、メインのチェックアウトにある未追跡かつ ignore されていない `.claude/` や `.cursor/` も `git status` に表示されなくなります。そのようなフォルダは `git add -f` でコミットしてください。
- **追跡対象のファイルはそのまま:** git がすでに追跡しているファイルやフォルダ（例: コミット済みの `google-services.json`）は維持され、リンクに置き換えられることはありません。
- **重要な Android ファイルとエージェントファイルの自動シンボリックリンク:**
  - `local.properties`（必要な Android SDK のパス `sdk.dir` を含む）。
  - `keystore.properties`、`secrets.properties`（署名の設定）。
  - `google-services.json`（ルートおよびすべてのサブモジュール内）。
  - `.agents/`、`.claude/`、`.cursor/`（11 個のスキル、ルール、Pre-tool ガードフックのすべてをワークツリーに複製）、さらに `.agentic/`、およびローカル専用（未追跡）の指示ファイルと `memory-bank/`。
- **RAM の保護:** `.worktrees/<TICKET>/gradle.properties` に `org.gradle.workers.max=2` を注入し、同時に動作する Gradle デーモンがシステムメモリを枯渇させずに軽量なまま動作するようにします。`gradle.properties` が追跡対象の場合は変更せず、代わりに `./gradlew` に `--max-workers=2` を渡してください。

### 🔒 2. ミューテックスによるデバイスロックを用いたビルドとインストールの分離（`suite-runner.py --install`）
対象を指定しないインストールコマンドを排除します。
- **ビルドフェーズ（デバイスに触れない）:** `./gradlew assembleDebug`、または `.agentic/project.json` の `tasks.assemble`（APK の成果物を生成するのみ）。複数のフレーバーがある場合は、`--install` が意図したバリアントを選択するよう `apk_glob` を設定してください。
- **分離されたインストールフェーズ:** `--install` を付けて `suite-runner.py` を実行します。
  ```bash
  python3 skills/test-runner/scripts/suite-runner.py .maestro/PAY-101/ -m step --install
  ```
  `suite-runner.py` は自動的に次の処理を行います。
  1. 稼働中のエミュレータを調べ、空いている **エミュレータ** に対して **ミューテックスロック（`<tmp>/android_device_locks_<uid>/<id>.lock`、ユーザーごと）を取得します**（実機が自動的に選択されることはありません。明示的に `--device <serial>` を渡してください）。
  2. `ANDROID_SERIAL=<locked_device_id>` を設定します。
  3. APK をそのデバイスにのみデプロイします（`adb -s <locked_device_id> install -r -t [-d on emulators] ...`）。
  4. ロックされたエミュレータに対して、完全に分離された状態で Maestro のテストフローを実行します。

### ⚡ 3. 衝突を防ぐ機械的な Pre-Tool ゲート（`pre-tool-guard.py`）
2 台以上のデバイスが稼働している状態で、エージェントが `ANDROID_SERIAL` を指定せずに `./gradlew ... install...` を実行しようとした場合:
- 機械的なガード `pre-tool-guard.py` がこれを捕捉し、**コマンドを実行前に拒否します**。
- エージェントを、分離されたビルド（`./gradlew assembleDebug`）と分離されたインストール（`suite-runner.py --install`）へと誘導します。

---

## 7. リポジトリのディレクトリ構成

```text
agentic-sdlc/
├── OVERVIEW.md                   # アーキテクチャのケーススタディと設計根拠（英語）
├── OVERVIEW_VI.md                # アーキテクチャのケーススタディと設計根拠（ベトナム語）
├── OVERVIEW_ZH.md / OVERVIEW_JA.md / OVERVIEW_KO.md / OVERVIEW_FR.md / OVERVIEW_DE.md  # アーキテクチャのケーススタディと設計根拠（中国語・日本語・韓国語・フランス語・ドイツ語）
├── README.md                     # 利用マニュアルと連携パイプライン（英語）
├── README_VI.md                  # 利用マニュアルと連携パイプライン（ベトナム語）
├── README_ZH.md / README_JA.md / README_KO.md / README_FR.md / README_DE.md  # 利用マニュアル（中国語、日本語、韓国語、フランス語、ドイツ語）
├── install.sh                    # Antigravity、Claude Code、Cursor、Codex 向けのワンクリックインストーラー
├── scripts/
│   ├── init-worktree.sh          # init_worktree.py を実行（従来のコマンドのために残しています）
│   ├── init_worktree.py          # クロスプラットフォーム対応の Python 版ワークツリー初期化ツール
│   └── register-claude-hooks.py  # ガードフックと秘密情報の拒否リストを Claude Code の settings.json にマージ（冪等、バックアップあり）
├── tests/
│   ├── test_pre_tool_guard.py    # ガードフックと設定マージ処理のユニットテスト（python3 -m unittest discover tests）
│   ├── test_codegraph.py         # CodeGraph ラッパーとそのガードルールのユニットテスト
│   ├── test_commit_policy.py     # コミット禁止 / 帰属表示禁止ポリシーのユニットテスト
│   ├── test_project_config.py    # .agentic/project.json、インストール先のパス、ワークツリー初期化ツールのユニットテスト
│   ├── test_context.py           # コンテキストチェッカーと agent-config / global-change ガードのユニットテスト
│   ├── test_stacks.py            # Android 以外のスタック向けのユニットテスト: 秘密情報、domain_rules、run-task.py
│   ├── test_no_agent.py          # pre-tool-guard.py --check、pre-commit フック、Cursor / Codex ターゲットのユニットテスト
│   ├── test_guard_fixes.py       # ガードの誤検知と見落とし、想定外のペイロード、設定マージ処理
│   ├── test_install_fixes.py     # インストーラーの --git-hook の制限、グローバルパス、ワークツリー初期化ツール
│   └── test_script_fixes.py      # デバイスロック、割り込み、再開、マスキング（suite-runner）、run-task、context、validate-flow
├── hooks/
│   ├── hooks.json                # Antigravity 向けの PreToolUse フック設定
│   ├── claude-settings.snippet.json  # 同じフックと拒否リストを Claude Code の settings.json スキーマで記述したもの
│   └── scripts/
│       └── pre-tool-guard.py     # 機械的ガード、0.1 秒未満（ドメイン純粋性、Maestro YAML、CLI とマルチデバイスの安全性）。--check はエージェントなしでファイルルールを実行
├── templates/
│   └── project.example.json      # .agentic/project.json の出発点
├── rules/
│   └── code-hygiene.md           # 常時有効なルール: まず考える + Lean SOLID + Why だけを書くドキュメント + YAGNI + 秘密情報、git の所有権、プロジェクトメモリ
└── skills/
    ├── plan-feature/             # 軽量な 1 ファイル構成の PRD・要件の正規化ツール
    ├── plan-slicing/             # 垂直スライスと技術的な Contract のプランナー
    ├── code-domain/              # Clean Architecture のドメインロジック抽出ツール
    ├── test-hunter/              # 読み取り専用の根本原因調査ツール
    ├── guard-blast/              # 影響範囲と回帰のガード
    │   └── scripts/cg.py         # CodeGraph ラッパー（名前と行番号のみ）
    ├── test-author/              # Maestro YAML テストフローの生成・検証ツール
    ├── test-runner/              # 大量実行向けのデバイステストランナーとモニター
    │   └── scripts/run-task.py   # 任意のスタックで tasks.build / unit_test / lint / e2e を実行し、出力をログに保存
    ├── flow-bug/                 # エンドツーエンドのバグライフサイクルオーケストレーター
    ├── flow-task/                # 単独スプリントタスクのオーケストレーター（CONTRACT.md なし）
    ├── ship-mr/                  # 差分の監査とマージリクエスト説明文の作成ツール
    └── context-init/             # 指示ファイルとメモリバンクの作成ツール
        └── scripts/context.py    # check / exclude / backup（プロジェクトファイルのみ）
```
