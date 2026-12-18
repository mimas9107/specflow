"""後端 API 契約與失敗契約整合測試（SPEC Ch2 / Ch6 E1–E8 / Ch12）。"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from server.config import StartupRefused
from server.main import create_app

ENV_KEYS = (
    "EXPORT_DIR",
    "PORT",
    "ALLOWED_ORIGIN",
    "ENV",
    "MOCK_MODE",
    "EMPTY_EXPORT",
    "CORRUPT_EXPORT",
)


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for key in ENV_KEYS:
        monkeypatch.delenv(key, raising=False)


def make_case(cid: str, status: str, reason: str | None = None) -> dict:
    return {
        "id": cid,
        "title": f"測案 {cid}",
        "status": status,
        "failureReason": reason,
        "checkedAt": "2026-12-17T15:58:00Z",
    }


def write_run(directory: Path, run_id: str, created_at: str, cases: list[dict]) -> Path:
    payload = {
        "id": run_id,
        "name": f"{run_id} 驗收",
        "version": "0.1.3",
        "createdAt": created_at,
        "cases": cases,
    }
    path = directory / f"{run_id}.json"
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return path


@pytest.fixture
def export_dir(tmp_path: Path, monkeypatch) -> Path:
    write_run(
        tmp_path,
        "run-older",
        "2026-12-10T10:00:00Z",
        [make_case("TC-001", "passed")],
    )
    write_run(
        tmp_path,
        "run-newer",
        "2026-12-17T16:00:00Z",
        [
            make_case("TC-001", "passed"),
            make_case("TC-002", "passed"),
            make_case("TC-003", "passed"),
            make_case("TC-004", "failed", "預期 E409，實際回 500"),
            make_case("TC-005", "not-run"),
        ],
    )
    monkeypatch.setenv("EXPORT_DIR", str(tmp_path))
    return tmp_path


def client_for(export_dir: Path | None = None, **env: str) -> TestClient:
    if export_dir is not None:
        import os

        os.environ["EXPORT_DIR"] = str(export_dir)
    for key, value in env.items():
        import os

        os.environ[key] = value
    return TestClient(create_app())


# ---------------------------------------------------------------------------
# 正向契約
# ---------------------------------------------------------------------------


def test_runs_sorted_newest_first_and_shape(export_dir, monkeypatch):
    client = TestClient(create_app())
    res = client.get("/api/runs")
    assert res.status_code == 200
    runs = res.json()["runs"]
    assert [r["id"] for r in runs] == ["run-newer", "run-older"]
    assert set(runs[0].keys()) == {"id", "name", "version", "createdAt"}
    assert runs[0]["version"] == "0.1.3"


def test_summary_counts_and_pass_rate_rounded(export_dir):
    client = TestClient(create_app())
    res = client.get("/api/runs/run-newer/summary")
    assert res.status_code == 200
    assert res.json() == {
        "runId": "run-newer",
        "total": 5,
        "passed": 3,
        "failed": 1,
        "notRun": 1,
        "passRate": 0.6,
    }


def test_summary_pass_rate_rounds_to_3_decimals(export_dir):
    write_run(
        export_dir,
        "run-round",
        "2026-12-18T00:00:00Z",
        [make_case(f"TC-{i:03d}", "passed") for i in range(38)]
        + [make_case(f"TF-{i:03d}", "failed") for i in range(4)],
    )
    client = TestClient(create_app())
    res = client.get("/api/runs/run-round/summary")
    assert res.status_code == 200
    assert res.json()["passRate"] == 0.905  # 38/42 = 0.90476... → 0.905


def test_summary_zero_total_pass_rate_is_zero(export_dir):
    write_run(export_dir, "run-empty-cases", "2026-12-19T00:00:00Z", [])
    client = TestClient(create_app())
    res = client.get("/api/runs/run-empty-cases/summary")
    assert res.status_code == 200
    assert res.json() == {
        "runId": "run-empty-cases",
        "total": 0,
        "passed": 0,
        "failed": 0,
        "notRun": 0,
        "passRate": 0.0,
    }


def test_cases_returns_all_fields(export_dir):
    client = TestClient(create_app())
    res = client.get("/api/runs/run-newer/cases")
    assert res.status_code == 200
    cases = res.json()["cases"]
    assert len(cases) == 5
    failed = next(c for c in cases if c["id"] == "TC-004")
    assert failed == {
        "id": "TC-004",
        "title": "測案 TC-004",
        "status": "failed",
        "failureReason": "預期 E409，實際回 500",
        "checkedAt": "2026-12-17T15:58:00Z",
    }
    assert cases[0]["status"] in {"passed", "failed", "not-run"}


def test_no_cache_rereads_file_on_every_request(export_dir):
    client = TestClient(create_app())
    first = client.get("/api/runs/run-newer/cases").json()["cases"]
    assert len(first) == 5
    write_run(
        export_dir,
        "run-newer",
        "2026-12-17T16:00:00Z",
        [make_case("TC-001", "passed")],
    )
    second = client.get("/api/runs/run-newer/cases").json()["cases"]
    assert len(second) == 1


def test_cors_allows_configured_origin(export_dir, monkeypatch):
    monkeypatch.setenv("ALLOWED_ORIGIN", "http://localhost:5173")
    client = TestClient(create_app())
    res = client.get("/api/runs", headers={"Origin": "http://localhost:5173"})
    assert res.headers.get("access-control-allow-origin") == "http://localhost:5173"


# ---------------------------------------------------------------------------
# 404 與 503 失敗契約（統一 error envelope）
# ---------------------------------------------------------------------------


def assert_envelope(res, status: int, code: str):
    assert res.status_code == status
    body = res.json()
    assert set(body.keys()) == {"error"}
    assert set(body["error"].keys()) == {"code", "message"}
    assert body["error"]["code"] == code
    assert isinstance(body["error"]["message"], str) and body["error"]["message"]


def test_unknown_run_summary_404_envelope(export_dir):
    client = TestClient(create_app())
    assert_envelope(client.get("/api/runs/no-such-run/summary"), 404, "NOT_FOUND")


def test_unknown_run_cases_404_envelope(export_dir):
    client = TestClient(create_app())
    assert_envelope(client.get("/api/runs/no-such-run/cases"), 404, "NOT_FOUND")


def test_unset_export_dir_503(monkeypatch):
    monkeypatch.delenv("EXPORT_DIR", raising=False)
    client = TestClient(create_app())
    for path in ("/api/runs", "/api/runs/x/summary", "/api/runs/x/cases"):
        assert_envelope(client.get(path), 503, "SOURCE_UNAVAILABLE")


def test_missing_export_dir_503(tmp_path, monkeypatch):
    monkeypatch.setenv("EXPORT_DIR", str(tmp_path / "not-exist"))
    client = TestClient(create_app())
    assert_envelope(client.get("/api/runs"), 503, "SOURCE_UNAVAILABLE")


def test_corrupt_json_file_503(export_dir, monkeypatch):
    (export_dir / "broken.json").write_text("{ not valid json", encoding="utf-8")
    client = TestClient(create_app())
    for path in ("/api/runs", "/api/runs/run-newer/summary", "/api/runs/run-newer/cases"):
        assert_envelope(client.get(path), 503, "SOURCE_UNAVAILABLE")


def test_invalid_schema_file_503(tmp_path, monkeypatch):
    bad = {"id": "x", "name": "n", "version": "1", "createdAt": "2026-12-17T00:00:00Z"}
    bad["cases"] = [{"id": "TC-1", "title": "t", "status": "unknown", "failureReason": None, "checkedAt": "z"}]
    (tmp_path / "bad.json").write_text(json.dumps(bad), encoding="utf-8")
    monkeypatch.setenv("EXPORT_DIR", str(tmp_path))
    client = TestClient(create_app())
    assert_envelope(client.get("/api/runs"), 503, "SOURCE_UNAVAILABLE")


def test_empty_directory_returns_empty_runs_not_error(tmp_path, monkeypatch):
    monkeypatch.setenv("EXPORT_DIR", str(tmp_path))
    client = TestClient(create_app())
    res = client.get("/api/runs")
    assert res.status_code == 200
    assert res.json() == {"runs": []}
    # 空清單下任何 runId 都是 404
    assert_envelope(client.get("/api/runs/anything/summary"), 404, "NOT_FOUND")


# ---------------------------------------------------------------------------
# 測試用模擬開關（僅非生產環境；SPEC Ch12）
# ---------------------------------------------------------------------------


def test_mock_mode_503_on_all_endpoints(export_dir, monkeypatch):
    monkeypatch.setenv("MOCK_MODE", "503")
    client = TestClient(create_app())
    for path in ("/api/runs", "/api/runs/run-newer/summary", "/api/runs/run-newer/cases"):
        assert_envelope(client.get(path), 503, "SOURCE_UNAVAILABLE")


def test_empty_export_switch_returns_empty_runs(export_dir, monkeypatch):
    monkeypatch.setenv("EMPTY_EXPORT", "1")
    client = TestClient(create_app())
    res = client.get("/api/runs")
    assert res.status_code == 200
    assert res.json() == {"runs": []}


def test_corrupt_export_switch_503(export_dir, monkeypatch):
    monkeypatch.setenv("CORRUPT_EXPORT", "1")
    client = TestClient(create_app())
    assert_envelope(client.get("/api/runs/run-newer/cases"), 503, "SOURCE_UNAVAILABLE")


@pytest.mark.parametrize(
    "switch",
    [{"MOCK_MODE": "503"}, {"EMPTY_EXPORT": "1"}, {"CORRUPT_EXPORT": "1"}],
)
def test_production_refuses_debug_switches(monkeypatch, switch):
    monkeypatch.setenv("ENV", "production")
    for key, value in switch.items():
        monkeypatch.setenv(key, value)
    with pytest.raises(StartupRefused):
        create_app()


def test_production_without_switches_starts(export_dir, monkeypatch):
    monkeypatch.setenv("ENV", "production")
    client = TestClient(create_app())
    assert client.get("/api/runs").status_code == 200
