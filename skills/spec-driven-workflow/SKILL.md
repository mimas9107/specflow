---
name: spec-driven-workflow
description: >-
  Guides structured software specification authoring before coding through a
  visible mentor co-authoring three-stage loop: Stage 1 structured draft
  (INIT.md across 9 core chapters plus optional modules with step-by-step
  analysis and options), Stage 2 semantic refinement and ambiguity resolution
  into an implementation-ready SPEC.md, and Stage 3 post-implementation
  acceptance verification (TEST-YYYYMMDD.md). Activate when the user wants to
  design a new feature, write a software spec, refine a draft/INIT.md into a
  SPEC.md, or run spec-based acceptance verification.
---

# Spec-Driven Workflow（可見式逐塊共編・三階段規格前置工作流）

本 Skill 定位為**「資深工程師導師 × 確定性規格工作台」**，將軟體開發前置作業化為三個透明階段：**初稿共編（`INIT.md`）→ AI 清洗討論（`SPEC.md`）→ 實作後驗收（`TEST-YYYYMMDD.md`）**。

> 核心原則：
> 1. **省打字、不省思考**：AI 負責分析、給選項與代寫結構化草稿，但**絕不把 9 章當黑箱一次靜默填完**。
> 2. **Show Before Write & Ask Before Freeze**：每一塊寫入前後都必須把實際內容攤開給使用者看清楚；**未經使用者確認，禁止自動凍結 `INIT.md` 或 `SPEC.md`**。
> 3. **未經 Stage 2 語意清洗與人類決策確認的 `INIT.md`，不得直接當作最終實作規格。** 所有推測項目都必須顯式標註為「待確認假設」，禁止靜默腦補。

---

## 執行模式偵測與工具護欄

1. **優先使用 SpecFlow MCP 模式**：若目前工具清單包含 `specflow` MCP 工具（含 `profile_list`、`project_list`、`project_update`、`spec_list`、`spec_create`、`spec_update_chapter`、`spec_validate`、`spec_freeze_init`、`spec_freeze_spec`、`spec_list_versions`、`spec_get_version`、`spec_acceptance_list`、`spec_export_test_report` 等），**所有讀取、編修、版本查詢、Markdown 取檔與驗收記錄皆須透過 MCP 執行**，確保結構確定性與可追溯性。
2. **禁止繞道紅線（強制）**：
   - **嚴禁**使用 `sqlite3` 指令、`python -c` 或自寫腳本直接讀寫 `~/.specflow/specflow.sqlite3` 繞過 MCP / Service 介面。
   - 若某項操作在 MCP 工具清單中找不到對應 Tool，次選僅能使用正規 `specflow-cli`；若兩者皆缺口，必須**立即停止並向使用者回報工具缺口**，不得自行繞道存取底層資料庫。
3. **目錄邊界紅線（Scoped Workspace Rule，強制）**：
   - 檔案搜尋與程式碼檢查**僅限**於 `project.workspacePath` 或使用者當下所在的工作目錄之內。
   - **嚴禁往上層目錄（如 `~/projects`、`$HOME`）跨專案廣搜**以猜測實作位置；若找不到對應實作程式碼或目錄為空，**必須立即停止並詢問使用者**。
4. **階段銜接判定（當使用者僅喚起 Skill 未指定階段時）**：
   - 若 `SPEC.md` 已凍結（`stage == "frozen"`），先檢查 `workspacePath` 與當前工作目錄是否有對應程式碼：**若目錄為空或尚未實作，應優先建議「匯出 `SPEC.md`（並以 `project_update` 綁定 `workspace_path`）開始實作」**，不要誤建議直接跳進 Stage 3 驗收。
5. **互動選單優先（強制）**：
   - 開場確認（專案、共編節奏）、方案選擇、寫入前確認與凍結確認，只要環境提供互動提問工具（例如 Claude Code 的 `AskUserQuestion`），就**必須用該工具讓使用者點選**，不得只在文字中列出選項要使用者打字回覆。無此類工具時，改用編號文字選項並停下等待回覆。
   - 先以文字完整攤開分析與擬寫內容，再開啟選單；每題須能獨立讀懂，推薦選項放第一個並標註「（建議）」，每個選項附一句取捨說明。題數或選項數超過工具上限時分批詢問。
   - 使用者僅喚起 Skill 而未指明專案時，**即使發現未完成的草稿，也必須先問要接續該草稿、開新專案或處理其他專案**，不得自行假設。
6. **純檔案降級模式（Standalone）**：僅在環境未掛載 `specflow` MCP 時，依本 Skill 的三階段流程與 `references/` 清單，直接於目標專案撰寫與修訂 `INIT.md`、`SPEC.md` 與 `reports/TEST-YYYYMMDD.md`。

---

## Stage 1：可見式逐塊共編（產出 `INIT.md`）

目標：陪使用者一邊看懂每章背後的工程思維、一邊完成結構完整的初稿，讓新手也能快速上手而不迷路。

- 完整 4 停靠點導師劇本與反例追問庫請讀取：[Stage 1 可見式逐塊共編指南](./references/stage1_interview_guide.md)

### 共編節奏選擇（開始前先確認）
1. **`grouped` 四塊共編（預設）**：分 4 個檢查點推進——`Checkpoint 1 (Ch1)` → `Checkpoint 2 (Ch2+Ch3)` → `Checkpoint 3 (Ch4–Ch7)` → `Checkpoint 4 (Ch8+Ch9+模組)`。
2. **`chapter` 逐章教學（新手深度學習推薦）**：一次只做 1 章（對應課程 9 章節奏），每章完整解說、討論、檢視後再進下一章。
3. **`quick` 快速草擬**：**僅在使用者明確要求**「先一口氣幫我草擬整份再一起看」時才啟用。

### 每個停靠點的「導師式 4 步互動節奏」（強制）
在每一個 Checkpoint（或每一章）都必須依序做到：
1. **白話說明「這塊為什麼重要」**：用 1–2 句說清楚沒想清楚以後寫程式會踩什麼坑。
2. **提出「帶理由的分析與選項建議」**：不丟空白問題讓使用者發呆，而是針對當前專案給出 2–3 個具體方案、優缺點權衡與推薦理由，並依情境補上關鍵反例追問。
3. **可見式攤開「即將寫入的完整內容」**：在寫入 MCP 或進入下一步前，**把該塊實際內容（JSON、欄位表、規則表、例外表、測案表、Mermaid）完整呈現給使用者檢視**，清楚標註哪些條目是 AI 主動補充的建議與理由。
4. **確認後才寫入並前進**：收到使用者確認或微調後，再呼叫 `spec_update_chapter` / `spec_derive_area_fields` / `spec_sync_flow` / `spec_update_module` 存入 MCP，絕不在背景靜默跳過多章。

### Stage 1 結尾：第 10 項閘門與「確認後凍結」
- 呼叫 `spec_validate`，**逐條向使用者解釋回傳的 `errors` 與 `warnings`**（包含 `API_FAILURE_CONTRACT_VAGUE`、`OUTPUT_FIELD_ALIGNMENT`、`INTERACTION_BOUNDARY_THIN`、`NULLABLE_TYPE_REVIEW` 等細項建議）。
- 確認 `errors` 歸零並**獲得使用者明確回覆同意後**，才呼叫 `spec_freeze_init` 凍結 `INIT.md`（若使用者希望同步看檔案，可一併寫出或匯出 `INIT.md`）。

---

## Stage 2：AI 清洗審查與討論（`INIT.md` → `SPEC.md`）

目標：消除 `INIT.md` 中的跨章節矛盾、名詞混用、型別偏差與隱性狀態盲點，經人類拍板後凍結為可直接交付開發的 `SPEC.md`。

- 完整 8 項審查清單請讀取：[Stage 2 語意清洗審查清單](./references/stage2_refinement_checklist.md)

### 標準步驟
1. **讀取現況**：呼叫 `spec_get_draft` 與 `spec_validate`（檢視全部 `warnings`），或讀取目標專案既有 `INIT.md`。
2. **逐項執行 8 點語意審查**：對照審查清單產出「**發現問題、工程風險分析與建議修訂表**」，將需要使用者拍板的決策整理成附推薦理由的簡明選項。
3. **等待使用者確認後才更新**：確認決策後，逐章更新草稿、補齊可選擴充模組（如 `architecture_deploy`、`db_schema`、`testing_debug_strategy`），清空已結案的 `open_questions`，並把修改後的關鍵段落呈現給使用者核對。
4. **確認後凍結正式 `SPEC.md` 並交接實作**：
   - 再次呼叫 `spec_validate` 確認 `ok_for_spec == true` 且無遺漏警告。
   - 先把 `diff_summary`（`[{item, init, spec}]`）給使用者過目確認，再呼叫 `spec_freeze_spec` 凍結正式版本，輸出包含「**附錄：與 INIT.md 的差異**」之 `SPEC.md`。
   - 確認目標實作目錄並呼叫 `project_update` 綁定 `workspace_path`（同步寫出 `SPEC.md` 供實作階段使用）。

---

## Stage 3：實作後驗收閉環（`TEST-YYYYMMDD.md`）

目標：依凍結版本 `SPEC.md` 的 Ch8 測案逐條驗證實作成果，讓規格、程式碼與測試報告保持一致。

- 執行細節請讀取：[Stage 3 實作後驗收指南](./references/stage3_acceptance_guide.md)

### 標準步驟
1. **Pre-Flight Check（強制）**：先檢查 `spec_get_status` 回傳的 `workspacePath` 或當前工作目錄是否已有該專案實作碼；**若目錄為空或找不到實作，立即停止並詢問使用者（嚴禁往上層目錄掃描其他專案）**。
2. 呼叫 `spec_acceptance_list` 取得凍結版本的全部測案清單。
3. 協助執行自動測試與手動驗證步驟，逐條收集實際結果與證據（不可虛構通過，未測項目維持 `not-run`）。
4. 呼叫 `spec_acceptance_record` 回寫 `passed` / `failed` / `not-run` 與實際觀察。
5. 若驗收過程發現規格本身盲點（例如實作才發現的輸入截斷或邊界行為），**先回頭修訂 `SPEC.md` 並更新版本號**，再重新驗證。
6. 呼叫 `spec_export_test_report` 產出標準 `reports/TEST-YYYYMMDD.md`（沿用回傳的 `suggestedFilename`）。
