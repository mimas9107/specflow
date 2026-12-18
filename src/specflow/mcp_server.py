"""SpecFlow FastMCP Server（支援 stdio 本機模式與 streamable-http / sse 遠端模式）。"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any

from .core.service import SpecFlowService

DEFAULT_DB_PATH = Path.home() / ".specflow" / "specflow.sqlite3"


def _to_json(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2)


def create_mcp_server(
    db_path: str | Path | None = None,
    *,
    host: str = "127.0.0.1",
    port: int = 8020,
):
    """建立並回傳已註冊全部 Resources 與 Tools 的 FastMCP 實例。"""
    try:
        from mcp.server.fastmcp import FastMCP
    except ImportError as exc:
        raise RuntimeError(
            "尚未安裝 `mcp` 套件。請先於 specflow 目錄執行 `uv sync`（或安裝 mcp>=1.8.0,<2.0.0）。"
        ) from exc

    resolved_db = Path(db_path or os.environ.get("SPECFLOW_DB") or DEFAULT_DB_PATH)
    svc = SpecFlowService(resolved_db)
    mcp = FastMCP("specflow", host=host, port=port)

    # ---------- Resources ----------

    @mcp.resource("specflow://schema/chapters")
    def resource_schema_chapters() -> str:
        """核心九章與可選擴充模組完整 Schema 定義。"""
        return _to_json(svc.get_schema())

    @mcp.resource("specflow://templates")
    def resource_templates() -> str:
        """可用的專案規格起始模板清單。"""
        return _to_json(svc.list_templates())

    @mcp.resource("specflow://profiles/{profile}/projects")
    def resource_profile_projects(profile: str) -> str:
        """列出指定帳戶 Profile 下的所有專案。"""
        return _to_json(svc.list_projects(profile=profile))

    @mcp.resource("specflow://profiles/{profile}/projects/{project}/specs/{spec}/draft")
    def resource_spec_draft(profile: str, project: str, spec: str) -> str:
        """讀取指定規格的當前草稿、各章狀態與版本清單。"""
        return _to_json(svc.get_spec_draft(profile=profile, project=project, spec=spec))

    @mcp.resource("specflow://profiles/{profile}/projects/{project}/specs/{spec}/versions/{version_number}")
    def resource_spec_version(profile: str, project: str, spec: str, version_number: int) -> str:
        """讀取指定已凍結版本（INIT 或 SPEC）的完整資料與 Markdown。"""
        return _to_json(
            svc.get_version(profile=profile, project=project, spec=spec, version_number=int(version_number))
        )

    # ---------- Tools: Profiles & Projects ----------

    @mcp.tool()
    def profile_ensure(slug: str = "default", display_name: str = "") -> dict[str, Any]:
        """建立或取得帳戶 Profile（用於多帳戶與專案隔離，單人原型預設使用 default）。"""
        return svc.ensure_profile(slug=slug, display_name=display_name or None)

    @mcp.tool()
    def profile_list() -> list[dict[str, Any]]:
        """列出資料庫內所有帳戶 Profile。"""
        return svc.list_profiles()

    @mcp.tool()
    def project_create(
        slug: str,
        name: str,
        description: str = "",
        workspace_path: str = "",
        profile: str = "default",
    ) -> dict[str, Any]:
        """在指定帳戶 Profile 下建立新的軟體專案。"""
        return svc.create_project(
            profile=profile,
            slug=slug,
            name=name,
            description=description,
            workspace_path=workspace_path,
        )

    @mcp.tool()
    def project_update(
        slug: str,
        name: str | None = None,
        description: str | None = None,
        workspace_path: str | None = None,
        profile: str = "default",
    ) -> dict[str, Any]:
        """更新專案名稱、說明或綁定的本機實作目錄（workspace_path），供跨工具精準定位專案而不越界搜尋。"""
        return svc.update_project(
            profile=profile,
            slug=slug,
            name=name,
            description=description,
            workspace_path=workspace_path,
        )

    @mcp.tool()
    def project_list(profile: str = "default") -> list[dict[str, Any]]:
        """列出指定帳戶 Profile 下的所有專案。"""
        return svc.list_projects(profile=profile)

    # ---------- Tools: Spec Lifecycle ----------

    @mcp.tool()
    def spec_create(
        project: str,
        spec: str = "main",
        template: str = "blank",
        system: str = "",
        feature: str = "",
        purpose: str = "",
        author: str = "",
        extra_modules: list[str] | None = None,
        profile: str = "default",
    ) -> dict[str, Any]:
        """在專案下建立新的規格草稿。支援模板：blank、web_component、fullstack_service、backend_api。"""
        return svc.create_spec(
            profile=profile,
            project=project,
            spec=spec,
            template=template,
            system=system,
            feature=feature,
            purpose=purpose,
            author=author,
            extra_modules=extra_modules,
        )

    @mcp.tool()
    def spec_list(project: str, profile: str = "default") -> list[dict[str, Any]]:
        """列出指定專案底下的所有規格項目與目前階段。"""
        return svc.list_specs(profile=profile, project=project)

    @mcp.tool()
    def spec_get_status(project: str, spec: str = "main", profile: str = "default") -> dict[str, Any]:
        """取得規格目前階段、revision、九章與擴充模組完成進度，以及歷史版本摘要。"""
        return svc.get_spec_status(profile=profile, project=project, spec=spec)

    @mcp.tool()
    def spec_get_draft(project: str, spec: str = "main", profile: str = "default") -> dict[str, Any]:
        """讀取完整結構化草稿內容（進行 Stage 2 清洗審查或接續編修時使用）。"""
        return svc.get_spec_draft(profile=profile, project=project, spec=spec)

    @mcp.tool()
    def spec_update_meta(
        project: str,
        revision: int,
        system: str | None = None,
        feature: str | None = None,
        purpose: str | None = None,
        author: str | None = None,
        spec: str = "main",
        profile: str = "default",
    ) -> dict[str, Any]:
        """更新規格基本資訊（系統名稱、功能名稱、用途、作者），須帶入當前 revision。"""
        return svc.update_meta(
            profile=profile,
            project=project,
            spec=spec,
            revision=revision,
            system=system,
            feature=feature,
            purpose=purpose,
            author=author,
        )

    @mcp.tool()
    def spec_update_chapter(
        project: str,
        revision: int,
        chapter: int | str,
        na: bool | None = None,
        reason: str | None = None,
        values: dict[str, str] | None = None,
        lists: dict[str, list[dict[str, Any]]] | None = None,
        areas: list[dict[str, Any]] | None = None,
        flow: dict[str, Any] | None = None,
        spec: str = "main",
        profile: str = "default",
    ) -> dict[str, Any]:
        """原子更新核心九章之一（chapter 可傳 0–8 或章節 id，如 goal_scope、api_contract），須帶入當前 revision。"""
        return svc.update_chapter(
            profile=profile,
            project=project,
            spec=spec,
            revision=revision,
            chapter=chapter,
            na=na,
            reason=reason,
            values=values,
            lists=lists,
            areas=areas,
            flow=flow,
        )

    @mcp.tool()
    def spec_toggle_module(
        project: str,
        revision: int,
        module_id: str,
        enabled: bool,
        spec: str = "main",
        profile: str = "default",
    ) -> dict[str, Any]:
        """啟用或停用可選擴充模組（db_schema、architecture_deploy、testing_debug_strategy、nfr_security）。"""
        return svc.toggle_module(
            profile=profile,
            project=project,
            spec=spec,
            revision=revision,
            module_id=module_id,
            enabled=enabled,
        )

    @mcp.tool()
    def spec_update_module(
        project: str,
        revision: int,
        module_id: str,
        na: bool | None = None,
        reason: str | None = None,
        values: dict[str, str] | None = None,
        lists: dict[str, list[dict[str, Any]]] | None = None,
        spec: str = "main",
        profile: str = "default",
    ) -> dict[str, Any]:
        """更新已啟用的可選擴充模組內容（若尚未啟用會自動啟用）。"""
        return svc.update_module(
            profile=profile,
            project=project,
            spec=spec,
            revision=revision,
            module_id=module_id,
            na=na,
            reason=reason,
            values=values,
            lists=lists,
        )

    # ---------- Tools: Deterministic Derivers & Gate ----------

    @mcp.tool()
    def spec_derive_area_fields(
        project: str,
        revision: int,
        area_name_or_id: str,
        json_text: str,
        spec: str = "main",
        profile: str = "default",
    ) -> dict[str, Any]:
        """驗證 Ch3 資料區 JSON 並自動展開欄位路徑表（保留既有用途說明與手動可空型別如 string | null）。"""
        return svc.derive_area_fields(
            profile=profile,
            project=project,
            spec=spec,
            revision=revision,
            area_name_or_id=area_name_or_id,
            json_text=json_text,
        )

    @mcp.tool()
    def spec_sync_flow(project: str, revision: int, spec: str = "main", profile: str = "default") -> dict[str, Any]:
        """依 Ch5 操作規則自動產生流程圖節點、邊與 Mermaid 語法。"""
        return svc.sync_flow(profile=profile, project=project, spec=spec, revision=revision)

    @mcp.tool()
    def spec_validate(project: str, spec: str = "main", profile: str = "default") -> dict[str, Any]:
        """執行第 10 項靜態格式閘門與跨章節結構性建議（回傳 blocking errors 與 Stage 2 warnings）。"""
        return svc.validate_spec(profile=profile, project=project, spec=spec)

    # ---------- Tools: Freeze & Acceptance ----------

    @mcp.tool()
    def spec_freeze_init(
        project: str,
        revision: int,
        semver: str | None = None,
        force: bool = False,
        spec: str = "main",
        profile: str = "default",
    ) -> dict[str, Any]:
        """凍結 Stage 1 初稿版本並編譯產出 INIT.md Markdown。"""
        return svc.freeze_version(
            profile=profile,
            project=project,
            spec=spec,
            revision=revision,
            kind="init",
            semver=semver,
            force=force,
        )

    @mcp.tool()
    def spec_freeze_spec(
        project: str,
        revision: int,
        semver: str | None = None,
        parent_version_number: int | None = None,
        diff_summary: list[dict[str, str]] | None = None,
        force: bool = False,
        spec: str = "main",
        profile: str = "default",
    ) -> dict[str, Any]:
        """凍結經 Stage 2 語意清洗與討論後的正式規格版本，並編譯產出含差異附錄的 SPEC.md。"""
        return svc.freeze_version(
            profile=profile,
            project=project,
            spec=spec,
            revision=revision,
            kind="spec",
            semver=semver,
            parent_version_number=parent_version_number,
            diff_summary=diff_summary,
            force=force,
        )

    @mcp.tool()
    def spec_list_versions(
        project: str,
        spec: str = "main",
        profile: str = "default",
    ) -> list[dict[str, Any]]:
        """列出指定規格的所有已凍結版本摘要（versionNumber、kind、semver、建立時間）。"""
        return svc.list_versions(profile=profile, project=project, spec=spec)

    @mcp.tool()
    def spec_get_version(
        project: str,
        version_number: int,
        spec: str = "main",
        profile: str = "default",
    ) -> dict[str, Any]:
        """讀取指定凍結版本（INIT 或 SPEC）的完整資料、差異附錄與 Markdown 內容（供直接檢視或寫出檔案）。"""
        ver = svc.get_version(
            profile=profile,
            project=project,
            spec=spec,
            version_number=version_number,
        )
        return {
            **ver,
            "suggestedFilename": "SPEC.md" if ver["kind"] == "spec" else "INIT.md",
        }

    @mcp.tool()
    def spec_acceptance_list(
        project: str,
        version_number: int,
        spec: str = "main",
        profile: str = "default",
    ) -> dict[str, Any]:
        """讀取指定凍結版本的 Ch8 驗收測案清單與目前通過／失敗／未測統計。"""
        return svc.get_acceptance(profile=profile, project=project, spec=spec, version_number=version_number)

    @mcp.tool()
    def spec_acceptance_record(
        project: str,
        version_number: int,
        acceptance_revision: int,
        results: dict[str, dict[str, Any]],
        spec: str = "main",
        profile: str = "default",
    ) -> dict[str, Any]:
        """回寫實作後驗收結果（results 格式：{case_id: {status: passed|failed|not-run, actual, notes}}）。"""
        return svc.record_acceptance(
            profile=profile,
            project=project,
            spec=spec,
            version_number=version_number,
            acceptance_revision=acceptance_revision,
            results=results,
        )

    @mcp.tool()
    def spec_export_test_report(
        project: str,
        version_number: int,
        report_date: str | None = None,
        spec: str = "main",
        profile: str = "default",
    ) -> dict[str, Any]:
        """依指定版本的驗收紀錄產出標準 TEST-YYYYMMDD.md 測試報告。"""
        return svc.export_test_report(
            profile=profile,
            project=project,
            spec=spec,
            version_number=version_number,
            report_date=report_date,
        )

    return mcp


def main() -> None:
    parser = argparse.ArgumentParser(description="SpecFlow MCP Server")
    parser.add_argument("--db", default=os.environ.get("SPECFLOW_DB", str(DEFAULT_DB_PATH)), help="SQLite 資料庫路徑")
    parser.add_argument(
        "--transport",
        choices=("stdio", "streamable-http", "sse"),
        default="stdio",
        help="MCP 傳輸協定（本機單人預設 stdio；遠端服務可用 streamable-http 或 sse）",
    )
    parser.add_argument("--host", default="127.0.0.1", help="HTTP/SSE 模式監聽位址")
    parser.add_argument("--port", type=int, default=8020, help="HTTP/SSE 模式監聽埠口")
    args = parser.parse_args()

    mcp = create_mcp_server(db_path=args.db, host=args.host, port=args.port)
    mcp.run(transport=args.transport)


if __name__ == "__main__":
    main()
