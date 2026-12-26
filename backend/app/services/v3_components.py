"""Project-scoped folder and simulation settings for the V3 workspace."""
import asyncio
import json
from typing import Any

from fastapi import HTTPException


def check(value: Any, message: str) -> None:
    if not value:
        raise HTTPException(400, message)


def bind_journals(case, previous=None):
    """Persist one pair per closed region, including disabled boundaries."""
    flow = case.get("orchestration") or {}
    all_nodes = flow.get("nodes", [])
    boundaries = ("logOpen","logClose")
    ends = [n for n in all_nodes if n.get("part") in boundaries]
    old = {}
    if previous:
        for n in (previous.get("orchestration") or {}).get("nodes", []):
            if n.get("part") in boundaries and n.get("pairId"):
                old.setdefault(n["pairId"],set()).add(n["id"])
        kept = {n["id"] for n in ends}
        for group in old.values():
            check(not (group & kept) or group <= kept, "请同时删除日志起止节点")
    if not ends:
        return
    nodes = {n["id"]:n for n in all_nodes if not n.get("part") or n["part"] in (*boundaries,"logRead")
             or (n.get("config") or {}).get("lookup")}
    check(len(all_nodes)==len({n["id"] for n in all_nodes}), "节点编号重复")
    children = {i:set() for i in nodes}
    parents = {i:set() for i in nodes}
    for e in flow.get("edges",[]):
        a,b=e["source"],e["target"]
        if a in nodes and b in nodes:
            children[a].add(b)
            parents[b].add(a)
    incoming={k:v.copy() for k,v in parents.items()}
    ready=[i for i in nodes if not parents[i]]
    pending={}
    pairs={}
    while ready:
        i=ready.pop()
        current=nodes[i]
        regions={pending[p] for p in incoming[i]}
        check(len(regions)<=1,"日志采集区间不能交叉或绕过开始节点")
        start=next(iter(regions),None)
        if current.get("part")=="logOpen":
            check(start is None,"日志采集不能嵌套")
            start=i
        elif current.get("part")=="logClose":
            check(start is not None and start not in pairs,"结束日志采集必须唯一配对")
            first=nodes[start]
            check(bool(first.get("disabled"))==bool(current.get("disabled")),"日志起止节点必须同时启禁用")
            check(first.get("pairId",start)==current.get("pairId",start)==start,"日志起止绑定不一致")
            check(start not in old or old[start]=={start,i},"不能调换已有日志配对")
            pairs[start]=i
            start=None
        check(children[i] or start is None,"日志采集缺少对应的结束节点")
        pending[i]=start
        for child in children[i]:
            parents[child].discard(i)
            if not parents[child]:
                ready.append(child)
    check(len(pending)==len(nodes) and len(pairs)*2==len(ends),"日志区间存在环或未配对")
    for start,stop in pairs.items():
        nodes[start]["pairId"]=nodes[stop]["pairId"]=start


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
        bind_journals(case)
        folder = case.get("folder_id")
        check(folder is None or (isinstance(folder, str) and folder in parents), "用例关联目录不存在")
        for node in case.get("orchestration", {}).get("nodes", []):
            if node.get("nodeType")=="UI_ACTION":
                check(not node.get("interface_id") and not node.get("part") and not node.get("mock_id"),"UI 动作不能附加接口配置")
                config=node.get("config") or {}
                check(type(config.get("revision"))==int and isinstance(config.get("bindings"),dict),"UI 动作引用无效")
            if "part" in node:
                check(isinstance(node["part"], str) and node["part"] in PARTS, "未知组件类型")
                check(not node.get("interface_id") and node.get("mock_id") is None,
                      "独立组件不能携带接口或 Mock 配置")
                check(isinstance(node.get("disabled", False), bool), "组件禁用标记应为布尔值")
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


PARTS = {"logRead", "logOpen", "logClose", "start", "stop", "logs", "analysis", "query", "extract"}


def project_flow(case):
    """Compile component ports into anchors without scheduling diagnostic tools as HTTP calls."""
    flow = case.get("orchestration") or {}
    nodes = flow.get("nodes", [])
    def executable(n):
        return n.get("part") in ("start", "query", "extract") and (n.get("config") or {}).get("lookup")

    from app.services.v3_journal import KINDS
    removed = set()
    compiled = []
    for raw in nodes:
        n = {k:v for k,v in raw.items() if k not in ("lookup","journal","sample")}
        if n.get("part") in KINDS:
            n.update(journal=n["part"], part=None, interface_id="")
        elif executable(n):
            n.update(lookup=n["config"]["lookup"], part=None, interface_id="")
        elif n.get("part") and n.get("disabled"):
            removed.add(n["id"])
            continue
        compiled.append(n)
    nodes = compiled
    edges = [e for e in flow.get("edges", []) if e["source"] not in removed and e["target"] not in removed]
    flow = dict(flow, nodes=nodes, edges=edges)
    case = dict(case, orchestration=flow)
    tools = {n["id"]: n["part"] for n in nodes if n.get("part")}
    if not tools:
        return case
    check(len(set(n["id"] for n in nodes)) == len(nodes), "画布节点编号重复")
    apis = {n["id"]: dict(n, components=list(n.get("components", []))) for n in nodes if not n.get("part")}
    links = []
    seen = set()
    for e in flow.get("edges", []):
        a, b = e["source"], e["target"]
        if a not in tools and b not in tools:
            links.append(e)
            continue
        part, target = (a, b) if a in tools else (b, a)
        kind = tools[part]
        check(kind in PARTS and target in apis, "组件只能与接口相连")
        check((part == b) == (kind == "stop"), "开始及排查组件指向接口，结束采集由接口连入")
        check(part not in seen, "每个组件只能连接一个接口")
        seen.add(part)
        if kind in ("start", "stop"):
            check(kind not in apis[target]["components"], "同一接口采集边界重复")
            apis[target]["components"].append(kind)
    for ident, kind in tools.items():
        check(kind in PARTS and (kind not in ("start", "stop") or ident in seen), "请先连接开始和结束采集节点")
    return dict(case, orchestration=dict(flow, nodes=list(apis.values()), edges=links))


def scoped_nodes(graph):
    """Each start owns one region. All paths must meet its unique stop."""
    nodes = graph["runnable"]
    ids = {n["id"] for n in nodes}
    all_nodes = graph.get("nodes", nodes)
    starts = [n["id"] for n in all_nodes if "start" in n.get("components", [])]
    stops = {n["id"] for n in all_nodes if "stop" in n.get("components", [])}
    if not starts and not stops:
        return None
    check(len(starts) == len(stops) and (set(starts) | stops) <= ids,
          "开始与结束采集必须一一配对且位于可执行范围内")
    incoming = {i: set() for i in ids}
    for i in ids:
        for child in graph["out_edges"][i]:
            if child in ids:
                incoming[child].add(i)
    visible = set()
    for start in starts:
        pending, region = [start], set()
        while pending:
            key = pending.pop()
            if key in region:
                continue
            region.add(key)
            if key in stops:
                continue
            children = ids.intersection(graph["out_edges"][key])
            check(children, "采集分支缺少结束节点：" + str(graph["node_by_id"][key].get("alias", key)))
            pending.extend(children)
        check(len(region & stops) == 1 and not region.intersection(visible), "采集范围不可交叉或嵌套")
        check(all(incoming[k] <= region for k in region - {start}), "存在绕过开始采集的路径")
        visible.update(region)
    check(stops <= visible, "结束采集不可达")
    return visible
