#!/usr/bin/env python3
from __future__ import annotations

"""QA Platform V3.1 AI-MCP stdio server (Proposal-Only).

Transport: MCP stdio, newline-delimited JSON-RPC 2.0 on stdin/stdout.
stdout is reserved for JSON-RPC messages only; all logs go to stderr.

Environment variables
---------------------
QA_API_BASE    QA platform API base, default http://127.0.0.1:8000/api/v1
QA_TOKEN       REQUIRED. JWT access_token from POST /api/v1/auth/login
QA_PROJECT_ID  project id, default 1

Usage
-----
    QA_TOKEN=<token> QA_PROJECT_ID=1 python backend/scripts/v3_mcp_server.py
    python backend/scripts/v3_mcp_server.py --print-config
    python backend/scripts/v3_mcp_server.py --self-test
    python backend/scripts/v3_mcp_server.py --help

Safety
------
This server can only read the V3 workspace and submit *pending* new-case proposals.
It has no tool to approve, apply, reject, delete or update existing cases/interfaces.
Human approval happens in the QA platform UI (admin or project owner only).
"""

import argparse
import copy
import json
import os
import re
import sys
import traceback
from typing import Any, Callable, Dict, List, Optional, Tuple

try:  # httpx is installed with the backend requirements; import lazily for --self-test.
    import httpx  # type: ignore
except Exception:  # pragma: no cover - only hit in a minimal stdlib-only environment
    httpx = None  # type: ignore

SERVER_NAME = "qa-platform-v3-ai-mcp"
SERVER_VERSION = "3.1.0"
SUPPORTED_PROTOCOL_VERSIONS = ("2025-03-26", "2024-11-05")
DEFAULT_PROTOCOL_VERSION = "2025-03-26"
DEFAULT_API_BASE = "http://127.0.0.1:8000/api/v1"
DEFAULT_PROJECT_ID = 1
MAX_REQUEST_LINE_BYTES = 4 * 1024 * 1024

MAX_NODES = 30
MAX_ROWS = 20
MAX_ALIAS_LENGTH = 40
ALIAS_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")

SAFETY_NOTE = (
    "Proposal-Only：本 MCP server 只能读取工作区并提交 pending 的新用例提案；"
    "没有 approve/apply/reject/delete/update 工具，不会修改任何既有用例或接口。"
    "请由管理员或项目负责人在 QA 平台「AI 协作（MCP）」页面人工审批。"
)

SAFETY_NOTES: List[str] = [
    "Proposal-Only：AI/MCP 只能读取工作区并提交新用例草案，不能审批、驳回、删除或修改既有用例、接口与模块。",
    "人工审批：提案保存为 pending 后不会生效；仅管理员（admin）或项目负责人（owner）在 QA 平台「AI 协作（MCP）」页面人工批准或驳回。",
    "仅追加：批准时只向工作区追加 1 条新用例（case-ai-<8位hex>），既有用例、接口与模块保持不变。",
    "服务端强制校验：接口引用必须存在于最新工作区；节点 1–30、别名唯一合法、边有效且无环（Kahn 拓扑校验）；数据行 ≤20 且值仅允许标量。",
    "禁止动态提取：dataset.mode 强制 static，extraction 被丢弃；未知/危险字段丢弃并记录到 validation。",
    "批准时重新读取最新工作区与接口并再次校验；若用例 ID 冲突则重新生成；接口失效则拒绝应用（409）。",
    "审计留存：记录提案人、需求、风险、审批人、时间、applied_case_id 与 before_snapshot；不保存敏感信息。",
]

SAFETY: Dict[str, Any] = {
    "mode": "proposal-only",
    "human_approval_required": True,
    "allow_delete": False,
    "scope": "new-case-draft-only",
    "preserve_existing": True,
    "allow_update_existing": False,
    "allow_apply_by_ai": False,
    "allow_approve_by_ai": False,
    "approval": "manual-ui-only-by-admin-or-project-owner",
    "approval_roles": ["admin", "project_owner"],
}

DEFAULT_MCP_RISK_NOTES = (
    "由 MCP 客户端提交的新用例草案（Proposal-Only）：仅新增用例，不修改既有用例与接口；"
    "须由管理员或项目负责人人工审批后才会应用，请核对接口引用、节点、连线与数据行。"
)

# Keep these input schemas in sync with backend/app/api/v1/v3_ai.py (the manifest endpoint).
_NODE_ITEM_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "description": "编排节点：通过 interface（op_name）或 interface_id 引用当前工作区既有接口；不存在的接口会被拒绝。",
    "properties": {
        "interface": {
            "type": "string",
            "description": "接口 op_name（推荐，例如 createUser）；MCP 服务端会解析为当前工作区 interface_id。",
        },
        "interface_id": {"type": "string", "description": "接口 ID（例如 if-create-user）；与 interface 至少提供一个。"},
        "alias": {
            "type": "string",
            "pattern": "^[A-Za-z][A-Za-z0-9_]*$",
            "maxLength": MAX_ALIAS_LENGTH,
            "description": "可选：节点别名，必须匹配 ^[A-Za-z][A-Za-z0-9_]*$ 且唯一；省略时自动生成。",
        },
        "delay_ms": {"type": "integer", "minimum": 0, "maximum": 60000, "description": "可选：节点执行前延时毫秒数。"},
        "retry_count": {"type": "integer", "minimum": 0, "maximum": 10, "description": "可选：失败重试次数。"},
        "retry_interval_ms": {"type": "integer", "minimum": 0, "maximum": 60000, "description": "可选：重试间隔毫秒数。"},
        "expected_failure": {"type": "boolean", "description": "可选：预期失败（反向断言）。"},
        "disabled": {"type": "boolean", "description": "可选：禁用节点。"},
        "x": {"type": "number", "description": "可选：画布 X 坐标；省略时自动布局。"},
        "y": {"type": "number", "description": "可选：画布 Y 坐标；省略时自动布局。"},
        "overrides": {
            "type": "object",
            "description": "可选：节点级覆盖，仅支持 method/path/headers/query/body/assertions/extractors，其他字段丢弃。",
        },
    },
    "anyOf": [{"required": ["interface"]}, {"required": ["interface_id"]}],
    "additionalProperties": False,
}

INPUT_SCHEMAS: Dict[str, Dict[str, Any]] = {
    "v3_get_workspace_summary": {
        "type": "object",
        "properties": {},
        "additionalProperties": False,
    },
    "v3_list_interfaces": {
        "type": "object",
        "properties": {
            "module_id": {"type": "string", "description": "可选：仅返回该模块下的接口。"},
            "keyword": {"type": "string", "description": "可选：按 op_name / summary / path 关键字过滤（不区分大小写）。"},
        },
        "additionalProperties": False,
    },
    "v3_list_cases": {
        "type": "object",
        "properties": {
            "status": {"type": "string", "description": "可选：按用例状态过滤（如 not_started / orchestrating / auto_passed）。"},
            "module_id": {"type": "string", "description": "可选：按模块 ID 过滤。"},
            "keyword": {"type": "string", "description": "可选：按标题 / 标签 / ID 关键字过滤（不区分大小写）。"},
        },
        "additionalProperties": False,
    },
    "v3_get_case": {
        "type": "object",
        "properties": {
            "case_id": {"type": "string", "description": "用例 ID，例如 case-004。"},
        },
        "required": ["case_id"],
        "additionalProperties": False,
    },
    "v3_create_case_proposal": {
        "type": "object",
        "properties": {
            "requirement": {"type": "string", "minLength": 1, "maxLength": 4000, "description": "用户需求原文（必填）。"},
            "title": {"type": "string", "minLength": 2, "maxLength": 120, "description": "提案标题（必填，2..120 字符），同时作为新用例默认标题。"},
            "module_id": {"type": "string", "description": "可选：当前 workspace 已存在的模块 ID；省略则 module_id 为空。"},
            "case_title": {"type": "string", "maxLength": 120, "description": "可选：新用例标题；省略时使用 title。"},
            "description": {"type": "string", "maxLength": 4000, "description": "可选：新用例描述。"},
            "priority": {"type": "string", "enum": ["P0", "P1", "P2"], "description": "可选：P0 / P1 / P2，非法值回退 P1。"},
            "tags": {"type": "array", "items": {"type": "string"}, "maxItems": 10, "description": "可选：最多 10 个标签，每个最长 24 字符。"},
            "precondition": {"type": "string", "maxLength": 4000, "description": "可选：前置条件说明。"},
            "steps": {"type": "string", "maxLength": 4000, "description": "可选：人工执行步骤说明。"},
            "expected": {"type": "string", "maxLength": 4000, "description": "可选：预期结果说明。"},
            "nodes": {
                "type": "array",
                "minItems": 1,
                "maxItems": 30,
                "items": _NODE_ITEM_SCHEMA,
                "description": "编排节点（1..30）。interface 为接口 op_name，由 MCP 解析为 interface_id。",
            },
            "edges": {
                "type": "array",
                "maxItems": 300,
                "items": {
                    "type": "object",
                    "properties": {
                        "from_alias": {"type": "string", "description": "上游节点 alias（推荐）。"},
                        "to_alias": {"type": "string", "description": "下游节点 alias（推荐）。"},
                        "from": {"type": "string", "description": "上游节点 alias 或节点 id（from_alias/to_alias 的兼容写法）。"},
                        "to": {"type": "string", "description": "下游节点 alias 或节点 id（from_alias/to_alias 的兼容写法）。"},
                    },
                    "additionalProperties": False,
                },
                "description": "可选：连线（DAG，无自环、无环）。每条边用 from_alias/to_alias 或 from/to 指定两端节点。",
            },
            "dataset_rows": {
                "type": "array",
                "maxItems": 20,
                "items": {"type": "object", "description": "一行数据：可直接传 values 映射（如 {\"phone\": \"138...\"}），或传 {label?, enabled?, values:{...}}。"},
                "description": "可选：静态数据行（最多 20 行）；值仅允许字符串/数字/布尔/null；省略时自动生成 1 行空数据。",
            },
            "base_case_id": {"type": "string", "description": "可选：参考/基于的既有用例 ID（仅记录，不会修改该用例）。"},
            "risk_notes": {"type": "string", "maxLength": 2000, "description": "可选：风险说明与人工审阅提示。"},
        },
        "required": ["requirement", "title", "nodes"],
        "additionalProperties": False,
    },
    "v3_list_proposals": {
        "type": "object",
        "properties": {
            "status": {
                "type": "string",
                "enum": ["all", "pending", "applied", "rejected"],
                "description": "可选：按提案状态过滤，默认 all。",
            },
        },
        "additionalProperties": False,
    },
    "v3_get_proposal": {
        "type": "object",
        "properties": {
            "proposal_id": {"type": "integer", "minimum": 1, "description": "提案 ID。"},
        },
        "required": ["proposal_id"],
        "additionalProperties": False,
    },
}

TOOL_DEFS: List[Dict[str, Any]] = [
    {
        "name": "v3_get_workspace_summary",
        "description": "只读：获取当前项目 V3 工作区总体摘要（cases / interfaces / modules 的计数与精简列表），用于提交提案前了解既有资产。不会修改任何数据。",
        "read_only": True,
        "destructive": False,
        "inputSchema": INPUT_SCHEMAS["v3_get_workspace_summary"],
    },
    {
        "name": "v3_list_interfaces",
        "description": "只读：列出当前工作区接口库（id、op_name、method、path、参数、断言、提取器摘要），用于选择接口与编写节点 overrides。不会修改任何数据。",
        "read_only": True,
        "destructive": False,
        "inputSchema": INPUT_SCHEMAS["v3_list_interfaces"],
    },
    {
        "name": "v3_list_cases",
        "description": "只读：列出当前工作区用例及状态、标签、节点数、数据行数等摘要，可按 status / module_id / keyword 过滤。不会修改任何数据。",
        "read_only": True,
        "destructive": False,
        "inputSchema": INPUT_SCHEMAS["v3_list_cases"],
    },
    {
        "name": "v3_get_case",
        "description": "只读：按 case_id 获取单个用例的完整定义（编排节点、连线、数据集、状态），可用于参考或作为提案基础。不会修改任何数据。",
        "read_only": True,
        "destructive": False,
        "inputSchema": INPUT_SCHEMAS["v3_get_case"],
    },
    {
        "name": "v3_create_case_proposal",
        "description": "仅提交一条 pending 的新用例提案（Proposal-Only，不会应用）：根据需求、节点（op_name 或 interface_id 引用既有接口）与静态数据行生成新用例草案并写入 v3_ai_proposals，等待管理员/项目 owner 在 UI 人工审批。不修改任何既有用例/接口，不调用审批/驳回/删除；未知接口、环、重复别名、非法数据会被拒绝或清洗。",
        "read_only": False,
        "destructive": False,
        "inputSchema": INPUT_SCHEMAS["v3_create_case_proposal"],
    },
    {
        "name": "v3_list_proposals",
        "description": "只读：列出当前项目的 AI 提案（id、标题、状态、来源、提案人、审查信息等），可按 status 过滤；不包含审批/删除操作。",
        "read_only": True,
        "destructive": False,
        "inputSchema": INPUT_SCHEMAS["v3_list_proposals"],
    },
    {
        "name": "v3_get_proposal",
        "description": "只读：按 proposal_id 获取 AI 提案完整内容（proposed_case、validation、审批信息、before_snapshot 等）。",
        "read_only": True,
        "destructive": False,
        "inputSchema": INPUT_SCHEMAS["v3_get_proposal"],
    },
]

TOOL_TITLES: Dict[str, str] = {
    "v3_get_workspace_summary": "获取 V3 工作区摘要（只读）",
    "v3_list_interfaces": "列出接口库（只读）",
    "v3_list_cases": "列出用例（只读）",
    "v3_get_case": "获取用例详情（只读）",
    "v3_create_case_proposal": "提交新用例提案（pending，仅新增）",
    "v3_list_proposals": "列出 AI 提案（只读）",
    "v3_get_proposal": "获取 AI 提案详情（只读）",
}

MCP_TOOL_NAMES = [t["name"] for t in TOOL_DEFS]


def log(message: str) -> None:
    """Write a log line to stderr; stdout is reserved for JSON-RPC."""
    try:
        sys.stderr.write("[v3-mcp] " + str(message) + "\n")
        sys.stderr.flush()
    except Exception:
        pass


class ConfigError(Exception):
    """Invalid environment configuration."""


class ToolInputError(Exception):
    """Malformed tool arguments -> JSON-RPC -32602 Invalid params."""


class ToolExecutionError(Exception):
    """Tool execution error -> tools/call result with isError=true and clear text."""


class JsonRpcError(Exception):
    def __init__(self, code: int, message: str, data: Any = None) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.data = data


class Config:
    def __init__(self, api_base: str, token: str, project_id: int) -> None:
        self.api_base = api_base
        self.token = token
        self.project_id = project_id


def load_config(env: Optional[Dict[str, str]] = None) -> Config:
    source = os.environ if env is None else env
    api_base = (source.get("QA_API_BASE") or DEFAULT_API_BASE).strip().rstrip("/")
    if not api_base:
        api_base = DEFAULT_API_BASE
    if not (api_base.startswith("http://") or api_base.startswith("https://")):
        raise ConfigError("QA_API_BASE 必须以 http:// 或 https:// 开头（当前：" + api_base + "）")
    token = (source.get("QA_TOKEN") or "").strip()
    raw_pid = (source.get("QA_PROJECT_ID") or str(DEFAULT_PROJECT_ID)).strip() or str(DEFAULT_PROJECT_ID)
    try:
        project_id = int(raw_pid)
    except ValueError:
        raise ConfigError("QA_PROJECT_ID 必须为正整数（当前：" + raw_pid + "）")
    if project_id < 1:
        raise ConfigError("QA_PROJECT_ID 必须为正整数（当前：" + raw_pid + "）")
    return Config(api_base=api_base, token=token, project_id=project_id)


def build_api_url(api_base: str, path: str) -> str:
    return (api_base or "").strip().rstrip("/") + "/" + str(path).lstrip("/")


def mcp_tools() -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for tool in TOOL_DEFS:
        out.append(
            {
                "name": tool["name"],
                "description": tool["description"],
                "inputSchema": copy.deepcopy(tool["inputSchema"]),
                "annotations": {
                    "title": TOOL_TITLES.get(tool["name"], tool["name"]),
                    "readOnlyHint": bool(tool["read_only"]),
                    "destructiveHint": bool(tool["destructive"]),
                    "idempotentHint": bool(tool["read_only"]),
                    "openWorldHint": False,
                },
            }
        )
    return out


# ---------------------------------------------------------------------------
# HTTP transport to the QA platform API
# ---------------------------------------------------------------------------


def _extract_detail(body: Any, text: str) -> str:
    if isinstance(body, dict):
        detail = body.get("detail")
        if isinstance(detail, str) and detail.strip():
            return detail.strip()
        if isinstance(detail, list):
            parts: List[str] = []
            for item in detail:
                if isinstance(item, dict):
                    loc = item.get("loc")
                    loc_text = ".".join(str(x) for x in loc) if isinstance(loc, list) else str(loc or "")
                    msg = str(item.get("msg") or item.get("message") or item)
                    parts.append((loc_text + ": " if loc_text else "") + msg)
                else:
                    parts.append(str(item))
            if parts:
                return "；".join(parts)
        if isinstance(detail, dict):
            return str(detail.get("message") or detail)
        if detail is not None:
            return str(detail)
        msg = body.get("message")
        if msg:
            return str(msg)
    return (text or "")[:500]


def parse_api_response(status_code: int, text: str, body: Any) -> Any:
    """Convert a QA API response into its data payload or a clear ToolExecutionError."""
    if status_code < 200 or status_code >= 300:
        detail = _extract_detail(body, text)
        if status_code == 400:
            prefix = "请求被服务端校验拒绝（HTTP 400）"
        elif status_code == 401:
            prefix = "鉴权失败（HTTP 401）：QA_TOKEN 无效或已过期，请重新登录 QA 平台获取 access_token"
        elif status_code == 403:
            prefix = "权限不足（HTTP 403）"
        elif status_code == 404:
            prefix = "资源不存在（HTTP 404）"
        elif status_code == 409:
            prefix = "状态冲突（HTTP 409）"
        else:
            prefix = "QA 平台 API 请求失败（HTTP " + str(status_code) + "）"
        raise ToolExecutionError(prefix + "：" + (detail or "无响应详情"))
    if not isinstance(body, dict):
        raise ToolExecutionError("QA 平台 API 返回了非 JSON 对象响应（HTTP " + str(status_code) + "）：" + (text or "")[:300])
    if "data" in body:
        return body.get("data")
    return body


def http_request(
    config: Config,
    method: str,
    path: str,
    params: Optional[Dict[str, Any]] = None,
    json_body: Any = None,
) -> Any:
    if not config.token:
        raise ToolExecutionError(
            "QA_TOKEN 未设置（必填）：请先登录 QA 平台 POST /api/v1/auth/login 获取 access_token，"
            "然后以环境变量 QA_TOKEN 设置后重新启动 MCP server。"
        )
    if httpx is None:
        raise ToolExecutionError("缺少 httpx 依赖：请在 backend 的 Python 环境中安装 httpx 后重试。")
    url = build_api_url(config.api_base, path)
    headers = {"Authorization": "Bearer " + config.token, "Accept": "application/json"}
    if json_body is not None:
        headers["Content-Type"] = "application/json"
    try:
        with httpx.Client(timeout=30.0, trust_env=False) as client:
            response = client.request(method, url, params=params or None, json=json_body, headers=headers)
    except Exception as exc:
        raise ToolExecutionError(
            "无法连接 QA 平台 API（" + config.api_base + "）：" + type(exc).__name__ + ": " + str(exc)
            + "。请确认后端已启动、QA_API_BASE 设置正确（当前为 " + config.api_base + "）。"
        )
    status_code = int(response.status_code)
    text = response.text or ""
    try:
        body: Any = response.json()
    except Exception:
        body = None
    return parse_api_response(status_code, text, body)


# ---------------------------------------------------------------------------
# Workspace helpers
# ---------------------------------------------------------------------------


def _brief_case(case: Dict[str, Any]) -> Dict[str, Any]:
    orch = case.get("orchestration") if isinstance(case.get("orchestration"), dict) else {}
    ds = case.get("dataset") if isinstance(case.get("dataset"), dict) else {}
    return {
        "id": case.get("id"),
        "title": case.get("title"),
        "module_id": case.get("module_id"),
        "priority": case.get("priority"),
        "status": case.get("status"),
        "tags": case.get("tags") or [],
        "needs_retest": bool(case.get("needs_retest")),
        "node_count": len(orch.get("nodes") or []),
        "edge_count": len(orch.get("edges") or []),
        "dataset_mode": ds.get("mode") or "static",
        "row_count": len(ds.get("rows") or []),
        "created_by": case.get("created_by"),
        "updated_at": case.get("updated_at"),
        "last_run_status": case.get("last_run_status"),
    }


def _brief_proposal(proposal: Dict[str, Any]) -> Dict[str, Any]:
    pc = proposal.get("proposed_case") if isinstance(proposal.get("proposed_case"), dict) else {}
    validation = proposal.get("validation") if isinstance(proposal.get("validation"), dict) else {}
    return {
        "id": proposal.get("id"),
        "title": proposal.get("title"),
        "status": proposal.get("status"),
        "source": proposal.get("source"),
        "base_case_id": proposal.get("base_case_id"),
        "created_by_name": proposal.get("created_by_name"),
        "created_at": proposal.get("created_at"),
        "reviewed_by_name": proposal.get("reviewed_by_name"),
        "reviewed_at": proposal.get("reviewed_at"),
        "review_note": proposal.get("review_note"),
        "applied_case_id": proposal.get("applied_case_id"),
        "proposed_case_id": pc.get("id"),
        "proposed_case_title": pc.get("title"),
        "warning_count": len(validation.get("warnings") or []),
    }


def _optional_str(args: Dict[str, Any], key: str) -> Optional[str]:
    value = args.get(key)
    if value is None:
        return None
    if not isinstance(value, str):
        raise ToolInputError("参数 " + key + " 必须为字符串")
    value = value.strip()
    return value or None


def _require_str(args: Dict[str, Any], key: str, *, min_len: int = 0, max_len: Optional[int] = None) -> str:
    if key not in args or args[key] is None:
        raise ToolInputError("缺少必填参数 " + key)
    value = args[key]
    if not isinstance(value, str):
        raise ToolInputError("参数 " + key + " 必须为字符串")
    value = value.strip()
    if len(value) < min_len:
        raise ToolInputError("参数 " + key + " 长度至少为 " + str(min_len) + " 字符")
    if max_len is not None and len(value) > max_len:
        raise ToolInputError("参数 " + key + " 长度不能超过 " + str(max_len) + " 字符")
    return value


# ---------------------------------------------------------------------------
# Pure proposal builder: op_name -> interface_id, alias -> node id, coords/edges/rows
# ---------------------------------------------------------------------------


def build_proposal_request(arguments: Dict[str, Any], workspace: Dict[str, Any], project_id: int) -> Dict[str, Any]:
    """Build a standard API proposal body from MCP tool arguments and the latest workspace.

    Raises ToolInputError for malformed arguments and ToolExecutionError for semantic
    failures (unknown interface/module/alias, duplicate alias, self loop, ...).
    """
    if not isinstance(arguments, dict):
        raise ToolInputError("arguments 必须为对象")
    requirement = _require_str(arguments, "requirement", min_len=1, max_len=4000)
    title = _require_str(arguments, "title", min_len=2, max_len=120)

    ifaces = [i for i in (workspace.get("interfaces") or []) if isinstance(i, dict)]
    by_id: Dict[str, Dict[str, Any]] = {str(i.get("id")): i for i in ifaces if i.get("id") is not None}
    by_op: Dict[str, Dict[str, Any]] = {str(i.get("op_name")): i for i in ifaces if i.get("op_name") is not None}
    available = "，".join(f"{i.get('op_name')}→{i.get('id')}" for i in ifaces[:40]) or "（当前工作区没有接口）"

    raw_nodes = arguments.get("nodes")
    if not isinstance(raw_nodes, list):
        raise ToolInputError("缺少必填参数 nodes（必须为数组）")
    if len(raw_nodes) < 1 or len(raw_nodes) > MAX_NODES:
        raise ToolInputError("nodes 数量必须在 1.." + str(MAX_NODES) + " 之间（当前 " + str(len(raw_nodes)) + " 个）")

    nodes: List[Dict[str, Any]] = []
    used_aliases: List[str] = []
    for idx, raw in enumerate(raw_nodes):
        if not isinstance(raw, dict):
            raise ToolInputError("nodes[" + str(idx) + "] 必须为对象")
        ref_op = raw.get("interface")
        ref_id = raw.get("interface_id")
        iface: Optional[Dict[str, Any]] = None
        if ref_id is not None:
            if not isinstance(ref_id, str) or not ref_id.strip():
                raise ToolExecutionError("nodes[" + str(idx) + "].interface_id 必须为非空字符串")
            iface = by_id.get(ref_id.strip())
            if iface is None:
                raise ToolExecutionError(
                    "未知接口 interface_id=" + ref_id.strip() + "；当前工作区可用接口（op_name→id）：" + available
                )
        if ref_op is not None:
            if not isinstance(ref_op, str) or not ref_op.strip():
                raise ToolExecutionError("nodes[" + str(idx) + "].interface 必须为非空 op_name")
            op_key = ref_op.strip()
            op_iface = by_op.get(op_key) or by_id.get(op_key)
            if op_iface is None:
                raise ToolExecutionError(
                    "未知接口：op_name=" + repr(op_key) + " 不存在于当前工作区。请使用 v3_list_interfaces 查看可用接口（op_name→id）：" + available
                )
            if iface is not None and str(iface.get("id")) != str(op_iface.get("id")):
                raise ToolExecutionError(
                    "nodes[" + str(idx) + "] 的 interface 与 interface_id 指向不同接口："
                    + str(op_iface.get("id")) + " vs " + str(iface.get("id"))
                )
            iface = op_iface
        if iface is None:
            raise ToolExecutionError("nodes[" + str(idx) + "] 必须提供 interface（op_name）或 interface_id；可用接口：" + available)
        interface_id = str(iface.get("id"))

        raw_alias = raw.get("alias")
        if raw_alias is None or (isinstance(raw_alias, str) and not raw_alias.strip()):
            base_alias = re.sub(r"[^A-Za-z0-9_]", "", str(iface.get("op_name") or "node"))
            if not base_alias or not base_alias[0].isalpha():
                base_alias = "node" + base_alias
            base_alias = (base_alias or "node")[:MAX_ALIAS_LENGTH]
            alias = base_alias
            n = 1
            while alias in used_aliases:
                n += 1
                suffix = str(n)
                alias = base_alias[: MAX_ALIAS_LENGTH - len(suffix)] + suffix
        else:
            if not isinstance(raw_alias, str):
                raise ToolExecutionError("nodes[" + str(idx) + "].alias 必须为字符串")
            alias = raw_alias.strip()
            if not ALIAS_RE.match(alias) or len(alias) > MAX_ALIAS_LENGTH:
                raise ToolExecutionError(
                    "nodes[" + str(idx) + "].alias 非法：" + repr(raw_alias)
                    + "；必须匹配 ^[A-Za-z][A-Za-z0-9_]*$ 且长度不超过 " + str(MAX_ALIAS_LENGTH)
                )
            if alias in used_aliases:
                raise ToolExecutionError("节点别名重复：" + alias + "（alias 必须唯一）")
        used_aliases.append(alias)

        node: Dict[str, Any] = {
            "id": "n-" + alias,
            "interface_id": interface_id,
            "alias": alias,
            "x": 20 + (idx % 5) * 230,
            "y": 180 + (idx // 5) * 140,
        }
        for key in ("delay_ms", "retry_count", "retry_interval_ms", "expected_failure", "disabled", "x", "y", "overrides"):
            if key in raw and raw[key] is not None:
                node[key] = raw[key]
        nodes.append(node)

    alias_to_id = {n["alias"]: n["id"] for n in nodes}
    id_set = set(alias_to_id.values())
    raw_edges = arguments.get("edges")
    if raw_edges is None:
        raw_edges = []
    if not isinstance(raw_edges, list):
        raise ToolInputError("edges 必须为数组")
    if len(raw_edges) > 300:
        raise ToolInputError("edges 数量不能超过 300")

    def _endpoint(value: Any, idx: int, field: str) -> str:
        if not isinstance(value, str) or not value.strip():
            raise ToolExecutionError("edges[" + str(idx) + "] 缺少有效的 " + field)
        candidate = value.strip()
        if candidate in alias_to_id:
            return alias_to_id[candidate]
        if candidate in id_set:
            return candidate
        raise ToolExecutionError(
            "edges[" + str(idx) + "]." + field + " 引用了未知节点：" + repr(candidate)
            + "；可用节点别名：" + ", ".join(alias_to_id.keys())
        )

    edges: List[Dict[str, Any]] = []
    seen_pairs = set()
    for idx, raw in enumerate(raw_edges):
        if not isinstance(raw, dict):
            raise ToolInputError("edges[" + str(idx) + "] 必须为对象")
        if "from_alias" in raw or "to_alias" in raw:
            src_raw = raw.get("from_alias")
            dst_raw = raw.get("to_alias")
            src_field, dst_field = "from_alias", "to_alias"
        else:
            src_raw = raw.get("from")
            dst_raw = raw.get("to")
            src_field, dst_field = "from", "to"
        src = _endpoint(src_raw, idx, src_field)
        dst = _endpoint(dst_raw, idx, dst_field)
        if src == dst:
            raise ToolExecutionError("edges[" + str(idx) + "] 不允许自环连线（" + str(src_raw) + " → " + str(dst_raw) + "）")
        if (src, dst) in seen_pairs:
            continue
        seen_pairs.add((src, dst))
        edges.append({"id": "e-mcp-" + str(len(edges) + 1), "source": src, "target": dst})

    raw_rows = arguments.get("dataset_rows")
    if raw_rows is None:
        raw_rows = []
    if not isinstance(raw_rows, list):
        raise ToolInputError("dataset_rows 必须为数组")
    if len(raw_rows) > MAX_ROWS:
        raise ToolInputError("dataset_rows 最多 " + str(MAX_ROWS) + " 行（当前 " + str(len(raw_rows)) + " 行）")
    rows: List[Dict[str, Any]] = []
    for idx, item in enumerate(raw_rows):
        if not isinstance(item, dict):
            raise ToolInputError("dataset_rows[" + str(idx) + "] 必须为对象")
        if "values" in item and isinstance(item.get("values"), dict) and all(k in ("id", "label", "enabled", "values") for k in item.keys()):
            values = item.get("values") or {}
            raw_label = item.get("label")
            raw_enabled = item.get("enabled", True)
        else:
            values = item
            raw_label = "第 " + str(idx + 1) + " 组"
            raw_enabled = True
        label = raw_label.strip() if isinstance(raw_label, str) and raw_label.strip() else ("第 " + str(idx + 1) + " 组")
        enabled = raw_enabled if isinstance(raw_enabled, bool) else True
        rows.append({"id": "row-" + str(idx + 1), "label": label, "enabled": enabled, "values": values})
    if not rows:
        rows = [{"id": "row-1", "label": "默认数据", "enabled": True, "values": {}}]

    module_id: Optional[str] = None
    raw_module = arguments.get("module_id")
    if raw_module is not None and not (isinstance(raw_module, str) and not raw_module.strip()):
        if not isinstance(raw_module, str):
            raise ToolInputError("module_id 必须为字符串")
        module_id = raw_module.strip()
        module_ids = {str(m.get("id")) for m in (workspace.get("modules") or []) if isinstance(m, dict) and m.get("id") is not None}
        if module_id not in module_ids:
            mods = "，".join(f"{m.get('name', '')}→{m.get('id')}" for m in (workspace.get("modules") or []) if isinstance(m, dict))
            raise ToolExecutionError("未知 module_id：" + module_id + "；可用模块：" + (mods or "（无）"))

    for field in ("case_title", "description", "precondition", "steps", "expected", "priority", "risk_notes"):
        value = arguments.get(field)
        if value is not None and not isinstance(value, str):
            raise ToolInputError(field + " 必须为字符串")
    case_title = (arguments.get("case_title") or "").strip() if isinstance(arguments.get("case_title"), str) else ""
    if not case_title:
        case_title = title
    if len(case_title) > 120:
        raise ToolInputError("case_title 长度不能超过 120 字符")

    raw_tags = arguments.get("tags")
    if raw_tags is not None and not isinstance(raw_tags, list):
        raise ToolInputError("tags 必须为数组")
    tags = [t for t in raw_tags if isinstance(t, str)] if isinstance(raw_tags, list) else []

    base_case_id: Optional[str] = None
    raw_base = arguments.get("base_case_id")
    if raw_base is not None and not (isinstance(raw_base, str) and not raw_base.strip()):
        if not isinstance(raw_base, str):
            raise ToolInputError("base_case_id 必须为字符串")
        base_case_id = raw_base.strip()
        case_ids = {str(c.get("id")) for c in (workspace.get("cases") or []) if isinstance(c, dict) and c.get("id") is not None}
        if base_case_id not in case_ids:
            raise ToolExecutionError("未知 base_case_id：" + base_case_id + "；可用用例：" + ", ".join(sorted(case_ids)[:40]))

    risk_notes = arguments.get("risk_notes")
    if not isinstance(risk_notes, str) or not risk_notes.strip():
        risk_notes = DEFAULT_MCP_RISK_NOTES

    proposed_case: Dict[str, Any] = {
        "title": case_title,
        "module_id": module_id,
        "priority": arguments.get("priority") or "P1",
        "tags": tags,
        "description": arguments.get("description") or "",
        "precondition": arguments.get("precondition") or "",
        "steps": arguments.get("steps") or "",
        "expected": arguments.get("expected") or "",
        "orchestration": {"nodes": nodes, "edges": edges},
        "dataset": {
            "mode": "static",
            "source_mode": "manual",
            "rows": rows,
            "extraction": {"sql": "", "field_map": {}},
        },
    }
    body: Dict[str, Any] = {
        "title": title,
        "requirement": requirement,
        "proposed_case": proposed_case,
        "risk_notes": risk_notes,
        "source": "mcp",
    }
    if base_case_id is not None:
        body["base_case_id"] = base_case_id
    return body


# ---------------------------------------------------------------------------
# MCP server (transport can be injected for tests / --self-test)
# ---------------------------------------------------------------------------


def _rpc_error(request_id: Any, code: int, message: str, data: Any = None) -> Dict[str, Any]:
    error: Dict[str, Any] = {"code": int(code), "message": str(message)}
    if data is not None:
        error["data"] = data
    return {"jsonrpc": "2.0", "id": request_id, "error": error}


def _tool_success_result(result: Any) -> Dict[str, Any]:
    if isinstance(result, str):
        text = result
    else:
        text = json.dumps(result, ensure_ascii=False, indent=2, default=str)
    out: Dict[str, Any] = {"content": [{"type": "text", "text": text}], "isError": False}
    if isinstance(result, dict):
        out["structuredContent"] = result
    return out


def _tool_error_result(message: str, tool: str) -> Dict[str, Any]:
    return {
        "content": [{"type": "text", "text": "错误：" + message}],
        "isError": True,
        "structuredContent": {"error": message, "tool": tool},
    }


class McpServer:
    def __init__(self, config: Config, transport: Optional[Callable[..., Any]] = None) -> None:
        self.config = config
        self._transport = transport
        if self._transport is None:
            self._transport = lambda method, path, params=None, json_body=None: http_request(
                self.config, method, path, params=params, json_body=json_body
            )

    # -- transport wrapper -------------------------------------------------

    def _call(self, method: str, path: str, params: Optional[Dict[str, Any]] = None, json_body: Any = None) -> Any:
        if self._transport is None:  # pragma: no cover
            raise ToolExecutionError("未配置 HTTP transport")
        return self._transport(method, path, params=params, json_body=json_body)

    def _fetch_workspace(self) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        data = self._call("GET", "/projects/" + str(self.config.project_id) + "/v3-workspace")
        if not isinstance(data, dict):
            raise ToolExecutionError("工作区响应格式异常：缺少 data 对象")
        payload = data.get("payload")
        if not isinstance(payload, dict):
            payload = {}
        return data, payload

    # -- tools -------------------------------------------------------------

    def tool_get_workspace_summary(self, args: Dict[str, Any]) -> Dict[str, Any]:
        data, payload = self._fetch_workspace()
        cases = [c for c in (payload.get("cases") or []) if isinstance(c, dict)]
        ifaces = [i for i in (payload.get("interfaces") or []) if isinstance(i, dict)]
        modules = [m for m in (payload.get("modules") or []) if isinstance(m, dict)]
        node_total = 0
        edge_total = 0
        for c in cases:
            orch = c.get("orchestration") if isinstance(c.get("orchestration"), dict) else {}
            node_total += len(orch.get("nodes") or [])
            edge_total += len(orch.get("edges") or [])
        return {
            "project_id": self.config.project_id,
            "workspace_updated_at": data.get("updated_at"),
            "has_saved": data.get("has_saved"),
            "counts": {
                "cases": len(cases),
                "interfaces": len(ifaces),
                "modules": len(modules),
                "nodes": node_total,
                "edges": edge_total,
            },
            "cases": [_brief_case(c) for c in cases],
            "interfaces": [
                {
                    "id": i.get("id"),
                    "op_name": i.get("op_name"),
                    "method": i.get("method"),
                    "path": i.get("path"),
                    "module_id": i.get("module_id"),
                    "summary": i.get("summary"),
                }
                for i in ifaces
            ],
            "modules": [{"id": m.get("id"), "name": m.get("name"), "parent_id": m.get("parent_id")} for m in modules],
            "safety": {
                "mode": "proposal-only",
                "human_approval_required": True,
                "allow_delete": False,
                "scope": "new-case-draft-only",
                "preserve_existing": True,
            },
            "note": SAFETY_NOTE,
        }

    def tool_list_interfaces(self, args: Dict[str, Any]) -> Dict[str, Any]:
        module_id = _optional_str(args, "module_id")
        keyword = _optional_str(args, "keyword")
        _, payload = self._fetch_workspace()
        out: List[Dict[str, Any]] = []
        for i in payload.get("interfaces") or []:
            if not isinstance(i, dict):
                continue
            if module_id and str(i.get("module_id") or "") != module_id:
                continue
            if keyword:
                haystack = " ".join(str(i.get(k) or "") for k in ("id", "op_name", "summary", "path", "doc")).lower()
                if keyword.lower() not in haystack:
                    continue
            out.append(
                {
                    "id": i.get("id"),
                    "op_name": i.get("op_name"),
                    "module_id": i.get("module_id"),
                    "summary": i.get("summary"),
                    "doc": i.get("doc"),
                    "method": i.get("method"),
                    "path": i.get("path"),
                    "headers": i.get("headers") or {},
                    "query": i.get("query") or {},
                    "body_type": i.get("body_type"),
                    "body": i.get("body"),
                    "assertions": i.get("assertions") or [],
                    "extractors": i.get("extractors") or [],
                    "debug_status": i.get("debug_status"),
                }
            )
        return {"project_id": self.config.project_id, "count": len(out), "interfaces": out}

    def tool_list_cases(self, args: Dict[str, Any]) -> Dict[str, Any]:
        status_filter = _optional_str(args, "status")
        module_id = _optional_str(args, "module_id")
        keyword = _optional_str(args, "keyword")
        _, payload = self._fetch_workspace()
        out: List[Dict[str, Any]] = []
        for c in payload.get("cases") or []:
            if not isinstance(c, dict):
                continue
            if status_filter and str(c.get("status") or "") != status_filter:
                continue
            if module_id and str(c.get("module_id") or "") != module_id:
                continue
            if keyword:
                tags_text = " ".join(str(t) for t in (c.get("tags") or []))
                haystack = " ".join(str(x or "") for x in (c.get("id"), c.get("title"), c.get("description"), tags_text)).lower()
                if keyword.lower() not in haystack:
                    continue
            out.append(_brief_case(c))
        return {"project_id": self.config.project_id, "count": len(out), "cases": out}

    def tool_get_case(self, args: Dict[str, Any]) -> Dict[str, Any]:
        case_id = _require_str(args, "case_id", min_len=1, max_len=64)
        _, payload = self._fetch_workspace()
        cases = [c for c in (payload.get("cases") or []) if isinstance(c, dict)]
        found = next((c for c in cases if str(c.get("id")) == case_id), None)
        if found is None:
            raise ToolExecutionError(
                "用例不存在：" + case_id + "；可用用例：" + ", ".join(str(c.get("id")) for c in cases[:40])
            )
        return {"project_id": self.config.project_id, "case": copy.deepcopy(found)}

    def tool_create_case_proposal(self, args: Dict[str, Any]) -> Dict[str, Any]:
        _, payload = self._fetch_workspace()
        body = build_proposal_request(args, payload, self.config.project_id)
        response = self._call("POST", "/projects/" + str(self.config.project_id) + "/v3/ai-mcp/proposals", json_body=body)
        if not isinstance(response, dict):
            raise ToolExecutionError("创建提案的响应格式异常：缺少 proposal 对象")
        pc = response.get("proposed_case") if isinstance(response.get("proposed_case"), dict) else {}
        orch = pc.get("orchestration") if isinstance(pc.get("orchestration"), dict) else {}
        ds = pc.get("dataset") if isinstance(pc.get("dataset"), dict) else {}
        return {
            "proposal_id": response.get("id"),
            "status": response.get("status"),
            "title": response.get("title"),
            "source": response.get("source"),
            "project_id": response.get("project_id"),
            "case_id": pc.get("id"),
            "node_count": len(orch.get("nodes") or []),
            "edge_count": len(orch.get("edges") or []),
            "row_count": len(ds.get("rows") or []),
            "validation": response.get("validation") or {},
            "safety_note": SAFETY_NOTE,
            "safety_notes": response.get("safety_notes") or list(SAFETY_NOTES),
            "approval_required": True,
            "applied": False,
            "next_step": (
                "提案已保存为 pending，尚未应用。请由管理员或项目负责人在 QA 平台「AI 协作（MCP）」页面人工审阅并批准/驳回；"
                "批准后才会新增 1 条用例。MCP 无审批、删除或修改既有资产的工具。"
            ),
        }

    def tool_list_proposals(self, args: Dict[str, Any]) -> Dict[str, Any]:
        raw_status = args.get("status")
        if raw_status is not None and not isinstance(raw_status, str):
            raise ToolInputError("status 必须为字符串")
        st = (raw_status or "").strip().lower()
        if st in ("", "all"):
            params: Optional[Dict[str, Any]] = None
        elif st in ("pending", "applied", "rejected"):
            params = {"status": st}
        else:
            raise ToolInputError("status 仅支持 all / pending / applied / rejected")
        data = self._call("GET", "/projects/" + str(self.config.project_id) + "/v3/ai-mcp/proposals", params=params)
        if not isinstance(data, list):
            raise ToolExecutionError("提案列表响应格式异常：应为数组")
        proposals = [_brief_proposal(p) for p in data if isinstance(p, dict)]
        return {"project_id": self.config.project_id, "count": len(proposals), "proposals": proposals}

    def tool_get_proposal(self, args: Dict[str, Any]) -> Dict[str, Any]:
        raw_id = args.get("proposal_id")
        if isinstance(raw_id, bool) or not isinstance(raw_id, (int, str)):
            raise ToolInputError("proposal_id 必须为正整数")
        try:
            proposal_id = int(raw_id)
        except (TypeError, ValueError):
            raise ToolInputError("proposal_id 必须为正整数")
        if proposal_id < 1:
            raise ToolInputError("proposal_id 必须为正整数")
        data = self._call("GET", "/projects/" + str(self.config.project_id) + "/v3/ai-mcp/proposals/" + str(proposal_id))
        if not isinstance(data, dict):
            raise ToolExecutionError("提案详情响应格式异常")
        return {
            "project_id": self.config.project_id,
            "proposal": data,
            "safety_notes": data.get("safety_notes") or list(SAFETY_NOTES),
        }

    # -- JSON-RPC dispatch -------------------------------------------------

    def _handle_tools_call(self, params: Dict[str, Any]) -> Dict[str, Any]:
        name = params.get("name")
        if not isinstance(name, str) or not name.strip():
            raise JsonRpcError(-32602, "Invalid params: tools/call requires a string 'name'")
        name = name.strip()
        args = params.get("arguments")
        if args is None:
            args = {}
        if not isinstance(args, dict):
            raise JsonRpcError(-32602, "Invalid params: 'arguments' must be an object")
        handler = TOOL_HANDLERS.get(name)
        if handler is None:
            raise JsonRpcError(
                -32602,
                "Unknown tool: " + name + "。本 server 只提供只读工具与创建 pending 提案工具；不存在 approve/apply/reject/delete/update 工具。可用工具："
                + ", ".join(MCP_TOOL_NAMES),
                {"tool": name},
            )
        try:
            result = handler(self, args)
        except ToolInputError as exc:
            raise JsonRpcError(-32602, "Invalid params for " + name + "：" + str(exc), {"tool": name})
        except ToolExecutionError as exc:
            return _tool_error_result(str(exc), name)
        return _tool_success_result(result)

    def _dispatch(self, method: str, params: Dict[str, Any], request_id: Any) -> Any:
        if method == "initialize":
            requested = params.get("protocolVersion")
            version = requested if isinstance(requested, str) and requested in SUPPORTED_PROTOCOL_VERSIONS else DEFAULT_PROTOCOL_VERSION
            return {
                "protocolVersion": version,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
                "instructions": (
                    "QA 平台 V3 AI-MCP（Proposal-Only）。你只能读取工作区/接口/用例，并调用 v3_create_case_proposal 提交 pending 的新用例提案；"
                    "没有审批、驳回、删除或修改既有用例/接口的工具。提案须由管理员或项目负责人在 QA 平台 UI 人工审阅批准后才会应用；"
                    "服务端会强制校验接口引用、DAG、静态数据与字段白名单。请先调用 v3_get_workspace_summary / v3_list_interfaces 了解现有资产，"
                    "不要尝试绕过审批或重复提交相同提案。"
                ),
            }
        if method == "ping":
            return {}
        if method in ("notifications/initialized", "notifications/cancelled"):
            return {}
        if method == "tools/list":
            return {"tools": mcp_tools()}
        if method == "tools/call":
            return self._handle_tools_call(params)
        raise JsonRpcError(-32601, "Method not found: " + method)

    def _process_single(self, message: Any) -> Optional[Dict[str, Any]]:
        if not isinstance(message, dict):
            return _rpc_error(None, -32600, "Invalid Request: message must be a JSON object")
        has_id = "id" in message
        request_id = message.get("id")
        method = message.get("method")
        if message.get("jsonrpc") != "2.0" or not isinstance(method, str) or not method:
            if not has_id:
                return None
            return _rpc_error(request_id, -32600, "Invalid Request: jsonrpc must be '2.0' and method must be a non-empty string")
        if has_id and not (request_id is None or isinstance(request_id, (str, int, float))):
            return _rpc_error(None, -32600, "Invalid Request: id must be a string, number or null")
        params = message.get("params")
        if params is None:
            params = {}
        if not isinstance(params, dict):
            if not has_id:
                return None
            return _rpc_error(request_id, -32602, "Invalid params: params must be an object")
        if not has_id:
            # Notifications never receive a response (MCP notifications/initialized, cancelled, ...).
            if method not in ("notifications/initialized", "notifications/cancelled"):
                log("忽略无 id 的通知或未知消息：" + str(method))
            return None
        try:
            result = self._dispatch(method, params, request_id)
        except JsonRpcError as exc:
            return _rpc_error(request_id, exc.code, exc.message, exc.data)
        except Exception as exc:  # unexpected bug -> JSON-RPC internal error, never crash the loop
            log("处理请求异常：" + traceback.format_exc())
            return _rpc_error(request_id, -32603, "Internal error: " + type(exc).__name__ + ": " + str(exc))
        return {"jsonrpc": "2.0", "id": request_id, "result": result}

    def process_message(self, message: Any) -> Any:
        """Process one JSON-RPC message (or batch). Returns a response, a list, or None."""
        if isinstance(message, list):
            if not message:
                return _rpc_error(None, -32600, "Invalid Request: empty batch")
            responses: List[Dict[str, Any]] = []
            for item in message:
                response = self._process_single(item)
                if response is not None:
                    responses.append(response)
            return responses if responses else None
        return self._process_single(message)


TOOL_HANDLERS: Dict[str, Callable[[McpServer, Dict[str, Any]], Dict[str, Any]]] = {
    "v3_get_workspace_summary": McpServer.tool_get_workspace_summary,
    "v3_list_interfaces": McpServer.tool_list_interfaces,
    "v3_list_cases": McpServer.tool_list_cases,
    "v3_get_case": McpServer.tool_get_case,
    "v3_create_case_proposal": McpServer.tool_create_case_proposal,
    "v3_list_proposals": McpServer.tool_list_proposals,
    "v3_get_proposal": McpServer.tool_get_proposal,
}


# ---------------------------------------------------------------------------
# stdio loop
# ---------------------------------------------------------------------------


def serve_stdio(server: McpServer) -> int:
    """Read newline-delimited JSON-RPC from stdin and write responses to stdout (UTF-8, no logs)."""
    out = sys.stdout.buffer
    for raw in sys.stdin.buffer:
        response: Any = None
        if len(raw) > MAX_REQUEST_LINE_BYTES:
            response = _rpc_error(None, -32600, "Invalid Request: message too large")
        else:
            text = raw.decode("utf-8", errors="replace").strip()
            if not text:
                continue
            try:
                message = json.loads(text)
            except Exception as exc:
                response = _rpc_error(None, -32700, "Parse error: " + str(exc))
            else:
                try:
                    response = server.process_message(message)
                except Exception as exc:  # defensive: never let a bad message kill the server
                    log("处理消息异常：" + traceback.format_exc())
                    rid = message.get("id") if isinstance(message, dict) else None
                    response = _rpc_error(rid, -32603, "Internal error: " + type(exc).__name__ + ": " + str(exc))
        if response is None:
            continue
        responses = response if isinstance(response, list) else [response]
        for item in responses:
            out.write((json.dumps(item, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8"))
        out.flush()
    return 0


# ---------------------------------------------------------------------------
# CLI: --help, --print-config, --self-test
# ---------------------------------------------------------------------------


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="v3_mcp_server.py",
        description=(
            "QA 平台 V3.1 AI-MCP stdio server（Proposal-Only）。\n"
            "通过 stdin/stdout 的 JSON-RPC 2.0 与 MCP Client 通信；stdout 只输出 JSON-RPC，日志走 stderr。\n"
            "只提供只读工具 + 创建 pending 新用例提案工具；没有 approve/apply/reject/delete/update 工具。"
        ),
        epilog=(
            "环境变量：\n"
            "  QA_API_BASE    QA 平台 API 地址，默认 http://127.0.0.1:8000/api/v1\n"
            "  QA_TOKEN       必填。先 POST /api/v1/auth/login 获取 access_token\n"
            "  QA_PROJECT_ID  项目 ID，默认 1\n\n"
            "示例：\n"
            "  QA_TOKEN=<access_token> QA_PROJECT_ID=1 python backend/scripts/v3_mcp_server.py\n"
            "  python backend/scripts/v3_mcp_server.py --print-config\n"
            "  python backend/scripts/v3_mcp_server.py --self-test\n\n"
            "MCP Client 配置示例（command 使用后端 Python，args 为脚本路径）：\n"
            "  {\"command\": \"python\", \"args\": [\"backend/scripts/v3_mcp_server.py\"],\n"
            "   \"env\": {\"QA_API_BASE\": \"http://127.0.0.1:8000/api/v1\", \"QA_TOKEN\": \"<token>\", \"QA_PROJECT_ID\": \"1\"}}"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--print-config", action="store_true", help="打印解析后的配置（QA_TOKEN 始终隐藏）并退出；不需要 token。")
    parser.add_argument("--self-test", action="store_true", help="运行内置离线自检（不访问网络、不需要 token）并以 JSON 输出结果。")
    parser.add_argument("--version", action="version", version="%(prog)s " + SERVER_VERSION)
    return parser


def build_config_payload(config: Config) -> Dict[str, Any]:
    configured = bool(config.token)
    if configured:
        note = "QA_TOKEN 已配置（不输出明文）。"
    else:
        note = "QA_TOKEN 未设置（必填）：直接启动 MCP server 会失败并提示；请先登录 QA 平台获取 access_token。"
    return {
        "server": "backend/scripts/v3_mcp_server.py",
        "name": SERVER_NAME,
        "version": SERVER_VERSION,
        "transport": "stdio",
        "protocol": "mcp-stdio-jsonrpc",
        "protocol_versions": list(SUPPORTED_PROTOCOL_VERSIONS),
        "api_base": config.api_base,
        "project_id": config.project_id,
        "token_configured": configured,
        "token": "***" if configured else "",
        "tools": MCP_TOOL_NAMES,
        "read_only_tools": [t["name"] for t in TOOL_DEFS if t["read_only"]],
        "proposal_tools": [t["name"] for t in TOOL_DEFS if not t["read_only"]],
        "safety": SAFETY,
        "note": note,
        "usage": "QA_TOKEN=<access_token> QA_PROJECT_ID=" + str(config.project_id) + " python backend/scripts/v3_mcp_server.py",
        "print_config_command": "python backend/scripts/v3_mcp_server.py --print-config",
        "help_command": "python backend/scripts/v3_mcp_server.py --help",
        "self_test_command": "python backend/scripts/v3_mcp_server.py --self-test",
    }


def run_self_test() -> Dict[str, Any]:
    """Offline checks of JSON-RPC handling, tool safety and op_name->interface_id resolution."""
    checks: List[str] = []

    def check(name: str, condition: bool, detail: str = "") -> None:
        if not condition:
            raise AssertionError("self-test '" + name + "' failed" + (": " + detail if detail else ""))
        checks.append(name)

    workspace: Dict[str, Any] = {
        "modules": [{"id": "m1", "name": "模块一", "parent_id": None}],
        "interfaces": [
            {"id": "if-alpha", "op_name": "alpha", "method": "POST", "path": "/alpha", "summary": "Alpha 接口", "module_id": "m1"},
            {"id": "if-beta", "op_name": "beta", "method": "GET", "path": "/beta", "summary": "Beta 接口", "module_id": "m1"},
        ],
        "cases": [
            {
                "id": "case-001",
                "title": "基础用例",
                "status": "orchestrating",
                "module_id": "m1",
                "priority": "P1",
                "tags": ["smoke"],
                "orchestration": {"nodes": [{"id": "n1", "interface_id": "if-alpha", "alias": "alpha"}], "edges": []},
                "dataset": {"mode": "static", "source_mode": "manual", "rows": [], "extraction": {"sql": "", "field_map": {}}},
            }
        ],
    }
    calls: List[Tuple[str, str]] = []
    store: Dict[str, Any] = {"proposals": {}, "next_id": 1}

    def fake_transport(method: str, path: str, params: Optional[Dict[str, Any]] = None, json_body: Any = None) -> Any:
        calls.append((method, path))
        if method == "GET" and path == "/projects/1/v3-workspace":
            return {"project_id": 1, "payload": copy.deepcopy(workspace), "updated_at": "2026-01-01T00:00:00+00:00", "has_saved": True}
        if method == "POST" and path == "/projects/1/v3/ai-mcp/proposals":
            proposal = copy.deepcopy(dict(json_body))
            proposal_id = store["next_id"]
            store["next_id"] = proposal_id + 1
            proposal["id"] = proposal_id
            proposal["project_id"] = 1
            proposal["status"] = "pending"
            proposal["validation"] = {"ok": True, "warnings": [], "dropped_fields": [], "normalizations": []}
            proposal["safety_notes"] = list(SAFETY_NOTES)
            proposal["proposed_case"]["id"] = "case-ai-0000000" + str(proposal_id)
            store["proposals"][proposal_id] = proposal
            return copy.deepcopy(proposal)
        if method == "GET" and path == "/projects/1/v3/ai-mcp/proposals":
            status_filter = (params or {}).get("status")
            items = [store["proposals"][k] for k in sorted(store["proposals"], reverse=True)]
            if status_filter:
                items = [p for p in items if p.get("status") == status_filter]
            return copy.deepcopy(items)
        match = re.search(r"/v3/ai-mcp/proposals/(\d+)$", path)
        if method == "GET" and match:
            return copy.deepcopy(store["proposals"].get(int(match.group(1))))
        raise AssertionError("unexpected fake API call: " + method + " " + path)

    config = Config(api_base="http://self-test.invalid/api/v1", token="self-test-token", project_id=1)
    server = McpServer(config, transport=fake_transport)

    init = server.process_message({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "self-test", "version": "1"}}})
    check("initialize-2024-11-05", isinstance(init, dict) and init["result"]["protocolVersion"] == "2024-11-05")
    check("initialize-serverInfo", init["result"]["serverInfo"]["name"] == SERVER_NAME and "tools" in init["result"]["capabilities"])
    init2 = server.process_message({"jsonrpc": "2.0", "id": 2, "method": "initialize", "params": {"protocolVersion": "2025-03-26"}})
    check("initialize-2025-03-26", init2["result"]["protocolVersion"] == "2025-03-26")
    check("notifications-initialized-no-response", server.process_message({"jsonrpc": "2.0", "method": "notifications/initialized"}) is None)
    check("ping", server.process_message({"jsonrpc": "2.0", "id": 3, "method": "ping"})["result"] == {})

    listed = server.process_message({"jsonrpc": "2.0", "id": 4, "method": "tools/list"})
    tools = listed["result"]["tools"]
    names = [t["name"] for t in tools]
    expected_names = ["v3_get_workspace_summary", "v3_list_interfaces", "v3_list_cases", "v3_get_case", "v3_create_case_proposal", "v3_list_proposals", "v3_get_proposal"]
    check("tools-list-names", names == expected_names, str(names))
    forbidden_words = ("approve", "apply", "reject", "delete", "update")
    check("tools-list-no-approval-delete", all(not any(w in n.lower() for w in forbidden_words) for n in names))
    for tool in tools:
        check("tool-destructive-false-" + tool["name"], tool.get("annotations", {}).get("destructiveHint") is False)

    ws = server.process_message({"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "v3_get_workspace_summary", "arguments": {}}})
    summary = ws["result"]["structuredContent"]
    check("workspace-summary-counts", summary["counts"]["cases"] == 1 and summary["counts"]["interfaces"] == 2 and summary["counts"]["modules"] == 1)

    ifaces = server.process_message({"jsonrpc": "2.0", "id": 6, "method": "tools/call", "params": {"name": "v3_list_interfaces", "arguments": {}}})
    check("list-interfaces", ifaces["result"]["structuredContent"]["count"] == 2)

    cases = server.process_message({"jsonrpc": "2.0", "id": 7, "method": "tools/call", "params": {"name": "v3_list_cases", "arguments": {"status": "orchestrating"}}})
    check("list-cases-filter", cases["result"]["structuredContent"]["count"] == 1)

    one = server.process_message({"jsonrpc": "2.0", "id": 8, "method": "tools/call", "params": {"name": "v3_get_case", "arguments": {"case_id": "case-001"}}})
    check("get-case", one["result"]["structuredContent"]["case"]["id"] == "case-001")
    missing = server.process_message({"jsonrpc": "2.0", "id": 9, "method": "tools/call", "params": {"name": "v3_get_case", "arguments": {"case_id": "case-999"}}})
    check("get-case-missing-isError", missing["result"].get("isError") is True)

    create_args = {
        "requirement": "验证 alpha 后调用 beta",
        "title": "自检提案",
        "nodes": [
            {"interface": "alpha", "alias": "start", "delay_ms": 10},
            {"interface": "beta"},
        ],
        "edges": [{"from_alias": "start", "to_alias": "beta"}],
        "dataset_rows": [{"phone": "13800000000"}],
    }
    created = server.process_message({"jsonrpc": "2.0", "id": 10, "method": "tools/call", "params": {"name": "v3_create_case_proposal", "arguments": create_args}})
    create_payload = created["result"]["structuredContent"]
    posted = [c for c in calls if c[0] == "POST"]
    check("create-proposal-one-post", len(posted) == 1 and posted[0][1] == "/projects/1/v3/ai-mcp/proposals")
    posted_body = None
    # The fake transport does not expose bodies; rebuild via builder for structural assertions.
    posted_body = build_proposal_request(create_args, workspace, 1)
    pnodes = posted_body["proposed_case"]["orchestration"]["nodes"]
    check("op_name-resolved-alpha", pnodes[0]["interface_id"] == "if-alpha")
    check("op_name-resolved-beta", pnodes[1]["interface_id"] == "if-beta")
    check("alias-auto-generated", pnodes[1]["alias"] == "beta")
    pedges = posted_body["proposed_case"]["orchestration"]["edges"]
    check("edge-alias-to-node-id", pedges[0]["source"] == "n-start" and pedges[0]["target"] == "n-beta")
    check("coords-auto-generated", isinstance(pnodes[0]["x"], int) and isinstance(pnodes[1]["y"], int))
    check("rows-auto-generated", posted_body["proposed_case"]["dataset"]["rows"][0]["id"] == "row-1")
    check("dataset-static", posted_body["proposed_case"]["dataset"]["mode"] == "static")
    check("source-mcp", posted_body["source"] == "mcp")
    check("create-proposal-pending", create_payload["status"] == "pending" and create_payload["applied"] is False and create_payload["proposal_id"] == 1)

    calls_before = len(calls)
    bad = server.process_message({"jsonrpc": "2.0", "id": 11, "method": "tools/call", "params": {"name": "v3_create_case_proposal", "arguments": {"requirement": "x", "title": "坏接口", "nodes": [{"interface": "doesNotExist"}]}}})
    check("unknown-interface-isError", bad["result"].get("isError") is True and "未知接口" in bad["result"]["content"][0]["text"])
    check("unknown-interface-no-post", all(method == "GET" for method, _ in calls[calls_before:]))

    unknown_tool = server.process_message({"jsonrpc": "2.0", "id": 12, "method": "tools/call", "params": {"name": "v3_apply_proposal", "arguments": {}}})
    check("unknown-tool-jsonrpc-error", unknown_tool.get("error", {}).get("code") == -32602)
    unknown_method = server.process_message({"jsonrpc": "2.0", "id": 13, "method": "does/not/exist", "params": {}})
    check("unknown-method-jsonrpc-error", unknown_method.get("error", {}).get("code") == -32601)
    check("parse-error-handled-by-loop-not-here", True)

    listed_props = server.process_message({"jsonrpc": "2.0", "id": 14, "method": "tools/call", "params": {"name": "v3_list_proposals", "arguments": {"status": "pending"}}})
    check("list-proposals", listed_props["result"]["structuredContent"]["count"] == 1)
    got_prop = server.process_message({"jsonrpc": "2.0", "id": 15, "method": "tools/call", "params": {"name": "v3_get_proposal", "arguments": {"proposal_id": 1}}})
    check("get-proposal", got_prop["result"]["structuredContent"]["proposal"]["id"] == 1)

    check("never-called-approve-or-delete", all(("approve" not in path and "reject" not in path and "delete" not in path) for _, path in calls))
    check("all-tools-have-inputSchema", all(isinstance(t.get("inputSchema"), dict) and t["inputSchema"].get("type") == "object" for t in tools))
    return {"ok": True, "server": SERVER_NAME, "version": SERVER_VERSION, "checks": checks, "check_count": len(checks), "tools": names}


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)
    if args.self_test:
        try:
            summary = run_self_test()
        except Exception:
            log("self-test 失败：\n" + traceback.format_exc())
            return 1
        sys.stdout.write(json.dumps(summary, ensure_ascii=False, indent=2) + "\n")
        sys.stdout.flush()
        return 0
    try:
        config = load_config()
    except ConfigError as exc:
        if args.print_config:
            sys.stdout.write(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False, indent=2) + "\n")
        else:
            log("配置错误：" + str(exc))
        return 2
    if args.print_config:
        sys.stdout.write(json.dumps(build_config_payload(config), ensure_ascii=False, indent=2) + "\n")
        sys.stdout.flush()
        return 0
    if not config.token:
        log(
            "错误：环境变量 QA_TOKEN 未设置（必填）。请先登录 QA 平台 POST /api/v1/auth/login 获取 access_token，"
            "然后以 QA_TOKEN=<token> 重新启动本 MCP server（可用 --print-config 查看配置，--help 查看用法）。"
        )
        return 2
    server = McpServer(config)
    log(
        "MCP stdio server 已启动：api_base=" + config.api_base + " project_id=" + str(config.project_id)
        + " token=已配置（不输出明文）；仅 Proposal-Only 工具。"
    )
    try:
        return serve_stdio(server)
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    sys.exit(main())
