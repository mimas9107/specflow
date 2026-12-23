---
name: "quickstart.md"
description: "SpecFlow 快速上手指南：使用 Claude Code、Antigravity / agy 與 OpenCode CLI 執行三階段規格前置工作流"
created_date: "2026/12/17"
modified_date: "2026/12/17"
project_version: "0.1.3"
document_version: "0.1.3"
---

# SpecFlow 快速上手指南（Quickstart）

你只需要像與資深工程師討論設計一樣跟 AI 對話——AI 會在每一塊提供**白話動機、方案優缺點分析與完整內容預覽**，等你看得清楚、點頭確認後才寫入 MCP 並前進下一步。

---

## 一、Skill 與 MCP 各自負責什麼？

| 元件 | 角色 | 幫你做什麼 |
| --- | --- | --- |
| **Skill（`spec-driven-workflow`）** | 資深導師與共編教練 | 採用「可見式逐塊共編」，每塊提供分析建議、反例追問與完整內容預覽，確認才前進、禁止黑箱代填。 |
| **MCP（`specflow`）** | 確定性引擎與資料庫 | 將規格進度存於 `~/.specflow/specflow.sqlite3`，提供 JSON 欄位展開、流程圖同步、細項品質檢查、版本凍結與驗收追蹤。 |

---

## 二、日常開發 4 步驟實戰（附可直接貼上的 Prompt）

### Step 1｜Stage 1：可見式逐塊共編產出 `INIT.md`

在 **Claude Code、Antigravity / `agy`、OpenCode CLI 任一套工具**中輸入：

- **四塊共編（預設，平衡速度與細緻）**：
  > 「請啟用 `spec-driven-workflow` 與 `specflow` MCP，幫我建立新專案 `<專案代號，例如 lunch-order>`（模板選 `fullstack_service`），用 `grouped` 四塊共編帶我跑 Stage 1，每一塊都要給分析建議並攤開內容確認。」
- **逐章教學（新手最推薦，1 章 1 步慢慢看懂）**：
  > 「請啟用 `spec-driven-workflow` 與 `specflow` MCP，幫我開新專案 `lunch-order`，用 `chapter` 逐章教學模式帶我一章一章寫 `INIT.md`。」

共編的 4 個停靠點（每塊都會先給分析建議＋完整攤開內容，等你點頭才寫入 MCP）：
1. **Checkpoint 1（Ch1）**：使用對象、任務、包含與**明確不做**邊界
2. **Checkpoint 2（Ch2 + Ch3 + 可選 `db_schema`）**：API 拆合權衡、失敗狀態碼格式、資料區 JSON 與自動展開欄位表
3. **Checkpoint 3（Ch4 + Ch5 + Ch6 + Ch7）**：責任分工、正反向操作規則＋Mermaid 流程圖、例外矩陣、載入與防競態
4. **Checkpoint 4（Ch8 + Ch9 + 擴充模組）**：正向／邊界／例外測案、技術棧、啟動方式與待確認事項

全部確認後，AI 會跑 `spec_validate` 解說每條檢查結果，**經你明確同意後**才凍結初稿 **`INIT.md`（`v0.1.0`）**。

---

### Step 2｜Stage 2：AI 語意清洗討論 → 產出正式 `SPEC.md`

> [!IMPORTANT]
> `INIT.md` 是初稿，不應直接丟去寫程式。請務必先走一次 Stage 2 清洗審查。

你可以在**同一個對話**繼續，或**換另一套 AI 工具接手**：

> 「請透過 `specflow` 讀取專案 `lunch-order` 的草稿，依 Stage 2 八點清洗清單檢查跨章矛盾、型別、邊界條件與未決事項，列成選項跟我確認。」

此階段重點檢查 8 項常見陷阱：
1. Ch4 介面風格是否與 Ch9 技術棧一致（避免選原生 JS 卻寫 Vue `v-model`）
2. 名詞是否統一（避免「重試／重新載入／重新整理」混用）與按鈕狀態機
3. API 失敗 JSON 格式、HTTP 狀態碼與前端逾時判定
4. 可空型別修正（將自動推導的 `null` 改為如 `string | null`）
5. 輸入正規化（`trim`、大小寫、IME 組字期間、避免誤用 `maxlength`）
6. 狀態機盲點（選回空值、重複選同值、系統回填不觸發事件迴圈、首次失敗 vs 更新失敗、清單重載後重比對）
7. 部署架構（`architecture_deploy`）、資料庫（`db_schema`）與除錯模擬開關（`testing_debug_strategy`）
8. 收斂並清零 `open_questions`，產出附帶「**附錄：與 INIT.md 的差異**」之正式 **`SPEC.md`（`v0.2.0`）**

確認後請 AI 將凍結的 `SPEC.md` 寫入目標開發目錄（例如 `./SPEC.md`）。

---

### Step 3｜依據 `SPEC.md` 實作程式碼

將正式凍結的 `SPEC.md` 交給任何 AI Agent 進行開發，要求其嚴格依規格的範圍、API 契約、狀態規則與交付清單實作。

---

### Step 4｜Stage 3：實作後驗收 → 產出 `TEST-YYYYMMDD.md`

程式碼完成後，請 AI 走驗收閉環：

> 「程式寫好了，請用 `specflow` 取出 `lunch-order` 最新正式版的驗收清單，協助我執行測試並回寫各題通過／失敗與證據，最後匯出到 `reports/TEST-YYYYMMDD.md`。」

- 未執行的項目會保持 `not-run`，不會虛報通過。
- 若驗收過程發現規格本身的盲點，請 AI **先修訂規格並升版（如 `0.2.0` → `0.2.1`）**，再修正程式重跑回歸，保持規格與程式碼雙向一致。

---

## 三、模板選擇與帳戶隔離速查

| 使用情境 | 建議指令關鍵字 | 說明 |
| --- | --- | --- |
| 小工具／探索階段 | `template="blank"` | 核心九章，隨時可用 `spec_toggle_module` 加掛模組 |
| 前端互動組件 + API | `template="web_component"` | 核心九章 + `testing_debug_strategy` |
| 前後端分離完整服務 | `template="fullstack_service"` | 核心九章 + `db_schema` + `architecture_deploy` + `testing_debug_strategy` |
| 純後端 API / MCP / CLI | `template="backend_api"` | 核心九章 + `db_schema` + `architecture_deploy` + `nfr_security` |
| 隔離工作與個人專案 | `profile="work"`（預設 `default`） | 不同 Profile 之間的專案、草稿與版本完全隔離 |

---

## 四、跨工具接力與本機 CLI 指令

### 1. 三套工具共用同一顆資料庫（`~/.specflow/specflow.sqlite3`）

Claude Code、Antigravity / `agy`、OpenCode CLI 皆指向同一份 SQLite（WAL 模式）：
- 例如先在 Antigravity 完成 Stage 1 `INIT.md`，之後在終端機開 `claude` 或 `opencode` 說：
  > 「請用 `specflow` 列出專案並讀取 `lunch-order` 的目前狀態，接著進入 Stage 2。」

### 2. 不開 AI 也能用終端機檢視與匯出

```bash
# 列出預設帳戶的所有專案
uv run --directory ~/projects/specflow specflow-cli --db ~/.specflow/specflow.sqlite3 list-projects

# 查詢特定專案的九章與模組完成度
uv run --directory ~/projects/specflow specflow-cli --db ~/.specflow/specflow.sqlite3 status --project lunch-order

# 將已凍結版本匯出為 Markdown 檔案（例：v1 為 INIT.md、v2 為 SPEC.md）
uv run --directory ~/projects/specflow specflow-cli --db ~/.specflow/specflow.sqlite3 export-version --project lunch-order --version 1 --out ./INIT.md
uv run --directory ~/projects/specflow specflow-cli --db ~/.specflow/specflow.sqlite3 export-version --project lunch-order --version 2 --out ./SPEC.md

# 永久刪除專案及其所有規格與版本（無法復原，請先備份資料庫；不會刪除實作目錄）
uv run --directory ~/projects/specflow specflow-cli --db ~/.specflow/specflow.sqlite3 delete-project --project lunch-order --confirm lunch-order
```

---

## 五、驗證三套工具是否成功掛載

- **Claude Code**：終端機執行 `claude mcp list`，確認清單內有 `specflow`；對話中可直接觸發 `spec-driven-workflow`。
- **Antigravity IDE / `agy` CLI**：開啟 MCP Servers 檢視（或直接請 Agent 呼叫 `specflow.project_list`），確認已連線。
- **OpenCode CLI**：執行 `opencode`，於對話中確認可列舉 `specflow` MCP 工具與 `spec-driven-workflow` Skill。
- **本機完整回歸測試**：
  ```bash
  cd ~/projects/specflow
  uv run pytest -v
  uv run --no-sync python examples/demo_e2e_mcp.py
  ```
