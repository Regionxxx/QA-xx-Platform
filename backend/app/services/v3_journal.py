"""Per-row bounded source reads. No background subscription."""
import asyncio
import hashlib
import hmac
import json
import re
import uuid
from datetime import datetime, timezone, timedelta
from app.core.config import settings
from app.services.v3_components import check

active = {}
KINDS = ("logOpen", "logRead", "logClose")
phone = re.compile(r"(?<!\d)1\d{10}(?!\d)")
secret = re.compile(r"(?i)authorization|bearer |cookie|password|secret|token|api.key|private.key")


def digest(pid, value):
    return hmac.new(settings.JWT_SECRET_KEY.encode(), f"log:{pid}:{value}".encode(), "sha256").hexdigest()


def prepare(graph, ctx, env, capture):
    nodes = graph["node_by_id"]
    active = set(graph["runnable_ids"])
    parents, pending, pairs = {}, {}, {}
    for key in graph["topo"]:
        n = nodes[key]
        prev = graph["in_edges"][key]
        parents[key] = set(prev)
        for p in prev:
            parents[key].update(parents[p])
        regions = {pending[p] for p in prev}
        check(len(regions) <= 1, "采集分支需要在同一区间内汇合")
        opened = next(iter(regions), None)
        kind = n.get("journal")
        if kind:
            check(capture and ctx, "请开启执行日志提取并从授权工作台运行")
            cfg = n.get("config") or {}
            if kind != "logClose":
                names = cfg.get("names", [])
                check(cfg.get("env") == env and isinstance(names, list) and 0 < len(names) <= 6
                      and all(isinstance(s,str) and s in ctx["sources"] for s in names), "请为日志节点选择当前环境已授权的来源")
                if cfg.get("sampleOnly"):
                    check(all(ctx["sources"][s].get("sample") for s in names),"示例只能使用隔离来源")
                n["sample"] = any(ctx["sources"][s].get("sample") for s in names)
            ref = cfg.get("logRef")
            if ref and ref != "$input" and not ref.startswith("data."):
                check(graph["alias_to_id"].get(ref.split(".")[0]) in parents[key], "日志条件必须引用已连接的上游输出")
            if kind == "logOpen":
                check(not opened, "日志区间不可嵌套")
                opened = key
            elif kind == "logClose":
                check(opened and opened not in pairs, "请配对开始日志采集，分支先汇合")
                pairs[opened] = key
                opened = None
        pending[key] = opened
        if not active.intersection(graph["out_edges"][key]):
            check(not opened, "请补齐结束日志采集")
    return pairs


def condition(cfg, data, outputs, inputs):
    ref = cfg.get("logRef", "")
    if not ref:
        return ""
    alias, _, key = ref.partition(".")
    value = inputs.get("keyword") if ref == "$input" else (data if alias == "data" else outputs.get(alias, {})).get(key)
    if not isinstance(value, (str, int)) or not str(value).strip() or len(str(value)) > 120:
        raise ValueError("本行缺少有效日志条件")
    return str(value).strip()


async def collect(ctx, cfg, terms, start, reason, row, alias, trace):
    from app.api.v1.records import read_logs, _gate, parse_log_time
    now = datetime.now(timezone.utc)
    # Real container sources opt into trace-first matching. Legacy sample
    # sources remain keyword-only so existing demonstrations keep their
    # documented behavior.
    source_names = cfg.get("names") or []
    trace_required = any(ctx.get("sources", {}).get(name, {}).get("trace_required") for name in source_names)
    terms = list(dict.fromkeys([
        *(([str(trace).strip()] if trace_required and str(trace).strip() else [])),
        *(str(t).strip() for t in terms if str(t).strip()),
    ]))
    end = ctx.get("cutoff",now)
    # Docker and Kubernetes log drivers can flush a request several hundred
    # milliseconds after the response has completed. Keep the evidence end
    # timestamp exact, while allowing a bounded two-second read grace window.
    read_end = end + timedelta(seconds=2)
    if end < now:
        reason = "人工提前结束"
    seconds = min(300, max(1, int((now-start).total_seconds())+1))
    items, events = [], []
    deadline = asyncio.get_running_loop().time()+12
    for name in dict.fromkeys(cfg["names"]):
        source = ctx["sources"][name]
        item = dict(name=name, sample=bool(source.get("sample")), state="读取失败", count=0)
        items.append(item)
        if end < start:
            item["state"]="未采集"
            continue
        if ctx["remaining"] <= 0:
            item["state"] = "容量限制"
            continue
        try:
            async def read():
                async with _gate:
                    return await read_logs(source, seconds, 500)
            raw = await asyncio.wait_for(read(), min(8,deadline-asyncio.get_running_loop().time()))
            lines = raw.splitlines()
            if source.get("sample") and end < now:
                item["state"]="提前截止 · 无历史样例"
                continue
            item["read"] = len(lines)
            item["state"] = "样例已读取" if item["sample"] else "覆盖未知"
            for line in lines[-500:]:
                if not source.get("sample"):
                    try:
                        stamp = parse_log_time(line.split()[0])
                        if not start <= stamp <= read_end:
                            continue
                    except (IndexError, TypeError, ValueError):
                        item["state"] = "时间无法核实"
                        continue
                if secret.search(line):
                    item["state"] = "敏感行已过滤"
                    continue
                if len(line)>600 or len(lines)>=500 or (now-start).total_seconds()>300:
                    item["state"]="范围可能截断"
                clean = phone.sub(lambda m:m[0][:3]+"****"+m[0][-4:],line)[:600]
                if len(events) >= 300 or ctx["remaining"] < 2500:
                    item["state"] = "达到上限"
                    break
                hit = bool(terms) and all(re.search(r"(?<![a-zA-Z0-9_-])"+re.escape(t)+r"(?![a-zA-Z0-9_-])",line[:600]) for t in terms)
                entry = dict(source=name,text=clean,hit=hit,phones=[digest(ctx["pid"],v) for v in phone.findall(line[:600])[:8]])
                size=len(json.dumps(entry,ensure_ascii=False).encode())
                if size>ctx["remaining"]:
                    item["state"]="达到上限"
                    break
                ctx["remaining"] -= size
                events.append(entry)
                item["count"] += int(hit)
        except (asyncio.TimeoutError, OSError, KeyError, ValueError):
            continue
    uid = uuid.uuid4().hex
    state = "失败" if all(x["state"]=="读取失败" for x in items) else (
        "部分采集" if any(x["state"] not in ("样例已读取","覆盖未知") for x in items)
        else "样例已读取" if all(x["sample"] for x in items) else "已读取 · 覆盖未知")
    if end < now:
        state="未采集" if end<start else "部分采集"
    info = dict(start=min(start,end).isoformat(),end=end.isoformat(),reason=reason,sources=items,events=events,
                row=row,alias=alias,trace=trace,env=ctx["env"],state=state)
    info["hash"] = hashlib.sha256(json.dumps(info,ensure_ascii=False).encode()).hexdigest()
    ctx["snapshots"][uid] = info
    return dict(receipt=uid,count=sum(x["count"] for x in items),closed=True,collection=state)
