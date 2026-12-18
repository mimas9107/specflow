"""確定性衍生計算：JSON 錯誤行號定位、JSON → 欄位路徑表、操作規則 → 流程圖與 Mermaid。"""

from __future__ import annotations

import json
import re
from typing import Any


def locate_json_error(text: str) -> dict[str, Any] | None:
    """檢查 JSON 語法並定位行號；針對常見「上一行尾端漏逗號」給出精準提示。"""
    if not text or not text.strip():
        return None
    try:
        json.loads(text)
        return None
    except json.JSONDecodeError as err:
        line = err.lineno
        lines = text.splitlines()
        prev = line - 2
        while prev >= 0 and not lines[prev].strip():
            prev -= 1
        prev_text = lines[prev].strip() if prev >= 0 else ""
        line_text = lines[line - 1].strip() if 0 <= line - 1 < len(lines) else ""
        if (
            re.search(r"expecting ','|delimiter|property name", err.msg, re.IGNORECASE)
            and re.search(r'["\d}\]]$|true$|false$|null$', prev_text)
            and re.search(r'^["{[\d-]|^(true|false|null)\b', line_text)
        ):
            target_line = prev + 1
            return {"line": target_line, "message": f"第 {target_line} 行結尾可能少了逗號"}
        return {
            "line": line,
            "message": f"第 {line} 行附近格式有問題（{err.msg}），請檢查逗號、雙引號與成對括號。",
        }


def json_type_label(value: Any) -> str:
    """回傳統一的技術型別名稱（避免將 null 誤導為無意義型別，仍保留可覆寫彈性）。"""
    if isinstance(value, bool):
        return "boolean"
    if value is None:
        return "null"
    if isinstance(value, (int, float)):
        return "number"
    if isinstance(value, list):
        return "array"
    if isinstance(value, dict):
        return "object"
    return "string"


def derive_area_fields(json_text: str, existing: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    """從資料區 JSON 展開欄位路徑表，保留既有的 description、required 與手動修正的型別（如 string | null）。"""
    existing_list = existing or []
    if not json_text or not json_text.strip() or locate_json_error(json_text) is not None:
        return existing_list

    existing_by_path = {f.get("path"): f for f in existing_list if isinstance(f, dict) and f.get("path")}
    out: list[dict[str, Any]] = []
    seen: set[str] = set()

    def walk(value: Any, path: str) -> None:
        if path and path not in seen:
            seen.add(path)
            inferred_type = json_type_label(value)
            old = existing_by_path.get(path)
            # 若既有型別為手動細化（例如 "string | null"），保留使用者設定；否則採用推導型別
            chosen_type = inferred_type
            if old and isinstance(old.get("type"), str) and "|" in old["type"]:
                chosen_type = old["type"]

            if isinstance(value, (dict, list)) or value == "":
                example = json.dumps(value, ensure_ascii=False)
            elif value is None:
                example = "null"
            elif isinstance(value, bool):
                example = "true" if value else "false"
            else:
                example = str(value)

            out.append(
                {
                    "path": path,
                    "type": chosen_type,
                    "required": (old.get("required") if old else None) or "是",
                    "description": (old.get("description") if old else None) or "",
                    "example": example,
                }
            )

        if isinstance(value, list):
            for item in value:
                walk(item, f"{path}[]")
        elif isinstance(value, dict):
            for key, item in value.items():
                next_path = f"{path}.{key}" if path else key
                walk(item, next_path)

    walk(json.loads(json_text), "")
    return out


def format_example_text(field_def: dict[str, Any]) -> str:
    """格式化欄位表中的範例值顯示文字。"""
    example = str(field_def.get("example") or "")
    if not example:
        return "—"
    if example == '""':
        return '""（空字串）'
    ftype = str(field_def.get("type") or "")
    if ftype in ("array", "object", "陣列", "物件"):
        try:
            parsed = json.loads(example)
            if isinstance(parsed, list):
                return f"陣列，{len(parsed)} 筆"
            if isinstance(parsed, dict):
                return "—"
        except ValueError:
            return "—"
    return example


def flow_from_rules(rules: list[dict[str, Any]]) -> dict[str, Any]:
    """依 Ch5 操作規則清單生成節點與連線（每條規則一欄、四個節點由上往下）。"""
    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []
    keys = ("before", "action", "process", "after")
    kinds = ("decision", "action", "process", "result")
    for r_idx, rule in enumerate(rules):
        for s_idx, (key, kind) in enumerate(zip(keys, kinds)):
            node_id = f"r{r_idx}n{s_idx}"
            label = str(rule.get(key) or "").strip() or "未填寫"
            nodes.append({"id": node_id, "kind": kind, "label": label, "x": r_idx * 300, "y": s_idx * 150})
            if s_idx > 0:
                edges.append(
                    {
                        "id": f"r{r_idx}e{s_idx}",
                        "source": f"r{r_idx}n{s_idx - 1}",
                        "target": node_id,
                        "label": "符合條件" if s_idx == 1 else "",
                    }
                )
    return {"nodes": nodes, "edges": edges, "manual": False}


def _escape_mermaid_label(text: str) -> str:
    return (
        str(text or "")
        .replace("&", "&amp;")
        .replace('"', "'")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace("\n", " ")
        .strip()
    )


def flow_to_mermaid(flow: dict[str, Any]) -> str:
    """將流程圖節點與邊轉為 Mermaid flowchart TD 區塊內容（不含圍欄）。"""
    nodes = flow.get("nodes") or []
    edges = flow.get("edges") or []
    if not nodes:
        return ""
    lines = ["flowchart TD"]
    valid_ids: set[str] = set()
    for node in nodes:
        nid = str(node.get("id") or "").strip()
        if not nid or not re.match(r"^[a-zA-Z][\w-]*$", nid):
            continue
        valid_ids.add(nid)
        label = _escape_mermaid_label(node.get("label", ""))
        if node.get("kind") == "decision":
            lines.append(f'  {nid}{{"{label}"}}')
        else:
            lines.append(f'  {nid}["{label}"]')
    for edge in edges:
        src = str(edge.get("source") or "").strip()
        dst = str(edge.get("target") or "").strip()
        if src not in valid_ids or dst not in valid_ids:
            continue
        label = _escape_mermaid_label(edge.get("label", ""))
        if label:
            lines.append(f'  {src} -->|"{label}"| {dst}')
        else:
            lines.append(f"  {src} --> {dst}")
    return "\n".join(lines)
