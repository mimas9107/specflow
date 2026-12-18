# 測試驗收儀表板系統（test-acceptance-dashboard）

唯讀的驗收結果視覺化儀表板：前端 React 18 + TypeScript + Vite + Recharts，後端 Python + FastAPI（以 `uv` 管理）。資料來源為 SpecFlow `spec_export_test_report` 產出的驗收紀錄匯出檔；v1 無資料庫、每次請求重讀匯出檔、不做快取。

完整規格見 [`SPEC.md`](./SPEC.md)（v0.1.0）；API 契約摘要見 [`docs/API.md`](./docs/API.md)。

## 目錄結構

```text
.
├── src/                  # 前端 React + TS（Vite）；含 Vitest 測試
│   ├── App.tsx           # 儀表板主狀態機與操作規則（Ch5／Ch6）
│   ├── api.ts            # 三支 GET client、10 秒逾時、統一錯誤文案
│   ├── filters.ts        # 本地狀態／關鍵字篩選（trim、忽略大小寫、substring）
│   ├── urlState.ts       # URL 狀態同步（History API）
│   ├── time.ts           # HH:mm 時間格式化
│   ├── types.ts          # Ch3 資料型別
│   └── components/       # KpiCards／StatusChart（Recharts）／CaseList
├── server/               # 後端 FastAPI（uv 管理）
│   ├── pyproject.toml
│   ├── server/
│   │   ├── config.py     # 環境設定與模擬開關啟動守衛
│   │   ├── loader.py     # 匯出檔讀取／驗證／統計計算（無快取）
│   │   └── main.py       # FastAPI 三支 GET 與 error envelope／CORS
│   └── tests/test_api.py # pytest 整合測試（21 項）
├── e2e/                  # Playwright E2E（Ch8 18 條測案）
│   ├── baseline/         # 基準匯出檔
│   ├── dashboard.spec.ts
│   ├── helpers.ts
│   └── seed.mjs
├── sample-export/        # 本機試跑用範例匯出檔（2 個場次）
├── reports/              # 驗收報告（TEST-20261217.md）
├── docs/API.md           # API 契約文件
└── SPEC.md               # 正式功能規格（凍結版）
```

## 環境需求

- 後端：`uv`（Python 3.11+，由 `uv` 建立 `server/.venv`）
- 前端：`nvm` 管理的 Node.js／npm（本機以 Node v24.13.0 驗證通過；SPEC 原記載 v22.23.2）
- E2E：`@playwright/test`（`chromium` 瀏覽器）

## 快速開始（內網機直接跑）

### 1. 準備匯出檔

將 SpecFlow `spec_export_test_report` 匯出的 JSON 放入某個目錄，或直接使用本專案範例：

```bash
export EXPORT_DIR="$PWD/sample-export"
```

匯出檔格式：目錄下每個 `*.json` 代表一個驗收場次（`id`、`name`、`version`、`createdAt`、`cases[]`）；`cases[]` 每筆含 `id`、`title`、`status`（`passed`｜`failed`｜`not-run`）、`failureReason`（字串或 `null`）、`checkedAt`。詳細範例見 `sample-export/`。

### 2. 啟動後端（:8080）

```bash
cd server
uv sync
EXPORT_DIR="$EXPORT_DIR" uv run uvicorn server.main:app --host 127.0.0.1 --port 8080 --reload
```

健康檢查：`curl http://127.0.0.1:8080/healthz`、`curl http://127.0.0.1:8080/api/runs`。

### 3. 啟動前端（:5173）

```bash
# 於專案根目錄
npm install
npm run dev
```

開啟 <http://localhost:5173>。

前端預設呼叫 `http://localhost:8080`；可用環境變數 `VITE_API_BASE` 覆寫（例如 `VITE_API_BASE=http://127.0.0.1:8080 npm run dev`）。正式建置：`npm run build`（產物在 `dist/`）。

## 環境變數

| 變數 | 預設 | 說明 |
| --- | --- | --- |
| `EXPORT_DIR` | （未設定即 503） | SpecFlow 匯出檔所在目錄（後端讀取 `*.json`） |
| `PORT` | `8080` | 後端埠口（設定檔欄位；啟動指令的 `--port` 為準） |
| `ALLOWED_ORIGIN` | `http://localhost:5173` | CORS 允許的前端來源 |
| `ENV` | `development` | `production` 時拒絕啟用任何除錯模擬開關 |
| `MOCK_MODE` | （空） | 設為 `503` 讓所有 API 回 `503 SOURCE_UNAVAILABLE` |
| `EMPTY_EXPORT` | （空） | `1`／`true` 模擬空匯出（`runs: []`） |
| `CORRUPT_EXPORT` | （空） | `1`／`true` 模擬匯出檔損壞（503） |

### 除錯模擬開關安全規則

`MOCK_MODE`、`EMPTY_EXPORT`、`CORRUPT_EXPORT` 僅允許在 `ENV != production` 的環境使用；若 `ENV=production` 且任一開關開啟，後端會在啟動時拋出 `StartupRefused` 拒絕啟動，避免假資料外洩至正式環境。

## 測試

| 層級 | 指令 | 範圍 | 本機結果 |
| --- | --- | --- | --- |
| 後端整合／單元（pytest + TestClient） | `cd server && uv run pytest -q` | 三支 GET 契約、404/503 envelope、passRate 四捨五入、無快取、CORS、模擬開關與 production 守衛 | 21 passed |
| 前端單元／元件（Vitest + Testing Library） | `npm test` | 篩選正規化、URL 狀態、API 逾時與錯誤文案、App Ch8 行為（A/B/C/D 對應） | 30 passed |
| E2E（Playwright + Chromium） | `npm run test:e2e` | SPEC Ch8 全部 18 條測案（A1–A6、B1–B4、C1–C2、D1–D6），對真實 FastAPI 後端 | 18 passed |

E2E 會自動在 `:8080`／`:5173` 啟動後端與前端（`reuseExistingServer: false`），執行前請確認兩個埠口未被占用。`npm run test:e2e` 會先以 `e2e/seed.mjs` 重設 `e2e/.export-runtime`（來自 `e2e/baseline/`），測試中以檔案增刪與 `page.route` 模擬 C1／C2／D1–D6。

建置驗證：`npm run build`（`tsc && vite build`）。

## API 契約摘要

三支唯讀 GET，回應統一 JSON；錯誤一律為 `{ "error": { "code": "...", "message": "..." } }`（僅 404 `NOT_FOUND`／503 `SOURCE_UNAVAILABLE`）。完整內容見 [`docs/API.md`](./docs/API.md)。

| 方法 | 路徑 | 用途 |
| --- | --- | --- |
| GET | `/api/runs` | 場次清單（依 `createdAt` 新到舊排序） |
| GET | `/api/runs/{runId}/summary` | 單場次統計（後端計算 `passRate`，四捨五入至小數 3 位） |
| GET | `/api/runs/{runId}/cases` | 單場次測案明細整批回傳（前端本地篩選） |

前端請求逾時 10 秒；逾時／斷網顯示固定文案「無法連線伺服器」，後端 4xx/5xx 顯示「無法讀取測試結果來源」，不外洩後端內部字串。

## v1 範圍限制

不包含：登入與權限、自動排程與 CI 整合、測案新增／修改／刪除（唯讀）、跨版本通過率趨勢圖與通知。無資料庫、無 Docker；資料更新唯一方式是使用者按「重新整理」。
