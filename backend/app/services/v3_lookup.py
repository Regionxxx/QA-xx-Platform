"""Bounded lookup over synthetic catalogs or in-memory row and ancestor outputs."""
import asyncio
import os
import json
import re

SAMPLES = {
    "users": [
        dict(id="U101", nickname="青禾", tail="1234", tenant="A", joined="12-15", member=True),
        dict(id="U102", nickname="小青", tail="1234", tenant="A", joined="12-17", member=False),
        dict(id="U103", nickname="小雨", tail="6789", tenant="B", joined="12-18", member=True),
    ],
    "orders": [
        dict(id="O501", userId="U101", state="paid", amount=89, trace="demo-001"),
        dict(id="O502", userId="U102", state="pending", amount=0, trace="demo-002"),
    ],
    "resources": [
        dict(id="R01", region="east", state="ready"),
        dict(id="R02", region="east", state="ready"),
        dict(id="R03", region="west", state="busy"),
    ],
}
PRIVATE = re.compile(r"authorization|cookie|token|secret|password|api.key|密码", re.I)


def field(obj, path):
    for key in path.split(".") if path else []:
        if PRIVATE.search(key):
            raise ValueError("敏感字段不可映射")
        if isinstance(obj, list) and key.isdigit() and int(key) < len(obj):
            obj = obj[int(key)]
        elif isinstance(obj, dict) and key in obj:
            obj = obj[key]
        else:
            return None
    return obj


def references(cfg):
    refs = [c.get("key", "").split(".")[0] for c in cfg.get("rules", []) if c.get("via") == "node"]
    if cfg.get("source") in ("response", "output"):
        refs.append(cfg.get("path", "").split(".")[0])
    return set(refs)


def catalogs(pid, env, actor):
    items = json.loads(os.getenv("QA_LOOKUP_SOURCES", "{}")).get(str(pid), {}).get(env, {})
    return {"db:"+k: v for k,v in items.items() if actor in v.get("users", [])
            and v.get("sql") and v.get("columns") and not any(PRIVATE.search(c) for c in v["columns"])}


async def resolve(cfg, row, outputs, responses, inputs, available, env, preview=False):
    source = cfg.get("source", "")
    if not source.startswith("db:"):
        return lookup(cfg, row, outputs, responses, inputs, preview)
    from app.services.v3_exec import execute_readonly_sql
    spec = available.get(source)
    if not spec or env != cfg.get("env"):
        raise ValueError("来源未授权或环境已改变")
    # Validate the input before reading any rows. Only server-configured SQL may execute.
    lookup(cfg, row, outputs, responses, inputs, True, [])
    try:
        result = await asyncio.wait_for(execute_readonly_sql(spec["sql"], limit=500), 5)
    except (asyncio.TimeoutError, ValueError):
        raise ValueError("授权查询超时或来源不可用") from None
    if result["row_count"] >= 500:
        raise ValueError("来源已达读取上限，请缩小授权数据集")
    rows = [{k: r[k] for k in spec["columns"]} for r in result["rows"]]
    return lookup(cfg, row, outputs, responses, inputs, preview, rows)


def lookup(cfg, row, outputs, responses, inputs, preview=False, authorized=None):
    source = cfg.get("source")
    if authorized is not None:
        rows = authorized
    elif source in SAMPLES:
        rows = SAMPLES[source]
    elif source == "row":
        rows = [row]
    elif source in ("response", "output"):
        value = field(responses if source == "response" else outputs, cfg.get("path", ""))
        if value is None or not cfg.get("path"):
            raise ValueError("请检查上游别名、数据路径和连线")
        rows = value if isinstance(value, list) else [value]
    else:
        raise ValueError("请选择可用来源")
    if len(cfg.get("rules", [])) > 24 or len(cfg.get("maps", [])) > 24:
        raise ValueError("条件和输出各限 24 项")
    if len(rows) > 500 or len(json.dumps(rows)) > 500000:
        raise ValueError("来源超过 500 行或容量限制，请缩小范围")
    conditions = []
    for rule in cfg.get("rules", []):
        key = rule.get("key", "")
        via = rule.get("via")
        value = key if via == "fixed" else field({"row": row, "node": outputs, "input": inputs}.get(via, {}), key)
        if value is None or not str(value).strip():
            if rule.get("optional"):
                continue
            raise ValueError("缺少条件值，请检查输入或数据行")
        conditions.append((rule["field"], rule["op"], str(value).casefold()))
    if not conditions and (source in SAMPLES or authorized is not None):
        raise ValueError("至少填写一条有效条件，禁止全量查询")

    def match(rec, name, op, expected):
        actual = field(rec, name)
        if actual is None:
            return False
        text = str(actual).casefold()
        if op in ("min", "max"):
            return float(text) >= float(expected) if op == "min" else float(text) <= float(expected)
        return {"eq": text == expected, "has": expected in text, "prefix": text.startswith(expected),
                "suffix": text.endswith(expected), "in": text in expected.split(",")}[op]

    test = any if cfg.get("any") else all
    hits = [r for r in rows if not conditions or test(match(r, *c) for c in conditions)]
    if inputs.get("__pick") and not preview:
        hits = [r for r in hits if str(field(r, "id")) == inputs["__pick"]]
    if cfg.get("sort"):
        hits.sort(key=lambda r: (field(r, cfg["sort"]) is None, field(r, cfg["sort"])), reverse=bool(cfg.get("desc")))
    mappings = cfg.get("maps") or []
    if not mappings:
        raise ValueError("请配置输出字段")
    result = {}
    for mapping in mappings:
        name = mapping["name"]
        if not re.fullmatch("[A-Za-z][A-Za-z0-9_]*", name) or name in result or PRIVATE.search(name):
            raise ValueError("输出变量需为唯一的英文字母开头的标识符")
        values = []
        for hit in hits:
            value = field(hit, mapping["field"])
            if value is None or isinstance(value, (dict, list)):
                if cfg.get("skipMissing") and value is None:
                    continue
                raise ValueError("输出路径不存在或未指向单值")
            value = {"number": float, "text": str}.get(mapping.get("cast"), lambda x: x)(value)
            if not cfg.get("unique") or value not in values:
                values.append(value)
        if hits and not values:
            raise ValueError("输出字段均为空")
        result[name] = values if cfg.get("many") or len(values) != 1 else values[0]
    if cfg.get("empty"):
        if hits and not preview:
            raise ValueError("预期零条，实际存在匹配记录")
        result = {"count": len(hits)}
    elif not preview and not cfg.get("many") and len(hits) != 1:
        raise ValueError(f"命中 {len(hits)} 条，单值必须唯一，请补充条件或选择列表")
    if len(json.dumps(result, allow_nan=False)) > 64000:
        raise ValueError("输出过大，请减少字段")
    return dict(count=len(hits), values=result, candidates=hits[:20] if source in SAMPLES or authorized is not None else [])
