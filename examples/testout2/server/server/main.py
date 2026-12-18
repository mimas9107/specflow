"""測試驗收儀表板後端 API（FastAPI）。

SPEC Ch2 契約：
- GET /api/runs                        → {runs:[{id,name,version,createdAt}]}
- GET /api/runs/{runId}/summary        → {runId,total,passed,failed,notRun,passRate}
- GET /api/runs/{runId}/cases          → {cases:[{id,title,status,failureReason,checkedAt}]}
- 失敗統一 envelope：404 NOT_FOUND / 503 SOURCE_UNAVAILABLE + {"error":{"code","message"}}
- 全唯讀、無資料庫、每次請求重讀匯出檔、不做快取
"""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from . import loader
from .config import Settings, load_settings

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("dashboard.api")

SOURCE_UNAVAILABLE_MESSAGE = "測試結果來源目前無法讀取"
NOT_FOUND_MESSAGE = "指定的驗收場次不存在"


def error_response(status_code: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"error": {"code": code, "message": message}},
    )


def create_app(settings: Settings | None = None) -> FastAPI:
    cfg = settings or load_settings()

    app = FastAPI(title="測試驗收儀表板 API", version="0.1.0")
    app.state.settings = cfg
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[cfg.allowed_origin],
        allow_methods=["GET"],
        allow_headers=["*"],
    )

    @app.exception_handler(loader.SourceUnavailable)
    async def _source_unavailable(_request: Request, exc: loader.SourceUnavailable):
        logger.warning("來源不可用: %s", exc.detail)
        return error_response(503, "SOURCE_UNAVAILABLE", SOURCE_UNAVAILABLE_MESSAGE)

    @app.get("/api/runs")
    def get_runs():
        try:
            runs = loader.list_runs(cfg)
        except loader.SourceUnavailable:
            return error_response(503, "SOURCE_UNAVAILABLE", SOURCE_UNAVAILABLE_MESSAGE)
        return {"runs": runs}

    @app.get("/api/runs/{run_id}/summary")
    def get_summary(run_id: str):
        try:
            summary = loader.get_summary(cfg, run_id)
        except loader.SourceUnavailable:
            return error_response(503, "SOURCE_UNAVAILABLE", SOURCE_UNAVAILABLE_MESSAGE)
        if summary is None:
            return error_response(404, "NOT_FOUND", NOT_FOUND_MESSAGE)
        return summary

    @app.get("/api/runs/{run_id}/cases")
    def get_cases(run_id: str):
        try:
            cases = loader.get_cases(cfg, run_id)
        except loader.SourceUnavailable:
            return error_response(503, "SOURCE_UNAVAILABLE", SOURCE_UNAVAILABLE_MESSAGE)
        if cases is None:
            return error_response(404, "NOT_FOUND", NOT_FOUND_MESSAGE)
        return {"cases": cases}

    @app.get("/healthz")
    def healthz():
        return {"status": "ok"}

    return app


app = create_app()
