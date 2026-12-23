"""SpecFlow 本機檢視與匯出 CLI（純標準函式庫，不需啟動 MCP Client 即可檢查資料庫與匯出文件）。"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from .core.service import SpecFlowService
from .mcp_server import DEFAULT_DB_PATH


def main() -> None:
    parser = argparse.ArgumentParser(description="SpecFlow 本機管理 CLI")
    parser.add_argument("--db", default=os.environ.get("SPECFLOW_DB", str(DEFAULT_DB_PATH)), help="SQLite 資料庫路徑")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("init-db", help="初始化並套用 SQLite migration")
    sub.add_parser("list-profiles", help="列出所有帳戶 Profile")

    lp = sub.add_parser("list-projects", help="列出指定帳戶下的專案")
    lp.add_argument("--profile", default="default")

    dp = sub.add_parser("delete-project", help="永久刪除專案及其所有規格與凍結版本（不會刪除實作目錄）")
    dp.add_argument("--profile", default="default")
    dp.add_argument("--project", required=True)
    dp.add_argument("--confirm", required=True, help="再次輸入專案 slug，須與 --project 完全相同才會刪除")

    st = sub.add_parser("status", help="檢視指定規格的完成進度與驗證狀態")
    st.add_argument("--profile", default="default")
    st.add_argument("--project", required=True)
    st.add_argument("--spec", default="main")

    ex = sub.add_parser("export-version", help="匯出已凍結版本（INIT.md 或 SPEC.md）")
    ex.add_argument("--profile", default="default")
    ex.add_argument("--project", required=True)
    ex.add_argument("--spec", default="main")
    ex.add_argument("--version", type=int, required=True)
    ex.add_argument("--out", help="寫出檔案路徑；未指定時輸出至 stdout")

    args = parser.parse_args()
    if args.cmd == "delete-project" and args.confirm != args.project:
        parser.error("--confirm 與 --project 不一致，未刪除任何資料")
    svc = SpecFlowService(args.db)
    try:
        if args.cmd == "init-db":
            print(json.dumps({"ok": True, "db": str(Path(args.db).resolve())}, ensure_ascii=False))
        elif args.cmd == "list-profiles":
            print(json.dumps(svc.list_profiles(), ensure_ascii=False, indent=2))
        elif args.cmd == "list-projects":
            print(json.dumps(svc.list_projects(profile=args.profile), ensure_ascii=False, indent=2))
        elif args.cmd == "delete-project":
            deleted = svc.delete_project(profile=args.profile, slug=args.project)
            print(json.dumps({"ok": True, "deleted": deleted}, ensure_ascii=False, indent=2))
        elif args.cmd == "status":
            print(json.dumps(svc.get_spec_status(profile=args.profile, project=args.project, spec=args.spec), ensure_ascii=False, indent=2))
        elif args.cmd == "export-version":
            ver = svc.get_version(profile=args.profile, project=args.project, spec=args.spec, version_number=args.version)
            if args.out:
                out_path = Path(args.out)
                out_path.parent.mkdir(parents=True, exist_ok=True)
                out_path.write_text(ver["markdown"], encoding="utf-8")
                print(f"已匯出至 {out_path}")
            else:
                print(ver["markdown"])
    finally:
        svc.close()


if __name__ == "__main__":
    main()
