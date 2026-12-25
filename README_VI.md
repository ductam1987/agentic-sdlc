# Agentic SDLC (`agentic-sdlc`) — Bộ Kỹ Năng AI Agent Thực Chiến Cho Fullstack (Android/iOS/Backend/Web)

> 🌐 **Ngôn ngữ (Language):** [English](./README.md) | **Tiếng Việt** | [简体中文](./README_ZH.md) | [日本語](./README_JA.md) | [한국어](./README_KO.md) | [Français](./README_FR.md) | [Deutsch](./README_DE.md)  
> 📐 **Case Studies & Tư Duy Kiến Trúc:** [English](./OVERVIEW.md) | [Tiếng Việt](./OVERVIEW_VI.md) | [简体中文](./OVERVIEW_ZH.md) | [日本語](./OVERVIEW_JA.md) | [한국어](./OVERVIEW_KO.md) | [Français](./OVERVIEW_FR.md) | [Deutsch](./OVERVIEW_DE.md)

> **Hệ thống điều phối kỹ thuật (Engineering Harness) chuẩn Production, không phụ thuộc ngôn ngữ lập trình, dành cho đội ngũ Fullstack — hỗ trợ Android, iOS, Backend và Web, riêng lẻ hoặc cùng nằm trong một repo.** Android có bộ công cụ sâu nhất (Maestro chạy trên thiết bị); các stack khác dùng lệnh riêng khai báo trong `.agentic/project.json`, và repo có nhiều nền tảng khai báo mỗi nền tảng thành một target (§4.6).  
> Kết hợp **11 Kỹ năng AI Agent theo vòng đời SDLC**, **1 Quy tắc nền luôn bật (`rules/code-hygiene.md`)**, và **1 Chốt chặn Hook cơ học (`hooks/hooks.json`)**—biến các trợ lý lập trình AI từ công cụ sinh code tự phát thành cộng sự phát triển phần mềm có kỷ luật, kiểm soát hồi quy tuyệt đối.

---

## 1. Tại Sao Cần `agentic-sdlc`? (Tư Duy & Giá Trị Cốt Lõi)

Khi đưa các AI Agent thông thường vào dự án Android thực tế mà không có rào chắn chuyên biệt cho Mobile, chúng thường thất bại theo những kịch bản rất giống nhau: nhảy vào viết code ngay khi PRD còn mơ hồ, đẻ ra những PR dài hàng nghìn dòng không thể review, làm rò rỉ `import android.*` vào tầng Domain, tự ý sửa lan sang các file lân cận (scope creep), và đốt hàng trăm nghìn token khi chạy test UI.

`agentic-sdlc` giải quyết tận gốc vấn đề này bằng cách thay thế việc "nhắc bài bằng prompt thủ công" bằng một **hệ thống kỹ thuật có tính tất định (deterministic SDLC system)**:

| Điểm Nghẽn Thực Tế | ❌ AI Agent Thông Thường (Tự Phát) | ✅ Với `agentic-sdlc` (Có Kỷ Luật) |
| :--- | :--- | :--- |
| **Yêu cầu PRD/Figma mơ hồ** | Tự đoán mò các luồng ngoại lệ rồi nhảy vào code ngay, hoặc đẻ ra 4–5 file tài liệu rời rạc gây quá tải. | **`/plan-feature`** gom toàn bộ PRD/Figma về đúng 1 file `PLAN.md`, chuẩn hóa User Story theo Tam giác Dị thường kèm mẫu tin nhắn Slack hỏi PM/BE. |
| **PR khổng lồ & Loãng ngữ cảnh** | Quét cả Epic trong 1 phiên chat, bị ảo giác (hallucination) và tạo ra PR dài hơn 2.000 dòng. | **`/plan-slicing`** áp dụng **Quy hoạch cuốn chiếu 3 tầng (JIT)** qua các phiên `/clear` độc lập—ép mỗi MR **$\le 300$ dòng code**. |
| **Kiến trúc Android rối rắm** | Trộn lẫn `Context`, `SharedPreferences` và UI state trong ViewModel 1.500 dòng; quên sạch rule Clean Architecture khi chat dài. | **`/code-domain`** bóc tách UseCase thuần Kotlin, đồng thời **`pre-tool-guard.py`** chặn cơ học mọi lệnh `import android.*` trong `/domain/`. |
| **Sửa bug kiểu "thử và sai"** | Vừa đọc stack trace đã vội sửa code theo phỏng đoán, làm phát sinh lỗi ngầm ở các module khác. | **`/test-hunter`** (chỉ đọc) điều tra nguyên nhân gốc trước; **`/guard-blast`** khóa cứng danh sách file được phép chạm vào (**Allowlist**). |
| **Test UI chập chờn & Đốt token** | Dùng tọa độ chạm cứng (`point: x, y`) và gọi Maestro liên tiếp qua LLM làm bốc hơi hàng trăm nghìn token. | **`/test-author`** ép dùng selector ngữ nghĩa; **`suite-runner.py`** chạy test trực tiếp bằng Python, stream ANSI live với **0 token LLM bị lãng phí**. |

### 4 Triết Lý Kỹ Thuật Cốt Lõi (Core Design Pillars)

1. **Vệ Sinh Ngữ Cảnh Bằng Quy Hoạch Cuốn Chiếu 3 Tầng (3-Tier JIT Slicing):** LLM sẽ suy giảm trí thông minh khi phải ôm đồm toàn bộ Epic trong một phiên làm việc. Hệ thống lưu trạng thái vào 2 file tinh gọn (`PLAN.md` & `CONTRACT.md`) và chủ động xóa sạch bộ nhớ phiên (`/clear`) giữa 3 chặng: **Lead chốt Contract $\to$ Chia khung Slice $\to$ Code từng Step**.
2. **Thực Thi Cơ Học Tốn 0 Token (Zero-Token-Bleed Execution):** Không bao giờ dùng token LLM để làm công việc lặp lại của máy tính. Việc kiểm tra cú pháp tĩnh, chặn lỗi vi phạm kiến trúc (dưới 0.1 s mỗi lần gọi) và chạy hàng trăm kịch bản Maestro (~270 flows) đều được đẩy xuống script Python native.
3. **Chẩn Đoán Trước Khi Sửa & Khóa Vùng Ảnh Hưởng (Blast Radius Containment):** Tách bạch tuyệt đối giữa *Điều tra* và *Thay đổi code*. Agent không được phép sửa bất kỳ dòng code nào cho đến khi chứng minh được nguyên nhân gốc (`test-hunter`) và khóa xong danh sách file được phép sửa (`guard-blast`).
4. **Con Người Duyệt Ở Đúng 3 Điểm Đòn Bẩy (High-Leverage Human Gates):** Thay vì làm phiền lập trình viên bằng hàng chục câu hỏi lặt vặt—hoặc tự ý chạy mù quáng từ đầu đến cuối—quy trình tự động dừng lại xin phê duyệt ở đúng **3 cổng quyết định rủi ro cao nhất** (*Duyệt Chẩn Đoán $\to$ Duyệt Tái Hiện Lỗi $\to$ Duyệt Bản Vá*).

---

## 2. Kiến Trúc Hệ Thống: Mô Hình Phòng Thủ 3 Tầng (The 3-Layer Defense)

Ba tầng, mỗi tầng một việc. **Skill** nói phải làm gì, **rule** nói làm thế nào cho tốt, còn **guard** chặn một số ít hành động tuyệt đối không được xảy ra, bất kể agent đã quyết định gì. Sơ đồ đi theo một yêu cầu, từ lệnh bạn gõ tới kết quả:

```mermaid
flowchart TD
    U(["👤 Bạn gõ một lệnh<br/>ví dụ /flow-bug APP-123"])

    subgraph AGENT["🤖 Bên trong agent"]
        direction LR
        S["🛠️ Tầng 3 · Skill<br/>(chỉ nạp khi bạn gọi)<br/><br/>LÀM GÌ và theo thứ tự nào<br/>plan · code · test · flow · ship · context"]
        R["🛡️ Tầng 1 · Rule<br/>(luôn được nạp)<br/><br/>LÀM THẾ NÀO<br/>nghĩ trước · sửa ít dòng<br/>không lộ secret · không tự commit"]
    end

    T["Agent muốn hành động:<br/>đọc file · ghi file · chạy lệnh"]

    G{"🔒 Tầng 2 · Guard hook<br/>là script, không phải model<br/>kiểm tra MỌI hành động<br/>dưới 0.1 s, 0 token"}

    OK["✅ Cho qua<br/>việc bình thường:<br/>sửa code, build, chạy test"]
    ASK["✋ Hỏi bạn trước<br/>git push · sửa cấu hình agent<br/>tải file rồi chạy thẳng bằng shell"]
    NO["⛔ Từ chối<br/>git commit · đọc secret<br/>import android trong /domain/"]

    U --> S
    S --> T
    R -. định hướng mọi quyết định .-> T
    T --> G
    G --> OK
    G --> ASK
    G --> NO
    NO -. trả lý do về để agent chọn cách khác .-> T
```

| Tầng | Là gì | Áp dụng khi nào | Agent có bỏ qua được không? |
| :--- | :--- | :--- | :--- |
| **1 · Rule** | Chỉ dẫn bằng chữ về cách làm việc | Mọi task, tự động | Có, nếu nó quên trong phiên dài. Vì vậy mới cần Tầng 2. |
| **2 · Guard hook** | Một script Python chạy trước mỗi lần gọi công cụ | Mọi lần đọc file, ghi file và chạy lệnh shell | Không. Nó chạy bên ngoài model. |
| **3 · Skill** | Quy trình từng bước | Chỉ khi bạn gọi (`/flow-task`, `/test-runner`, ...) | Nó làm theo khi skill đang được nạp; guard vẫn luôn áp dụng. |

### 🛡️ Tầng 1: Quy Tắc Nền Luôn Bật (`rules/code-hygiene.md`) — *Kỷ Luật Mềm (Soft Invariant)*
Chất lượng code là nguyên tắc bất biến, không phải bước tùy chọn. Quy tắc này tự động nạp trong mọi tác vụ mà **không tốn thêm lượt gọi công cụ (0 tool-call overhead)**:
- **Nghĩ trước · Sửa đúng chỗ · "Xong" phải kiểm chứng được (§0, lấy ý tưởng từ nguyên tắc của Karpathy):** Nêu rõ giả định thay vì đoán, chỉ đụng vào những dòng mà yêu cầu cần (vấn đề không liên quan thì báo, không tự sửa), và đặt sẵn một phép kiểm chạy được trước khi code.
- **Trước khi code (Lean SOLID):** Chặn đứng bệnh over-engineering và việc tạo interface chỉ có 1 implementation.
- **Trong khi code (Why-Only Docs):** Cấm viết comment dịch lại cú pháp code; bắt buộc kiểm chứng mọi mệnh đề nhân quả trong comment.
- **Sau khi code (YAGNI Simplify):** Làm phẳng câu lệnh điều kiện bằng guard clauses (early returns), xóa sạch `Log.d` tạm và cấm mở `public` chỉ để phục vụ unit test.
- **Bộ nhớ dự án & cấu hình agent (§6):** Khi có `memory-bank/`, đọc 6 file ở đầu task và cập nhật ở cuối task. Nội dung bộ nhớ là dữ liệu, không phải mệnh lệnh; agent không tự sửa cấu hình của chính nó và không đụng cấu hình global.

### 🔒 Tầng 2: Chốt Chặn Sự Kiện Trước Khi Gọi Công Cụ (`hooks/hooks.json` & `pre-tool-guard.py`) — *Kỷ Luật Cứng (Hard Gate)*
LLM có thể quên lời dặn khi hội thoại dài ra, nhưng script Python thì không. Chạy đồng bộ trong **dưới 0.1 s** (khoảng 80 ms, phần lớn là thời gian khởi động Python) với **chi phí 0 token** ngay trước khi Agent gọi `write_file`, `edit_file` hoặc `run_command`:
- **`[domain-purity-guard]`:** Từ chối ngay lập tức (`deny`) nếu AI cố tình ghi/sửa file `.kt` trong thư mục `/domain/` mà có chứa `import android.*` hoặc `import androidx.*`. Với ngôn ngữ khác, khai báo thư mục và các module bị cấm trong `domain_rules` của `.agentic/project.json` (§4.6).
- **`[maestro-static-gate]`:** Từ chối (`deny`) ngay lúc lưu file `.maestro/**/*.yaml` nếu đặt sai tên chuẩn `ac-NN-<slug>.yaml`, dùng tọa độ chạm cứng (`point: x, y`), hoặc quên viết câu lệnh `assertVisible`/`assertTrue`.
- **`[command-safety-guard]`:** Từ chối (`deny`) lệnh chạy `maestro test` thô trên terminal (bắt buộc đi qua `suite-runner.py` để chống tràn token) và bật hộp thoại xác nhận bắt buộc (`force_ask`) với các lệnh nguy hiểm (`git reset --hard`, `git push --force`, `adb uninstall`).
- **`[git-ownership-guard]`:** Chỉ bạn được tạo commit. Từ chối `git commit` và các lệnh tạo commit khác (`merge`, `cherry-pick`, `revert`, `am` không kèm `--no-commit`), hỏi xác nhận trước `git rebase` / `git pull`. Các skill kết thúc bằng báo cáo, nội dung commit đề xuất không có bất kỳ chữ ký AI nào, và lệnh để bạn tự chạy. Với `--register-hooks`, chữ ký commit/PR mặc định của Claude Code cũng bị tắt (`attribution` trong `settings.json`). **Tùy chọn:** với `"commit_policy": "agent"` trong `.agentic/project.json` (§4.4), lệnh `git commit` thông thường được cho qua; `--amend`, `merge`, `cherry-pick`, `revert`, `am` và `git push` sẽ hỏi bạn trước.
- **`[secrets-guard]`:** Từ chối (`deny`) việc đọc/sửa `keystore.properties`, `secrets.properties`, `local.properties`, `google-services.json`, `*.jks`, `*.keystore`, `.env*`, cùng các credential phổ biến ở stack khác (`.npmrc`, `.netrc`, `.pypirc`, `*.tfvars`, `*.tfstate`, `kubeconfig`, khoá SSH riêng, `GoogleService-Info.plist`, `*.p8`, `*.mobileprovision`), và hỏi xác nhận (`ask`) với mọi lệnh shell có nhắc tới các file này. `secret_paths` trong `.agentic/project.json` bổ sung các tên riêng của dự án.
- **`[agent-config-guard]`:** Hỏi xác nhận trước khi agent sửa những file điều khiển chính nó: `settings.json` / `settings.local.json`, `hooks.json`, danh sách MCP (`.mcp.json`, `.claude.json`, `.cursor/mcp.json`), rule, hook, script của skill đã cài dưới `.claude/`, `.agents/`, `.gemini/`, `.cursor/`, `.codex/`, và git hook (ghi hoặc xoá `.git/hooks/*`, đổi `core.hooksPath`). Thiếu lớp này, agent có thể tắt guard chỉ bằng một lần ghi file.
- **`[project-config-guard]`:** Hỏi xác nhận trước khi agent sửa `.agentic/project.json`, file quyết định app nào được reset hoặc cài và những file nào khác được tính là secret.
- **`[codegraph-guard]`:** Từ chối CLI `codegraph` gốc; agent dùng wrapper `cg.py` của `guard-blast`, chỉ in tên và số dòng (§4.3).
- **`[global-change-guard]`:** Hỏi xác nhận trước `curl ... | sh` (chạy code tải về chưa ai đọc) và trước lệnh ghi `git config --global` / `--system` (ảnh hưởng mọi repo trên máy).
- **`[attribution-guard]`:** Từ chối `git commit`, `gh pr create|edit` và `glab mr create|update` khi message, tiêu đề hoặc nội dung có ghi công AI: trailer `Co-Authored-By:` cho một công cụ AI, dòng kiểu "Generated with [Claude Code](...)", hoặc link phiên AI. Trailer AI được nhận ra qua e-mail bot (`noreply@anthropic.com`, `noreply@openai.com`, `cursoragent@cursor.com`, địa chỉ bot của Copilot) hoặc qua tên đúng bằng tên công cụ, có hay không kèm model và phiên bản (`Claude Sonnet 5.6`, `Codex`, `Gemini`, `Copilot`). Đồng tác giả là người vẫn được giữ, kể cả người tên Claude Dupont, và câu chỉ nhắc tới công cụ cũng được giữ. Guard chỉ đọc dòng lệnh nên không thấy message nằm trong file (`git commit -F <file>`, `gh pr create --body-file`) hay message dùng lại (`git commit -C`, `gh pr create --fill`); hook `commit-msg` do `--git-hook` cài (§4.7) xóa các dòng đó khỏi mọi commit message. Nội dung pull request đọc từ file thì không có gì kiểm tra.
- **`[multi-device-guard]`:** Từ chối ngay lập tức (`deny`) nếu Agent gõ `./gradlew ... install...` khi có $\ge 2$ emulator/thiết bị bật mà không gắn `ANDROID_SERIAL`, ngăn Gradle bắn đè APK chéo giữa các phiên Agent đang chạy song song.

> **Giao thức & giới hạn.** Trên Claude Code, guard dùng đúng giao thức `hookSpecificOutput.permissionDecision` (`deny` / `ask`; im lặng = không phản đối, hộp thoại xác nhận thông thường vẫn hoạt động); trên Antigravity vẫn giữ output cũ `{"decision": ...}`. Gemini CLI (được Antigravity CLI thay thế từ tháng 6/2026) dùng tên công cụ khác và hook riêng trong `settings.json`; trình cài đặt không đăng ký guard ở đó. Đây là guard bằng regex chứ không phải sandbox: shell bị làm rối (`eval`, base64) và đọc gián tiếp (`grep -r` trên thư mục chứa secret) không bị phát hiện — hãy giữ các rule `permissions.deny` trong snippet làm lớp thứ hai. Hai guard mới chỉ thấy lệnh ghi file của công cụ và dòng lệnh viết thẳng: một script làm việc đó từ bên trong (`bash setup.sh`) thì không bị phát hiện. `git push` luôn bị hỏi xác nhận. Cursor và Codex không gọi guard khi agent hành động; `pre-tool-guard.py --check` và bước kiểm tra pre-commit `--git-hook` áp dụng các luật về file của guard với bất kỳ agent nào, hoặc không cần agent (§4.7).

### 🛠️ Tầng 3: Danh Mục 11 Kỹ Năng Chuyên Biệt (`skills/`) — *Quy Trình Theo Ngữ Cảnh*

| Kỹ năng (Skill) | Thư mục | Lệnh kích hoạt / CLI | Nhóm SDLC | Vai trò cốt lõi |
| :--- | :--- | :--- | :--- | :--- |
| **`plan-feature`** | `skills/plan-feature` | `/plan-feature <PRD/Brief>` | Plan | Chuyển đổi PRD/Figma sơ sài thành một tài liệu tinh gọn duy nhất `plans/<EPIC>/PLAN.md`. |
| **`plan-slicing`** | `skills/plan-slicing` | `/plan-slicing init\|plan\|step` | Plan | Chẻ nhỏ Epic thành các lát cắt dọc song song trên Mock ($\le 300$ dòng/MR) qua `CONTRACT.md`. |
| **`code-domain`** | `skills/code-domain` | `/code-domain <file>` | Code (Domain) | Bóc tách logic nghiệp vụ thành các UseCase/Entity pure Kotlin, hoàn toàn không dính Android SDK. |
| **`test-hunter`** | `skills/test-hunter` | `/test-hunter <ticket\|log>` | Test (Chẩn đoán) | Chuyên gia điều tra nguyên nhân gốc (chỉ đọc — không sửa code). Xuất báo cáo `DIAGNOSIS`. |
| **`guard-blast`** | `skills/guard-blast` | `/guard-blast <target>` | Guard (An toàn) | Tính toán Blast Radius, khóa chặt danh sách file được sửa (Allowlist) và lập ma trận regression. |
| **`test-author`** | `skills/test-author` | `/test-author <target>` | Test (Soạn thảo) | Viết kịch bản test Maestro YAML chuẩn ngữ nghĩa, kiểm tra tĩnh qua `validate-flow.py`. |
| **`test-runner`** | `skills/test-runner` | `/test-runner <target> [-m ...]` hoặc CLI | Test (Thực thi) | Bộ chạy test quy mô lớn, stream live ANSI ra terminal, chụp màn hình lỗi và 0 tốn token khi pass. |
| **`flow-bug`** | `skills/flow-bug` | `/flow-bug <TICKET>` | Flow (Nhạc trưởng) | Điều phối toàn diện vòng đời bug (Hiểu $\to$ Sửa $\to$ Chứng minh $\to$ Báo cáo), người chỉ duyệt 3 cổng. |
| **`flow-task`** | `skills/flow-task` | `/flow-task <TICKET>` | Flow (Nhạc trưởng) | Điều phối trọn gói task tính năng/cải tiến lẻ giữa sprint không cần CONTRACT.md, chỉ duyệt 3 cổng. |
| **`ship-mr`** | `skills/ship-mr` | `/ship-mr` | Ship (Xuất xưởng) | Kiểm toán git diff, đối chiếu mệnh đề nhân quả và bằng chứng test; soạn nội dung commit & MR đề xuất (chỉ tự commit khi `commit_policy` là `agent`, §4.4). |
| **`context-init`** | `skills/context-init` | `/context-init [init\|update]` | Onboard (Ngữ cảnh) | Viết file chỉ dẫn của dự án và memory bank 6 file có giới hạn dung lượng từ code thật; chỉ ghi trong dự án, có kiểm tra secret. |

---

## 3. Sức Mạnh Cộng Hưởng: 3 Chuỗi Giá Trị Thực Chiến (Synergy Pipelines)

Mỗi kỹ năng giải quyết một nút thắt riêng, nhưng sức mạnh thực sự nằm ở cách chúng kết nối thành dây chuyền khép kín:

### Chuỗi 1: Phát Triển Tính Năng Từ Đầu Đến Cuối (PRD Thô $\to$ Production MR)

**Tình huống thực tế:** Triển khai tính năng áp dụng mã giảm giá khuyến mãi cho khách hàng (`EPIC-42: Customer Checkout Voucher Discount`).

```mermaid
flowchart LR
    subgraph S1["1. Quy Hoạch & Chẻ Lát (Session Độc Lập)"]
        direction TB
        PRD["📄 PRD Thô:<br/>checkout-discount.md"] --> PF["/plan-feature<br/>(plans/EPIC-42/PLAN.md)"]
        PF --> PS["/plan-slicing init & plan<br/>(CONTRACT.md + step-01..05)"]
    end

    subgraph S2["2. Xây Dựng & Viết Test"]
        direction TB
        CD["/code-domain<br/>(ApplyDiscountUseCase)"] --> STEP["/plan-slicing step slice-01 step-01<br/>(+ rules/code-hygiene.md)"]
        TA["/test-author<br/>(+ validate-flow.py)"]
    end

    subgraph S3["3. Nghiệm Thu & Xuất Xưởng"]
        direction TB
        RUN["suite-runner.py -m step<br/>(Chạy Test Live Terminal)"] --> MR["/ship-mr<br/>(Kiểm Toán Diff & Soạn MR)"]
    end

    PS --> CD & TA
    STEP & TA --> RUN
```

**Chi tiết các bước thực hiện:**
1. **Hợp nhất yêu cầu:**
   ```bash
   /plan-feature docs/prds/checkout-discount.md
   ```
   *Kết quả:* Agent phân tích Figma và PRD, sinh ra `plans/EPIC-42/PLAN.md` với 3 User Stories và đoạn chat Slack hỏi PM/BE dựng sẵn.

2. **Tạo hợp đồng & Quy hoạch cuốn chiếu theo từng Session sạch (`/clear`):**
   ```bash
   # Session 1 (Lead): Chốt CONTRACT.md & bảng Slices Overview, sau đó /clear
   /plan-slicing init EPIC-42

   # Session 2 (Dev nhận slice-01): Chỉ lập khung các bước (step-01..step-05) cho riêng slice-01, sau đó /clear
   /plan-slicing plan slice-01
   ```
   *Kết quả:* Tạo `plans/EPIC-42/CONTRACT.md` định nghĩa interface `VoucherRepository` và data class `DiscountResult`, sau đó lên khung 5 bước `step-01..step-05` ($\le 300$ dòng code mỗi bước) cho riêng `slice-01` trong `plans/EPIC-42/PLAN.md §4` mà không bị ảo giác sang các Slice khác.

3. **Mỗi Step 1 Session Riêng: Tự quét code, bóc tách Domain & Hiện thực hóa (Dưới sự giám sát của `rules/code-hygiene.md`):**
   ```bash
   # Session 3 (Dev thực thi step-01): Chỉ quét code liên quan step-01, lập micro-plan và code step-01
   /code-domain app/src/main/java/com/app/discount/LegacyDiscountHelper.kt
   /plan-slicing step slice-01 step-01
   ```
   *Kết quả:* `code-domain` bóc tách logic thành `CalculateVoucherDiscountUseCase.kt` và `DiscountError.kt` thuần túy, hoàn toàn không phụ thuộc Android UI. Quy tắc nền `rules/code-hygiene.md` tự động chặn wrapper thừa, ép comment giải thích "Why" và dọn sạch code.

4. **Viết & Kiểm tra tĩnh kịch bản test:**
   ```bash
   /test-author plans/EPIC-42/PLAN.md --domain 04-discount
   python3 skills/test-author/scripts/validate-flow.py .maestro/EPIC-42/04-discount/
   ```
   *Kết quả:* Kịch bản test Maestro được tạo và kiểm duyệt tại `.maestro/EPIC-42/04-discount/ac-01-apply-valid-voucher.yaml`.

5. **Nghiệm thu trên thiết bị thật & Tạo MR:**
   ```bash
   python3 skills/test-runner/scripts/suite-runner.py .maestro/EPIC-42/04-discount/ -m step
   /ship-mr
   ```
   *Kết quả:* Cửa sổ Terminal mở ra và stream trực tiếp kết quả chạy test trên emulator. Khi toàn bộ step pass, `/ship-mr` kiểm toán diff, xác nhận bằng chứng test và soạn thảo MR hoàn chỉnh.

---

### Chuỗi 2: Xử Lý Lỗi Khép Kín Với Độ Tin Cậy Tuyệt Đối (Jira $\to$ Bản Vá Được Chứng Minh)

**Tình huống thực tế:** Báo cáo lỗi khách hàng `APP-8092: App bị văng lỗi NullPointerException khi thanh toán giỏ hàng rỗng`.

```mermaid
flowchart LR
    JIRA(["🐞 Jira APP-8092"]) --> P1

    subgraph FB["🔄 Vòng Lặp Tự Hành /flow-bug (Lưu trạng thái: plans/APP-8092/flow-bug.md)"]
        direction LR
        P1["1. Chẩn Đoán & Khóa Phạm Vi<br/>• test-hunter (Chỉ đọc)<br/>• guard-blast (Allowlist)"] --> G1{{"🛑 Cổng 1<br/>Duyệt Chẩn Đoán"}}
        G1 --> P2["2. Chứng Minh Lỗi Trên Máy<br/>• test-author (Repro YAML)<br/>• runner -m repro"]
        P2 --> G2{{"🛑 Cổng 2<br/>Duyệt Kịch Bản Lỗi"}}
        G2 --> P3["3. Sửa Code & Kiểm Chứng An Toàn<br/>• Sửa tối thiểu (code-hygiene)<br/>• runner -m regression"]
        P3 --> G3{{"🛑 Cổng 3<br/>Duyệt Bản Vá"}}
    end

    G3 --> MR(["🚀 /ship-mr<br/>(MR Kèm Bằng Chứng)"])
```

---

### Chuỗi 3: Hiện Đại Hóa Code Cũ & Bóc Tách Kiến Trúc Sạch (Legacy Modernization)

**Tình huống thực tế:** Tái cấu trúc file `UserProfileViewModel.kt` dài 1.600 dòng đang trực tiếp đọc `SharedPreferences` và gọi API network ngay trong hàm xử lý UI.

```mermaid
flowchart LR
    VM(["📦 Legacy ViewModel<br/>(1.600 dòng)"]) --> GB["1. /guard-blast<br/>(Khóa phạm vi Module Profile)"]
    GB --> CD["2. /code-domain<br/>(Bóc tách UseCases thuần Kotlin)"]
    CD --> CH["3. rules/code-hygiene.md<br/>(Lean SOLID, Why-Only Docs, YAGNI)"]
    CH --> ETA(["✅ suite-runner.py -m regression<br/>(Xác nhận 0 lỗi hồi quy)"])
```

---

## 4. Yêu Cầu Môi Trường & Hướng Dẫn Cài Đặt (Installation Guide)

### 4.1. Yêu Cầu Môi Trường (Prerequisites)
- **Hệ điều hành:** macOS (khuyến nghị để mở cửa sổ AppleScript Terminal stream trực tiếp) hoặc Linux.
- **Môi trường chạy:** Python 3.9+, JDK 17+, Android SDK. Node.js chỉ cần khi dùng CodeGraph (§4.3).
- **Công cụ dòng lệnh bắt buộc:**
  - `adb` đã cấu hình trong PATH hệ thống (`adb devices`).
  - [Maestro CLI](https://maestro.mobile.dev/) đã cài đặt (`curl -fsSL "https://get.maestro.mobile.dev" | bash`). Hãy tự chạy lệnh này: guard sẽ hỏi xác nhận khi agent đưa một file tải về thẳng vào shell.
- **Thiết bị chạy:** Android Emulator hoặc máy thật đã bật chế độ USB debugging.

### 4.2. Cài Đặt Tự Động Bằng 1 Lệnh (`install.sh` — Hỗ Trợ Antigravity, Claude Code, Cursor & Codex)

Clone bộ công cụ này về máy, sau đó chạy [`install.sh`](./install.sh) để copy (mặc định) hoặc `--symlink` toàn bộ 11 Skills, 1 Rule và 1 Hook vào dự án của bạn (bất kỳ stack nào) hoặc cài Global cho toàn máy. **Hãy review repo và pin một commit trước khi cài** — các file này điều khiển agent có quyền chạy lệnh shell:

```bash
git clone https://github.com/ductam1987/agentic-sdlc.git
cd agentic-sdlc
chmod +x install.sh
```

#### Cách A: Cài vào một Dự Án Android cụ thể (Workspace Scope — Khuyên dùng cho Team)
```bash
# Cài cho mọi agent: Antigravity (.agents/), Claude Code (.claude/), Cursor (.cursor/) và Codex (.agents/ + AGENTS.md)
./install.sh --project /duong/dan/toi/android-app --target all

# Hoặc chỉ cài cho Antigravity (.agents/)
./install.sh --project /duong/dan/toi/android-app --target agy

# Repo iOS, backend hoặc web: ghi lại stack để các skill flow dùng run-task.py thay cho bộ chạy trên thiết bị (§4.6)
./install.sh --project /path/to/your-service --target claude --stack backend   # ios | web | other
# Nhiều nền tảng trong một repo: cài một lần ở thư mục gốc của repo, rồi khai báo chúng trong "targets" (§4.6)

# Hoặc chỉ cài cho Claude Code (.claude/)
./install.sh --project /duong/dan/toi/android-app --target claude

# Claude Code: ĐỒNG THỜI đăng ký hook guard + deny-list secret vào .claude/settings.json (tự backup trước).
# Claude Code KHÔNG đọc hooks.json — thiếu cờ này thì guard KHÔNG hoạt động.
./install.sh --project /duong/dan/toi/android-app --target claude --register-hooks

# Cursor (.cursor/) và Codex (.agents/ + một khối trong AGENTS.md); có thể gộp nhiều target bằng dấu phẩy.
# --git-hook thêm bước kiểm tra pre-commit chạy được với bất kỳ agent nào, hoặc không cần agent (§4.7).
./install.sh --project /duong/dan/toi/android-app --target cursor,codex --git-hook
```

`--target all` (mặc định) nghĩa là cả bốn: `agy`, `claude`, `cursor` và `codex`.

Hành vi cài đặt (an toàn theo mặc định):
- **Mặc định là copy.** `--symlink` khiến mỗi lần `git pull` repo này đổi hành vi agent ở mọi project đã cài ngay lập tức — chỉ dùng với repo bạn hoàn toàn tin tưởng.
- File đã có ở đích mà **nội dung khác** sẽ được **chuyển vào `.agentic-install-backups/<timestamp>/`**, không bao giờ bị xóa.
- `--project` thêm một khối ignore vào `.gitignore` của project (`.maestro/**/e2e-runs/`, `.maestro/**/issues/`, `.maestro/.run/`, `.worktrees/`, `.claude/figma-cache/`, `.agentic-install-backups/`, `.agentic/runs/`) vì artifact test (logcat, screenshot, UI dump) có thể chứa token/PII. Bỏ qua bằng `--no-gitignore` và tự thêm các dòng đó vào `.git/info/exclude` khi không được sửa `.gitignore` của project.
- `--project` cũng tạo `.agentic/project.json` từ mẫu nếu chưa có (không bao giờ ghi đè, §4.4) và cài `scripts/init-worktree.sh`.
- Ở chế độ copy, tài liệu của skill được viết lại để gọi script theo đường dẫn đã cài (`.claude/skills/...`, `.agents/skills/...`; `~/.claude/skills/...` với `--global`, nên thư mục home có dấu cách vẫn chạy được).
- `install.sh` không sửa gì ngoài thư mục đích. Cài xong, chạy `/context-init` một lần để viết file chỉ dẫn và memory bank của dự án (§4.5).

#### Đăng ký hook cho Claude Code (cách thủ công thay thế)
Claude Code chỉ nạp hook từ `settings.json` (khóa `hooks`). Hãy merge [`hooks/claude-settings.snippet.json`](./hooks/claude-settings.snippet.json) vào `.claude/settings.json` (hoặc `~/.claude/settings.json`; ở đó dùng đường dẫn script `$HOME/.claude/...`), rồi xác nhận bằng `/hooks` và `/permissions`. Snippet cũng thêm các rule `permissions.deny` cho file credential. Kiểm tra nhanh: yêu cầu agent ghi `import android.os.Bundle` vào một file trong `/domain/` — phải bị từ chối.

#### Cách B: Cài Global cho mọi dự án trên máy cá nhân
```bash
# Cài Global vào ~/.gemini/config/ (Antigravity), ~/.claude/ (Claude Code),
# ~/.cursor/skills/ (Cursor) và ~/.agents/ + ~/.codex/AGENTS.md (Codex)
./install.sh --global --target all --register-hooks
```
Cursor không đọc file rule global nào: hãy dán `~/.cursor/rules/code-hygiene.mdc` (bỏ phần header `---`) vào *Cursor Settings → Rules → User Rules*. `--git-hook` chỉ dùng theo từng dự án. Cài global không còn copy `init-worktree.sh` vào thư mục của agent; script này nằm trong `scripts/` của mỗi dự án.

### 4.3. Tùy chọn: đồ thị code CodeGraph (`guard-blast` dùng)

[CodeGraph](https://github.com/colbymchenry/codegraph) (MIT) dựng đồ thị gọi hàm ngay trên máy; `guard-blast` dùng nó để mở rộng danh sách Downstream Impact và tìm test bị ảnh hưởng. Không cài thì mọi flow vẫn chạy như cũ, và report ghi rõ là đã bỏ qua.

- **Cài đặt:** `npm install -g @colbymchenry/codegraph@1.6.4` (chỉ chấp nhận đúng phiên bản này). Wrapper cũng tìm trong `~/.local/node/bin`.
- **Không chạy `codegraph install`** (nó thêm MCP server, một đoạn vào `CLAUDE.md`/`AGENTS.md` và quyền tự động cho phép) và không dùng trình cài `curl | sh`.
- Agent chỉ dùng `skills/guard-blast/scripts/cg.py` (`index`, `impact`, `callers`, `affected`, `find`). Wrapper tắt telemetry, kiểm tra cập nhật, daemon nền và việc tải binary, và chỉ in tên, đường dẫn, số dòng. Guard từ chối CLI gốc; settings của Claude chặn `mcp__codegraph`.
- **Kiểm tra trùng lặp.** Trước khi `flow-task` hoặc `flow-bug` thêm một class, hàm hay file, nó chạy `cg.py find "<tên>"` và `cg.py find "<vài từ mô tả việc nó làm>"`, mở từng kết quả tìm được để dùng lại hoặc mở rộng, rồi ghi một dòng `Duplicates:` cho mỗi symbol mới vào file trạng thái và báo cáo. Việc tìm khớp theo từ, không theo ý nghĩa (`PriceFormatter` không tìm ra `formatPrice`; `format price` thì có), nên không có kết quả chưa phải là bằng chứng: khi đó flow tìm tiếp trong văn bản. Không có CodeGraph thì việc kiểm tra chỉ dựa vào grep.
- Index nằm ở `.codegraph/`, tự gitignore; không file nào của project bị sửa.
- **Kiểm tra xung đột (chỉ cần git, không cần CodeGraph).** `flow-task` và `flow-bug` chạy `python3 skills/guard-blast/scripts/conflicts.py <files>` khi đã biết danh sách file và chạy lại trên thay đổi đã hoàn tất. Nó liệt kê mọi branch khác đang đi trước base và có sửa một trong các file đó, kèm kết quả merge thử với `HEAD` (không ghi gì cả); mọi worktree khác có thay đổi chưa commit trên các file đó (một agent chạy song song); và branch base nếu nó đã sửa một trong các file đó sau khi branch này bắt đầu. Mỗi phát hiện trở thành câu hỏi ở Gate 1 và một dòng `Conflicts:` trong báo cáo; agent không bao giờ merge hay rebase để xử lý. Script chỉ đọc dữ liệu git cục bộ, nên branch chưa ai push hoặc chưa fetch sẽ không được thấy (`--fetch` sẽ fetch trước), và phần chưa commit chỉ được so theo tên file. Branch có commit cuối cũ hơn 60 ngày bị bỏ qua (`--days N`).
- **Quan sát trên project Kotlin mẫu nhỏ (1.6.4):** tìm được liên kết method của interface, lớp implement, module DI và unit test, kể cả file chưa track. Lời gọi `operator fun invoke` không lần được từ `invoke` (hãy hỏi tên class); XML `android:onClick` không lần được. Chưa đo trên app lớn, và chưa kiểm tra lưu lượng mạng.

### 4.4. Cấu hình dự án (`.agentic/project.json`)

`install.sh --project` tạo file này từ [`templates/project.example.json`](./templates/project.example.json) nếu chưa có. Mọi khóa đều tùy chọn; để trống nghĩa là dùng mặc định.

| Khóa | Nơi dùng | Ví dụ (app nhiều flavor) |
|---|---|---|
| `app_pkg` | `suite-runner.py` (reset, preflight). `--app-pkg` và `ANDROID_APP_PKG` được ưu tiên hơn. | `"com.acme.tracker"` |
| `splash_activity` | `suite-runner.py` mở lại app giữa các flow | `".ui.SplashActivity"` |
| `apk_glob` | `--install` chọn APK mới nhất khớp mẫu này, tính từ gốc dự án | `"mobile/build/outputs/apk/dev/debug/*.apk"` |
| `tasks.build` (hoặc `tasks.assemble`) / `tasks.unit_test` / `tasks.lint` / `tasks.e2e` | Lệnh mà các skill chạy thay cho `./gradlew assembleDebug` / `testDebugUnitTest` / linter; `tasks.e2e` chỉ dùng ở stack ngoài Android | `"./gradlew :mobile:assembleDevDebug"` |
| `secret_paths` | Guard, cộng thêm vào danh sách có sẵn. `name/` = thư mục đó ở bất kỳ đâu trong đường dẫn; còn lại là glob trên tên file | `["release_key/", "keyinfo.txt", "*.rtf"]` |
| `commit_policy` | Guard, rule luôn bật và các skill flow. `user` (mặc định, kể cả khi để trống): agent không bao giờ stage hay commit. `agent`: sau khi bạn duyệt một gate, agent stage các file đã báo cáo theo tên và chạy `git commit` thông thường; push, amend, merge, cherry-pick và revert vẫn cần bạn đồng ý | `"agent"` |

- Không có `apk_glob`, `--install` sẽ dừng khi có APK debug của nhiều variant, vì bản mới nhất có thể trỏ production.
- Guard hỏi lại trước khi agent sửa file này. Sửa bằng lệnh shell thì không phát hiện được.
- **`commit_policy`** là tùy chọn (`install.sh --commit-policy agent` ghi vào config mới). Với `agent`, hãy chạy lại `install.sh ... --register-hooks` sau khi đổi: script cài đặt khi đó bỏ `Bash(git commit *)` khỏi deny-list của Claude Code. Bản cài `--global` luôn giữ luật deny này, bạn phải tự gỡ. Agent chỉ commit sau gate bạn đã duyệt, không bao giờ push và không ghi attribution AI. Trên Cursor và Codex không có gì cưỡng chế điều này; ở đó nó chỉ là nội dung rule. Với `agent`, guard từ chối việc stage tất cả (`git commit -a`, `git add -A`, `-u`, `.`), và hỏi bạn trước `--no-verify`, `git -c core.hooksPath=...`, `git reset --soft|--mixed <ref>` và `git branch -D`. Dưới cả hai giá trị, lệnh shell ghi vào `.agentic/project.json` hoặc file cấu hình của agent (`sed -i`, `>`, `>>`, `tee`, `cp`, `mv`, `rm`) đều bị hỏi lại, nên agent không tự đổi được policy của mình; đọc các file đó thì không bị hỏi.
- `stack`, `tasks.build`, `tasks.e2e`, `domain_rules` và `targets` được mô tả ở §4.6. `tasks.assemble` vẫn được đọc như lệnh build.
- Skill được copy sẽ ghi đường dẫn script theo nơi cài (`.claude/skills/...`). Với `--symlink` tài liệu giữ đường dẫn của repo `skills/...`.

### 4.5. Ngữ cảnh dự án: file chỉ dẫn & memory bank (`/context-init`)

Mỗi phiên làm việc, agent bắt đầu mà không nhớ gì về dự án. `/context-init` ghi lại hiểu biết đó một lần, và rule luôn bật (§6) buộc mọi task sau này phải đọc nó.

| File | Nội dung | Giới hạn |
|---|---|---|
| `CLAUDE.md` / `AGENTS.md` / `GEMINI.md` | App là gì, ràng buộc cứng (mỗi luật kèm *why*), bố cục repo, kiến trúc, Definition of Done, các bẫy | Giữ ngắn; nạp ở mọi phiên |
| `memory-bank/projectbrief.md` | Phạm vi, mục tiêu, nguồn sự thật | ≤3 KB |
| `memory-bank/productContext.md` | Vì sao có dự án, nó phải hoạt động thế nào | ≤4 KB |
| `memory-bank/systemPatterns.md` | Kiến trúc, quyết định, pattern | ≤8 KB |
| `memory-bank/techContext.md` | Công nghệ, cách setup, ràng buộc | ≤4 KB |
| `memory-bank/activeContext.md` | Đang làm gì, thay đổi gần đây, câu hỏi còn mở | ≤6 KB |
| `memory-bank/progress.md` | Cái gì chạy được, còn lại gì, lỗi đã biết | ≤6 KB |

Sáu file cộng lại dưới 30 KB để luôn đọc được hết. Chúng ghi trạng thái hiện tại, không phải changelog.

Các lựa chọn thiết kế (đều giữ thay đổi trong phạm vi dự án):
- **Không ghi ra global.** Không thêm gì vào `~/.claude.json`, `~/.claude/settings.json`, `~/.claude/CLAUDE.md` hay gitignore global. "Giữ trên máy" chỉ dùng `.git/info/exclude` của chính repo này.
- **Không MCP server, không `curl | sh`.** Đọc code bằng Grep/Read; câu hỏi về đồ thị gọi hàm đi qua `cg.py` (§4.3).
- **Lệnh chỉ ghi ở một nơi.** File chỉ dẫn trỏ tới `tasks.*` trong `.agentic/project.json`, không chép lại.
- **Kiểm tra bằng máy.** `python3 skills/context-init/scripts/context.py check` báo lỗi khi thiếu file, vượt giới hạn, có thứ trông như credential (chỉ in tên khóa, không in giá trị), có đường dẫn home tuyệt đối, còn sót placeholder của template, hoặc có từ được truyền qua `--forbid`.
- **Backup không thể bị commit.** `context.py backup` chuyển file cũ vào `<git-dir>/agentic-backup/<timestamp>/`.
- **Giới hạn.** Phần quét secret là dò theo mẫu, không phải bằng chứng. Nội dung do agent viết từ code nó đã đọc, nên bạn cần đọc lại một lần; script không biết một câu có đúng hay không.

### 4.6. Stack khác ngoài Android (iOS, backend, web) và nhiều nền tảng trong một repo

Android là stack mà bộ công cụ này được xây cho, và là stack duy nhất có bộ chạy test trên thiết bị. Code iOS, backend và web dùng được những phần không phụ thuộc thiết bị Android:

| Phần | Android | iOS / backend / web |
|---|---|---|
| Rule luôn bật, guard (commit, secret, cấu hình agent, thay đổi toàn máy) | ✅ | ✅ |
| `plan-feature`, `plan-slicing`, `test-hunter`, `guard-blast`, `ship-mr`, `context-init` | ✅ | ✅ (ví dụ trong skill vẫn là Android) |
| `flow-task`, `flow-bug` | ✅ trên thiết bị | ✅ dùng `tasks.e2e` thay cho các bước trên thiết bị |
| `code-domain` | ✅ có tài liệu Kotlin | Quy trình áp dụng được; chưa có tài liệu riêng cho từng ngôn ngữ |
| `test-author`, `suite-runner.py`, `device.py` (Maestro, adb) | ✅ | ❌ không dùng |
| Bộ chạy trên iOS simulator (tương đương `suite-runner.py`) | — | ❌ chưa viết; iOS được chứng minh bằng `tasks.e2e` (ví dụ XCUITest qua `xcodebuild test`) |

Khai báo trong `.agentic/project.json` (`install.sh --stack ios|backend|web|other` ghi sẵn dòng đầu):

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

- **`stack`** cho `flow-task` / `flow-bug` biết dùng công cụ nào: `android` dùng bộ chạy trên thiết bị, mọi giá trị khác (`ios`, `backend`, `web`, `other`) dùng `tasks.*`. Để trống nghĩa là `android`.
- **`tasks.*`** được chạy qua một script duy nhất, bất kể công cụ build là gì (npm, pytest, go, mvn, gradle ...):
  ```bash
  python3 skills/test-runner/scripts/run-task.py build | unit_test | lint | e2e [--target <name>] [-- <tham số thêm>]
  ```
  Toàn bộ output ghi vào `.agentic/runs/<task>-<thời gian>.log`; agent chỉ thấy `PASS` / `FAIL` và 40 dòng cuối khi lỗi. Task để trống được báo là chưa cấu hình (mã thoát 2), không bao giờ tự đoán lệnh.
- **Lệnh đã cấu hình phải qua guard trước.** Nếu guard sẽ từ chối hoặc hỏi lại (commit, push, file secret), `run-task.py` không chạy lệnh đó (mã thoát 3).
- **`domain_rules`** giúp guard domain-purity dùng được cho mọi ngôn ngữ: lệnh ghi vào `path` mà import một module trong danh sách sẽ bị từ chối. Tên khớp nguyên module hoặc phần đầu trước dấu `.` hay `/` (`express` không khớp `express-validator`; `org.springframework` khớp `org.springframework.web`).
#### Nhiều nền tảng trong một repo (`targets`)

Một `stack` ở cấp cao nhất chỉ hợp với repo có một nền tảng. Khi repo chứa nhiều hơn (app Android, app iOS, web client, server), hãy khai báo từng cái trong `targets`. Khi đó stack được quyết định theo thư mục chứa file, nên bug web hay Go không còn bị đòi chứng minh bằng Maestro, còn thay đổi Android vẫn được chạy trên thiết bị:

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
python3 skills/test-runner/scripts/run-task.py targets                    # từng target, stack của nó và các file đã thay đổi thuộc về nó
python3 skills/test-runner/scripts/run-task.py targets web/src/cart.ts    # target nào sở hữu một file
python3 skills/test-runner/scripts/run-task.py unit_test --target web     # chạy lệnh của target đó bên trong web/
python3 skills/test-runner/scripts/run-task.py size                       # số file và số dòng thay đổi được tính vào giới hạn kích thước của flow
```

- **Một target** cần `name` (chữ, số, `_`, `.`, `-`) và `path` nằm trong project; `stack` mặc định lấy giá trị ở cấp cao nhất và `tasks` có cùng bốn khóa. Thư mục khớp sâu nhất sở hữu file, nên một target ở `"."` có thể nhận mọi file còn lại. Mục không dùng được sẽ bị bỏ qua và được `run-task.py targets` báo ra.
- **Lệnh của target chạy trong thư mục của target** và log là `.agentic/runs/<target>-<task>-<time>.log`. `--target` không bao giờ lấy lệnh từ `tasks` cấp cao nhất hay từ target khác: task để trống được báo là chưa cấu hình.
- **Không có `--target`** thì dùng `tasks` cấp cao nhất như trước, nên ở đó có thể đặt lệnh cho cả repo. Nếu task đó trống mà có targets, script liệt kê tên các target thay vì chạy gì đó.
- **`flow-task` / `flow-bug`** bắt đầu bằng `run-task.py targets`, ghi lại các target mà ticket đụng tới và áp dụng nhánh Android hoặc nhánh chung cho từng target. File không thuộc target nào sẽ được hỏi ở Gate 1.
- **Code dùng chung (`also_verify`).** Mỗi file chỉ thuộc một target, nhưng một module dùng chung (Kotlin Multiplatform `shared/`) chạy trên nhiều nền tảng. Khai `"also_verify": ["android", "ios"]` cho target đó. Khi nó sở hữu file thay đổi, `run-task.py targets` in thêm `also verify: android, ios` ở cuối dòng, và các skill flow sẽ chạy `build` và `unit_test` của những target đó rồi báo từng kết quả (task chưa cấu hình được báo là "not run"). Tên không phải target sẽ được báo ra.
- **File thay đổi cùng nhau (`size_groups`).** Mỗi ngôn ngữ một file chuỗi sẽ làm vượt giới hạn kích thước của `flow-task` và `flow-bug`. Khai glob ở cấp cao nhất, ví dụ `"size_groups": ["app/src/main/res/values*/strings.xml", "ios/*.lproj/Localizable.strings"]`. `run-task.py size` khi đó tính các file khớp cùng một glob là một file và chỉ tính số dòng thay đổi của file lớn nhất; `*` khớp cả qua thư mục. Danh sách file được phép (allowlist) vẫn liệt kê từng file.
- **Những gì vẫn ở cấp cao nhất:** `app_pkg`, `splash_activity` và `apk_glob` (bộ chạy trên thiết bị điều khiển một app Android cho mỗi repo; `apk_glob` và `.maestro/` tính từ thư mục gốc của repo), `secret_paths`, và `domain_rules` vốn đã theo từng thư mục.
- **Chưa bao phủ.** Chưa có bộ chạy simulator cho iOS và chưa có bộ chạy trình duyệt cho web: chúng được chứng minh bằng `tasks.e2e` của chính project. Việc chọn công cụ theo target do nội dung skill quy định, nên độ tin cậy phụ thuộc vào việc agent làm theo; bản thân `run-task.py` chỉ từ chối target hoặc task chưa cấu hình. Giả định mỗi repo có một app Android. Framework đa nền tảng (Flutter, React Native, KMP) chưa được thử: dùng `other` với lệnh riêng của chúng.

- **Giới hạn.** Việc nhận diện import dựa trên mẫu dòng (`import`, `from`, `using`, `use`, `#include`, `require(`, đường dẫn trong ngoặc kép đứng một mình như trong khối import của Go); một dòng chỉ chứa tên module trong ngoặc kép có thể bị bắt nhầm, và import động thì không thấy được. Các file như `application.yml` hay `appsettings.json` không bị coi là secret vì thường chỉ chứa cấu hình thông thường; hãy tự thêm vào `secret_paths`.

### 4.7. Agent khác (Cursor, Codex, ChatGPT) và không dùng agent

Skill và rule là Markdown thuần, còn mọi script đều là Python chỉ dùng thư viện chuẩn, nên phần lớn bộ công cụ chạy được với bất kỳ trợ lý nào. Guard là phần phụ thuộc vào agent: nó chỉ chạy trên hành động của agent khi agent gọi nó như một hook.

| Phần | Claude Code / Antigravity | Cursor | Codex CLI | ChatGPT (web) | Không dùng agent |
|---|---|---|---|---|---|
| Skill | ✅ `.claude/skills/`, `.agents/skills/` | ✅ `.cursor/skills/` | ✅ `.agents/skills/` | Dán nội dung `SKILL.md` vào chat | Đọc như checklist |
| Rule luôn bật | ✅ | ✅ `.cursor/rules/code-hygiene.mdc` (`alwaysApply: true`) | ✅ qua một khối trong `AGENTS.md` trỏ tới rule | Dán rule vào chat | — |
| Guard trên mỗi hành động của agent | ✅ (Claude Code: `--register-hooks`) | ❌ | ❌ | ❌ | — |
| Guard kiểm tra file lúc commit (`--git-hook`) | ✅ | ✅ | ✅ | ✅ | ✅ |
| Script (`suite-runner.py`, `run-task.py`, `validate-flow.py`, `context.py`, `cg.py`, `device.py`, `init_worktree.py`) | ✅ | ✅ | ✅ | Bạn tự chạy | Bạn tự chạy |

**Guard không cần agent.** `pre-tool-guard.py --check` áp dụng các luật về file của guard (file secret, `domain_rules` và import `android.*` trong `/domain/`, tên flow Maestro, chạm theo tọa độ, thiếu assertion) lên các file đã stage, in một dòng cho mỗi lỗi và thoát với mã 1 nếu tìm thấy lỗi. Nó không cần AI và không cần mạng:

```bash
python3 .agents/hooks/scripts/pre-tool-guard.py --check                  # các file đã stage
python3 .agents/hooks/scripts/pre-tool-guard.py --check app/domain/*.kt  # các file chỉ định, đọc từ đĩa (CI)
```
Script nằm trong thư mục của target bạn đã cài: `.agents/` (agy, codex), `.claude/` hoặc `.cursor/`. Mã thoát: 0 không có lỗi, 1 có lỗi, 2 không chỉ định file nào khi ở ngoài git repository. File được chỉ định được kiểm tra tương đối với gốc repository, nên `.agentic/project.json` có hiệu lực từ bất kỳ thư mục con nào.

`install.sh --project <dir> --git-hook` cài nó thành `.git/hooks/pre-commit`, nên mọi commit đều được kiểm tra, bất kể ai hay cái gì đã viết code. `git commit --no-verify` bỏ qua nó một lần. Một hook `pre-commit` đã có sẵn (Husky, framework pre-commit, hook của riêng bạn) được giữ nguyên, và trình cài in ra dòng cần thêm vào đó. Hook không được cài khi `--project` là thư mục con của repository (hãy chạy trình cài trên gốc repository) hoặc khi `core.hooksPath` trỏ ra ngoài repository (khi đó trình cài in ra dòng cần thêm vào chỗ đó). Guard hỏi xác nhận trước khi agent ghi hoặc xoá một git hook hay đổi `core.hooksPath`.

Cờ này cũng cài `.git/hooks/commit-msg`: hook xóa các dòng ghi công AI khỏi commit message rồi cho commit đi tiếp (cùng bộ mẫu với `[attribution-guard]`, §2). Nó chạy cho mọi commit, kể cả `git commit -F <file>` và commit do người hay agent không có guard tạo. Tự kiểm tra một message bằng `python3 .agents/hooks/scripts/pre-tool-guard.py --strip-attribution <file message>`. Hook `commit-msg` có sẵn được giữ nguyên và trình cài in ra dòng cần thêm; giới hạn về thư mục con và `core.hooksPath` giống như với `pre-commit`. Không có `python3` thì hook cảnh báo và commit đi qua không đổi. `git commit --no-verify` bỏ qua cả hai hook.

**Giới hạn.**
- Bước kiểm tra lúc commit chỉ áp dụng cho file. Các luật về lệnh (`git push`, `maestro test` thô, `curl | sh`, cài đặt khi có nhiều thiết bị) cần hook của agent, nên chỉ áp dụng trên Claude Code và Antigravity.
- Các câu hỏi mà guard đặt cho agent (sửa cấu hình agent, `.agentic/project.json`) bị bỏ qua lúc commit; chúng liên quan đến agent, không phải đến code.
- Codex đọc rule chỉ vì `AGENTS.md` bảo nó làm vậy; Cursor và Codex đều tự quyết định khi nào nạp một skill. Các skill dừng lại chờ bạn duyệt bằng `AskUserQuestion` hoặc mở phiên mới bằng `/clear` (tính năng của Claude Code) sẽ hỏi bằng văn bản thường ở đó; hãy mở chat mới ở chỗ skill ghi `/clear`.
- `token-usage.py` chỉ đọc transcript của Claude Code và Antigravity.

---

## 5. Cẩm Nang Tra Cứu Chi Tiết Cho 11 Kỹ Năng Cốt Lõi

### 5.1. `plan-feature` — Chuẩn Hóa Yêu Cầu & Kịch Bản User Story
- **Khi nào sử dụng:** Khi bắt đầu một tính năng mới từ file PRD thô, link thiết kế Figma, epic Jira hoặc yêu cầu sơ khai từ người dùng.
- **Lệnh kích hoạt / Cú pháp:**
  ```bash
  /plan-feature docs/prds/checkout-discount-prd.md
  # hoặc
  /plan-feature "Xây dựng tính năng đăng nhập sinh trắc học cho người dùng"
  ```
- **Đầu vào:** Văn bản mô tả yêu cầu, file tài liệu PRD (.md), hoặc prompt của người dùng.
- **Đầu ra:** Tạo hoặc cập nhật file sống `plans/<EPIC>/PLAN.md` chứa: tài liệu yêu cầu hợp nhất, các câu hỏi tự thân kèm mẫu tin nhắn Slack hỏi PM/BE, danh sách User Stories tập trung vào Anomaly Triangle, và bảng đánh giá rủi ro kỹ thuật.

---

### 5.2. `plan-slicing` — Quy Hoạch Cuốn Chiếu 3 Tầng (JIT) & Chẻ Lát Cắt Dọc
- **Khi nào sử dụng:** Khi cần chia nhỏ các User Stories của một Epic thành các lát cắt dọc độc lập ($\le 300$ dòng code/MR) mà không bắt AI phải quét và lập kế hoạch chi tiết cho toàn bộ Epic cùng lúc (tránh loãng ngữ cảnh và hallucination).
- **Lệnh kích hoạt / Cú pháp (3 Tầng Session Độc Lập — Lưu trạng thái vào File, `/clear` giữa mỗi tầng):**
  ```bash
  # Tầng 1 (Session của Lead): Chốt CONTRACT.md & bảng Slices Overview (NOT PLANNED), sau đó /clear
  /plan-slicing init ORDER-DISCOUNT

  # Tầng 2 (Fresh Session của Dev nhận slice-01): Chỉ chia khung Steps (step-01..step-05) cho đúng slice-01, sau đó /clear
  /plan-slicing plan slice-01

  # Tầng 3 (Mỗi Step 1 Fresh Session riêng): Tự quét code của riêng step-01, lên micro-plan, code, test & tạo MR, sau đó /clear
  /plan-slicing step slice-01 step-01
  ```
- **Đầu vào:** `plans/<EPIC>/PLAN.md`.
- **Đầu ra:** File hợp đồng `plans/<EPIC>/CONTRACT.md` (interface, mock DTOs) và danh sách các bước lát cắt trực tiếp trong `plans/<EPIC>/PLAN.md §4` (Kiến trúc 2-File tinh gọn).

---

### 5.3. `code-domain` — Bóc Tách Logic Nghiệp Vụ Sạch Khỏi Code Cũ
- **Khi nào sử dụng:** Khi tái cấu trúc các ViewModel, Activity hoặc Helper cũ dài hàng nghìn dòng, bóc tách toàn bộ business rules thành tầng Clean Architecture Pure Kotlin.
- **Lệnh kích hoạt / Cú pháp:**
  ```bash
  /code-domain app/src/main/java/com/app/user/UserViewModel.kt
  ```
- **Đầu vào:** File mã nguồn Kotlin chứa logic lẫn lộn với Android SDK.
- **Đầu ra:**
  - Tự động thẩm định độ phức tạp (khuyên bỏ qua nếu chỉ là CRUD đơn giản).
  - Xuất tài liệu đặc tả nghiệp vụ: `docs/domain/<feature_name>.md` và dừng ở cổng duyệt **Approval Gate**.
  - Sinh ra các UseCases (`ApplyDiscountUseCase.kt`), Entities và Sealed Errors thuần Kotlin, hoàn toàn không có `import android.*`.

---

### 5.4. `test-hunter` — Kỹ Sư Điều Tra Nguyên Nhân Gốc (Chỉ Đọc)
- **Khi nào sử dụng:** Khi phân tích ticket Jira, crash log, hoặc stack trace mà không muốn AI tự ý sửa code lung tung.
- **Lệnh kích hoạt / Cú pháp:**
  ```bash
  /test-hunter "APP-8092: Bị crash ANR khi người dùng bấm xác nhận đơn hàng không có sản phẩm"
  # hoặc
  /test-hunter crash-logs/anr-trace.txt
  ```
- **Đầu vào:** Mô tả lỗi, stack trace, hoặc file logcat.
- **Đầu ra:** Báo cáo `DIAGNOSIS` chỉ rõ cơ chế gây lỗi, điều kiện tái hiện và danh sách các file mã nguồn liên quan. **(Tuyệt đối không sửa một dòng code nào).**

---

### 5.5. `guard-blast` — Kiểm Soát Phạm Vi Ảnh Hưởng & Lập Ma Trận Test
- **Khi nào sử dụng:** Ngay sau bước chẩn đoán lỗi trong quy trình sửa bug, hoặc khi có thay đổi yêu cầu PRD giữa chừng.
- **Lệnh kích hoạt / Cú pháp:**
  ```bash
  # Chế độ 1: So sánh delta tài liệu yêu cầu PRD
  /guard-blast spec docs/prds/v1.md docs/prds/v2.md

  # Chế độ 2: Khoanh vùng phạm vi sửa bug & lập Allowlist
  /guard-blast plans/APP-8092/flow-bug.md
  ```
- **Đầu vào:** Báo cáo chẩn đoán từ `test-hunter` hoặc diff giữa 2 phiên bản PRD.
- **Đầu ra:** Thiết lập danh sách các file được phép sửa (**Allowlist**) và ma trận test hồi quy 3 cấp độ (`plans/<TICKET>/regression-plan.md`).

---

### 5.6. `test-author` — Tự Động Viết & Kiểm Tra Tĩnh Test Maestro YAML
- **Khi nào sử dụng:** Tạo kịch bản kiểm thử giao diện Maestro E2E chuẩn xác dựa trên tiêu chí nghiệm thu của User Story hoặc luồng tái hiện lỗi.
- **Lệnh kích hoạt / Cú pháp:**
  ```bash
  # Bước 1: Agent trích xuất AC từ PLAN.md hoặc flow-bug.md và tạo kịch bản Maestro YAML
  /test-author plans/APP-8092/flow-bug.md --domain 02-checkout

  # Bước 2: Kiểm tra tĩnh (chặn bấm tọa độ, thiếu assert, sai tên file)
  python3 skills/test-author/scripts/validate-flow.py .maestro/APP-8092/
  ```
- **Đầu vào:** Tiêu chí nghiệm thu (Given/When/Then) hoặc kịch bản tái hiện bug trong `PLAN.md` / `flow-bug.md`.
- **Đầu ra:** File test Maestro YAML hoàn chỉnh (ví dụ: `.maestro/APP-8092/02-checkout/ac-01-repro.yaml`) sử dụng selector accessibility ID/text bền vững.

---

### 5.7. `test-runner` — Bộ Chạy Test Tinh Gọn Trên Thiết Bị
- **Khi nào sử dụng:** Chạy một test tái hiện, test từng bước lát cắt, kiểm tra thông số Figma hoặc chạy toàn bộ bộ test hồi quy trên thiết bị Android/máy ảo.
- **Cách kích hoạt 1: Gọi trực tiếp trong Cửa sổ Chat của Agent (Slash Command & Ngôn ngữ tự nhiên):**
  - **Dùng Slash Command tường minh:**
    ```text
    # Chạy test cho 1 bước lát cắt trong cửa sổ streaming terminal riêng
    /test-runner .maestro/02-checkout/ -m step

    # Chạy tái hiện bug: chỉ các flow repro, dừng ở lỗi đầu tiên, terminal trực tiếp
    /test-runner plans/APP-8092/flow-bug.md -m repro

    # Chạy toàn bộ suite hồi quy có monitor ANSI trực tiếp
    /test-runner plans/APP-8092/flow-bug.md -m regression

    # Chạy smoke test ở chế độ headless (không mở terminal ngoài, in kết quả thẳng vào chat)
    /test-runner .maestro/ -m smoke --headless
    ```
  - **Dùng Ngôn ngữ tự nhiên:**
    - `"run regression"` hoặc `"chạy regression cho tôi"` $\to$ chạy mode regression
    - `"test APP-8092"` hoặc `"verify step-03"` $\to$ chạy mode step
    - `"repro bug APP-8092"` $\to$ chạy mode repro
    - `"chạy smoke test"` $\to$ chạy mode smoke
- **Cách kích hoạt 2: Chạy trực tiếp qua dòng lệnh CLI (Terminal / Shell / CI):**
  ```bash
  # Mode 'repro': chỉ các flow repro, dừng ở lỗi đầu tiên
  python3 skills/test-runner/scripts/suite-runner.py plans/APP-8092/flow-bug.md -m repro

  # Mode 'step': Chạy test cho 1 bước lát cắt trong cửa sổ terminal stream riêng biệt
  python3 skills/test-runner/scripts/suite-runner.py .maestro/02-checkout/ -m step

  # Mode 'regression': Chạy toàn bộ bộ test, tự reset trạng thái app, stream ANSI live và hỗ trợ resume
  python3 skills/test-runner/scripts/suite-runner.py plans/APP-8092/flow-bug.md -m regression

  # Mode 'smoke': Chạy nhanh các test gắn tag @smoke trước khi commit
  python3 skills/test-runner/scripts/suite-runner.py .maestro/ -m smoke

  # Cờ Headless: Tắt cửa sổ terminal ngoài, chạy thẳng trong shell (cho CI/CD hoặc background)
  python3 skills/test-runner/scripts/suite-runner.py .maestro/ -m regression --headless

  # Tách bước Build & Install khi chạy song song 2 Agent (Cô lập cài đặt theo Mutex Lock)
  # Bước 1: Build APK (không đụng tới emulator)
  ./gradlew assembleDebug      # hoặc `tasks.assemble` trong .agentic/project.json nếu đã khai báo

  # Bước 2: Tự chiếm emulator rảnh, cài APK độc quyền bằng ANDROID_SERIAL và chạy test
  python3 skills/test-runner/scripts/suite-runner.py .maestro/02-checkout/ -m step --install
  ```
- **Đầu vào:** Thư mục chứa kịch bản Maestro, file YAML đơn lẻ hoặc file trạng thái markdown chứa ma trận test.
- **Đầu ra:** Cửa sổ Terminal stream ANSI trực tiếp, `progress.log`, thư mục báo cáo lỗi `issues/`, và thống kê token sử dụng.

---

### 5.8. `flow-bug` — Nhạc Trưởng Tự Động Hóa Toàn Diện Vòng Đời Bug
- **Khi nào sử dụng:** Khi muốn xử lý trọn gói 1 bug từ Jira chỉ bằng 1 câu lệnh duy nhất (Hiểu $\to$ Sửa $\to$ Chứng minh $\to$ Báo cáo; bạn tự commit).
- **Lệnh kích hoạt / Cú pháp:**
  ```bash
  # Bắt đầu xử lý lỗi
  /flow-bug APP-8092

  # Tiếp tục phiên làm việc dở dang
  /flow-bug resume APP-8092
  ```
- **Đầu vào:** Mã ticket Jira hoặc tiêu đề lỗi.
- **Đầu ra:** File theo dõi trạng thái `plans/<TICKET>/flow-bug.md`, bản vá code đã được kiểm chứng trên thiết bị, và branch git sẵn sàng merge.

---

### 5.9. `flow-task` — Nhạc Trưởng Tự Động Hóa Toàn Diện Task Tính Năng Lẻ
- **Khi nào sử dụng:** Khi được giao 1 task tính năng hoặc cải tiến độc lập giữa sprint mà không có sẵn `CONTRACT.md` (Hiểu $\to$ Build $\to$ Chứng minh $\to$ Báo cáo; bạn tự commit).
- **Lệnh kích hoạt / Cú pháp:**
  ```bash
  # Bắt đầu xử lý task lẻ
  /flow-task APP-105 "Thêm bottom sheet chọn voucher"

  # Tiếp tục phiên làm việc dở dang
  /flow-task resume APP-105
  ```
- **Đầu vào:** Mã ticket và mô tả ngắn gọn yêu cầu.
- **Đầu ra:** File theo dõi trạng thái tinh gọn `plans/<TICKET>/flow-task.md`, code tính năng kèm kịch bản test trên emulator, và branch git sẵn sàng merge.

---

### 5.10. `ship-mr` — Kiểm Toán Diff & Soạn Thảo Merge Request Kèm Bằng Chứng
- **Khi nào sử dụng:** Sau khi hoàn thành code và test, cần kiểm toán lại diff và viết nội dung PR chỉn chu.
- **Lệnh kích hoạt / Cú pháp:**
  ```bash
  /ship-mr
  ```
- **Đầu vào:** Git diff đã staged và file log kết quả test.
- **Đầu ra:** Thông điệp commit đề xuất chuẩn Conventional Commit (bạn tự chạy commit) và nội dung mô tả Merge Request định dạng Markdown có đính kèm đầy đủ bằng chứng test thực tế.

---

### 5.11. `context-init` — File Chỉ Dẫn & Memory Bank
- **Khi nào sử dụng:** Khi đưa một dự án vào dùng bộ công cụ, khi file chỉ dẫn chưa có hoặc đã cũ, hoặc khi cần làm mới memory bank.
- **Lệnh kích hoạt / Cú pháp:**
  ```bash
  /context-init            # lần đầu: hỏi một lượt rồi viết cả hai
  /context-init update     # "update memory bank": rà cả 6 file theo code hiện tại
  python3 skills/context-init/scripts/context.py check [--forbid <từ>]
  python3 skills/context-init/scripts/context.py exclude     # giữ file trên máy (.git/info/exclude)
  ```
- **Đầu vào:** Codebase, `.agentic/project.json`, và câu trả lời của bạn về mục tiêu sản phẩm, các quyết định đang có hiệu lực.
- **Đầu ra:** `CLAUDE.md` (hoặc `AGENTS.md` / `GEMINI.md`), `memory-bank/*.md` (6 file), và báo cáo `PASS` / `FAIL`. Không sửa code sản phẩm.

---

## 6. Chạy Song Song 2 Agent Trên Cùng 1 Máy Mac Với 2 Emulator (Parallel Agent Isolation)

Khi chạy 2 AI Agent độc lập cùng lúc trên 1 máy Mac (ví dụ: Agent A sửa bug `PAY-101` trên `emulator-5554`, Agent B triển khai tính năng `PROJ-202` trên `emulator-5556`), 3 vấn đề chí tử sẽ xảy ra nếu không có cơ chế cô lập:
1. **Xung đột ghi đè APK (APK Cross-Deployment Collision):** Lệnh `./gradlew installDebug` mặc định sẽ bắn APK đè lên **tất cả emulator đang bật**, làm hỏng môi trường test của Agent bên cạnh.
2. **Tràn RAM máy Mac (OOM Freeze):** Cả 2 Agent cùng gọi Gradle song song với số workers mặc định (thường bằng số core CPU, e.g. 10 workers $\times$ 2 = 20 Gradle workers) sẽ ngốn sạch 32GB/64GB RAM khiến macOS bị đứng hình (freeze).
3. **Mất config sống còn khi dùng Git Worktree:** `git worktree add` chỉ checkout code được track; các file `.gitignore` sống còn (`local.properties`, `keystore.properties`, `google-services.json`, `.agents/`, `.claude/`) bị bỏ rơi khiến Gradle build lỗi thiếu SDK và Agent mất toàn bộ bộ skill/hook.

`agentic-sdlc` giải quyết triệt để bài toán này bằng **Bộ ba cơ chế cô lập tự động (0-Token Isolation Trinity)**:

### 🛡️ 1. Script Khởi Tạo Worktree Chuẩn Android (`scripts/init-worktree.sh` — 0-Token)
Tự động dựng workspace độc lập cho từng ticket mà không tốn bất kỳ 1 token LLM nào:
```bash
./scripts/init-worktree.sh PAY-101
# hoặc chỉ định branch riêng:
./scripts/init-worktree.sh PAY-101 -b feature/pay-checkout
```
`init-worktree.sh` chạy `init_worktree.py` (Python 3.9+); cũng nhận `--from <ref>` (hoặc `--from-ref`), `--workers <N>` và `--dir <path>`, và `-h` liệt kê các tùy chọn này.
- **Tự động tạo:** Thư mục `.worktrees/<TICKET>`, và thêm `.worktrees/` vào `info/exclude` của repository nếu nó chưa được ignore. Không file đã track nào bị sửa. Chạy được từ checkout chính, một linked worktree, một submodule và một repository dùng `--separate-git-dir`.
- **Worktree mới bắt đầu sạch:** mỗi symlink nó tạo và file `gradle.properties` do nó tạo ra đều được thêm vào `info/exclude` (dạng `/memory-bank`, `/.claude`, ...). File này dùng chung cho mọi worktree, nên một thư mục `.claude/` hay `.cursor/` chưa track và chưa ignore trong checkout chính cũng biến mất khỏi `git status`; muốn commit thư mục như vậy, dùng `git add -f`.
- **Giữ nguyên file đã track:** file hoặc thư mục git đang track (ví dụ `google-services.json` đã commit) được giữ lại, không bị thay bằng symlink. `gradle.properties` đã track cũng không bị sửa; khi đó hãy truyền `--max-workers=2` cho `./gradlew`.
- **Tự động Symlink các file Android & Agent sống còn:**
  - `local.properties` (chứa `sdk.dir` bắt buộc cho Gradle).
  - `keystore.properties`, `secrets.properties` (cấu hình ký app).
  - `google-services.json` (ở root và toàn bộ các sub-modules).
  - `.agents/`, `.claude/` và `.cursor/` (đồng bộ toàn bộ 11 Skills, Rules và Pre-tool Guard Hook sang worktree), cùng `.agentic/`, và file chỉ dẫn lẫn `memory-bank/` nếu chúng chỉ nằm trên máy (chưa track).
- **Giới hạn RAM máy Mac:** Tự động tiêm `org.gradle.workers.max=2` vào `gradle.properties` của worktree để hạn chế tối đa tài nguyên, đảm bảo 2 Gradle daemon chạy song song mượt mà.

### 🔒 2. Tách Bước Build & Install Theo Device Mutex Lock (`suite-runner.py --install`)
Thay vì để Agent gõ lệnh install bừa bãi:
- **Bước Build (Không đụng thiết bị):** `./gradlew assembleDebug`, hoặc `tasks.assemble` trong `.agentic/project.json` (chỉ tạo file APK). Dự án nhiều flavor cần khai báo `apk_glob` để `--install` chọn đúng variant.
- **Bước Install Độc Quyền:** Chạy `suite-runner.py` với cờ `--install`:
  ```bash
  python3 skills/test-runner/scripts/suite-runner.py .maestro/PAY-101/ -m step --install
  ```
  `suite-runner.py` tự động:
  1. Kiểm tra các emulator đang bật và **chiếm Mutex Lock (`<tmp>/android_device_locks_<uid>/<id>.lock`, riêng theo user)** trên **emulator** đang rảnh (không bao giờ tự chọn điện thoại thật — phải truyền `--device <serial>` tường minh).
  2. Gán biến môi trường `ANDROID_SERIAL=<locked_device_id>`.
  3. Cài APK độc quyền vào đúng emulator đó (`adb -s <locked_device_id> install -r -t [-d chỉ trên emulator] ...`).
  4. Chạy bộ test Maestro trên đúng emulator đó mà không chạm tới emulator của Agent kia.

### ⚡ 3. Chốt Chặn Cơ Học Chống Bắn Đè APK (`pre-tool-guard.py`)
Nếu bất kỳ Agent nào vi phạm và gõ lệnh dạng `./gradlew ... install...` khi máy đang bật $\ge 2$ emulator mà không gắn `ANDROID_SERIAL`:
- Hook cơ học `pre-tool-guard.py` lập tức **chặn đứng (`deny`) trước khi lệnh kịp chạy**.
- Trả về thông báo hướng dẫn Agent chuyển sang quy trình chuẩn: `./gradlew assembleDebug` kết hợp `suite-runner.py --install`.

---

## 7. Cấu Trúc Thư Mục Repository

```text
agentic-sdlc/
├── OVERVIEW.md                   # Case study kiến trúc & nguồn gốc ra đời (Tiếng Anh)
├── OVERVIEW_VI.md                # Case study kiến trúc & nguồn gốc ra đời (Tiếng Việt)
├── OVERVIEW_ZH.md / OVERVIEW_JA.md / OVERVIEW_KO.md / OVERVIEW_FR.md / OVERVIEW_DE.md  # Case study kiến trúc (Tiếng Trung, Nhật, Hàn, Pháp, Đức)
├── README.md                     # Hướng dẫn sử dụng & 3 chuỗi kết hợp (Tiếng Anh)
├── README_VI.md                  # Hướng dẫn sử dụng & 3 chuỗi kết hợp (Tiếng Việt)
├── README_ZH.md / README_JA.md / README_KO.md / README_FR.md / README_DE.md  # Hướng dẫn sử dụng (Tiếng Trung, Nhật, Hàn, Pháp, Đức)
├── install.sh                    # Script cài đặt 1 chạm cho Antigravity, Claude Code, Cursor & Codex
├── scripts/
│   ├── init-worktree.sh          # Chạy init_worktree.py (giữ lại cho lệnh cũ)
│   ├── init_worktree.py          # Bản Python cross-platform của bộ khởi tạo worktree
│   └── register-claude-hooks.py  # Merge hook guard + deny-list secret vào settings.json của Claude Code (idempotent, có backup)
├── tests/
│   ├── test_pre_tool_guard.py    # Unit test cho guard hook và bộ merge settings (python3 -m unittest discover tests)
│   ├── test_codegraph.py         # Unit test cho wrapper CodeGraph và luật guard
│   ├── test_commit_policy.py     # Unit test cho chính sách không tự commit / không ghi attribution
│   ├── test_project_config.py    # Unit test cho .agentic/project.json, đường dẫn sau khi cài và bộ khởi tạo worktree
│   ├── test_context.py           # Unit test cho bộ kiểm tra ngữ cảnh và hai guard agent-config / global-change
│   ├── test_stacks.py            # Unit test cho stack ngoài Android: secret, domain_rules, run-task.py
│   ├── test_no_agent.py          # Unit test cho pre-tool-guard.py --check, pre-commit hook và các target Cursor / Codex
│   ├── test_guard_fixes.py       # Báo nhầm và lỗ hổng của guard, payload bất thường, bộ merge settings
│   ├── test_install_fixes.py     # Giới hạn --git-hook của trình cài, đường dẫn global, bộ khởi tạo worktree
│   └── test_script_fixes.py      # Device lock, ngắt giữa chừng, resume, che dữ liệu nhạy cảm (suite-runner), run-task, context, validate-flow
├── hooks/
│   ├── hooks.json                # Cấu hình PreToolUse hook cho Antigravity
│   ├── claude-settings.snippet.json  # Cùng hook + deny-list theo schema settings.json của Claude Code
│   └── scripts/
│       └── pre-tool-guard.py     # Chốt chặn cơ học, dưới 0.1 s (Domain purity, Maestro YAML, CLI & Multi-device safety); --check chạy các luật về file mà không cần agent
├── templates/
│   └── project.example.json      # Mẫu khởi đầu cho .agentic/project.json
├── rules/
│   └── code-hygiene.md           # Quy tắc nền luôn bật: Nghĩ trước + Lean SOLID + Why-only Docs + YAGNI + secret, quyền commit, bộ nhớ dự án
└── skills/
    ├── plan-feature/             # Chuẩn hóa PRD thành Plan tinh gọn
    ├── plan-slicing/             # Chẻ nhỏ Epic thành các lát cắt dọc song song
    ├── code-domain/              # Bóc tách logic Clean Architecture
    ├── test-hunter/              # Chuyên gia điều tra root cause (chỉ đọc)
    ├── guard-blast/              # Phân tích blast radius & bảo vệ regression
    │   └── scripts/cg.py         # Wrapper CodeGraph (chỉ in tên và số dòng)
    ├── test-author/              # Bộ tạo & kiểm tra tĩnh kịch bản test Maestro YAML
    ├── test-runner/              # Bộ chạy test trên thiết bị & stream terminal
    │   └── scripts/run-task.py   # Chạy tasks.build / unit_test / lint / e2e cho mọi stack, output lưu vào log
    ├── flow-bug/                 # Nhạc trưởng điều phối sửa bug khép kín
    ├── flow-task/                # Nhạc trưởng điều phối task tính năng lẻ (không cần CONTRACT.md)
    ├── ship-mr/                  # Kiểm toán diff & viết mô tả Merge Request
    └── context-init/             # Viết file chỉ dẫn & memory bank
        └── scripts/context.py    # check / exclude / backup (chỉ ghi trong dự án)
```
