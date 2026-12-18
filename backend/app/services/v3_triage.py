from __future__ import annotations

"""V3.1 deterministic failure triage (pure functions, no I/O).

Turns failed node results from v3_exec.run_orchestration into the failure_analysis
contract payload:

    {overall: {category, category_label, title, summary, confidence, suggestions[]} | None,
     failures: [...],
     counts: {category: count}}

Every failure item keeps the original evidence (error / http_status) next to a
heuristic suggestion, so a human can override the label before filing a defect.

Rules (docs/v3/01-iteration-plan-analysis.md section 3.6.2, deterministic + explainable):
  * configuration_error: unresolved variables, extractor misses, invalid JSON /
    request body, unsupported assertions, read-only SQL guard rejections,
    404 / unexpected 401|403, SSRF/URL policy blocks.
  * environment_error: connection / timeout / DNS failures, HTTP 5xx (+ 408 / 429).
  * data_error: HTTP 400 / 409 / 422.
  * functional_bug: HTTP 2xx but an assertion (JSONPath / text / status / duration /
    SQL persistence) failed, or an expected_failure node did not fail as expected.
  * unknown: anything else; needs manual judgement.

Overall priority (V3.1 lead contract): functional_bug > data_error >
configuration_error > environment_error > unknown. Node items always keep their
own category; counts aggregates all of them.

confidence is a 0..1 float (heuristic strength, not a statistical value).
can_retry is True for fixable data/config/environment/unknown failures and False
for functional bugs (these should be filed as defects instead).
"""

import json
import re
from typing import Any, Dict, List, Optional, Sequence

CATEGORY_LABELS: Dict[str, str] = {
    "functional_bug": "疑似功能缺陷",
    "data_error": "疑似数据错误",
    "configuration_error": "疑似配置/参数错误",
    "environment_error": "疑似环境/服务异常",
    "unknown": "待人工研判",
}

#: Overall priority used for overall (V3.1 lead contract; node items keep their own category).
CATEGORY_PRIORITY: List[str] = [
    "functional_bug",
    "data_error",
    "configuration_error",
    "environment_error",
    "unknown",
]

_CATEGORY_RANK: Dict[str, int] = {name: idx for idx, name in enumerate(CATEGORY_PRIORITY)}

# ---------------------------------------------------------------------------
# Signal patterns (kept explicit so the rules stay explainable/testable)
# ---------------------------------------------------------------------------

_UNRESOLVED_VAR_RE = re.compile(r"无法解析的变量|unresolved (?:variable|placeholder)", re.I)
_URL_GUARD_RE = re.compile(
    r"Outbound request to private|blocked internal IP|blocked by SSRF|Unsupported URL scheme|"
    r"Target URL (?:cannot be empty|missing hostname)|Invalid URL|Invalid port|"
    r"出站.*(?:禁止|拦截)|非法.*URL",
    re.I,
)
_BAD_REGEX_RE = re.compile(
    r"unterminated (?:character set|subpattern)|bad character range|missing \), unterminated|"
    r"nothing to repeat|invalid regular expression|bad escape|unbalanced parenthesis",
    re.I,
)
_JSON_ERROR_RE = re.compile(
    r"JSONDecodeError|Expecting value|Invalid JSON|JSON parse error|JSON 解析失败|json decode error|"
    r"not valid json|not JSON serializable|JSON serialization|Unexpected token .* in JSON|Extra data",
    re.I,
)
_UNSUPPORTED_ASSERTION_RE = re.compile(r"不支持的断言类型|unsupported assertion|unsupported operator|不支持的断言", re.I)
_SQL_GUARD_RE = re.compile(
    r"安全拦截|只读保护|仅允许执行|只允许执行|单条 SQL|SQL 语句不能为空|read[- ]?only|readonly",
    re.I,
)
_NETWORK_ERROR_RE = re.compile(
    r"timed out|timeout|TimeoutException|ConnectTimeout|ReadTimeout|WriteTimeout|PoolTimeout|"
    r"ConnectError|connection (?:refused|reset|closed|aborted|attempts failed|error)|"
    r"All connection attempts failed|Name or service not known|nodename nor servname|"
    r"Temporary failure in name resolution|NameResolutionError|getaddrinfo|"
    r"Unable to resolve target hostname|DNS|"
    r"Network is unreachable|No route to host|RemoteDisconnected|Server disconnected|"
    r"EOF occurred|SSL|CERTIFICATE_VERIFY_FAILED|certificate verify failed|"
    r"ProxyError|failed to connect|连接失败|连接超时|请求超时|无法连接|网络异常|域名解析",
    re.I,
)
_TIMEOUT_RE = re.compile(r"timed out|timeout|TimeoutException|ConnectTimeout|ReadTimeout|WriteTimeout|PoolTimeout|请求超时|连接超时", re.I)
_DNS_RE = re.compile(
    r"Name or service not known|nodename nor servname|Temporary failure in name resolution|"
    r"NameResolutionError|getaddrinfo|Unable to resolve target hostname|DNS|域名解析",
    re.I,
)
_SSL_RE = re.compile(r"SSL|CERTIFICATE_VERIFY_FAILED|certificate verify failed|证书", re.I)
_EXTRACTOR_MISSING_RE = re.compile(r"提取器未取到值|extractor.*missing|missing extractor", re.I)
_BEARER_TEXT_RE = re.compile(r"(?i)\b(bearer|basic)\s+[A-Za-z0-9._~+/=-]{4,}")
_KV_SECRET_TEXT_RE = re.compile(
    r"(?i)(\b(?:access[_-]?token|refresh[_-]?token|id[_-]?token|token|secret|password|passwd|cookie|authorization|api[_-]?key|x-api-key)\b[\x22\x27]?\s*[:=]\s*[\x22\x27]?)([^\s,;}\]，。；：、\x22\x27）】]+)"
)


# ---------------------------------------------------------------------------
# Small pure helpers
# ---------------------------------------------------------------------------


def _clip(text: Any, limit: int = 240) -> str:
    value = "" if text is None else str(text)
    value = value.strip()
    if len(value) <= limit:
        return value
    return value[: max(1, limit - 1)] + "…"


def _sanitize_text(value: Any) -> str:
    """Defense-in-depth text scrub for reasons/excerpts: never echo Bearer tokens or key=value secrets."""
    text = "" if value is None else str(value)
    text = _BEARER_TEXT_RE.sub(r"\1 ******", text)
    text = _KV_SECRET_TEXT_RE.sub(r"\1******", text)
    return text


def _to_int(value: Any) -> Optional[int]:
    if value is None or isinstance(value, bool):
        return None
    try:
        if isinstance(value, str) and not value.strip():
            return None
        return int(float(value))
    except (TypeError, ValueError):
        return None


def _attempts(node: Dict[str, Any]) -> List[Dict[str, Any]]:
    raw = node.get("attempts")
    if not isinstance(raw, list):
        return []
    return [a for a in raw if isinstance(a, dict)]


def _assertions(node: Dict[str, Any]) -> List[Dict[str, Any]]:
    raw = node.get("assertions")
    if isinstance(raw, list) and raw:
        return [a for a in raw if isinstance(a, dict)]
    attempts = _attempts(node)
    if attempts and isinstance(attempts[-1].get("assertions"), list):
        return [a for a in attempts[-1]["assertions"] if isinstance(a, dict)]
    return []


def _sql_evidence(node: Dict[str, Any]) -> List[Dict[str, Any]]:
    raw = node.get("sql_evidence")
    if isinstance(raw, list) and raw:
        return [s for s in raw if isinstance(s, dict)]
    attempts = _attempts(node)
    if attempts and isinstance(attempts[-1].get("sql_evidence"), list):
        return [s for s in attempts[-1]["sql_evidence"] if isinstance(s, dict)]
    return []


def _resolve_http_status(node: Dict[str, Any]) -> Optional[int]:
    """HTTP status of the LAST attempt (0/None when the last attempt never got a response)."""
    resp = node.get("response") if isinstance(node.get("response"), dict) else {}
    top_status = _to_int(resp.get("status_code"))
    attempts = _attempts(node)
    if not attempts:
        return top_status if top_status else None
    last = attempts[-1]
    last_status: Optional[int] = None
    for key in ("http_status", "response_status"):
        last_status = _to_int(last.get(key))
        if last_status is not None:
            break
    last_error = str(last.get("error") or "")
    if last_status:
        return last_status
    # Exception after receiving a response (e.g. bad extractor regex on HTTP 200): keep the
    # response status unless the error is a network failure or a pre-request config error.
    if top_status and not _NETWORK_ERROR_RE.search(last_error) and not _is_preflight_error(last_error):
        return top_status
    return None


def _is_preflight_error(error: str) -> bool:
    return _pre_config_kind(error or "", []) is not None


def _pre_config_kind(error: str, failed_assertions: Sequence[Dict[str, Any]]) -> Optional[str]:
    """Deterministic configuration signals that can be read from the error text."""
    text = error or ""
    if _UNRESOLVED_VAR_RE.search(text):
        return "unresolved_variable"
    if _URL_GUARD_RE.search(text):
        return "url_guard"
    if _BAD_REGEX_RE.search(text):
        return "bad_regex"
    if not failed_assertions and _JSON_ERROR_RE.search(text):
        return "json"
    if _UNSUPPORTED_ASSERTION_RE.search(text):
        return "unsupported_assertion"
    for assertion in failed_assertions:
        if _UNSUPPORTED_ASSERTION_RE.search(str(assertion.get("message") or "")):
            return "unsupported_assertion"
    return None


def _resolve_error(node: Dict[str, Any], failed_assertions: Sequence[Dict[str, Any]]) -> str:
    error: Any = node.get("error")
    if not error:
        for attempt in reversed(_attempts(node)):
            if attempt.get("error"):
                error = attempt.get("error")
                break
    if not error and failed_assertions:
        msgs = [str(a.get("message") or "").strip() for a in failed_assertions if a.get("message")]
        if msgs:
            error = "断言失败: " + "；".join(msgs)
    return str(error).strip() if error is not None else ""


def _expected_statuses(assertion: Dict[str, Any]) -> List[int]:
    expected = assertion.get("expected")
    values: List[Any] = list(expected) if isinstance(expected, (list, tuple, set)) else [expected]
    out: List[int] = []
    for value in values:
        parsed = _to_int(value)
        if parsed is not None:
            out.append(parsed)
    return out


def _expects_failure(node: Dict[str, Any], assertions: Sequence[Dict[str, Any]]) -> bool:
    """Mirror the frontend expectsFailure(): explicit flag OR a status_code assertion expecting >= 400."""
    if node.get("expected_failure"):
        return True
    for assertion in assertions:
        if str(assertion.get("type") or "").lower() == "status_code":
            if any(v >= 400 for v in _expected_statuses(assertion)):
                return True
    return False


def _response_json_invalid(resp: Dict[str, Any], failed: Sequence[Dict[str, Any]]) -> bool:
    """HTTP 2xx JSON response that cannot be parsed while JSONPath assertions are expected."""
    if not failed or resp.get("json") is not None:
        return False
    if not any(str(a.get("type") or "").lower() == "jsonpath" for a in failed):
        return False
    text = str(resp.get("text") or "")
    if not text.strip() or len(text) >= 3900:  # engine truncates response text at 4000 chars
        return False
    ctype = ""
    headers = resp.get("headers") or {}
    if isinstance(headers, dict):
        for key, val in headers.items():
            if str(key).lower() == "content-type":
                ctype = str(val)
                break
    if "json" not in ctype.lower():
        return False
    try:
        json.loads(text)
        return False
    except Exception:
        return True


def _assertion_subject(assertion: Dict[str, Any]) -> str:
    atype = str(assertion.get("type") or "").lower()
    if atype == "jsonpath":
        return f"JSONPath {assertion.get('expr') or ''}".strip()
    if atype == "status_code":
        return "状态码断言"
    if atype == "response_time":
        return "响应耗时断言"
    if atype == "body_contains":
        return "响应文本断言"
    if atype == "sql":
        return "SQL 落库断言"
    return atype or "断言"


def _assertion_brief(failed: Sequence[Dict[str, Any]]) -> str:
    parts: List[str] = []
    for assertion in failed[:3]:
        message = _sanitize_text(assertion.get("message") or "")
        parts.append(f"{_assertion_subject(assertion)}：{_clip(message, 120)}")
    if len(failed) > 3:
        parts.append(f"等 {len(failed)} 条未通过")
    return "；".join(parts)


# ---------------------------------------------------------------------------
# Suggestions (per category + concrete evidence kind)
# ---------------------------------------------------------------------------


def _suggestions(
    category: str,
    kind: str = "",
    *,
    expects_failure: bool = False,
    failed_assertions: Optional[List[Dict[str, Any]]] = None,
) -> List[str]:
    failed_assertions = failed_assertions or []
    if category == "functional_bug":
        if expects_failure:
            return [
                "核对预期失败断言（状态码/错误信息）与需求、业务规则是否一致，确认是否断言写错",
                "若接口本应返回失败却返回 2xx，按疑似功能缺陷转缺陷并通知开发，附 trace 与日志证据",
                "确认预期后重新运行该用例，并回归关联链路",
            ]
        types = {str(a.get("type") or "").lower() for a in failed_assertions}
        if "sql" in types:
            return [
                "核对 SQL 落库结果（行数/列值）与业务预期，确认数据是否真正落库",
                "确认是落库缺陷后转缺陷并通知开发，附 SQL、断言实际值与执行日志证据",
                "修复后重新运行该用例，并回归关联链路",
            ]
        if "response_time" in types:
            return [
                "核对响应耗时断言阈值是否合理，并排查服务端性能/慢查询",
                "若接口持续超时或明显劣化，转缺陷并附耗时与日志证据",
                "复测确认是否偶发抖动后再判定",
            ]
        if "body_contains" in types:
            return [
                "对比响应实际文本与断言期望关键字，确认接口文案/返回结构是否变更",
                "确认是功能缺陷后转缺陷并通知开发，附响应摘要与日志证据",
                "修复后重新运行该用例，并回归关联链路",
            ]
        return [
            "核对该节点断言期望值与接口实际返回（JSONPath/字段值），确认需求预期",
            "排除断言写错或数据/环境干扰后，若仍不符则按功能缺陷转缺陷并通知开发",
            "附 trace_id、请求响应、失败断言与执行日志证据，修复后重新运行并回归",
        ]
    if category == "data_error":
        mapping: Dict[str, List[str]] = {
            "data_400": [
                "检查请求参数/数据行是否缺失、格式非法或状态不允许",
                "修正数据或请求体映射后重新运行该用例",
                "若确认参数正确但接口仍拒绝，收集证据按疑似功能缺陷处理",
            ],
            "data_409": [
                "检查测试数据是否重复（如手机号已注册、唯一键冲突）",
                "改用动态数据或清理冲突数据后重新运行该用例",
                "若接口应接受该数据，收集证据按疑似功能缺陷处理",
            ],
            "data_422": [
                "检查请求字段类型、格式与必填项是否满足接口校验规则",
                "修正数据行取值后重新运行该用例",
                "若校验规则与接口契约不符，收集证据按疑似功能缺陷处理",
            ],
        }
        if kind in mapping:
            return list(mapping[kind])
        return [
            "检查测试数据是否重复、缺失或状态非法（如手机号已注册、非法状态流转）",
            "修正数据行取值或改用动态数据后重新运行该用例",
            "若确认接口应接受该数据，收集证据按疑似功能缺陷处理",
        ]
    if category == "configuration_error":
        mapping = {
            "unresolved_variable": [
                "检查 {{...}} 占位符名称是否与数据行字段、上游节点别名/输出名完全一致",
                "确认上游节点已启用、执行成功并提取了被引用的变量（如 nodes.createUser.token）",
                "修正变量映射或补齐数据后重新运行",
            ],
            "extractor_missing": [
                "核对提取器 JSONPath/正则/Header 表达式与本次响应结构是否一致",
                "确认上游节点成功返回并提取了下游引用的变量，必要时先用单接口调试验证",
                "修正提取器或接口配置后重新运行",
            ],
            "sql_guard": [
                "只读断言仅允许单条 SELECT/WITH 查询，请移除 INSERT/UPDATE/DELETE/DDL 语句与多语句拼接",
                "检查 SQL 模板渲染后是否误拼接了写操作或分号",
                "修正 SQL 断言后重新运行",
            ],
            "sql_error": [
                "检查 SQL 断言的表名、列名、语法与渲染后的变量值是否正确",
                "确认该只读查询可独立执行并返回预期行数/列",
                "修正 SQL 断言后重新运行",
            ],
            "not_found": [
                "核对请求路径、HTTP 方法与 base_url 拼接是否正确（前缀/斜杠/路径参数）",
                "确认目标环境已部署该接口且路径未变更，可先用单接口调试验证",
                "修正接口路径后重新运行",
            ],
            "unauthorized": [
                "检查 Authorization/Token 是否有效、是否来自正确的上游节点或环境变量",
                "确认账号权限/角色满足接口要求，数据行中的用户与 Token 匹配",
                "修正鉴权配置后重新运行",
            ],
            "url_guard": [
                "检查 base_url 与请求路径是否为允许的 http/https 地址，避免内网/元数据地址",
                "如为内网环境，请由管理员调整出站安全策略白名单",
                "修正地址配置后重新运行",
            ],
            "json": [
                "检查请求体/响应体是否为合法 JSON（引号、转义、Content-Type）",
                "核对接口是否返回 JSON 而非 HTML/错误页，必要时修正路径或请求配置",
                "修正后重新运行",
            ],
            "unsupported_assertion": [
                "检查断言类型/操作符是否为引擎支持的类型（status_code/jsonpath/body_contains/response_time/sql 等）",
                "修正断言配置后重新运行",
            ],
            "bad_regex": [
                "检查提取器正则表达式语法（转义、分组、字符集）",
                "修正提取器配置后重新运行",
            ],
        }
        if kind in mapping:
            return list(mapping[kind])
        return [
            "检查变量、请求参数、鉴权 Header、提取器与断言配置",
            "确认环境配置与数据映射正确后重新运行，可先用单接口调试定位",
        ]
    if category == "environment_error":
        mapping = {
            "http_5xx": [
                "检查目标服务是否正常运行（进程/端口/健康检查）及服务端错误日志",
                "确认依赖服务/数据库可用，排除发布或网关故障",
                "环境恢复后重新运行；若仅偶发 5xx 可重试一次",
            ],
            "http_timeout": [
                "检查目标服务响应与网络延迟，确认是否超时或过载",
                "排查慢查询/下游依赖，稍后重试",
            ],
            "rate_limit": [
                "接口触发限流（HTTP 429），请降低调用频率或等待配额恢复后重试",
                "如持续限流，联系服务负责人确认阈值配置",
            ],
            "timeout": [
                "检查目标服务是否过载或网络延迟过高，确认请求超时设置是否合理",
                "排查慢查询/下游依赖后重试，必要时联系服务负责人",
            ],
            "dns": [
                "检查环境 base_url 的主机名是否正确、DNS 是否能解析该域名",
                "确认本机/容器网络与 hosts 配置，排除 VPN/代理影响后重试",
            ],
            "ssl": [
                "检查目标服务证书是否有效/过期，以及本机 CA 信任配置",
                "确认访问协议与端口（http/https）匹配后重试",
            ],
            "connection": [
                "检查环境 base_url 主机、端口与网络连通性，确认目标服务已启动",
                "排除防火墙/代理拦截后重新运行",
            ],
        }
        if kind in mapping:
            return list(mapping[kind])
        return [
            "检查目标环境 base_url、服务进程与网络连通性",
            "确认 DNS/代理/超时设置，稍后重试",
            "查看服务端日志确认是否为 5xx 故障",
        ]
    return [
        "查看该节点的原始错误、请求响应与执行日志人工研判",
        "确认是否为偶发问题，可重跑一次补充证据",
        "无法归类时转缺陷并标注「待人工研判」，附 trace_id 与日志摘要",
    ]


# ---------------------------------------------------------------------------
# Single-node classification
# ---------------------------------------------------------------------------


def _make_failure(
    category: str,
    title: str,
    reason: str,
    confidence: float,
    http_status: Optional[int],
    error: str,
    suggestions: List[str],
    can_retry: bool,
) -> Dict[str, Any]:
    return {
        "category": category,
        "category_label": CATEGORY_LABELS[category],
        "title": title,
        "reason": reason,
        "confidence": round(float(confidence), 2),
        "http_status": http_status,
        "error": error or None,
        "suggestions": list(suggestions),
        "can_retry": bool(can_retry),
    }


def classify_failure(node_result: Dict[str, Any]) -> Dict[str, Any]:
    """Classify one failed node result (pure; never mutates the input)."""
    node = node_result if isinstance(node_result, dict) else {}
    alias = str(node.get("alias") or node.get("node_id") or "节点")
    op_name = str(node.get("op_name") or alias)
    node_ref = alias if op_name == alias else f"{alias}（{op_name}）"
    assertions = _assertions(node)
    failed = [a for a in assertions if not bool(a.get("passed"))]
    sql_evidence = _sql_evidence(node)
    sql_errors = [str(s.get("error") or "").strip() for s in sql_evidence if s.get("error")]
    resp = node.get("response") if isinstance(node.get("response"), dict) else {}
    status = _resolve_http_status(node)
    raw_error = _resolve_error(node, failed)
    error = _clip(_sanitize_text(raw_error), 2000)
    safe_error = _clip(_sanitize_text(raw_error), 280)
    expects_failure = _expects_failure(node, assertions)
    failed_brief = _assertion_brief(failed)

    def out(
        category: str,
        title: str,
        reason: str,
        confidence: float,
        kind: str = "",
        can_retry: Optional[bool] = None,
    ) -> Dict[str, Any]:
        return _make_failure(
            category=category,
            title=title,
            reason=_sanitize_text(reason),
            confidence=confidence,
            http_status=status,
            error=error,
            suggestions=_suggestions(
                category, kind, expects_failure=expects_failure, failed_assertions=failed
            ),
            can_retry=(category != "functional_bug") if can_retry is None else can_retry,
        )

    # 1) Deterministic configuration signals (pre-request, assertion syntax, SQL guard).
    kind = _pre_config_kind(raw_error, failed)
    if kind == "unresolved_variable":
        return out(
            "configuration_error",
            "变量无法解析",
            f"节点「{node_ref}」 执行前变量渲染失败：{safe_error}。请检查变量占位符、数据行字段与上游节点输出映射。",
            0.95,
            kind,
        )
    if kind == "url_guard":
        return out(
            "configuration_error",
            "请求地址被出站安全策略拦截",
            f"节点「{node_ref}」 的请求地址未通过出站安全校验：{safe_error}。请检查 base_url/路径与出站白名单配置。",
            0.93,
            kind,
        )
    if kind == "bad_regex":
        return out(
            "configuration_error",
            "提取器/正则配置错误",
            f"节点「{node_ref}」 的正则表达式无效：{safe_error}。请检查提取器或正则配置。",
            0.9,
            kind,
        )
    if kind == "json":
        return out(
            "configuration_error",
            "JSON/请求体解析失败",
            f"节点「{node_ref}」 的请求体或 JSON 配置解析失败：{safe_error}。请检查 JSON 语法与 Content-Type。",
            0.82,
            kind,
        )
    if kind == "unsupported_assertion":
        return out(
            "configuration_error",
            "断言配置不受支持",
            f"节点「{node_ref}」 配置了引擎不支持的断言类型/操作符：{safe_error or failed_brief}。请修正断言配置。",
            0.9,
            kind,
        )
    if sql_errors:
        sql_text = _clip(_sanitize_text(" ".join(sql_errors)), 260)
        if _SQL_GUARD_RE.search(" ".join(sql_errors)):
            return out(
                "configuration_error",
                "SQL 被只读守卫拒绝",
                f"节点「{node_ref}」 的 SQL 断言被只读守卫拒绝：{sql_text}。只读断言仅允许单条 SELECT/WITH 查询。",
                0.95,
                "sql_guard",
            )
        return out(
            "configuration_error",
            "SQL 断言执行异常",
            f"节点「{node_ref}」 的 SQL 断言执行失败：{sql_text}。请检查 SQL 语法、表名/列名与渲染变量。",
            0.88,
            "sql_error",
        )

    # 2) Environment / network signals.
    if status is not None and status >= 500:
        return out(
            "environment_error",
            f"服务端异常（HTTP {status}）",
            f"节点「{node_ref}」 返回 HTTP {status}，疑似目标服务异常：{safe_error or '服务端 5xx 响应'}。请检查服务状态/日志后重试。",
            0.93,
            "http_5xx",
        )
    if status is None and _NETWORK_ERROR_RE.search(raw_error):
        nkind = "timeout" if _TIMEOUT_RE.search(raw_error) else ("dns" if _DNS_RE.search(raw_error) else ("ssl" if _SSL_RE.search(raw_error) else "connection"))
        ntitle = {"timeout": "请求超时", "dns": "域名解析失败（DNS）", "ssl": "TLS/证书校验失败", "connection": "连接失败/网络异常"}[nkind]
        return out(
            "environment_error",
            ntitle,
            f"节点「{node_ref}」 未获得有效 HTTP 响应：{safe_error}。疑似连接/超时/DNS 等环境问题，请检查目标服务与网络后重试。",
            0.9,
            nkind,
        )
    if status in (408, 429):
        if status == 408:
            return out(
                "environment_error",
                "请求超时（HTTP 408）",
                f"节点「{node_ref}」 返回 HTTP 408：{safe_error or '请求超时'}。请检查服务响应与网络后重试。",
                0.86,
                "http_timeout",
            )
        return out(
            "environment_error",
            "请求被限流（HTTP 429）",
            f"节点「{node_ref}」 返回 HTTP 429：{safe_error or '请求被限流'}。请稍后重试并检查调用频率/配额。",
            0.86,
            "rate_limit",
        )

    # 3) Auth / path configuration.
    if status == 404:
        return out(
            "configuration_error",
            "接口路径不存在（HTTP 404）",
            f"节点「{node_ref}」 返回 HTTP 404：{safe_error or '接口路径不存在'}。请核对请求路径、方法与 base_url 配置。",
            0.9,
            "not_found",
        )
    if status in (401, 403) and not expects_failure:
        title = "鉴权失败（HTTP 401）" if status == 401 else "权限不足（HTTP 403）"
        return out(
            "configuration_error",
            title,
            f"节点「{node_ref}」 返回 HTTP {status}：{safe_error or '鉴权/权限未通过'}。请检查 Token、Authorization 头与账号权限配置。",
            0.86,
            "unauthorized",
        )

    # 4) Data errors.
    if status in (400, 409, 422):
        title = {400: "请求参数/数据错误（HTTP 400）", 409: "数据冲突（HTTP 409）", 422: "数据校验失败（HTTP 422）"}[status]
        return out(
            "data_error",
            title,
            f"节点「{node_ref}」 返回 HTTP {status}：{safe_error or '请求被拒绝'}。常见于测试数据重复、缺失或状态非法，建议修正数据后重跑。",
            0.9,
            f"data_{status}",
        )

    # 5) Extractor miss on an otherwise handled response.
    if _EXTRACTOR_MISSING_RE.search(raw_error):
        return out(
            "configuration_error",
            "提取器未取到值",
            f"节点「{node_ref}」 未从响应中提取到预期变量：{safe_error}。请核对提取器表达式与响应结构/上游变量配置。",
            0.9,
            "extractor_missing",
        )

    # 6) HTTP 2xx response that is declared JSON but cannot be parsed.
    if status is not None and 200 <= status < 300 and _response_json_invalid(resp, failed):
        return out(
            "configuration_error",
            "响应 JSON 解析失败",
            f"节点「{node_ref}」 返回 HTTP {status} 但响应体不是合法 JSON，JSONPath 断言无法取值：{safe_error or 'JSON 解析失败'}。请检查接口返回格式或请求路径是否正确。",
            0.8,
            "json",
        )

    # 7) Functional / business assertion failures on a successful HTTP response.
    if status is not None and 200 <= status < 400 and failed:
        types = {str(a.get("type") or "").lower() for a in failed}
        if expects_failure and 200 <= status < 300:
            return out(
                "functional_bug",
                f"预期失败未命中：接口返回 HTTP {status}",
                f"节点「{node_ref}」 标记为预期失败，但接口返回 HTTP {status} 且断言未通过：{failed_brief or safe_error}。预期失败未触发，疑似功能缺陷或预期断言需核对。",
                0.82,
                "expected_failure_mismatch",
                can_retry=False,
            )
        if "sql" in types:
            return out(
                "functional_bug",
                f"SQL 落库断言未通过（HTTP {status}）",
                f"节点「{node_ref}」 返回 HTTP {status}，但断言未通过：{failed_brief or safe_error}。落库结果与预期不符，疑似功能缺陷。",
                0.88,
                "assertion",
                can_retry=False,
            )
        if "response_time" in types:
            return out(
                "functional_bug",
                f"响应耗时断言未通过（HTTP {status}）",
                f"节点「{node_ref}」 返回 HTTP {status}，但断言未通过：{failed_brief or safe_error}。疑似性能劣化或阈值配置问题。",
                0.8,
                "assertion",
                can_retry=False,
            )
        if "body_contains" in types:
            return out(
                "functional_bug",
                f"响应文本断言未通过（HTTP {status}）",
                f"节点「{node_ref}」 返回 HTTP {status}，但断言未通过：{failed_brief or safe_error}。响应内容与业务预期不符，疑似功能缺陷。",
                0.9,
                "assertion",
                can_retry=False,
            )
        if "jsonpath" in types:
            return out(
                "functional_bug",
                f"业务断言未通过（HTTP {status}）",
                f"节点「{node_ref}」 返回 HTTP {status}，但断言未通过：{failed_brief or safe_error}。响应成功但返回数据不符合预期，疑似功能缺陷。",
                0.92,
                "assertion",
                can_retry=False,
            )
        if "status_code" in types:
            return out(
                "functional_bug",
                f"响应状态码断言未通过（HTTP {status}）",
                f"节点「{node_ref}」 返回 HTTP {status}，但断言未通过：{failed_brief or safe_error}。接口行为与预期不符，疑似功能缺陷。",
                0.88,
                "assertion",
                can_retry=False,
            )
        return out(
            "functional_bug",
            f"业务断言未通过（HTTP {status}）",
            f"节点「{node_ref}」 返回 HTTP {status}，但断言未通过：{failed_brief or safe_error}。疑似功能缺陷。",
            0.85,
            "assertion",
            can_retry=False,
        )
    if expects_failure and failed and status in (401, 403):
        return out(
            "functional_bug",
            f"预期失败断言未通过（HTTP {status}）",
            f"节点「{node_ref}」 标记为预期失败，接口返回 HTTP {status}，但预期失败断言未通过：{failed_brief or safe_error}。请核对预期失败的状态码/错误信息是否符合业务规则。",
            0.8,
            "expected_failure_mismatch",
            can_retry=False,
        )

    # 8) Nothing matched: keep the evidence and let a human decide.
    return out(
        "unknown",
        "未归类的执行失败（待人工研判）",
        f"节点「{node_ref}」 执行失败但未命中已知分类规则：{safe_error or '无错误详情'}。请结合原始错误、请求响应与执行日志人工研判。",
        0.3,
        "unknown",
        can_retry=True,
    )


# ---------------------------------------------------------------------------
# Log excerpt helpers (bounded, masked)
# ---------------------------------------------------------------------------

_EXCERPT_LEVELS = {"error", "warn"}
_MAX_EXCERPTS = 8
_MAX_NODE_EXCERPTS = 6
_MAX_EXCERPT_LEN = 280


def _excerpt_line(event: Dict[str, Any]) -> str:
    level = str(event.get("level") or "").lower()
    message = _sanitize_text(event.get("message") or "")
    if not message:
        return ""
    return _clip(f"[{level}] {message}", _MAX_EXCERPT_LEN)


def _excerpts_for(node: Dict[str, Any], logs: Sequence[Dict[str, Any]]) -> List[str]:
    """Pick error/warn lines for this node, then top up with run-level error/warn lines."""
    node_id = node.get("node_id")
    alias = node.get("alias")
    node_lines: List[str] = []
    run_lines: List[str] = []
    for event in logs:
        if not isinstance(event, dict):
            continue
        if str(event.get("level") or "").lower() not in _EXCERPT_LEVELS:
            continue
        line = _excerpt_line(event)
        if not line:
            continue
        event_node_id = event.get("node_id")
        event_alias = event.get("alias")
        if (node_id is not None and event_node_id == node_id) or (alias and event_alias == alias):
            node_lines.append(line)
        elif not event_node_id and not event_alias:
            run_lines.append(line)
    out = node_lines[:_MAX_NODE_EXCERPTS]
    for line in run_lines:
        if len(out) >= _MAX_EXCERPTS:
            break
        out.append(line)
    seen = set()
    deduped: List[str] = []
    for line in out:
        if line in seen:
            continue
        seen.add(line)
        deduped.append(line)
    return deduped[:_MAX_EXCERPTS]


def _fallback_excerpts(node: Dict[str, Any], failed: Sequence[Dict[str, Any]], error: str) -> List[str]:
    """Only used when the caller did not pass execution_logs at all (capture off -> [])."""
    lines: List[str] = []
    for assertion in failed[:4]:
        message = _sanitize_text(assertion.get("message") or "")
        if message:
            lines.append(_clip(f"[error] {_assertion_subject(assertion)} 未通过：{message}", _MAX_EXCERPT_LEN))
    if error:
        line = _clip(f"[error] {_sanitize_text(error)}", _MAX_EXCERPT_LEN)
        if line not in lines:
            lines.append(line)
    return lines[:_MAX_EXCERPTS]


# ---------------------------------------------------------------------------
# Overall aggregation
# ---------------------------------------------------------------------------


def _build_overall(failures: List[Dict[str, Any]], counts: Dict[str, int]) -> Optional[Dict[str, Any]]:
    if not failures:
        return None
    present = [c for c in CATEGORY_PRIORITY if counts.get(c)]
    top_category = present[0]
    top_failures = [f for f in failures if f["category"] == top_category]
    top = top_failures[0]
    label = CATEGORY_LABELS[top_category]
    count_text = "、".join(f"{CATEGORY_LABELS[c]} {counts[c]}" for c in present)
    top_alias = top.get("alias") or top.get("node_id") or "首个失败节点"
    summary = f"共 {len(failures)} 个失败节点：{count_text}。优先关注 {top_alias}：{_clip(top.get('reason') or '', 200)}"
    confidence = max(float(f["confidence"]) for f in top_failures)
    if len(present) > 1:
        confidence = max(0.5, round(confidence - 0.05, 2))
    suggestions = list(top.get("suggestions") or [])
    if len(present) > 1:
        suggestions = suggestions[:3] + [f"本次运行还包含其他类别失败（{count_text}），请按 counts 逐项排查后重跑"]
    return {
        "category": top_category,
        "category_label": label,
        "title": f"{label}（{len(failures)} 个失败节点）",
        "summary": summary,
        "confidence": round(confidence, 2),
        "suggestions": suggestions[:5],
    }


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------


def analyze_run_failures(
    row_results: Any,
    execution_logs: Optional[Sequence[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Build failure_analysis from run row_results (+ optional execution logs for excerpts).

    row_results may be the list produced by run_orchestration (result['row_results']) or
    the whole result/summary dict (row_results / results / execution_logs are read from it).
    Pass execution_logs (even an empty list) to extract log_excerpts; when execution_logs
    is omitted the excerpts fall back to the node's own error/assertion messages. When
    execution_logs is an empty list (capture_logs=false) the excerpts stay empty.
    """
    logs = execution_logs
    rows: Any = row_results
    if isinstance(row_results, dict):
        payload = row_results
        rows = payload.get("row_results")
        if rows is None:
            rows = payload.get("results")
        if rows is None:
            rows = payload.get("summary", {}).get("row_results") if isinstance(payload.get("summary"), dict) else None
        if logs is None:
            logs = payload.get("execution_logs")
            if logs is None and isinstance(payload.get("summary"), dict):
                logs = payload["summary"].get("execution_logs")
    if not isinstance(rows, (list, tuple)):
        rows = []
    logs_provided = logs is not None
    log_list: List[Dict[str, Any]] = [e for e in logs if isinstance(e, dict)] if isinstance(logs, (list, tuple)) else []

    failures: List[Dict[str, Any]] = []
    raw_counts: Dict[str, int] = {}
    for row_pos, row in enumerate(rows):
        if not isinstance(row, dict):
            continue
        row_index = _to_int(row.get("row_index"))
        if row_index is None:
            row_index = row_pos + 1
        row_label = str(row.get("row_label") or f"第 {row_index} 行")
        node_results = row.get("node_results")
        if not isinstance(node_results, list):
            continue
        for node in node_results:
            if not isinstance(node, dict):
                continue
            if str(node.get("status") or "").lower() != "failed":
                continue
            classified = classify_failure(node)
            if logs_provided:
                excerpts = _excerpts_for(node, [e for e in log_list if e.get("row_index") in (None, row_index)])
            else:
                node_failed = [a for a in _assertions(node) if not bool(a.get("passed"))]
                excerpts = _fallback_excerpts(node, node_failed, str(classified.get("error") or ""))
            failure = {
                "row_index": row_index,
                "row_label": row_label,
                "node_id": node.get("node_id"),
                "alias": node.get("alias") or "",
                "op_name": node.get("op_name") or node.get("alias") or "",
                "category": classified["category"],
                "category_label": classified["category_label"],
                "title": classified["title"],
                "reason": classified["reason"],
                "confidence": classified["confidence"],
                "http_status": classified["http_status"],
                "error": classified["error"],
                "suggestions": classified["suggestions"],
                "log_excerpts": excerpts,
                "can_retry": classified["can_retry"],
            }
            failures.append(failure)
            raw_counts[classified["category"]] = raw_counts.get(classified["category"], 0) + 1
    counts = {c: raw_counts[c] for c in CATEGORY_PRIORITY if raw_counts.get(c)}
    return {
        "overall": _build_overall(failures, counts),
        "failures": failures,
        "counts": counts,
    }
