"""第 10 項靜態閘門檢查與跨章節結構性警告（區分 blocking errors 與 Stage 2 advisories）。"""

from __future__ import annotations

import re
from typing import Any

from .derivers import locate_json_error
from .schema_loader import get_chapters, get_modules_map

PLACEHOLDER_RE = re.compile(r"【待填】|\[待填\]|TODO", re.IGNORECASE)


def _check_value(
    issues: list[dict[str, Any]],
    *,
    scope: str,
    section_id: str,
    field_key: str,
    label: str,
    value: str,
    optional: bool = False,
    is_json: bool = False,
) -> None:
    text = str(value or "")
    if not optional and (not text.strip() or PLACEHOLDER_RE.search(text)):
        issues.append(
            {
                "scope": scope,
                "section": section_id,
                "field": field_key,
                "message": f"請填寫{label}",
                "format": False,
            }
        )
    if is_json and text.strip():
        err = locate_json_error(text)
        if err:
            issues.append(
                {
                    "scope": scope,
                    "section": section_id,
                    "field": field_key,
                    "message": f"{label}：{err['message']}",
                    "format": True,
                }
            )


def _validate_section(
    issues: list[dict[str, Any]],
    *,
    scope: str,
    section_def: dict[str, Any],
    data: dict[str, Any],
) -> None:
    section_id = section_def["id"]
    if data.get("na"):
        if not str(data.get("reason") or "").strip():
            issues.append(
                {
                    "scope": scope,
                    "section": section_id,
                    "field": "reason",
                    "message": "標記為不適用時，請填寫不適用原因",
                    "format": False,
                }
            )
        return

    values = data.get("values") or {}
    for field in section_def.get("fields", []):
        _check_value(
            issues,
            scope=scope,
            section_id=section_id,
            field_key=field["key"],
            label=field["label"],
            value=values.get(field["key"], ""),
            optional=bool(field.get("optional", False)),
            is_json=bool(field.get("isJson", False)),
        )

    lists_data = data.get("lists") or {}
    for lst in section_def.get("lists", []):
        skip_cond = lst.get("skipWhenField")
        if skip_cond and values.get(skip_cond["key"]) == skip_cond["equals"]:
            continue
        rows = lists_data.get(lst["key"]) or []
        if not rows:
            issues.append(
                {
                    "scope": scope,
                    "section": section_id,
                    "field": lst["key"],
                    "message": f"請新增{lst['label']}",
                    "format": False,
                }
            )
            continue
        for idx, row in enumerate(rows):
            row_id = row.get("id", str(idx))
            for field in lst.get("fields", []):
                _check_value(
                    issues,
                    scope=scope,
                    section_id=section_id,
                    field_key=f"{lst['key']}-{row_id}-{field['key']}",
                    label=f"{lst['label']} {idx + 1} 的{field['label']}",
                    value=row.get(field["key"], ""),
                    optional=bool(field.get("optional", False)),
                    is_json=bool(field.get("isJson", False)),
                )


def find_issues(draft: dict[str, Any]) -> dict[str, Any]:
    """檢查整份草稿（核心九章 + 啟用模組），回傳阻斷 errors 與清洗建議 warnings。"""
    errors: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []

    meta = draft.get("meta") or {}
    if not str(meta.get("feature") or "").strip():
        errors.append(
            {
                "scope": "meta",
                "section": "meta",
                "field": "feature",
                "message": "請填寫本次功能名稱（meta.feature）",
                "format": False,
            }
        )

    chapters_schema = get_chapters()
    chapters_data = draft.get("chapters") or []
    for idx, chapter_def in enumerate(chapters_schema):
        data = chapters_data[idx] if idx < len(chapters_data) else {}
        _validate_section(errors, scope="chapter", section_def=chapter_def, data=data)

        # Ch3 資料區（areas）檢查
        if chapter_def.get("hasAreas") and not data.get("na"):
            areas = draft.get("areas") or []
            if not areas:
                errors.append(
                    {
                        "scope": "chapter",
                        "section": chapter_def["id"],
                        "field": "areas",
                        "message": "請新增至少一個資料區",
                        "format": False,
                    }
                )
            for area in areas:
                aid = area.get("id", "unknown")
                aname = str(area.get("name") or "")
                ajson = str(area.get("json") or "")
                _check_value(
                    errors,
                    scope="chapter",
                    section_id=chapter_def["id"],
                    field_key=f"area-{aid}-name",
                    label="資料區名稱",
                    value=aname,
                )
                _check_value(
                    errors,
                    scope="chapter",
                    section_id=chapter_def["id"],
                    field_key=f"area-{aid}-json",
                    label=f"{aname or '資料區'} JSON",
                    value=ajson,
                    is_json=True,
                )
                if ajson.strip() and locate_json_error(ajson) is None:
                    seen_paths: set[str] = set()
                    for f_idx, f_def in enumerate(area.get("fields") or []):
                        fpath = str(f_def.get("path") or "")
                        if fpath in seen_paths:
                            errors.append(
                                {
                                    "scope": "chapter",
                                    "section": chapter_def["id"],
                                    "field": f"area-{aid}-field-{f_idx}",
                                    "message": f"欄位路徑重複：{fpath}",
                                    "format": True,
                                }
                            )
                        seen_paths.add(fpath)
                        _check_value(
                            errors,
                            scope="chapter",
                            section_id=chapter_def["id"],
                            field_key=f"area-{aid}-field-{f_idx}",
                            label="欄位路徑",
                            value=fpath,
                        )
                        _check_value(
                            errors,
                            scope="chapter",
                            section_id=chapter_def["id"],
                            field_key=f"area-{aid}-description-{f_idx}",
                            label=f"{fpath or '欄位'} 的用途",
                            value=f_def.get("description", ""),
                        )
                        if str(f_def.get("type") or "") in ("null", "空值"):
                            warnings.append(
                                {
                                    "code": "NULLABLE_TYPE_REVIEW",
                                    "section": chapter_def["id"],
                                    "message": f"欄位 `{fpath}` 型別目前為 `{f_def.get('type')}`，請確認是否應改寫為可空型別（例如 `string | null`）。",
                                }
                            )

    # 啟用的可選擴充模組檢查
    modules_map = get_modules_map()
    modules_data = draft.get("modules") or {}
    for mod_id in draft.get("enabledModules") or []:
        if mod_id not in modules_map:
            errors.append(
                {
                    "scope": "module",
                    "section": mod_id,
                    "field": "module",
                    "message": f"未知的擴充模組：{mod_id}",
                    "format": True,
                }
            )
            continue
        _validate_section(errors, scope="module", section_def=modules_map[mod_id], data=modules_data.get(mod_id, {}))

    # 跨章節結構性建議（Stage 1/2 細項與清洗重點）
    if len(chapters_data) >= 9:
        ch2_values = chapters_data[1].get("values") or {}
        ch2_apis = (chapters_data[1].get("lists") or {}).get("apis") or []
        ch4_parts = (chapters_data[3].get("lists") or {}).get("parts") or []
        ch5_rules = (chapters_data[4].get("lists") or {}).get("rules") or []
        ch6_errors = (chapters_data[5].get("lists") or {}).get("errors") or []
        ch8_cases = (chapters_data[7].get("lists") or {}).get("cases") or []
        ch9_open = str((chapters_data[8].get("values") or {}).get("open_questions") or "").strip()

        # 1. Ch2 API 失敗契約具體度提醒
        if not chapters_data[1].get("na") and ch2_values.get("needed") != "不需要 API":
            failure_re = re.compile(r"\b[45]\d{2}\b|4xx|5xx|error|code|json|status|狀態碼", re.IGNORECASE)
            for idx_api, api in enumerate(ch2_apis):
                fail_text = str(api.get("failure") or "").strip()
                if fail_text and not failure_re.search(fail_text):
                    api_name = api.get("name") or f"API {idx_api + 1}"
                    warnings.append(
                        {
                            "code": "API_FAILURE_CONTRACT_VAGUE",
                            "section": "api_contract",
                            "message": f"第 2 章「{api_name}」的失敗回應尚未寫明 HTTP 狀態碼或錯誤 JSON 格式（例如 503 + {{error:{{code,message}}}}），建議補具體錯誤契約。",
                        }
                    )

        # 2. Ch3「目前選取值」與 Ch4 輸出契約欄位對齊提醒
        if not chapters_data[2].get("na") and not chapters_data[3].get("na") and ch4_parts:
            selected_area = next(
                (a for a in (draft.get("areas") or []) if re.search(r"選取|selected|value", str(a.get("name") or ""), re.IGNORECASE)),
                None,
            )
            if selected_area:
                top_keys = [
                    str(f.get("path") or "").strip()
                    for f in (selected_area.get("fields") or [])
                    if str(f.get("path") or "").strip()
                    and "." not in str(f.get("path") or "")
                    and "[" not in str(f.get("path") or "")
                ]
                ch4_output_blob = " ".join(
                    f"{p.get('output', '')} {p.get('events', '')} {p.get('props', '')}"
                    for p in ch4_parts
                )
                # 僅在 Ch4 明確列出了至少一個英文字段名（代表作者有寫具體欄位）時，檢查是否有漏列
                mentioned = [k for k in top_keys if re.search(rf"\b{re.escape(k)}\b", ch4_output_blob)]
                missing = [k for k in top_keys if k not in mentioned]
                if mentioned and missing:
                    warnings.append(
                        {
                            "code": "OUTPUT_FIELD_ALIGNMENT",
                            "section": "responsibility_contract",
                            "message": f"第 3 章「{selected_area.get('name')}」包含欄位 {', '.join(missing)}，但在第 4 章輸出／介面說明中未提及（已提及：{', '.join(mentioned)}），請確認事件回傳是否需同步補上。",
                        }
                    )

        # 3. Ch5 流程圖同步與反向／邊界規則提醒
        if not chapters_data[4].get("na") and ch5_rules:
            if not (draft.get("flow") or {}).get("nodes"):
                warnings.append(
                    {
                        "code": "FLOW_NOT_SYNCED",
                        "section": "interaction_rules",
                        "message": "第 5 章已填寫操作規則但尚未產生流程圖，可呼叫 spec_sync_flow 自動生成。",
                    }
                )
            rules_blob = " ".join(
                f"{r.get('before', '')} {r.get('action', '')} {r.get('process', '')} {r.get('after', '')}"
                for r in ch5_rules
            )
            boundary_re = re.compile(r"清空|清除|重設|查無|失敗|錯誤|衝突|未滿|不足|取消|停用|無效|逾時|空值")
            if len(ch5_rules) < 2 or not boundary_re.search(rules_blob):
                warnings.append(
                    {
                        "code": "INTERACTION_BOUNDARY_THIN",
                        "section": "interaction_rules",
                        "message": "第 5 章操作規則偏少或僅涵蓋正向情境，建議補上反向／邊界規則（例如清空重設、查無資料、衝突或輸入未滿）。",
                    }
                )

        if not chapters_data[5].get("na") and not chapters_data[7].get("na") and ch6_errors and len(ch8_cases) < len(ch6_errors):
            warnings.append(
                {
                    "code": "ERROR_TEST_COVERAGE",
                    "section": "acceptance_cases",
                    "message": f"第 6 章列出 {len(ch6_errors)} 條例外情境，但第 8 章僅有 {len(ch8_cases)} 筆測案，請確認例外均有對應測案。",
                }
            )
        if ch9_open:
            warnings.append(
                {
                    "code": "OPEN_QUESTIONS_REMAIN",
                    "section": "implementation_delivery",
                    "message": "第 9 章仍有待確認事項（open_questions），凍結正式 SPEC.md 前請與利害關係人收斂結案。",
                }
            )

    return {
        "errors": errors,
        "warnings": warnings,
        "ok_for_init": len(errors) == 0,
        "ok_for_spec": len(errors) == 0 and not any(w["code"] == "OPEN_QUESTIONS_REMAIN" for w in warnings),
    }


def _section_started(data: dict[str, Any], extra_started: bool = False) -> bool:
    if data.get("na") or extra_started:
        return True
    if any(str(v or "").strip() for v in (data.get("values") or {}).values()):
        return True
    if any(bool(rows) for rows in (data.get("lists") or {}).values()):
        return True
    return False


def section_statuses(draft: dict[str, Any]) -> dict[str, Any]:
    """計算核心九章與已啟用模組的狀態摘要。"""
    report = find_issues(draft)
    errors = report["errors"]
    chapters_schema = get_chapters()
    chapters_data = draft.get("chapters") or []

    chapter_rows = []
    for idx, ch_def in enumerate(chapters_schema):
        cid = ch_def["id"]
        data = chapters_data[idx] if idx < len(chapters_data) else {}
        ch_errors = [e for e in errors if e["scope"] == "chapter" and e["section"] == cid]
        if any(e["format"] for e in ch_errors):
            state = "! 格式問題"
        elif data.get("na") and str(data.get("reason") or "").strip():
            state = "– 不適用"
        elif not ch_errors:
            state = "✓ 已完成"
        else:
            extra = bool(ch_def.get("hasAreas") and any(str(a.get("json") or "").strip() for a in (draft.get("areas") or [])))
            state = "… 填寫中" if _section_started(data, extra_started=extra) else "尚未開始"
        chapter_rows.append({"index": idx, "id": cid, "title": ch_def["title"], "status": state, "errorCount": len(ch_errors)})

    modules_map = get_modules_map()
    modules_data = draft.get("modules") or {}
    module_rows = []
    for mod_id in draft.get("enabledModules") or []:
        mod_def = modules_map.get(mod_id)
        if not mod_def:
            continue
        data = modules_data.get(mod_id, {})
        m_errors = [e for e in errors if e["scope"] == "module" and e["section"] == mod_id]
        if any(e["format"] for e in m_errors):
            state = "! 格式問題"
        elif data.get("na") and str(data.get("reason") or "").strip():
            state = "– 不適用"
        elif not m_errors:
            state = "✓ 已完成"
        else:
            state = "… 填寫中" if _section_started(data) else "尚未開始"
        module_rows.append({"id": mod_id, "title": mod_def["title"], "status": state, "errorCount": len(m_errors)})

    done_states = {"✓ 已完成", "– 不適用"}
    return {
        "chapters": chapter_rows,
        "modules": module_rows,
        "completedChapters": sum(1 for r in chapter_rows if r["status"] in done_states),
        "totalChapters": len(chapter_rows),
        "completedModules": sum(1 for r in module_rows if r["status"] in done_states),
        "totalModules": len(module_rows),
        "errorCount": len(errors),
        "warningCount": len(report["warnings"]),
        "okForInit": report["ok_for_init"],
        "okForSpec": report["ok_for_spec"],
    }
