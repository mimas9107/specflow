# API 契約（v0.1.0）

對應 `SPEC.md` Ch2。所有端點皆為唯讀 `GET`；後端每次請求重讀 `EXPORT_DIR` 匯出檔、不做快取。回應皆為 JSON（UTF-8）。

## 錯誤 envelope（統一格式）

僅兩種失敗狀態：

- `404 NOT_FOUND`：指定場次不存在
- `503 SOURCE_UNAVAILABLE`：匯出檔不可讀（`EXPORT_DIR` 未設定／目錄不存在／JSON 損壞／結構不符／模擬開關）

```json
{
  "error": {
    "code": "SOURCE_UNAVAILABLE",
    "message": "測試結果來源目前無法讀取"
  }
}
```

不提供 400（格式不符與查無一律 404）。前端請求逾時 10 秒；逾時與斷網由前端顯示固定文案「無法連線伺服器」，不依賴後端訊息。

## 1. 取得場次清單

`GET /api/runs`

Request：無參數。

Response `200`：

```json
{
  "runs": [
    {
      "id": "run-2026-12-17",
      "name": "v0.1.3 驗收",
      "version": "0.1.3",
      "createdAt": "2026-12-17T16:00:00Z"
    }
  ]
}
```

- `runs` 依 `createdAt` 由新到舊排序（相同時依 `id` 由大到小），第一筆即最新場次。重複 `id` 沿用第一個檔案並記錄警告。
- 失敗：`503 SOURCE_UNAVAILABLE`。
- 匯出目錄為空（無 `*.json`）時回 `200 { "runs": [] }`（前端顯示「尚無驗收場次」空狀態，不再發 summary/cases 請求）。

## 2. 取得單場次統計摘要

`GET /api/runs/{runId}/summary`

Request：路徑參數 `runId`（字串）。

Response `200`：

```json
{
  "runId": "run-2026-12-17",
  "total": 5,
  "passed": 2,
  "failed": 2,
  "notRun": 1,
  "passRate": 0.4
}
```

- `total`／`passed`／`failed`／`notRun` 由後端依場次測案統計；`passRate = round(passed / total, 3)`，`total = 0` 時為 `0.0`。
- 前端直接顯示後端數值，不自行重算。

失敗：

- `404 NOT_FOUND`：`runId` 不存在
- `503 SOURCE_UNAVAILABLE`：來源不可讀

## 3. 取得單場次測案明細

`GET /api/runs/{runId}/cases`

Request：路徑參數 `runId`（字串）。

Response `200`：

```json
{
  "cases": [
    {
      "id": "TC-002",
      "title": "重複註冊顯示錯誤",
      "status": "failed",
      "failureReason": "預期 E409，實際回 500",
      "checkedAt": "2026-12-17T15:59:00Z"
    }
  ]
}
```

- `status` 列舉：`passed`｜`failed`｜`not-run`。
- `failureReason`：字串或 `null`（通過／未測通常為 `null`）。
- 整批回傳；狀態篩選與關鍵字搜尋皆在前端本地執行（不發網路請求）。

失敗：

- `404 NOT_FOUND`：`runId` 不存在
- `503 SOURCE_UNAVAILABLE`：來源不可讀

## 匯出檔格式（後端輸入）

`EXPORT_DIR` 下每個 `*.json` 檔為一場次：

```json
{
  "id": "run-2026-12-17",
  "name": "v0.1.3 驗收",
  "version": "0.1.3",
  "createdAt": "2026-12-17T16:00:00Z",
  "cases": [
    {
      "id": "TC-001",
      "title": "登錄成功建立帳戶",
      "status": "passed",
      "failureReason": null,
      "checkedAt": "2026-12-17T15:58:00Z"
    }
  ]
}
```

必填欄位缺漏、型別錯誤、`status` 不在列舉內或 JSON 無法解析時，所有端點一律回 `503 SOURCE_UNAVAILABLE`（後端記錄警告日誌供除錯，不回傳內部細節給前端）。
