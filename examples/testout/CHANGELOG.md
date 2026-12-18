---
name: "CHANGELOG.md"
description: "會議室預約選擇器版本變更紀錄"
created_date: "2026/12/17 15:00:00"
modified_date: "2026/12/17 15:10:00"
project_version: "0.2.0"
document_version: "0.2.0"
agent_sign: ['human/mimas', 'opencode/agent']
---

# CHANGELOG

## 0.2.0（2026-12-17）

### Added

- 凍結正式規格 `SPEC.md` v0.2.0（SpecFlow `sandbox/room-picker`，修訂自 `INIT.md` v0.1.0）。
- 後端 `GET /api/rooms?date=YYYY-MM-DD`，含 400 `INVALID_DATE` 與 503 `ROOM_LIST_UNAVAILABLE` 回應。
- `ROOM_DEBUG=1` 時的 `POST /api/_debug/failure`（off / next / always）失敗模擬開關。
- 前端選擇器：時段篩選、三欄連動、已預約反灰與「（已預約）」標註、容納人數顯示、載入失敗重試與競態防護。
- 後端 pytest 與前端 `node --test` 測試，以及 SpecFlow 驗收報告產出流程。

### Changed

- 專案 `workspace_path` 綁定至目前工作目錄，規格與實作建立可追溯連結。
