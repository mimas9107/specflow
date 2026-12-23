---
name: "README.md"
description: "SpecFlow 通用型 AI 規格前置工作流系統（Core Engine + FastMCP + AI Agent Skill）使用與開發說明"
created_date: "2026/12/17"
modified_date: "2026/12/17"
project_version: "0.1.3"
document_version: "0.1.3"
---

# SpecFlow（v0.1.3）

將軟體開發前置規格流程結構化、確定性化並提供給 AI Agent 調用的工具組：

1. **Stage 1（`INIT.md`）**：由 Skill 漸進式訪談並草擬核心九章與可選擴充模組，經 MCP 確定性衍生與第 10 項靜態閘門檢查後凍結初稿。
2. **Stage 2（`SPEC.md`）**：由 Skill 執行 8 點語意清洗審查（對齊技術棧、名詞狀態機、錯誤契約、可空型別、輸入邊界、部署與測試策略），經人類拍板後凍結為附帶差異表的正式規格。
3. **Stage 3（`TEST-YYYYMMDD.md`）**：依據凍結版本的 Ch8 測案逐條回寫實作驗收結果與證據，產出測試報告。

> 實戰操作與可直接複製的 Prompt 範例請見：[quickstart.md](./quickstart.md)

---

## 架構分層

```text
specflow/
├── src/specflow/
│   ├── core/               # 純 Python 標準函式庫核心（Schema、衍生、閘門、編譯、SQLite Repository）
│   ├── mcp_server.py       # FastMCP Server（stdio / streamable-http / sse）
│   └── cli.py              # 本機管理與匯出 CLI
├── skills/
│   └── spec-driven-workflow/   # 通用型 AI Agent Skill（SKILL.md + references/）
└── tests/                  # unittest / pytest 測試套件
```

- **帳戶隔離原型**：資料庫原生設計為 `profiles → projects → specs → spec_versions`，單人原型預設操作 `profile="default"`，未來擴展多帳號／團隊版時無須重構資料表。
- **核心九章 + 可選模組**：以 9 個核心章節為骨幹，可依專案需求掛載 `db_schema`、`architecture_deploy`、`testing_debug_strategy`、`nfr_security`。

---

## 安裝與啟動

### 1. 建立虛擬環境並安裝依賴（需由使用者手動執行）

```bash
cd /path/to/specflow
uv sync
```

### 2. 啟動 MCP Server

- **本機單人模式（`stdio`，預設）**：
  ```bash
  uv run specflow-mcp --db ~/.specflow/specflow.sqlite3
  ```
- **進階遠端／Service 模式（`streamable-http`）**：
  ```bash
  uv run specflow-mcp --transport streamable-http --host 127.0.0.1 --port 8020 --db ~/.specflow/specflow.sqlite3
  ```

### 3. MCP Client 設定範例（Claude Code / Antigravity & `agy` / OpenCode）

- **Claude Code（`~/.claude.json`）與 Antigravity / `agy`（`~/.gemini/config/mcp_config.json`）**：

```json
{
  "mcpServers": {
    "specflow": {
      "command": "uv",
      "args": [
        "run",
        "--directory",
        "/path/to/specflow",
        "specflow-mcp"
      ]
    }
  }
}
```

- **OpenCode CLI（`~/.config/opencode/opencode.json`）**：

```json
{
  "mcp": {
    "specflow": {
      "type": "local",
      "command": [
        "uv",
        "run",
        "specflow-mcp"
      ],
      "cwd": "/path/to/specflow"
    }
  }
}
```

### 4. 掛載通用型 Skill（單一來源 symlink）

以 `~/.agents/skills/spec-driven-workflow` 指向 `/path/to/specflow/skills/spec-driven-workflow`，再分別連結至：
- Claude Code：`~/.claude/skills/spec-driven-workflow`
- Antigravity / `agy`：`~/.gemini/config/skills/spec-driven-workflow`
- OpenCode CLI：`~/.config/opencode/skills/spec-driven-workflow`

---

## 本機 CLI（無須安裝第三方套件即可執行）

```bash
PYTHONPATH=src python3 -m specflow.cli --db ./specflow.sqlite3 init-db
PYTHONPATH=src python3 -m specflow.cli --db ./specflow.sqlite3 list-projects
PYTHONPATH=src python3 -m specflow.cli --db ./specflow.sqlite3 export-version --project my-app --version 1 --out INIT.md
# 永久刪除專案及其所有規格與版本（無法復原，請先備份資料庫；--confirm 須與 --project 相同）
PYTHONPATH=src python3 -m specflow.cli --db ./specflow.sqlite3 delete-project --project my-app --confirm my-app
```

---

## 執行測試

不需安裝任何套件即可驗證核心引擎與服務層：

```bash
PYTHONPATH=src:tests python3 -m unittest discover -s tests -v
```

執行 `uv sync` 後亦可使用 `pytest` 一併驗證 FastMCP 註冊測試：

```bash
uv run pytest -v
```
