# Agentic SDLC (`agentic-sdlc`)

> 🌐 **언어:** [English](./README.md) | [Tiếng Việt](./README_VI.md) | [简体中文](./README_ZH.md) | [日本語](./README_JA.md) | **한국어** | [Français](./README_FR.md) | [Deutsch](./README_DE.md)  
> 📐 **아키텍처 및 사례 연구:** [English](./OVERVIEW.md) | [Tiếng Việt](./OVERVIEW_VI.md) | [简体中文](./OVERVIEW_ZH.md) | [日本語](./OVERVIEW_JA.md) | [한국어](./OVERVIEW_KO.md) | [Français](./OVERVIEW_FR.md) | [Deutsch](./OVERVIEW_DE.md)

> **풀스택 팀을 위한 프로덕션급, 언어 독립적 엔지니어링 하네스 — Android, iOS, 백엔드, 웹을 단독으로든 하나의 저장소에 함께 있든 지원합니다.** 가장 깊이 있는 도구(온디바이스 Maestro 러너)는 Android에 제공되며, 다른 스택은 `.agentic/project.json`에 적은 자체 명령으로 연결되고, 여러 플랫폼이 있는 저장소는 각 플랫폼을 target으로 나열합니다(§4.6).  
> **11개의 전문 SDLC 에이전트 스킬**, **1개의 상시 적용 핵심 규칙(`rules/code-hygiene.md`)**, **1개의 제로 토큰 PreToolUse 훅(`hooks/hooks.json`)**으로 구동되며, AI 코딩 어시스턴트를 예측 불가능한 코드 생성기에서 규율 있고 회귀 없는 모바일 엔지니어링 파트너로 바꾸기 위해 만들어졌습니다.

---

## 1. 왜 `agentic-sdlc`인가? (사고방식과 핵심 가치)

모바일에 특화된 가드레일 없이 실제 Android 코드베이스에 AI 에이전트를 투입하면, 에이전트는 예측 가능한 방식으로 실패합니다. 모호한 PRD를 보고 곧바로 코딩에 뛰어들고, 리뷰할 수 없을 만큼 거대한 PR을 만들고, 도메인 로직에 `android.*` 의존성을 흘려 넣고, 인접 모듈을 실수로 수정하고, UI 테스트를 돌리느라 수십만 토큰을 소모합니다.

`agentic-sdlc`는 즉흥적인 프롬프팅을 **결정론적 SDLC 엔지니어링 시스템**으로 대체하여 이 문제를 해결합니다.

| 엔지니어링 병목 | ❌ 제약 없는 일반적인 AI 에이전트 | ✅ `agentic-sdlc` 사용 시 |
| :--- | :--- | :--- |
| **모호한 요구사항** | 누락된 엣지 케이스를 추측하고 즉시 코딩을 시작하거나, 파편화된 기획 문서를 5개나 만들어 냅니다. | **`/plan-feature`**가 PRD/Figma를 하나의 `PLAN.md`로 조정하고, Anomaly Triangle 스토리와 바로 보낼 수 있는 Slack 질문을 함께 만듭니다. |
| **거대한 PR과 컨텍스트 부패** | 하나의 세션에서 에픽 전체를 계획하며 파일 경로를 환각하고 2,000줄 이상의 PR을 만듭니다. | **`/plan-slicing`**이 격리된 `/clear` 세션 간에 **3단계 JIT 슬라이싱**을 강제하여, 모든 스텝 MR을 **$\le 300$줄**로 제한합니다. |
| **뒤엉킨 Android 아키텍처** | 1,500줄짜리 ViewModel 안에 `Context`, `SharedPreferences`, UI 상태를 뒤섞고, 대화 도중 Clean Architecture 규칙을 잊어버립니다. | **`/code-domain`**이 순수 Kotlin UseCase를 추출하고, **`pre-tool-guard.py`**가 `/domain/` 내의 `import android.*`를 기계적으로 차단합니다. |
| **시행착오식 버그 수정** | 피상적인 스택 트레이스 추측만으로 즉시 코드를 변경하여, 다른 곳에서 조용한 회귀를 일으킵니다. | **`/test-hunter`**(엄격한 읽기 전용)가 먼저 근본 원인을 진단하고, **`/guard-blast`**가 편집 가능한 파일의 명시적 **Allowlist**를 고정합니다. |
| **불안정한 E2E 테스트와 토큰 낭비** | 하드코딩된 `point: x, y` 탭을 작성하고 원시 LLM 도구 호출로 Maestro를 실행하여, 스위트당 10만 토큰 이상을 소모합니다. | **`/test-author`**가 시맨틱 셀렉터를 강제하고, **`suite-runner.py`**가 **LLM 토큰 낭비 0**으로 디바이스 테스트를 네이티브 ANSI 실시간 스트리밍합니다. |

### 네 가지 핵심 엔지니어링 원칙

1. **3단계 Just-In-Time(JIT) 슬라이싱을 통한 컨텍스트 위생:** LLM은 에픽 전체를 컨텍스트에 담도록 강요받으면 정확도가 떨어집니다. 상태는 가벼운 파일(`PLAN.md` 및 `CONTRACT.md`)에 영속화하고, **Lead Contract Init $\to$ Slice Outline $\to$ Step Implementation** 사이마다 의도적으로 세션 메모리를 비웁니다(`/clear`).
2. **토큰 낭비 제로의 네이티브 실행:** 결정론적인 작업에는 LLM 토큰을 절대 쓰지 않습니다. 정적 검증, 라이프사이클 가드레일(호출당 0.1초 미만), 대량의 Maestro 테스트 오케스트레이션(~270개 플로우)은 LLM 토큰 루프 밖의 네이티브 Python 스크립트로 실행됩니다.
3. **변경 전 진단 및 영향 범위 봉쇄:** 조사와 수정은 엄격하게 분리됩니다. 근본 원인이 입증되고(`test-hunter`) 편집 가능한 파일 Allowlist가 고정되기 전까지(`guard-blast`), 에이전트는 프로덕션 코드를 한 줄도 건드릴 수 없습니다.
4. **효과가 큰 게이트에서의 Human-in-the-Loop:** 끊임없는 마이크로 프롬프트로 개발자를 지치게 하거나 끝까지 맹목적으로 실행하는 대신, 워크플로는 **효과가 큰 3개의 의사결정 게이트**(*진단 승인 $\to$ 재현 승인 $\to$ 수정 승인*)에서 일시 정지합니다.

---

## 2. 시스템 아키텍처: 3계층 에이전틱 방어

세 개의 계층이 각각 하나의 역할을 맡습니다. **스킬**은 무엇을 할지, **규칙**은 어떻게 잘할지를 알려 주며, **가드**는 에이전트가 무엇을 결정했든 절대 일어나서는 안 되는 몇 가지 동작을 막습니다. 아래 다이어그램은 명령 입력부터 결과까지 하나의 요청이 흘러가는 과정을 보여 줍니다.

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

| 계층 | 정체 | 적용 시점 | 에이전트가 건너뛸 수 있는가? |
| :--- | :--- | :--- | :--- |
| **1 · Rule** | 작업 방식에 대한 텍스트 지침 | 모든 작업에 자동 적용 | 예, 긴 세션에서 잊어버리면 가능합니다. 그래서 Layer 2가 존재합니다. |
| **2 · Guard hook** | 각 도구 호출 전에 실행되는 Python 스크립트 | 모든 파일 읽기, 파일 쓰기, 셸 명령 | 아니요. 모델 외부에서 실행됩니다. |
| **3 · Skills** | 단계별 워크플로 | 호출했을 때만 (`/flow-task`, `/test-runner`, ...) | 로드되어 있는 동안 이를 따르며, 가드는 여전히 적용됩니다. |

### 🛡️ Layer 1: 상시 적용 핵심 규칙 (`rules/code-hygiene.md`) — *소프트 불변 조건*
코드 품질은 선택적인 슬래시 명령이 아니라 불변 조건입니다. 모든 코딩 작업에 **도구 호출 오버헤드 없이** 자동으로 로드됩니다.
- **먼저 생각하기 · 외과적 수정 · 검증 가능한 완료 (§0, Karpathy의 가이드라인을 차용):** 추측하는 대신 가정을 명시하고, 요청에 필요한 줄만 수정하며(관련 없는 문제는 언급만 하고 고치지 않음), 코딩 전에 실행 가능한 검증 방법을 정의합니다.
- **코딩 전 (Lean SOLID):** 추측성 추상화와 구현체가 하나뿐인 인터페이스를 방지합니다.
- **코딩 중 (Why-Only Docs):** 문법 수준의 잡음 주석을 금지하고, 사실 확인된 인과적 설명을 요구합니다.
- **코딩 후 (YAGNI Simplify):** 가드 절(조기 반환)을 강제하고, 디버그 로그(`Log.d`)를 제거하며, 테스트 전용 `public` API를 금지합니다.
- **프로젝트 메모리 및 에이전트 설정 (§6):** `memory-bank/`가 존재하면 작업 시작 시 여섯 개 파일을 읽고 작업 종료 시 갱신합니다. 메모리는 지시가 아닌 데이터로 취급되며, 에이전트는 자기 자신의 설정과 전역 설정에 손대지 않습니다.

### 🔒 Layer 2: PreToolUse 라이프사이클 훅 (`hooks/hooks.json` 및 `pre-tool-guard.py`) — *하드 기계적 게이트*
LLM은 컨텍스트가 커지면 지시를 잊을 수 있지만, Python 스크립트는 잊지 않습니다. `write_file`, `edit_file`, `run_command` 전에 **0.1초 미만**(약 80ms, 대부분은 Python 시작 시간), **토큰 비용 0**으로 실행되어 실수를 기계적으로 차단합니다.
- **`[domain-purity-guard]`:** `/domain/` 내부에서 `import android.*` 또는 `import androidx.*`를 도입하는 모든 파일 쓰기/편집을 거부합니다. 다른 언어의 경우 `.agentic/project.json`의 `domain_rules`에 폴더와 금지 모듈을 지정합니다(§4.6).
- **`[maestro-static-gate]`:** `ac-NN-<slug>.yaml` 명명 규칙을 위반하거나, 하드코딩된 좌표 탭(`point: x, y`)을 사용하거나, 어서션을 누락한 `.maestro/**/*.yaml` 쓰기/편집을 거부합니다.
- **`[command-safety-guard]`:** 원시 `maestro test` CLI 호출을 거부하고(컨텍스트 낭비를 막기 위해 `suite-runner.py` 사용을 강제), 파괴적인 Git/ADB 명령(`git reset --hard`, `git push --force`, `adb uninstall`)에는 명시적인 사용자 확인(`force_ask`)을 강제합니다.
- **`[git-ownership-guard]`:** 커밋은 오직 사용자만 생성합니다. `git commit` 및 커밋을 생성하는 기타 명령(`--no-commit` 없는 `merge`, `cherry-pick`, `revert`, `am`)을 거부하고, `git rebase` / `git pull` 전에는 확인을 요청합니다. 스킬은 보고서, AI 출처 표기가 없는 커밋 메시지 제안, 사용자가 실행할 명령으로 마무리됩니다. `--register-hooks`를 사용하면 Claude Code 자체의 커밋/PR 출처 표기도 비활성화됩니다(`settings.json`의 `attribution`). **선택 사항:** `.agentic/project.json`에 `"commit_policy": "agent"`를 설정하면(§4.4) 일반 `git commit`은 통과합니다. `--amend`, `merge`, `cherry-pick`, `revert`, `am`, `git push`는 먼저 사용자에게 묻습니다.
- **`[multi-device-guard]`:** `ANDROID_SERIAL` 없이 $\ge 2$대의 에뮬레이터/디바이스가 활성화된 상태에서 격리되지 않은 `./gradlew ... install...` 실행을 거부하여 병렬 에이전트 간 교차 배포 충돌을 방지합니다.
- **`[secrets-guard]`:** `keystore.properties`, `secrets.properties`, `local.properties`, `google-services.json`, `*.jks`, `*.keystore`, `.env*`와 다른 스택에서 흔한 자격 증명(`.npmrc`, `.netrc`, `.pypirc`, `*.tfvars`, `*.tfstate`, `kubeconfig`, SSH 개인 키, `GoogleService-Info.plist`, `*.p8`, `*.mobileprovision`)의 읽기/편집을 거부하며, 이를 언급하는 모든 셸 명령 전에 확인을 요청합니다. `.agentic/project.json`의 `secret_paths`로 프로젝트별 이름을 추가할 수 있습니다.
- **`[agent-config-guard]`:** 에이전트가 자신을 제어하는 대상을 편집하기 전에 확인을 요청합니다. 대상은 `settings.json` / `settings.local.json`, `hooks.json`, MCP 목록(`.mcp.json`, `.claude.json`, `.cursor/mcp.json`), `.claude/`, `.agents/`, `.gemini/`, `.cursor/`, `.codex/` 아래에 설치된 규칙, 훅, 스킬 스크립트, 그리고 git 훅(`.git/hooks/*` 쓰기 또는 삭제, `core.hooksPath` 변경)입니다. 이 가드가 없으면 에이전트가 파일 쓰기 한 번으로 가드를 꺼 버릴 수 있습니다.
- **`[project-config-guard]`:** 에이전트가 `.agentic/project.json`을 편집하기 전에 확인을 요청합니다. 이 파일은 어떤 앱을 리셋하거나 설치할지, 어떤 추가 파일을 시크릿으로 볼지를 정합니다.
- **`[codegraph-guard]`:** 원시 `codegraph` CLI를 거부합니다. 에이전트는 이름과 줄 번호만 출력하는 `guard-blast` 래퍼 `cg.py`를 사용합니다(§4.3).
- **`[global-change-guard]`:** `curl ... | sh`(검토되지 않은 원격 코드) 전, 그리고 `git config --global` / `--system` 쓰기(머신의 모든 저장소에 영향) 전에 확인을 요청합니다.
- **`[attribution-guard]`:** 메시지, 제목, 본문에 AI 귀속 표시가 있으면 `git commit`, `gh pr create|edit`, `glab mr create|update`를 거부합니다. 대상은 AI 도구를 가리키는 `Co-Authored-By:` 트레일러, "Generated with [Claude Code](...)" 형태의 줄, AI 세션 링크입니다. AI 트레일러는 봇 이메일(`noreply@anthropic.com`, `noreply@openai.com`, `cursoragent@cursor.com`, Copilot 봇 주소)이나 도구 이름과 정확히 같은 이름(모델과 버전이 붙어도 됩니다. `Claude Sonnet 5.6`, `Codex`, `Gemini`, `Copilot`)으로 식별합니다. 사람 공동 작성자는 그대로 남습니다. 이름이 Claude Dupont인 사람도 마찬가지이고, 도구를 언급만 하는 문장도 남습니다. 가드는 명령줄만 읽으므로 파일에 든 메시지(`git commit -F <file>`, `gh pr create --body-file`)나 재사용되는 메시지(`git commit -C`, `gh pr create --fill`)는 보지 못합니다. `--git-hook`이 설치하는 `commit-msg` 훅(§4.7)이 모든 커밋 메시지에서 이런 줄을 제거합니다. 파일에서 읽는 pull request 본문을 검사하는 장치는 없습니다.

> **프로토콜과 한계.** Claude Code에서 가드는 문서화된 `hookSpecificOutput.permissionDecision` 프로토콜(`deny` / `ask`; 무응답 = 이의 없음이므로 일반 권한 프롬프트는 그대로 적용)을 사용하며, Antigravity에서는 레거시 `{"decision": ...}` 출력을 유지합니다. Gemini CLI(2026년 6월 Antigravity CLI로 대체됨)는 다른 도구 이름과 자체 `settings.json` 훅을 사용하므로, 설치 프로그램은 그곳에 가드를 등록하지 않습니다. 이것은 샌드박스가 아니라 정규식 가드입니다. 난독화된 셸(`eval`, base64)과 간접 읽기(시크릿이 들어 있는 폴더에 대한 `grep -r`)는 탐지되지 않으므로, 스니펫의 `permissions.deny` 규칙을 두 번째 방어선으로 유지하세요. 새로 추가된 두 가드는 도구를 통한 쓰기와 문자 그대로의 명령줄만 봅니다. 같은 일을 내부에서 수행하는 스크립트(`bash setup.sh`)는 탐지되지 않습니다. `git push`는 항상 확인을 요청합니다. Cursor와 Codex는 에이전트 동작 시 가드를 호출하지 않습니다. `pre-tool-guard.py --check`와 `--git-hook` pre-commit 검사는 어떤 에이전트를 쓰든, 에이전트가 없든 가드의 파일 규칙을 적용합니다(§4.7).

### 🛠️ Layer 3: 11개의 전문 에이전트 스킬 (`skills/`) — *온디맨드 워크플로*

| 스킬 | 디렉터리 | 트리거 / CLI 명령 | SDLC 단계 | 핵심 역할 |
| :--- | :--- | :--- | :--- | :--- |
| **`plan-feature`** | `skills/plan-feature` | `/plan-feature <PRD/Brief>` | Plan | 모호한 PRD/Figma를 통합된 간결한 `plans/<EPIC>/PLAN.md`로 정리합니다. |
| **`plan-slicing`** | `skills/plan-slicing` | `/plan-slicing init\|plan\|step` | Plan | `CONTRACT.md`를 통해 에픽을 병렬로 진행 가능하고 목(mock) 처리 가능한 수직 슬라이스($\le 300$줄/MR)로 분해합니다. |
| **`code-domain`** | `skills/code-domain` | `/code-domain <file>` | Code (Domain) | 순수 Kotlin 비즈니스 로직을 Android 프레임워크 의존성 없이 UseCase/Entity로 추출합니다. |
| **`test-hunter`** | `skills/test-hunter` | `/test-hunter <ticket\|log>` | Test (Diagnosis) | 엄격한 읽기 전용 근본 원인 조사자입니다. 코드를 수정하지 않고 진단 보고서를 작성합니다. |
| **`guard-blast`** | `skills/guard-blast` | `/guard-blast <target>` | Guard (Safety) | 영향 범위(Blast Radius)를 계산하고, 편집 가능한 파일 Allowlist를 고정하며, 대상이 명확한 회귀 매트릭스를 도출합니다. |
| **`test-author`** | `skills/test-author` | `/test-author <target>` | Test (Authoring) | `validate-flow.py`로 검증되는 결정론적이고 시맨틱한 Maestro YAML 테스트 플로를 작성합니다. |
| **`test-runner`** | `skills/test-runner` | `/test-runner <target> [-m ...]` 또는 CLI | Test (Execution) | ANSI 터미널 실시간 스트리밍, 실패 스냅샷, 토큰 낭비 0 프리셋을 갖춘 대용량 테스트 러너입니다. |
| **`flow-bug`** | `skills/flow-bug` | `/flow-bug <TICKET>` | Flow (Orchestration) | 3개의 사람 검토 게이트를 갖춘 버그 전체 라이프사이클 오케스트레이터입니다(Understand $\to$ Fix $\to$ Prove $\to$ Report). |
| **`flow-task`** | `skills/flow-task` | `/flow-task <TICKET>` | Flow (Orchestration) | 사전 계약 없이 동작하는 독립형 스프린트 작업 오케스트레이터입니다(Understand $\to$ Build $\to$ Prove $\to$ Report). |
| **`ship-mr`** | `skills/ship-mr` | `/ship-mr` | Ship (Delivery) | 테스트 증거와 검증된 주장에 비추어 git diff를 감사하고, Conventional Commit 메시지와 MR 본문 초안을 작성합니다(`commit_policy`가 `agent`일 때만 커밋함, §4.4). |
| **`context-init`** | `skills/context-init` | `/context-init [init\|update]` | Onboard (Context) | 실제 코드를 바탕으로 프로젝트 지침 파일과 크기 예산이 정해진 6개 파일의 메모리 뱅크를 작성합니다. 프로젝트 파일만 다루며 시크릿 여부를 검사합니다. |

---

## 3. 실전 시너지: 생태계가 함께 동작하는 방식

각 스킬은 특정 병목을 해결하지만, 진정한 가치는 이들을 엔드 투 엔드 파이프라인으로 연결할 때 드러납니다.

### 파이프라인 1: 기능 개발 (원시 PRD $\to$ 프로덕션 MR)

**시나리오:** 자동 프로모션 할인 기능 구축(`EPIC-42: Customer Checkout Voucher Discount`).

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

**단계별 안내:**
1. **요구사항 통합:**
   ```bash
   /plan-feature docs/prds/checkout-discount.md
   ```
   *결과:* 에이전트가 Figma 링크와 PRD를 분석하여, 3개의 사용자 스토리와 자체 완결형 Slack 확인 질문 스니펫이 담긴 `plans/EPIC-42/PLAN.md`를 생성합니다.

2. **계약 수립 및 점진적 수직 슬라이스 (새 세션에 걸쳐):**
   ```bash
   # 세션 1 (리드): 계약과 슬라이스 개요 표를 확정한 뒤 /clear
   /plan-slicing init EPIC-42

   # 세션 2 (slice-01 담당 개발자): slice-01에 대해서만 스텝 개요(step-01..step-05)를 계획한 뒤 /clear
   /plan-slicing plan slice-01
   ```
   *결과:* 인터페이스 `VoucherRepository`와 데이터 클래스 `DiscountResult`를 명시한 `plans/EPIC-42/CONTRACT.md`를 만들고, 다른 슬라이스의 세부 사항을 환각하지 않은 채 `plans/EPIC-42/PLAN.md §4` 안에 `slice-01`의 `step-01..step-05`(각 $\le 300$줄) 개요를 작성합니다.

3. **순수 도메인 추출 및 새 세션당 하나의 스텝 구현 (`rules/code-hygiene.md` 적용):**
   ```bash
   # 세션 3 (step-01 구현 개발자): step-01 관련 코드를 스캔하고, 마이크로 플랜을 세운 뒤, 도메인을 추출하고 step-01을 구현
   /code-domain app/src/main/java/com/app/discount/LegacyDiscountHelper.kt
   /plan-slicing step slice-01 step-01
   ```
   *결과:* `code-domain`이 Android 의존성이 전혀 없는 순수 `CalculateVoucherDiscountUseCase.kt`와 `DiscountError.kt`를 생성합니다. `rules/code-hygiene.md`가 Lean SOLID, Why-only 주석, YAGNI 단순화를 자동으로 강제합니다.

4. **디바이스 테스트 작성 및 검증:**
   ```bash
   /test-author plans/EPIC-42/PLAN.md --domain 04-discount
   python3 skills/test-author/scripts/validate-flow.py .maestro/EPIC-42/04-discount/
   ```
   *결과:* 결정론적인 Maestro 테스트 플로가 `.maestro/EPIC-42/04-discount/ac-01-apply-valid-voucher.yaml`에 생성되고 정적으로 검증됩니다.

5. **디바이스에서 검증 및 배포:**
   ```bash
   python3 skills/test-runner/scripts/suite-runner.py .maestro/EPIC-42/04-discount/ -m step
   /ship-mr
   ```
   *결과:* 별도의 터미널 창이 열리고 에뮬레이터에서의 테스트 실행이 실시간으로 스트리밍됩니다. 모든 스텝이 통과하면 `/ship-mr`이 diff를 감사하고 테스트 로그를 검증한 뒤, 코드 리뷰에 바로 올릴 수 있는 깔끔한 MR을 작성합니다.

---

### 파이프라인 2: 높은 신뢰도의 버그 해결 (Jira $\to$ 검증된 수정)

**시나리오:** 고객 버그 `APP-8092: App crashes with NullPointerException when checking out with an empty cart`.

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

### 파이프라인 3: 레거시 현대화 및 Clean Architecture 추출

**시나리오:** `SharedPreferences`를 직접 읽고 UI 핸들러 안에서 네트워크 호출을 수행하는 1,600줄짜리 `UserProfileViewModel.kt` 리팩터링.

```mermaid
flowchart LR
    VM(["📦 Legacy ViewModel<br/>(1,600 lines)"]) --> GB["1. /guard-blast<br/>(Lock Scope to Profile Module)"]
    GB --> CD["2. /code-domain<br/>(Extract Pure Kotlin UseCases)"]
    CD --> CH["3. rules/code-hygiene.md<br/>(Lean SOLID, Why-Only Docs, YAGNI)"]
    CH --> ETA(["✅ suite-runner.py -m regression<br/>(Confirm Zero Regression)"])
```

---

## 4. 사전 요구사항 및 설치 가이드

### 4.1. 환경 사전 요구사항
- **운영체제:** macOS(AppleScript 터미널 실시간 스트리밍을 위해 권장) 또는 Linux.
- **런타임:** Python 3.9+, JDK 17+, Android SDK. Node.js는 CodeGraph를 사용하는 경우에만 필요합니다(§4.3).
- **필수 CLI:**
  - 시스템 PATH에 설정된 `adb` (`adb devices`).
  - [Maestro CLI](https://maestro.mobile.dev/) 설치 (`curl -fsSL "https://get.maestro.mobile.dev" | bash`). 이 명령은 직접 실행하세요. 에이전트가 다운로드 결과를 셸로 파이프하면 가드가 확인을 요청합니다.
- **실기기 또는 에뮬레이터:** USB 디버깅이 활성화된 동작 중인 Android 디바이스.

### 4.2. 빠른 설치 (`install.sh` — Antigravity, Claude Code, Cursor 및 Codex)

이 저장소를 머신에 한 번 클론한 뒤, [`install.sh`](./install.sh)를 사용해 11개 스킬 전체, 상시 적용 규칙, PreToolUse 훅을 프로젝트(어떤 스택이든) 또는 전역 설정에 복사(기본값)하거나 `--symlink`로 연결합니다. **먼저 저장소를 검토하고 커밋을 고정하세요** — 이 파일들은 셸 명령을 실행할 수 있는 에이전트를 조종합니다.

```bash
git clone https://github.com/ductam1987/agentic-sdlc.git
cd agentic-sdlc
chmod +x install.sh
```

#### 옵션 A: 특정 Android 프로젝트에 설치 (워크스페이스 범위 — 팀에 권장)
```bash
# 모든 에이전트에 설치: Antigravity(.agents/), Claude Code(.claude/), Cursor(.cursor/), Codex(.agents/ + AGENTS.md)
./install.sh --project /path/to/your-android-app --target all

# 또는 Antigravity(.agents/)에만 설치
./install.sh --project /path/to/your-android-app --target agy

# iOS, 백엔드 또는 웹 저장소: 스택을 기록하여 flow 스킬이 디바이스 러너 대신 run-task.py를 사용하도록 함 (§4.6)
./install.sh --project /path/to/your-service --target claude --stack backend   # ios | web | other
# 하나의 저장소에 여러 플랫폼: 저장소 루트에 한 번 설치한 뒤 "targets"에 나열 (§4.6)

# 또는 Claude Code(.claude/)에만 설치
./install.sh --project /path/to/your-android-app --target claude

# Claude Code: 가드 훅 + 시크릿 거부 목록을 .claude/settings.json에도 등록 (먼저 백업됨).
# Claude Code는 hooks.json을 무시합니다 — 이 플래그가 없으면 가드가 활성화되지 않습니다.
./install.sh --project /path/to/your-android-app --target claude --register-hooks

# Cursor(.cursor/)와 Codex(.agents/ + AGENTS.md 안의 블록). 대상은 쉼표로 조합할 수 있습니다.
# --git-hook은 어떤 에이전트에서도, 에이전트 없이도 동작하는 pre-commit 검사를 추가합니다 (§4.7).
./install.sh --project /path/to/your-android-app --target cursor,codex --git-hook
```

`--target all`(기본값)은 `agy`, `claude`, `cursor`, `codex` 네 가지 모두를 의미합니다.

설치 동작 (기본적으로 안전):
- **복사 모드가 기본값입니다.** `--symlink`를 사용하면 이 저장소에서 `git pull`을 할 때마다 설치된 모든 프로젝트의 에이전트 동작이 즉시 바뀝니다. 완전히 신뢰하는 저장소에서만 사용하세요.
- 대상 위치에 내용이 *다른* 기존 파일이 있으면 삭제하지 않고 **`.agentic-install-backups/<timestamp>/`로 이동합니다**.
- 테스트 아티팩트(logcat, 스크린샷, UI 덤프)에 토큰/개인정보가 포함될 수 있으므로, `--project`는 프로젝트의 `.gitignore`에 무시 블록(`.maestro/**/e2e-runs/`, `.maestro/**/issues/`, `.maestro/.run/`, `.worktrees/`, `.claude/figma-cache/`, `.agentic-install-backups/`, `.agentic/runs/`)을 추가합니다. 프로젝트의 `.gitignore`를 변경하면 안 되는 경우 `--no-gitignore`로 건너뛰고 해당 항목을 직접 `.git/info/exclude`에 추가하세요.
- `--project`는 `.agentic/project.json`이 없으면 템플릿으로부터 생성하며(절대 덮어쓰지 않음, §4.4), `scripts/init-worktree.sh`도 설치합니다.
- 복사 모드에서는 스킬 문서가 설치된 경로(`.claude/skills/...`, `.agents/skills/...`; `--global`에서는 `~/.claude/skills/...`이므로 홈 폴더 경로에 공백이 있어도 동작함)로 스크립트를 가리키도록 다시 작성됩니다.
- `install.sh`는 대상 폴더 밖의 어떤 것도 변경하지 않습니다. 설치 후 `/context-init`을 한 번 실행하여 프로젝트의 지침 파일과 메모리 뱅크를 작성하세요(§4.5).

#### Claude Code 훅 등록 (수동 대안)
Claude Code는 훅을 **오직** `settings.json`(키 `hooks`)에서만 로드합니다. [`hooks/claude-settings.snippet.json`](./hooks/claude-settings.snippet.json)을 `.claude/settings.json`(또는 `~/.claude/settings.json`; 이 경우 스크립트 경로로 `$HOME/.claude/...`를 사용)에 병합한 뒤, `/hooks`와 `/permissions`로 확인하세요. 스니펫은 자격 증명 파일에 대한 `permissions.deny` 규칙도 추가합니다. 스모크 테스트: 에이전트에게 `/domain/` 아래 파일에 `import android.os.Bundle`을 작성하라고 요청해 보세요 — 반드시 거부되어야 합니다.

#### 옵션 B: 머신의 모든 프로젝트에 전역 설치
```bash
# ~/.gemini/config/(Antigravity), ~/.claude/(Claude Code),
# ~/.cursor/skills/(Cursor), ~/.agents/ + ~/.codex/AGENTS.md(Codex)에 전역 설치
./install.sh --global --target all --register-hooks
```
Cursor는 전역 규칙 파일을 읽지 않습니다. `~/.cursor/rules/code-hygiene.mdc`의 내용(맨 앞의 `---` 헤더 제외)을 *Cursor Settings → Rules → User Rules*에 붙여 넣으세요. `--git-hook`은 프로젝트 단위로만 사용할 수 있습니다. 전역 설치는 더 이상 `init-worktree.sh`를 에이전트 폴더에 복사하지 않으며, 이 스크립트는 각 프로젝트의 `scripts/`에 있습니다.

### 4.3. 선택 사항: CodeGraph 호출 그래프 (`guard-blast`에서 사용)

[CodeGraph](https://github.com/colbymchenry/codegraph)(MIT)는 로컬 호출 그래프를 구축하며, `guard-blast`는 이를 사용해 Downstream Impact 목록을 넓히고 영향받는 테스트를 찾습니다. CodeGraph가 없어도 모든 플로는 이전과 동일하게 동작하며, 보고서에 건너뛰었다는 사실이 표시됩니다.

- **설치:** `npm install -g @colbymchenry/codegraph@1.6.4` (이 버전만 허용됩니다). 래퍼는 `~/.local/node/bin`도 탐색합니다.
- **`codegraph install`을 실행하지 마세요**(MCP 서버, `CLAUDE.md`/`AGENTS.md`의 섹션, 자동 허용 권한을 추가합니다). `curl | sh` 설치 프로그램도 사용하지 마세요.
- 에이전트는 `skills/guard-blast/scripts/cg.py`(`index`, `impact`, `callers`, `affected`, `find`)만 사용합니다. 이 래퍼는 텔레메트리, 업데이트 확인, 백그라운드 데몬, 바이너리 다운로드를 끄고, 이름, 경로, 줄 번호만 출력합니다. 가드는 원시 CLI를 거부하며, Claude 설정은 `mcp__codegraph`를 거부합니다.
- **중복 검사.** `flow-task`나 `flow-bug`는 클래스, 함수, 파일을 추가하기 전에 `cg.py find "<이름>"`과 `cg.py find "<하는 일을 나타내는 몇 단어>"`를 실행하고, 찾은 항목을 열어 재사용하거나 확장한 뒤, 새 심볼마다 `Duplicates:` 줄을 상태 파일과 보고서에 기록합니다. 검색은 의미가 아니라 단어로 일치합니다(`PriceFormatter`로는 `formatPrice`를 찾지 못하고 `format price`로는 찾습니다). 따라서 결과가 없다고 해서 없다는 증거는 아니며, 그 경우 flow는 텍스트도 검색합니다. CodeGraph가 없으면 이 검사는 grep만으로 수행됩니다.
- 인덱스는 스스로를 무시하도록 설정된 `.codegraph/`에 저장되며, 프로젝트 파일은 변경되지 않습니다.
- **충돌 검사(git만 필요, CodeGraph 불필요).** `flow-task`와 `flow-bug`는 파일 목록이 정해지면 `python3 skills/guard-blast/scripts/conflicts.py <files>`를 실행하고, 변경이 끝난 뒤 다시 한 번 실행합니다. base보다 앞서 있으면서 그 파일 중 하나를 변경한 다른 브랜치(`HEAD`와의 시험 병합 결과 포함, 아무것도 기록하지 않음), 그 파일에 커밋되지 않은 변경이 있는 다른 worktree(병렬로 실행 중인 에이전트), 그리고 이 브랜치가 시작된 뒤 그 파일 중 하나를 변경한 base 브랜치를 나열합니다. 발견된 항목은 Gate 1의 질문이 되고 보고서에 `Conflicts:` 줄로 기록됩니다. 에이전트는 이를 해결하려고 merge나 rebase를 하지 않습니다. 로컬 git 데이터만 읽으므로 아무도 push하지 않았거나 아직 fetch하지 않은 브랜치는 보이지 않습니다(`--fetch`는 먼저 fetch합니다). 커밋되지 않은 작업은 파일 이름으로만 비교합니다. 마지막 커밋이 60일보다 오래된 브랜치는 건너뜁니다(`--days N`).
- **소규모 Kotlin 샘플에서 관찰된 결과 (1.6.4):** 인터페이스 메서드, 구현체, DI 모듈, 단위 테스트 간 연결과 추적되지 않는(untracked) 파일까지 발견되었습니다. `operator fun invoke` 호출은 `invoke`로부터 추적되지 않으며(클래스 이름으로 조회하세요), XML `android:onClick`도 추적되지 않습니다. 대규모 앱에서는 아직 측정되지 않았고, 네트워크 트래픽도 감사되지 않았습니다.

### 4.4. 프로젝트 설정 (`.agentic/project.json`)

`install.sh --project`는 이 파일이 없으면 [`templates/project.example.json`](./templates/project.example.json)으로부터 생성합니다. 모든 키는 선택 사항이며, 빈 값은 "기본값 사용"을 의미합니다.

| 키 | 사용처 | 예시 (멀티 플레이버 앱) |
|---|---|---|
| `app_pkg` | `suite-runner.py`(리셋, 사전 점검). `--app-pkg`와 `ANDROID_APP_PKG`가 이보다 우선합니다. | `"com.acme.tracker"` |
| `splash_activity` | 플로 사이 `suite-runner.py` 재실행 | `".ui.SplashActivity"` |
| `apk_glob` | `--install`이 프로젝트 루트 기준으로 이 패턴과 일치하는 가장 최신 APK를 선택 | `"mobile/build/outputs/apk/dev/debug/*.apk"` |
| `tasks.build` (또는 `tasks.assemble`) / `tasks.unit_test` / `tasks.lint` / `tasks.e2e` | 스킬이 `./gradlew assembleDebug` / `testDebugUnitTest` / 린터 대신 실행하는 명령. `tasks.e2e`는 Android 이외 스택에서만 사용 | `"./gradlew :mobile:assembleDevDebug"` |
| `secret_paths` | 가드가 내장 목록에 더해 사용. `name/` = 경로 내 어디에 있든 해당 폴더, 그 외는 파일 이름에 대한 glob | `["release_key/", "keyinfo.txt", "*.rtf"]` |
| `commit_policy` | 가드, 상시 적용 규칙, flow 스킬이 사용. `user`(기본값, 비어 있을 때도 동일): 에이전트는 스테이징도 커밋도 하지 않습니다. `agent`: 사용자가 게이트를 승인한 뒤 에이전트가 보고한 파일을 이름으로 스테이징하고 일반 `git commit`을 실행합니다. push, amend, merge, cherry-pick, revert는 여전히 사용자의 승인이 필요합니다 | `"agent"` |

- `apk_glob`이 없으면, 둘 이상의 variant의 디버그 APK가 존재할 때 `--install`이 중단됩니다. 가장 최신 APK가 프로덕션을 가리킬 수 있기 때문입니다.
- 에이전트가 이 파일을 편집하기 전에 가드가 확인을 요청합니다. 셸을 통한 편집은 탐지되지 않습니다.
- **`commit_policy`**는 선택 사항입니다(`install.sh --commit-policy agent`가 새 설정 파일에 기록합니다). `agent`로 바꾼 뒤에는 `install.sh ... --register-hooks`를 다시 실행하세요. 설정 스크립트가 Claude Code의 거부 목록에서 `Bash(git commit *)`를 제외합니다. `--global` 설치는 이 거부 규칙을 항상 유지하므로 직접 제거해야 합니다. 에이전트는 사용자가 승인한 게이트 이후에만 커밋하고, push하지 않으며, AI 출처 표기를 넣지 않습니다. Cursor와 Codex에서는 이를 강제하는 장치가 없으며 규칙 문서일 뿐입니다. `agent`일 때 가드는 전체 스테이징(`git commit -a`, `git add -A`, `-u`, `.`)을 거부하고, `--no-verify`, `git -c core.hooksPath=...`, `git reset --soft|--mixed <ref>`, `git branch -D` 전에는 사용자에게 확인합니다. 두 값 모두에서 `.agentic/project.json`이나 에이전트 설정에 쓰는 셸 명령(`sed -i`, `>`, `>>`, `tee`, `cp`, `mv`, `rm`)은 확인을 요청하므로 에이전트가 스스로 정책을 바꿀 수 없습니다. 이 파일들을 읽는 것은 확인을 요청하지 않습니다.
- `stack`, `tasks.build`, `tasks.e2e`, `domain_rules`, `targets`는 §4.6에서 설명합니다. `tasks.assemble`은 여전히 빌드 명령으로 읽힙니다.
- 복사된 스킬은 설치된 경로(`.claude/skills/...`)로 스크립트를 가리킵니다. `--symlink`를 사용하면 문서는 저장소 경로 `skills/...`를 유지합니다.

### 4.5. 프로젝트 컨텍스트: 지침 파일 및 메모리 뱅크 (`/context-init`)

에이전트는 매 세션을 프로젝트에 대한 기억 없이 시작합니다. `/context-init`은 그 지식을 한 번 기록해 두고, 상시 적용 규칙(§6)이 이후의 모든 작업에서 이를 읽도록 합니다.

| 파일 | 내용 | 제한 |
|---|---|---|
| `CLAUDE.md` / `AGENTS.md` / `GEMINI.md` | 앱의 정체, 엄격한 제약 조건(각각 *이유* 포함), 저장소 구조, 아키텍처, 완료의 정의(Definition of Done), 주의 사항 | 짧게 유지; 매 세션 로드됨 |
| `memory-bank/projectbrief.md` | 범위, 목표, 신뢰할 수 있는 기준 출처 | ≤3 KB |
| `memory-bank/productContext.md` | 프로젝트가 존재하는 이유, 동작해야 하는 방식 | ≤4 KB |
| `memory-bank/systemPatterns.md` | 아키텍처, 의사결정, 패턴 | ≤8 KB |
| `memory-bank/techContext.md` | 기술, 설정, 제약 조건 | ≤4 KB |
| `memory-bank/activeContext.md` | 현재 초점, 최근 변경 사항, 열린 질문 | ≤6 KB |
| `memory-bank/progress.md` | 동작하는 것, 남은 것, 알려진 문제 | ≤6 KB |

여섯 개 파일은 전체를 읽을 수 있도록 합계 30 KB 이하로 유지됩니다. 이 파일들은 변경 이력이 아니라 현재 상태를 담습니다.

설계 선택 (모두 변경을 프로젝트 내부에 한정합니다):
- **전역 쓰기 없음.** `~/.claude.json`, `~/.claude/settings.json`, `~/.claude/CLAUDE.md`, 전역 gitignore에 아무것도 추가하지 않습니다. "로컬 유지"는 이 저장소의 `.git/info/exclude`만 사용합니다.
- **MCP 서버 없음, `curl | sh` 없음.** 코드는 Grep/Read로 읽고, 호출 그래프 관련 질문은 `cg.py`를 거칩니다(§4.3).
- **명령의 단일 출처.** 지침 파일은 `.agentic/project.json`의 `tasks.*`를 가리킬 뿐 이를 반복하지 않습니다.
- **기계적 검사.** `python3 skills/context-init/scripts/context.py check`는 누락되었거나 예산을 초과한 파일, 자격 증명으로 보이는 모든 것(키 이름만 출력하고 값은 절대 출력하지 않음), 홈 디렉터리 절대 경로, 남아 있는 템플릿 플레이스홀더, `--forbid`로 전달된 단어가 있으면 실패합니다.
- **백업은 커밋될 수 없음.** `context.py backup`은 이전 파일을 `<git-dir>/agentic-backup/<timestamp>/`로 이동합니다.
- **한계.** 시크릿 스캔은 패턴 기반 휴리스틱이지 증명이 아닙니다. 파일 작성은 에이전트가 읽은 코드를 바탕으로 수행하므로 한 번은 검토하세요. 검사로는 어떤 진술이 사실인지 판단할 수 없습니다.

### 4.6. Android 이외의 스택 (iOS, 백엔드, 웹)과 하나의 저장소에 여러 플랫폼

Android는 이 툴킷이 원래 대상으로 만들어진 스택이며, 디바이스 러너를 갖춘 유일한 스택입니다. iOS, 백엔드, 웹 코드에서는 Android 디바이스에 의존하지 않는 부분을 사용할 수 있습니다.

| 구성 요소 | Android | iOS / 백엔드 / 웹 |
|---|---|---|
| 상시 적용 규칙, 가드(커밋, 시크릿, 에이전트 설정, 전역 변경) | ✅ | ✅ |
| `plan-feature`, `plan-slicing`, `test-hunter`, `guard-blast`, `ship-mr`, `context-init` | ✅ | ✅ (예시는 Android 기준) |
| `flow-task`, `flow-bug` | ✅ 디바이스에서 | ✅ 디바이스 단계 대신 `tasks.e2e` 사용 |
| `code-domain` | ✅ Kotlin 레퍼런스 | 워크플로는 적용됨; 언어별 레퍼런스는 아직 작성되지 않음 |
| `test-author`, `suite-runner.py`, `device.py` (Maestro, adb) | ✅ | ❌ 사용하지 않음 |
| iOS 시뮬레이터 러너 (`suite-runner.py`에 해당하는 것) | — | ❌ 아직 작성되지 않음. iOS는 `tasks.e2e`로 검증합니다 (예: `xcodebuild test`를 통한 XCUITest) |

`.agentic/project.json`에서 설정합니다(`install.sh --stack ios|backend|web|other`이 첫 줄을 작성합니다).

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

- **`stack`**은 `flow-task` / `flow-bug`에 어떤 도구가 적용되는지 알려 줍니다. `android`는 디바이스 러너를 사용하고, 그 밖의 모든 값(`ios`, `backend`, `web`, `other`)은 `tasks.*`를 사용합니다. 비어 있으면 `android`를 의미합니다.
- **`tasks.*`**는 빌드 도구(npm, pytest, go, mvn, gradle ...)와 관계없이 하나의 스크립트를 통해 실행됩니다.
  ```bash
  python3 skills/test-runner/scripts/run-task.py build | unit_test | lint | e2e [--target <name>] [-- <extra args>]
  ```
  전체 출력은 `.agentic/runs/<task>-<time>.log`로 저장되며, 에이전트는 `PASS` / `FAIL`과 실패 시 마지막 40줄만 봅니다. 비어 있는 작업은 설정되지 않음(종료 코드 2)으로 보고되며, 절대 추측하지 않습니다.
- **설정된 명령은 먼저 가드를 통과합니다.** 가드가 거부하거나 확인을 요청할 명령(커밋, 푸시, 시크릿 파일)이라면 `run-task.py`는 이를 실행하지 않습니다(종료 코드 3).
- **`domain_rules`**는 도메인 순수성 가드가 어떤 언어에서도 동작하게 합니다. `path`에 쓰는 파일이 목록에 있는 모듈을 임포트하면 거부됩니다. 이름은 모듈 전체 또는 `.`이나 `/` 앞의 접두사와 일치합니다(`express`는 `express-validator`와 일치하지 않으며, `org.springframework`는 `org.springframework.web`과 일치합니다).
#### 하나의 저장소에 여러 플랫폼 (`targets`)

최상위 `stack` 하나는 플랫폼이 하나인 저장소에 맞습니다. 저장소에 더 많은 플랫폼(Android 앱, iOS 앱, 웹 클라이언트, 서버)이 있으면 각각을 `targets`에 나열하세요. 그러면 스택은 파일이 있는 폴더에 따라 결정되므로, 웹이나 Go 버그에 더 이상 Maestro 증명을 요구하지 않고 Android 변경은 여전히 디바이스에서 검증됩니다.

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
python3 skills/test-runner/scripts/run-task.py targets                    # 각 target, 그 스택, 그 target에 속한 변경 파일
python3 skills/test-runner/scripts/run-task.py targets web/src/cart.ts    # 파일이 어느 target에 속하는지
python3 skills/test-runner/scripts/run-task.py unit_test --target web     # 해당 target의 명령을 web/ 안에서 실행
python3 skills/test-runner/scripts/run-task.py size                       # flow 크기 제한에 계산되는 변경 파일 수와 줄 수
```

- **target**에는 `name`(영문자, 숫자, `_`, `.`, `-`)과 프로젝트 안의 `path`가 필요합니다. `stack`의 기본값은 최상위 값이고 `tasks`는 같은 네 개의 키를 가집니다. 가장 깊게 일치하는 폴더가 파일을 소유하므로, `"."`에 둔 target이 나머지를 모두 받을 수 있습니다. 사용할 수 없는 항목은 건너뛰고 `run-task.py targets`가 알려 줍니다.
- **target의 명령은 그 target의 폴더에서 실행되며** 로그는 `.agentic/runs/<target>-<task>-<time>.log`입니다. `--target`은 최상위 `tasks`나 다른 target으로 대체되지 않습니다. 비어 있는 작업은 설정되지 않은 것으로 보고됩니다.
- **`--target`이 없으면** 이전처럼 최상위 `tasks`를 사용하므로, 거기에 저장소 전체용 명령을 둘 수 있습니다. 그 작업이 비어 있고 targets가 있으면 스크립트는 아무것도 실행하지 않고 target 이름을 나열합니다.
- **`flow-task` / `flow-bug`**는 `run-task.py targets`로 시작하여 티켓이 건드리는 target을 기록하고, target마다 Android 분기 또는 일반 분기를 적용합니다. 어느 target에도 속하지 않는 파일은 Gate 1에서 질문합니다.
- **공유 코드(`also_verify`).** 파일 하나를 소유하는 target은 하나지만, 공유 모듈(Kotlin Multiplatform의 `shared/`)은 여러 플랫폼에서 실행됩니다. 해당 target에 `"also_verify": ["android", "ios"]`를 지정하세요. 그 target이 변경 파일을 소유하면 `run-task.py targets`가 줄 끝에 `also verify: android, ios`를 출력하고, flow 스킬은 그 target들의 `build`와 `unit_test`를 실행해 결과를 하나씩 보고합니다(설정되지 않은 작업은 "not run"으로 보고됩니다). target이 아닌 이름은 보고됩니다.
- **함께 바뀌는 파일(`size_groups`).** 언어마다 하나씩 있는 문자열 파일은 `flow-task`와 `flow-bug`의 크기 제한을 넘기게 됩니다. 최상위에 glob을 나열하세요. 예: `"size_groups": ["app/src/main/res/values*/strings.xml", "ios/*.lproj/Localizable.strings"]`. 그러면 `run-task.py size`는 같은 glob에 일치하는 파일을 파일 하나로 세고, 그중 가장 큰 파일의 변경 줄 수만 셉니다. `*`는 폴더를 넘어서도 일치합니다. 범위 허용 목록에는 여전히 모든 파일을 적습니다.
- **최상위에 남는 것:** `app_pkg`, `splash_activity`, `apk_glob`(디바이스 러너는 저장소당 하나의 Android 앱을 구동합니다. `apk_glob`과 `.maestro/`는 저장소 루트 기준입니다), `secret_paths`, 그리고 원래 폴더 단위였던 `domain_rules`.
- **다루지 않는 것.** iOS용 시뮬레이터 러너와 웹용 브라우저 러너는 없습니다. 이들은 프로젝트 자체의 `tasks.e2e`로 검증합니다. target별 도구 선택은 스킬 문서가 정하므로, 그 신뢰성은 에이전트가 이를 따르는지에 달려 있습니다. `run-task.py` 자체는 설정되지 않은 target이나 작업만 거부합니다. 저장소당 Android 앱 하나를 가정합니다. 크로스 플랫폼 프레임워크(Flutter, React Native, KMP)는 시도해 보지 않았습니다. `other`를 쓰고 각자의 명령을 설정하세요.

- **한계.** 임포트 탐지는 줄 단위 패턴(`import`, `from`, `using`, `use`, `#include`, `require(`, Go 임포트 블록처럼 따옴표로 감싼 경로만 있는 줄)입니다. 따옴표로 감싼 모듈 이름만 있는 줄이 잘못 걸릴 수 있으며, 동적 임포트는 탐지되지 않습니다. `application.yml`이나 `appsettings.json` 같은 파일은 보통 일반 설정을 담기 때문에 시크릿으로 취급하지 않습니다. 필요하면 `secret_paths`에 추가하세요.

### 4.7. 다른 에이전트(Cursor, Codex, ChatGPT)와 에이전트 없이 사용하기

스킬과 규칙은 일반 Markdown이고 모든 스크립트는 표준 라이브러리만 쓰는 Python이므로, 툴킷의 대부분은 어떤 어시스턴트에서도 동작합니다. 에이전트에 의존하는 부분은 가드입니다. 가드는 에이전트가 이를 훅으로 호출하는 경우에만 에이전트 동작 시 실행됩니다.

| 구성 요소 | Claude Code / Antigravity | Cursor | Codex CLI | ChatGPT (웹) | 에이전트 없음 |
|---|---|---|---|---|---|
| 스킬 | ✅ `.claude/skills/`, `.agents/skills/` | ✅ `.cursor/skills/` | ✅ `.agents/skills/` | `SKILL.md` 텍스트를 채팅에 붙여 넣기 | 체크리스트로 읽기 |
| 상시 적용 규칙 | ✅ | ✅ `.cursor/rules/code-hygiene.mdc` (`alwaysApply: true`) | ✅ 규칙을 가리키는 `AGENTS.md` 안의 블록을 통해 | 채팅에 붙여 넣기 | — |
| 에이전트의 각 동작에 대한 가드 | ✅ (Claude Code: `--register-hooks`) | ❌ | ❌ | ❌ | — |
| 커밋 시 가드 파일 검사 (`--git-hook`) | ✅ | ✅ | ✅ | ✅ | ✅ |
| 스크립트 (`suite-runner.py`, `run-task.py`, `validate-flow.py`, `context.py`, `cg.py`, `device.py`, `init_worktree.py`) | ✅ | ✅ | ✅ | 직접 실행 | 직접 실행 |

**에이전트 없이 쓰는 가드.** `pre-tool-guard.py --check`는 가드의 파일 규칙(시크릿 파일, `/domain/` 안의 `domain_rules`와 `android.*` 임포트, Maestro 플로 이름, 좌표 탭, 어서션 누락)을 스테이징된 파일에 적용하고, 문제마다 한 줄씩 출력하며, 문제가 하나라도 있으면 종료 코드 1로 종료합니다. AI도 네트워크도 필요하지 않습니다.

```bash
python3 .agents/hooks/scripts/pre-tool-guard.py --check                  # 스테이징된 파일
python3 .agents/hooks/scripts/pre-tool-guard.py --check app/domain/*.kt  # 지정한 파일, 디스크에서 읽음 (CI)
```
스크립트는 설치한 대상의 폴더 아래에 있습니다: `.agents/`(agy, codex), `.claude/` 또는 `.cursor/`. 종료 코드: 0은 문제 없음, 1은 문제 발견, 2는 git 저장소 밖에서 파일을 지정하지 않은 경우입니다. 지정한 파일은 저장소 최상위를 기준으로 검사되므로, 어느 하위 폴더에서 실행해도 `.agentic/project.json`이 적용됩니다.

`install.sh --project <dir> --git-hook`은 이를 `.git/hooks/pre-commit`으로 설치하므로, 누가(또는 무엇이) 코드를 작성했든 모든 커밋이 검사됩니다. `git commit --no-verify`로 한 번 건너뛸 수 있습니다. 이미 있는 `pre-commit` 훅(Husky, pre-commit 프레임워크, 직접 만든 훅)은 그대로 두며, 설치 프로그램이 거기에 추가할 줄을 출력합니다. `--project`가 저장소의 하위 폴더인 경우(저장소 루트에서 설치 프로그램을 실행하세요)나 `core.hooksPath`가 저장소 밖을 가리키는 경우(대신 설치 프로그램이 그곳에 추가할 줄을 출력합니다)에는 훅이 설치되지 않습니다. 에이전트가 git 훅을 쓰거나 삭제하거나 `core.hooksPath`를 변경하기 전에는 가드가 확인을 요청합니다.

같은 플래그가 `.git/hooks/commit-msg`도 설치합니다. 이 훅은 커밋 메시지에서 AI 귀속 표시 줄을 제거한 뒤 커밋을 그대로 진행시킵니다(패턴은 `[attribution-guard]`와 같습니다. §2). `git commit -F <file>`과 사람이나 가드 없는 에이전트가 만든 커밋을 포함해 모든 커밋에서 실행됩니다. 메시지를 직접 확인하려면 `python3 .agents/hooks/scripts/pre-tool-guard.py --strip-attribution <메시지 파일>`을 실행하세요. 이미 있는 `commit-msg` 훅은 건드리지 않으며 설치 프로그램이 추가할 줄을 출력합니다. 하위 폴더와 `core.hooksPath`에 관한 제한은 `pre-commit`과 같습니다. `python3`가 없으면 훅은 경고를 출력하고 커밋은 변경 없이 통과합니다. `git commit --no-verify`는 두 훅을 모두 건너뜁니다.

**한계.**
- 커밋 검사는 파일만 다룹니다. 명령 규칙(`git push`, 원시 `maestro test`, `curl | sh`, 멀티 디바이스 설치)에는 에이전트 훅이 필요하므로 Claude Code와 Antigravity에서만 적용됩니다.
- 가드가 에이전트에게 묻는 확인(에이전트 설정, `.agentic/project.json` 편집)은 커밋 시에는 건너뜁니다. 이는 코드가 아니라 에이전트에 관한 것이기 때문입니다.
- Codex가 규칙을 읽는 것은 `AGENTS.md`가 그렇게 지시하기 때문일 뿐입니다. Cursor와 Codex는 모두 스킬을 언제 로드할지 스스로 결정합니다. `AskUserQuestion`으로 승인을 기다리거나 `/clear`로 새 세션을 시작하는 스킬(Claude Code 기능)은 이들 에이전트에서는 대신 일반 텍스트로 묻습니다. 스킬이 `/clear`라고 하는 곳에서는 새 채팅을 시작하세요.
- `token-usage.py`는 Claude Code와 Antigravity의 트랜스크립트만 읽습니다.

---

## 5. 상세 명령 레퍼런스 (11개 핵심 스킬)

아래는 11개 스킬 전체의 정확한 트리거, 문법, 인수, 입력, 출력입니다.

### 5.1. `plan-feature` — 간결한 요구사항 및 사용자 스토리
- **사용 시점:** 원시 PRD, Figma 링크, Jira 에픽 또는 모호한 요청으로부터 새 기능을 시작할 때.
- **트리거 / 명령:**
  ```bash
  /plan-feature docs/prds/checkout-discount-prd.md
  # 또는
  /plan-feature "Build a biometric login option for users"
  ```
- **입력:** 원시 요구사항 텍스트, PRD 마크다운 파일 또는 사용자 프롬프트.
- **출력:** 조정된 요구사항, 자체 완결형 열린 질문(대상자를 고려한 Slack 스니펫 포함), Anomaly Triangle 사용자 스토리, 기술적 위험을 담은 `plans/<EPIC>/PLAN.md`를 생성하거나 갱신합니다.

---

### 5.2. `plan-slicing` — 3단계 JIT 계약 및 사다리식 분해
- **사용 시점:** 에픽 전체를 한 번에 스캔하여 AI 환각을 일으키지 않으면서, 에픽의 사용자 스토리를 병렬로 진행 가능하고 리뷰 가능한 슬라이스($\le 300$줄)로 나눌 때.
- **트리거 / 명령 (3개의 격리된 세션 단계 — 파일에 영속화, 단계 사이에 `/clear`):**
  ```bash
  # 1단계 (리드 세션): 계약을 확정하고 상위 수준의 슬라이스 개요(NOT PLANNED)를 나열한 뒤 /clear
  /plan-slicing init ORDER-DISCOUNT

  # 2단계 (슬라이스 담당자의 새 세션): 배정된 슬라이스(예: slice-01)만 스텝 개요(step-01..step-05)로 나눈 뒤 /clear
  /plan-slicing plan slice-01

  # 3단계 (스텝당 새 세션 1개): step-01 관련 코드만 스캔하고, 작업을 마이크로 플랜으로 세운 뒤, 코딩·검증·MR 제출 후 /clear
  /plan-slicing step slice-01 step-01
  ```
- **입력:** `plans/<EPIC>/PLAN.md`.
- **출력:** `plans/<EPIC>/CONTRACT.md`(목 인터페이스, DTO)와 `plans/<EPIC>/PLAN.md §4` 안의 인라인 스텝 실행 사다리(Lean 2-File Architecture).

---

### 5.3. `code-domain` — 순수 도메인 로직 추출
- **사용 시점:** 비대한 ViewModel, Activity 또는 레거시 헬퍼에서 비즈니스 로직을 떼어 내 순수 Kotlin Clean Architecture로 리팩터링할 때.
- **트리거 / 명령:**
  ```bash
  /code-domain app/src/main/java/com/app/user/UserViewModel.kt
  ```
- **입력:** 뒤엉킨 로직과 Android 프레임워크 호출이 포함된 대상 Kotlin 소스 파일.
- **출력:**
  - 복잡도를 평가합니다(단순 CRUD라면 추출을 건너뛰도록 권고).
  - 살아 있는 도메인 명세 `docs/domain/<feature_name>.md`를 생성하고 승인 게이트에서 일시 정지합니다.
  - `android.*` 임포트가 전혀 없는 순수 Kotlin UseCase(`ApplyDiscountUseCase.kt`), Entity, Sealed Error를 생성합니다.

---

### 5.4. `test-hunter` — 읽기 전용 결함 진단
- **사용 시점:** 코드를 수정하지 않고 Jira 결함, 크래시 로그 또는 사용자 버그 리포트를 분석할 때.
- **트리거 / 명령:**
  ```bash
  /test-hunter "APP-8092: ANR occurs when user submits checkout with zero quantity items"
  # 또는
  /test-hunter crash-logs/anr-trace.txt
  ```
- **입력:** 버그 설명, 스택 트레이스 또는 logcat 출력.
- **출력:** 근본 원인 실패 메커니즘, 정확한 발생 조건, 영향받는 소스 파일 목록을 담은 구조화된 `DIAGNOSIS` 보고서. **(코드 파일은 하나도 수정하지 않습니다).**

---

### 5.5. `guard-blast` — 영향 범위 및 회귀 매트릭스
- **사용 시점:** 버그 수정에서 진단 이후, 또는 스프린트 도중 PRD/Figma 요구사항이 변경되었을 때.
- **트리거 / 명령:**
  ```bash
  # 모드 1: 진행 중 PRD/디자인 변경분
  /guard-blast spec docs/prds/v1.md docs/prds/v2.md

  # 모드 2: 버그 수정 영향 범위 및 Allowlist 정의
  /guard-blast plans/APP-8092/flow-bug.md
  ```
- **입력:** `test-hunter`의 진단 결과 또는 PRD 문서 간 diff.
- **출력:** 편집 가능한 파일의 엄격한 Allowlist와 우선순위가 매겨진 3단계 회귀 테스트 매트릭스(`plans/<TICKET>/regression-plan.md`).

---

### 5.6. `test-author` — Maestro YAML 플로 작성기 및 정적 검증기
- **사용 시점:** 사용자 스토리나 재현 단계로부터 견고하고 결정론적인 Maestro UI 플로를 작성할 때.
- **트리거 / 명령:**
  ```bash
  # 1단계: PLAN.md 또는 flow-bug.md에서 AC를 추출하고 Maestro YAML 플로 작성
  /test-author plans/APP-8092/flow-bug.md --domain 02-checkout

  # 2단계: 작성된 플로를 정적으로 검증 (좌표 탭 없음, 어서션 존재)
  python3 skills/test-author/scripts/validate-flow.py .maestro/APP-8092/
  ```
- **입력:** 인수 조건(Acceptance Criteria), 버그 재현 단계 또는 `PLAN.md` / `flow-bug.md`.
- **출력:** 접근성 ID/텍스트 셀렉터를 사용하는 검증된 Maestro YAML 테스트 플로(예: `.maestro/APP-8092/02-checkout/ac-01-repro.yaml`).

---

### 5.7. `test-runner` — 디바이스 테스트 실행 엔진
- **사용 시점:** 에뮬레이터나 실기기에서 단일 테스트, 재현 플로, Figma 디자인 검사 또는 전체 회귀 테스트 스위트를 실행할 때.
- **호출 방법 1: 에이전트 채팅 창 내부 (슬래시 명령 및 자연어):**
  - **슬래시 명령:**
    ```text
    # 스트리밍 터미널에서 단일 수직 슬라이스 스텝 실행
    /test-runner .maestro/02-checkout/ -m step

    # 버그 재현 실행: repro 플로만, 첫 실패에서 중지, 라이브 터미널
    /test-runner plans/APP-8092/flow-bug.md -m repro

    # 스트리밍 ANSI 모니터와 함께 전체 회귀 스위트 실행
    /test-runner plans/APP-8092/flow-bug.md -m regression

    # 헤드리스 모드로 스모크 테스트 실행 (외부 터미널을 띄우지 않고 채팅에 출력)
    /test-runner .maestro/ -m smoke --headless
    ```
  - **자연어 프롬프트:**
    - `"run regression"` 또는 `"verify on device"` $\to$ regression 모드 실행
    - `"test APP-8092"` 또는 `"verify step-03"` $\to$ step 모드 실행
    - `"repro bug APP-8092"` $\to$ repro 모드 실행
    - `"run smoke tests"` $\to$ smoke 모드 실행
- **호출 방법 2: CLI 직접 실행 (터미널 / 셸 / CI):**
  ```bash
  # 'repro' 모드: repro 플로만 실행, 첫 실패에서 중지
  python3 skills/test-runner/scripts/suite-runner.py plans/APP-8092/flow-bug.md -m repro

  # 'step' 모드: 외부 스트리밍 터미널에서 수직 슬라이스 스텝 실행
  python3 skills/test-runner/scripts/suite-runner.py .maestro/02-checkout/ -m step

  # 'regression' 모드: 상태 리셋, ANSI 스트리밍 업데이트, 재개 기능과 함께 전체 테스트 스위트 실행
  python3 skills/test-runner/scripts/suite-runner.py plans/APP-8092/flow-bug.md -m regression

  # 'smoke' 모드: 풀 리퀘스트를 위한 빠른 smoke 태그 검사
  python3 skills/test-runner/scripts/suite-runner.py .maestro/ -m smoke

  # 헤드리스 플래그: 외부 터미널을 띄우지 않음 (CI/CD 또는 백그라운드 실행에 적합)
  python3 skills/test-runner/scripts/suite-runner.py .maestro/ -m regression --headless

  # 병렬 에이전트를 위한 빌드와 설치 분리 (뮤텍스 잠금 디바이스 격리)
  # 1단계: APK 컴파일 (에뮬레이터 접촉 없음). .agentic/project.json에 `tasks.assemble`이 설정되어 있으면 그것을 사용합니다.
  ./gradlew assembleDebug

  # 2단계: 사용 가능한 에뮬레이터를 자동 임대하고, ANDROID_SERIAL로 격리하여 APK 설치 후 테스트 실행
  python3 skills/test-runner/scripts/suite-runner.py .maestro/02-checkout/ -m step --install
  ```
- **입력:** 테스트 디렉터리 경로, 테스트 YAML 파일 또는 테스트 매트릭스를 담은 마크다운 상태 파일.
- **출력:** ANSI 실시간 스트리밍 터미널, `progress.log`, 실패 스크린샷(`issues/`), 토큰 사용량 요약.

---

### 5.8. `flow-bug` — 엔드 투 엔드 버그 라이프사이클 오케스트레이터
- **사용 시점:** 단일 명령으로 Jira 버그를 완전히 해결할 때(Diagnose $\to$ Fix $\to$ Prove $\to$ Report; 커밋은 사용자가 합니다).
- **트리거 / 명령:**
  ```bash
  # 버그 해결 시작
  /flow-bug APP-8092

  # 중단된 세션 재개
  /flow-bug resume APP-8092
  ```
- **입력:** Jira 티켓 ID 또는 결함 제목.
- **출력:** 상태 추적 파일 `plans/<TICKET>/flow-bug.md`, 검증된 코드 수정, 머지 준비가 된 브랜치.

---

### 5.9. `flow-task` — 자율 독립형 스프린트 작업 오케스트레이터
- **사용 시점:** 사전 `CONTRACT.md` 없이 스프린트 중의 독립적인 기능 또는 개선 티켓을 단일 명령으로 해결할 때(Understand $\to$ Build $\to$ Prove $\to$ Report; 커밋은 사용자가 합니다).
- **트리거 / 명령:**
  ```bash
  # 독립형 작업 시작
  /flow-task APP-105 "Add voucher selection bottom sheet"

  # 중단된 세션 재개
  /flow-task resume APP-105
  ```
- **입력:** 티켓 ID와 간단한 설명 또는 첨부된 명세.
- **출력:** 간결한 단일 파일 추적 상태 `plans/<TICKET>/flow-task.md`, 검증된 코드 수정/기능, 머지 준비가 된 브랜치.

---

### 5.10. `ship-mr` — Diff 감사 및 리뷰 설명 작성기
- **사용 시점:** 구현과 검증이 끝난 뒤, git diff를 감사하고 Conventional Commit과 MR 본문을 생성할 때.
- **트리거 / 명령:**
  ```bash
  /ship-mr
  ```
- **입력:** 스테이징된 git diff와 테스트 출력 로그.
- **출력:** 제안된 Conventional Commit 메시지(커밋은 사용자가 실행)와 테스트 증거가 포함된 Markdown 형식의 Merge Request 본문.

---

### 5.11. `context-init` — 지침 파일 및 메모리 뱅크
- **사용 시점:** 프로젝트에 툴킷을 도입할 때, 지침 파일이 없거나 오래되었을 때, 또는 메모리 뱅크를 갱신할 때.
- **트리거 / 명령:**
  ```bash
  /context-init            # 첫 실행: 한 번 질문한 뒤 두 가지 모두 작성
  /context-init update     # "update memory bank": 여섯 개 파일 전체를 코드와 대조하여 검토
  python3 skills/context-init/scripts/context.py check [--forbid <word>]
  python3 skills/context-init/scripts/context.py exclude     # 파일을 로컬에만 유지 (.git/info/exclude)
  ```
- **입력:** 코드베이스, `.agentic/project.json`, 그리고 제품 목표와 현재 유효한 의사결정에 대한 사용자의 답변.
- **출력:** `CLAUDE.md`(또는 `AGENTS.md` / `GEMINI.md`), `memory-bank/*.md`(여섯 개 파일), `PASS` / `FAIL` 검사 보고서. 제품 코드는 변경되지 않습니다.

---

## 6. 병렬 에이전트 격리: Mac 1대와 에뮬레이터 2대로 에이전트 2개 실행하기

한 대의 Mac에서 자율 AI 에이전트 2개를 동시에 실행하면(예: 에이전트 A는 `emulator-5554`에서 버그 `PAY-101`을 수정하고, 에이전트 B는 `emulator-5556`에서 기능 `PROJ-202`를 개발), 표준 도구는 세 가지 치명적인 방식으로 실패합니다.
1. **APK 교차 배포 충돌:** 기본 `./gradlew installDebug`는 **실행 중인 모든 에뮬레이터를 동시에** 대상으로 하여, 병렬 에이전트들의 테스트 환경을 망가뜨립니다.
2. **Mac RAM 고갈 (OOM 프리즈):** 두 에이전트가 모두 기본 워커 수(CPU 코어 수 $\times 2 = 20+$ 워커)로 Gradle을 호출하면 macOS 메모리가 빠르게 고갈되어 머신이 멈춥니다.
3. **워크트리에서 누락되는 gitignore 대상 설정:** 표준 `git worktree add`는 추적되는 파일만 체크아웃하므로 필수 Android 파일(`local.properties`, `keystore.properties`, `google-services.json`, `.agents/`, `.claude/`)이 빠지고, 그 결과 Gradle 빌드가 깨지고 에이전트 스킬이 사라집니다.

`agentic-sdlc`는 포괄적인 **토큰 0 격리 3요소(0-Token Isolation Trinity)**를 제공합니다.

### 🛡️ 1. 토큰 0 Android 워크트리 초기화 도구 (`scripts/init-worktree.sh`)
LLM 토큰 없이 티켓별로 격리된 워크스페이스를 생성합니다.
```bash
./scripts/init-worktree.sh PAY-101
# 또는 사용자 지정 브랜치와 함께:
./scripts/init-worktree.sh PAY-101 -b feature/pay-checkout
```
`init-worktree.sh`는 `init_worktree.py`(Python 3.9+)를 실행합니다. `--from <ref>`(또는 `--from-ref`), `--workers <N>`, `--dir <path>`도 사용할 수 있으며, `-h`로 목록을 볼 수 있습니다.
- **자동 설정:** `.worktrees/<TICKET>`를 생성하고, 아직 무시 대상이 아니라면 `.worktrees/`를 저장소의 `info/exclude`에 추가합니다. 추적되는 파일은 변경되지 않습니다. 메인 체크아웃, 연결된 워크트리, 하위 모듈, `--separate-git-dir` 저장소 어디에서든 동작합니다.
- **새 워크트리는 깨끗한 상태로 시작:** 만든 각 링크와 새로 만든 `gradle.properties`는 `info/exclude`에 추가됩니다(`/memory-bank`, `/.claude` 등). 이 파일은 모든 워크트리가 공유하므로, 메인 체크아웃에 있는 추적되지 않고 무시되지도 않은 `.claude/`나 `.cursor/`도 `git status`에서 사라집니다. 그런 폴더는 `git add -f`로 커밋하세요.
- **추적되는 파일은 그대로 유지:** git이 이미 추적하는 파일이나 폴더(예: 커밋된 `google-services.json`)는 링크로 대체되지 않고 그대로 유지됩니다.
- **필수 Android 및 에이전트 파일의 자동 심볼릭 링크:**
  - `local.properties` (필수 Android SDK 경로 `sdk.dir` 포함).
  - `keystore.properties`, `secrets.properties` (서명 설정).
  - `google-services.json` (루트 및 모든 하위 모듈).
  - `.agents/`, `.claude/`, `.cursor/`(11개 스킬, 규칙, Pre-tool Guard 훅 전체를 워크트리에 복제), 그리고 `.agentic/`, 로컬 전용(추적되지 않는) 지침 파일과 `memory-bank/`.
- **RAM 보호:** `.worktrees/<TICKET>/gradle.properties`에 `org.gradle.workers.max=2`를 주입하여, 동시에 실행되는 Gradle 데몬이 시스템 메모리를 고갈시키지 않고 가볍게 유지되도록 합니다. `gradle.properties`가 추적되는 파일이면 변경하지 않으므로, 대신 `./gradlew`에 `--max-workers=2`를 전달하세요.

### 🔒 2. 뮤텍스 디바이스 잠금을 통한 빌드와 설치 분리 (`suite-runner.py --install`)
대상이 지정되지 않은 설치 명령을 없앱니다.
- **빌드 단계 (디바이스 접촉 없음):** `./gradlew assembleDebug` 또는 `.agentic/project.json`의 `tasks.assemble`(APK 아티팩트만 생성). 플레이버가 여러 개라면 `--install`이 의도한 variant를 선택하도록 `apk_glob`을 설정하세요.
- **격리된 설치 단계:** `--install`과 함께 `suite-runner.py`를 실행합니다.
  ```bash
  python3 skills/test-runner/scripts/suite-runner.py .maestro/PAY-101/ -m step --install
  ```
  `suite-runner.py`는 자동으로 다음을 수행합니다.
  1. 활성 에뮬레이터를 조사하고 유휴 **에뮬레이터**에 대해 **뮤텍스 잠금(`<tmp>/android_device_locks_<uid>/<id>.lock`, 사용자별)을 획득합니다**(실기기는 자동 선택되지 않으므로 `--device <serial>`을 명시적으로 전달하세요).
  2. `ANDROID_SERIAL=<locked_device_id>`를 설정합니다.
  3. APK를 해당 디바이스에만 배포합니다(`adb -s <locked_device_id> install -r -t [-d on emulators] ...`).
  4. 잠긴 에뮬레이터를 대상으로 완전히 격리된 상태에서 Maestro 테스트 플로를 실행합니다.

### ⚡ 3. 충돌을 막는 기계적 Pre-Tool 게이트 (`pre-tool-guard.py`)
2대 이상의 디바이스가 활성화된 상태에서 에이전트가 `ANDROID_SERIAL`을 지정하지 않고 `./gradlew ... install...`을 실행하려 하면:
- 기계적 가드 `pre-tool-guard.py`가 이를 가로채 **명령이 실행되기 전에 거부합니다**.
- 에이전트를 빌드 분리(`./gradlew assembleDebug`)와 격리된 설치(`suite-runner.py --install`)로 안내합니다.

---

## 7. 저장소 디렉터리 구조

```text
agentic-sdlc/
├── OVERVIEW.md                   # 아키텍처 사례 연구 및 설계 근거 (영어)
├── OVERVIEW_VI.md                # 아키텍처 사례 연구 및 설계 근거 (베트남어)
├── OVERVIEW_ZH.md / OVERVIEW_JA.md / OVERVIEW_KO.md / OVERVIEW_FR.md / OVERVIEW_DE.md  # 아키텍처 사례 연구 및 설계 근거 (중국어, 일본어, 한국어, 프랑스어, 독일어)
├── README.md                     # 사용 설명서 및 시너지 파이프라인 (영어)
├── README_VI.md                  # 사용 설명서 및 시너지 파이프라인 (베트남어)
├── README_ZH.md / README_JA.md / README_KO.md / README_FR.md / README_DE.md  # 사용 설명서 (중국어, 일본어, 한국어, 프랑스어, 독일어)
├── install.sh                    # Antigravity, Claude Code, Cursor, Codex용 원클릭 설치 프로그램
├── scripts/
│   ├── init-worktree.sh          # init_worktree.py 실행 (기존 명령을 위해 유지)
│   ├── init_worktree.py          # 크로스 플랫폼 Python 워크트리 초기화 도구
│   └── register-claude-hooks.py  # 가드 훅 + 시크릿 거부 목록을 Claude Code settings.json에 병합 (멱등, 백업 생성)
├── tests/
│   ├── test_pre_tool_guard.py    # 가드 훅과 설정 병합기에 대한 단위 테스트 (python3 -m unittest discover tests)
│   ├── test_codegraph.py         # CodeGraph 래퍼와 해당 가드 규칙에 대한 단위 테스트
│   ├── test_commit_policy.py     # 커밋 금지 / 출처 표기 금지 정책에 대한 단위 테스트
│   ├── test_project_config.py    # .agentic/project.json, 설치 경로, 워크트리 초기화 도구에 대한 단위 테스트
│   ├── test_context.py           # 컨텍스트 검사기와 agent-config / global-change 가드에 대한 단위 테스트
│   ├── test_stacks.py            # Android 이외 스택에 대한 단위 테스트: 시크릿, domain_rules, run-task.py
│   ├── test_no_agent.py          # pre-tool-guard.py --check, pre-commit 훅, Cursor / Codex 대상에 대한 단위 테스트
│   ├── test_guard_fixes.py       # 가드 오탐과 누락, 비정상 페이로드, 설정 병합기
│   ├── test_install_fixes.py     # 설치 프로그램 --git-hook 제한, 전역 경로, 워크트리 초기화 도구
│   └── test_script_fixes.py      # 디바이스 잠금, 중단, 재개, 마스킹(suite-runner), run-task, context, validate-flow
├── hooks/
│   ├── hooks.json                # Antigravity용 PreToolUse 훅 설정
│   ├── claude-settings.snippet.json  # 동일한 훅 + 거부 목록을 Claude Code settings.json 스키마로 작성
│   └── scripts/
│       └── pre-tool-guard.py     # 기계적 가드, 0.1초 미만 (도메인 순수성, Maestro YAML, CLI 및 멀티 디바이스 안전성); --check는 에이전트 없이 파일 규칙 실행
├── templates/
│   └── project.example.json      # .agentic/project.json의 시작점
├── rules/
│   └── code-hygiene.md           # 상시 적용 규칙: 먼저 생각하기 + Lean SOLID + Why-only Docs + YAGNI + 시크릿, git 소유권, 프로젝트 메모리
└── skills/
    ├── plan-feature/             # 간결한 단일 파일 PRD 및 요구사항 정규화 도구
    ├── plan-slicing/             # 수직 슬라이스 및 기술 계약 플래너
    ├── code-domain/              # Clean Architecture 도메인 로직 추출 도구
    ├── test-hunter/              # 읽기 전용 근본 원인 조사자
    ├── guard-blast/              # 영향 범위 및 회귀 가드
    │   └── scripts/cg.py         # CodeGraph 래퍼 (이름과 줄 번호만 출력)
    ├── test-author/              # Maestro YAML 테스트 플로 생성기 및 검증기
    ├── test-runner/              # 대용량 디바이스 테스트 러너 및 모니터
    │   └── scripts/run-task.py   # 모든 스택에서 tasks.build / unit_test / lint / e2e 실행, 출력은 로그에 보관
    ├── flow-bug/                 # 엔드 투 엔드 버그 라이프사이클 오케스트레이터
    ├── flow-task/                # 독립형 스프린트 작업 오케스트레이터 (CONTRACT.md 없이)
    ├── ship-mr/                  # Diff 감사 및 Merge Request 설명 작성기
    └── context-init/             # 지침 파일 및 메모리 뱅크 작성기
        └── scripts/context.py    # check / exclude / backup (프로젝트 파일만)
```
