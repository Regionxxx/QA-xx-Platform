from __future__ import annotations

"""V3.0 demo workspace seed: interfaces, cases, orchestration, datasets, events and seed runs."""

import secrets
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.entities import User, V3CaseEvent, V3Run
from app.services.v3_exec import render_value  # noqa: F401  (shared helper for dynamic function docs)

MODULES: List[Dict[str, Any]] = [
    {"id": "m-member", "name": "会员中心", "parent_id": None, "sort": 1},
    {"id": "m-member-account", "name": "账户与实名", "parent_id": "m-member", "sort": 1},
    {"id": "m-member-benefit", "name": "会员权益", "parent_id": "m-member", "sort": 2},
    {"id": "m-billing", "name": "订阅计费", "parent_id": None, "sort": 2},
    {"id": "m-billing-plan", "name": "套餐与订单", "parent_id": "m-billing", "sort": 1},
    {"id": "m-promo", "name": "营销优惠", "parent_id": None, "sort": 3},
    {"id": "m-promo-coupon", "name": "优惠券", "parent_id": "m-promo", "sort": 1},
    {"id": "m-order", "name": "订单支付", "parent_id": None, "sort": 4},
    {"id": "m-order-trade", "name": "支付与回查", "parent_id": "m-order", "sort": 1},
    {"id": "m-growth", "name": "用户增长", "parent_id": None, "sort": 5},
]

AUTH_HEADER = {"Authorization": "Bearer {{nodes.createUser.token}}"}
DEFAULT_AUTH_HEADER = {"Authorization": "Bearer {{data.token}}"}

FULL_EDGES: List[Tuple[str, str]] = [
    ("createUser", "verifyRealName"),
    ("verifyRealName", "createSubs"),
    ("createSubs", "expireSubs"),
    ("expireSubs", "useMemberPermission"),
    ("createSubs", "pushCoupon"),
    ("pushCoupon", "payOrder"),
    ("payOrder", "queryOrder"),
    ("useMemberPermission", "queryOrder"),
]

FULL_POSITIONS: Dict[str, Tuple[int, int]] = {
    "createUser": (10, 205),
    "verifyRealName": (200, 205),
    "createSubs": (390, 205),
    "expireSubs": (585, 62),
    "useMemberPermission": (780, 52),
    "pushCoupon": (585, 232),
    "payOrder": (780, 232),
    "queryOrder": (965, 160),
}

ALL_ALIASES_ORDER = [
    "createUser", "verifyRealName", "createSubs", "expireSubs",
    "useMemberPermission", "pushCoupon", "payOrder", "queryOrder",
]


def _iso(dt: Optional[datetime]) -> str:
    return dt.astimezone(timezone.utc).isoformat() if dt else ""


def _interface(
    iid: str,
    op_name: str,
    module_id: str,
    summary: str,
    doc: str,
    method: str,
    path: str,
    *,
    headers: Optional[Dict[str, str]] = None,
    query: Optional[Dict[str, Any]] = None,
    body: Any = None,
    body_type: str = "json",
    assertions: Optional[List[Dict[str, Any]]] = None,
    extractors: Optional[List[Dict[str, Any]]] = None,
    debug_status: str = "debugged",
    last_debug: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    now = _iso(datetime.now(timezone.utc))
    return {
        "id": iid,
        "op_name": op_name,
        "module_id": module_id,
        "summary": summary,
        "doc": doc.strip(),
        "method": method,
        "path": path,
        "headers": headers or {},
        "query": query or {},
        "body_type": body_type,
        "body": body,
        "assertions": assertions or [],
        "extractors": extractors or [],
        "debug_status": debug_status,
        "last_debug": last_debug,
        "created_at": now,
        "updated_at": now,
    }


def _base_assertions(*extra: Dict[str, Any]) -> List[Dict[str, Any]]:
    return [
        {"type": "status_code", "operator": "eq", "expected": 200},
        {"type": "jsonpath", "expr": "$.code", "operator": "eq", "expected": 0},
        *extra,
    ]


def build_interfaces() -> List[Dict[str, Any]]:
    return [
        _interface(
            "if-create-user", "createUser", "m-member-account", "注册测试用户账号",
            """
POST /api/v1/demo/v3/register

作用：创建一个新的测试会员账号，返回 userId 与鉴权 Token；后续实名、订阅、权益、订单接口均使用该 Token。
请求体：phone（必填，11 位手机号，唯一）、idNo（选填，证件号）、name（选填，姓名）。
成功响应：code=0，data.userId、data.token；手机号重复返回 409。
数据效果：向 v3_demo_members 表写入一条新会员记录。
提示：手机号参数使用 {{data.phone}}；数据行可用动态函数 138{{$random_digits(8)}}，避免重复运行冲突。
""",
            "POST", "/api/v1/demo/v3/register",
            body={"phone": "{{data.phone}}", "idNo": "{{data.idNo}}", "name": "{{data.name}}"},
            assertions=_base_assertions(),
            extractors=[
                {"name": "userId", "source": "json", "expr": "$.data.userId"},
                {"name": "token", "source": "json", "expr": "$.data.token"},
            ],
        ),
        _interface(
            "if-verify-real-name", "verifyRealName", "m-member-account", "会员实名认证",
            """
POST /api/v1/demo/v3/verify-identity

作用：为当前登录会员完成实名认证。
请求头：Authorization: Bearer <token>；多用户数据驱动时必须使用上游 createUser.token，不能使用共享 env.token。
请求体：idNo、name（默认取数据行字段）。
成功响应：code=0，data.realName=true；未登录返回 401。
数据效果：更新 v3_demo_members.real_name=1。
""",
            "POST", "/api/v1/demo/v3/verify-identity",
            headers=DEFAULT_AUTH_HEADER,
            body={"idNo": "{{data.idNo}}", "name": "{{data.name}}"},
            assertions=_base_assertions({"type": "jsonpath", "expr": "$.data.realName", "operator": "eq", "expected": True}),
        ),
        _interface(
            "if-create-subs", "createSubs", "m-billing-plan", "创建会员订阅与订单",
            """
POST /api/v1/demo/v3/subscribe

作用：创建会员订阅并生成待支付订单；要求当前会员已实名且不存在有效订阅。
请求头：Authorization: Bearer <token>（节点覆盖为 {{nodes.createUser.token}}）。
请求体：plan（VIP_MONTH / VIP_YEAR）、quantity（默认 1）。
成功响应：code=0，data.subsId、data.orderId、data.status=CREATED；未实名返回 400，重复订阅返回 409。
数据效果：写入 v3_demo_subscriptions 与 v3_demo_orders；附带 SQL 落库断言，验证订阅记录存在。
""",
            "POST", "/api/v1/demo/v3/subscribe",
            headers=DEFAULT_AUTH_HEADER,
            body={"plan": "VIP_MONTH", "quantity": 1},
            assertions=_base_assertions(
                {"type": "jsonpath", "expr": "$.data.status", "operator": "eq", "expected": "CREATED"},
                {
                    "type": "sql",
                    "sql": "SELECT COUNT(*) AS cnt FROM v3_demo_subscriptions WHERE subs_id = '{{nodes.createSubs.subsId}}'",
                    "operator": "eq",
                    "expected": 1,
                    "label": "订阅落库校验",
                },
            ),
            extractors=[
                {"name": "subsId", "source": "json", "expr": "$.data.subsId"},
                {"name": "orderId", "source": "json", "expr": "$.data.orderId"},
            ],
        ),
        _interface(
            "if-use-member-permission", "useMemberPermission", "m-member-benefit", "使用会员权益（含预期失败场景）",
            """
POST /api/v1/demo/v3/use-privilege

作用：校验当前会员是否可以访问 VIP 权益。有效订阅返回 200（data.allowed=true）；无订阅或已过期返回 403（detail 包含「过期」或「无订阅」）。
请求头：Authorization: Bearer <token>。
预期失败用法：先执行 expireSubs 使订阅过期，再调用本接口；在节点上把断言覆盖为 status_code eq 403、$.detail contains 过期，节点会因「预期失败被命中」而判通过。
默认断言（正常路径）：status_code eq 200、code eq 0、data.allowed eq true。
""",
            "POST", "/api/v1/demo/v3/use-privilege",
            headers=DEFAULT_AUTH_HEADER,
            body={},
            assertions=_base_assertions({"type": "jsonpath", "expr": "$.data.allowed", "operator": "eq", "expected": True}),
        ),
        _interface(
            "if-expire-subs", "expireSubs", "m-member-benefit", "使当前订阅过期",
            """
POST /api/v1/demo/v3/expire

作用：把当前会员的有效订阅置为过期，用于后续校验权益拒绝。
请求头：Authorization: Bearer <token>；无请求体。
成功响应：code=0，data.expired=过期的订阅数量；建议断言 data.expired gte 1。
数据效果：v3_demo_subscriptions.status=EXPIRED，expires_at 更新为当前时间。
""",
            "POST", "/api/v1/demo/v3/expire",
            headers=DEFAULT_AUTH_HEADER,
            body={},
            assertions=_base_assertions({"type": "jsonpath", "expr": "$.data.expired", "operator": "gte", "expected": 1}),
        ),
        _interface(
            "if-push-coupon", "pushCoupon", "m-promo-coupon", "发放新客优惠券",
            """
POST /api/v1/demo/v3/push-coupon

作用：向指定订阅发放新客优惠券；同一订阅重复调用幂等，返回已有 couponId。
请求头：Authorization: Bearer <token>；请求体 subsId（来自上游 createSubs.subsId）。
成功响应：code=0，data.couponId、data.status=UNUSED。
数据效果：写入 v3_demo_coupons 表。
""",
            "POST", "/api/v1/demo/v3/push-coupon",
            headers=DEFAULT_AUTH_HEADER,
            body={"subsId": "{{data.subsId}}"},
            assertions=_base_assertions({"type": "jsonpath", "expr": "$.data.couponId", "operator": "exists", "expected": None}),
            extractors=[{"name": "couponId", "source": "json", "expr": "$.data.couponId"}],
        ),
        _interface(
            "if-pay-order", "payOrder", "m-order-trade", "支付订阅订单",
            """
POST /api/v1/demo/v3/pay-order

作用：支付指定待支付订单；已支付订单重复调用幂等，返回 PAID。
请求头：Authorization: Bearer <token>；请求体 orderId（来自上游 createSubs.orderId）。
成功响应：code=0，data.orderId、data.status=PAID。
数据效果：v3_demo_orders.status=PAID，paid_at=当前时间；附带 SQL 落库断言。
""",
            "POST", "/api/v1/demo/v3/pay-order",
            headers=DEFAULT_AUTH_HEADER,
            body={"orderId": "{{data.orderId}}"},
            assertions=_base_assertions(
                {"type": "jsonpath", "expr": "$.data.status", "operator": "eq", "expected": "PAID"},
                {
                    "type": "sql",
                    "sql": "SELECT COUNT(*) AS cnt FROM v3_demo_orders WHERE order_id = '{{nodes.createSubs.orderId}}' AND status = 'PAID'",
                    "operator": "eq",
                    "expected": 1,
                    "label": "订单支付落库校验",
                },
            ),
        ),
        _interface(
            "if-query-order", "queryOrder", "m-order-trade", "回查订单状态",
            """
GET /api/v1/demo/v3/query-order/{orderId}

作用：按订单号查询订单状态，验证支付闭环；订单不存在或不属于当前用户返回 404。
请求头：Authorization: Bearer <token>；路径参数 orderId。
节点用法：在节点参数中覆盖 path 为 /api/v1/demo/v3/query-order/{{nodes.createSubs.orderId}}，并覆盖 Authorization 为 Bearer {{nodes.createUser.token}}。
成功响应：code=0，data.status=PAID；附带 SQL 落库断言。节点执行设置建议开启断言轮询重试（例如最多 2 次、间隔 200ms），但仅用于查询类接口。
""",
            "GET", "/api/v1/demo/v3/query-order/{{data.orderId}}",
            headers=DEFAULT_AUTH_HEADER,
            assertions=_base_assertions(
                {"type": "jsonpath", "expr": "$.data.status", "operator": "eq", "expected": "PAID"},
                {
                    "type": "sql",
                    "sql": "SELECT COUNT(*) AS cnt FROM v3_demo_orders WHERE order_id = '{{nodes.createSubs.orderId}}' AND status = 'PAID'",
                    "operator": "eq",
                    "expected": 1,
                    "label": "订单状态落库校验",
                },
            ),
            debug_status="needs_debug",
            last_debug={
                "status": "failed",
                "at": _iso(datetime.now(timezone.utc) - timedelta(days=1)),
                "source": "debug",
                "duration_ms": 14.2,
                "message": "接口行为字段已变更（路径/断言），原调试结论失效，需要重新调试",
            },
        ),
    ]


NODE_DEFS: Dict[str, Dict[str, Any]] = {
    "createUser": {"interface_id": "if-create-user", "overrides": {}, "delay_ms": 0, "retry_count": 0},
    "verifyRealName": {"interface_id": "if-verify-real-name", "overrides": {"headers": AUTH_HEADER}, "delay_ms": 120, "retry_count": 0},
    "createSubs": {"interface_id": "if-create-subs", "overrides": {"headers": AUTH_HEADER}, "delay_ms": 0, "retry_count": 0},
    "expireSubs": {"interface_id": "if-expire-subs", "overrides": {"headers": AUTH_HEADER}, "delay_ms": 80, "retry_count": 0},
    "useMemberPermission": {
        "interface_id": "if-use-member-permission",
        "overrides": {
            "headers": AUTH_HEADER,
            "assertions": [
                {"type": "status_code", "operator": "eq", "expected": 403},
                {"type": "jsonpath", "expr": "$.detail", "operator": "contains", "expected": "过期"},
            ],
        },
        "delay_ms": 0,
        "retry_count": 0,
        "expected_failure": True,
    },
    "pushCoupon": {
        "interface_id": "if-push-coupon",
        "overrides": {"headers": AUTH_HEADER, "body": {"subsId": "{{nodes.createSubs.subsId}}"}},
        "delay_ms": 0,
        "retry_count": 0,
    },
    "payOrder": {
        "interface_id": "if-pay-order",
        "overrides": {"headers": AUTH_HEADER, "body": {"orderId": "{{nodes.createSubs.orderId}}"}},
        "delay_ms": 0,
        "retry_count": 0,
    },
    "queryOrder": {
        "interface_id": "if-query-order",
        "overrides": {
            "headers": AUTH_HEADER,
            "path": "/api/v1/demo/v3/query-order/{{nodes.createSubs.orderId}}",
        },
        "delay_ms": 0,
        "retry_count": 2,
        "retry_interval_ms": 200,
    },
}


def build_flow(case_id: str, aliases: List[str], *, full_layout: bool = False) -> Dict[str, Any]:
    selected = set(aliases)
    nodes = []
    for idx, alias in enumerate(aliases):
        spec = NODE_DEFS[alias]
        if full_layout and alias in FULL_POSITIONS:
            x, y = FULL_POSITIONS[alias]
        else:
            x, y = 20 + idx * 200, 190
        nodes.append(
            {
                "id": f"n-{case_id}-{alias}",
                "interface_id": spec["interface_id"],
                "alias": alias,
                "x": x,
                "y": y,
                "disabled": False,
                "overrides": spec.get("overrides", {}),
                "delay_ms": spec.get("delay_ms", 0),
                "retry_count": spec.get("retry_count", 0),
                "retry_interval_ms": spec.get("retry_interval_ms", 1000),
                "expected_failure": spec.get("expected_failure", False),
            }
        )
    node_id_by_alias = {n["alias"]: n["id"] for n in nodes}
    edges = []
    for i, (src, dst) in enumerate(FULL_EDGES):
        if src in selected and dst in selected:
            edges.append(
                {
                    "id": f"e-{case_id}-{i}",
                    "source": node_id_by_alias[src],
                    "target": node_id_by_alias[dst],
                }
            )
    return {"nodes": nodes, "edges": edges}


def make_rows(case_id: str, count: int) -> List[Dict[str, Any]]:
    rows = []
    for i in range(1, count + 1):
        rows.append(
            {
                "id": f"{case_id}-row-{i}",
                "label": f"第 {i} 组",
                "enabled": True,
                "values": {
                    "phone": "138{{$random_digits(8)}}",
                    "idNo": "11010119900101{{$random_digits(4)}}",
                    "name": "V3会员{{$random_digits(2)}}",
                },
            }
        )
    return rows


DYNAMIC_SQL = """SELECT s.phone AS phone, s.id_no AS idNo, s.name AS name
FROM v3_demo_seed_users s
LEFT JOIN v3_demo_members m ON m.phone = s.phone
WHERE s.status = 'READY' AND m.id IS NULL
ORDER BY s.id
LIMIT 5"""


def _dataset(rows: Optional[List[Dict[str, Any]]] = None, *, dynamic: bool = False) -> Dict[str, Any]:
    if dynamic:
        return {
            "mode": "dynamic",
            "source_mode": "db_dynamic",
            "rows": [],
            "extraction": {
                "sql": DYNAMIC_SQL,
                "field_map": {"phone": "phone", "idNo": "idNo", "name": "name"},
            },
        }
    return {
        "mode": "static",
        "source_mode": "manual",
        "rows": rows or [],
        "extraction": {"sql": "", "field_map": {}},
    }


CASE_DEFS: List[Dict[str, Any]] = [
    {
        "id": "case-001",
        "title": "会员订阅全链路（含过期权益校验）",
        "module_id": "m-member",
        "priority": "P0",
        "tags": ["core", "nightly", "smoke"],
        "description": "覆盖新用户注册、实名认证、订阅创建、优惠券发放、订单支付、订阅过期与权益拒绝（预期失败），最后汇合回查订单状态。用于演示串联、并联、预期失败、节点延时/断言重试、SQL 落库证据与反向点亮。",
        "precondition": "测试环境 LOCAL 可用；使用数据行中的动态手机号与证件号，保证重复运行不冲突。",
        "steps": "1. 进入「自动化编排」打开本用例；\n2. 检查节点参数中的 {{nodes.createUser.token}}、{{nodes.createSubs.orderId}} 等上游变量；\n3. 底部数据面板默认有 2 行动态数据；\n4. 点击「批量运行」（默认先试跑第 1 行，通过后继续其余行）；\n5. 在运行日志查看节点证据，失败时定位到具体节点与断言。",
        "expected": "全部节点通过：createUser → verifyRealName → createSubs → (expireSubs → useMemberPermission 预期 403；pushCoupon → payOrder) → queryOrder 汇合；用例状态更新为「自动化通过（数据驱动通过，2 行）」，queryOrder 因运行时通过自动反向点亮为已调试。",
        "aliases": ALL_ALIASES_ORDER,
        "full_layout": True,
        "rows": 2,
        "dynamic": False,
        "status": "orchestrating",
        "needs_retest": False,
        "pass_sublabel": None,
    },
    {
        "id": "case-002",
        "title": "会员注册与实名认证（数据驱动）",
        "module_id": "m-member-account",
        "priority": "P0",
        "tags": ["core", "smoke"],
        "description": "使用 3 组动态数据验证注册与实名认证接口；每行独立变量上下文，手机号互不冲突。",
        "precondition": "数据行手机号使用 138{{$random_digits(8)}}，重复运行自动生成新号码。",
        "steps": "1. 打开编排查看 createUser → verifyRealName；\n2. 检查数据面板 3 行动态数据；\n3. 批量运行，观察逐行结果。",
        "expected": "3 行全部通过，最后一次运行显示「数据驱动通过（3 行）」。",
        "aliases": ["createUser", "verifyRealName"],
        "full_layout": False,
        "rows": 3,
        "dynamic": False,
        "status": "auto_passed",
        "needs_retest": False,
        "pass_sublabel": "数据驱动通过（3 行）",
    },
    {
        "id": "case-003",
        "title": "新客优惠券发放校验",
        "module_id": "m-promo-coupon",
        "priority": "P1",
        "tags": ["smoke"],
        "description": "先注册实名并创建订阅，再调用 pushCoupon 发放新客券，验证 couponId 返回与幂等性。",
        "precondition": "测试环境可写；无需固定静态数据。",
        "steps": "1. 编排执行注册、实名、订阅与领券；\n2. 查看 couponId 提取结果；\n3. 人工确认后标记通过。",
        "expected": "领券节点通过并输出 couponId；用例已人工确认通过。",
        "aliases": ["createUser", "verifyRealName", "createSubs", "pushCoupon"],
        "full_layout": False,
        "rows": 1,
        "dynamic": False,
        "status": "manual_passed",
        "needs_retest": False,
        "pass_sublabel": "人工通过",
    },
    {
        "id": "case-004",
        "title": "订单支付与状态回查",
        "module_id": "m-order-trade",
        "priority": "P0",
        "tags": ["core", "nightly"],
        "description": "覆盖订阅下单、领券、支付与订单回查；当前为最近一次批量运行部分失败后的状态，可修正后重跑恢复。",
        "precondition": "测试环境可用；数据行动态生成。",
        "steps": "1. 打开编排；\n2. 批量运行；\n3. 若失败，定位失败节点与断言/SQL 证据；\n4. 修复后重跑。",
        "expected": "注册→实名→订阅→领券→支付→回查全链通过；订单状态 PAID，SQL 落库断言通过。",
        "aliases": ["createUser", "verifyRealName", "createSubs", "pushCoupon", "payOrder", "queryOrder"],
        "full_layout": False,
        "rows": 2,
        "dynamic": False,
        "status": "failed",
        "needs_retest": False,
        "pass_sublabel": None,
    },
    {
        "id": "case-005",
        "title": "会员权益并发校验",
        "module_id": "m-member-benefit",
        "priority": "P1",
        "tags": ["nightly"],
        "description": "验证注册、实名、订阅后使用会员权益；当前因测试环境发版被人工标记阻塞。",
        "precondition": "需要测试环境稳定；发版窗口期暂停。",
        "steps": "1. 打开编排；\n2. 环境恢复后批量运行；\n3. 查看权益接口返回。",
        "expected": "订阅后 useMemberPermission 返回 200 且 data.allowed=true（默认路径）。",
        "aliases": ["createUser", "verifyRealName", "createSubs"],
        "full_layout": False,
        "rows": 1,
        "dynamic": False,
        "status": "blocked",
        "needs_retest": False,
        "pass_sublabel": None,
    },
    {
        "id": "case-006",
        "title": "新客券叠加下单",
        "module_id": "m-promo-coupon",
        "priority": "P0",
        "tags": ["nightly"],
        "description": "领取新客券后创建支付订单；通过后接口行为字段发生变更，当前标记为需复测。",
        "precondition": "创建订阅后可领取优惠券；数据使用动态函数生成。",
        "steps": "1. 打开编排查看注册→实名→订阅→领券→支付；\n2. 重新运行全流程；\n3. 验证通过后解除需复测标记。",
        "expected": "全链通过后恢复「自动化通过」并解除需复测；当前保留需复测叠加标记。",
        "aliases": ["createUser", "verifyRealName", "createSubs", "pushCoupon", "payOrder"],
        "full_layout": False,
        "rows": 1,
        "dynamic": False,
        "status": "manual_passed",
        "needs_retest": True,
        "pass_sublabel": "人工通过",
    },
    {
        "id": "case-007",
        "title": "预置用户批量订阅巡检（运行时动态提取）",
        "module_id": "m-member-account",
        "priority": "P1",
        "tags": ["nightly", "dynamic"],
        "description": "不保存固定行；每次批量运行时从 v3_demo_seed_users 动态查询尚未注册的预置用户手机号、证件号与姓名，注册、实名、订阅并校验过期权益。被消耗的用户下次自动不再出现。",
        "precondition": "测试库存在 v3_demo_seed_users 候选用户；只读查询通过服务端只读校验。",
        "steps": "1. 打开编排，底部数据面板切换到「运行时动态提取」；\n2. 查看只读 SQL 与字段映射（phone/idNo/name）；\n3. 点击批量运行，观察当次取数快照与运行结果。",
        "expected": "每次批量运行实时取数并将当次数据固化到 Run 快照；成功注册的预置用户在下次提取中自动排除；全链通过后记为自动化通过（数据驱动通过 N 行）。",
        "aliases": ["createUser", "verifyRealName", "createSubs", "expireSubs", "useMemberPermission"],
        "full_layout": False,
        "rows": 0,
        "dynamic": True,
        "status": "orchestrating",
        "needs_retest": False,
        "pass_sublabel": None,
    },
    {
        "id": "case-008",
        "title": "会员到期提醒巡检",
        "module_id": "m-billing-plan",
        "priority": "P1",
        "tags": ["nightly"],
        "description": "会员到期后再次使用权益应被拒绝（预期失败）；用于演示夜间巡检类场景。",
        "precondition": "测试环境可写；使用动态数据行。",
        "steps": "1. 批量运行注册→实名→订阅→过期→权益校验；\n2. 查看 useMemberPermission 的预期失败断言与运行状态。",
        "expected": "权益接口返回 403 且 detail 包含「过期」，节点因预期失败命中而通过；用例为自动化通过。",
        "aliases": ["createUser", "verifyRealName", "createSubs", "expireSubs", "useMemberPermission"],
        "full_layout": False,
        "rows": 2,
        "dynamic": False,
        "status": "auto_passed",
        "needs_retest": False,
        "pass_sublabel": "数据驱动通过（2 行）",
    },
    {
        "id": "case-009",
        "title": "退款工单回归（未开始）",
        "module_id": "m-growth",
        "priority": "P2",
        "tags": ["backlog"],
        "description": "尚未开始编排的预留用例，用于验证未开始状态与日报未完成构成。",
        "precondition": "待补充退款接口定义与测试环境数据。",
        "steps": "待补充。",
        "expected": "待补充。",
        "aliases": [],
        "full_layout": False,
        "rows": 0,
        "dynamic": False,
        "status": "not_started",
        "needs_retest": False,
        "pass_sublabel": None,
    },
    {
        "id": "case-010",
        "title": "失败研判演示：支付后订单状态断言不符",
        "module_id": "m-order-trade",
        "priority": "P1",
        "tags": ["demo", "triage"],
        "description": "用于演示执行日志、失败分类与缺陷上报闭环：注册→实名→订阅→发券→支付→回查全部真实执行，仅 queryOrder 节点故意把订单状态断言写成 CANCELLED（实际返回 PAID），稳定触发「HTTP 200 但业务断言失败 → 疑似功能缺陷」。请勿修复该断言，除非需要验证缺陷闭环。",
        "precondition": "测试环境 LOCAL 可用；使用动态数据行；queryOrder 引用了故意写错的期望状态。",
        "steps": "1. 打开编排并批量运行本用例；\n2. 在「运行日志 → 执行日志」查看 run/row/node 阶段日志、traceId 与操作人；\n3. 查看失败分析：queryOrder 断言失败应判为「疑似功能缺陷」；\n4. 点击「转缺陷」补充标题/严重级并提交；\n5. 到「缺陷与研判」查看证据快照与日志并流转给开发。",
        "expected": "正常业务应返回 data.status=PAID；本用例故意断言 CANCELLED，因此预期运行失败并进入功能缺陷研判演示。",
        "aliases": ["createUser", "verifyRealName", "createSubs", "pushCoupon", "payOrder", "queryOrder"],
        "full_layout": False,
        "rows": 1,
        "dynamic": False,
        "status": "not_started",
        "needs_retest": False,
        "pass_sublabel": None,
    },
]


def _case(
    defn: Dict[str, Any],
    *,
    created_at: datetime,
    actor: str,
    demo_seed: bool = True,
) -> Dict[str, Any]:
    cid = defn["id"]
    orchestration = build_flow(cid, defn["aliases"], full_layout=defn["full_layout"]) if defn["aliases"] else {"nodes": [], "edges": []}
    dataset = _dataset(make_rows(cid, defn["rows"]), dynamic=defn["dynamic"])
    now = _iso(created_at)
    return {
        "id": cid,
        "title": defn["title"],
        "module_id": defn["module_id"],
        "priority": defn["priority"],
        "tags": defn["tags"],
        "description": defn["description"],
        "precondition": defn["precondition"],
        "steps": defn["steps"],
        "expected": defn["expected"],
        "status": defn["status"],
        "needs_retest": defn["needs_retest"],
        "pass_sublabel": defn["pass_sublabel"],
        "needs_retest_reason": "接口行为字段/编排变更触发需复测" if defn["needs_retest"] else "",
        "orchestration": orchestration,
        "dataset": dataset,
        "created_at": now,
        "updated_at": now,
        "created_by": actor,
        "last_run_id": None,
        "last_run_at": None,
        "last_run_mode": None,
        "last_run_status": None,
    }


async def seed_v3_workspace(
    db: AsyncSession,
    project_id: int,
    current_user: User,
) -> Dict[str, Any]:
    """Build a rich V3 demo workspace with append-only history for the daily report."""
    now = datetime.now(timezone.utc)
    created_at = now - timedelta(days=6)
    actor_names = ["qa_lead", "admin"]
    user_rows = (await db.execute(select(User).where(User.username.in_(actor_names)))).scalars().all()
    user_map = {u.username: u for u in user_rows}
    fallback = current_user

    def actor(name: str) -> Tuple[Optional[int], str]:
        u = user_map.get(name)
        if u:
            return u.id, u.username
        return fallback.id, fallback.username

    interfaces = build_interfaces()
    modules = [dict(m) for m in MODULES]
    cases: List[Dict[str, Any]] = []
    for defn in CASE_DEFS:
        built = _case(defn, created_at=created_at, actor=actor("qa_lead")[1], demo_seed=True)
        if built["id"] == "case-010":
            # Deliberately wrong expected order status to demo functional-bug triage.
            for node in built["orchestration"]["nodes"]:
                if node.get("alias") == "queryOrder":
                    node["overrides"] = {
                        **(node.get("overrides") or {}),
                        "assertions": [
                            {"type": "status_code", "operator": "eq", "expected": 200},
                            {"type": "jsonpath", "expr": "$.data.status", "operator": "eq", "expected": "CANCELLED", "label": "故意写错：实际应为 PAID"},
                        ],
                    }
                    node["retry_count"] = 0
        cases.append(built)
    case_by_id = {c["id"]: c for c in cases}

    # Seeded runs (clearly marked in summary as demo seed records)
    run_defs = [
        {
            "key": "r1", "case_id": "case-002", "status": "passed", "mode": "batch",
            "total": 3, "passed": 3, "failed": 0, "actor": "qa_lead",
            "started": now - timedelta(hours=2),
            "summary": {"note": "演示种子记录：数据驱动通过（3 行）", "demo_seed": True, "passed_rows": 3, "failed_rows": 0, "total_rows": 3},
        },
        {
            "key": "r2", "case_id": "case-004", "status": "passed", "mode": "batch",
            "total": 2, "passed": 2, "failed": 0, "actor": "qa_lead",
            "started": now - timedelta(days=3, hours=2),
            "summary": {"note": "演示种子记录：历史通过（2 行）", "demo_seed": True, "passed_rows": 2, "failed_rows": 0, "total_rows": 2},
        },
        {
            "key": "r3", "case_id": "case-004", "status": "failed", "mode": "batch",
            "total": 2, "passed": 1, "failed": 1, "actor": "qa_lead",
            "started": now - timedelta(hours=3),
            "summary": {"note": "演示种子记录：2 行中 1 行失败（模拟订单回查断言失败）", "demo_seed": True, "passed_rows": 1, "failed_rows": 1, "total_rows": 2},
        },
        {
            "key": "r4", "case_id": "case-008", "status": "passed", "mode": "batch",
            "total": 2, "passed": 2, "failed": 0, "actor": "admin",
            "started": now - timedelta(days=1, hours=1),
            "summary": {"note": "演示种子记录：夜间巡检通过（2 行）", "demo_seed": True, "passed_rows": 2, "failed_rows": 0, "total_rows": 2},
        },
    ]
    run_ids: Dict[str, int] = {}
    for rd in run_defs:
        c = case_by_id[rd["case_id"]]
        aid, aname = actor(rd["actor"])
        run = V3Run(
            project_id=project_id,
            case_id=rd["case_id"],
            case_title=c["title"],
            trigger_type="manual",
            mode=rd["mode"],
            env_name="LOCAL",
            base_url="",
            status=rd["status"],
            total_rows=rd["total"],
            passed_rows=rd["passed"],
            failed_rows=rd["failed"],
            duration_ms=1200.0,
            summary=rd["summary"],
            results=[],
            dataset_snapshot=[],
            write_back=True,
            first_row_trial=True,
            actor_id=aid,
            actor_name=aname,
            started_at=rd["started"],
            finished_at=rd["started"] + timedelta(seconds=1.2),
            created_at=rd["started"],
        )
        db.add(run)
        await db.flush()
        run_ids[rd["key"]] = run.id

    # Wire last run summaries for auto-passed / failed cases
    for cid, rkey, mode in [("case-002", "r1", "batch"), ("case-004", "r3", "batch"), ("case-008", "r4", "batch")]:
        rd = next(r for r in run_defs if r["key"] == rkey)
        c = case_by_id[cid]
        c["last_run_id"] = run_ids[rkey]
        c["last_run_at"] = _iso(rd["started"])
        c["last_run_mode"] = mode
        c["last_run_status"] = rd["status"]

    # Append-only status/retest events (Asia/Shanghai date alignment handled by report service)
    events: List[Dict[str, Any]] = []
    def add_event(cid: str, frm: Optional[str], to: str, when: datetime, actor_name: str, source: str = "system", note: str = "", needs_retest: bool = False, run_key: Optional[str] = None):
        aid, aname = actor(actor_name)
        events.append({
            "case_id": cid, "from_status": frm, "to_status": to, "created_at": when,
            "actor_id": aid, "actor_name": aname, "source": source, "note": note,
            "needs_retest": needs_retest, "run_id": run_ids.get(run_key) if run_key else None,
        })

    add_event("case-001", "not_started", "orchestrating", now - timedelta(days=5), "qa_lead", "system", "首次保存编排")
    add_event("case-002", "not_started", "orchestrating", now - timedelta(days=5), "qa_lead", "system", "首次保存编排")
    add_event("case-002", "orchestrating", "auto_passed", now - timedelta(hours=2), "qa_lead", "auto", "数据驱动通过（3 行）；先试跑第 1 行通过", run_key="r1")
    add_event("case-003", "not_started", "orchestrating", now - timedelta(days=4), "admin", "system", "首次保存编排")
    add_event("case-003", "orchestrating", "manual_passed", now - timedelta(hours=1), "admin", "manual", "人工确认通过")
    add_event("case-004", "not_started", "orchestrating", now - timedelta(days=5), "qa_lead", "system", "首次保存编排")
    add_event("case-004", "orchestrating", "auto_passed", now - timedelta(days=3, hours=2), "qa_lead", "auto", "数据驱动通过（2 行）", run_key="r2")
    add_event("case-004", "auto_passed", "failed", now - timedelta(hours=3), "qa_lead", "auto", "数据驱动 1/2 行失败；订单回查断言失败", run_key="r3")
    add_event("case-005", "not_started", "orchestrating", now - timedelta(days=4), "admin", "system", "首次保存编排")
    add_event("case-005", "orchestrating", "blocked", now - timedelta(hours=1, minutes=10), "admin", "manual", "测试环境发版中，暂停执行")
    add_event("case-006", "not_started", "orchestrating", now - timedelta(days=5), "qa_lead", "system", "首次保存编排")
    add_event("case-006", "orchestrating", "manual_passed", now - timedelta(days=4), "qa_lead", "manual", "人工确认通过")
    add_event("case-006", "manual_passed", "manual_passed", now - timedelta(days=2), "qa_lead", "system", "接口行为字段或编排变更触发需复测", needs_retest=True)
    add_event("case-007", "not_started", "orchestrating", now - timedelta(days=2), "qa_lead", "system", "首次保存编排（运行时动态提取）")
    add_event("case-008", "not_started", "orchestrating", now - timedelta(days=4), "admin", "system", "首次保存编排")
    add_event("case-008", "orchestrating", "auto_passed", now - timedelta(days=1, hours=1), "admin", "auto", "夜间巡检通过（2 行）", run_key="r4")

    for ev in events:
        db.add(V3CaseEvent(project_id=project_id, **ev))
    await db.flush()

    payload = {
        "schema_version": 3,
        "project_id": project_id,
        "modules": modules,
        "interfaces": interfaces,
        "cases": cases,
        "meta": {
            "seeded_demo": True,
            "generated_at": _iso(now),
            "generated_by": current_user.username,
            "note": "V3.0 演示种子数据：含会员订阅全链路、动态函数、运行时动态提取、预期失败、节点延时/断言重试与日报历史事件。",
        },
    }
    return payload
