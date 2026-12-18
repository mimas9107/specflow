---
name: "AGENTS.md"
description: "SpecFlow 專案層 AI Agent 行為準則與防繞道護欄"
created_date: "2026/12/17"
modified_date: "2026/12/17"
project_version: "0.1.3"
document_version: "0.1.3"
---

# SpecFlow 專案工作流規則

1. **遵循三階段規格流程**：
   - 凡涉及規劃規格、`INIT.md`、`SPEC.md` 清洗或實作後驗收報告時，一律遵循 `spec-driven-workflow` Skill 的三階段規範，不得跳過 Stage 2 語意清洗與人類決策確認。
2. **嚴格走正規工具介面（防繞道紅線）**：
   - 優先且一律透過 `specflow` MCP Tools 操作規格資料（包含 `profile_list`、`project_list`、`project_update`、`spec_list`、`spec_list_versions`、`spec_get_version`、`spec_acceptance_list`、`spec_export_test_report`）。
   - 僅當 MCP 未連線或無對應操作時，退回使用 `uv run specflow-cli ...`。
   - **禁止直接讀寫 `~/.specflow/specflow.sqlite3`**，嚴禁透過 `sqlite3` CLI 或 `python -c` 臨時腳本繞過 MCP / Service / CLI 存取資料庫。若發現工具缺口，應停下並明說缺口，不得自行繞道。
3. **目錄邊界紅線（Scoped Workspace Rule）**：
   - 搜尋程式碼或執行 Stage 3 驗收僅限於 `project.workspacePath` 或目前工作目錄；**嚴禁往上層目錄（如 `~/projects`、`$HOME`）跨專案廣搜**。找不到實作時必須立即停下詢問使用者。
4. **版本一致性**：
   - 本專案版本遵循 `MAJOR.MINOR.PATCH`（無 pre-release 標籤），修改版本時須同步更新 `pyproject.toml`、`src/specflow/__init__.py`、`CHANGELOG.md`、`README.md`、`quickstart.md` 與本檔。
