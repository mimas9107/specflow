"""將結構化草稿與驗收紀錄編譯為標準 Markdown（INIT.md、SPEC.md、TEST-YYYYMMDD.md）。"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from .derivers import flow_to_mermaid, format_example_text
from .schema_loader import get_chapters, get_modules_map


def _show(value: Any, optional: bool = False) -> str:
    text = str(value or "").strip()
    return text or ("—" if optional else "未填寫")


def _cell(value: Any, optional: bool = False) -> str:
    return _show(value, optional).replace("|", "\\|").replace("\n", "<br>")


def _render_section_body(section_def: dict[str, Any], data: dict[str, Any]) -> list[str]:
    lines: list[str] = []
    if data.get("na"):
        lines += [f"不適用：{_show(data.get('reason'))}", ""]
        return lines

    values = data.get("values") or {}
    for field in section_def.get("fields", []):
        raw = str(values.get(field["key"]) or "").strip()
        code_lang = field.get("codeLang")
        if code_lang:
            if not raw and field.get("optional"):
                continue
            lines += [f"### {field['label']}", "", f"```{code_lang}", raw or "未填寫", "```", ""]
        else:
            if not raw and field.get("optional") and field["key"] == "open_questions":
                lines += [f"**{field['label']}**：無（已全數釐清）", ""]
            else:
                lines += [f"**{field['label']}**：{_show(raw, bool(field.get('optional', False)))}", ""]

    lists_data = data.get("lists") or {}
    for lst in section_def.get("lists", []):
        rows = lists_data.get(lst["key"]) or []
        lines += [f"### {lst['label']}", ""]
        skip_cond = lst.get("skipWhenField")
        if skip_cond and values.get(skip_cond["key"]) == skip_cond["equals"]:
            lines += [f"{skip_cond['equals']}。", ""]
            continue
        if not rows:
            lines += ["未填寫", ""]
            continue
        lst_fields = lst.get("fields", [])
        if len(lst_fields) == 1:
            key = lst_fields[0]["key"]
            lines += [f"- {_show(row.get(key))}" for row in rows] + [""]
        elif lst["key"] == "apis":
            for api in rows:
                req = str(api.get("request") or "").strip() or "不需要送出資料"
                lines += [
                    f"#### {_show(api.get('name'))}",
                    "",
                    "| 取得方式 | 路徑 | 用途 |",
                    "| --- | --- | --- |",
                    f"| {_cell(api.get('method'))} | `{_show(api.get('path'))}` | {_cell(api.get('purpose'))} |",
                    "",
                    "送出的內容（Request）：",
                    "```json",
                    req,
                    "```",
                    "",
                    "回傳的內容（Response）：",
                    "```json",
                    _show(api.get("response")),
                    "```",
                    "",
                    f"失敗時回傳：{_show(api.get('failure'))}",
                    "",
                ]
        else:
            visible = [f for f in lst_fields if not f.get("optional") or any(row.get(f["key"]) for row in rows)]
            lines.append("| " + " | ".join(f["label"] for f in visible) + " |")
            lines.append("|" + " --- |" * len(visible))
            for row in rows:
                lines.append("| " + " | ".join(_cell(row.get(f["key"]), bool(f.get("optional"))) for f in visible) + " |")
            lines.append("")
    return lines


def compile_markdown(
    draft: dict[str, Any],
    *,
    kind: str = "init",
    semver: str = "0.1.0",
    parent_semver: str | None = None,
    diff_summary: list[dict[str, str]] | None = None,
    created_date: str | None = None,
) -> str:
    """將結構化草稿編譯為 INIT.md（初稿）或 SPEC.md（清洗後正式規格）。"""
    meta = draft.get("meta") or {}
    feature = _show(meta.get("feature"))
    system = _show(meta.get("system"), optional=True)
    purpose = _show(meta.get("purpose"), optional=True)
    author = _show(meta.get("author"), optional=True)
    date_str = created_date or datetime.now(timezone.utc).strftime("%Y/%m/%d")
    doc_filename = "SPEC.md" if kind == "spec" else "INIT.md"
    stage_note = (
        "本文件已經過語意一致性與技術可行性清洗審查，實作與測試以本文件為準。"
        if kind == "spec"
        else "本文件為第一階段結構化初稿（INIT），交由 AI 實作前應先完成語意一致性與邊界條件清洗審查。"
    )

    lines = [
        "---",
        f'name: "{doc_filename}"',
        f'description: "{feature} 功能規格（{"正式規格" if kind == "spec" else "初稿"}）"',
        f'created_date: "{date_str}"',
        f'modified_date: "{date_str}"',
        f'project_version: "{semver}"',
        f'document_version: "{semver}"',
        f'spec_stage: "{kind}"',
        "---",
        "",
        f"# {feature} 規格文件",
        "",
        f"- **系統**：{system}",
        f"- **功能**：{feature}",
        f"- **用途**：{purpose}",
        f"- **作者**：{author}",
        f"- **文件版本**：{semver}（{'正式規格 SPEC' if kind == 'spec' else '初稿 INIT'}）",
    ]
    if kind == "spec" and parent_semver:
        lines.append(f"- **修訂來源**：`INIT.md` {parent_semver}")
    lines += ["", f"> {stage_note}", ""]

    chapters_schema = get_chapters()
    chapters_data = draft.get("chapters") or []
    section_num = 0
    for idx, ch_def in enumerate(chapters_schema):
        section_num = idx + 1
        data = chapters_data[idx] if idx < len(chapters_data) else {}
        lines += [f"## {section_num}. {ch_def['title']}", ""]
        lines += _render_section_body(ch_def, data)

        if not data.get("na"):
            if ch_def.get("hasAreas"):
                for area in draft.get("areas") or []:
                    lines += [f"### {area.get('name', '資料區')}", "", "```json", _show(area.get("json")), "```", ""]
                    lines += ["| 欄位路徑 | 型別 | 必填 | 用途 | 範例值 |", "| --- | --- | --- | --- | --- |"]
                    for f in area.get("fields") or []:
                        lines.append(
                            f"| `{_show(f.get('path'))}` | {_cell(f.get('type'), True)} | {_cell(f.get('required'))} "
                            f"| {_cell(f.get('description'))} | {_cell(format_example_text(f), True)} |"
                        )
                    lines.append("")

            if ch_def.get("hasFlow"):
                mermaid = flow_to_mermaid(draft.get("flow") or {})
                if mermaid:
                    lines += ["### 流程圖", "", "```mermaid", mermaid, "```", ""]

            notes = str((data.get("values") or {}).get("notes") or "").strip()
            if notes:
                lines += ["### 補充說明", ""] + [ln for ln in notes.splitlines() if ln.strip()] + [""]

    # 啟用的可選擴充模組接續編號輸出
    modules_map = get_modules_map()
    modules_data = draft.get("modules") or {}
    for mod_id in draft.get("enabledModules") or []:
        mod_def = modules_map.get(mod_id)
        if not mod_def:
            continue
        section_num += 1
        data = modules_data.get(mod_id, {})
        lines += [f"## {section_num}. {mod_def['title']}", ""]
        lines += _render_section_body(mod_def, data)
        notes = str((data.get("values") or {}).get("notes") or "").strip()
        if not data.get("na") and notes:
            lines += ["### 補充說明", ""] + [ln for ln in notes.splitlines() if ln.strip()] + [""]

    if kind == "spec" and diff_summary:
        lines += [
            "## 附錄：與 INIT.md 的差異",
            "",
            "| 項目 | INIT.md | 本規格（SPEC.md） |",
            "| --- | --- | --- |",
        ]
        for row in diff_summary:
            lines.append(
                f"| {_cell(row.get('item'))} | {_cell(row.get('init'))} | {_cell(row.get('spec'))} |"
            )
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def extract_acceptance_cases(draft: dict[str, Any]) -> list[dict[str, Any]]:
    """從草稿第 8 章抽出驗收測案清單。"""
    chapters = draft.get("chapters") or []
    if len(chapters) < 8 or chapters[7].get("na"):
        return []
    rows = (chapters[7].get("lists") or {}).get("cases") or []
    out = []
    for idx, row in enumerate(rows):
        cid = str(row.get("id") or f"case-{idx + 1}")
        code = str(row.get("code") or f"T{idx + 1:02d}")
        out.append(
            {
                "id": cid,
                "code": code,
                "name": str(row.get("name") or f"測案 {idx + 1}"),
                "before": str(row.get("before") or ""),
                "steps": str(row.get("steps") or ""),
                "expected": str(row.get("expected") or ""),
                "origin": str(row.get("origin") or "需求規定"),
            }
        )
    return out


def compile_test_report(
    *,
    feature: str,
    semver: str,
    version_kind: str,
    cases: list[dict[str, Any]],
    results: dict[str, dict[str, Any]],
    report_date: str | None = None,
) -> str:
    """產出實作後驗收報告（TEST-YYYYMMDD.md）。"""
    date_tag = report_date or datetime.now(timezone.utc).strftime("%Y%m%d")
    date_fmt = f"{date_tag[:4]}/{date_tag[4:6]}/{date_tag[6:8]}" if len(date_tag) == 8 else date_tag

    status_map = {"passed": "通過", "failed": "失敗", "not-run": "未測"}
    counts = {"passed": 0, "failed": 0, "not-run": 0}
    rows_md: list[str] = []
    for c in cases:
        rec = results.get(c["id"]) or {}
        st = rec.get("status", "not-run")
        if st not in counts:
            st = "not-run"
        counts[st] += 1
        rows_md.append(
            f"| {_cell(c['code'])} | {_cell(c['name'])} | {status_map[st]} "
            f"| {_cell(rec.get('actual', ''), True)} | {_cell(rec.get('notes', ''), True)} |"
        )

    lines = [
        "---",
        f'name: "TEST-{date_tag}.md"',
        f'description: "{feature} 實作後驗收測試報告（依據 {version_kind.upper()} {semver}）"',
        f'created_date: "{date_fmt}"',
        f'modified_date: "{date_fmt}"',
        f'project_version: "{semver}"',
        f'document_version: "{semver}"',
        "---",
        "",
        f"# {feature} 驗收測試報告",
        "",
        f"- **依據規格版本**：`{version_kind.upper()} {semver}`",
        f"- **統計**：共 {len(cases)} 項｜通過 {counts['passed']}｜失敗 {counts['failed']}｜未測 {counts['not-run']}",
        "",
        "| 編號 | 案例名稱 | 結果 | 實際結果／證據 | 備註／修正複驗 |",
        "| --- | --- | --- | --- | --- |",
        *rows_md,
        "",
    ]
    return "\n".join(lines)
