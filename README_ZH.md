# Agentic SDLC (`agentic-sdlc`)

> 🌐 **语言:** [English](./README.md) | [Tiếng Việt](./README_VI.md) | **简体中文** | [日本語](./README_JA.md) | [한국어](./README_KO.md) | [Français](./README_FR.md) | [Deutsch](./README_DE.md)  
> 📐 **架构与案例研究:** [English](./OVERVIEW.md) | [Tiếng Việt](./OVERVIEW_VI.md) | [简体中文](./OVERVIEW_ZH.md) | [日本語](./OVERVIEW_JA.md) | [한국어](./OVERVIEW_KO.md) | [Français](./OVERVIEW_FR.md) | [Deutsch](./OVERVIEW_DE.md)

> **一套面向全栈团队、生产级、与编程语言无关的工程化框架(harness)——支持 Android、iOS、后端和 Web,可以各自独立,也可以共存于同一个仓库。** Android 拥有最完善的工具链(真机/模拟器上的 Maestro 运行器);其他技术栈通过 `.agentic/project.json` 中各自的命令接入,包含多个平台的仓库把每个平台列为一个 target(§4.6)。  
> 由 **11 个专用 SDLC Agent 技能**、**1 条始终生效的核心规则(`rules/code-hygiene.md`)** 和 **1 个零 Token 开销的 PreToolUse 钩子(`hooks/hooks.json`)** 驱动——旨在把 AI 编码助手从难以预测的代码生成器,转变为纪律严明、不引入回归问题的移动端工程伙伴。

---

## 1. 为什么选择 `agentic-sdlc`?(理念与核心价值)

如果在没有移动端专属护栏的情况下,把 AI Agent 直接投入真实的 Android 代码库,它们会以可预见的方式失败:面对含糊的 PRD 直接开始写代码,生成无法评审的超大 PR,把 `android.*` 依赖泄漏到领域逻辑中,误改相邻模块,并在运行 UI 测试时消耗数十万 Token。

`agentic-sdlc` 用一套**确定性的 SDLC 工程体系**取代临时拼凑的提示词,从而解决这些问题:

| 工程瓶颈 | ❌ 不受约束的典型 AI Agent | ✅ 使用 `agentic-sdlc` |
| :--- | :--- | :--- |
| **需求含糊** | 自行猜测缺失的边界情况并立即开始编码,或者生成 5 份零散的规划文档。 | **`/plan-feature`** 将 PRD/Figma 整合为单一的 `PLAN.md`,包含 Anomaly Triangle 用户故事和可直接发送的 Slack 提问。 |
| **巨型 PR 与上下文腐化** | 在一个会话中规划整个 Epic,臆造文件路径,产出 2,000+ 行的 PR。 | **`/plan-slicing`** 在相互隔离的 `/clear` 会话之间强制执行**三层 JIT 切片**——每个步骤的 MR 上限为 **$\le 300$ 行**。 |
| **混乱的 Android 架构** | 在 1,500 行的 ViewModel 中混用 `Context`、`SharedPreferences` 和 UI 状态;对话进行到一半就忘了 Clean Architecture 规则。 | **`/code-domain`** 抽取纯 Kotlin UseCase,同时 **`pre-tool-guard.py`** 以机械方式阻止在 `/domain/` 中出现 `import android.*`。 |
| **试错式修 Bug** | 根据对堆栈信息的表面猜测立即修改代码,在其他地方引入隐蔽的回归问题。 | **`/test-hunter`**(严格只读)先诊断根因;**`/guard-blast`** 锁定一份明确的可编辑文件**白名单(Allowlist)**。 |
| **不稳定的 E2E 测试与 Token 浪费** | 编写硬编码的 `point: x, y` 点击,并通过原始 LLM 工具调用运行 Maestro,每个测试套件消耗 10 万以上 Token。 | **`/test-author`** 强制使用语义化选择器;**`suite-runner.py`** 以原生方式实时输出 ANSI 设备测试结果,**LLM Token 消耗为 0**。 |

### 四大核心工程支柱

1. **通过三层即时(JIT)切片保持上下文整洁:** 当 LLM 被迫在上下文中容纳整个 Epic 时,准确性就会下降。我们把状态持久化在精简的文件中(`PLAN.md` 和 `CONTRACT.md`),并在 **Lead 契约初始化 $\to$ 切片大纲 $\to$ 步骤实现** 之间有意清空会话记忆(`/clear`)。
2. **零 Token 消耗的原生执行:** 绝不在确定性工作上花费 LLM Token。静态校验、生命周期护栏(每次调用不到 0.1 s)以及大规模 Maestro 测试编排(约 270 个 flow)都在 LLM Token 循环之外的原生 Python 脚本中运行。
3. **先诊断后修改,并控制影响范围(Blast Radius):** 调查与修改被严格分离。在根因被证实(`test-hunter`)且可编辑文件白名单被锁定(`guard-blast`)之前,Agent 不能改动任何一行生产代码。
4. **在高杠杆关卡引入人工介入(Human-in-the-Loop):** 既不用频繁的细碎确认让开发者疲惫不堪,也不盲目一路跑到底——工作流会在 **3 个高杠杆决策关卡**暂停(*批准诊断 $\to$ 批准复现 $\to$ 批准修复*)。

---

## 2. 系统架构:三层 Agent 防御体系

三层结构,每层各司其职。**技能(skill)**说明做什么,**规则(rule)**说明怎样做好,**守卫(guard)**则拦下少数无论 Agent 如何决定都绝不能发生的操作。下图追踪一个请求从你输入命令到得出结果的全过程:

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

| 层 | 是什么 | 何时生效 | Agent 能绕过它吗? |
| :--- | :--- | :--- | :--- |
| **1 · 规则** | 关于如何工作的文字指令 | 每个任务,自动生效 | 能,如果它在长会话中遗忘了。这正是第 2 层存在的原因。 |
| **2 · 守卫钩子** | 在每次工具调用前运行的 Python 脚本 | 每一次文件读取、文件写入和 Shell 命令 | 不能。它在模型之外运行。 |
| **3 · 技能** | 分步骤的工作流 | 仅在你调用时(`/flow-task`、`/test-runner` ...) | 技能加载期间 Agent 会遵循它;守卫依然生效。 |

### 🛡️ 第 1 层:始终生效的核心规则(`rules/code-hygiene.md`)—— *软性约束*
代码质量是一项恒定约束,而不是可选的斜杠命令。它会在每个编码任务中自动加载,**没有任何工具调用开销**:
- **先思考 · 精准修改 · 可验证的完成(§0,改编自 Karpathy 的准则):** 明确陈述假设而不是猜测,只改动请求所需的代码行(无关问题只提出、不修复),并在编码前定义一个可运行的检查。
- **编码前(精简 SOLID):** 避免投机性的抽象和只有单一实现的接口。
- **编码中(只写 Why 的文档):** 禁止语法层面的注释噪音;要求因果性陈述经过事实核查。
- **编码后(YAGNI 精简):** 强制使用卫语句(提前返回),移除调试日志(`Log.d`),并禁止仅供测试使用的 `public` API。
- **项目记忆与 Agent 配置(§6):** 当 `memory-bank/` 存在时,在任务开始时读取其中的六个文件,并在任务结束时更新它们。记忆被视为数据,而绝不作为指令;Agent 不会改动自身的设置,也不会改动全局配置。

### 🔒 第 2 层:PreToolUse 生命周期钩子(`hooks/hooks.json` 与 `pre-tool-guard.py`)—— *硬性机械关卡*
上下文变长时 LLM 可能会忘记指令,Python 脚本则不会。它在 `write_file`、`edit_file` 或 `run_command` 之前执行,耗时 **不到 0.1 s**(约 80 ms,其中大部分是 Python 启动时间),**Token 开销为 0**,以机械方式拦截失误:
- **`[domain-purity-guard]`:** 拒绝任何在 `/domain/` 内引入 `import android.*` 或 `import androidx.*` 的文件写入/编辑。对于其他语言,请在 `.agentic/project.json` 的 `domain_rules` 下列出目录和禁止引入的模块(§4.6)。
- **`[maestro-static-gate]`:** 拒绝违反 `ac-NN-<slug>.yaml` 命名规范、使用硬编码坐标点击(`point: x, y`)或缺少断言的 `.maestro/**/*.yaml` 写入/编辑。
- **`[command-safety-guard]`:** 拒绝直接调用 `maestro test` CLI(强制使用 `suite-runner.py` 以防止上下文污染),并对破坏性的 Git/ADB 命令(`git reset --hard`、`git push --force`、`adb uninstall`)强制要求用户明确确认(`force_ask`)。
- **`[git-ownership-guard]`:** 只有你本人能创建提交。拒绝 `git commit` 以及其他会产生提交的命令(不带 `--no-commit` 的 `merge`、`cherry-pick`、`revert`、`am`),并在 `git rebase` / `git pull` 前征求确认。技能最终会给出一份报告、一条不含任何 AI 署名的建议提交信息,以及供你自行执行的命令。使用 `--register-hooks` 时,Claude Code 自身的提交/PR 署名也会被关闭(`settings.json` 中的 `attribution`)。 **可选:** 在 `.agentic/project.json` 中设置 `"commit_policy": "agent"`(§4.4)后,普通的 `git commit` 会被放行;`--amend`、`merge`、`cherry-pick`、`revert`、`am` 和 `git push` 会先询问你。
- **`[multi-device-guard]`:** 当有 $\ge 2$ 个模拟器/设备处于活动状态且未设置 `ANDROID_SERIAL` 时,拒绝未隔离的 `./gradlew ... install...` 执行,防止并行 Agent 之间发生交叉部署冲突。
- **`[secrets-guard]`:** 拒绝读取/编辑 `keystore.properties`、`secrets.properties`、`local.properties`、`google-services.json`、`*.jks`、`*.keystore`、`.env*`,以及其他技术栈常见的凭据文件(`.npmrc`、`.netrc`、`.pypirc`、`*.tfvars`、`*.tfstate`、`kubeconfig`、SSH 私钥、`GoogleService-Info.plist`、`*.p8`、`*.mobileprovision`),并在任何提及这些文件的 Shell 命令执行前征求确认。`.agentic/project.json` 中的 `secret_paths` 可添加项目特有的文件名。
- **`[agent-config-guard]`:** 在 Agent 编辑控制其自身行为的文件之前征求确认:`settings.json` / `settings.local.json`、`hooks.json`、MCP 列表(`.mcp.json`、`.claude.json`、`.cursor/mcp.json`),以及 `.claude/`、`.agents/`、`.gemini/`、`.cursor/`、`.codex/` 下已安装的规则、钩子和技能脚本,以及 git 钩子(写入或删除 `.git/hooks/*`、修改 `core.hooksPath`)。如果没有它,Agent 只需一次文件写入就能关闭守卫。
- **`[project-config-guard]`:** 在 Agent 编辑 `.agentic/project.json` 之前征求确认,该文件决定重置或安装哪个应用,以及哪些额外文件算作机密。
- **`[codegraph-guard]`:** 拒绝直接使用 `codegraph` CLI;Agent 使用 `guard-blast` 的包装脚本 `cg.py`,它只输出名称和行号(§4.3)。
- **`[global-change-guard]`:** 在执行 `curl ... | sh`(未经审查的远程代码)以及 `git config --global` / `--system` 写入(会影响本机上的所有仓库)之前征求确认。
- **`[attribution-guard]`:** 当提交信息、标题或正文带有 AI 署名时,拒绝 `git commit`、`gh pr create|edit` 和 `glab mr create|update`:指向 AI 工具的 `Co-Authored-By:` trailer、"Generated with [Claude Code](...)" 之类的行,或 AI 会话链接。AI trailer 通过机器人邮箱(`noreply@anthropic.com`、`noreply@openai.com`、`cursoragent@cursor.com`、Copilot 机器人地址)或与工具名完全相同的名字来识别,可带也可不带模型和版本(`Claude Sonnet 5.6`、`Codex`、`Gemini`、`Copilot`)。人类共同作者会保留,包括名叫 Claude Dupont 的人,仅仅提到某个工具的文字也会保留。守卫只读取命令行,因此看不到放在文件里的信息(`git commit -F <file>`、`gh pr create --body-file`)或复用的信息(`git commit -C`、`gh pr create --fill`);由 `--git-hook` 安装的 `commit-msg` 钩子(§4.7)会从每条提交信息中删除这些行。从文件读取的 pull request 正文则没有任何检查。

> **协议与局限。** 在 Claude Code 上,守卫使用官方文档中的 `hookSpecificOutput.permissionDecision` 协议(`deny` / `ask`;不输出 = 无异议,因此常规的权限提示依然适用);在 Antigravity 上则保留旧版的 `{"decision": ...}` 输出。Gemini CLI(已于 2026 年 6 月被 Antigravity CLI 取代)使用不同的工具名称和自己的 `settings.json` 钩子;安装脚本不会在那里注册守卫。它是一个基于正则的守卫,而不是沙箱:经过混淆的 Shell 命令(`eval`、base64)和间接读取(对存放机密的目录执行 `grep -r`)无法被检测到——请保留代码片段中的 `permissions.deny` 规则作为第二道防线。两个新增守卫只能看到工具写入和字面命令行:在脚本内部做同样事情的操作(`bash setup.sh`)无法被检测到。`git push` 始终会要求确认。Cursor 和 Codex 不会在 Agent 执行操作时调用守卫;`pre-tool-guard.py --check` 和 `--git-hook` 的 pre-commit 检查可以在使用任意 Agent 或不使用 Agent 时应用守卫的文件规则(§4.7)。

### 🛠️ 第 3 层:11 个专用 Agent 技能(`skills/`)—— *按需调用的工作流*

| 技能 | 目录 | 触发方式 / CLI 命令 | SDLC 阶段 | 核心职责 |
| :--- | :--- | :--- | :--- | :--- |
| **`plan-feature`** | `skills/plan-feature` | `/plan-feature <PRD/Brief>` | 规划(Plan) | 将含糊的 PRD/Figma 整合为统一、精简的 `plans/<EPIC>/PLAN.md`。 |
| **`plan-slicing`** | `skills/plan-slicing` | `/plan-slicing init\|plan\|step` | 规划(Plan) | 借助 `CONTRACT.md` 将 Epic 拆解为可并行、可 Mock 的垂直切片(每个 MR $\le 300$ 行)。 |
| **`code-domain`** | `skills/code-domain` | `/code-domain <file>` | 编码(领域层) | 将业务逻辑抽取为纯 Kotlin 的 UseCase/Entity,不依赖任何 Android 框架。 |
| **`test-hunter`** | `skills/test-hunter` | `/test-hunter <ticket\|log>` | 测试(诊断) | 严格只读的根因调查者。生成诊断报告,不修改任何代码。 |
| **`guard-blast`** | `skills/guard-blast` | `/guard-blast <target>` | 守护(安全) | 计算影响范围(Blast Radius),锁定可编辑文件白名单,并推导出有针对性的回归测试矩阵。 |
| **`test-author`** | `skills/test-author` | `/test-author <target>` | 测试(编写) | 编写确定性、语义化的 Maestro YAML 测试 flow,并由 `validate-flow.py` 校验。 |
| **`test-runner`** | `skills/test-runner` | `/test-runner <target> [-m ...]` 或 CLI | 测试(执行) | 大规模测试运行器,支持 ANSI 终端实时输出、失败快照以及零 Token 消耗的预设模式。 |
| **`flow-bug`** | `skills/flow-bug` | `/flow-bug <TICKET>` | 流程(编排) | 完整的 Bug 生命周期编排器(理解 $\to$ 修复 $\to$ 证明 $\to$ 报告),包含 3 个人工评审关卡。 |
| **`flow-task`** | `skills/flow-task` | `/flow-task <TICKET>` | 流程(编排) | 独立的 Sprint 任务编排器(理解 $\to$ 构建 $\to$ 证明 $\to$ 报告),无需预先定义契约。 |
| **`ship-mr`** | `skills/ship-mr` | `/ship-mr` | 交付(Ship) | 对照测试证据和已验证的结论审查 git diff;起草约定式提交信息和 MR 描述(仅当 `commit_policy` 为 `agent` 时才提交,§4.4)。 |
| **`context-init`** | `skills/context-init` | `/context-init [init\|update]` | 接入(上下文) | 基于真实代码编写项目指令文件以及一个由六个文件组成、有大小预算的记忆库;只涉及项目文件,并检查是否包含机密信息。 |

---

## 3. 实战协同:整个生态如何配合工作

每个技能各自解决一个特定瓶颈,而它们真正的价值体现在被串联成端到端流水线时。

### 流水线 1:功能开发(原始 PRD $\to$ 生产就绪 MR)

**场景:** 构建一个自动化促销折扣功能(`EPIC-42: Customer Checkout Voucher Discount`)。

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

**分步演练:**
1. **整合需求:**
   ```bash
   /plan-feature docs/prds/checkout-discount.md
   ```
   *结果:* Agent 分析 Figma 链接和 PRD,生成 `plans/EPIC-42/PLAN.md`,其中包含 3 个用户故事以及自成一体的 Slack 澄清问题片段。

2. **建立契约与渐进式垂直切片(跨多个全新会话):**
   ```bash
   # 会话 1(Lead):冻结契约和切片概览表,然后执行 /clear
   /plan-slicing init EPIC-42

   # 会话 2(负责 slice-01 的开发者):仅为 slice-01 规划步骤大纲(step-01..step-05),然后执行 /clear
   /plan-slicing plan slice-01
   ```
   *结果:* 创建 `plans/EPIC-42/CONTRACT.md`,定义接口 `VoucherRepository` 和数据类 `DiscountResult`,然后在 `plans/EPIC-42/PLAN.md §4` 中为 `slice-01` 列出 `step-01..step-05` 的大纲(每步 $\le 300$ 行),而不会臆造其他切片的细节。

3. **抽取纯领域层,每个全新会话只构建一个步骤(遵循 `rules/code-hygiene.md`):**
   ```bash
   # 会话 3(负责 step-01 的开发者):扫描 step-01 相关代码,制定微计划,抽取领域层并实现 step-01
   /code-domain app/src/main/java/com/app/discount/LegacyDiscountHelper.kt
   /plan-slicing step slice-01 step-01
   ```
   *结果:* `code-domain` 创建纯净的 `CalculateVoucherDiscountUseCase.kt` 和 `DiscountError.kt`,不含任何 Android 依赖。`rules/code-hygiene.md` 会自动强制执行精简 SOLID、只写 Why 的注释以及 YAGNI 精简原则。

4. **编写并校验设备测试:**
   ```bash
   /test-author plans/EPIC-42/PLAN.md --domain 04-discount
   python3 skills/test-author/scripts/validate-flow.py .maestro/EPIC-42/04-discount/
   ```
   *结果:* 在 `.maestro/EPIC-42/04-discount/ac-01-apply-valid-voucher.yaml` 生成一个确定性的 Maestro 测试 flow,并通过静态校验。

5. **在设备上验证并交付:**
   ```bash
   python3 skills/test-runner/scripts/suite-runner.py .maestro/EPIC-42/04-discount/ -m step
   /ship-mr
   ```
   *结果:* 一个独立的终端窗口会打开,实时输出模拟器上的测试执行过程。所有步骤通过后,`/ship-mr` 会审查 diff、核对测试日志,并整理出一份可直接提交代码评审的干净 MR。

---

### 流水线 2:高置信度的 Bug 修复(Jira $\to$ 经过验证的修复)

**场景:** 客户 Bug `APP-8092: App crashes with NullPointerException when checking out with an empty cart`。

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

### 流水线 3:遗留代码现代化与 Clean Architecture 抽取

**场景:** 重构一个 1,600 行的 `UserProfileViewModel.kt`,它在 UI 处理函数中直接读取 `SharedPreferences` 并发起网络请求。

```mermaid
flowchart LR
    VM(["📦 Legacy ViewModel<br/>(1,600 lines)"]) --> GB["1. /guard-blast<br/>(Lock Scope to Profile Module)"]
    GB --> CD["2. /code-domain<br/>(Extract Pure Kotlin UseCases)"]
    CD --> CH["3. rules/code-hygiene.md<br/>(Lean SOLID, Why-Only Docs, YAGNI)"]
    CH --> ETA(["✅ suite-runner.py -m regression<br/>(Confirm Zero Regression)"])
```

---

## 4. 前置条件与安装指南

### 4.1. 环境前置条件
- **操作系统:** macOS(推荐,支持基于 AppleScript 的终端实时输出)或 Linux。
- **运行时:** Python 3.9+、JDK 17+、Android SDK。仅在使用 CodeGraph 时需要 Node.js(§4.3)。
- **必需的 CLI:**
  - `adb` 已配置在系统 PATH 中(`adb devices`)。
  - 已安装 [Maestro CLI](https://maestro.mobile.dev/)(`curl -fsSL "https://get.maestro.mobile.dev" | bash`)。请你自己运行这条命令:当 Agent 把下载内容通过管道传给 Shell 时,守卫会要求确认。
- **真机或模拟器:** 一台已开启 USB 调试的活动 Android 设备。

### 4.2. 快速安装(`install.sh` —— Antigravity、Claude Code、Cursor 与 Codex)

在本机克隆一次本仓库,然后使用 [`install.sh`](./install.sh) 把全部 11 个技能、始终生效的规则以及 PreToolUse 钩子复制(默认)或以 `--symlink` 方式链接到你的项目(任意技术栈)或全局配置中。**请先审查仓库并固定到某个提交**——这些文件会引导一个能够执行 Shell 命令的 Agent:

```bash
git clone https://github.com/ductam1987/agentic-sdlc.git
cd agentic-sdlc
chmod +x install.sh
```

#### 方案 A:安装到指定的 Android 项目(工作区范围 —— 团队推荐)
```bash
# 为所有 Agent 安装:Antigravity(.agents/)、Claude Code(.claude/)、Cursor(.cursor/)和 Codex(.agents/ + AGENTS.md)
./install.sh --project /path/to/your-android-app --target all

# 或者仅为 Antigravity(.agents/)安装
./install.sh --project /path/to/your-android-app --target agy

# iOS、后端或 Web 仓库:记录技术栈,使 flow 技能使用 run-task.py 而不是设备运行器(§4.6)
./install.sh --project /path/to/your-service --target claude --stack backend   # ios | web | other
# 一个仓库包含多个平台:在仓库根目录安装一次,然后在 "targets" 中列出它们(§4.6)

# 或者仅为 Claude Code(.claude/)安装
./install.sh --project /path/to/your-android-app --target claude

# Claude Code:同时在 .claude/settings.json 中注册守卫钩子 + 机密文件拒绝列表(会先备份)。
# Claude Code 会忽略 hooks.json —— 不加这个参数,守卫就不会生效。
./install.sh --project /path/to/your-android-app --target claude --register-hooks

# Cursor(.cursor/)和 Codex(.agents/ + AGENTS.md 中的一个区块);多个 target 可以用逗号组合。
# --git-hook 会添加一个 pre-commit 检查,适用于任意 Agent,也可以完全不用 Agent(§4.7)。
./install.sh --project /path/to/your-android-app --target cursor,codex --git-hook
```

`--target all`(默认值)表示全部四个:`agy`、`claude`、`cursor` 和 `codex`。

安装行为(默认安全):
- **默认使用复制模式。** `--symlink` 会让这里的每一次 `git pull` 立即改变所有已安装项目中的 Agent 行为——仅对你完全信任的仓库使用它。
- 目标位置已存在但内容*不同*的文件会被**移动到 `.agentic-install-backups/<timestamp>/`**,绝不会被删除。
- `--project` 会在项目的 `.gitignore` 中追加一个忽略块(`.maestro/**/e2e-runs/`、`.maestro/**/issues/`、`.maestro/.run/`、`.worktrees/`、`.claude/figma-cache/`、`.agentic-install-backups/`、`.agentic/runs/`),因为测试产物(logcat、截图、UI dump)可能包含 Token/个人敏感信息(PII)。如果项目的 `.gitignore` 不能改动,可使用 `--no-gitignore` 跳过,并自行把这些条目加入 `.git/info/exclude`。
- 当 `.agentic/project.json` 不存在时,`--project` 还会根据模板创建它(已存在时绝不覆盖,§4.4),并安装 `scripts/init-worktree.sh`。
- 在复制模式下,技能文档会被改写为使用安装后的路径来引用其脚本(`.claude/skills/...`、`.agents/skills/...`;`--global` 时为 `~/.claude/skills/...`,因此主目录路径中含空格也能正常工作)。
- `install.sh` 不会修改目标文件夹之外的任何内容。安装完成后,运行一次 `/context-init` 来编写项目的指令文件和记忆库(§4.5)。

#### Claude Code 钩子注册(手动方式)
Claude Code **只**从 `settings.json`(键 `hooks`)加载钩子。把 [`hooks/claude-settings.snippet.json`](./hooks/claude-settings.snippet.json) 合并到 `.claude/settings.json`(或 `~/.claude/settings.json`;此时脚本路径请使用 `$HOME/.claude/...`),然后用 `/hooks` 和 `/permissions` 确认。该片段还会为凭据文件添加 `permissions.deny` 规则。冒烟测试:让 Agent 把 `import android.os.Bundle` 写入 `/domain/` 下的某个文件——它必须被拒绝。

#### 方案 B:在本机全局安装,作用于所有项目
```bash
# 全局安装到 ~/.gemini/config/(Antigravity)、~/.claude/(Claude Code)、
# ~/.cursor/skills/(Cursor)以及 ~/.agents/ + ~/.codex/AGENTS.md(Codex)
./install.sh --global --target all --register-hooks
```
Cursor 不读取任何全局规则文件:请把 `~/.cursor/rules/code-hygiene.mdc`(去掉其 `---` 头部)粘贴到 *Cursor Settings → Rules → User Rules* 中。`--git-hook` 只能按项目使用。全局安装不再把 `init-worktree.sh` 复制到 Agent 文件夹中;它位于每个项目的 `scripts/` 中。

### 4.3. 可选:CodeGraph 调用图(供 `guard-blast` 使用)

[CodeGraph](https://github.com/colbymchenry/codegraph)(MIT)会在本地构建一张调用图,`guard-blast` 用它来扩充下游影响(Downstream Impact)列表并找出受影响的测试。没有它,所有流程照常工作,报告中会注明已跳过此步。

- **安装:** `npm install -g @colbymchenry/codegraph@1.6.4`(只接受这个版本)。包装脚本也会在 `~/.local/node/bin` 中查找。
- **不要运行 `codegraph install`**(它会添加一个 MCP 服务器、在 `CLAUDE.md`/`AGENTS.md` 中添加一个章节,并添加自动放行的权限),也不要使用 `curl | sh` 安装方式。
- Agent 只使用 `skills/guard-blast/scripts/cg.py`(`index`、`impact`、`callers`、`affected`、`find`)。它会关闭遥测、更新检查、后台守护进程和二进制下载,并且只输出名称、路径和行号。守卫会拒绝直接调用原始 CLI;Claude 设置会拒绝 `mcp__codegraph`。
- **重复检查。** 在 `flow-task` 或 `flow-bug` 新增类、函数或文件之前,它会运行 `cg.py find "<名称>"` 和 `cg.py find "<描述其功能的几个词>"`,打开每个命中项并复用或扩展它,然后在状态文件和报告中为每个新符号记录一行 `Duplicates:`。搜索按词匹配,而不是按含义匹配(`PriceFormatter` 找不到 `formatPrice`,`format price` 可以),所以没有命中并不能证明不存在:此时 flow 会继续搜索文本。没有 CodeGraph 时,该检查只依靠 grep。
- 索引存放在 `.codegraph/` 中,该目录会自行忽略;不会修改任何项目文件。
- **冲突检查(只需要 git,不需要 CodeGraph)。** `flow-task` 和 `flow-bug` 在文件列表确定后运行 `python3 skills/guard-blast/scripts/conflicts.py <files>`,并在改动完成后再运行一次。它会列出:领先于 base 且修改了其中某个文件的其他分支,并附上与 `HEAD` 试合并的结果(不写入任何内容);对这些文件有未提交改动的其他 worktree(并行的 agent);以及在本分支开始之后修改了其中某个文件的 base 分支。每个发现都会成为 Gate 1 的一个问题,并在报告中记为一行 `Conflicts:`;agent 绝不会通过 merge 或 rebase 来解决它。脚本只读取本地 git 数据,因此没人推送或尚未 fetch 的分支是看不到的(`--fetch` 会先 fetch),未提交的改动只按文件名比较。最后一次提交早于 60 天的分支会被跳过(`--days N`)。
- **在一个小型 Kotlin 示例上的观察结果(1.6.4):** 接口方法、实现、DI 模块和单元测试之间的关联都能找到,未被跟踪的文件也能找到。`operator fun invoke` 调用无法从 `invoke` 追踪(请查询类名);XML 中的 `android:onClick` 无法追踪。尚未在大型应用上测量,网络流量也尚未审计。

### 4.4. 项目配置(`.agentic/project.json`)

当该文件不存在时,`install.sh --project` 会根据 [`templates/project.example.json`](./templates/project.example.json) 创建它。每个键都是可选的;空值表示"使用默认值"。

| 键 | 使用方 | 示例(多 flavor 应用) |
|---|---|---|
| `app_pkg` | `suite-runner.py`(重置、预检)。`--app-pkg` 和 `ANDROID_APP_PKG` 的优先级高于它。 | `"com.acme.tracker"` |
| `splash_activity` | `suite-runner.py` 在 flow 之间重新启动应用 | `".ui.SplashActivity"` |
| `apk_glob` | `--install` 选取与之匹配的最新 APK,路径相对于项目根目录 | `"mobile/build/outputs/apk/dev/debug/*.apk"` |
| `tasks.build`(或 `tasks.assemble`)/ `tasks.unit_test` / `tasks.lint` / `tasks.e2e` | 技能用来替代 `./gradlew assembleDebug` / `testDebugUnitTest` / linter 的命令;`tasks.e2e` 仅用于非 Android 技术栈 | `"./gradlew :mobile:assembleDevDebug"` |
| `secret_paths` | 守卫,在其内置列表之外额外使用。`name/` = 路径中任意位置的该文件夹;其他写法都是针对文件名的 glob | `["release_key/", "keyinfo.txt", "*.rtf"]` |
| `commit_policy` | 守卫、常驻规则和 flow 技能。`user`(默认,为空时也是):agent 从不暂存或提交。`agent`:在你批准某个 gate 之后,agent 按文件名暂存已报告的文件并运行普通的 `git commit`;push、amend、merge、cherry-pick 和 revert 仍需你同意 | `"agent"` |

- 如果没有设置 `apk_glob`,当存在多个变体的 debug APK 时 `--install` 会停止,因为最新的那个可能指向生产环境。
- Agent 编辑此文件前,守卫会征求确认。通过 Shell 进行的编辑无法被检测到。
- **`commit_policy`** 需要主动开启(`install.sh --commit-policy agent` 会写入新的配置)。设为 `agent` 后,请在修改后重新运行 `install.sh ... --register-hooks`:设置脚本会把 `Bash(git commit *)` 从 Claude Code 的拒绝列表中去掉。`--global` 安装始终保留这条拒绝规则,需要手动移除。Agent 只在你批准的 gate 之后提交,从不 push,也不添加 AI 署名。在 Cursor 和 Codex 上没有任何机制强制执行这一点,那里它只是规则文本。 设为 `agent` 时,守卫拒绝暂存全部文件(`git commit -a`、`git add -A`、`-u`、`.`),并在 `--no-verify`、`git -c core.hooksPath=...`、`git reset --soft|--mixed <ref>` 和 `git branch -D` 之前先问你。在两种取值下,写入 `.agentic/project.json` 或 agent 设置的 shell 命令(`sed -i`、`>`、`>>`、`tee`、`cp`、`mv`、`rm`)都会被询问,所以 agent 无法自行更改策略;读取这些文件不会被询问。
- `stack`、`tasks.build`、`tasks.e2e`、`domain_rules` 和 `targets` 在 §4.6 中说明。`tasks.assemble` 仍会被当作构建命令读取。
- 复制安装的技能使用安装后的路径(`.claude/skills/...`)引用其脚本。使用 `--symlink` 时,文档保留仓库路径 `skills/...`。

### 4.5. 项目上下文:指令文件与记忆库(`/context-init`)

Agent 开始每个会话时对项目都毫无记忆。`/context-init` 把这些知识一次性写下来,而始终生效的规则(§6)会让之后的每个任务都去读取它。

| 文件 | 内容 | 上限 |
|---|---|---|
| `CLAUDE.md` / `AGENTS.md` / `GEMINI.md` | 应用是什么、硬性约束(每条都附带*原因*)、仓库结构、架构、完成标准(Definition of Done)、常见陷阱 | 保持简短;每个会话都会加载 |
| `memory-bank/projectbrief.md` | 范围、目标、事实来源(source of truth) | ≤3 KB |
| `memory-bank/productContext.md` | 项目为何存在、应当如何运作 | ≤4 KB |
| `memory-bank/systemPatterns.md` | 架构、决策、模式 | ≤8 KB |
| `memory-bank/techContext.md` | 技术、环境搭建、约束 | ≤4 KB |
| `memory-bank/activeContext.md` | 当前重点、近期变更、待解决问题 | ≤6 KB |
| `memory-bank/progress.md` | 已完成的部分、剩余工作、已知问题 | ≤6 KB |

这六个文件合计不超过 30 KB,以便能被完整读取。它们记录的是当前状态,而不是变更日志。

设计取舍(全部确保改动只发生在项目内部):
- **不做全局写入。** 不会向 `~/.claude.json`、`~/.claude/settings.json`、`~/.claude/CLAUDE.md` 或全局 gitignore 添加任何内容。"仅保留在本地"只使用本仓库的 `.git/info/exclude`。
- **没有 MCP 服务器,没有 `curl | sh`。** 通过 Grep/Read 读取代码;调用图相关的问题通过 `cg.py` 处理(§4.3)。
- **命令只有一个来源。** 指令文件指向 `.agentic/project.json` 中的 `tasks.*`,不重复列出命令。
- **机械式检查。** 当出现以下情况时,`python3 skills/context-init/scripts/context.py check` 会失败:文件缺失或超出预算、出现疑似凭据的内容(只打印键名,绝不打印值)、出现绝对的 home 路径、残留模板占位符,以及出现通过 `--forbid` 传入的词。
- **备份不会被提交。** `context.py backup` 会把旧文件移动到 `<git-dir>/agentic-backup/<timestamp>/`。
- **局限。** 机密扫描基于模式匹配的启发式方法,并非严格证明。这些文件由 Agent 根据它读取的代码编写,因此请审阅一次;检查无法判断某条陈述是否属实。

### 4.6. Android 以外的技术栈(iOS、后端、Web)以及一个仓库包含多个平台

Android 是本工具集最初面向的技术栈,也是唯一拥有设备运行器的技术栈。iOS、后端和 Web 代码可以使用所有不依赖 Android 设备的部分:

| 组成部分 | Android | iOS / 后端 / Web |
|---|---|---|
| 始终生效的规则、守卫(提交、机密、Agent 配置、全局变更) | ✅ | ✅ |
| `plan-feature`、`plan-slicing`、`test-hunter`、`guard-blast`、`ship-mr`、`context-init` | ✅ | ✅(示例偏向 Android) |
| `flow-task`、`flow-bug` | ✅ 在设备上 | ✅ 用 `tasks.e2e` 替代设备步骤 |
| `code-domain` | ✅ Kotlin 参考资料 | 工作流适用;其他语言的参考资料尚未编写 |
| `test-author`、`suite-runner.py`、`device.py`(Maestro、adb) | ✅ | ❌ 不使用 |
| iOS 模拟器运行器(相当于 `suite-runner.py`) | — | ❌ 尚未编写;iOS 通过 `tasks.e2e` 验证(例如经由 `xcodebuild test` 运行 XCUITest) |

在 `.agentic/project.json` 中进行配置(`install.sh --stack ios|backend|web|other` 会写入第一行):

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

- **`stack`** 告诉 `flow-task` / `flow-bug` 适用哪些工具:`android` 使用设备运行器,其他任何值(`ios`、`backend`、`web`、`other`)使用 `tasks.*`。为空时表示 `android`。
- **`tasks.*`** 无论使用哪种构建工具(npm、pytest、go、mvn、gradle ...),都通过同一个脚本运行:
  ```bash
  python3 skills/test-runner/scripts/run-task.py build | unit_test | lint | e2e [--target <name>] [-- <extra args>]
  ```
  完整输出写入 `.agentic/runs/<task>-<time>.log`;Agent 只看到 `PASS` / `FAIL`,失败时还会看到最后 40 行。留空的任务会被报告为未配置(退出码 2),绝不会被猜测。
- **配置的命令会先经过守卫。** 如果守卫会拒绝它或要求确认(提交、推送、机密文件),`run-task.py` 就不会运行它(退出码 3)。
- **`domain_rules`** 让领域纯净性守卫适用于任何语言:向 `path` 中写入并引入了列出模块的操作会被拒绝。名称匹配的是完整的模块名,或以 `.` 或 `/` 分隔的前缀(`express` 不匹配 `express-validator`;`org.springframework` 匹配 `org.springframework.web`)。
#### 一个仓库包含多个平台(`targets`)

顶层的单个 `stack` 只适合只有一个平台的仓库。当仓库包含更多平台(Android 应用、iOS 应用、Web 客户端、服务端)时,请在 `targets` 中逐一列出。此时技术栈由文件所在的目录决定,因此 Web 或 Go 的缺陷不会再被要求用 Maestro 证明,而 Android 的改动仍然会在设备上验证:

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
python3 skills/test-runner/scripts/run-task.py targets                    # 每个 target、它的技术栈以及属于它的已改动文件
python3 skills/test-runner/scripts/run-task.py targets web/src/cart.ts    # 某个文件属于哪个 target
python3 skills/test-runner/scripts/run-task.py unit_test --target web     # 在 web/ 目录内运行该 target 的命令
python3 skills/test-runner/scripts/run-task.py size                       # flow 大小限制所统计的变更文件数和行数
```

- **一个 target** 需要 `name`(字母、数字、`_`、`.`、`-`)和位于项目内的 `path`;`stack` 默认取顶层的值,`tasks` 使用同样的四个键。匹配到的最深目录拥有该文件,因此位于 `"."` 的 target 可以接收其余所有文件。无法使用的条目会被跳过,并由 `run-task.py targets` 报告。
- **target 的命令在该 target 的目录中运行**,日志为 `.agentic/runs/<target>-<task>-<time>.log`。`--target` 绝不会回退到顶层的 `tasks` 或其他 target:为空的任务会被报告为未配置。
- **不带 `--target`** 时与以前一样使用顶层的 `tasks`,因此那里可以放针对整个仓库的命令。如果该任务为空而又存在 targets,脚本会列出 target 名称,而不会运行任何命令。
- **`flow-task` / `flow-bug`** 以 `run-task.py targets` 开始,记录工单涉及的 target,并对每个 target 分别应用 Android 分支或通用分支。不属于任何 target 的文件会在 Gate 1 提出询问。
- **共享代码(`also_verify`)。** 一个文件只属于一个 target,但共享模块(Kotlin Multiplatform 的 `shared/`)会在多个平台上运行。给该 target 加上 `"also_verify": ["android", "ios"]`。当它拥有变更文件时,`run-task.py targets` 会在该行末尾输出 `also verify: android, ios`,flow 技能随后运行这些 target 的 `build` 和 `unit_test` 并逐一报告结果(未配置的任务报告为 "not run")。不是 target 的名字会被报告出来。
- **一起变更的文件(`size_groups`)。** 每种语言一个字符串文件会突破 `flow-task` 和 `flow-bug` 的大小限制。在顶层列出 glob,例如 `"size_groups": ["app/src/main/res/values*/strings.xml", "ios/*.lproj/Localizable.strings"]`。此后 `run-task.py size` 把匹配同一个 glob 的文件算作一个文件,并且只计入其中最大成员的变更行数;`*` 也可以跨目录匹配。范围允许列表仍然列出每一个文件。
- **仍保留在顶层的内容:** `app_pkg`、`splash_activity` 和 `apk_glob`(设备运行器每个仓库驱动一个 Android 应用;`apk_glob` 和 `.maestro/` 相对于仓库根目录)、`secret_paths`,以及本来就按目录生效的 `domain_rules`。
- **未覆盖的部分。** iOS 没有模拟器运行器,Web 没有浏览器运行器:它们通过项目自己的 `tasks.e2e` 验证。按 target 选择工具是由技能文本规定的,因此其可靠程度取决于 agent 是否遵循;`run-task.py` 本身只会拒绝未配置的 target 或任务。假定每个仓库只有一个 Android 应用。跨平台框架(Flutter、React Native、KMP)尚未试过:请使用 `other` 并配置它们自己的命令。

- **局限。** 导入检测基于行模式(`import`、`from`、`using`、`use`、`#include`、`require(`,以及像 Go import 块中那样单独出现的带引号路径);只包含一个带引号模块名的行可能被误判,动态导入则无法被识别。`application.yml` 或 `appsettings.json` 之类的文件不会被视为机密,因为它们通常只存放普通配置;请把你自己的机密文件加入 `secret_paths`。

### 4.7. 其他 Agent(Cursor、Codex、ChatGPT)以及完全不用 Agent

技能和规则都是纯 Markdown,所有脚本都是只用标准库的 Python,因此工具集的大部分内容可以配合任何助手使用。守卫是依赖 Agent 的部分:只有在 Agent 把它作为钩子调用时,它才会在 Agent 的操作上运行。

| 部分 | Claude Code / Antigravity | Cursor | Codex CLI | ChatGPT(网页版) | 不用 Agent |
|---|---|---|---|---|---|
| 技能 | ✅ `.claude/skills/`、`.agents/skills/` | ✅ `.cursor/skills/` | ✅ `.agents/skills/` | 把 `SKILL.md` 的内容粘贴到聊天中 | 当作检查清单阅读 |
| 始终生效的规则 | ✅ | ✅ `.cursor/rules/code-hygiene.mdc`(`alwaysApply: true`) | ✅ 通过 `AGENTS.md` 中指向该规则的一个区块 | 把它粘贴到聊天中 | — |
| 在 Agent 的每次操作上运行守卫 | ✅(Claude Code:`--register-hooks`) | ❌ | ❌ | ❌ | — |
| 提交时由守卫检查文件(`--git-hook`) | ✅ | ✅ | ✅ | ✅ | ✅ |
| 脚本(`suite-runner.py`、`run-task.py`、`validate-flow.py`、`context.py`、`cg.py`、`device.py`、`init_worktree.py`) | ✅ | ✅ | ✅ | 由你自己运行 | 由你自己运行 |

**不依赖 Agent 的守卫。** `pre-tool-guard.py --check` 会对已暂存的文件应用守卫的文件规则(机密文件、`domain_rules` 以及 `/domain/` 中的 `android.*` 导入、Maestro flow 命名、坐标点击、缺少断言),每个问题输出一行,只要发现问题就以退出码 1 退出。它不需要 AI,也不需要网络:

```bash
python3 .agents/hooks/scripts/pre-tool-guard.py --check                  # 已暂存的文件
python3 .agents/hooks/scripts/pre-tool-guard.py --check app/domain/*.kt  # 指定的文件,从磁盘读取(CI)
```
该脚本位于你所安装 target 的文件夹下:`.agents/`(agy、codex)、`.claude/` 或 `.cursor/`。退出码:0 表示没有问题,1 表示发现问题,2 表示在 git 仓库之外且未指定任何文件。指定的文件会相对于仓库根目录进行检查,因此 `.agentic/project.json` 在任何子文件夹中都会生效。

`install.sh --project <dir> --git-hook` 会把它安装为 `.git/hooks/pre-commit`,这样每次提交都会被检查,无论代码是谁或什么写的。`git commit --no-verify` 可以跳过一次。已经存在的 `pre-commit` 钩子(Husky、pre-commit 框架或你自己的钩子)会保持不变,安装脚本会打印出需要添加进去的那一行。当 `--project` 是仓库的子文件夹时(请在仓库根目录上运行安装脚本),或者当 `core.hooksPath` 指向仓库之外时(此时安装脚本会打印出需要添加到那里的那一行),不会安装该钩子。在 Agent 写入或删除 git 钩子、或修改 `core.hooksPath` 之前,守卫会征求确认。

同一个参数还会安装 `.git/hooks/commit-msg`:它从提交信息中删除 AI 署名行,然后让提交继续(模式与 `[attribution-guard]` 相同,见 §2)。它对每次提交都生效,包括 `git commit -F <file>` 以及由人或没有守卫的 agent 所做的提交。可以用 `python3 .agents/hooks/scripts/pre-tool-guard.py --strip-attribution <信息文件>` 自行检查一条信息。已有的 `commit-msg` 钩子会保持不动,安装器会打印需要添加的那一行;子目录和 `core.hooksPath` 的限制与 `pre-commit` 相同。没有 `python3` 时钩子会给出警告,提交原样通过。`git commit --no-verify` 会跳过这两个钩子。

**局限。**
- 提交检查只覆盖文件。命令规则(`git push`、直接运行 `maestro test`、`curl | sh`、多设备时的安装)需要 Agent 钩子,因此只在 Claude Code 和 Antigravity 上生效。
- 守卫向 Agent 提出的确认(编辑 Agent 设置、`.agentic/project.json`)在提交时会被跳过;它们针对的是 Agent,而不是代码。
- Codex 读取该规则,只是因为 `AGENTS.md` 让它这么做;Cursor 和 Codex 都会自行决定何时加载技能。那些用 `AskUserQuestion` 暂停等待你批准、或用 `/clear` 开启新会话(Claude Code 的功能)的技能,在这些工具中会改用普通文本提问;在技能写着 `/clear` 的地方,请开启一个新的聊天。
- `token-usage.py` 只读取 Claude Code 和 Antigravity 的会话记录。

---

## 5. 详细命令参考(11 个核心技能)

以下是全部 11 个技能的确切触发方式、语法、参数、输入和输出:

### 5.1. `plan-feature` —— 精简需求与用户故事
- **使用时机:** 从原始 PRD、Figma 链接、Jira Epic 或模糊的需求开始一个新功能时。
- **触发方式 / 命令:**
  ```bash
  /plan-feature docs/prds/checkout-discount-prd.md
  # 或
  /plan-feature "Build a biometric login option for users"
  ```
- **输入:** 原始需求文本、PRD Markdown 文件或用户提示词。
- **输出:** 创建或更新 `plans/<EPIC>/PLAN.md`,其中包含整合后的需求、自成一体的待澄清问题(附带针对不同角色的 Slack 片段)、Anomaly Triangle 用户故事以及技术风险。

---

### 5.2. `plan-slicing` —— 三层 JIT 契约与阶梯式拆解
- **使用时机:** 需要把一个 Epic 的用户故事拆分为可并行、可评审的切片($\le 300$ 行),同时避免因一次性扫描整个 Epic 而导致 AI 产生幻觉时。
- **触发方式 / 命令(3 个相互隔离的会话层级 —— 状态持久化在文件中,层级之间执行 `/clear`):**
  ```bash
  # 第 1 层(Lead 会话):冻结契约并列出高层级的切片概览(尚未规划),然后执行 /clear
  /plan-slicing init ORDER-DISCOUNT

  # 第 2 层(切片负责人的全新会话):只把分配给你的切片(例如 slice-01)切分为步骤大纲(step-01..step-05),然后执行 /clear
  /plan-slicing plan slice-01

  # 第 3 层(每个步骤 1 个全新会话):只扫描 step-01 相关代码,制定微任务计划、编码、验证并交付 MR,然后执行 /clear
  /plan-slicing step slice-01 step-01
  ```
- **输入:** `plans/<EPIC>/PLAN.md`。
- **输出:** `plans/<EPIC>/CONTRACT.md`(Mock 接口、DTO),以及写在 `plans/<EPIC>/PLAN.md §4` 中的内联步骤执行阶梯(精简的双文件架构)。

---

### 5.3. `code-domain` —— 纯领域逻辑抽取
- **使用时机:** 需要把业务逻辑从臃肿的 ViewModel、Activity 或遗留辅助类中重构出来,形成纯 Kotlin 的 Clean Architecture 时。
- **触发方式 / 命令:**
  ```bash
  /code-domain app/src/main/java/com/app/user/UserViewModel.kt
  ```
- **输入:** 包含混杂逻辑和 Android 框架调用的目标 Kotlin 源文件。
- **输出:**
  - 评估复杂度(如果只是简单的 CRUD,会建议跳过抽取)。
  - 生成持续更新的领域规格说明:`docs/domain/<feature_name>.md`,并在审批关卡处暂停。
  - 创建纯 Kotlin 的 UseCase(`ApplyDiscountUseCase.kt`)、Entity 和密封错误类型(Sealed Errors),不含任何 `android.*` 导入。

---

### 5.4. `test-hunter` —— 只读的缺陷诊断
- **使用时机:** 在不修改代码的前提下分析 Jira 缺陷、崩溃日志或用户 Bug 报告时。
- **触发方式 / 命令:**
  ```bash
  /test-hunter "APP-8092: ANR occurs when user submits checkout with zero quantity items"
  # 或
  /test-hunter crash-logs/anr-trace.txt
  ```
- **输入:** Bug 描述、堆栈跟踪或 logcat 输出。
- **输出:** 一份结构化的 `DIAGNOSIS` 报告,包含根因失效机制、确切的触发条件以及受影响源文件列表。**(不修改任何代码文件。)**

---

### 5.5. `guard-blast` —— 影响范围与回归矩阵
- **使用时机:** 修复 Bug 时完成诊断之后,或者 PRD/Figma 需求在 Sprint 中途发生变更时。
- **触发方式 / 命令:**
  ```bash
  # 模式 1:进行中途的 PRD/设计变更差异
  /guard-blast spec docs/prds/v1.md docs/prds/v2.md

  # 模式 2:Bug 修复的影响范围与白名单定义
  /guard-blast plans/APP-8092/flow-bug.md
  ```
- **输入:** 来自 `test-hunter` 的诊断结果,或 PRD 文档之间的差异。
- **输出:** 严格的可编辑文件白名单,以及按优先级排列的三层回归测试矩阵(`plans/<TICKET>/regression-plan.md`)。

---

### 5.6. `test-author` —— Maestro YAML Flow 编写与静态校验
- **使用时机:** 根据用户故事或复现步骤编写健壮、确定性的 Maestro UI flow 时。
- **触发方式 / 命令:**
  ```bash
  # 第 1 步:从 PLAN.md 或 flow-bug.md 中提取验收标准(AC),并编写 Maestro YAML flow
  /test-author plans/APP-8092/flow-bug.md --domain 02-checkout

  # 第 2 步:对编写好的 flow 进行静态校验(无坐标点击、包含断言)
  python3 skills/test-author/scripts/validate-flow.py .maestro/APP-8092/
  ```
- **输入:** 验收标准、Bug 复现步骤,或 `PLAN.md` / `flow-bug.md`。
- **输出:** 经过校验的 Maestro YAML 测试 flow(例如 `.maestro/APP-8092/02-checkout/ac-01-repro.yaml`),使用无障碍 ID/文本选择器。

---

### 5.7. `test-runner` —— 设备测试执行引擎
- **使用时机:** 在模拟器或真机上运行单个测试、复现 flow、Figma 设计检查或完整的回归测试套件时。
- **调用方式 1:在 Agent 聊天窗口中(斜杠命令与自然语言):**
  - **斜杠命令:**
    ```text
    # 在实时输出终端中运行单个垂直切片步骤
    /test-runner .maestro/02-checkout/ -m step

    # Bug 复现运行:只运行复现 flow,遇到第一个失败即停止,实时终端
    /test-runner plans/APP-8092/flow-bug.md -m repro

    # 使用实时 ANSI 监视器运行完整回归套件
    /test-runner plans/APP-8092/flow-bug.md -m regression

    # 以无界面模式运行冒烟测试(不打开外部终端,结果输出在聊天中)
    /test-runner .maestro/ -m smoke --headless
    ```
  - **自然语言提示:**
    - `"run regression"` 或 `"verify on device"` $\to$ 运行 regression 模式
    - `"test APP-8092"` 或 `"verify step-03"` $\to$ 运行 step 模式
    - `"repro bug APP-8092"` $\to$ 运行 repro 模式
    - `"run smoke tests"` $\to$ 运行 smoke 模式
- **调用方式 2:直接通过 CLI 执行(终端 / Shell / CI):**
  ```bash
  # 'repro' 模式:只运行复现 flow,遇到第一个失败即停止
  python3 skills/test-runner/scripts/suite-runner.py plans/APP-8092/flow-bug.md -m repro

  # 'step' 模式:在外部实时输出终端中运行一个垂直切片步骤
  python3 skills/test-runner/scripts/suite-runner.py .maestro/02-checkout/ -m step

  # 'regression' 模式:运行完整测试套件,支持状态重置、ANSI 实时更新和断点续跑
  python3 skills/test-runner/scripts/suite-runner.py plans/APP-8092/flow-bug.md -m regression

  # 'smoke' 模式:针对 Pull Request 的快速冒烟标签检查
  python3 skills/test-runner/scripts/suite-runner.py .maestro/ -m smoke

  # Headless 参数:不打开外部终端(适用于 CI/CD 或后台运行)
  python3 skills/test-runner/scripts/suite-runner.py .maestro/ -m regression --headless

  # 面向并行 Agent 的构建与安装解耦(互斥锁设备隔离)
  # 第 1 步:编译 APK(完全不接触模拟器)。若 .agentic/project.json 中设置了 `tasks.assemble`,则使用它。
  ./gradlew assembleDebug

  # 第 2 步:自动租用一个可用的模拟器,通过 ANDROID_SERIAL 隔离安装 APK,然后运行测试
  python3 skills/test-runner/scripts/suite-runner.py .maestro/02-checkout/ -m step --install
  ```
- **输入:** 测试目录路径、测试 YAML 文件,或包含测试矩阵的 Markdown 状态文件。
- **输出:** ANSI 实时输出终端、`progress.log`、失败截图(`issues/`)以及 Token 用量汇总。

---

### 5.8. `flow-bug` —— 端到端的 Bug 生命周期编排器
- **使用时机:** 用一条命令完整解决一个 Jira Bug(诊断 $\to$ 修复 $\to$ 证明 $\to$ 报告;由你提交)。
- **触发方式 / 命令:**
  ```bash
  # 开始解决 Bug
  /flow-bug APP-8092

  # 恢复被中断的会话
  /flow-bug resume APP-8092
  ```
- **输入:** Jira 工单 ID 或缺陷标题。
- **输出:** 有状态的跟踪文件 `plans/<TICKET>/flow-bug.md`、经过验证的代码修复,以及可直接合并的分支。

---

### 5.9. `flow-task` —— 自主的独立 Sprint 任务编排器
- **使用时机:** 用一条命令解决 Sprint 中途一个独立的功能或增强工单,且无需预先准备 `CONTRACT.md`(理解 $\to$ 构建 $\to$ 证明 $\to$ 报告;由你提交)。
- **触发方式 / 命令:**
  ```bash
  # 开始独立任务
  /flow-task APP-105 "Add voucher selection bottom sheet"

  # 恢复被中断的会话
  /flow-task resume APP-105
  ```
- **输入:** 工单 ID 以及简要描述或附带的规格说明。
- **输出:** 精简的单文件跟踪状态 `plans/<TICKET>/flow-task.md`、经过验证的代码修复/功能,以及可直接合并的分支。

---

### 5.10. `ship-mr` —— Diff 审查与评审描述编写
- **使用时机:** 在实现和验证完成之后,用于审查 git diff 并生成约定式提交信息和 MR 描述。
- **触发方式 / 命令:**
  ```bash
  /ship-mr
  ```
- **输入:** 已暂存的 git diff 以及测试输出日志。
- **输出:** 建议的约定式提交信息(由你执行提交),以及内嵌测试证据、Markdown 格式的 Merge Request 描述。

---

### 5.11. `context-init` —— 指令文件与记忆库
- **使用时机:** 把项目接入本工具集时、指令文件缺失或过时时,或者需要刷新记忆库时。
- **触发方式 / 命令:**
  ```bash
  /context-init            # 首次运行:询问一次,然后写入两者
  /context-init update     # "更新记忆库":对照代码审阅全部六个文件
  python3 skills/context-init/scripts/context.py check [--forbid <word>]
  python3 skills/context-init/scripts/context.py exclude     # 让这些文件只保留在本地(.git/info/exclude)
  ```
- **输入:** 代码库、`.agentic/project.json`,以及用户关于产品目标和现行决策的回答。
- **输出:** `CLAUDE.md`(或 `AGENTS.md` / `GEMINI.md`)、`memory-bank/*.md`(六个文件),以及一份 `PASS` / `FAIL` 检查报告。不会修改任何产品代码。

---

## 6. 并行 Agent 隔离:在 1 台 Mac 上用 2 个模拟器运行 2 个 Agent

当在同一台 Mac 上同时运行 2 个自主 AI Agent 时(例如 Agent A 在 `emulator-5554` 上修复 Bug `PAY-101`,Agent B 在 `emulator-5556` 上交付功能 `PROJ-202`),常规工具会以三种致命方式失败:
1. **APK 交叉部署冲突:** 默认的 `./gradlew installDebug` 会**同时作用于所有正在运行的模拟器**,破坏并行 Agent 各自的测试环境。
2. **Mac 内存耗尽(OOM 卡死):** 如果两个 Agent 都以默认的 worker 数量调用 Gradle(CPU 核心数 $\times 2 = 20+$ 个 worker),macOS 的内存会被迅速耗尽,导致机器卡死。
3. **Worktree 中缺少被 gitignore 的配置:** 标准的 `git worktree add` 只会检出被跟踪的文件,遗漏关键的 Android 文件(`local.properties`、`keystore.properties`、`google-services.json`、`.agents/`、`.claude/`),导致 Gradle 构建失败,Agent 技能也随之丢失。

`agentic-sdlc` 提供了一套完整的**零 Token 隔离三件套**:

### 🛡️ 1. 零 Token 的 Android Worktree 初始化器(`scripts/init-worktree.sh`)
为每个工单生成一个隔离的工作区,不消耗任何 LLM Token:
```bash
./scripts/init-worktree.sh PAY-101
# 或者指定自定义分支:
./scripts/init-worktree.sh PAY-101 -b feature/pay-checkout
```
`init-worktree.sh` 会运行 `init_worktree.py`(Python 3.9+);它还接受 `--from <ref>`(或 `--from-ref`)、`--workers <N>` 和 `--dir <path>`,`-h` 会列出这些选项。
- **自动配置:** 创建 `.worktrees/<TICKET>`,并在 `.worktrees/` 尚未被忽略时将其加入仓库的 `info/exclude`。不会修改任何被跟踪的文件。可在主检出、链接的 worktree、子模块以及使用 `--separate-git-dir` 的仓库中运行。
- **新 worktree 一开始就是干净的:** 它创建的每个链接以及它创建的 `gradle.properties` 都会被加入 `info/exclude`(形如 `/memory-bank`、`/.claude`……)。该文件由所有 worktree 共享,因此主检出中未被跟踪且未被忽略的 `.claude/` 或 `.cursor/` 也会从 `git status` 中消失;要提交这样的文件夹,请使用 `git add -f`。
- **被跟踪的文件保持原样:** git 已经跟踪的文件或文件夹(例如已提交的 `google-services.json`)会被保留,不会被替换为链接。
- **为关键的 Android 与 Agent 文件自动创建符号链接:**
  - `local.properties`(包含必需的 Android SDK 路径 `sdk.dir`)。
  - `keystore.properties`、`secrets.properties`(签名配置)。
  - `google-services.json`(根目录及所有子模块中)。
  - `.agents/`、`.claude/` 和 `.cursor/`(将全部 11 个技能、规则和 Pre-tool 守卫钩子复制到 worktree 中),以及 `.agentic/`,还有仅保存在本地(未被跟踪)的指令文件和 `memory-bank/`。
- **内存保护:** 向 `.worktrees/<TICKET>/gradle.properties` 注入 `org.gradle.workers.max=2`,确保并发运行的 Gradle 守护进程保持轻量,不会耗尽系统内存。如果 `gradle.properties` 被 git 跟踪,则保持不变;此时请改为向 `./gradlew` 传入 `--max-workers=2`。

### 🔒 2. 通过设备互斥锁实现构建与安装解耦(`suite-runner.py --install`)
消除没有指定目标设备的安装命令:
- **构建阶段(不接触设备):** `./gradlew assembleDebug`,或 `.agentic/project.json` 中的 `tasks.assemble`(只生成 APK 产物)。存在多个 flavor 时,请设置 `apk_glob`,让 `--install` 选中预期的变体。
- **隔离安装阶段:** 带上 `--install` 执行 `suite-runner.py`:
  ```bash
  python3 skills/test-runner/scripts/suite-runner.py .maestro/PAY-101/ -m step --install
  ```
  `suite-runner.py` 会自动:
  1. 检查活动的模拟器,并在一个空闲的**模拟器**上**获取互斥锁(`<tmp>/android_device_locks_<uid>/<id>.lock`,按用户区分)**(绝不会自动选择真机——请显式传入 `--device <serial>`)。
  2. 设置 `ANDROID_SERIAL=<locked_device_id>`。
  3. 只将 APK 部署到该设备(`adb -s <locked_device_id> install -r -t [-d on emulators] ...`)。
  4. 在完全隔离的情况下,针对被锁定的模拟器运行 Maestro 测试 flow。

### ⚡ 3. 防止冲突的机械式 Pre-Tool 关卡(`pre-tool-guard.py`)
如果在有 2 个或更多设备处于活动状态时,Agent 试图在未指定 `ANDROID_SERIAL` 的情况下运行 `./gradlew ... install...`:
- 机械守卫 `pre-tool-guard.py` 会拦截并**在命令运行之前拒绝它**。
- 引导 Agent 改用解耦构建(`./gradlew assembleDebug`)和隔离安装(`suite-runner.py --install`)。

---

## 7. 仓库目录结构

```text
agentic-sdlc/
├── OVERVIEW.md                   # 架构案例研究与设计依据(英文)
├── OVERVIEW_VI.md                # 架构案例研究与设计依据(越南语)
├── OVERVIEW_ZH.md / OVERVIEW_JA.md / OVERVIEW_KO.md / OVERVIEW_FR.md / OVERVIEW_DE.md  # 架构案例研究与设计依据(中文、日语、韩语、法语、德语)
├── README.md                     # 使用手册与协同流水线(英文)
├── README_VI.md                  # 使用手册与协同流水线(越南语)
├── README_ZH.md / README_JA.md / README_KO.md / README_FR.md / README_DE.md  # 使用手册(中文、日语、韩语、法语、德语)
├── install.sh                    # 面向 Antigravity、Claude Code、Cursor 和 Codex 的一键安装脚本
├── scripts/
│   ├── init-worktree.sh          # 运行 init_worktree.py(为兼容旧命令而保留)
│   ├── init_worktree.py          # 跨平台的 Python worktree 初始化器
│   └── register-claude-hooks.py  # 将守卫钩子 + 机密文件拒绝列表合并到 Claude Code 的 settings.json(幂等,会先备份)
├── tests/
│   ├── test_pre_tool_guard.py    # 守卫钩子和设置合并器的单元测试(python3 -m unittest discover tests)
│   ├── test_codegraph.py         # CodeGraph 包装脚本及其守卫规则的单元测试
│   ├── test_commit_policy.py     # 禁止提交 / 禁止署名策略的单元测试
│   ├── test_project_config.py    # .agentic/project.json、安装路径和 worktree 初始化器的单元测试
│   ├── test_context.py           # 上下文检查器以及 agent-config / global-change 守卫的单元测试
│   ├── test_stacks.py            # 非 Android 技术栈的单元测试:机密文件、domain_rules、run-task.py
│   ├── test_no_agent.py          # pre-tool-guard.py --check、pre-commit 钩子以及 Cursor / Codex target 的单元测试
│   ├── test_guard_fixes.py       # 守卫的误报与漏洞、异常的 payload、设置合并器
│   ├── test_install_fixes.py     # 安装脚本的 --git-hook 限制、全局路径、worktree 初始化器
│   └── test_script_fixes.py      # 设备锁、中断、续跑、脱敏(suite-runner)、run-task、context、validate-flow
├── hooks/
│   ├── hooks.json                # 面向 Antigravity 的 PreToolUse 钩子配置
│   ├── claude-settings.snippet.json  # 采用 Claude Code settings.json 格式的同一钩子 + 拒绝列表
│   └── scripts/
│       └── pre-tool-guard.py     # 机械守卫,耗时不到 0.1 s(领域纯净性、Maestro YAML、CLI 与多设备安全);--check 无需 Agent 即可运行文件规则
├── templates/
│   └── project.example.json      # .agentic/project.json 的初始模板
├── rules/
│   └── code-hygiene.md           # 始终生效的规则:先思考 + 精简 SOLID + 只写 Why 的文档 + YAGNI + 机密、git 归属、项目记忆
└── skills/
    ├── plan-feature/             # 精简的单文件 PRD 与需求规范化工具
    ├── plan-slicing/             # 垂直切片与技术契约规划工具
    ├── code-domain/              # Clean Architecture 领域逻辑抽取工具
    ├── test-hunter/              # 只读的根因调查者
    ├── guard-blast/              # 影响范围与回归守卫
    │   └── scripts/cg.py         # CodeGraph 包装脚本(只输出名称和行号)
    ├── test-author/              # Maestro YAML 测试 flow 生成器与校验器
    ├── test-runner/              # 大规模设备测试运行器与监视器
    │   └── scripts/run-task.py   # 为任意技术栈运行 tasks.build / unit_test / lint / e2e,输出保存在日志中
    ├── flow-bug/                 # 端到端的 Bug 生命周期编排器
    ├── flow-task/                # 独立的 Sprint 任务编排器(无需 CONTRACT.md)
    ├── ship-mr/                  # Diff 审查与 Merge Request 描述编写工具
    └── context-init/             # 指令文件与记忆库编写工具
        └── scripts/context.py    # check / exclude / backup(仅限项目文件)
```
