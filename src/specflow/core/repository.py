"""SQLite 持久化層：Profile 帳戶隔離 → Project → Spec → Version，附 Migration 與樂觀鎖。"""

from __future__ import annotations

import json
import re
import secrets
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .errors import ConflictError, NotFoundError, ValidationError

MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"
MIGRATION_NAME = re.compile(r"^(\d{4})_.+\.sql$")
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
SEMVER_RE = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def new_id() -> str:
    return secrets.token_hex(8)


def validate_slug(value: str, label: str = "slug") -> str:
    cleaned = str(value or "").strip().lower()
    if not SLUG_RE.match(cleaned):
        raise ValidationError(
            f"{label} 格式不正確（需為小寫英數字開頭，僅限 a-z、0-9、-、_，長度 1–64）：{value!r}",
            code="INVALID_SLUG",
        )
    return cleaned


def bump_semver(current: str | None, *, level: str = "patch") -> str:
    """依 MAJOR.MINOR.PATCH 規則進位（PATCH 滿 10 進 MINOR，MINOR 滿 10 進 MAJOR）。"""
    if not current:
        return "0.1.0"
    m = SEMVER_RE.match(current.strip())
    if not m:
        raise ValidationError(f"無效的 SemVer 格式（須為 MAJOR.MINOR.PATCH）：{current!r}", code="INVALID_SEMVER")
    major, minor, patch = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if level == "major":
        return f"{major + 1}.0.0"
    if level == "minor":
        minor += 1
        patch = 0
        if minor >= 10:
            major += 1
            minor = 0
        return f"{major}.{minor}.{patch}"
    patch += 1
    if patch >= 10:
        minor += 1
        patch = 0
        if minor >= 10:
            major += 1
            minor = 0
    return f"{major}.{minor}.{patch}"


def split_sql(sql: str) -> list[str]:
    def drop_comments(text: str) -> str:
        return "\n".join(ln for ln in text.splitlines() if not ln.strip().startswith("--")).strip()

    statements: list[str] = []
    buf = ""
    for piece in drop_comments(sql).split(";"):
        buf += piece + ";"
        if sqlite3.complete_statement(buf):
            stmt = drop_comments(buf)
            if stmt != ";":
                statements.append(stmt)
            buf = ""
    rest = drop_comments(buf[:-1])
    if rest:
        raise sqlite3.OperationalError(f"migration 結尾有不完整 SQL：{rest[:60]}")
    return statements


def migrate(db: sqlite3.Connection, directory: Path = MIGRATIONS_DIR) -> int:
    current = db.execute("PRAGMA user_version").fetchone()[0]
    files = sorted(
        (int(m.group(1)), f)
        for f in Path(directory).iterdir()
        if (m := MIGRATION_NAME.match(f.name))
    )
    for number, path in files:
        if number <= current:
            continue
        statements = split_sql(path.read_text(encoding="utf-8"))
        prev_isolation = db.isolation_level
        db.isolation_level = None
        try:
            db.execute("BEGIN")
            for stmt in statements:
                db.execute(stmt)
            db.execute(f"PRAGMA user_version = {number}")
            db.execute("COMMIT")
        except sqlite3.Error:
            db.execute("ROLLBACK")
            raise
        finally:
            db.isolation_level = prev_isolation
        current = number
    return current


class SpecFlowStore:
    """線程安全的 SQLite 儲存層，確保所有查詢皆嚴格隔離在 profile 範圍內。"""

    def __init__(self, db_path: str | Path):
        self.db_path = Path(db_path)
        if str(db_path) != ":memory:":
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.db = sqlite3.connect(str(db_path), check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys = ON")
        if str(db_path) != ":memory:":
            self.db.execute("PRAGMA journal_mode = WAL")
        migrate(self.db)
        self.ensure_profile("default", "預設個人帳戶")

    def close(self) -> None:
        with self.lock:
            self.db.close()

    # ---------- Profile ----------

    def ensure_profile(self, slug: str, display_name: str | None = None) -> dict[str, Any]:
        slug = validate_slug(slug, "profile slug")
        with self.lock, self.db:
            row = self.db.execute("SELECT * FROM profiles WHERE slug = ?", (slug,)).fetchone()
            if row:
                if display_name and display_name.strip() and display_name.strip() != row["display_name"]:
                    self.db.execute("UPDATE profiles SET display_name = ? WHERE id = ?", (display_name.strip(), row["id"]))
                    row = self.db.execute("SELECT * FROM profiles WHERE id = ?", (row["id"],)).fetchone()
                return self._profile_dict(row)
            pid = new_id()
            ts = utc_now()
            name = (display_name or slug).strip()
            self.db.execute(
                "INSERT INTO profiles (id, slug, display_name, created_at) VALUES (?, ?, ?, ?)",
                (pid, slug, name, ts),
            )
            return {"id": pid, "slug": slug, "displayName": name, "createdAt": ts}

    def get_profile(self, slug: str) -> dict[str, Any]:
        slug = validate_slug(slug, "profile slug")
        with self.lock:
            row = self.db.execute("SELECT * FROM profiles WHERE slug = ?", (slug,)).fetchone()
            if not row:
                raise NotFoundError(f"找不到帳戶 Profile：{slug}", code="PROFILE_NOT_FOUND")
            return self._profile_dict(row)

    def list_profiles(self) -> list[dict[str, Any]]:
        with self.lock:
            rows = self.db.execute("SELECT * FROM profiles ORDER BY created_at ASC").fetchall()
            return [self._profile_dict(r) for r in rows]

    @staticmethod
    def _profile_dict(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "id": row["id"],
            "slug": row["slug"],
            "displayName": row["display_name"],
            "createdAt": row["created_at"],
        }

    # ---------- Project ----------

    def create_project(
        self,
        profile_slug: str,
        slug: str,
        name: str,
        description: str = "",
        workspace_path: str = "",
    ) -> dict[str, Any]:
        profile = self.get_profile(profile_slug)
        slug = validate_slug(slug, "project slug")
        clean_name = str(name or "").strip()
        if not clean_name:
            raise ValidationError("專案名稱不可為空", code="EMPTY_PROJECT_NAME")
        ts = utc_now()
        pid = new_id()
        with self.lock, self.db:
            exists = self.db.execute(
                "SELECT 1 FROM projects WHERE profile_id = ? AND slug = ?", (profile["id"], slug)
            ).fetchone()
            if exists:
                raise ConflictError(f"帳戶 {profile_slug} 下已存在專案：{slug}", code="PROJECT_EXISTS")
            self.db.execute(
                """INSERT INTO projects (id, profile_id, slug, name, description, workspace_path, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (pid, profile["id"], slug, clean_name, description.strip(), workspace_path.strip(), ts, ts),
            )
        return {
            "id": pid,
            "profileSlug": profile["slug"],
            "slug": slug,
            "name": clean_name,
            "description": description.strip(),
            "workspacePath": workspace_path.strip(),
            "createdAt": ts,
            "updatedAt": ts,
        }

    def get_project(self, profile_slug: str, project_slug: str) -> dict[str, Any]:
        profile = self.get_profile(profile_slug)
        project_slug = validate_slug(project_slug, "project slug")
        with self.lock:
            row = self.db.execute(
                "SELECT * FROM projects WHERE profile_id = ? AND slug = ?",
                (profile["id"], project_slug),
            ).fetchone()
            if not row:
                raise NotFoundError(f"帳戶 {profile_slug} 下找不到專案：{project_slug}", code="PROJECT_NOT_FOUND")
            return self._project_dict(row, profile["slug"])

    def update_project(
        self,
        profile_slug: str,
        project_slug: str,
        *,
        name: str | None = None,
        description: str | None = None,
        workspace_path: str | None = None,
    ) -> dict[str, Any]:
        current = self.get_project(profile_slug, project_slug)
        next_name = current["name"] if name is None else str(name).strip()
        if not next_name:
            raise ValidationError("專案名稱不可為空", code="EMPTY_PROJECT_NAME")
        next_desc = current["description"] if description is None else str(description).strip()
        next_ws = current["workspacePath"] if workspace_path is None else str(workspace_path).strip()
        ts = utc_now()
        with self.lock, self.db:
            self.db.execute(
                "UPDATE projects SET name = ?, description = ?, workspace_path = ?, updated_at = ? WHERE id = ?",
                (next_name, next_desc, next_ws, ts, current["id"]),
            )
        return self.get_project(profile_slug, project_slug)

    def delete_project(self, profile_slug: str, project_slug: str) -> dict[str, Any]:
        """永久刪除專案；所屬規格與凍結版本由外鍵 ON DELETE CASCADE 一併移除。"""
        with self.lock, self.db:
            project = self.get_project(profile_slug, project_slug)
            self.db.execute("DELETE FROM projects WHERE id = ?", (project["id"],))
        return project

    def list_projects(self, profile_slug: str) -> list[dict[str, Any]]:
        profile = self.get_profile(profile_slug)
        with self.lock:
            rows = self.db.execute(
                "SELECT * FROM projects WHERE profile_id = ? ORDER BY updated_at DESC",
                (profile["id"],),
            ).fetchall()
            return [self._project_dict(r, profile["slug"]) for r in rows]

    @staticmethod
    def _project_dict(row: sqlite3.Row, profile_slug: str) -> dict[str, Any]:
        return {
            "id": row["id"],
            "profileSlug": profile_slug,
            "slug": row["slug"],
            "name": row["name"],
            "description": row["description"],
            "workspacePath": row["workspace_path"],
            "createdAt": row["created_at"],
            "updatedAt": row["updated_at"],
        }

    # ---------- Spec ----------

    def create_spec(
        self,
        profile_slug: str,
        project_slug: str,
        spec_slug: str,
        template_id: str,
        draft: dict[str, Any],
    ) -> dict[str, Any]:
        project = self.get_project(profile_slug, project_slug)
        spec_slug = validate_slug(spec_slug, "spec slug")
        ts = utc_now()
        sid = new_id()
        with self.lock, self.db:
            exists = self.db.execute(
                "SELECT 1 FROM specs WHERE project_id = ? AND slug = ?",
                (project["id"], spec_slug),
            ).fetchone()
            if exists:
                raise ConflictError(f"專案 {project_slug} 下已存在規格：{spec_slug}", code="SPEC_EXISTS")
            self.db.execute(
                """INSERT INTO specs (id, project_id, slug, template_id, stage, draft_json, revision, created_at, updated_at)
                   VALUES (?, ?, ?, ?, 'init', ?, 0, ?, ?)""",
                (sid, project["id"], spec_slug, template_id, json.dumps(draft, ensure_ascii=False), ts, ts),
            )
            self.db.execute("UPDATE projects SET updated_at = ? WHERE id = ?", (ts, project["id"]))
        return self.get_spec(profile_slug, project_slug, spec_slug)

    def _get_spec_row(self, profile_slug: str, project_slug: str, spec_slug: str) -> tuple[dict[str, Any], sqlite3.Row]:
        project = self.get_project(profile_slug, project_slug)
        spec_slug = validate_slug(spec_slug, "spec slug")
        row = self.db.execute(
            "SELECT * FROM specs WHERE project_id = ? AND slug = ?",
            (project["id"], spec_slug),
        ).fetchone()
        if not row:
            raise NotFoundError(
                f"專案 {profile_slug}/{project_slug} 下找不到規格：{spec_slug}",
                code="SPEC_NOT_FOUND",
            )
        return project, row

    def get_spec(self, profile_slug: str, project_slug: str, spec_slug: str) -> dict[str, Any]:
        with self.lock:
            project, row = self._get_spec_row(profile_slug, project_slug, spec_slug)
            return {
                "id": row["id"],
                "profileSlug": project["profileSlug"],
                "projectSlug": project["slug"],
                "workspacePath": project["workspacePath"],
                "slug": row["slug"],
                "templateId": row["template_id"],
                "stage": row["stage"],
                "revision": row["revision"],
                "draft": json.loads(row["draft_json"]),
                "createdAt": row["created_at"],
                "updatedAt": row["updated_at"],
            }

    def list_specs(self, profile_slug: str, project_slug: str) -> list[dict[str, Any]]:
        project = self.get_project(profile_slug, project_slug)
        with self.lock:
            rows = self.db.execute(
                "SELECT id, slug, template_id, stage, revision, created_at, updated_at FROM specs WHERE project_id = ? ORDER BY updated_at DESC",
                (project["id"],),
            ).fetchall()
            return [
                {
                    "id": r["id"],
                    "profileSlug": project["profileSlug"],
                    "projectSlug": project["slug"],
                    "slug": r["slug"],
                    "templateId": r["template_id"],
                    "stage": r["stage"],
                    "revision": r["revision"],
                    "createdAt": r["created_at"],
                    "updatedAt": r["updated_at"],
                }
                for r in rows
            ]

    def save_spec_draft(
        self,
        profile_slug: str,
        project_slug: str,
        spec_slug: str,
        revision: int,
        draft: dict[str, Any],
        *,
        stage: str | None = None,
    ) -> dict[str, Any]:
        ts = utc_now()
        with self.lock, self.db:
            project, row = self._get_spec_row(profile_slug, project_slug, spec_slug)
            if row["revision"] != revision:
                raise ConflictError(
                    f"草稿版本衝突：目前伺服器為 revision={row['revision']}，收到 revision={revision}。請先重新讀取最新草稿。",
                    code="REVISION_CONFLICT",
                )
            next_rev = revision + 1
            next_stage = stage or row["stage"]
            self.db.execute(
                "UPDATE specs SET draft_json = ?, revision = ?, stage = ?, updated_at = ? WHERE id = ?",
                (json.dumps(draft, ensure_ascii=False), next_rev, next_stage, ts, row["id"]),
            )
            self.db.execute("UPDATE projects SET updated_at = ? WHERE id = ?", (ts, project["id"]))
        return self.get_spec(profile_slug, project_slug, spec_slug)

    # ---------- Versions & Acceptance ----------

    def create_version(
        self,
        profile_slug: str,
        project_slug: str,
        spec_slug: str,
        revision: int,
        *,
        kind: str,
        semver: str,
        parent_version_id: str | None,
        draft: dict[str, Any],
        markdown: str,
        diff_summary: list[dict[str, str]],
        next_stage: str,
    ) -> dict[str, Any]:
        if kind not in ("init", "spec"):
            raise ValidationError(f"不支援的版本類型：{kind}", code="INVALID_VERSION_KIND")
        if not SEMVER_RE.match(semver):
            raise ValidationError(f"無效的 SemVer 格式（須為 MAJOR.MINOR.PATCH）：{semver!r}", code="INVALID_SEMVER")
        ts = utc_now()
        vid = new_id()
        with self.lock, self.db:
            project, row = self._get_spec_row(profile_slug, project_slug, spec_slug)
            if row["revision"] != revision:
                raise ConflictError(
                    f"草稿版本衝突：目前伺服器為 revision={row['revision']}，收到 revision={revision}。",
                    code="REVISION_CONFLICT",
                )
            last = self.db.execute(
                "SELECT MAX(version_number) AS max_num FROM spec_versions WHERE spec_id = ?",
                (row["id"],),
            ).fetchone()
            vnum = (last["max_num"] or 0) + 1
            self.db.execute(
                """INSERT INTO spec_versions
                   (id, spec_id, version_number, kind, semver, parent_version_id, draft_json, markdown, diff_summary_json, acceptance_json, acceptance_revision, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, '{}', 0, ?)""",
                (
                    vid,
                    row["id"],
                    vnum,
                    kind,
                    semver,
                    parent_version_id,
                    json.dumps(draft, ensure_ascii=False),
                    markdown,
                    json.dumps(diff_summary, ensure_ascii=False),
                    ts,
                ),
            )
            self.db.execute("UPDATE specs SET stage = ?, updated_at = ? WHERE id = ?", (next_stage, ts, row["id"]))
            self.db.execute("UPDATE projects SET updated_at = ? WHERE id = ?", (ts, project["id"]))
        return self.get_version(profile_slug, project_slug, spec_slug, vnum)

    def list_versions(self, profile_slug: str, project_slug: str, spec_slug: str) -> list[dict[str, Any]]:
        with self.lock:
            _, spec_row = self._get_spec_row(profile_slug, project_slug, spec_slug)
            rows = self.db.execute(
                """SELECT id, version_number, kind, semver, parent_version_id, acceptance_revision, created_at
                   FROM spec_versions WHERE spec_id = ? ORDER BY version_number DESC""",
                (spec_row["id"],),
            ).fetchall()
            return [
                {
                    "id": r["id"],
                    "versionNumber": r["version_number"],
                    "kind": r["kind"],
                    "semver": r["semver"],
                    "parentVersionId": r["parent_version_id"],
                    "acceptanceRevision": r["acceptance_revision"],
                    "createdAt": r["created_at"],
                }
                for r in rows
            ]

    def get_version(self, profile_slug: str, project_slug: str, spec_slug: str, version_number: int) -> dict[str, Any]:
        with self.lock:
            _, spec_row = self._get_spec_row(profile_slug, project_slug, spec_slug)
            row = self.db.execute(
                "SELECT * FROM spec_versions WHERE spec_id = ? AND version_number = ?",
                (spec_row["id"], version_number),
            ).fetchone()
            if not row:
                raise NotFoundError(f"找不到版本 v{version_number}", code="VERSION_NOT_FOUND")
            return {
                "id": row["id"],
                "versionNumber": row["version_number"],
                "kind": row["kind"],
                "semver": row["semver"],
                "parentVersionId": row["parent_version_id"],
                "draft": json.loads(row["draft_json"]),
                "markdown": row["markdown"],
                "diffSummary": json.loads(row["diff_summary_json"]),
                "acceptance": json.loads(row["acceptance_json"]),
                "acceptanceRevision": row["acceptance_revision"],
                "createdAt": row["created_at"],
            }

    def save_acceptance(
        self,
        profile_slug: str,
        project_slug: str,
        spec_slug: str,
        version_number: int,
        acceptance_revision: int,
        results: dict[str, dict[str, Any]],
    ) -> dict[str, Any]:
        with self.lock, self.db:
            _, spec_row = self._get_spec_row(profile_slug, project_slug, spec_slug)
            row = self.db.execute(
                "SELECT id, acceptance_revision, acceptance_json FROM spec_versions WHERE spec_id = ? AND version_number = ?",
                (spec_row["id"], version_number),
            ).fetchone()
            if not row:
                raise NotFoundError(f"找不到版本 v{version_number}", code="VERSION_NOT_FOUND")
            if row["acceptance_revision"] != acceptance_revision:
                raise ConflictError(
                    f"驗收紀錄版本衝突：目前為 acceptance_revision={row['acceptance_revision']}，收到 {acceptance_revision}。",
                    code="ACCEPTANCE_CONFLICT",
                )
            merged = json.loads(row["acceptance_json"])
            for cid, entry in results.items():
                status = entry.get("status", "not-run")
                if status not in ("not-run", "passed", "failed"):
                    raise ValidationError(f"無效的驗收狀態（僅支援 not-run / passed / failed）：{status}", code="INVALID_STATUS")
                merged[cid] = {
                    "status": status,
                    "actual": str(entry.get("actual") or ""),
                    "notes": str(entry.get("notes") or ""),
                }
            next_rev = acceptance_revision + 1
            self.db.execute(
                "UPDATE spec_versions SET acceptance_json = ?, acceptance_revision = ? WHERE id = ?",
                (json.dumps(merged, ensure_ascii=False), next_rev, row["id"]),
            )
        return {"acceptanceRevision": next_rev, "results": merged}
