---
name: "CHANGELOG.md"
description: "SpecFlow 專案版本變更紀錄"
created_date: "2026/12/17"
modified_date: "2026/12/17"
project_version: "0.1.3"
document_version: "0.1.3"
---

# Changelog

## [Unreleased]

### Added
- **專案刪除（`specflow-cli delete-project`）**：新增 `SpecFlowStore.delete_project` 與 `SpecFlowService.delete_project`，連帶刪除所屬規格與凍結版本；CLI 須以 `--confirm` 再次輸入相同 slug。刻意不提供 MCP Tool，避免 AI Agent 誤刪。

### Changed
- **互動選單優先（`SKILL.md`、`stage1_interview_guide.md`）**：開場確認、方案選擇與凍結確認優先使用環境提供的互動提問工具（如 Claude Code 的 `AskUserQuestion`），無此工具時改用編號文字選項；有未完成草稿時須先詢問是否接續。

## [0.1.3] - 2026-12-17

### Changed
- **可見式逐塊共編 + 導師式分析建議（`SKILL.md`、`stage1_interview_guide.md`、`quickstart.md`）**：
  - 確立三種共編節奏：`grouped` 四塊共編（預設）、`chapter` 逐章教學（新手推薦）、`quick` 快速草擬（僅顯式要求啟用）。
  - 規定每塊強制執行「白話動機 → 帶理由方案分析與選項 → 完整攤開擬寫內容 → 確認才寫入與前進」與「凍結前必經確認」，徹底杜絕黑箱一口氣代填。
  - 內建情境式反例追問庫（代碼正規化、下拉反選、不可選項目、動態資料競態、首次／更新失敗差異、資料庫複合唯一性）。
- **統一驗收報告檔名（`service.py`）**：`export_test_report` 自動正規化日期並回傳 `suggestedFilename`（`TEST-YYYYMMDD.md`）。

### Added
- **確定性細項品質提醒（`validators.py`）**：新增 3 條高價值 Warning——`API_FAILURE_CONTRACT_VAGUE`（Ch2 失敗契約具體度）、`OUTPUT_FIELD_ALIGNMENT`（Ch3 選取值與 Ch4 輸出欄位對齊）、`INTERACTION_BOUNDARY_THIN`（Ch5 反向／邊界規則覆蓋）。

## [0.1.2] - 2026-12-17

### Added
- **專案實作目錄綁定（`project_update` Tool，MCP 共 23 個 Tools）**：新增 `SpecFlowStore.update_project`、`SpecFlowService.update_project` 與 `project_update` MCP Tool，並於 `spec_get_status` 與 `spec_get_draft` 直接回傳 `workspacePath`，方便跨工具精準定位實作目錄。

### Changed
- **目錄邊界紅線與 Stage 3 Pre-Flight Check（`SKILL.md`、`stage3_acceptance_guide.md`）**：
  - 嚴禁往上層目錄（如 `~/projects`、`$HOME`）跨專案廣搜程式碼。
  - 進入 Stage 3 前強制確認 `workspacePath` 與工作目錄是否已有實作碼，目錄為空時立即停止並詢問。
  - 修正「已凍結 `SPEC.md` 但尚無程式碼」的階段建議：應優先匯出 `SPEC.md` 並綁定實作目錄開發，而非直接進入 Stage 3 驗收。

## [0.1.1] - 2026-12-17

### Added
- **補齊 MCP 查詢與取檔 Tools（`src/specflow/mcp_server.py`，共 22 個 Tools）**：新增 `profile_list`、`spec_list`、`spec_list_versions`、`spec_get_version`（含 `suggestedFilename`），消除 Agent 因缺少取檔 Tool 而繞道直查 SQLite 的誘因。
- **專案層防繞道規則（`AGENTS.md`）**：新增 `/home/mimas/projects/specflow/AGENTS.md`，明確要求優先使用 `specflow` MCP Tools（次選 `specflow-cli`），嚴禁直讀 `~/.specflow/specflow.sqlite3`。

### Changed
- **強化 Skill 護欄（`skills/spec-driven-workflow/SKILL.md`）**：增訂「禁止繞道紅線」，要求發現工具缺口時須停下回報而非自行存取底層資料庫。
- **強化 MCP 註冊測試（`tests/test_mcp_server.py`）**：驗證全部 22 個 MCP Tools 正確註冊。

## [0.1.0] - 2026-12-17

### Added
- **Core Domain Engine（`src/specflow/core/`，純 Python 標準函式庫）**：
  - 通用化核心九章 Schema（`core_chapters.json`）、4 個可選擴充模組（`db_schema`、`architecture_deploy`、`testing_debug_strategy`、`nfr_security`）與 4 種起始模板（`blank`、`web_component`、`fullstack_service`、`backend_api`）。
  - 確定性衍生工具（`derivers.py`）：JSON 行號錯誤與漏逗號定位、JSON → 欄位路徑表展開（保留用途與手動可空型別 `string | null`）、操作規則 → 流程圖與 Mermaid `flowchart TD` 生成。
  - 第 10 項靜態閘門與跨章節結構性建議（`validators.py`）：區分阻斷 `errors` 與 Stage 2 清洗 `warnings`。
  - Markdown 編譯器（`compiler.py`）：輸出含 YAML frontmatter 的 `INIT.md`、含差異對照附錄的正式 `SPEC.md`，以及實作後驗收報告 `TEST-YYYYMMDD.md`。
  - SQLite 持久化與帳戶隔離（`repository.py` + `migrations/0001_init.sql`）：原生支援 `Profile → Project → Spec → Version` 隔離結構、樂觀鎖 `revision` 與 `MAJOR.MINOR.PATCH` 版本進位規則。
- **FastMCP Server（`src/specflow/mcp_server.py`）**：提供 5 個 Resources 與 18 個 Tools，支援 `stdio` 本機模式與 `streamable-http` / `sse` 遠端模式。
- **本機管理 CLI（`src/specflow/cli.py`）**：支援初始化資料庫、查詢帳戶／專案／規格狀態與匯出凍結版本 Markdown。
- **通用型 AI Agent Skill（`skills/spec-driven-workflow/`）**：包含 `SKILL.md` 與三階段漸進式參考指南（`stage1_interview_guide.md`、`stage2_refinement_checklist.md`、`stage3_acceptance_guide.md`）。
- **自動化測試（`tests/`）**：涵蓋衍生、驗證、編譯、帳戶隔離、版本凍結、驗收閉環與 MCP 介面一致性測試。
