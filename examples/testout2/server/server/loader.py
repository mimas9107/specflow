"""SpecFlow 驗收紀錄匯出檔讀取層。

匯出檔格式（EXPORT_DIR/*.json，每個檔代表一個驗收場次 run）：
{
  "id": "run-2026-12-17",
  "name": "v0.1.3 驗收",
  "version": "0.1.3",
  "createdAt": "2026-12-17T16:00:00Z",
  "cases": [
    {"id": "TC-001", "title": "...", "status": "passed|failed|not-run",
     "failureReason": null, "checkedAt": "2026-12-17T15:58:00Z"}
  ]
}

v1 為唯讀且每次請求重讀匯出檔、不做快取（SPEC Ch7）。
任何來源問題（目錄不存在、JSON 損壞、結構不符、模擬開關）一律拋出
SourceUnavailable，由 API 層轉為 503 SOURCE_UNAVAILABLE envelope。
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from .config import Settings

logger = logging.getLogger("dashboard.loader")

VALID_STATUSES = {"passed", "failed", "not-run"}
REQUIRED_RUN_KEYS = ("id", "name", "version", "createdAt", "cases")
REQUIRED_CASE_KEYS = ("id", "title", "status", "failureReason", "checkedAt")


class SourceUnavailable(Exception):
    """測試結果來源無法讀取（對應 API 503 SOURCE_UNAVAILABLE）。"""

    def __init__(self, detail: str):
        super().__init__(detail)
        self.detail = detail


def _validate_case(case: Any, filename: str) -> dict:
    if not isinstance(case, dict):
        raise TypeError(f"{filename}: 測案必須是物件")
    for key in REQUIRED_CASE_KEYS:
        if key not in case:
            raise ValueError(f"{filename}: 測案缺少欄位 {key}")
    if not isinstance(case["id"], str) or not case["id"]:
        raise ValueError(f"{filename}: 測案 id 必須是非空字串")
    if not isinstance(case["title"], str):
        raise TypeError(f"{filename}: 測案 title 必須是字串")
    if case["status"] not in VALID_STATUSES:
        raise ValueError(f"{filename}: 測案 status 不合法: {case['status']!r}")
    reason = case["failureReason"]
    if reason is not None and not isinstance(reason, str):
        raise ValueError(f"{filename}: failureReason 必須是字串或 null")
    if not isinstance(case["checkedAt"], str):
        raise TypeError(f"{filename}: checkedAt 必須是字串")
    return {
        "id": case["id"],
        "title": case["title"],
        "status": case["status"],
        "failureReason": reason,
        "checkedAt": case["checkedAt"],
    }


def _validate_run(data: Any, filename: str) -> dict:
    if not isinstance(data, dict):
        raise TypeError(f"{filename}: 頂層必須是物件")
    for key in REQUIRED_RUN_KEYS:
        if key not in data:
            raise ValueError(f"{filename}: 場次缺少欄位 {key}")
    for key in ("id", "name", "version", "createdAt"):
        if not isinstance(data[key], str) or not data[key]:
            raise ValueError(f"{filename}: {key} 必須是非空字串")
    if not isinstance(data["cases"], list):
        raise TypeError(f"{filename}: cases 必須是陣列")
    cases = [_validate_case(case, filename) for case in data["cases"]]
    return {
        "id": data["id"],
        "name": data["name"],
        "version": data["version"],
        "createdAt": data["createdAt"],
        "cases": cases,
    }


def _load_all(cfg: Settings) -> list[dict]:
    """每次呼叫都重新讀取磁碟（不做快取），並依模擬開關短路。"""
    if cfg.empty_export:
        return []
    if cfg.mock_mode == "503":
        raise SourceUnavailable("MOCK_MODE=503 模擬來源不可用")
    if cfg.corrupt_export:
        raise SourceUnavailable("CORRUPT_EXPORT=1 模擬匯出檔損壞")
    if not cfg.export_dir:
        raise SourceUnavailable("EXPORT_DIR 未設定")
    directory = Path(cfg.export_dir)
    if not directory.is_dir():
        raise SourceUnavailable(f"匯出目錄不存在: {cfg.export_dir}")

    runs: list[dict] = []
    seen_ids: set[str] = set()
    for path in sorted(directory.glob("*.json")):
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            run = _validate_run(raw, path.name)
        except Exception as exc:  # 任何解析／結構錯誤皆視為來源損壞
            logger.warning("讀取匯出檔失敗 %s: %s", path, exc)
            raise SourceUnavailable(f"匯出檔無法解析: {path.name}") from exc
        if run["id"] in seen_ids:
            logger.warning("偵測到重複場次 id %s（%s），沿用第一筆", run["id"], path.name)
            continue
        seen_ids.add(run["id"])
        runs.append(run)

    # 最新場次排最前（排序鍵：createdAt desc, id desc）；第一個場次即最新場次
    runs.sort(key=lambda r: (r["createdAt"], r["id"]), reverse=True)
    return runs


def list_runs(cfg: Settings) -> list[dict]:
    return [
        {"id": r["id"], "name": r["name"], "version": r["version"], "createdAt": r["createdAt"]}
        for r in _load_all(cfg)
    ]


def get_summary(cfg: Settings, run_id: str) -> dict | None:
    for run in _load_all(cfg):
        if run["id"] == run_id:
            cases = run["cases"]
            total = len(cases)
            passed = sum(1 for c in cases if c["status"] == "passed")
            failed = sum(1 for c in cases if c["status"] == "failed")
            not_run = sum(1 for c in cases if c["status"] == "not-run")
            pass_rate = round(passed / total, 3) if total else 0.0
            return {
                "runId": run_id,
                "total": total,
                "passed": passed,
                "failed": failed,
                "notRun": not_run,
                "passRate": pass_rate,
            }
    return None


def get_cases(cfg: Settings, run_id: str) -> list[dict] | None:
    for run in _load_all(cfg):
        if run["id"] == run_id:
            return list(run["cases"])
    return None
