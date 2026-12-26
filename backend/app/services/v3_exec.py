from __future__ import annotations

"""V3.0 execution engine: variable rendering, interface debug, DAG orchestration, delays/retries, SQL evidence."""

import asyncio
import json
from app.services.v3_lookup import resolve as resolve_lookup, references
from app.services.v3_components import scoped_nodes, simulate, project_flow
import random
from threading import Lock
import re
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set, Tuple

import httpx
from sqlalchemy import text

from app.core.database import AsyncSessionLocal
from urllib.parse import quote
from app.services.http_transfer import exchange as _do_http_request
from app.services.http_xml import lookup as xml_lookup, xml_error, namespaces
from xml.etree.ElementTree import Element
from app.services.http_session import RowSessions, validate_session
from app.services.http_protocols import graphql_error, validate_options
from engine.api_runner.assertions import _compare
from engine.api_runner.context import extract_jsonpath, render_template
from app.services.v3_triage import analyze_run_failures

_VAR_RE = re.compile(r"\{\{\s*([^{}]+?)\s*\}\}")
_DYNAMIC_DIGITS_RE = re.compile(r"\{\{\s*\$random_digits\(\s*(\d{1,4})\s*\)\s*\}\}")
_SENSITIVE_HEADERS = {"authorization", "cookie", "set-cookie", "x-api-key", "proxy-authorization"}
_SECRET_OUTPUT_RE = re.compile(r"(token|secret|password|passwd|cookie)", re.I)
_DATA_FIELD_RE = re.compile(r"\{\{\s*data\.([A-Za-z0-9_\-]+)\s*\}\}")
_NODE_REF_RE = re.compile(r"\{\{\s*nodes\.([A-Za-z0-9_\-]+)\.([A-Za-z0-9_\-]+)\s*\}\}")
_ENV_REF_RE = re.compile(r"\{\{\s*env\.([A-Za-z0-9_\-]+)\s*\}\}")


class V3PreflightError(Exception):
    """Hard validation failure that blocks a run (graph / variable / data issues)."""

    def __init__(self, message: str, details: Optional[List[str]] = None):
        super().__init__(message)
        self.message = message
        self.details = details or []


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _preprocess_functions(value: str) -> str:
    def _digits(match: re.Match) -> str:
        n = max(1, min(int(match.group(1)), 32))
        return "".join(str(random.randint(0, 9)) for _ in range(n))

    return _DYNAMIC_DIGITS_RE.sub(_digits, value)


def render_value(value: Any, context: Dict[str, Any]) -> Any:
    """Render {{data.x}} / {{nodes.a.b}} / {{env.x}} and built-in dynamic functions.

    Note: engine.api_runner.render_template resolves flat context keys (dots are allowed in keys)
    and built-in {{$uuid}}, {{$timestamp}}, {{$random_int}}, {{$iso_date}}. V3 adds {{$random_digits(n)}}.
    """
    if isinstance(value, str):
        return render_template(_preprocess_functions(value), context)
    if isinstance(value, list):
        return [render_value(v, context) for v in value]
    if isinstance(value, dict):
        return {k: render_value(v, context) for k, v in value.items()}
    return value


def render_data_row(values: Dict[str, Any], env_context: Dict[str, Any]) -> Dict[str, Any]:
    """Evaluate dynamic functions inside dataset cell values once per row."""
    resolved: Dict[str, Any] = {}
    for k, v in (values or {}).items():
        resolved[k] = render_value(v, env_context)
    return resolved


def env_to_context(env: Any) -> Dict[str, Any]:
    variables = dict(getattr(env, "variables", None) or {})
    if not variables and isinstance(env, dict):
        variables = dict(env.get("variables") or {})
    ctx: Dict[str, Any] = {}
    for k, v in variables.items():
        ctx[f"env.{k}"] = v
    return ctx


def env_base_url(env: Any) -> str:
    if isinstance(env, dict):
        return str(env.get("base_url") or "").rstrip("/")
    return str(getattr(env, "base_url", "") or "").rstrip("/")


def env_headers(env: Any) -> Dict[str, Any]:
    if isinstance(env, dict):
        return dict(env.get("headers") or {})
    return dict(getattr(env, "headers", None) or {})


def env_name(env: Any) -> str:
    if isinstance(env, dict):
        return str(env.get("name") or "")
    return str(getattr(env, "name", "") or "")


def mask_headers(headers: Dict[str, Any]) -> Dict[str, Any]:
    return {k: ("******" if str(k).lower() in _SENSITIVE_HEADERS else v) for k, v in (headers or {}).items()}


def mask_outputs(outputs: Dict[str, Any]) -> Dict[str, Any]:
    masked: Dict[str, Any] = {}
    for k, v in (outputs or {}).items():
        if _SECRET_OUTPUT_RE.search(str(k)):
            masked[k] = "******"
        else:
            masked[k] = v
    return masked


# ---------------------------------------------------------------------------
# V3.1 execution log capture (structured, best-effort, masked)
# ---------------------------------------------------------------------------

_LOG_MAX_EVENTS = 2000
_LOG_MAX_TEXT = 400
_LOG_MASK = "******"
_LOG_SECRET_KEY_RE = re.compile(
    r"(token|secret|password|passwd|cookie|authorization|api[_-]?key|private[_-]?key|session[_-]?id)",
    re.I,
)
_BEARER_LOG_RE = re.compile(r"(?i)\b(bearer|basic)\s+[A-Za-z0-9._~+/=-]{4,}")
_KV_LOG_SECRET_RE = re.compile(
    r"(?i)(\b(?:access[_-]?token|refresh[_-]?token|id[_-]?token|token|secret|password|passwd|cookie|authorization|api[_-]?key|x-api-key)\b[\x22\x27]?\s*[:=]\s*[\x22\x27]?)([^\s,;}\]，。；：、\x22\x27）】]+)"
)


def _is_log_secret_key(key: Any) -> bool:
    name = str(key or "").strip()
    return name.lower() in _SENSITIVE_HEADERS or bool(_LOG_SECRET_KEY_RE.search(name))


def _mask_log_text(text: Any) -> str:
    value = "" if text is None else str(text)
    value = re.sub(r"(?is)(<[\w:.-]*(?:password|secret|token|authorization|cookie|api[_-]?key)[\w:.-]*\b[^>]*>)[^<]*", r"\1******", value)
    value = _BEARER_LOG_RE.sub(r"\1 ******", value)
    value = _KV_LOG_SECRET_RE.sub(r"\1******", value)
    return value


def _clip_log_text(text: Any, limit: int = _LOG_MAX_TEXT) -> str:
    value = _mask_log_text(text)
    if len(value) <= limit:
        return value
    return value[: max(1, limit - 1)] + "…"


def _mask_log_value(value: Any, _depth: int = 0) -> Any:
    """Deep-mask credential-like dict keys and credential-shaped text for log details."""
    if _depth > 8:
        return "…"
    if isinstance(value, dict):
        masked: Dict[str, Any] = {}
        for key, val in value.items():
            if _is_log_secret_key(key) or (key == "value" and _is_log_secret_key(value.get("name"))):
                masked[str(key)] = _LOG_MASK
            else:
                masked[str(key)] = _mask_log_value(val, _depth + 1)
        return masked
    if isinstance(value, (list, tuple)):
        return [_mask_log_value(item, _depth + 1) for item in list(value)[:50]]
    if isinstance(value, str):
        return _mask_log_text(value)
    if isinstance(value, (int, float, bool)) or value is None:
        return value
    return _mask_log_text(str(value))


def evidence_view(value):
    """Return a display copy without shortening historical arrays or editing stored evidence."""
    if isinstance(value, dict):
        return {k: _LOG_MASK if _is_log_secret_key(k) or (
            k == "value" and _is_log_secret_key(value.get("name"))
        ) else evidence_view(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [evidence_view(item) for item in value]
    if isinstance(value, str):
        text = re.sub(r"(?i)v3tok-[a-z0-9_.-]+", _LOG_MASK, _mask_log_text(value))
        return re.sub(r"(?<!\d)(1[3-9]\d)\d{4}(\d{4})(?!\d)", r"\1****\2", text)
    return value


def _mask_log_url(url: Any) -> str:
    """Mask userinfo and sensitive query params in a URL before logging it."""
    raw = str(url or "")
    try:
        from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

        parts = urlsplit(raw)
        netloc = parts.netloc
        if "@" in netloc:
            netloc = "******@" + netloc.rsplit("@", 1)[1]
        query = parts.query
        if query:
            pairs = parse_qsl(query, keep_blank_values=True)
            query = urlencode([(k, _LOG_MASK if _is_log_secret_key(k) else v) for k, v in pairs])
        return _mask_log_text(urlunsplit((parts.scheme, netloc, parts.path, query, parts.fragment)))
    except Exception:
        return _mask_log_text(raw)


def _brief_log_headers(headers: Any, limit: int = 20) -> Dict[str, str]:
    out: Dict[str, str] = {}
    try:
        for key, value in list((headers or {}).items())[:limit]:
            out[str(key)] = _LOG_MASK if _is_log_secret_key(key) else _clip_log_text(value, 160)
    except Exception:
        return out
    return out


def _preview_log_body(value: Any, limit: int = 500) -> Optional[str]:
    """Compact masked preview of a request/response body for log detail."""
    if value is None:
        return None
    try:
        if isinstance(value, str):
            return _clip_log_text(value, limit)
        rendered = json.dumps(_mask_log_value(value), ensure_ascii=False, default=str)
        return rendered if len(rendered) <= limit else rendered[: max(1, limit - 1)] + "…"
    except Exception:
        return _clip_log_text(value, limit)


def _log_header_value(headers: Any, name: str) -> str:
    try:
        for key, value in (headers or {}).items():
            if str(key).lower() == name.lower():
                return str(value)
    except Exception:
        pass
    return ""


_LOG_MAX_BYTES = 2 * 1024 * 1024
_LOG_PROCESS_BYTES = 32 * 1024 * 1024
_LOG_SECONDS = 300


class _RunLogCollector:
    _lock = Lock()
    reserved = 0
    active = 0
    scope = None
    row_index = None
    """Best-effort structured execution-log buffer for one run_orchestration call.

    Logging must never break execution: public helpers swallow their own exceptions.
    Values discovered under credential-like keys (env/data/extracted/response) are also
    tracked and scrubbed from every emitted string as a second line of defence.
    """

    def __init__(self, *, capture: bool, trace_id: str, started: float):
        self.capture = bool(capture)
        self.trace_id = trace_id
        self.started = started
        self.events: List[Dict[str, Any]] = []
        self._secrets: Set[str] = set()
        self._truncated = False
        self.used = 0
        self.open = self.capture
        if self.open:
            with self._lock:
                type(self).active += 1

    def close(self):
        with self._lock:
            if self.open:
                type(self).reserved -= self.used
                type(self).active -= 1
                self.open = False
        self.capture = False
        self._secrets.clear()
        self.events.clear()

    def truncate(self, reason):
        if self._truncated:
            return
        self._truncated = True
        self.capture = False
        self.events.append(dict(ts=_now_iso(), offset_ms=round((time.perf_counter()-self.started)*1000, 2),
                                level="warn", phase="run", message=reason + "，后续日志已省略"))

    def add_secrets(self, data: Any, _depth: int = 0, _under_secret: bool = False) -> None:
        if not self.capture or _depth > 6:
            return
        try:
            if isinstance(data, dict):
                for key, value in data.items():
                    secret = _under_secret or _is_log_secret_key(key)
                    if secret and isinstance(value, (str, int, float)) and not isinstance(value, bool):
                        self._register_secret(value)
                    elif secret and isinstance(value, (dict, list, tuple)):
                        self.add_secrets(value, _depth + 1, True)
                    else:
                        self.add_secrets(value, _depth + 1, False)
            elif isinstance(data, (list, tuple)):
                for item in list(data)[:100]:
                    self.add_secrets(item, _depth + 1, _under_secret)
            elif _under_secret and isinstance(data, (str, int, float)) and not isinstance(data, bool):
                self._register_secret(data)
        except Exception:
            pass

    def _register_secret(self, value: Any) -> None:
        try:
            raw = str(value).strip()
            if not raw:
                return
            candidates = [raw]
            if raw.lower().startswith(("bearer ", "basic ")):
                candidates.append(raw.split(None, 1)[1].strip())
            for item in candidates:
                if len(item) >= 4:
                    if len(self._secrets) >= 512 or len(item) > 8192:
                        return self.truncate("脱敏缓冲达到上限")
                    self._secrets.add(item)
        except Exception:
            pass

    def _scrub_text(self, text: str) -> str:
        if not self._secrets:
            return text
        out = text
        for secret in sorted(self._secrets, key=len, reverse=True):
            if secret and secret in out:
                out = out.replace(secret, _LOG_MASK)
        return out

    def _scrub_value(self, value: Any, _depth: int = 0) -> Any:
        if _depth > 8:
            return "…"
        if isinstance(value, dict):
            return {k: self._scrub_value(v, _depth + 1) for k, v in value.items()}
        if isinstance(value, list):
            return [self._scrub_value(v, _depth + 1) for v in value]
        if isinstance(value, str):
            return self._scrub_text(value)
        return value

    def emit(
        self,
        level: str,
        phase: str,
        message: str,
        *,
        node_id: Any = None,
        alias: Any = None,
        attempt: Any = None,
        detail: Any = None,
    ) -> None:
        if not self.capture:
            return
        if node_id and self.scope is not None and node_id not in self.scope:
            return
        try:
            if len(self.events) >= _LOG_MAX_EVENTS:
                return self.truncate(f"日志条数达到上限 {_LOG_MAX_EVENTS}")
            if time.perf_counter() - self.started >= _LOG_SECONDS:
                return self.truncate("采集时间达到上限")
            event: Dict[str, Any] = {
                "ts": _now_iso(),
                "offset_ms": round((time.perf_counter() - self.started) * 1000, 2),
                "level": level if level in ("info", "warn", "error", "debug") else "info",
                "phase": phase,
                "message": self._scrub_text(_clip_log_text(message, 600)),
            }
            if self.row_index is not None:
                event["row_index"] = self.row_index
            if node_id is not None:
                event["node_id"] = str(node_id)
            if alias is not None:
                event["alias"] = str(alias)
            if attempt is not None:
                try:
                    event["attempt"] = int(attempt)
                except (TypeError, ValueError):
                    pass
            if detail is not None:
                event["detail"] = self._scrub_value(_mask_log_value(detail))
            size = len(json.dumps(event, ensure_ascii=False).encode("utf-8"))
            with self._lock:
                if self.used + size > _LOG_MAX_BYTES or type(self).reserved + size > _LOG_PROCESS_BYTES:
                    return self.truncate("日志容量达到上限")
                type(self).reserved += size
                self.used += size
            self.events.append(event)
        except Exception:
            pass


def effective_node_config(node: Dict[str, Any], interface: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    if node.get("nodeType")=="UI_ACTION":
        return dict(path="",method="UI",headers={},query={},body=node["config"]["bindings"],assertions=[],extractors=[])
    iface = interface or {}
    overrides = node.get("overrides") or {}
    headers = _build_headers(iface.get("headers"), overrides.get("headers"), overrides.get("remove_headers"))
    query = dict(iface.get("query") or {})
    query.update(overrides.get("query") or {})
    for key in overrides.get("remove_query") or []:
        query.pop(key, None)
    path = overrides["path"] if "path" in overrides else iface.get("path", "")
    body = overrides["body"] if "body" in overrides else iface.get("body")
    assertions = overrides["assertions"] if "assertions" in overrides else iface.get("assertions", [])
    extractors = overrides["extractors"] if "extractors" in overrides else iface.get("extractors", [])
    method = (overrides.get("method") or iface.get("method") or "GET").upper()
    return {
        "method": str(method),
        "path": str(path or ""),
        "headers": headers,
        "query": query,
        "body": body,
        "body_type": (iface.get("body_type") or "json").lower(),
        "assertions": list(assertions or []),
        "extractors": list(extractors or []),
    }


def _collect_placeholders(value: Any) -> Set[str]:
    found: Set[str] = set()
    if isinstance(value, str):
        for m in _VAR_RE.finditer(value):
            found.add(m.group(1).strip())
    elif isinstance(value, list):
        for item in value:
            found.update(_collect_placeholders(item))
    elif isinstance(value, dict):
        for v in value.values():
            found.update(_collect_placeholders(v))
    return found


def collect_data_fields(node: Dict[str, Any], interface: Optional[Dict[str, Any]]) -> List[str]:
    """Data columns required by the effective config of one node (used by validation/UI parity)."""
    cfg = effective_node_config(node, interface)
    fields: Set[str] = set()
    for key in ("path", "headers", "query", "body", "assertions", "extractors"):
        fields.update(_DATA_FIELD_RE.findall(json.dumps(cfg[key], ensure_ascii=False)))
    return sorted(fields)


def _render_config(cfg: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "method": cfg["method"],
        "path": (_VAR_RE.sub(lambda m: quote(str(render_value(m.group(), context)), safe=""),
                             cfg["path"].split("?", 1)[0]) +
                 (str(render_value("?" + cfg["path"].split("?", 1)[1], context)) if "?" in cfg["path"] else "")
                 if cfg.get("encode_path") else str(render_value(cfg["path"], context))),
        "headers": {str(k): render_value(v, context) for k, v in cfg["headers"].items()},
        "query": {str(k): render_value(v, context) for k, v in cfg["query"].items()},
        "body": render_value(cfg["body"], context),
        "body_type": cfg["body_type"],
        # Assertions are rendered after extraction, so same-node SQL assertions can reference
        # outputs produced by this node (e.g. {{nodes.createSubs.subsId}}).
        "assertions": cfg["assertions"],
        "extractors": cfg["extractors"],
    }


def _assert_no_unresolved(value: Any, where: str) -> None:
    remaining = _collect_placeholders(value)
    if remaining:
        raise ValueError(f"{where} 存在无法解析的变量: " + ", ".join(sorted(remaining)))


async def execute_readonly_sql(sql: str, limit: int = 500) -> Dict[str, Any]:
    """Execute a read-only SELECT/WITH against the local QA demo database."""
    from app.api.v1.workspace_v2 import _validate_readonly_sql

    safe_sql = _validate_readonly_sql(sql)
    async with AsyncSessionLocal() as session:
        try:
            result = await session.execute(text(safe_sql))
            keys = list(result.keys())
            fetched = result.fetchmany(max(1, min(limit, 500)))
            rows = [dict(zip(keys, r)) for r in fetched]
            return {"rendered_sql": safe_sql, "columns": keys, "rows": rows, "row_count": len(rows)}
        except Exception as exc:
            raise ValueError(f"只读 SQL 执行失败: {exc}") from exc


def _apply_test_db_field_map(rows: List[Dict[str, Any]], field_map: Dict[str, str]) -> List[Dict[str, Any]]:
    mapped: List[Dict[str, Any]] = []
    for row in rows:
        if field_map:
            out: Dict[str, Any] = {}
            for target, column in field_map.items():
                if column in row:
                    out[target] = row[column]
                elif target in row:
                    out[target] = row[target]
                else:
                    raise ValueError(f"运行时动态提取映射失败：结果中不存在列 {column!r}（目标字段 {target!r}）")
            mapped.append(out)
        else:
            mapped.append(dict(row))
    return mapped


async def resolve_run_rows(
    case: Dict[str, Any],
    *,
    mode: str,
    row_id: Optional[str] = None,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], str]:
    """Return (rows_for_execution, dataset_snapshot, source_mode).

    Static datasets use enabled rows; runtime dynamic extraction re-queries the test DB on every run
    and freezes the fetched values into the run snapshot.
    """
    dataset = case.get("dataset") or {}
    ds_mode = (dataset.get("mode") or "static").lower()
    source_mode = dataset.get("source_mode") or ("db_dynamic" if ds_mode == "dynamic" else "manual")
    if ds_mode == "dynamic":
        extraction = dataset.get("extraction") or {}
        sql = (extraction.get("sql") or "").strip()
        if not sql:
            raise V3PreflightError("当前用例为运行时动态提取模式，但尚未配置只读 SQL")
        field_map = extraction.get("field_map") or {}
        try:
            extracted = await execute_readonly_sql(sql, limit=500)
        except Exception as exc:
            raise V3PreflightError(f"运行时动态提取失败：{exc}") from exc
        try:
            mapped = _apply_test_db_field_map(extracted["rows"], field_map)
        except ValueError as exc:
            raise V3PreflightError(str(exc)) from exc
        if not mapped:
            raise V3PreflightError("运行时动态提取未返回可用数据；请检查只读 SQL 条件或预置数据是否已被消耗")
        rows = []
        for idx, values in enumerate(mapped):
            label = str(values.get("name") or values.get("phone") or f"动态第 {idx + 1} 行")
            rows.append({"id": f"dynamic-row-{idx + 1}", "label": label, "enabled": True, "values": values})
        if mode == "single":
            chosen = next((r for r in rows if r["id"] == row_id), rows[0])
            rows = [chosen]
        snapshot = [{"row_index": i + 1, "label": r["label"], "values": r["values"]} for i, r in enumerate(rows)]
        return rows, snapshot, "db_dynamic"

    all_rows = list(dataset.get("rows") or [])
    enabled = [r for r in all_rows if r.get("enabled", True)]
    synthetic = {"id": "__empty_row__", "label": "无数据字段", "enabled": True, "values": {}}
    if mode == "single":
        chosen = None
        if row_id:
            chosen = next((r for r in all_rows if r.get("id") == row_id), None)
            if chosen is None:
                raise V3PreflightError("所选数据行不存在，请刷新数据面板后重试")
        else:
            chosen = enabled[0] if enabled else None
        rows = [chosen if chosen is not None else synthetic]
    else:
        rows = enabled or [synthetic]
    return rows, [], source_mode


def _build_run_graph(case: Dict[str, Any], interfaces_by_id: Dict[str, Dict[str, Any]], scope: str = "all") -> Dict[str, Any]:
    orchestration = case.get("orchestration") or {}
    nodes = list(orchestration.get("nodes") or [])
    edges = list(orchestration.get("edges") or [])
    if not nodes:
        raise V3PreflightError("当前用例还没有编排节点，请先从左侧接口库添加节点")
    node_by_id = {n.get("id"): n for n in nodes}
    node_ids = set(node_by_id.keys())

    # Validate edges & aliases
    alias_seen: Set[str] = set()
    for n in nodes:
        alias = str(n.get("alias") or "").strip()
        if not alias:
            raise V3PreflightError("存在未设置别名的节点")
        if alias in alias_seen:
            raise V3PreflightError(f"节点别名重复：{alias}，请修改节点别名后再运行")
        alias_seen.add(alias)
        iface_id = n.get("interface_id")
        if iface_id and iface_id not in interfaces_by_id:
            raise V3PreflightError(f"节点 {alias} 引用的接口已不存在（{iface_id}），请重新绑定接口")
    valid_edges: List[Dict[str, Any]] = []
    for e in edges:
        s, t = e.get("source"), e.get("target")
        if s not in node_ids or t not in node_ids:
            raise V3PreflightError("编排中存在指向不存在节点的连线，请删除后重连")
        if s == t:
            raise V3PreflightError("不允许节点自环连线")
        valid_edges.append(e)

    enabled_nodes = [n for n in nodes if not n.get("disabled")]
    if not enabled_nodes:
        raise V3PreflightError("当前用例没有启用节点；请至少启用一个节点后再运行")

    # Optional 'main chain only' scope: largest weakly connected component among enabled nodes
    scope_ids = {n["id"] for n in enabled_nodes}
    if scope == "main":
        adj: Dict[str, Set[str]] = {nid: set() for nid in scope_ids}
        for e in valid_edges:
            if e["source"] in scope_ids and e["target"] in scope_ids:
                adj[e["source"]].add(e["target"])
                adj[e["target"]].add(e["source"])
        visited: Set[str] = set()
        comps: List[Set[str]] = []
        for nid in [n["id"] for n in enabled_nodes]:
            if nid in visited:
                continue
            stack = [nid]
            comp: Set[str] = set()
            while stack:
                cur = stack.pop()
                if cur in visited:
                    continue
                visited.add(cur)
                comp.add(cur)
                stack.extend(adj.get(cur, set()) - visited)
            comps.append(comp)
        comps.sort(key=lambda c: (-len(c), [n["id"] for n in enabled_nodes].index(next(iter(c)))))
        scope_ids = comps[0] if comps else scope_ids

    disabled_ids = {n["id"] for n in nodes if n.get("disabled")}
    # Propagate skip: nodes whose every original predecessor is disabled/skipped
    skipped_ids: Set[str] = set()
    changed = True
    while changed:
        changed = False
        for n in enabled_nodes:
            nid = n["id"]
            if nid in skipped_ids or nid not in scope_ids:
                continue
            preds = [e["source"] for e in valid_edges if e["target"] == nid]
            if preds and all(p in disabled_ids or p in skipped_ids for p in preds):
                skipped_ids.add(nid)
                changed = True

    runnable = [n for n in enabled_nodes if n["id"] in scope_ids and n["id"] not in skipped_ids]
    runnable_ids = {n["id"] for n in runnable}
    if not runnable:
        raise V3PreflightError("没有可运行的启用节点（可能全部被禁用或被孤立）")

    # Cycle check + ancestor computation on runnable graph
    in_edges: Dict[str, List[str]] = {nid: [] for nid in runnable_ids}
    out_edges: Dict[str, List[str]] = {nid: [] for nid in runnable_ids}
    for e in valid_edges:
        if e["source"] in runnable_ids and e["target"] in runnable_ids:
            in_edges[e["target"]].append(e["source"])
            out_edges[e["source"]].append(e["target"])
    indeg = {nid: len(in_edges[nid]) for nid in runnable_ids}
    queue = [nid for nid in runnable_ids if indeg[nid] == 0]
    topo: List[str] = []
    while queue:
        cur = queue.pop(0)
        topo.append(cur)
        for nxt in out_edges[cur]:
            indeg[nxt] -= 1
            if indeg[nxt] == 0:
                queue.append(nxt)
    if len(topo) != len(runnable_ids):
        raise V3PreflightError("编排图存在环，请断开循环依赖后再运行")

    ancestors: Dict[str, Set[str]] = {nid: set() for nid in runnable_ids}
    for nid in topo:
        for pred in in_edges[nid]:
            ancestors[nid].add(pred)
            ancestors[nid].update(ancestors[pred])
    alias_by_id = {n["id"]: n["alias"] for n in runnable}
    alias_to_id = {a: i for i, a in alias_by_id.items()}

    # Variable reference validation for runnable nodes
    errors: List[str] = []
    for n in runnable:
        iface = interfaces_by_id.get(n.get("interface_id"))
        cfg = effective_node_config(n, iface)
        for ref in references(n.get("lookup") or {}):
            if alias_to_id.get(ref) not in ancestors[n["id"]]:
                errors.append(f"组件依赖 {ref}，请连线并包含上游节点")
        param_placeholders = _collect_placeholders({k: cfg[k] for k in ("path", "headers", "query", "body")})
        assertion_placeholders = _collect_placeholders(cfg["assertions"])
        for ph in (param_placeholders | assertion_placeholders):
            if ph.startswith("$") or ph.startswith("data.") or ph.startswith("env."):
                continue
            m = re.match(r"nodes\.([A-Za-z0-9_\-]+)\.([A-Za-z0-9_\-]+)$", ph)
            if not m:
                continue
            ref_alias = m.group(1)
            ref_id = alias_to_id.get(ref_alias)
            if ref_id is None:
                errors.append(f"节点 {n['alias']} 引用了不存在的节点别名 {ref_alias}")
            elif ref_id == n["id"]:
                # 同一节点的 SQL 断言允许引用本节点刚提取的输出（先提取、后断言）；
                # 请求参数/请求体/断言中的普通变量仍只允许引用祖先节点。
                if ph in param_placeholders:
                    errors.append(f"节点 {n['alias']} 的请求参数不能引用自身输出（{ref_alias}）")
            elif ref_id not in ancestors[n["id"]]:
                errors.append(f"节点 {n['alias']} 只能引用祖先节点的输出（当前引用了 {ref_alias}）")
    if errors:
        raise V3PreflightError("变量引用校验失败", errors)

    skipped_outside = [n for n in enabled_nodes if n["id"] not in scope_ids]
    skipped_by_disable = [n for n in enabled_nodes if n["id"] in scope_ids and n["id"] in skipped_ids]
    disabled_in_scope = [n for n in nodes if n.get("disabled") and n["id"] in scope_ids]
    return {
        "nodes": nodes,
        "edges": valid_edges,
        "node_by_id": node_by_id,
        "ifaces": interfaces_by_id,
        "runnable": runnable,
        "runnable_ids": runnable_ids,
        "alias_by_id": alias_by_id,
        "alias_to_id": alias_to_id,
        "in_edges": in_edges,
        "out_edges": out_edges,
        "topo": topo,
        "skipped_outside": skipped_outside,
        "skipped_by_disable": skipped_by_disable,
        "disabled_in_scope": disabled_in_scope,
        "skipped_ids": skipped_ids,
    }


def _build_headers(env_hdrs, iface_hdrs, removed=None):
    omitted = {k.lower() for k in removed or []}
    entries = {k.lower(): (k, v) for layer in (env_hdrs, iface_hdrs)
               for k, v in (layer or {}).items() if k.lower() not in omitted}
    return dict(entries.values())


def validate_request(cfg, opts, env, mock=False):
    profile = validate_session(opts, env)
    validate_options(opts, cfg["method"], mock)
    _poll_options(opts, cfg["method"])
    if not cfg["path"].strip():
        raise ValueError("缺少请求路径")
    timeout = int(opts.get("timeout_ms", 30000))
    if not 100 <= timeout <= 120000:
        raise ValueError("超时时间须在 100–120000 ms 内")
    for name in cfg["headers"]:
        if not re.fullmatch(r"[A-Za-z0-9!#$%&'*+.^_`|~-]+", name):
            raise ValueError("请求头名称无效")
    for group, field in (("assertions", "type"), ("extractors", "source")):
        for rule in cfg[group] or []:
            kind = (rule.get(field) or ("status_code" if field == "type" else "json")).lower()
            if field == "source" and kind not in ("json", "jsonpath", "header", "xpath", "regex"):
                raise ValueError("不支持的提取器来源")
            expr = (rule.get("expr") or "").strip()
            if field == "type":
                if kind not in ("status_code", "response_time", "body_contains", "header", "size",
                                "sha256", "filename", "mime", "xpath", "jsonpath", "sql"):
                    raise ValueError("不支持的断言类型")
                operator = (rule.get("operator") or "eq").lower()
                if operator not in ("eq", "ne", "contains", "not_contains", "in", "gt", "gte", "lt", "lte", "exists", "not_null"):
                    raise ValueError("不支持的比较方式")
                if operator not in ("exists", "not_null") and "expected" not in rule:
                    raise ValueError("缺少断言期望值")
            if field == "source" and (not expr or not (rule.get("name") or "").strip()):
                raise ValueError("提取器需要名称和表达式")
            if kind in ("xpath", "jsonpath", "header") and not expr:
                raise ValueError(kind + " 缺少表达式")
            if kind == "sql" and not (rule.get("sql") or "").strip():
                raise ValueError("缺少 SQL 语句")
            if kind == "xpath":
                if opts.get("mode") not in ("xml", "soap"):
                    raise ValueError("XPath 需要 XML 或 SOAP 响应模式")
                xml_lookup({"_xml": (Element("root"), namespaces(opts))}, expr)
            if kind == "regex":
                try:
                    re.compile(expr)
                except re.error:
                    raise ValueError("正则表达式无效") from None
    return profile, timeout / 1000


def _poll_options(opts, method):
    if not opts.get("poll_path"):
        return None
    if method != "GET":
        raise ValueError("状态轮询仅允许独立 GET，提交节点不会重发")
    states = [set(x.strip() for x in str(opts.get(k, "")).split(",") if x.strip())
              for k in ("pending", "success", "failure")]
    pending, success, failure = states
    if not pending or not success or sum(map(len, states)) != len(set.union(*states)):
        raise ValueError("请填写互不重叠的处理中、成功和失败状态")
    count = int(opts.get("attempts", 5))
    interval = int(opts.get("interval_ms", 1000))
    deadline = int(opts.get("deadline_ms", 30000))
    if not (1 <= count <= 20 and 100 <= interval <= 60000 and 100 <= deadline <= 120000):
        raise ValueError("轮询次数、间隔或总时限超出范围")
    return pending, success, failure, count, interval, time.monotonic() + deadline / 1000


def _apply_extractors(
    extractors: Optional[List[Dict[str, Any]]],
    response: Dict[str, Any],
) -> Tuple[Dict[str, Any], List[str]]:
    extracted: Dict[str, Any] = {}
    missing: List[str] = []
    lower_headers = {str(k).lower(): v for k, v in (response.get("headers") or {}).items()}
    resp_json = response.get("json")
    resp_text = response.get("text") or ""
    for rule in extractors or []:
        name = str(rule.get("name") or "").strip()
        source = str(rule.get("source") or "json").lower()
        expr = str(rule.get("expr") or "").strip()
        if not name:
            continue
        found, value = False, None
        if source in ("json", "jsonpath"):
            found, value = extract_jsonpath(resp_json, expr)
        elif source == "header":
            if expr.lower() in lower_headers:
                found, value = True, lower_headers[expr.lower()]
        elif source == "xpath":
            found, value = xml_lookup(response, expr)
        elif source == "regex":
            m = re.search(expr, resp_text)
            if m:
                found, value = True, (m.group(1) if m.groups() else m.group(0))
        if found:
            extracted[name] = value
        else:
            missing.append(name)
    return extracted, missing


async def _evaluate_assertions(
    assertions: List[Dict[str, Any]],
    response: Dict[str, Any],
    context: Dict[str, Any],
) -> Tuple[bool, List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Evaluate HTTP + SQL assertions. Returns (all_passed, assertion_results, sql_evidence)."""
    status_code = int(response.get("status_code") or 0)
    resp_json = response.get("json")
    resp_text = response.get("text") or ""
    duration_ms = float(response.get("duration_ms") or 0.0)
    if not assertions:
        passed = 200 <= status_code < 300
        return passed, [
            {
                "type": "status_code",
                "expr": "",
                "operator": "2xx",
                "expected": "200-299",
                "actual": status_code,
                "passed": passed,
                "message": "未配置断言：按 HTTP 2xx 判定" if passed else f"未配置断言且响应状态码为 {status_code}",
            }
        ], []
    results: List[Dict[str, Any]] = []
    sql_evidence: List[Dict[str, Any]] = []
    all_passed = True
    if not 200 <= status_code < 300 and not any(a.get("type") == "status_code" for a in assertions):
        all_passed = False
        results.append(dict(type="status_code", passed=False, actual=status_code,
                            expected="2xx", message="非预期 HTTP 状态"))
    for rule in assertions:
        a_type = str(rule.get("type") or "status_code").lower()
        operator = str(rule.get("operator") or "eq").lower()
        expr = str(rule.get("expr") or "")
        expected = render_value(rule.get("expected"), context)
        _assert_no_unresolved(expected, "断言期望值")
        exists = True
        actual: Any = None
        sql_info: Optional[Dict[str, Any]] = None
        if a_type == "status_code":
            actual = status_code
        elif a_type == "response_time":
            actual = round(duration_ms, 2)
        elif a_type == "body_contains":
            actual = resp_text
            if operator == "eq":
                operator = "contains"
        elif a_type == "header":
            actual = httpx.Headers(response.get("headers", {})).get(expr)
            exists = actual is not None
        elif a_type in ("size", "sha256", "filename", "mime"):
            actual = (response.get("transfer") or {}).get(a_type)
            exists = actual is not None
        elif a_type == "xpath":
            exists, actual = xml_lookup(response, expr)
        elif a_type == "jsonpath":
            exists, actual = extract_jsonpath(resp_json, expr)
        elif a_type == "sql":
            sql_template = str(rule.get("sql") or "")
            try:
                rendered_sql = str(render_value(sql_template, context))
                _assert_no_unresolved(rendered_sql, "SQL 断言")
                sql_info = await execute_readonly_sql(rendered_sql, limit=50)
                rows = sql_info.get("rows") or []
                if not rows:
                    exists = False
                    actual = None
                    expected_operator = operator
                else:
                    column = rule.get("column")
                    row0 = rows[0]
                    if column:
                        exists = column in row0
                        actual = row0.get(column)
                    else:
                        actual = row0[list(row0.keys())[0]] if row0 else None
                sql_info["label"] = rule.get("label") or "SQL 落库校验"
                sql_info["passed"] = True
            except Exception as exc:
                exists = False
                actual = None
                sql_info = {"rendered_sql": str(rule.get("sql") or ""), "error": str(exc), "rows": [], "columns": [], "row_count": 0, "label": rule.get("label") or "SQL 落库校验", "passed": False}
        else:
            results.append({
                "type": a_type, "expr": expr, "operator": operator, "expected": expected,
                "actual": None, "passed": False, "message": f"不支持的断言类型: {a_type}",
            })
            all_passed = False
            continue
        passed, message = _compare(operator, actual, expected, exists=exists)
        if exists and operator in ("eq", "ne") and isinstance(actual, bool) != isinstance(expected, bool):
            passed = operator == "ne"
            message = "布尔值类型不同"
        if a_type == "body_contains":
            actual = _clip_log_text(actual, 400)
            message = "文本断言通过" if passed else "文本断言失败"
        if isinstance(actual, (dict, list)):
            actual = _mask_log_value(actual)
            message = "结构化断言通过" if passed else "结构化断言失败"
        if _is_log_secret_key(expr):
            expected = actual = _LOG_MASK
            message = "敏感字段断言通过" if passed else "敏感字段断言失败"
        if sql_info is not None:
            sql_info["passed"] = passed
            sql_evidence.append(sql_info)
            # SQL evidence includes rendered SQL and returned rows for traceability
        if not passed:
            all_passed = False
        results.append({
            "type": a_type, "expr": expr, "operator": operator, "expected": expected,
            "actual": actual, "passed": passed, "message": message,
            "label": rule.get("label") if isinstance(rule, dict) else None,
            **({"sql": rule.get("sql")} if a_type == "sql" else {}),
        })
    return all_passed, results, sql_evidence


def _assertion_log_subject(assertion: Dict[str, Any]) -> str:
    atype = str(assertion.get("type") or "").lower()
    if atype == "jsonpath":
        return f"JSONPath {assertion.get('expr') or ''}".strip()
    if atype == "status_code":
        return "状态码"
    if atype == "response_time":
        return "响应耗时"
    if atype == "body_contains":
        return "响应文本"
    if atype == "sql":
        return "SQL 落库校验"
    return atype or "断言"


def _assertion_log_message(index: int, total: int, assertion: Dict[str, Any]) -> str:
    passed = bool(assertion.get("passed"))
    label = str(assertion.get("label") or "").strip()
    subject = _assertion_log_subject(assertion)
    if label:
        subject = f"{subject}（{label}）"
    verdict = "通过" if passed else "失败"
    message = str(assertion.get("message") or "")
    return f"断言 {index}/{total} {verdict}：{subject} · {_clip_log_text(message, 200)}"


def _assertion_log_detail(assertion: Dict[str, Any]) -> Dict[str, Any]:
    hint = " ".join(str(assertion.get(k) or "") for k in ("expr", "label"))
    secret_hint = bool(_LOG_SECRET_KEY_RE.search(hint))
    detail: Dict[str, Any] = {}
    for key, value in assertion.items():
        if key in ("actual", "expected") and secret_hint:
            detail[key] = _LOG_MASK
        elif key == "sql":
            detail[key] = _clip_log_text(value, 600)
        else:
            detail[key] = _mask_log_value(value)
    return detail


def _sql_log_message(sql_info: Dict[str, Any]) -> str:
    passed = bool(sql_info.get("passed"))
    label = str(sql_info.get("label") or "SQL 落库校验")
    row_count = sql_info.get("row_count", 0)
    message = f"SQL 落库校验{'通过' if passed else '失败'}：{label} · 返回 {row_count} 行"
    error = str(sql_info.get("error") or "").strip()
    if error:
        message += f" · {error}"
    return _clip_log_text(message, 500)


def _sql_log_detail(sql_info: Dict[str, Any]) -> Dict[str, Any]:
    rows = sql_info.get("rows") or []
    return {
        "label": sql_info.get("label") or "SQL 落库校验",
        "rendered_sql": _clip_log_text(sql_info.get("rendered_sql") or "", 600),
        "row_count": sql_info.get("row_count", 0),
        "columns": list(sql_info.get("columns") or [])[:20],
        "passed": bool(sql_info.get("passed")),
        "error": _clip_log_text(sql_info.get("error") or "", 300) if sql_info.get("error") else None,
        "sample_rows": _mask_log_value(rows[:2]),
    }


async def _execute_node_once(
    node: Dict[str, Any],
    interface: Optional[Dict[str, Any]],
    env: Any,
    env_ctx: Dict[str, Any],
    row_resolved: Dict[str, Any],
    outputs_by_alias: Dict[str, Dict[str, Any]],
    *,
    collector: Optional["_RunLogCollector"] = None,
    scene: Optional[dict] = None,
    sessions: Optional[RowSessions] = None,
    trace_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Execute one node with configured delay + assertion polling retries."""
    cfg = effective_node_config(node, interface)
    alias = str(node.get("alias") or "")
    op_name = (interface or {}).get("op_name") or alias
    node_id = node.get("id")

    def _emit(level: str, phase: str, message: str, *, attempt: Any = None, detail: Any = None) -> None:
        if collector is not None:
            collector.emit(level, phase, message, node_id=node_id, alias=alias, attempt=attempt, detail=detail)

    # Build variable context (only ancestors' outputs are referenced by validated configs)
    ctx: Dict[str, Any] = dict(env_ctx)
    for k, v in (row_resolved or {}).items():
        ctx[f"data.{k}"] = v
    for a, outs in outputs_by_alias.items():
        for k, v in (outs or {}).items():
            ctx[f"nodes.{a}.{k}"] = v
    started_at = _now_iso()
    node_started = time.perf_counter()
    delay_ms = max(0, min(int(node.get("delay_ms") or 0), 60000))
    retry_count = max(0, min(int(node.get("retry_count") or 0), 10))
    retry_interval_ms = max(0, min(int(node.get("retry_interval_ms") or 1000), 60000))
    _emit(
        "info",
        "node",
        f"节点开始：{alias}（{op_name}）",
        detail={
            "node_id": node_id,
            "interface_id": node.get("interface_id"),
            "op_name": op_name,
            "delay_ms": delay_ms,
            "retry_count": retry_count,
            "retry_interval_ms": retry_interval_ms,
            "expected_failure": bool(node.get("expected_failure")),
        },
    )
    if delay_ms:
        _emit("info", "node", f"节点 {alias} 延迟 {delay_ms}ms 后执行", detail={"delay_ms": delay_ms})
        await asyncio.sleep(delay_ms / 1000.0)

    request_snapshot: Dict[str, Any] = {}
    attempts: List[Dict[str, Any]] = []
    final_assertions: List[Dict[str, Any]] = []
    final_sql: List[Dict[str, Any]] = []
    final_extracted: Dict[str, Any] = {}
    final_response: Dict[str, Any] = {}
    final_error: Optional[str] = None
    passed = False

    try:
        opts = (interface or {}).get("transfer") or {}
        cfg["encode_path"] = opts.get("encode_path")
        if cfg["encode_path"]:
            _assert_no_unresolved(render_value(cfg["path"], ctx), "请求路径")
        rendered = _render_config(cfg, ctx)
        profile, timeout = validate_request(cfg, opts, env, bool(scene))
        sessions = sessions or RowSessions()
        safe_read = rendered["method"] in ("GET", "HEAD", "OPTIONS")
        if not safe_read:
            retry_count = 0
        poll = _poll_options(opts, rendered["method"])
        if poll:
            pending, success, failure, count, retry_interval_ms, deadline = poll
            retry_count = count - 1
        _assert_no_unresolved(rendered["path"], "请求路径")
        _assert_no_unresolved(rendered["headers"], "请求头")
        _assert_no_unresolved(rendered["query"], "查询参数")
        _assert_no_unresolved(rendered["body"], "请求体")
        base = env_base_url(env)
        path = rendered["path"]
        url = path if path.lower().startswith(("http://", "https://")) else f"{base}/{path.lstrip('/')}"
        headers = _build_headers(env_headers(env), rendered["headers"], (node.get("overrides") or {}).get("remove_headers"))
        # V4.2 run-to-service correlation.  The header is harmless for ordinary
        # HTTP services and gives a real target service a stable lookup key for
        # stdout/container logs.  User-supplied values remain authoritative.
        if trace_id:
            headers.setdefault("X-QA-Trace-Id", str(trace_id))
        request_snapshot = {
            "method": rendered["method"],
            "url": _mask_log_url(url),
            "headers": _mask_log_value(mask_headers(headers)),
            "query": _mask_log_value(rendered["query"]),
            "body": _mask_log_value(rendered["body"]),
            "body_type": rendered["body_type"],
        }
        for attempt_no in range(retry_count + 1):
            attempt_started = time.perf_counter()
            if attempt_no > 0 and retry_interval_ms:
                delay = retry_interval_ms / 1000.0
                if poll and time.monotonic() + delay >= deadline:
                    final_error = "轮询总时限不足以再次查询"
                    attempts[-1].update(status="failed", error=final_error)
                    break
                await asyncio.sleep(delay)
            _emit("info", "node", f"开始第 {attempt_no + 1}/{retry_count + 1} 次尝试", attempt=attempt_no + 1)
            # Never attach a preceding response to a later transport failure.
            final_response, final_assertions, final_sql, final_extracted = {}, [], [], {}
            attempt: Dict[str, Any] = {"attempt": attempt_no + 1, "status": "failed", "duration_ms": 0.0}
            try:
                _emit(
                    "info",
                    "request",
                    f"→ {rendered['method']} {_mask_log_url(url)}",
                    attempt=attempt_no + 1,
                    detail={
                        "method": rendered["method"],
                        "url": _mask_log_url(url),
                        "headers": _brief_log_headers(headers),
                        "query": _mask_log_value(rendered["query"]),
                        "body": _preview_log_body(rendered["body"]),
                        "body_type": rendered["body_type"],
                    },
                )
                budget = min(timeout, deadline - time.monotonic()) if poll else timeout
                if scene:
                    _emit("info", "mock", f"Mock · {scene['name']} v{scene['version']} · 未发送真实请求", attempt=attempt_no + 1)
                    operation = simulate(scene)
                else:
                    operation = _do_http_request(
                        rendered["method"], url, headers, rendered["query"], rendered["body"], rendered["body_type"],
                        opts, getattr(env, "http_project", None), sessions, profile
                    )
                response = await asyncio.wait_for(operation, timeout=budget)
                if opts.get("mode") in ("xml", "soap"):
                    response["transfer_error"] = xml_error(response, opts)
                if opts.get("mode") == "graphql":
                    response["transfer_error"] = graphql_error(response, opts)
                final_response = response
                attempt.update(response_status=response["status_code"], transfer=response.get("transfer"))
                if response.get("transfer_error"):
                    raise ValueError(response["transfer_error"])
                if poll:
                    found, state = extract_jsonpath(response.get("json"), opts["poll_path"])
                    if not 200 <= response["status_code"] < 300 or not found:
                        raise ValueError("轮询 HTTP 异常或缺少状态字段")
                    state = str(state)
                    if state in pending:
                        final_error = "轮询次数耗尽，仍在处理中"
                        attempt.update(status="pending", duration_ms=response["duration_ms"], state=state)
                        if attempt_no == retry_count:
                            attempt.update(status="failed", error=final_error)
                        attempts.append(attempt)
                        _emit("info", "retry", "任务处理中", attempt=attempt_no + 1)
                        continue
                    if state not in success:
                        raise ValueError("任务明确失败" if state in failure else "未知任务状态，已停止轮询")
                    attempt["state"] = state
                if collector is not None:
                    collector.add_secrets(response.get("json"))
                    collector.add_secrets(response.get("headers"))
                response_status = response.get("status_code")
                _emit(
                    "info" if int(response_status or 0) < 400 else "warn",
                    "response",
                    f"← HTTP {response_status} · {response.get('duration_ms')}ms",
                    attempt=attempt_no + 1,
                    detail={
                        "status_code": response_status,
                        "duration_ms": response.get("duration_ms"),
                        "content_type": _log_header_value(response.get("headers"), "content-type"),
                        "headers": _brief_log_headers(response.get("headers")),
                        "body": _preview_log_body(
                            response.get("json") if response.get("json") is not None else response.get("text")
                        ),
                    },
                )
                # Extract first, so same-node SQL assertions can reference extracted outputs
                extracted, missing = _apply_extractors(cfg["extractors"], response)
                if collector is not None:
                    collector.add_secrets(extracted)
                if cfg["extractors"]:
                    masked_extracted = _mask_log_value(extracted)
                    hit_parts = [f"{k}={_clip_log_text(v, 80)}" for k, v in masked_extracted.items()]
                    if hit_parts:
                        _emit(
                            "info",
                            "extract",
                            f"提取器命中 {len(extracted)} 项：" + "，".join(hit_parts),
                            attempt=attempt_no + 1,
                            detail={"extracted": masked_extracted, "missing": list(missing)},
                        )
                    if missing:
                        _emit(
                            "warn",
                            "extract",
                            "提取器未取到值: " + ", ".join(str(m) for m in missing),
                            attempt=attempt_no + 1,
                            detail={"extracted": masked_extracted, "missing": list(missing)},
                        )
                extracted_ctx = dict(ctx)
                for k, v in extracted.items():
                    extracted_ctx[f"nodes.{alias}.{k}"] = v
                assertions_ok, assertion_results, sql_evidence = await _evaluate_assertions(
                    rendered["assertions"], response, extracted_ctx
                )
                final_assertions = assertion_results
                final_sql = sql_evidence
                final_extracted = extracted
                for assertion_index, assertion_result in enumerate(assertion_results, start=1):
                    _emit(
                        "info" if assertion_result.get("passed") else "error",
                        "assertion",
                        _assertion_log_message(assertion_index, len(assertion_results), assertion_result),
                        attempt=attempt_no + 1,
                        detail={"index": assertion_index, **_assertion_log_detail(assertion_result)},
                    )
                for sql_info in sql_evidence:
                    _emit(
                        "info" if sql_info.get("passed") else "error",
                        "sql",
                        _sql_log_message(sql_info),
                        attempt=attempt_no + 1,
                        detail=_sql_log_detail(sql_info),
                    )
                attempt.update({
                    "response_status": response.get("status_code"),
                    "http_status": response.get("status_code"),
                    "assertions": assertion_results,
                    "sql_evidence": sql_evidence,
                })
                if missing:
                    passed = False
                    final_error = "提取器未取到值: " + ", ".join(missing)
                    attempt["error"] = final_error
                elif not assertions_ok:
                    passed = False
                    failed_msgs = [a.get("message") for a in assertion_results if not a.get("passed")]
                    final_error = "断言失败: " + "；".join(str(m) for m in failed_msgs) if failed_msgs else "断言失败"
                    attempt["error"] = final_error
                else:
                    passed = True
                    final_error = None
                    attempt["status"] = "passed"
                    attempt.pop("error", None)
            except Exception as exc:
                passed = False
                final_error = _clip_log_text(exc, 300)
                if isinstance(exc, (httpx.HTTPError, asyncio.TimeoutError)):
                    final_error = ("请求超时或传输中断，未完整读取" if safe_read else
                                   "提交结果未知，未自动重发，请核对业务记录")
                if isinstance(exc, asyncio.TimeoutError) and opts.get("mode") in ("sse", "ndjson"):
                    final_error = "流式请求超过单次总时限，未完整读取"
                    if not safe_read:
                        final_error += "，提交结果未知，未自动重发"
                attempt["error"] = final_error
                attempt.setdefault("response_status", 0)
                _emit(
                    "error",
                    "error",
                    f"第 {attempt_no + 1} 次尝试异常：{_clip_log_text(final_error, 200)}",
                    attempt=attempt_no + 1,
                    detail={"attempt": attempt_no + 1, "error_type": type(exc).__name__, "error": _clip_log_text(final_error, 500)},
                )
            attempt["duration_ms"] = round((time.perf_counter() - attempt_started) * 1000, 2)
            attempts.append(attempt)
            if passed or poll:
                break
            if attempt_no < retry_count:
                delay_text = f"{retry_interval_ms}ms 后重试" if retry_interval_ms else "立即重试"
                retry_error = str(attempt.get("error") or final_error or "未知错误")
                _emit(
                    "warn",
                    "retry",
                    f"第 {attempt_no + 1}/{retry_count + 1} 次尝试失败，{delay_text}：{_clip_log_text(retry_error, 160)}",
                    attempt=attempt_no + 1,
                    detail={
                        "attempt": attempt_no + 1,
                        "retry_count": retry_count,
                        "retry_interval_ms": retry_interval_ms,
                        "error": _clip_log_text(retry_error, 400),
                    },
                )
    except Exception as exc:
        passed = False
        final_error = _clip_log_text(exc, 300)
        attempts.append({"attempt": 1, "status": "failed", "duration_ms": round((time.perf_counter() - node_started) * 1000, 2), "error": final_error})
        _emit(
            "error",
            "error",
            f"节点 {alias} 准备/执行异常：{_clip_log_text(final_error, 200)}",
            attempt=1,
            detail={"attempt": 1, "error_type": type(exc).__name__, "error": _clip_log_text(final_error, 500)},
        )

    duration_ms = round((time.perf_counter() - node_started) * 1000, 2)
    _emit(
        "info" if passed else "error",
        "node",
        (
            f"节点完成：{alias} 通过 · 耗时 {duration_ms}ms · 尝试 {len(attempts)} 次"
            if passed
            else f"节点失败：{alias} · 耗时 {duration_ms}ms · 尝试 {len(attempts)} 次 · {_clip_log_text(final_error or '未知错误', 160)}"
        ),
        detail={
            "status": "passed" if passed else "failed",
            "duration_ms": duration_ms,
            "attempt_count": len(attempts),
            "http_status": final_response.get("status_code"),
            "passed_assertions": sum(1 for a in final_assertions if a.get("passed")),
            "failed_assertions": sum(1 for a in final_assertions if not a.get("passed")),
            "error": _clip_log_text(final_error or "", 500) if final_error else None,
        },
    )
    return {
        "node_id": node.get("id"),
        "alias": alias,
        "interface_id": node.get("interface_id"),
        "op_name": (interface or {}).get("op_name") or alias,
        "status": "passed" if passed else "failed",
        "expected_failure": bool(node.get("expected_failure")),
        "delay_ms": delay_ms,
        "retry_count": retry_count,
        "retry_interval_ms": retry_interval_ms,
        "attempt_count": len(attempts),
        "duration_ms": duration_ms,
        "started_at": started_at,
        "finished_at": _now_iso(),
        "request": request_snapshot,  # masked headers; resolved URL/body
        "response": {
            "status_code": final_response.get("status_code"),
            "headers": _mask_log_value(mask_headers(final_response.get("headers") or {})),
            "transfer": final_response.get("transfer"),
            "json": _mask_log_value(final_response.get("json")),
            "text": _preview_log_body(final_response["json"], 4000) if final_response.get("json") is not None
                    else _clip_log_text(final_response.get("text"), 4000),
            "duration_ms": final_response.get("duration_ms"),
        },
        "assertions": final_assertions,
        "sql_evidence": final_sql,
        "extracted_vars": _mask_log_value(mask_outputs(final_extracted)),
        "_raw_response": final_response.get("json"),
        "_raw_extracted": final_extracted,
        "attempts": attempts,
        "error": final_error,
    }


def _skip_result(node: Dict[str, Any], interface: Optional[Dict[str, Any]], reason: str) -> Dict[str, Any]:
    return {
        "node_id": node.get("id"),
        "alias": node.get("alias"),
        "interface_id": node.get("interface_id"),
        "op_name": (interface or {}).get("op_name") or node.get("alias"),
        "status": "skipped",
        "expected_failure": bool(node.get("expected_failure")),
        "duration_ms": 0.0,
        "attempt_count": 0,
        "reason": reason,
        "error": None,
        "assertions": [],
        "sql_evidence": [],
        "extracted_vars": {},
        "request": {},
        "response": {},
        "attempts": [],
    }


async def run_orchestration(
    case: Dict[str, Any],
    interfaces: List[Dict[str, Any]],
    env: Any,
    *,
    mode: str = "batch",
    row_id: Optional[str] = None,
    first_row_trial: bool = True,
    scope: str = "all",
    capture_logs: bool = True,
    runtime_meta: Optional[Dict[str, Any]] = None,
    scenes: Optional[dict] = None,
) -> Dict[str, Any]:
    """Execute a case orchestration for one or more dataset rows.

    Returns evidence result consumed by the API layer (which persists runs/status/reverse light-up).
    V3.1 adds optional structured execution logs (capture_logs), run_meta and failure_analysis
    without changing execution/assertion/retry semantics.
    """
    started = time.perf_counter()
    run_started_iso = _now_iso()
    meta_in: Dict[str, Any] = dict(runtime_meta) if isinstance(runtime_meta, dict) else {}
    trace_id = str(meta_in.get("trace_id") or "").strip() or f"v3-{uuid.uuid4().hex[:12]}"
    actor_id = meta_in.get("actor_id")
    actor_name = str(meta_in.get("actor_name") or "system")
    trigger = str(meta_in.get("trigger") or "manual")
    env_display_name = str(meta_in.get("env_name") or env_name(env) or "")
    env_display_url = str(meta_in.get("base_url") or env_base_url(env) or "")
    capture = bool(capture_logs)
    collector = _RunLogCollector(capture=capture, trace_id=trace_id, started=started)
    try:
        try:
            collector.add_secrets(env_headers(env))
            raw_vars = env.get("variables") if isinstance(env, dict) else getattr(env, "variables", None)
            collector.add_secrets(raw_vars or {})
        except Exception:
            pass
        collector.emit(
            "info",
            "run",
            f"运行开始：{case.get('title') or case.get('id') or '未命名用例'} · 环境 {env_display_name or '-'} · 模式 {mode} · trace_id {trace_id} · 操作人 {actor_name}",
            detail={
                "trace_id": trace_id,
                "actor_id": actor_id,
                "actor_name": actor_name,
                "trigger": trigger,
                "env_name": env_display_name,
                "base_url": _mask_log_url(env_display_url),
                "mode": mode,
                "case_id": case.get("id"),
                "case_title": case.get("title"),
                "scope": scope,
                "first_row_trial": bool(first_row_trial and mode == "batch"),
                "row_id": row_id,
            },
        )
        interfaces_by_id = {i["id"]: i for i in interfaces}
        graph = _build_run_graph(project_flow(case), interfaces_by_id, scope=scope)
        collector.scope = scoped_nodes(graph)
        from app.services.v3_journal import prepare, condition, collect
        from datetime import timedelta
        ctx = case.get("_journal")
        pairs = prepare(graph, ctx, env_display_name, capture)
        mock_nodes = {}
        for node in graph["runnable"]:
            if (node.get("lookup") or {}).get("source","").startswith("db:"):
                cfg = node["lookup"]
                if cfg["source"] not in case.get("_catalogs", {}) or cfg.get("env") != env_display_name:
                    raise V3PreflightError("请在当前环境重新选择已授权的来源")
            if node.get("mock_id") is not None:
                scene = (scenes or {}).get(node["mock_id"])
                if not scene or scene["interface_id"] != node["interface_id"]:
                    raise V3PreflightError("Mock 场景不可用，已停止运行")
                mock_nodes[node["id"]] = scene
            iface = interfaces_by_id.get(node.get("interface_id"))
            if iface:
                try:
                    cfg = effective_node_config(node, iface)
                    validate_request(cfg, iface.get("transfer") or {}, env, node["id"] in mock_nodes)
                except (ValueError, TypeError, AttributeError) as exc:
                    raise V3PreflightError(f"节点 {node.get('alias')} 传输设置无效: {exc}") from exc
        rows, snapshot, source_mode = await resolve_run_rows(case, mode=mode, row_id=row_id)

        # Preflight data-field validation for runnable nodes (frontend mirrors this)
        required_fields: Set[str] = set()
        for n in graph["runnable"]:
            required_fields.update(collect_data_fields(n, graph["ifaces"].get(n.get("interface_id"))))
        env_ctx = env_to_context(env)
        missing_report: List[str] = []
        for idx, row in enumerate(rows):
            missing = sorted(f for f in required_fields if f not in (row.get("values") or {}))
            if missing:
                missing_report.append(f"第 {idx + 1} 行缺少字段: {', '.join(missing)}")
        if missing_report:
            raise V3PreflightError("数据行缺少节点所需字段", missing_report)

        # Resolve dynamic functions once per row (cached across all nodes in the row)
        resolved_rows: List[Dict[str, Any]] = []
        for idx, row in enumerate(rows):
            resolved = render_data_row(row.get("values") or {}, env_ctx)
            resolved_rows.append({**row, "resolved_values": resolved})

        for node in graph["runnable"]:
            iface = interfaces_by_id.get(node.get("interface_id"))
            if not iface or iface.get("body_type") != "multipart" or node["id"] in mock_nodes:
                continue
            from app.services.http_transfer import parts
            body = effective_node_config(node, iface)["body"]
            for idx, row in enumerate(resolved_rows):
                context = dict(env_ctx)
                context.update({"data." + k: v for k, v in row["resolved_values"].items()})
                try:
                    fields = render_value(body, context)
                    if not isinstance(fields, list) or not 1 <= len(fields) <= 64:
                        raise ValueError("请配置 1–64 个表单字段")
                    known = [item for item in fields if not _NODE_REF_RE.search(str(item.get("value")))]
                    if known:
                        await parts(known, getattr(env, "http_project", None))
                except (KeyError, AttributeError, ValueError, TypeError) as exc:
                    raise V3PreflightError(f"节点 {node.get('alias')} 第 {idx+1} 行表单无效: {exc}") from exc

        collector.emit(
            "info",
            "run",
            f"数据准备完成：共 {len(resolved_rows)} 行 · 来源 {source_mode}",
            detail={
                "total_rows": len(resolved_rows),
                "planned_rows": len(resolved_rows),
                "source_mode": source_mode,
                "mode": mode,
            },
        )

        async def run_one_row(row: Dict[str, Any], row_index: int, total_rows: int) -> Dict[str, Any]:
            row_started = time.perf_counter()
            collector.row_index = row_index
            resolved = row["resolved_values"]
            row_label = row.get("label") or f"第 {row_index} 行"
            collector.add_secrets(resolved)
            collector.emit(
                "info",
                "row",
                f"开始执行第 {row_index}/{total_rows} 行「{row_label}」",
                detail={
                    "row_index": row_index,
                    "row_label": row_label,
                    "row_id": row.get("id"),
                    "total_rows": total_rows,
                },
            )
            outputs_by_alias: Dict[str, Dict[str, Any]] = {}
            responses = {}
            results_by_node: Dict[str, Dict[str, Any]] = {}
            indeg = {nid: len(graph["in_edges"][nid]) for nid in graph["runnable_ids"]}
            ready = [n["id"] for n in graph["runnable"] if indeg[n["id"]] == 0]
            running: Dict[asyncio.Task, str] = {}
            node_by_id = graph["node_by_id"]

            sessions = RowSessions()
            windows = {}

            async def journal(node, forced=False):
                key, kind = node["id"], node["journal"]
                cfg = node.get("config") or {}
                res = _skip_result(node, None, "")
                res.update(attempt_count=1,op_name=cfg.get("name",kind))
                try:
                    term = "" if forced else condition(cfg,resolved,outputs_by_alias,case.get("_inputs",{}).get(key,{}))
                    if kind == "logOpen":
                        windows[pairs[key]] = (cfg,datetime.now(timezone.utc),term)
                        values = {"opened":True}
                    else:
                        if kind == "logRead":
                            source, start, first = cfg, datetime.now(timezone.utc)-timedelta(seconds=60), ""
                        else:
                            source, start, first = windows[key]
                        values = await collect(ctx,source,[v for v in (first,term) if v],start,
                            "异常收尾" if forced else "正常结束",row_index,node["alias"],trace_id)
                        windows.pop(key,None)
                        collector.emit("info","node",f"采集已关闭 · {values['collection']} · 命中 {values['count']} 条",
                                       node_id=key,alias=node["alias"])
                    outputs_by_alias[node["alias"]] = values
                    res.update(status="passed",extracted_vars=values,response={"json":values})
                    if forced or (cfg.get("requireHit") and (not values.get("count") or values.get("collection") in ("失败","部分采集","未采集"))):
                        res.update(status="failed",reason="异常收尾" if forced else "日志断言未满足")
                except (KeyError, TypeError, ValueError):
                    res.update(status="failed",reason="日志条件无效，检查本行上游字段")
                return res

            async def run_node(nid: str) -> Dict[str, Any]:
                node = node_by_id[nid]
                iface = graph["ifaces"].get(node.get("interface_id"))
                if node.get("nodeType")=="UI_ACTION":
                    from app.api.v1.ui_actions import directory
                    from engine.ui_runner.actions import execute
                    spec, origin, pid = case["_actions"][nid]
                    ctx = dict(env_ctx)
                    ctx.update({"data."+k:v for k,v in resolved.items()})
                    for alias, fields in outputs_by_alias.items():
                        ctx.update({"nodes."+alias+"."+k:v for k,v in fields.items()})
                    res=_skip_result(node,None,"")
                    try:
                        values=render_value(node["config"]["bindings"],ctx)
                        _assert_no_unresolved(values,"UI 参数")
                        detail,fields=await execute(spec,values,origin,directory(pid))
                        detail["revision"]=node["config"]["revision"]
                        res.update(status=detail["status"],op_name=spec["name"],attempt_count=1,
                                   duration_ms=detail["duration_ms"],ui=detail,extracted_vars=detail["outputs"],
                                   error=detail.get("error"),reason=detail.get("error",""))
                        if res["status"]=="passed":
                            outputs_by_alias[node["alias"]]=fields
                    except (KeyError,ValueError,V3PreflightError):
                        res.update(status="failed",error="UI 输入无效",reason="检查变量和上游提取")
                    collector.emit("info" if res["status"]=="passed" else "error","node",
                                   "UI · "+spec["name"]+" · "+res["status"],node_id=nid,alias=node["alias"])
                    return res
                if node.get("journal"):
                    return await journal(node)
                if node.get("lookup"):
                    res = _skip_result(node, None, "")
                    res.update(attempt_count=1, op_name=node["config"]["name"])
                    try:
                        found = await resolve_lookup(node["lookup"], resolved, outputs_by_alias, responses,
                                       case.get("_inputs", {}).get(nid, {}), case.get("_catalogs", {}), env_display_name)
                        outputs_by_alias[node["alias"]] = found["values"]
                        res.update(status="passed", extracted_vars=_mask_log_value(found["values"]),
                                   response={"json": {"count": found["count"]}})
                    except (ValueError, KeyError, TypeError) as exc:
                        reason = str(exc) if type(exc) == ValueError and not str(exc).isascii() else "字段格式或转换错误"
                        res.update(status="failed", reason=reason, error=reason)
                    return res
                scene = mock_nodes.get(nid)
                res = await _execute_node_once(node, iface, env, env_ctx, resolved, outputs_by_alias,
                                               collector=collector, scene=scene, sessions=sessions,
                                               trace_id=trace_id)
                if scene:
                    res["mock"] = {k: scene[k] for k in ("id", "name", "version")}
                if res["status"] == "passed":
                    alias = res["alias"]
                    responses[alias] = res.get("_raw_response")
                    outputs_by_alias[alias] = dict(res.get("_raw_extracted") or {})
                return res

            def schedule(nid: str) -> None:
                task = asyncio.create_task(run_node(nid))
                running[task] = nid

            for nid in ready:
                schedule(nid)
            try:
                while running:
                    done, _ = await asyncio.wait(list(running.keys()), return_when=asyncio.FIRST_COMPLETED)
                    for task in done:
                        nid = running.pop(task)
                        try:
                            res = task.result()
                        except Exception as exc:  # defensive: unexpected engine error per node
                            node = node_by_id[nid]
                            res = _skip_result(node, graph["ifaces"].get(node.get("interface_id")), f"执行异常: {exc}")
                            res["status"] = "failed"
                            res["error"] = str(exc)
                            collector.emit(
                                "error",
                                "error",
                                f"节点执行异常：{node.get('alias') or nid} · {_clip_log_text(exc, 200)}",
                                node_id=nid,
                                alias=node.get("alias"),
                                detail={"error_type": type(exc).__name__, "error": _clip_log_text(exc, 500)},
                            )
                        res.pop("_raw_response", None)
                        raw = res.pop("_raw_extracted", None)
                        results_by_node[nid] = res
                        if res["status"] == "passed":
                            for nxt in graph["out_edges"].get(nid, []):
                                indeg[nxt] -= 1
                                if indeg[nxt] == 0:
                                    schedule(nxt)
                        # failed nodes intentionally do not decrement indegrees: descendants remain unscheduled/skipped

                # Unexecuted runnable nodes were blocked by failed upstream nodes -> skipped
                skip_reason = "上游节点失败，跳过"
                for n in graph["runnable"]:
                    if n["id"] not in results_by_node:
                        results_by_node[n["id"]] = _skip_result(n, graph["ifaces"].get(n.get("interface_id")), skip_reason)
                        collector.emit(
                            "warn",
                            "node",
                            f"节点跳过：{n.get('alias') or n['id']} · {skip_reason}",
                            node_id=n["id"],
                            alias=n.get("alias"),
                            detail={"status": "skipped", "reason": skip_reason},
                        )
            finally:
                for task in running:
                    task.cancel()
                if running:
                    await asyncio.gather(*running, return_exceptions=True)

                # Cancellation also closes any paired collection window left open.
                for key in list(windows):
                    try:
                        results_by_node[key] = await journal(node_by_id[key], True)
                    except Exception:
                        failed = _skip_result(node_by_id[key], None, "异常收尾时采集失败")
                        failed.update(status="failed", error="异常收尾时采集失败")
                        results_by_node[key] = failed
                    finally:
                        windows.pop(key, None)

            # Nodes skipped by disabled upstream / isolated scope / disabled node itself
            for n in graph["disabled_in_scope"]:
                if n["id"] in results_by_node:
                    continue
                skip_reason = "节点被临时禁用，不执行"
                results_by_node[n["id"]] = _skip_result(n, graph["ifaces"].get(n.get("interface_id")), skip_reason)
                collector.emit("info", "node", f"节点跳过：{n.get('alias') or n['id']} · {skip_reason}", node_id=n["id"], alias=n.get("alias"), detail={"status": "skipped", "reason": skip_reason})
            for n in graph["skipped_by_disable"]:
                if n["id"] in results_by_node:
                    continue
                skip_reason = "上游节点被禁用，跳过"
                results_by_node[n["id"]] = _skip_result(n, graph["ifaces"].get(n.get("interface_id")), skip_reason)
                collector.emit("info", "node", f"节点跳过：{n.get('alias') or n['id']} · {skip_reason}", node_id=n["id"], alias=n.get("alias"), detail={"status": "skipped", "reason": skip_reason})
            for n in graph["skipped_outside"]:
                if n["id"] in results_by_node:
                    continue
                skip_reason = "仅运行主链路，已忽略"
                results_by_node[n["id"]] = _skip_result(n, graph["ifaces"].get(n.get("interface_id")), skip_reason)
                collector.emit("info", "node", f"节点跳过：{n.get('alias') or n['id']} · {skip_reason}", node_id=n["id"], alias=n.get("alias"), detail={"status": "skipped", "reason": skip_reason})

            ordered_results = [results_by_node[n["id"]] for n in graph["nodes"] if n["id"] in results_by_node]
            passed_nodes = sum(1 for r in ordered_results if r["status"] == "passed")
            failed_nodes = sum(1 for r in ordered_results if r["status"] == "failed")
            skipped_nodes = sum(1 for r in ordered_results if r["status"] == "skipped")
            row_status = "passed" if failed_nodes == 0 and passed_nodes > 0 else "failed"
            row_duration_ms = round((time.perf_counter() - row_started) * 1000, 2)
            collector.emit(
                "info" if row_status == "passed" else "error",
                "row",
                f"第 {row_index} 行执行{'通过' if row_status == 'passed' else '失败'}：通过 {passed_nodes} / 失败 {failed_nodes} / 跳过 {skipped_nodes} · {row_duration_ms}ms",
                detail={
                    "row_index": row_index,
                    "status": row_status,
                    "passed_nodes": passed_nodes,
                    "failed_nodes": failed_nodes,
                    "skipped_nodes": skipped_nodes,
                    "duration_ms": row_duration_ms,
                },
            )
            return {
                "row_index": row_index,
                "row_id": row.get("id"),
                "row_label": row.get("label") or f"第 {row_index} 行",
                "resolved_data": _mask_log_value(resolved),
                "source_values": _mask_log_value(row.get("values") or {}),
                "status": row_status,
                "passed_nodes": passed_nodes,
                "failed_nodes": failed_nodes,
                "skipped_nodes": skipped_nodes,
                "node_results": ordered_results,
                "duration_ms": row_duration_ms,
                "first_row_trial": bool(first_row_trial and mode == "batch"),
            }

        row_results: List[Dict[str, Any]] = []
        stopped_after_trial = False
        if mode == "batch" and first_row_trial and len(resolved_rows) > 1:
            first = await run_one_row(resolved_rows[0], 1, len(resolved_rows))
            row_results.append(first)
            if first["status"] == "passed":
                for idx, row in enumerate(resolved_rows[1:], start=2):
                    row_results.append(await run_one_row(row, idx, len(resolved_rows)))
            else:
                stopped_after_trial = True
        else:
            for idx, row in enumerate(resolved_rows, start=1):
                row_results.append(await run_one_row(row, idx, len(resolved_rows)))

        if stopped_after_trial:
            collector.emit(
                "warn",
                "run",
                f"首行试跑失败，停止执行其余 {len(resolved_rows) - len(row_results)} 行",
                detail={"planned_rows": len(resolved_rows), "executed_rows": len(row_results), "stop_trial_failed": True},
            )

        passed_rows = sum(1 for r in row_results if r["status"] == "passed")
        failed_rows = sum(1 for r in row_results if r["status"] == "failed")
        total_rows = len(row_results)
        overall = "passed" if failed_rows == 0 and passed_rows > 0 else "failed"
        duration_ms = round((time.perf_counter() - started) * 1000, 2)
        finished_iso = _now_iso()

        collector.row_index = None
        # Interfaces that were actually executed successfully (reverse light-up candidates)
        passed_interfaces: Set[str] = set()
        executed_interfaces: Set[str] = set()
        for rr in row_results:
            for nr in rr["node_results"]:
                if nr.get("interface_id"):
                    executed_interfaces.add(nr["interface_id"])
                    if nr.get("status") == "passed":
                        passed_interfaces.add(nr["interface_id"])

        snapshot_final = snapshot if snapshot else [
            {"row_index": idx + 1, "label": rr["row_label"], "values": rr["resolved_data"]}
            for idx, rr in enumerate(row_results)
        ]
        summary = {
            "mode": mode,
            "status": overall,
            "total_rows": total_rows,
            "planned_rows": len(resolved_rows),
            "passed_rows": passed_rows,
            "failed_rows": failed_rows,
            "stop_trial_failed": stopped_after_trial,
            "first_row_trial": bool(first_row_trial and mode == "batch"),
            "duration_ms": duration_ms,
            "source_mode": source_mode,
            "skipped_nodes": sum(r["skipped_nodes"] for r in row_results),
            "passed_nodes": sum(r["passed_nodes"] for r in row_results),
            "failed_nodes": sum(r["failed_nodes"] for r in row_results),
            "required_data_fields": sorted(required_fields),
            "row_count_planned": len(resolved_rows),
        }
        collector.emit(
            "info" if overall == "passed" else "error",
            "complete",
            (
                f"运行完成：通过 · {passed_rows}/{total_rows} 行 · 耗时 {duration_ms}ms · trace_id {trace_id}"
                if overall == "passed"
                else f"运行结束：失败 · 通过 {passed_rows}/{total_rows} 行 · 失败节点 {summary['failed_nodes']} · 耗时 {duration_ms}ms · trace_id {trace_id}"
            ),
            detail={
                "status": overall,
                "mode": mode,
                "total_rows": total_rows,
                "passed_rows": passed_rows,
                "failed_rows": failed_rows,
                "passed_nodes": summary["passed_nodes"],
                "failed_nodes": summary["failed_nodes"],
                "skipped_nodes": summary["skipped_nodes"],
                "duration_ms": duration_ms,
                "trace_id": trace_id,
                "stop_trial_failed": stopped_after_trial,
            },
        )
        sample_nodes = [n for n in graph["runnable"] if n.get("sample") or (n.get("lookup") or {}).get("source") in ("users","orders","resources")]
        run_meta = {
            "trace_id": trace_id,
            "actor_id": actor_id,
            "actor_name": actor_name,
            "trigger": trigger,
            "env_name": env_display_name,
            "base_url": _mask_log_url(env_display_url),
            "mode": mode,
            "started_at": run_started_iso,
            "finished_at": finished_iso,
            "capture_logs": capture,
            "mock_scenes": [{"node_id": key, "name": s["name"], "version": s["version"]}
                            for key, s in mock_nodes.items()] + [
                {"node_id":n["id"],"name":"合成查询样例","version":1} for n in sample_nodes],
            "topology": {"nodes": [{"id": n["id"], "alias": n.get("alias")} for n in case["orchestration"]["nodes"]],
                         "edges": [{"source": e["source"], "target": e["target"]}
                                   for e in case["orchestration"].get("edges", [])]},
        }
        execution_logs: List[Dict[str, Any]] = list(collector.events) if capture else []
        try:
            failure_analysis = analyze_run_failures(row_results, execution_logs=execution_logs)
        except Exception:
            failure_analysis = {"overall": None, "failures": [], "counts": {}}
        return {
            "status": overall,
            "mode": mode,
            "summary": summary,
            "row_results": row_results,
            "dataset_snapshot": [_mask_log_value(row) for row in snapshot_final],
            "duration_ms": duration_ms,
            "passed_interfaces": sorted(passed_interfaces),
            "executed_interfaces": sorted(executed_interfaces),
            "source_mode": source_mode,
            "first_row_trial": bool(first_row_trial and mode == "batch"),
            "execution_logs": execution_logs,
            "failure_analysis": failure_analysis,
            "run_meta": run_meta,
        }
    finally:
        collector.close()


async def debug_interface(
    interface: Dict[str, Any],
    node_overrides: Optional[Dict[str, Any]],
    env: Any,
    data_values: Optional[Dict[str, Any]] = None,
    upstream=None,
) -> Dict[str, Any]:
    """Single-interface debug using effective interface defaults + optional node overrides + supplied data row."""
    node = {
        "id": "debug-node",
        "alias": interface.get("op_name") or "interface",
        "interface_id": interface.get("id"),
        "overrides": node_overrides or {},
        "delay_ms": 0,
        "retry_count": 0,
        "retry_interval_ms": 0,
    }
    env_ctx = env_to_context(env)
    resolved = render_data_row(data_values or {}, env_ctx)
    res = await _execute_node_once(node, interface, env, env_ctx, resolved, upstream or {})
    raw = res.pop("_raw_extracted", None)
    res.pop("_raw_response", None)
    # Clean internal fields for API output
    res["debug"] = True
    return res
