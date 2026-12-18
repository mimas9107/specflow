"""會議室預約清單 API（SPEC v0.2.0）。"""

from __future__ import annotations

import os
import re
from datetime import date as calendar_date
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

app = FastAPI(title="Room Picker API", version="0.2.0")

_cors_origins = os.getenv("CORS_ORIGINS", "*").strip()
app.add_middleware(
    CORSMiddleware,
    allow_origins=(
        ["*"]
        if _cors_origins == "*"
        else [origin.strip() for origin in _cors_origins.split(",") if origin.strip()]
    ),
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

SLOTS = [
    "09:00-10:00",
    "10:00-11:00",
    "11:00-12:00",
    "14:00-15:00",
    "15:00-16:00",
]

ROOM_TEMPLATES = [
    {"roomCode": "A301", "building": "A 棟", "roomName": "玉山廳", "capacity": 12},
    {"roomCode": "A302", "building": "A 棟", "roomName": "阿里山廳", "capacity": 6},
    {"roomCode": "B201", "building": "B 棟", "roomName": "合歡廳", "capacity": 8},
]

BOOKINGS_BY_DATE: dict[str, dict[str, list[str]]] = {
    "2026-12-18": {
        "A301": ["09:00-10:00", "14:00-15:00"],
        "A302": [],
        "B201": ["10:00-11:00"],
    },
    "2026-12-19": {
        "A301": [],
        "A302": ["10:00-11:00"],
        "B201": ["09:00-10:00", "15:00-16:00"],
    },
}

DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")

DEBUG_ENABLED = os.getenv("ROOM_DEBUG", "0") == "1"
_failure_mode = "off"
_next_consumed = False


class DebugModeRequest(BaseModel):
    mode: str


def _error(code: str, message: str, status: int) -> JSONResponse:
    return JSONResponse(
        status_code=status,
        content={"error": {"code": code, "message": message}},
    )


def _is_valid_date(value: str | None) -> bool:
    if not value or not DATE_PATTERN.fullmatch(value):
        return False
    try:
        calendar_date.fromisoformat(value)
    except ValueError:
        return False
    return True


def _booked_slots(date_str: str, room_code: str) -> list[str]:
    """回傳指定日期、指定會議室的已預約時段。"""
    if date_str in BOOKINGS_BY_DATE:
        return list(BOOKINGS_BY_DATE[date_str].get(room_code, []))

    # 其他日期以日數加上會議室序號決定固定分布，確保切換日期後狀態確實改變。
    indexes = [i for i, room in enumerate(ROOM_TEMPLATES) if room["roomCode"] == room_code]
    if not indexes:
        return []
    count = (int(date_str[-2:]) + indexes[0]) % (len(SLOTS) + 1)
    return list(SLOTS[:count])


def _should_fail() -> bool:
    global _failure_mode, _next_consumed
    if _failure_mode == "always":
        return True
    if _failure_mode == "next":
        if _next_consumed:
            return False
        _next_consumed = True
        return True
    return False


@app.get("/api/rooms")
def get_rooms(date: str | None = Query(default=None)) -> Any:
    if not _is_valid_date(date):
        return _error("INVALID_DATE", "Date must be a valid YYYY-MM-DD value.", 400)
    if _should_fail():
        return _error(
            "ROOM_LIST_UNAVAILABLE",
            "Room list is temporarily unavailable.",
            503,
        )
    rooms = [
        {**room, "bookedSlots": _booked_slots(date, room["roomCode"])}
        for room in ROOM_TEMPLATES
    ]
    return {"date": date, "slots": list(SLOTS), "rooms": rooms}


@app.post("/api/_debug/failure")
def set_debug_failure(body: DebugModeRequest) -> Any:
    """僅在 ROOM_DEBUG=1 時啟用的失敗模擬開關。"""
    global _failure_mode, _next_consumed
    if not DEBUG_ENABLED:
        raise HTTPException(status_code=404, detail="Not Found")
    if body.mode not in {"off", "next", "always"}:
        return _error("INVALID_MODE", "mode must be off, next or always.", 400)
    _failure_mode = body.mode
    _next_consumed = False
    return {"mode": body.mode}
