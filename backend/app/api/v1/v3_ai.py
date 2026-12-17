from __future__ import annotations

"""V3.1 AI-MCP safe collaboration APIs (proposal-only; human approval required).

Security model
--------------
* AI/MCP clients only get read-only tools plus "create a new case draft proposal".
  There is no MCP tool to approve, apply, reject, delete or update existing assets.
* Every proposal payload is re-validated and normalised on the server; client data is
  never trusted.  Only a small allow-list of case fields survives; interfaces must
  exist in the current workspace, the DAG must be acyclic and datasets are forced to
  static (dynamic SQL extraction is discarded).
* Proposals stay pending until an admin or the project owner approves them in
  the UI.  Approval re-reads the latest workspace, re-validates interface references,
  regenerates the case id on conflict and then appends exactly one new case plus a
  v3_case_events audit row.  Existing cases/interfaces/modules are never touched.
"""

import copy
import math
import re
import secrets
from collections import deque
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set, Tuple

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.response import ok
from app.core.security import get_current_user, require_roles
from app.models.entities import Project, User, V3AiProposal, V3CaseEvent, V3Workspace
from app.services.v3_seed import seed_v3_workspace

router = APIRouter(tags=["V3.1 AI-MCP Collaboration"])

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

EDITOR_ROLES = ("admin", "sdet", "tester")
PROPOSAL_STATUSES = ("pending", "applied", "rejected")
PROPOSAL_SOURCES = ("mcp", "ui_demo", "api")

MIN_NODES = 1
MAX_NODES = 30
MAX_EDGES = 300
MAX_ROWS = 20
MAX_ROW_FIELDS = 50
MAX_TAGS = 10
MAX_TAG_LENGTH = 24
MAX_TITLE_LENGTH = 120
MAX_PROPOSAL_TITLE_LENGTH = 120
MIN_PROPOSAL_TITLE_LENGTH = 2
MAX_REQUIREMENT_LENGTH = 4000
MAX_TEXT_LENGTH = 4000
MAX_RISK_NOTES_LENGTH = 2000
MAX_REVIEW_NOTE_LENGTH = 1000
MAX_ALIAS_LENGTH = 40
MAX_NODE_ID_LENGTH = 64
MAX_DELAY_MS = 60000
MAX_RETRY_COUNT = 10
MAX_RETRY_INTERVAL_MS = 60000
MAX_OVERRIDE_ENTRIES = 50
MAX_OVERRIDE_BODY_CHARS = 20000
MAX_ASSERTIONS = 50
MAX_EXTRACTORS = 20
MAX_JSON_DEPTH = 10
MAX_JSON_ITEMS = 100
MAX_JSON_STRING = 8000

ALIAS_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")
SAFE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.\-]{0,63}$")
CASE_ID_RE = re.compile(r"^case-ai-[0-9a-f]{8}$")
EXTRACTOR_NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_\-]{0,39}$")

ALLOWED_CASE_KEYS = {
    "title",
    "module_id",
    "priority",
    "tags",
    "description",
    "precondition",
    "steps",
    "expected",
    "orchestration",
    "dataset",
}
# Fields that are always generated/cleared by the server; a client value is ignored and recorded.
MANAGED_CASE_KEYS = {
    "id",
    "status",
    "needs_retest",
    "needs_retest_reason",
    "pass_sublabel",
    "created_by",
    "created_at",
    "updated_at",
    "last_run_id",
    "last_run_at",
    "last_run_mode",
    "last_run_status",
    "last_run_duration_ms",
}
ALLOWED_NODE_KEYS = {
    "id",
    "interface_id",
    "alias",
    "x",
    "y",
    "disabled",
    "overrides",
    "delay_ms",
    "retry_count",
    "retry_interval_ms",
    "expected_failure",
}
ALLOWED_ORCH_KEYS = {"nodes", "edges"}
ALLOWED_EDGE_KEYS = {"id", "source", "target"}
ALLOWED_OVERRIDE_KEYS = {"method", "path", "headers", "query", "body", "assertions", "extractors"}
ALLOWED_DATASET_KEYS = {"mode", "source_mode", "rows", "extraction"}
ALLOWED_ROW_KEYS = {"id", "label", "enabled", "values"}
ALLOWED_ASSERTION_KEYS = {"type", "operator", "expr", "expected", "sql", "column", "label"}
ALLOWED_EXTRACTOR_KEYS = {"name", "source", "expr"}
ALLOWED_METHODS = {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"}
ALLOWED_ASSERTION_TYPES = {"status_code", "response_time", "body_contains", "jsonpath", "sql"}
ALLOWED_OPERATORS = {"eq", "ne", "contains", "not_contains", "in", "gt", "gte", "lt", "lte", "exists", "not_null"}
ALLOWED_EXTRACTOR_SOURCES = {"json", "jsonpath", "header", "regex"}
ALLOWED_STATIC_SOURCE_MODES = {"manual", "db_static", "json", "csv"}
ALLOWED_PRIORITIES = ("P0", "P1", "P2")

DEFAULT_DEMO_REQUIREMENT = "校验会员订阅主链路的新增用例草案（离线演示）"
DEMO_RISK_NOTES = (
    "风险提示：基于现有用例副本，仅新增用例，不修改原用例与接口库；"
    "本提案由离线规则生成（非大模型），请人工逐项核对节点、连线、断言与数据行后再决定是否批准。"
)

# ---------------------------------------------------------------------------
# Safety / manifest contract
# ---------------------------------------------------------------------------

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
    "proposal_sources": list(PROPOSAL_SOURCES),
    "note": (
        "AI/MCP 没有审批、驳回、删除或修改既有资产的工具，只能读取工作区并提交 pending 的新用例提案；"
        "人工审批在 QA 平台「AI 协作（MCP）」页面由管理员或项目 owner 完成，批准后仅追加 1 条新用例。"
    ),
    "safety_notes": list(SAFETY_NOTES),
}

AI_MCP_GUARDRAILS: List[str] = [
    "Proposal-Only：MCP 工具仅包含 4 个只读工具、1 个创建 pending 新用例提案工具与 2 个提案只读工具；没有 apply/approve/reject/delete/update 工具。",
    "人工审批：提案创建后保持 pending，不会自动应用；仅 admin 或项目 owner 可在 QA 平台 UI 中人工批准或驳回，审批动作不在 MCP 工具集中。",
    "仅追加：批准时只 append 1 条新用例（case-ai-<8位hex>），不修改、不覆盖、不删除任何既有用例、接口、模块或运行记录。",
    "服务端强校验（不信任客户端）：接口引用必须存在于当前 workspace；节点 1–30；alias 匹配 ^[A-Za-z][A-Za-z0-9_]*$ 且唯一；边引用有效节点、无自环、Kahn 无环；module_id 必须存在或为空。",
    "禁止动态提取：dataset.mode 强制 static，丢弃 extraction（SQL/field_map），数据行最多 20 行，行值仅允许字符串/数字/布尔/null；未知与危险字段丢弃并写入 validation。",
    "服务端生成受控字段：id=case-ai-<8位hex>（冲突重试）、status=not_started、needs_retest=false、pass_sublabel 清空、last_run_* 清空、created_by=提案人、时间戳=服务端时间。",
    "审批时重新读取最新工作区与接口并重新校验；若用例 ID 冲突重新生成；接口已失效则 409 拒绝且不改工作区；重复审批 409。",
    "审计：记录提案人、需求、风险、审批人、时间、applied_case_id、before_snapshot（case_ids / 接口数 / workspace_updated_at）；不保存敏感信息。",
]

AI_MCP_LIMITS: Dict[str, Any] = {
    "min_nodes": MIN_NODES,
    "max_nodes": MAX_NODES,
    "max_edges": MAX_EDGES,
    "max_rows": MAX_ROWS,
    "max_row_fields": MAX_ROW_FIELDS,
    "max_tags": MAX_TAGS,
    "max_tag_length": MAX_TAG_LENGTH,
    "min_proposal_title_length": MIN_PROPOSAL_TITLE_LENGTH,
    "max_proposal_title_length": MAX_PROPOSAL_TITLE_LENGTH,
    "max_title_length": MAX_TITLE_LENGTH,
    "max_requirement_length": MAX_REQUIREMENT_LENGTH,
    "max_text_length": MAX_TEXT_LENGTH,
    "max_risk_notes_length": MAX_RISK_NOTES_LENGTH,
    "max_review_note_length": MAX_REVIEW_NOTE_LENGTH,
    "max_alias_length": MAX_ALIAS_LENGTH,
    "max_delay_ms": MAX_DELAY_MS,
    "max_retry_count": MAX_RETRY_COUNT,
    "max_retry_interval_ms": MAX_RETRY_INTERVAL_MS,
    "max_overrides_body_chars": MAX_OVERRIDE_BODY_CHARS,
    "max_assertions": MAX_ASSERTIONS,
    "max_extractors": MAX_EXTRACTORS,
    "alias_pattern": ALIAS_RE.pattern,
    "allowed_priorities": list(ALLOWED_PRIORITIES),
    "default_priority": "P1",
    "allowed_dataset_modes": ["static"],
    "allowed_sources": list(PROPOSAL_SOURCES),
    "allowed_statuses": list(PROPOSAL_STATUSES),
    "max_override_keys": [
        "method",
        "path",
        "headers",
        "query",
        "body",
        "assertions",
        "extractors",
    ],
}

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
        "delay_ms": {"type": "integer", "minimum": 0, "maximum": MAX_DELAY_MS, "description": "可选：节点执行前延时毫秒数。"},
        "retry_count": {"type": "integer", "minimum": 0, "maximum": MAX_RETRY_COUNT, "description": "可选：失败重试次数。"},
        "retry_interval_ms": {"type": "integer", "minimum": 0, "maximum": MAX_RETRY_INTERVAL_MS, "description": "可选：重试间隔毫秒数。"},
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

AI_MCP_INPUT_SCHEMAS: Dict[str, Dict[str, Any]] = {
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
            "requirement": {"type": "string", "minLength": 1, "maxLength": MAX_REQUIREMENT_LENGTH, "description": "用户需求原文（必填）。"},
            "title": {"type": "string", "minLength": 2, "maxLength": MAX_PROPOSAL_TITLE_LENGTH, "description": "提案标题（必填，2..120 字符），同时作为新用例默认标题。"},
            "module_id": {"type": "string", "description": "可选：当前 workspace 已存在的模块 ID；省略则 module_id 为空。"},
            "case_title": {"type": "string", "maxLength": MAX_TITLE_LENGTH, "description": "可选：新用例标题；省略时使用 title。"},
            "description": {"type": "string", "maxLength": MAX_TEXT_LENGTH, "description": "可选：新用例描述。"},
            "priority": {"type": "string", "enum": list(ALLOWED_PRIORITIES), "description": "可选：P0 / P1 / P2，非法值回退 P1。"},
            "tags": {"type": "array", "items": {"type": "string"}, "maxItems": MAX_TAGS, "description": "可选：最多 10 个标签，每个最长 24 字符。"},
            "precondition": {"type": "string", "maxLength": MAX_TEXT_LENGTH, "description": "可选：前置条件说明。"},
            "steps": {"type": "string", "maxLength": MAX_TEXT_LENGTH, "description": "可选：人工执行步骤说明。"},
            "expected": {"type": "string", "maxLength": MAX_TEXT_LENGTH, "description": "可选：预期结果说明。"},
            "nodes": {
                "type": "array",
                "minItems": MIN_NODES,
                "maxItems": MAX_NODES,
                "items": _NODE_ITEM_SCHEMA,
                "description": "编排节点（1..30）。interface 为接口 op_name，由 MCP 解析为 interface_id。",
            },
            "edges": {
                "type": "array",
                "maxItems": MAX_EDGES,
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
                "maxItems": MAX_ROWS,
                "items": {"type": "object", "description": "一行数据：可直接传 values 映射（如 {\"phone\": \"138...\"}），或传 {label?, enabled?, values:{...}}。"},
                "description": "可选：静态数据行（最多 20 行）；值仅允许字符串/数字/布尔/null；省略时自动生成 1 行空数据。",
            },
            "base_case_id": {"type": "string", "description": "可选：参考/基于的既有用例 ID（仅记录，不会修改该用例）。"},
            "risk_notes": {"type": "string", "maxLength": MAX_RISK_NOTES_LENGTH, "description": "可选：风险说明与人工审阅提示。"},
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

AI_MCP_TOOL_DEFS: List[Dict[str, Any]] = [
    {
        "name": "v3_get_workspace_summary",
        "description": "只读：获取当前项目 V3 工作区总体摘要（cases / interfaces / modules 的计数与精简列表），用于提交提案前了解既有资产。不会修改任何数据。",
        "read_only": True,
        "destructive": False,
        "inputSchema": AI_MCP_INPUT_SCHEMAS["v3_get_workspace_summary"],
    },
    {
        "name": "v3_list_interfaces",
        "description": "只读：列出当前工作区接口库（id、op_name、method、path、参数、断言、提取器摘要），用于选择接口与编写节点 overrides。不会修改任何数据。",
        "read_only": True,
        "destructive": False,
        "inputSchema": AI_MCP_INPUT_SCHEMAS["v3_list_interfaces"],
    },
    {
        "name": "v3_list_cases",
        "description": "只读：列出当前工作区用例及状态、标签、节点数、数据行数等摘要，可按 status / module_id / keyword 过滤。不会修改任何数据。",
        "read_only": True,
        "destructive": False,
        "inputSchema": AI_MCP_INPUT_SCHEMAS["v3_list_cases"],
    },
    {
        "name": "v3_get_case",
        "description": "只读：按 case_id 获取单个用例的完整定义（编排节点、连线、数据集、状态），可用于参考或作为提案基础。不会修改任何数据。",
        "read_only": True,
        "destructive": False,
        "inputSchema": AI_MCP_INPUT_SCHEMAS["v3_get_case"],
    },
    {
        "name": "v3_create_case_proposal",
        "description": "仅提交一条 pending 的新用例提案（Proposal-Only，不会应用）：根据需求、节点（op_name 或 interface_id 引用既有接口）与静态数据行生成新用例草案并写入 v3_ai_proposals，等待管理员/项目 owner 在 UI 人工审批。不修改任何既有用例/接口，不调用审批/驳回/删除；未知接口、环、重复别名、非法数据会被拒绝或清洗。",
        "read_only": False,
        "destructive": False,
        "inputSchema": AI_MCP_INPUT_SCHEMAS["v3_create_case_proposal"],
    },
    {
        "name": "v3_list_proposals",
        "description": "只读：列出当前项目的 AI 提案（id、标题、状态、来源、提案人、审查信息等），可按 status 过滤；不包含审批/删除操作。",
        "read_only": True,
        "destructive": False,
        "inputSchema": AI_MCP_INPUT_SCHEMAS["v3_list_proposals"],
    },
    {
        "name": "v3_get_proposal",
        "description": "只读：按 proposal_id 获取 AI 提案完整内容（proposed_case、validation、审批信息、before_snapshot 等）。",
        "read_only": True,
        "destructive": False,
        "inputSchema": AI_MCP_INPUT_SCHEMAS["v3_get_proposal"],
    },
]


def _build_manifest(project_id: int) -> Dict[str, Any]:
    return {
        "project_id": project_id,
        "protocol": "mcp-stdio-jsonrpc",
        "server_script": "backend/scripts/v3_mcp_server.py",
        "api_base": "/api/v1",
        "transport": "stdio",
        "server": {
            "command": "python",
            "args": ["backend/scripts/v3_mcp_server.py"],
            "transport": "stdio",
            "protocol_versions": ["2025-03-26", "2024-11-05"],
            "env": {
                "QA_API_BASE": "http://127.0.0.1:8000/api/v1",
                "QA_TOKEN": "<登录 /api/v1/auth/login 获取的 access_token>",
                "QA_PROJECT_ID": str(project_id),
            },
            "print_config_command": "python backend/scripts/v3_mcp_server.py --print-config",
            "help_command": "python backend/scripts/v3_mcp_server.py --help",
        },
        "safety": copy.deepcopy(SAFETY),
        "safety_notes": list(SAFETY_NOTES),
        "guardrails": list(AI_MCP_GUARDRAILS),
        "approval": {
            "performed_in": "ui",
            "page": "/ai-mcp",
            "mcp_can_approve": False,
            "allowed_reviewers": ["admin", "project_owner"],
            "note": "人工审批在 QA 平台「AI 协作（MCP）」页面完成；MCP 工具集中没有 apply/approve/reject/delete/update 工具，审批/驳回只能由 admin 或项目 owner 通过 UI（或管理员 API）执行。",
            "api": {
                "approve": "POST /api/v1/projects/{project_id}/v3/ai-mcp/proposals/{proposal_id}/approve",
                "reject": "POST /api/v1/projects/{project_id}/v3/ai-mcp/proposals/{proposal_id}/reject",
            },
        },
        "limits": copy.deepcopy(AI_MCP_LIMITS),
        "forbidden_mcp_actions": ["apply", "approve", "reject", "delete", "update", "modify_existing", "run"],
        "tools": copy.deepcopy(AI_MCP_TOOL_DEFS),
    }


# ---------------------------------------------------------------------------
# Request models (manual validation -> friendly 400 / 403 / 409 errors)
# ---------------------------------------------------------------------------


class ProposalCreateRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    title: Any = None
    requirement: Any = ""
    proposed_case: Any = None
    base_case_id: Any = None
    risk_notes: Any = ""
    source: Any = "mcp"


class DemoProposalRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    requirement: Any = None
    base_case_id: Any = None
    title: Any = None


class ReviewActionRequest(BaseModel):
    """Optional review note; accepts the field names used by the UI (note / reason / review_note)."""

    model_config = ConfigDict(extra="ignore")

    note: Any = None
    reason: Any = None
    review_note: Any = None


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(dt: Optional[datetime]) -> Optional[str]:
    return dt.isoformat() if dt else None


def _display_key(key: Any) -> str:
    text = str(key)
    text = "".join(ch if (ord(ch) >= 32 and ord(ch) < 127) or ord(ch) >= 160 else "?" for ch in text)
    return text[:40] + ("..." if len(text) > 40 else "")


_DANGEROUS_KEY_NAMES = {
    "__proto__",
    "prototype",
    "constructor",
    "__class__",
    "__dict__",
    "__globals__",
    "__builtins__",
    "__import__",
    "__subclasses__",
    "__init__",
    "__reduce__",
    "__getattribute__",
    "__definegetter__",
    "__definesetter__",
}
_DANGEROUS_KEYS_LOWER = {k.lower() for k in _DANGEROUS_KEY_NAMES}


def _is_dangerous_key(key: Any) -> bool:
    if not isinstance(key, str):
        return True
    k = key.strip()
    if not k or len(k) > 100:
        return True
    if any(ord(ch) < 32 for ch in k):
        return True
    low = k.lower()
    if low in _DANGEROUS_KEYS_LOWER:
        return True
    if k.startswith("__") and k.endswith("__"):
        return True
    if k.startswith("$"):
        # NoSQL style operator keys ($where / $function / ...) are never legitimate data keys here.
        return True
    return False


class _ValidationLog:
    """Collects transparent validation output stored with the proposal."""

    def __init__(self) -> None:
        self.warnings: List[str] = []
        self.dropped_fields: List[str] = []
        self.normalizations: List[str] = []
        self.unknown_count = 0

    def warn(self, message: str) -> None:
        if message not in self.warnings:
            self.warnings.append(message)

    def drop(self, path: str, *, unknown: bool = False) -> None:
        if path not in self.dropped_fields:
            self.dropped_fields.append(path)
        if unknown:
            self.unknown_count += 1

    def normalize(self, message: str) -> None:
        if message not in self.normalizations:
            self.normalizations.append(message)

    def summary(self) -> Dict[str, Any]:
        warnings = list(self.warnings)
        if self.unknown_count:
            warnings.append(f"已忽略 {self.unknown_count} 个未知或危险字段（详见 dropped_fields）")
        return {
            "ok": True,
            "warnings": warnings,
            "dropped_fields": list(self.dropped_fields),
            "normalizations": list(self.normalizations),
        }


def _display_value(value: Any) -> str:
    text = str(value)
    return text if len(text) <= 60 else text[:57] + "..."


def _safe_json(value: Any) -> str:
    import json

    try:
        return json.dumps(value, ensure_ascii=False, separators=(",", ":"), default=str)
    except Exception:
        return str(value)


# ---------------------------------------------------------------------------
# Field cleaners
# ---------------------------------------------------------------------------


def _validate_title(value: Any, field: str, min_len: int, max_len: int) -> str:
    if not isinstance(value, str):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"{field} 必填且必须为字符串（{min_len}..{max_len} 字符）",
        )
    text = value.strip()
    if len(text) < min_len or len(text) > max_len:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"{field} 长度需在 {min_len}..{max_len} 字符之间（当前 {len(text)} 字符）",
        )
    return text


def _clean_requirement(value: Any) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        raise HTTPException(status_code=400, detail="requirement 必须为字符串（长度不超过 4000 字符）")
    text = value.strip()
    if len(text) > MAX_REQUIREMENT_LENGTH:
        raise HTTPException(
            status_code=400,
            detail=f"requirement 长度不能超过 {MAX_REQUIREMENT_LENGTH} 字符（当前 {len(text)} 字符）",
        )
    return text


def _clean_risk_notes(value: Any, warnings: List[str]) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        raise HTTPException(status_code=400, detail="risk_notes 必须为字符串")
    text = value.strip()
    if len(text) > MAX_RISK_NOTES_LENGTH:
        text = text[:MAX_RISK_NOTES_LENGTH]
        warnings.append(f"risk_notes 超过 {MAX_RISK_NOTES_LENGTH} 字符，已截断")
    return text


def _clean_source(value: Any, *, default: str = "mcp") -> str:
    if value is None or (isinstance(value, str) and not value.strip()):
        return default
    if not isinstance(value, str):
        raise HTTPException(status_code=400, detail="source 仅支持 mcp / ui_demo / api")
    src = value.strip().lower()
    if src not in PROPOSAL_SOURCES:
        raise HTTPException(status_code=400, detail=f"source 仅支持 mcp / ui_demo / api（当前：{_display_value(value)}）")
    return src


def _clean_base_case_id(value: Any, workspace: Dict[str, Any]) -> Optional[str]:
    if value is None:
        return None
    if not isinstance(value, str):
        raise HTTPException(status_code=400, detail="base_case_id 必须为字符串")
    bid = value.strip()
    if not bid:
        return None
    case_ids = [str(c.get("id")) for c in (workspace.get("cases") or []) if isinstance(c, dict) and c.get("id") is not None]
    if bid not in case_ids:
        raise HTTPException(status_code=400, detail=f"base_case_id 不存在：{bid}")
    return bid


def _review_note_from_body(body: Optional[ReviewActionRequest], prefer: Tuple[str, ...]) -> str:
    if body is None:
        return ""
    for name in prefer:
        value = getattr(body, name, None)
        if isinstance(value, str) and value.strip():
            return value.strip()[:MAX_REVIEW_NOTE_LENGTH]
    return ""


# ---------------------------------------------------------------------------
# JSON / override sanitisation
# ---------------------------------------------------------------------------


def _sanitize_json_value(
    value: Any,
    path: str,
    log: _ValidationLog,
    *,
    depth: int = 0,
    max_depth: int = MAX_JSON_DEPTH,
    max_items: int = MAX_JSON_ITEMS,
    max_string: int = MAX_JSON_STRING,
) -> Any:
    if depth > max_depth:
        log.drop(path, unknown=True)
        log.warn(f"{path} 嵌套层级超过 {max_depth}，已丢弃该分支")
        return None
    if value is None or isinstance(value, bool) or isinstance(value, int):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise HTTPException(status_code=400, detail=f"{path} 含非法数字（NaN/Infinity）")
        return value
    if isinstance(value, str):
        if len(value) > max_string:
            log.warn(f"{path} 文本超过 {max_string} 字符，已截断")
            log.normalize(f"{path} 已截断至 {max_string} 字符")
            return value[:max_string]
        return value
    if isinstance(value, list):
        out: List[Any] = []
        if len(value) > max_items:
            log.warn(f"{path} 数组超过 {max_items} 项，超出部分已丢弃")
            log.normalize(f"{path} 已截断至 {max_items} 项")
            for i in range(max_items, len(value)):
                log.drop(f"{path}[{i}]", unknown=True)
        for i, item in enumerate(value[:max_items]):
            out.append(
                _sanitize_json_value(
                    item,
                    f"{path}[{i}]",
                    log,
                    depth=depth + 1,
                    max_depth=max_depth,
                    max_items=max_items,
                    max_string=max_string,
                )
            )
        return out
    if isinstance(value, dict):
        out_map: Dict[str, Any] = {}
        for k, v in value.items():
            if _is_dangerous_key(k):
                log.drop(f"{path}.{_display_key(k)}", unknown=True)
                continue
            key = k.strip()
            out_map[key] = _sanitize_json_value(
                v,
                f"{path}.{_display_key(key)}",
                log,
                depth=depth + 1,
                max_depth=max_depth,
                max_items=max_items,
                max_string=max_string,
            )
        return out_map
    log.drop(path, unknown=True)
    return None


def _normalize_str_map(raw: Any, path: str, log: _ValidationLog) -> Dict[str, str]:
    if not isinstance(raw, dict):
        log.drop(path, unknown=True)
        log.warn(f"{path} 必须为对象，已忽略")
        return {}
    out: Dict[str, str] = {}
    for k, v in raw.items():
        if not isinstance(k, str) or not k.strip() or _is_dangerous_key(k):
            log.drop(f"{path}.{_display_key(k)}", unknown=True)
            continue
        key = k.strip()
        if key in out:
            continue
        if len(out) >= MAX_OVERRIDE_ENTRIES:
            log.drop(f"{path}.{_display_key(key)}")
            log.warn(f"{path} 条目超过 {MAX_OVERRIDE_ENTRIES} 个，超出部分已丢弃")
            continue
        if isinstance(v, bool):
            out[key] = "true" if v else "false"
        elif v is None:
            out[key] = ""
        elif isinstance(v, (int, float)):
            if isinstance(v, float) and not math.isfinite(v):
                raise HTTPException(status_code=400, detail=f"{path}.{_display_key(key)} 含非法数字")
            out[key] = str(v)
        elif isinstance(v, str):
            if len(v) > 2000:
                log.warn(f"{path}.{_display_key(key)} 超过 2000 字符，已截断")
                log.normalize(f"{path}.{_display_key(key)} 已截断至 2000 字符")
                v = v[:2000]
            out[key] = v
        else:
            log.drop(f"{path}.{_display_key(key)}", unknown=True)
            log.warn(f"{path}.{_display_key(key)} 仅允许标量值，已丢弃")
    return out


def _normalize_assertions(raw: Any, path: str, log: _ValidationLog) -> List[Dict[str, Any]]:
    if raw is None:
        return []
    if not isinstance(raw, list):
        log.drop(path, unknown=True)
        log.warn(f"{path} 必须为数组，已忽略")
        return []
    if len(raw) > MAX_ASSERTIONS:
        log.warn(f"{path} 断言超过 {MAX_ASSERTIONS} 条，超出部分已丢弃")
        for i in range(MAX_ASSERTIONS, len(raw)):
            log.drop(f"{path}[{i}]", unknown=True)
    out: List[Dict[str, Any]] = []
    for idx, item in enumerate(raw[:MAX_ASSERTIONS]):
        p = f"{path}[{idx}]"
        if not isinstance(item, dict):
            log.drop(p, unknown=True)
            log.warn(f"{p} 必须为对象，已丢弃该断言")
            continue
        for k in item.keys():
            if k not in ALLOWED_ASSERTION_KEYS:
                log.drop(f"{p}.{_display_key(k)}", unknown=True)
        raw_type = item.get("type", "status_code")
        if not isinstance(raw_type, str) or raw_type.strip().lower() not in ALLOWED_ASSERTION_TYPES:
            log.drop(p)
            log.warn(f"{p}.type 不受支持（{_display_value(raw_type)}），已丢弃该断言")
            continue
        a_type = raw_type.strip().lower()
        raw_op = item.get("operator", "eq")
        if not isinstance(raw_op, str) or raw_op.strip().lower() not in ALLOWED_OPERATORS:
            log.drop(f"{p}.operator")
            log.warn(f"{p}.operator 不受支持（{_display_value(raw_op)}），已丢弃该断言")
            continue
        operator = raw_op.strip().lower()
        raw_expr = item.get("expr", "")
        if raw_expr is None:
            raw_expr = ""
        if not isinstance(raw_expr, str):
            log.drop(f"{p}.expr", unknown=True)
            log.warn(f"{p}.expr 必须为字符串，已置空")
            raw_expr = ""
        expr = raw_expr[:500]
        if len(raw_expr) > 500:
            log.warn(f"{p}.expr 超过 500 字符，已截断")
        rule: Dict[str, Any] = {"type": a_type, "operator": operator, "expr": expr, "expected": None}
        if "expected" in item:
            expected = _sanitize_json_value(item["expected"], f"{p}.expected", log, max_depth=6, max_items=50, max_string=2000)
            if len(_safe_json(expected)) > 4000:
                raise HTTPException(status_code=400, detail=f"{p}.expected 过大（序列化后超过 4000 字符）")
            rule["expected"] = expected
        raw_label = item.get("label", "")
        if raw_label is not None and not isinstance(raw_label, str):
            log.drop(f"{p}.label", unknown=True)
            raw_label = ""
        label = (raw_label or "").strip()[:100]
        if label:
            rule["label"] = label
        if a_type == "sql":
            sql = item.get("sql", "")
            if not isinstance(sql, str) or not sql.strip():
                log.drop(p)
                log.warn(f"{p} 为 SQL 断言但缺少 sql，已丢弃该断言")
                continue
            if len(sql) > 1000:
                raise HTTPException(status_code=400, detail=f"{p}.sql 长度不能超过 1000 字符")
            rule["sql"] = sql
            raw_col = item.get("column")
            if isinstance(raw_col, str) and raw_col.strip():
                rule["column"] = raw_col.strip()[:100]
            elif raw_col not in (None, ""):
                log.drop(f"{p}.column", unknown=True)
        else:
            for k in ("sql", "column"):
                if k in item:
                    log.drop(f"{p}.{k}", unknown=True)
        out.append(rule)
    return out


def _normalize_extractors(raw: Any, path: str, log: _ValidationLog) -> List[Dict[str, Any]]:
    if raw is None:
        return []
    if not isinstance(raw, list):
        log.drop(path, unknown=True)
        log.warn(f"{path} 必须为数组，已忽略")
        return []
    if len(raw) > MAX_EXTRACTORS:
        log.warn(f"{path} 提取器超过 {MAX_EXTRACTORS} 个，超出部分已丢弃")
        for i in range(MAX_EXTRACTORS, len(raw)):
            log.drop(f"{path}[{i}]", unknown=True)
    out: List[Dict[str, Any]] = []
    for idx, item in enumerate(raw[:MAX_EXTRACTORS]):
        p = f"{path}[{idx}]"
        if not isinstance(item, dict):
            log.drop(p, unknown=True)
            log.warn(f"{p} 必须为对象，已丢弃该提取器")
            continue
        for k in item.keys():
            if k not in ALLOWED_EXTRACTOR_KEYS:
                log.drop(f"{p}.{_display_key(k)}", unknown=True)
        name = item.get("name")
        if not isinstance(name, str) or not EXTRACTOR_NAME_RE.match(name.strip()):
            log.drop(p)
            log.warn(f"{p}.name 非法（仅允许字母/数字/下划线/连字符且以字母或下划线开头），已丢弃该提取器")
            continue
        source = item.get("source", "json")
        if not isinstance(source, str) or source.strip().lower() not in ALLOWED_EXTRACTOR_SOURCES:
            log.drop(f"{p}.source")
            log.warn(f"{p}.source 不受支持（{_display_value(source)}），已丢弃该提取器")
            continue
        expr = item.get("expr", "")
        if expr is None:
            expr = ""
        if not isinstance(expr, str):
            log.drop(f"{p}.expr", unknown=True)
            log.warn(f"{p}.expr 必须为字符串，已置空")
            expr = ""
        if len(expr) > 500:
            log.warn(f"{p}.expr 超过 500 字符，已截断")
            expr = expr[:500]
        out.append({"name": name.strip(), "source": source.strip().lower(), "expr": expr})
    return out


def _normalize_overrides(raw: Any, path: str, log: _ValidationLog) -> Dict[str, Any]:
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        log.drop(path, unknown=True)
        log.warn(f"{path} 必须为对象，已忽略")
        return {}
    for k in raw.keys():
        if k not in ALLOWED_OVERRIDE_KEYS:
            log.drop(f"{path}.{_display_key(k)}", unknown=True)
    out: Dict[str, Any] = {}
    if "method" in raw:
        m = raw.get("method")
        if isinstance(m, str) and m.strip().upper() in ALLOWED_METHODS:
            out["method"] = m.strip().upper()
        else:
            log.drop(f"{path}.method")
            log.warn(f"{path}.method 不受支持（{_display_value(m)}），已丢弃")
    if "path" in raw:
        p = raw.get("path")
        if isinstance(p, str):
            if len(p) > 1000:
                log.warn(f"{path}.path 超过 1000 字符，已截断")
                p = p[:1000]
            out["path"] = p
        else:
            log.drop(f"{path}.path", unknown=True)
            log.warn(f"{path}.path 必须为字符串，已丢弃")
    for key in ("headers", "query"):
        if key in raw:
            if isinstance(raw.get(key), dict):
                out[key] = _normalize_str_map(raw.get(key), f"{path}.{key}", log)
            else:
                log.drop(f"{path}.{key}", unknown=True)
                log.warn(f"{path}.{key} 必须为对象，已忽略")
    if "body" in raw:
        body = _sanitize_json_value(raw.get("body"), f"{path}.body", log)
        if len(_safe_json(body)) > MAX_OVERRIDE_BODY_CHARS:
            raise HTTPException(status_code=400, detail=f"{path}.body 过大（序列化后超过 {MAX_OVERRIDE_BODY_CHARS} 字符）")
        out["body"] = body
    if "assertions" in raw:
        out["assertions"] = _normalize_assertions(raw.get("assertions"), f"{path}.assertions", log)
    if "extractors" in raw:
        out["extractors"] = _normalize_extractors(raw.get("extractors"), f"{path}.extractors", log)
    return out


# ---------------------------------------------------------------------------
# Case normalisation (single source of truth for create + approve)
# ---------------------------------------------------------------------------


def _clamp_int_field(
    raw_val: Any,
    default: int,
    lo: int,
    hi: int,
    path: str,
    label: str,
    log: _ValidationLog,
) -> int:
    if raw_val is None:
        return default
    if isinstance(raw_val, bool) or not isinstance(raw_val, (int, float)) or (isinstance(raw_val, float) and not math.isfinite(raw_val)):
        log.drop(path)
        log.warn(f"{label} 非法，已使用默认值 {default}")
        return default
    ival = int(raw_val)
    if ival < lo or ival > hi:
        clamped = max(lo, min(hi, ival))
        log.warn(f"{label} 超出范围 [{lo}, {hi}]，已调整为 {clamped}")
        log.normalize(f"{label} 由 {ival} 调整为 {clamped}")
        return clamped
    return ival


def _bool_field(raw_val: Any, default: bool, path: str, label: str, log: _ValidationLog) -> bool:
    if raw_val is None:
        return default
    if isinstance(raw_val, bool):
        return raw_val
    log.drop(path)
    log.warn(f"{label} 必须为布尔值，已使用默认值 {str(default).lower()}")
    return default


def _normalize_rows(raw_rows: Any, case_id: str, log: _ValidationLog) -> List[Dict[str, Any]]:
    if raw_rows is None:
        return []
    if not isinstance(raw_rows, list):
        raise HTTPException(status_code=400, detail="dataset.rows 必须为数组")
    if len(raw_rows) > MAX_ROWS:
        raise HTTPException(
            status_code=400,
            detail=f"数据行最多 {MAX_ROWS} 行（当前 {len(raw_rows)} 行），请拆分提案",
        )
    used_ids: Set[str] = set()
    out: List[Dict[str, Any]] = []
    for idx, raw in enumerate(raw_rows):
        prefix = f"dataset.rows[{idx}]"
        if not isinstance(raw, dict):
            raise HTTPException(status_code=400, detail=f"{prefix} 必须为对象")
        for k in raw.keys():
            if k not in ALLOWED_ROW_KEYS:
                log.drop(f"{prefix}.{_display_key(k)}", unknown=True)
        raw_values = raw.get("values")
        if raw_values is None:
            raw_values = {}
        if not isinstance(raw_values, dict):
            raise HTTPException(status_code=400, detail=f"{prefix}.values 必须为对象")
        if len(raw_values) > MAX_ROW_FIELDS:
            raise HTTPException(status_code=400, detail=f"{prefix}.values 字段数不能超过 {MAX_ROW_FIELDS} 个（当前 {len(raw_values)} 个）")
        values: Dict[str, Any] = {}
        for k, v in raw_values.items():
            if not isinstance(k, str) or not k.strip() or _is_dangerous_key(k):
                log.drop(f"{prefix}.values.{_display_key(k)}", unknown=True)
                log.warn(f"{prefix}.values 存在危险或非法字段名，已丢弃")
                continue
            key = k.strip()
            if len(key) > 64:
                log.drop(f"{prefix}.values.{_display_key(key)}", unknown=True)
                log.warn(f"{prefix}.values 字段名超过 64 字符，已丢弃")
                continue
            if isinstance(v, bool) or v is None:
                values[key] = v
            elif isinstance(v, int):
                values[key] = v
            elif isinstance(v, float):
                if not math.isfinite(v):
                    raise HTTPException(status_code=400, detail=f"{prefix}.values.{key} 含非法数字（NaN/Infinity）")
                values[key] = v
            elif isinstance(v, str):
                if len(v) > 2000:
                    log.warn(f"{prefix}.values.{key} 超过 2000 字符，已截断")
                    log.normalize(f"{prefix}.values.{key} 已截断至 2000 字符")
                    v = v[:2000]
                values[key] = v
            else:
                raise HTTPException(
                    status_code=400,
                    detail=f"{prefix}.values.{key} 仅允许标量（字符串/数字/布尔/null），不支持嵌套对象或数组",
                )
        raw_label = raw.get("label")
        if raw_label is None or (isinstance(raw_label, str) and not raw_label.strip()):
            label = f"第 {idx + 1} 组"
        elif isinstance(raw_label, str):
            label = raw_label.strip()[:80]
        else:
            log.drop(f"{prefix}.label", unknown=True)
            log.warn(f"{prefix}.label 必须为字符串，已使用默认标签")
            label = f"第 {idx + 1} 组"
        enabled = raw.get("enabled", True)
        if not isinstance(enabled, bool):
            if enabled is not None:
                log.drop(f"{prefix}.enabled")
                log.warn(f"{prefix}.enabled 必须为布尔值，已使用默认 true")
            enabled = True
        raw_id = raw.get("id")
        row_id = raw_id.strip() if isinstance(raw_id, str) else ""
        if not row_id or not SAFE_ID_RE.match(row_id) or row_id in used_ids:
            base = f"{case_id}-row-{idx + 1}"
            new_id = base
            suffix = 1
            while new_id in used_ids:
                suffix += 1
                new_id = f"{base}-{suffix}"
            if raw_id:
                log.normalize(f"{prefix}.id 非法或冲突，已重新生成：{new_id}")
            row_id = new_id
        used_ids.add(row_id)
        out.append({"id": row_id, "label": label, "enabled": enabled, "values": values})
    return out


def _normalize_dataset(raw_ds: Any, case_id: str, log: _ValidationLog) -> Dict[str, Any]:
    if raw_ds is None:
        raw_ds = {}
    if not isinstance(raw_ds, dict):
        raise HTTPException(status_code=400, detail="dataset 必须为对象")
    for k in raw_ds.keys():
        if k not in ALLOWED_DATASET_KEYS:
            log.drop(f"dataset.{_display_key(k)}", unknown=True)

    raw_mode = raw_ds.get("mode")
    if raw_mode is not None and not (isinstance(raw_mode, str) and raw_mode.strip().lower() == "static"):
        log.drop("dataset.mode")
        log.warn("已禁用动态提取：dataset.mode 已强制为 static（原值：" + _display_value(raw_mode) + "）")
    raw_source = raw_ds.get("source_mode")
    if raw_source is None or (isinstance(raw_source, str) and not raw_source.strip()):
        source_mode = "manual"
    elif isinstance(raw_source, str) and raw_source.strip().lower() in ALLOWED_STATIC_SOURCE_MODES:
        source_mode = raw_source.strip().lower()
    else:
        source_mode = "manual"
        log.drop("dataset.source_mode")
        log.warn(
            "静态数据模式下 source_mode 仅支持 manual / db_static / json / csv，已回退为 manual（原值："
            + _display_value(raw_source)
            + "）"
        )

    raw_extraction = raw_ds.get("extraction")
    if raw_extraction is not None:
        has_content = False
        if isinstance(raw_extraction, dict):
            for ek, ev in raw_extraction.items():
                if ek not in ("sql", "field_map") or ev:
                    has_content = True
                    break
        else:
            has_content = True
        if has_content:
            log.drop("dataset.extraction")
            log.warn("已丢弃 dataset.extraction（禁止运行时 SQL / 字段映射动态提取）")

    rows = _normalize_rows(raw_ds.get("rows"), case_id, log)
    return {
        "mode": "static",
        "source_mode": source_mode,
        "rows": rows,
        "extraction": {"sql": "", "field_map": {}},
    }


def _normalize_orchestration(
    raw_orch: Any,
    workspace: Dict[str, Any],
    case_id: str,
    log: _ValidationLog,
) -> Dict[str, Any]:
    if raw_orch is None:
        raw_orch = {}
    if not isinstance(raw_orch, dict):
        raise HTTPException(status_code=400, detail="orchestration 必须为对象")
    for k in raw_orch.keys():
        if k not in ALLOWED_ORCH_KEYS:
            log.drop(f"orchestration.{_display_key(k)}", unknown=True)

    interfaces = workspace.get("interfaces") or []
    iface_by_id: Dict[str, Dict[str, Any]] = {}
    iface_ops: Dict[str, str] = {}
    for iface in interfaces:
        if isinstance(iface, dict) and iface.get("id") is not None:
            iid = str(iface.get("id"))
            iface_by_id[iid] = iface
            if iface.get("op_name") is not None:
                iface_ops[str(iface.get("op_name"))] = iid

    raw_nodes = raw_orch.get("nodes")
    if raw_nodes is None:
        raw_nodes = []
    if not isinstance(raw_nodes, list):
        raise HTTPException(status_code=400, detail="orchestration.nodes 必须为数组")
    if len(raw_nodes) == 0:
        raise HTTPException(status_code=400, detail=f"编排至少需要 {MIN_NODES} 个节点（节点数范围 {MIN_NODES}..{MAX_NODES}）")
    if len(raw_nodes) > MAX_NODES:
        raise HTTPException(
            status_code=400,
            detail=f"节点数量不能超过 {MAX_NODES} 个（当前 {len(raw_nodes)} 个）",
        )

    nodes: List[Dict[str, Any]] = []
    used_node_ids: Set[str] = set()
    used_aliases: Set[str] = set()
    raw_id_to_final: Dict[str, str] = {}
    available_hint = "，".join(f"{op}→{iid}" for op, iid in list(iface_ops.items())[:24]) or "（当前工作区没有接口）"

    for idx, raw in enumerate(raw_nodes):
        prefix = f"orchestration.nodes[{idx}]"
        if not isinstance(raw, dict):
            raise HTTPException(status_code=400, detail=f"{prefix} 必须为对象")
        for k in raw.keys():
            if k not in ALLOWED_NODE_KEYS:
                log.drop(f"{prefix}.{_display_key(k)}", unknown=True)

        iface_raw = raw.get("interface_id")
        alias_raw = raw.get("alias")
        alias_display = alias_raw.strip() if isinstance(alias_raw, str) and alias_raw.strip() else "未命名"
        if not isinstance(iface_raw, str) or not iface_raw.strip():
            raise HTTPException(
                status_code=400,
                detail=(
                    f"{prefix}（{alias_display}）缺少有效的 interface_id：API 只接受标准 proposed_case 的接口 ID；"
                    f"请先按 op_name 解析为 interface_id（可用：{available_hint}）"
                ),
            )
        iid = iface_raw.strip()
        if iid not in iface_by_id:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"{prefix}（{alias_display}）引用了未知接口 interface_id={iid}（不存在于当前 workspace.interfaces）；"
                    f"可用接口：{available_hint}"
                ),
            )

        if not isinstance(alias_raw, str):
            raise HTTPException(
                status_code=400,
                detail=f"{prefix}.alias 必填且必须为字符串；必须匹配 ^[A-Za-z][A-Za-z0-9_]*$ 且唯一",
            )
        alias = alias_raw.strip()
        if not alias or not ALIAS_RE.match(alias) or len(alias) > MAX_ALIAS_LENGTH:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"{prefix}.alias 非法：{_display_value(alias_raw)}；"
                    f"必须匹配 ^[A-Za-z][A-Za-z0-9_]*$ 且长度不超过 {MAX_ALIAS_LENGTH}"
                ),
            )
        if alias in used_aliases:
            raise HTTPException(status_code=400, detail=f"节点别名重复：{alias}（alias 必须唯一）")
        used_aliases.add(alias)

        raw_id = raw.get("id")
        candidate = raw_id.strip() if isinstance(raw_id, str) else ""
        if candidate and SAFE_ID_RE.match(candidate) and candidate not in used_node_ids:
            nid = candidate
        else:
            nid = f"n-{case_id}-{alias}"
            suffix = 1
            while nid in used_node_ids:
                suffix += 1
                nid = f"n-{case_id}-{alias}-{suffix}"
            if raw_id not in (None, ""):
                log.normalize(f"{prefix}.id 缺省、非法或冲突，已生成唯一节点 id：{nid}")
            else:
                log.normalize(f"{prefix} 缺少 id，已生成节点 id：{nid}")
        used_node_ids.add(nid)
        if isinstance(raw_id, str) and raw_id.strip() and raw_id.strip() not in raw_id_to_final:
            raw_id_to_final[raw_id.strip()] = nid

        x = _clamp_int_field(raw.get("x"), 20 + (idx % 5) * 230, -5000, 20000, f"{prefix}.x", f"{prefix}.x（坐标 X）", log)
        y = _clamp_int_field(raw.get("y"), 180 + (idx // 5) * 140, -5000, 20000, f"{prefix}.y", f"{prefix}.y（坐标 Y）", log)
        delay_ms = _clamp_int_field(raw.get("delay_ms"), 0, 0, MAX_DELAY_MS, f"{prefix}.delay_ms", f"{prefix}.delay_ms", log)
        retry_count = _clamp_int_field(raw.get("retry_count"), 0, 0, MAX_RETRY_COUNT, f"{prefix}.retry_count", f"{prefix}.retry_count", log)
        retry_interval_ms = _clamp_int_field(
            raw.get("retry_interval_ms"), 1000, 0, MAX_RETRY_INTERVAL_MS, f"{prefix}.retry_interval_ms", f"{prefix}.retry_interval_ms", log
        )
        disabled = _bool_field(raw.get("disabled"), False, f"{prefix}.disabled", f"{prefix}.disabled", log)
        expected_failure = _bool_field(
            raw.get("expected_failure"), False, f"{prefix}.expected_failure", f"{prefix}.expected_failure", log
        )
        overrides = _normalize_overrides(raw.get("overrides"), f"{prefix}.overrides", log)

        nodes.append(
            {
                "id": nid,
                "interface_id": iid,
                "alias": alias,
                "x": x,
                "y": y,
                "disabled": disabled,
                "overrides": overrides,
                "delay_ms": delay_ms,
                "retry_count": retry_count,
                "retry_interval_ms": retry_interval_ms,
                "expected_failure": expected_failure,
            }
        )

    node_ids = {n["id"] for n in nodes}
    raw_edges = raw_orch.get("edges")
    if raw_edges is None:
        raw_edges = []
    if not isinstance(raw_edges, list):
        raise HTTPException(status_code=400, detail="orchestration.edges 必须为数组")
    if len(raw_edges) > MAX_EDGES:
        raise HTTPException(status_code=400, detail=f"连线数量不能超过 {MAX_EDGES} 条（当前 {len(raw_edges)} 条）")

    edges: List[Dict[str, Any]] = []
    used_edge_ids: Set[str] = set()
    seen_pairs: Set[Tuple[str, str]] = set()
    valid_node_hint = "，".join(f"{n['alias']}→{n['id']}" for n in nodes[:30])

    def _resolve_endpoint(value: str) -> Optional[str]:
        if value in node_ids:
            return value
        if value in raw_id_to_final:
            return raw_id_to_final[value]
        return None

    for idx, raw in enumerate(raw_edges):
        prefix = f"orchestration.edges[{idx}]"
        if not isinstance(raw, dict):
            raise HTTPException(status_code=400, detail=f"{prefix} 必须为对象")
        for k in raw.keys():
            if k not in ALLOWED_EDGE_KEYS:
                log.drop(f"{prefix}.{_display_key(k)}", unknown=True)
        src_raw = raw.get("source")
        dst_raw = raw.get("target")
        if not isinstance(src_raw, str) or not isinstance(dst_raw, str):
            raise HTTPException(status_code=400, detail=f"{prefix} 缺少有效的 source / target 节点 id")
        src = _resolve_endpoint(src_raw.strip())
        dst = _resolve_endpoint(dst_raw.strip())
        if src is None:
            raise HTTPException(
                status_code=400,
                detail=f"{prefix}.source 引用了不存在的节点 id：{_display_value(src_raw)}（有效节点：{valid_node_hint}）",
            )
        if dst is None:
            raise HTTPException(
                status_code=400,
                detail=f"{prefix}.target 引用了不存在的节点 id：{_display_value(dst_raw)}（有效节点：{valid_node_hint}）",
            )
        if src == dst:
            raise HTTPException(status_code=400, detail=f"{prefix} 不允许自环连线（{_display_value(src_raw)} → {_display_value(dst_raw)}）")
        if (src, dst) in seen_pairs:
            log.drop(prefix)
            log.warn(f"{prefix} 为重复连线（{src} → {dst}），已去重")
            continue
        seen_pairs.add((src, dst))
        raw_eid = raw.get("id")
        eid = raw_eid.strip() if isinstance(raw_eid, str) else ""
        if not eid or not SAFE_ID_RE.match(eid) or eid in used_edge_ids:
            eid = f"e-{case_id}-{len(edges)}"
            suffix = 1
            while eid in used_edge_ids:
                suffix += 1
                eid = f"e-{case_id}-{len(edges)}-{suffix}"
            if raw_eid not in (None, ""):
                log.normalize(f"{prefix}.id 缺省、非法或冲突，已生成唯一连线 id：{eid}")
        used_edge_ids.add(eid)
        edges.append({"id": eid, "source": src, "target": dst})

    # Kahn topological sort: reject any cycle (including self loops already handled above).
    adj: Dict[str, List[str]] = {nid: [] for nid in node_ids}
    indeg: Dict[str, int] = {nid: 0 for nid in node_ids}
    for e in edges:
        adj[e["source"]].append(e["target"])
        indeg[e["target"]] += 1
    queue = deque([n["id"] for n in nodes if indeg[n["id"]] == 0])
    visited: Set[str] = set()
    while queue:
        cur = queue.popleft()
        visited.add(cur)
        for nxt in adj[cur]:
            indeg[nxt] -= 1
            if indeg[nxt] == 0:
                queue.append(nxt)
    if len(visited) != len(nodes):
        stuck_aliases = [n["alias"] for n in nodes if n["id"] not in visited]
        log.warn("编排图存在环，已被拒绝（Kahn 拓扑校验未覆盖全部节点）")
        raise HTTPException(
            status_code=400,
            detail=(
                "编排图存在环（Kahn 拓扑排序未覆盖全部节点；涉及别名："
                + "、".join(stuck_aliases)
                + "），请断开循环依赖后再提交"
            ),
        )

    return {"nodes": nodes, "edges": edges}


def _normalize_proposed_case(
    raw_case: Any,
    workspace: Dict[str, Any],
    actor_username: str,
    *,
    case_id: str,
    now_iso: str,
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Validate + normalise an untrusted proposed case against the *current* workspace.

    Returns (normalised_case, validation_summary). Raises HTTPException(400) on hard
    validation failures. Never mutates workspace or raw_case.
    """
    log = _ValidationLog()
    if not isinstance(raw_case, dict):
        raise HTTPException(status_code=400, detail="proposed_case 必须为对象")

    for k in raw_case.keys():
        if k in ALLOWED_CASE_KEYS:
            continue
        if k in MANAGED_CASE_KEYS:
            log.drop(str(k))
        else:
            log.drop(_display_key(k), unknown=True)
    managed_present = [k for k in raw_case.keys() if k in MANAGED_CASE_KEYS]
    if managed_present:
        log.normalize(
            "系统字段由服务端强制生成/清空，已忽略客户端提供的："
            + "、".join(sorted(str(k) for k in managed_present))
        )

    title = _validate_title(raw_case.get("title"), "proposed_case.title", 1, MAX_TITLE_LENGTH)

    modules = workspace.get("modules") or []
    module_ids = [str(m.get("id")) for m in modules if isinstance(m, dict) and m.get("id") is not None]
    raw_module = raw_case.get("module_id")
    if raw_module is None or (isinstance(raw_module, str) and not raw_module.strip()):
        module_id: Optional[str] = None
    elif isinstance(raw_module, str):
        module_id = raw_module.strip()
        if module_id not in module_ids:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"proposed_case.module_id 引用了不存在的模块：{module_id}；"
                    "必须为当前 workspace.modules 中的模块 ID 或为空。可用模块："
                    + ("，".join(f"{m.get('name', '')}→{m.get('id')}" for m in modules if isinstance(m, dict)))[:500]
                ),
            )
    else:
        raise HTTPException(status_code=400, detail="proposed_case.module_id 必须为字符串或 null")

    raw_priority = raw_case.get("priority")
    if isinstance(raw_priority, str) and raw_priority.strip().upper() in ALLOWED_PRIORITIES:
        priority = raw_priority.strip().upper()
    else:
        priority = "P1"
        if raw_priority is not None:
            log.drop("priority")
            log.warn("priority 仅支持 P0 / P1 / P2，非法值已回退为 P1（原值：" + _display_value(raw_priority) + "）")

    raw_tags = raw_case.get("tags")
    tags: List[str] = []
    if raw_tags is None:
        raw_tags = []
    if not isinstance(raw_tags, list):
        log.drop("tags", unknown=True)
        log.warn("tags 不是数组，已清空")
    else:
        for idx, tag in enumerate(raw_tags):
            if not isinstance(tag, str) or not tag.strip():
                log.drop(f"tags[{idx}]", unknown=True)
                continue
            t = tag.strip()
            if len(t) > MAX_TAG_LENGTH:
                log.warn(f"tags[{idx}] 超过 {MAX_TAG_LENGTH} 字符，已截断")
                log.normalize(f"tags[{idx}] 已截断至 {MAX_TAG_LENGTH} 字符")
                t = t[:MAX_TAG_LENGTH]
            if t in tags:
                continue
            if len(tags) >= MAX_TAGS:
                log.drop(f"tags[{idx}]")
                log.warn(f"标签数量最多 {MAX_TAGS} 个，超出部分已丢弃")
                continue
            tags.append(t)

    def _text_field(key: str) -> str:
        raw_val = raw_case.get(key)
        if raw_val is None:
            return ""
        if not isinstance(raw_val, str):
            log.drop(key, unknown=True)
            log.warn(f"{key} 必须为字符串，已置空")
            return ""
        if len(raw_val) > MAX_TEXT_LENGTH:
            log.warn(f"{key} 超过 {MAX_TEXT_LENGTH} 字符，已截断")
            log.normalize(f"{key} 已截断至 {MAX_TEXT_LENGTH} 字符")
            return raw_val[:MAX_TEXT_LENGTH]
        return raw_val

    description = _text_field("description")
    precondition = _text_field("precondition")
    steps = _text_field("steps")
    expected = _text_field("expected")

    orchestration = _normalize_orchestration(raw_case.get("orchestration"), workspace, case_id, log)
    dataset = _normalize_dataset(raw_case.get("dataset"), case_id, log)

    case = {
        "id": case_id,
        "title": title,
        "module_id": module_id,
        "priority": priority,
        "tags": tags,
        "description": description,
        "precondition": precondition,
        "steps": steps,
        "expected": expected,
        "status": "not_started",
        "needs_retest": False,
        "needs_retest_reason": "",
        "pass_sublabel": "",
        "orchestration": orchestration,
        "dataset": dataset,
        "created_at": now_iso,
        "updated_at": now_iso,
        "created_by": actor_username,
        "last_run_id": None,
        "last_run_at": None,
        "last_run_mode": None,
        "last_run_status": None,
    }
    return case, log.summary()


def _generate_case_id(existing_ids: Set[str]) -> str:
    for _ in range(64):
        candidate = "case-ai-" + secrets.token_hex(4)
        if candidate not in existing_ids:
            return candidate
    raise HTTPException(status_code=500, detail="无法生成唯一的 AI 用例 ID，请重试")


def _build_before_snapshot(payload: Dict[str, Any], workspace_updated_at: Optional[datetime], captured_at: datetime) -> Dict[str, Any]:
    cases = payload.get("cases") or []
    interfaces = payload.get("interfaces") or []
    modules = payload.get("modules") or []
    return {
        "case_ids": [str(c.get("id")) for c in cases if isinstance(c, dict)],
        "case_count": len(cases),
        "interfaces_count": len(interfaces),
        "interface_count": len(interfaces),
        "modules_count": len(modules),
        "workspace_updated_at": _iso(workspace_updated_at),
        "captured_at": captured_at.isoformat(),
    }


# ---------------------------------------------------------------------------
# DB helpers
# ---------------------------------------------------------------------------


async def _require_project(db: AsyncSession, project_id: int) -> Project:
    project = (await db.execute(select(Project).where(Project.id == project_id))).scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="项目不存在")
    return project


async def _get_proposal(db: AsyncSession, project_id: int, proposal_id: int) -> V3AiProposal:
    row = (
        await db.execute(
            select(V3AiProposal).where(
                V3AiProposal.id == proposal_id,
                V3AiProposal.project_id == project_id,
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail="AI 提案不存在或不属于当前项目")
    return row


async def _load_workspace(db: AsyncSession, project_id: int, current_user: User, create: bool = True) -> Optional[V3Workspace]:
    row = (await db.execute(select(V3Workspace).where(V3Workspace.project_id == project_id))).scalar_one_or_none()
    if row is not None or not create:
        return row
    payload = await seed_v3_workspace(db, project_id, current_user)
    row = V3Workspace(project_id=project_id, payload=payload)
    db.add(row)
    try:
        await db.commit()
    except Exception:
        await db.rollback()
        row = (await db.execute(select(V3Workspace).where(V3Workspace.project_id == project_id))).scalar_one_or_none()
        if row is None:
            raise
    await db.refresh(row)
    return row


def _serialize_proposal(row: V3AiProposal) -> Dict[str, Any]:
    return {
        "id": row.id,
        "project_id": row.project_id,
        "title": row.title or "",
        "requirement": row.requirement or "",
        "status": row.status,
        "source": row.source or "",
        "base_case_id": row.base_case_id,
        "proposed_case": copy.deepcopy(row.proposed_case or {}),
        "risk_notes": row.risk_notes or "",
        "validation": copy.deepcopy(row.validation or {}),
        "created_by": row.created_by,
        "created_by_name": row.created_by_name or "",
        "reviewed_by": row.reviewed_by,
        "reviewed_by_name": row.reviewed_by_name or "",
        "reviewed_at": _iso(row.reviewed_at),
        "review_note": row.review_note or "",
        "applied_case_id": row.applied_case_id,
        "before_snapshot": copy.deepcopy(row.before_snapshot or {}),
        "created_at": _iso(row.created_at),
        "safety_notes": list(SAFETY_NOTES),
    }


async def _store_proposal(
    db: AsyncSession,
    *,
    project_id: int,
    current_user: User,
    title: str,
    requirement: str,
    proposed_case_raw: Dict[str, Any],
    base_case_id: Optional[str],
    risk_notes: str,
    source: str,
    workspace: Dict[str, Any],
    extra_warnings: Optional[List[str]] = None,
) -> V3AiProposal:
    existing_ids = {
        str(c.get("id"))
        for c in (workspace.get("cases") or [])
        if isinstance(c, dict) and c.get("id") is not None
    }
    case_id = _generate_case_id(existing_ids)
    now = _now()
    now_iso = now.isoformat()
    normalized_case, validation = _normalize_proposed_case(
        proposed_case_raw, workspace, current_user.username, case_id=case_id, now_iso=now_iso
    )
    if extra_warnings:
        warnings = list(validation.get("warnings") or [])
        for item in extra_warnings:
            if item and item not in warnings:
                warnings.append(item)
        validation = {**validation, "warnings": warnings}
    row = V3AiProposal(
        project_id=project_id,
        title=title,
        requirement=requirement,
        status="pending",
        source=source,
        base_case_id=base_case_id,
        proposed_case=normalized_case,
        risk_notes=risk_notes,
        validation=validation,
        created_by=current_user.id,
        created_by_name=current_user.username,
        reviewed_by=None,
        reviewed_by_name="",
        reviewed_at=None,
        review_note="",
        applied_case_id=None,
        before_snapshot={},
        created_at=now,
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return row


# ---------------------------------------------------------------------------
# Routes: manifest
# ---------------------------------------------------------------------------


@router.get("/projects/{project_id}/v3/ai-mcp/manifest")
async def get_ai_mcp_manifest(
    project_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    await _require_project(db, project_id)
    return ok(_build_manifest(project_id))


# ---------------------------------------------------------------------------
# Routes: proposals (create / list / get)
# ---------------------------------------------------------------------------


@router.post("/projects/{project_id}/v3/ai-mcp/proposals")
async def create_ai_proposal(
    project_id: int,
    body: ProposalCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(*EDITOR_ROLES)),
):
    await _require_project(db, project_id)
    title = _validate_title(body.title, "title", MIN_PROPOSAL_TITLE_LENGTH, MAX_PROPOSAL_TITLE_LENGTH)
    requirement = _clean_requirement(body.requirement)
    extra_warnings: List[str] = []
    risk_notes = _clean_risk_notes(body.risk_notes, extra_warnings)
    source = _clean_source(body.source, default="mcp")
    ws_row = await _load_workspace(db, project_id, current_user, create=True)
    workspace = copy.deepcopy(ws_row.payload or {}) if ws_row is not None else {}
    base_case_id = _clean_base_case_id(body.base_case_id, workspace)
    if body.proposed_case is None:
        raise HTTPException(status_code=400, detail="proposed_case 必填且必须为对象")
    if not isinstance(body.proposed_case, dict):
        raise HTTPException(status_code=400, detail="proposed_case 必须为对象")

    row = await _store_proposal(
        db,
        project_id=project_id,
        current_user=current_user,
        title=title,
        requirement=requirement,
        proposed_case_raw=body.proposed_case,
        base_case_id=base_case_id,
        risk_notes=risk_notes,
        source=source,
        workspace=workspace,
        extra_warnings=extra_warnings,
    )
    return ok(_serialize_proposal(row), message="created")


@router.get("/projects/{project_id}/v3/ai-mcp/proposals")
async def list_ai_proposals(
    project_id: int,
    status_filter: Optional[str] = Query(default=None, alias="status"),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    await _require_project(db, project_id)
    stmt = select(V3AiProposal).where(V3AiProposal.project_id == project_id)
    raw_status = (status_filter or "").strip().lower()
    if raw_status and raw_status != "all":
        if raw_status not in PROPOSAL_STATUSES:
            raise HTTPException(
                status_code=400,
                detail="status 仅支持 pending / applied / rejected / all",
            )
        stmt = stmt.where(V3AiProposal.status == raw_status)
    rows = (await db.execute(stmt.order_by(V3AiProposal.id.desc()))).scalars().all()
    return ok([_serialize_proposal(r) for r in rows])


@router.get("/projects/{project_id}/v3/ai-mcp/proposals/{proposal_id}")
async def get_ai_proposal(
    project_id: int,
    proposal_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    await _require_project(db, project_id)
    row = await _get_proposal(db, project_id, proposal_id)
    return ok(_serialize_proposal(row))


# ---------------------------------------------------------------------------
# Routes: demo proposal (offline template copy; NOT an LLM)
# ---------------------------------------------------------------------------


@router.post("/projects/{project_id}/v3/ai-mcp/demo-proposal")
async def create_ai_demo_proposal(
    project_id: int,
    body: Optional[DemoProposalRequest] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(*EDITOR_ROLES)),
):
    await _require_project(db, project_id)
    body = body or DemoProposalRequest()
    requirement = _clean_requirement(body.requirement)
    if not requirement:
        requirement = DEFAULT_DEMO_REQUIREMENT
    if body.title is None or (isinstance(body.title, str) and not body.title.strip()):
        title = ("AI 提案：" + requirement)[:MAX_PROPOSAL_TITLE_LENGTH]
    else:
        title = _validate_title(body.title, "title", MIN_PROPOSAL_TITLE_LENGTH, MAX_PROPOSAL_TITLE_LENGTH)

    ws_row = await _load_workspace(db, project_id, current_user, create=True)
    workspace = copy.deepcopy(ws_row.payload or {}) if ws_row is not None else {}
    cases = [c for c in (workspace.get("cases") or []) if isinstance(c, dict)]

    raw_base_id = body.base_case_id
    if raw_base_id is not None and not (isinstance(raw_base_id, str) and not raw_base_id.strip()):
        if not isinstance(raw_base_id, str):
            raise HTTPException(status_code=400, detail="base_case_id 必须为字符串")
        wanted = raw_base_id.strip()
        base = next((c for c in cases if str(c.get("id")) == wanted), None)
        if base is None:
            raise HTTPException(
                status_code=400,
                detail=f"base_case_id 不存在：{wanted}；可用用例：{', '.join(str(c.get('id')) for c in cases[:30])}",
            )
    else:
        base = next((c for c in cases if str(c.get("id")) == "case-004"), None)
        if base is None:
            base = next(
                (c for c in cases if isinstance(c.get("orchestration"), dict) and (c["orchestration"].get("nodes") or [])),
                None,
            )
        if base is None:
            raise HTTPException(
                status_code=400,
                detail="当前工作区没有可作为演示副本的用例（需要 case-004 或至少 1 个带编排节点的用例）",
            )

    base_id = str(base.get("id"))
    base_title = str(base.get("title") or "").strip()
    base_nodes = ((base.get("orchestration") or {}).get("nodes") or []) if isinstance(base.get("orchestration"), dict) else []
    if not base_nodes:
        raise HTTPException(status_code=400, detail=f"基础用例 {base_id} 尚未编排节点，无法生成演示提案")
    if len(base_nodes) > MAX_NODES:
        raise HTTPException(
            status_code=400,
            detail=f"基础用例 {base_id} 节点数超过 {MAX_NODES} 个，无法生成演示提案",
        )

    # Deep-copy the base so the existing case is never mutated, then clean it.
    copied = copy.deepcopy(base)
    for k in list(copied.keys()):
        if k not in ALLOWED_CASE_KEYS:
            copied.pop(k, None)
    copied["title"] = title
    copied["description"] = (
        f"【离线演示提案，非大模型】需求：{requirement}\n"
        f"基于现有用例 {base_id}「{base_title}」深拷贝生成的新用例草案；仅新增用例，不修改原用例与接口库。\n\n"
        f"{base.get('description') or ''}"
    ).strip()
    base_tags = base.get("tags") if isinstance(base.get("tags"), list) else []
    copied["tags"] = list(base_tags) + ["ai-proposal"]
    module_ids = {str(m.get("id")) for m in (workspace.get("modules") or []) if isinstance(m, dict) and m.get("id") is not None}
    extra_warnings: List[str] = []
    if copied.get("module_id") not in (None, "") and str(copied.get("module_id")) not in module_ids:
        extra_warnings.append(f"基础用例的 module_id（{copied.get('module_id')}）已不存在，已置空")
        copied["module_id"] = None

    row = await _store_proposal(
        db,
        project_id=project_id,
        current_user=current_user,
        title=title,
        requirement=requirement,
        proposed_case_raw=copied,
        base_case_id=base_id,
        risk_notes=DEMO_RISK_NOTES,
        source="ui_demo",
        workspace=workspace,
        extra_warnings=extra_warnings,
    )
    return ok(_serialize_proposal(row), message="demo proposal created")


# ---------------------------------------------------------------------------
# Routes: approve / reject (human review)
# ---------------------------------------------------------------------------


@router.post("/projects/{project_id}/v3/ai-mcp/proposals/{proposal_id}/approve")
async def approve_ai_proposal(
    project_id: int,
    proposal_id: int,
    body: Optional[ReviewActionRequest] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(*EDITOR_ROLES)),
):
    project = await _require_project(db, project_id)
    proposal = await _get_proposal(db, project_id, proposal_id)
    actor_id = current_user.id
    actor_name = current_user.username
    is_admin = current_user.role == "admin"
    is_owner = project.owner_id == current_user.id
    if not (is_admin or is_owner):
        raise HTTPException(
            status_code=403,
            detail="仅管理员（admin）或项目负责人（owner）可以批准 AI 提案",
        )
    if proposal.status != "pending":
        raise HTTPException(
            status_code=409,
            detail=f"提案当前状态为 {proposal.status}，仅 pending 提案可以批准（不可重复审批）",
        )
    note = _review_note_from_body(body, ("note", "review_note", "reason"))
    # Ensure the workspace exists before the read snapshot is released.
    await _load_workspace(db, project_id, current_user, create=True)

    # Release the read snapshot, then claim the proposal with a conditional UPDATE so a
    # concurrent / duplicate approval cannot append a second case.
    await db.rollback()
    claim = await db.execute(
        update(V3AiProposal)
        .where(
            V3AiProposal.id == proposal_id,
            V3AiProposal.project_id == project_id,
            V3AiProposal.status == "pending",
        )
        .values(status="applied")
        .execution_options(synchronize_session=False)
    )
    if claim.rowcount != 1:
        await db.rollback()
        raise HTTPException(status_code=409, detail="提案已被处理或状态已变更，请刷新后重试")

    applied_case: Optional[Dict[str, Any]] = None
    try:
        proposal = (
            await db.execute(
                select(V3AiProposal)
                .where(V3AiProposal.id == proposal_id, V3AiProposal.project_id == project_id)
                .execution_options(populate_existing=True)
            )
        ).scalar_one()
        ws_row = (
            await db.execute(
                select(V3Workspace)
                .where(V3Workspace.project_id == project_id)
                .execution_options(populate_existing=True)
            )
        ).scalar_one_or_none()
        if ws_row is None:
            raise HTTPException(status_code=409, detail="工作区尚未初始化，无法应用提案")
        payload = copy.deepcopy(ws_row.payload or {})
        existing_ids = {
            str(c.get("id"))
            for c in (payload.get("cases") or [])
            if isinstance(c, dict) and c.get("id") is not None
        }
        raw_case = copy.deepcopy(proposal.proposed_case or {})
        stored_id = raw_case.get("id") if isinstance(raw_case, dict) else None
        if isinstance(stored_id, str) and CASE_ID_RE.fullmatch(stored_id) and stored_id not in existing_ids:
            target_id = stored_id
        else:
            target_id = _generate_case_id(existing_ids)
        now = _now()
        now_iso = now.isoformat()
        proposer_name = proposal.created_by_name or actor_name
        try:
            applied_case, validation = _normalize_proposed_case(
                raw_case, payload, proposer_name, case_id=target_id, now_iso=now_iso
            )
        except HTTPException as exc:
            if exc.status_code == status.HTTP_400_BAD_REQUEST:
                raise HTTPException(
                    status_code=409,
                    detail=f"提案无法应用（审批时重新校验失败）：{exc.detail}",
                ) from exc
            raise
        before_snapshot = _build_before_snapshot(payload, ws_row.updated_at, now)
        new_payload = copy.deepcopy(payload)
        new_cases = list(new_payload.get("cases") or [])
        new_cases.append(applied_case)
        new_payload["cases"] = new_cases
        ws_row.payload = new_payload
        ws_row.updated_at = now
        db.add(
            V3CaseEvent(
                project_id=project_id,
                case_id=applied_case["id"],
                from_status=None,
                to_status="not_started",
                needs_retest=False,
                source="ai",
                actor_id=actor_id,
                actor_name=actor_name,
                note=(f"AI 提案批准应用：{proposal.title}")[:1000],
                run_id=None,
                created_at=now,
            )
        )
        await db.execute(
            update(V3AiProposal)
            .where(V3AiProposal.id == proposal_id, V3AiProposal.project_id == project_id)
            .values(
                reviewed_by=actor_id,
                reviewed_by_name=actor_name,
                reviewed_at=now,
                review_note=note,
                applied_case_id=applied_case["id"],
                before_snapshot=before_snapshot,
                proposed_case=applied_case,
                validation=validation,
            )
            .execution_options(synchronize_session=False)
        )
        await db.commit()
    except HTTPException:
        await db.rollback()
        raise
    except Exception:
        await db.rollback()
        raise

    await db.refresh(proposal)
    return ok(
        {
            "proposal": _serialize_proposal(proposal),
            "case": applied_case,
            "safety": copy.deepcopy(SAFETY),
        },
        message="applied",
    )


@router.post("/projects/{project_id}/v3/ai-mcp/proposals/{proposal_id}/reject")
async def reject_ai_proposal(
    project_id: int,
    proposal_id: int,
    body: Optional[ReviewActionRequest] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(*EDITOR_ROLES)),
):
    project = await _require_project(db, project_id)
    proposal = await _get_proposal(db, project_id, proposal_id)
    actor_id = current_user.id
    actor_name = current_user.username
    is_admin = current_user.role == "admin"
    is_owner = project.owner_id == current_user.id
    is_proposer = proposal.created_by is not None and proposal.created_by == current_user.id
    if not (is_admin or is_owner or is_proposer):
        raise HTTPException(
            status_code=403,
            detail="仅管理员（admin）、项目负责人（owner）或提案人本人可以驳回该提案",
        )
    if proposal.status != "pending":
        raise HTTPException(
            status_code=409,
            detail=f"提案当前状态为 {proposal.status}，仅 pending 提案可以驳回",
        )
    note = _review_note_from_body(body, ("review_note", "reason", "note"))
    now = _now()

    await db.rollback()
    claim = await db.execute(
        update(V3AiProposal)
        .where(
            V3AiProposal.id == proposal_id,
            V3AiProposal.project_id == project_id,
            V3AiProposal.status == "pending",
        )
        .values(
            status="rejected",
            reviewed_by=actor_id,
            reviewed_by_name=actor_name,
            reviewed_at=now,
            review_note=note,
        )
        .execution_options(synchronize_session=False)
    )
    if claim.rowcount != 1:
        await db.rollback()
        raise HTTPException(status_code=409, detail="提案已被处理或状态已变更，请刷新后重试")
    await db.commit()

    proposal = (
        await db.execute(
            select(V3AiProposal)
            .where(V3AiProposal.id == proposal_id, V3AiProposal.project_id == project_id)
            .execution_options(populate_existing=True)
        )
    ).scalar_one()
    serialized = _serialize_proposal(proposal)
    data = dict(serialized)
    # Compatibility: callers may read either data.status or data.proposal.status.
    data["proposal"] = serialized
    data["safety"] = copy.deepcopy(SAFETY)
    return ok(data, message="rejected")
