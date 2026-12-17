"""Project-scoped folder and simulation settings for the V3 workspace."""
import asyncio
import json
from typing import Any

from fastapi import HTTPException


def check(value: Any, message: str) -> None:
    if not value:
        raise HTTPException(400, message)


def validate_assets(payload):
    folders = payload.get("folders", [])
    mocks = payload.get("mocks", [])
    check(isinstance(folders, list) and isinstance(mocks, list), "目录和模拟场景应为列表")
    parents, names, scenes = {}, set(), {}
    for item in folders:
        check(isinstance(item, dict), "目录格式错误")
        key, parent, name = item.get("id"), item.get("parent_id"), item.get("name")
        check(isinstance(key, str) and key and key not in parents and key != "_none", "目录 ID 无效")
        check(parent is None or isinstance(parent, str), "父目录格式错误")
        check(isinstance(name, str) and 0 < len(name.strip()) <= 60 and "/" not in name, "目录名无效")
        pair = (parent, name.strip().casefold())
        check(pair not in names, "同级目录不能重名")
        names.add(pair)
        parents[key] = parent
    for key in parents:
        seen = set()
        while key is not None:
            check(key in parents and key not in seen, "目录循环或父目录不存在")
            seen.add(key)
            key = parents[key]
    interfaces = {i["id"] for i in payload["interfaces"]}
    for m in mocks:
        check(isinstance(m, dict), "Mock 格式错误")
        key = m.get("id")
        check(isinstance(key, str) and key and key not in scenes, "Mock ID 重复或缺失")
        check(isinstance(m.get("interface_id"), str) and m["interface_id"] in interfaces, "Mock 关联接口不存在")
        check(isinstance(m.get("name"), str) and 0 < len(m["name"].strip()) <= 60, "请输入场景名称")
        for field, low, high in (("status", 200, 599), ("delay", 0, 10000), ("version", 1, 999999)):
            check(type(m.get(field)) is int and low <= m[field] <= high, "Mock 参数无效：" + field)
        check(type(m.get("timeout")) is bool and "body" in m, "Mock 响应配置不完整")
        check(isinstance(m.get("headers"), dict) and all(isinstance(x, str) for x in m["headers"].values()), "响应头须为字符串键值")
        check(len(json.dumps(m, ensure_ascii=False)) <= 32000, "Mock 场景过大")
        scenes[key] = m
    for case in payload["cases"]:
        folder = case.get("folder_id")
        check(folder is None or (isinstance(folder, str) and folder in parents), "用例关联目录不存在")
        for node in case.get("orchestration", {}).get("nodes", []):
            key = node.get("mock_id")
            if key is not None:
                check(isinstance(key, str) and key in scenes and scenes[key]["interface_id"] == node.get("interface_id"),
                      "Mock 场景缺失或接口不匹配，请重新选择")
            parts = node.get("components", [])
            check(isinstance(parts, list) and all(x in ("start", "stop", "logs", "query", "analysis", "extract") for x in parts),
                  "未知公共组件")
    return scenes


async def simulate(scene):
    await asyncio.sleep(scene["delay"] / 1000)
    if scene["timeout"]:
        raise TimeoutError("Mock timeout · 模拟请求超时")
    return {"status_code": scene["status"], "json": scene["body"],
            "text": json.dumps(scene["body"], ensure_ascii=False)[:8000],
            "headers": {"content-type": "application/json", **scene["headers"]},
            "duration_ms": scene["delay"]}


def scoped_nodes(graph):
    """Capture only paths from a start anchor through a stop anchor (inclusive)."""
    nodes = graph["runnable"]
    if not any("start" in n.get("components", []) or "stop" in n.get("components", []) for n in nodes):
        return None
    pending = [n["id"] for n in nodes if "start" in n.get("components", [])]
    if not pending:
        pending = [n["id"] for n in nodes if not graph["in_edges"][n["id"]]]
    visible = set()
    while pending:
        key = pending.pop()
        if key in visible:
            continue
        visible.add(key)
        if "stop" not in graph["node_by_id"][key].get("components", []):
            pending.extend(graph["out_edges"][key])
    return visible
