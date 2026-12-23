"""SpecFlow 應用服務層（MCP Server、CLI 與未來 FastAPI Service 共用的單一業務入口）。"""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

from .compiler import compile_markdown, compile_test_report, extract_acceptance_cases
from .derivers import derive_area_fields, flow_from_rules, flow_to_mermaid, locate_json_error
from .errors import NotFoundError, ValidationError
from .repository import SpecFlowStore, bump_semver
from .schema_loader import (
    create_blank_module_draft,
    create_template_draft,
    get_chapters,
    get_modules_map,
    get_templates_map,
    load_core_schema,
    new_short_id,
)
from .validators import find_issues, section_statuses


def _resolve_chapter_index(chapter: int | str) -> int:
    chapters = get_chapters()
    if isinstance(chapter, int):
        if 0 <= chapter < len(chapters):
            return chapter
        raise ValidationError(f"章節索引超出範圍（應為 0–{len(chapters) - 1}）：{chapter}", code="INVALID_CHAPTER")
    key = str(chapter).strip()
    if key.isdigit():
        return _resolve_chapter_index(int(key))
    for idx, ch in enumerate(chapters):
        if ch["id"] == key:
            return idx
    raise NotFoundError(f"找不到章節：{chapter}", code="CHAPTER_NOT_FOUND")


def _normalize_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    normalized: list[dict[str, Any]] = []
    for row in rows:
        item = dict(row)
        if not item.get("id"):
            item["id"] = new_short_id()
        normalized.append({k: ("" if v is None else str(v)) for k, v in item.items()})
    return normalized


class SpecFlowService:
    """高階規格工作流服務，對外提供純 dict/JSON 介面。"""

    def __init__(self, db_path: str | Path):
        self.store = SpecFlowStore(db_path)

    def close(self) -> None:
        self.store.close()

    # ---------- Schema & Templates ----------

    def get_schema(self) -> dict[str, Any]:
        return {
            "core": load_core_schema(),
            "modules": list(get_modules_map().values()),
        }

    def list_templates(self) -> list[dict[str, Any]]:
        return list(get_templates_map().values())

    # ---------- Profiles & Projects ----------

    def ensure_profile(self, slug: str = "default", display_name: str | None = None) -> dict[str, Any]:
        return self.store.ensure_profile(slug, display_name)

    def list_profiles(self) -> list[dict[str, Any]]:
        return self.store.list_profiles()

    def create_project(
        self,
        *,
        slug: str,
        name: str,
        description: str = "",
        workspace_path: str = "",
        profile: str = "default",
    ) -> dict[str, Any]:
        return self.store.create_project(profile, slug, name, description, workspace_path)

    def update_project(
        self,
        *,
        slug: str,
        name: str | None = None,
        description: str | None = None,
        workspace_path: str | None = None,
        profile: str = "default",
    ) -> dict[str, Any]:
        return self.store.update_project(
            profile,
            slug,
            name=name,
            description=description,
            workspace_path=workspace_path,
        )

    def delete_project(self, *, slug: str, profile: str = "default") -> dict[str, Any]:
        return self.store.delete_project(profile, slug)

    def list_projects(self, profile: str = "default") -> list[dict[str, Any]]:
        return self.store.list_projects(profile)

    # ---------- Spec CRUD ----------

    def create_spec(
        self,
        *,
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
        draft = create_template_draft(
            template,
            system=system,
            feature=feature,
            purpose=purpose,
            author=author,
            version="0.1.0",
            extra_modules=extra_modules,
        )
        created = self.store.create_spec(profile, project, spec, template, draft)
        return {
            **created,
            "status": section_statuses(created["draft"]),
        }

    def list_specs(self, *, project: str, profile: str = "default") -> list[dict[str, Any]]:
        return self.store.list_specs(profile, project)

    def get_spec_draft(self, *, project: str, spec: str = "main", profile: str = "default") -> dict[str, Any]:
        record = self.store.get_spec(profile, project, spec)
        return {
            **record,
            "status": section_statuses(record["draft"]),
            "versions": self.store.list_versions(profile, project, spec),
        }

    def get_spec_status(self, *, project: str, spec: str = "main", profile: str = "default") -> dict[str, Any]:
        record = self.store.get_spec(profile, project, spec)
        return {
            "profileSlug": record["profileSlug"],
            "projectSlug": record["projectSlug"],
            "workspacePath": record["workspacePath"],
            "slug": record["slug"],
            "templateId": record["templateId"],
            "stage": record["stage"],
            "revision": record["revision"],
            "meta": record["draft"].get("meta", {}),
            "enabledModules": record["draft"].get("enabledModules", []),
            "status": section_statuses(record["draft"]),
            "versions": self.store.list_versions(profile, project, spec),
        }

    # ---------- Draft Editing ----------

    def update_meta(
        self,
        *,
        project: str,
        revision: int,
        system: str | None = None,
        feature: str | None = None,
        purpose: str | None = None,
        author: str | None = None,
        spec: str = "main",
        profile: str = "default",
    ) -> dict[str, Any]:
        record = self.store.get_spec(profile, project, spec)
        draft = copy.deepcopy(record["draft"])
        meta = draft.setdefault("meta", {})
        for key, val in (("system", system), ("feature", feature), ("purpose", purpose), ("author", author)):
            if val is not None:
                meta[key] = val
        updated = self.store.save_spec_draft(profile, project, spec, revision, draft)
        return {"revision": updated["revision"], "meta": updated["draft"]["meta"], "status": section_statuses(updated["draft"])}

    def update_chapter(
        self,
        *,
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
        idx = _resolve_chapter_index(chapter)
        record = self.store.get_spec(profile, project, spec)
        draft = copy.deepcopy(record["draft"])
        ch_data = draft["chapters"][idx]

        if na is not None:
            ch_data["na"] = bool(na)
        if reason is not None:
            ch_data["reason"] = str(reason)
        if values is not None:
            ch_values = ch_data.setdefault("values", {})
            for k, v in values.items():
                ch_values[k] = "" if v is None else str(v)
        if lists is not None:
            ch_lists = ch_data.setdefault("lists", {})
            for lst_key, rows in lists.items():
                ch_lists[lst_key] = _normalize_rows(rows)
        if areas is not None:
            normalized_areas = []
            for area in areas:
                item = copy.deepcopy(area)
                if not item.get("id"):
                    item["id"] = new_short_id()
                item.setdefault("name", "")
                item.setdefault("json", "")
                item.setdefault("fields", [])
                normalized_areas.append(item)
            draft["areas"] = normalized_areas
        if flow is not None:
            draft["flow"] = flow

        next_stage = "refining" if record["stage"] == "frozen" else record["stage"]
        updated = self.store.save_spec_draft(profile, project, spec, revision, draft, stage=next_stage)
        return {
            "revision": updated["revision"],
            "stage": updated["stage"],
            "chapterIndex": idx,
            "chapterId": get_chapters()[idx]["id"],
            "status": section_statuses(updated["draft"]),
        }

    def toggle_module(
        self,
        *,
        project: str,
        revision: int,
        module_id: str,
        enabled: bool,
        spec: str = "main",
        profile: str = "default",
    ) -> dict[str, Any]:
        modules_map = get_modules_map()
        if module_id not in modules_map:
            raise NotFoundError(f"找不到擴充模組：{module_id}", code="MODULE_NOT_FOUND")
        record = self.store.get_spec(profile, project, spec)
        draft = copy.deepcopy(record["draft"])
        enabled_list: list[str] = list(draft.get("enabledModules") or [])
        modules_data: dict[str, Any] = draft.setdefault("modules", {})

        if enabled:
            if module_id not in enabled_list:
                enabled_list.append(module_id)
            if module_id not in modules_data:
                modules_data[module_id] = create_blank_module_draft(module_id)
        else:
            enabled_list = [m for m in enabled_list if m != module_id]
        draft["enabledModules"] = enabled_list

        updated = self.store.save_spec_draft(profile, project, spec, revision, draft)
        return {
            "revision": updated["revision"],
            "enabledModules": updated["draft"]["enabledModules"],
            "status": section_statuses(updated["draft"]),
        }

    def update_module(
        self,
        *,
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
        modules_map = get_modules_map()
        if module_id not in modules_map:
            raise NotFoundError(f"找不到擴充模組：{module_id}", code="MODULE_NOT_FOUND")
        record = self.store.get_spec(profile, project, spec)
        draft = copy.deepcopy(record["draft"])
        if module_id not in (draft.get("enabledModules") or []):
            draft.setdefault("enabledModules", []).append(module_id)
        mod_data = draft.setdefault("modules", {}).setdefault(module_id, create_blank_module_draft(module_id))

        if na is not None:
            mod_data["na"] = bool(na)
        if reason is not None:
            mod_data["reason"] = str(reason)
        if values is not None:
            m_values = mod_data.setdefault("values", {})
            for k, v in values.items():
                m_values[k] = "" if v is None else str(v)
        if lists is not None:
            m_lists = mod_data.setdefault("lists", {})
            for lst_key, rows in lists.items():
                m_lists[lst_key] = _normalize_rows(rows)

        updated = self.store.save_spec_draft(profile, project, spec, revision, draft)
        return {
            "revision": updated["revision"],
            "moduleId": module_id,
            "status": section_statuses(updated["draft"]),
        }

    # ---------- Deterministic Derivers ----------

    def derive_area_fields(
        self,
        *,
        project: str,
        revision: int,
        area_name_or_id: str,
        json_text: str,
        spec: str = "main",
        profile: str = "default",
    ) -> dict[str, Any]:
        err = locate_json_error(json_text)
        if err:
            raise ValidationError(f"JSON 格式錯誤：{err['message']}", code="INVALID_JSON", details=[err])
        record = self.store.get_spec(profile, project, spec)
        draft = copy.deepcopy(record["draft"])
        areas: list[dict[str, Any]] = draft.setdefault("areas", [])

        target = next((a for a in areas if a.get("id") == area_name_or_id or a.get("name") == area_name_or_id), None)
        if target is None:
            target = {"id": new_short_id(), "name": area_name_or_id, "json": "", "fields": []}
            areas.append(target)

        target["json"] = json_text
        target["fields"] = derive_area_fields(json_text, target.get("fields"))

        updated = self.store.save_spec_draft(profile, project, spec, revision, draft)
        return {
            "revision": updated["revision"],
            "area": target,
            "status": section_statuses(updated["draft"]),
        }

    def sync_flow(
        self,
        *,
        project: str,
        revision: int,
        spec: str = "main",
        profile: str = "default",
    ) -> dict[str, Any]:
        record = self.store.get_spec(profile, project, spec)
        draft = copy.deepcopy(record["draft"])
        rules = (draft["chapters"][4].get("lists") or {}).get("rules") or []
        flow = flow_from_rules(rules)
        draft["flow"] = flow
        updated = self.store.save_spec_draft(profile, project, spec, revision, draft)
        return {
            "revision": updated["revision"],
            "flow": flow,
            "mermaid": flow_to_mermaid(flow),
        }

    # ---------- Validation & Freeze ----------

    def validate_spec(self, *, project: str, spec: str = "main", profile: str = "default") -> dict[str, Any]:
        record = self.store.get_spec(profile, project, spec)
        report = find_issues(record["draft"])
        return {
            "revision": record["revision"],
            "stage": record["stage"],
            "status": section_statuses(record["draft"]),
            **report,
        }

    def freeze_version(
        self,
        *,
        project: str,
        revision: int,
        kind: str = "init",
        semver: str | None = None,
        parent_version_number: int | None = None,
        diff_summary: list[dict[str, str]] | None = None,
        force: bool = False,
        spec: str = "main",
        profile: str = "default",
    ) -> dict[str, Any]:
        if kind not in ("init", "spec"):
            raise ValidationError(f"版本類型必須為 init 或 spec：{kind}", code="INVALID_VERSION_KIND")
        record = self.store.get_spec(profile, project, spec)
        draft = copy.deepcopy(record["draft"])
        report = find_issues(draft)

        if report["errors"] and not force:
            raise ValidationError(
                f"規格尚有 {len(report['errors'])} 項未通過第 10 項靜態檢查，請修正後再凍結版本。",
                code="SPEC_INCOMPLETE",
                details=report["errors"],
            )
        if kind == "spec" and not report["ok_for_spec"] and not force:
            open_q = [w for w in report["warnings"] if w["code"] == "OPEN_QUESTIONS_REMAIN"]
            raise ValidationError(
                "第 9 章仍有未收斂的待確認事項（open_questions），請清洗結案或明確設定 force=True 後再凍結正式 SPEC.md。",
                code="OPEN_QUESTIONS_UNRESOLVED",
                details=open_q,
            )

        existing_versions = self.store.list_versions(profile, project, spec)
        latest_semver = existing_versions[0]["semver"] if existing_versions else None
        chosen_semver = semver or (
            "0.1.0"
            if not latest_semver
            else bump_semver(latest_semver, level="minor" if kind == "spec" else "patch")
        )

        parent_id: str | None = None
        parent_semver: str | None = None
        if parent_version_number is not None:
            parent_ver = self.store.get_version(profile, project, spec, parent_version_number)
            parent_id = parent_ver["id"]
            parent_semver = parent_ver["semver"]
        elif kind == "spec":
            # 自動關聯最近一個 init 版本以利追溯
            latest_init = next((v for v in existing_versions if v["kind"] == "init"), None)
            if latest_init:
                parent_id = latest_init["id"]
                parent_semver = latest_init["semver"]

        draft.setdefault("meta", {})["version"] = chosen_semver
        markdown = compile_markdown(
            draft,
            kind=kind,
            semver=chosen_semver,
            parent_semver=parent_semver,
            diff_summary=diff_summary,
        )
        next_stage = "frozen" if kind == "spec" else "refining"
        version = self.store.create_version(
            profile,
            project,
            spec,
            revision,
            kind=kind,
            semver=chosen_semver,
            parent_version_id=parent_id,
            draft=draft,
            markdown=markdown,
            diff_summary=diff_summary or [],
            next_stage=next_stage,
        )
        return {
            "version": version,
            "warnings": report["warnings"],
            "suggestedFilename": "SPEC.md" if kind == "spec" else "INIT.md",
        }

    def list_versions(self, *, project: str, spec: str = "main", profile: str = "default") -> list[dict[str, Any]]:
        return self.store.list_versions(profile, project, spec)

    def get_version(
        self,
        *,
        project: str,
        version_number: int,
        spec: str = "main",
        profile: str = "default",
    ) -> dict[str, Any]:
        return self.store.get_version(profile, project, spec, version_number)

    # ---------- Stage 3: Acceptance ----------

    def get_acceptance(
        self,
        *,
        project: str,
        version_number: int,
        spec: str = "main",
        profile: str = "default",
    ) -> dict[str, Any]:
        ver = self.store.get_version(profile, project, spec, version_number)
        cases = extract_acceptance_cases(ver["draft"])
        saved = ver["acceptance"]
        checklist = []
        counts = {"total": len(cases), "passed": 0, "failed": 0, "not-run": 0}
        for c in cases:
            rec = saved.get(c["id"]) or {"status": "not-run", "actual": "", "notes": ""}
            st = rec.get("status", "not-run")
            counts[st if st in counts else "not-run"] += 1
            checklist.append({**c, "result": rec})
        return {
            "versionNumber": ver["versionNumber"],
            "kind": ver["kind"],
            "semver": ver["semver"],
            "acceptanceRevision": ver["acceptanceRevision"],
            "counts": counts,
            "cases": checklist,
        }

    def record_acceptance(
        self,
        *,
        project: str,
        version_number: int,
        acceptance_revision: int,
        results: dict[str, dict[str, Any]],
        spec: str = "main",
        profile: str = "default",
    ) -> dict[str, Any]:
        self.store.save_acceptance(profile, project, spec, version_number, acceptance_revision, results)
        return self.get_acceptance(project=project, version_number=version_number, spec=spec, profile=profile)

    def export_test_report(
        self,
        *,
        project: str,
        version_number: int,
        report_date: str | None = None,
        spec: str = "main",
        profile: str = "default",
    ) -> dict[str, Any]:
        from datetime import datetime, timezone

        ver = self.store.get_version(profile, project, spec, version_number)
        cases = extract_acceptance_cases(ver["draft"])
        feature = (ver["draft"].get("meta") or {}).get("feature") or spec
        raw_date = (report_date or datetime.now(timezone.utc).strftime("%Y%m%d")).replace("-", "").replace("/", "")
        md = compile_test_report(
            feature=feature,
            semver=ver["semver"],
            version_kind=ver["kind"],
            cases=cases,
            results=ver["acceptance"],
            report_date=raw_date,
        )
        return {
            "versionNumber": ver["versionNumber"],
            "semver": ver["semver"],
            "suggestedFilename": f"TEST-{raw_date}.md",
            "markdown": md,
        }
