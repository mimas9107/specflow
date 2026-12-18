"""GET /api/rooms 與除錯開關的 API 測試（對應 SPEC Ch10）。"""

import main
from fastapi.testclient import TestClient

client = TestClient(main.app)


def test_rooms_200_shape_matches_spec():
    resp = client.get("/api/rooms", params={"date": "2026-12-18"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["date"] == "2026-12-18"
    assert data["slots"] == [
        "09:00-10:00",
        "10:00-11:00",
        "11:00-12:00",
        "14:00-15:00",
        "15:00-16:00",
    ]
    assert len(data["rooms"]) == 3
    a301 = next(room for room in data["rooms"] if room["roomCode"] == "A301")
    assert a301 == {
        "roomCode": "A301",
        "building": "A 棟",
        "roomName": "玉山廳",
        "capacity": 12,
        "bookedSlots": ["09:00-10:00", "14:00-15:00"],
    }


def test_invalid_date_returns_400_invalid_date():
    for bad in ("2026/12/18", "2026-02-30", "abc", ""):
        resp = client.get("/api/rooms", params={"date": bad})
        assert resp.status_code == 400
        assert resp.json()["error"]["code"] == "INVALID_DATE"

    missing = client.get("/api/rooms")
    assert missing.status_code == 400
    assert missing.json()["error"]["code"] == "INVALID_DATE"


def test_switching_date_changes_booking_state():
    first = client.get("/api/rooms", params={"date": "2026-12-18"}).json()
    second = client.get("/api/rooms", params={"date": "2026-12-19"}).json()
    assert second["date"] == "2026-12-19"
    assert first["rooms"] != second["rooms"]
    a301_second = next(r for r in second["rooms"] if r["roomCode"] == "A301")
    assert a301_second["bookedSlots"] == []


def test_debug_endpoint_is_404_when_disabled(monkeypatch):
    monkeypatch.setattr(main, "DEBUG_ENABLED", False)
    resp = client.post("/api/_debug/failure", json={"mode": "always"})
    assert resp.status_code == 404


def test_always_failure_returns_503_payload(monkeypatch):
    monkeypatch.setattr(main, "DEBUG_ENABLED", True)
    set_mode = client.post("/api/_debug/failure", json={"mode": "always"})
    assert set_mode.status_code == 200
    try:
        resp = client.get("/api/rooms", params={"date": "2026-12-18"})
        assert resp.status_code == 503
        assert resp.json() == {
            "error": {
                "code": "ROOM_LIST_UNAVAILABLE",
                "message": "Room list is temporarily unavailable.",
            }
        }
    finally:
        client.post("/api/_debug/failure", json={"mode": "off"})


def test_next_failure_only_fails_once(monkeypatch):
    monkeypatch.setattr(main, "DEBUG_ENABLED", True)
    set_mode = client.post("/api/_debug/failure", json={"mode": "next"})
    assert set_mode.status_code == 200
    try:
        params = {"date": "2026-12-18"}
        assert client.get("/api/rooms", params=params).status_code == 503
        assert client.get("/api/rooms", params=params).status_code == 200
        assert client.get("/api/rooms", params=params).status_code == 200
    finally:
        client.post("/api/_debug/failure", json={"mode": "off"})


def test_invalid_debug_mode_returns_400(monkeypatch):
    monkeypatch.setattr(main, "DEBUG_ENABLED", True)
    resp = client.post("/api/_debug/failure", json={"mode": "sometimes"})
    assert resp.status_code == 400
    assert resp.json()["error"]["code"] == "INVALID_MODE"
