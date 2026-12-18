---
name: "README.md"
description: "會議室預約選擇器：SpecFlow 三階段工作流實作說明"
created_date: "2026/12/17 15:00:00"
modified_date: "2026/12/17 15:10:00"
project_version: "0.2.0"
document_version: "0.2.0"
agent_sign: ['human/mimas', 'opencode/agent']
---

# 會議室預約選擇器

依 `SPEC.md`（v0.2.0，SpecFlow `sandbox/room-picker` 凍結版本）實作的會議室預約選擇器。功能包含時段篩選、代碼 ↔ 大樓 ↔ 會議室三欄連動、已預約反灰標註、查無／衝突／載入失敗提示。

## 目錄結構

```text
.
├── SPEC.md / README.md / CHANGELOG.md
├── backend/
│   ├── pyproject.toml
│   ├── main.py
│   └── tests/test_api.py
├── frontend/
│   ├── index.html
│   ├── room-selector.js
│   ├── room-logic.js
│   └── tests/room-logic.test.js
└── reports/
```

## 啟動

### 後端（:8000）

```bash
cd backend
uv run uvicorn main:app --reload --port 8000 --host 0.0.0.0
```

### 前端（:5500）

```bash
cd frontend
python3 -m http.server 5500 --bind 0.0.0.0
```

瀏覽 <http://localhost:5500/index.html>。加上 `?debug=1` 可顯示失敗模擬開關（off / next / always），供 T07 手動驗證。

## API

`GET /api/rooms?date=YYYY-MM-DD`

- 200：`{ "date", "slots", "rooms": [{ roomCode, building, roomName, capacity, bookedSlots }] }`
- 400：`{ "error": { "code": "INVALID_DATE", "message": "..." } }`
- 503：`{ "error": { "code": "ROOM_LIST_UNAVAILABLE", "message": "Room list is temporarily unavailable." } }`

`2026-12-18` 的資料與 SPEC 範例一致；`2026-12-19` 提供不同的預約分布，供 T06 驗證切換日期後狀態更新。其他日期以日期日數產生固定分布。

## 環境變數

| 變數           | 預設值 | 用途                                       |
| -------------- | ------ | ------------------------------------------ |
| `CORS_ORIGINS` | `*`    | 允許跨來源呼叫的前端網域清單（逗號分隔）   |
| `ROOM_DEBUG`   | `0`    | 設為 `1` 時啟用 `POST /api/_debug/failure` |

除錯開關請求範例：

```bash
curl -X POST http://localhost:8000/api/_debug/failure \
  -H 'Content-Type: application/json' \
  -d '{"mode":"always"}'
```

`ROOM_DEBUG` 未設為 `1` 時，該端點回傳 404。

## 測試

```bash
cd backend && uv run pytest
cd frontend && node --test tests/room-logic.test.js
```

- 後端：200／400／503 回應結構、切換日期、除錯開關（含 `next` 只失敗一次）。
- 前端：T01–T05 純邏輯、正規化與時段精確比對。

驗收報告見 `reports/TEST-YYYYMMDD.md`，由 SpecFlow `spec_export_test_report` 產出。
