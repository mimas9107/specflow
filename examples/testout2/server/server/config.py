"""執行環境設定與除錯模擬開關的啟動守衛。

規範（SPEC Ch12 / testing_debug_strategy）：
- 模擬開關僅允許在非生產環境（ENV != "production"）啟用；
- 生產環境偵測到任何模擬開關即拒絕啟動（StartupRefused）。
"""

from __future__ import annotations

import os
from dataclasses import dataclass


class StartupRefused(RuntimeError):
    """生產環境偵測到測試用模擬開關時拋出，阻止服務啟動。"""


def _truthy(value: str) -> bool:
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    export_dir: str | None
    port: int
    allowed_origin: str
    env: str
    mock_mode: str
    empty_export: bool
    corrupt_export: bool


def load_settings() -> Settings:
    env = os.environ.get("ENV", "development").strip().lower()
    mock_mode = os.environ.get("MOCK_MODE", "").strip()
    empty_export = _truthy(os.environ.get("EMPTY_EXPORT", ""))
    corrupt_export = _truthy(os.environ.get("CORRUPT_EXPORT", ""))

    if env == "production" and (mock_mode or empty_export or corrupt_export):
        raise StartupRefused(
            "模擬開關（MOCK_MODE / EMPTY_EXPORT / CORRUPT_EXPORT）僅允許非生產環境使用，"
            "production 環境拒絕啟動。"
        )

    return Settings(
        export_dir=(os.environ.get("EXPORT_DIR") or "").strip() or None,
        port=int(os.environ.get("PORT", "8080") or "8080"),
        allowed_origin=os.environ.get("ALLOWED_ORIGIN") or "http://localhost:5173",
        env=env,
        mock_mode=mock_mode,
        empty_export=empty_export,
        corrupt_export=corrupt_export,
    )
