"""載入核心九章、可選擴充模組與模板定義，並建立空白／模板草稿。"""

from __future__ import annotations

import copy
import json
import secrets
from functools import lru_cache
from pathlib import Path
from typing import Any

from .errors import NotFoundError

SCHEMA_DIR = Path(__file__).resolve().parent / "schema"


def new_short_id() -> str:
    return secrets.token_hex(5)


@lru_cache(maxsize=1)
def load_core_schema() -> dict[str, Any]:
    return json.loads((SCHEMA_DIR / "core_chapters.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def load_modules_schema() -> dict[str, Any]:
    return json.loads((SCHEMA_DIR / "modules.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def load_templates_schema() -> dict[str, Any]:
    return json.loads((SCHEMA_DIR / "templates.json").read_text(encoding="utf-8"))


def get_chapters() -> list[dict[str, Any]]:
    return copy.deepcopy(load_core_schema()["chapters"])


def get_modules_map() -> dict[str, dict[str, Any]]:
    return {m["id"]: copy.deepcopy(m) for m in load_modules_schema()["modules"]}


def get_templates_map() -> dict[str, dict[str, Any]]:
    return {t["id"]: copy.deepcopy(t) for t in load_templates_schema()["templates"]}


def _blank_section(section_def: dict[str, Any], na_reason: str | None = None) -> dict[str, Any]:
    values = {f["key"]: "" for f in section_def.get("fields", [])}
    values["notes"] = ""
    lists = {lst["key"]: [] for lst in section_def.get("lists", [])}
    return {
        "na": na_reason is not None,
        "reason": na_reason or "",
        "values": values,
        "lists": lists,
    }


def create_blank_module_draft(module_id: str) -> dict[str, Any]:
    modules = get_modules_map()
    if module_id not in modules:
        raise NotFoundError(f"找不到擴充模組：{module_id}", code="MODULE_NOT_FOUND")
    return _blank_section(modules[module_id])


def create_template_draft(
    template_id: str = "blank",
    *,
    system: str = "",
    feature: str = "",
    purpose: str = "",
    author: str = "",
    version: str = "0.1.0",
    extra_modules: list[str] | None = None,
) -> dict[str, Any]:
    templates = get_templates_map()
    if template_id not in templates:
        raise NotFoundError(f"不支援的模板：{template_id}", code="TEMPLATE_NOT_FOUND")
    tpl = templates[template_id]
    modules_map = get_modules_map()

    enabled: list[str] = []
    for mod_id in list(tpl.get("defaultModules", [])) + list(extra_modules or []):
        if mod_id not in modules_map:
            raise NotFoundError(f"找不到擴充模組：{mod_id}", code="MODULE_NOT_FOUND")
        if mod_id not in enabled:
            enabled.append(mod_id)

    na_defaults: dict[str, str] = tpl.get("chapterNaDefaults", {})
    chapters = [
        _blank_section(ch, na_reason=na_defaults.get(ch["id"]))
        for ch in get_chapters()
    ]
    modules = {mod_id: _blank_section(modules_map[mod_id]) for mod_id in enabled}
    areas = [
        {"id": new_short_id(), "name": name, "json": "", "fields": []}
        for name in tpl.get("defaultAreas", ["資料清單", "目前狀態", "載入與錯誤狀態"])
    ]
    return {
        "schemaVersion": 1,
        "meta": {
            "system": system,
            "feature": feature,
            "purpose": purpose,
            "author": author,
            "version": version,
            "template": template_id,
        },
        "chapters": chapters,
        "enabledModules": enabled,
        "modules": modules,
        "areas": areas,
        "flow": {"nodes": [], "edges": [], "manual": False},
    }
