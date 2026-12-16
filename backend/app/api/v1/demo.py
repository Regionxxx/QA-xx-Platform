from typing import Any, Dict, Optional
import uuid

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.response import ok
from app.core.security import require_roles
from app.models.entities import (
    ApiCase,
    Environment,
    PerfTask,
    Project,
    SuiteCase,
    TestSuite,
    UiCase,
    User,
)
from app.services.execution_service import execute_suite_or_cases

router = APIRouter(prefix="/demo", tags=["Demo SUT (Built-in Target)"])

_DEMO_ORDERS: Dict[str, Dict[str, Any]] = {}
_DEMO_TOKEN = "demo-sut-token-2026"


class DemoLoginRequest(BaseModel):
    username: str = "qa_tester"
    password: str = "123456"


class DemoOrderCreate(BaseModel):
    product: str = "cloud-server-4c8g"
    quantity: int = 1


class DemoSeedRequest(BaseModel):
    target_base_url: Optional[str] = None


@router.post("/login")
async def demo_login(payload: DemoLoginRequest, db: AsyncSession = Depends(get_db)):
    if not payload.username:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="username required")
    try:
        await db.execute(
            text(
                "INSERT INTO t_iam_audit_log (username, login_status, fail_count, created_at) VALUES (:u, 'SUCCESS', 0, datetime('now'))"
            ),
            {"u": payload.username},
        )
        await db.commit()
    except Exception:
        await db.rollback()
    return ok({"access_token": _DEMO_TOKEN, "user": payload.username})


@router.post("/orders", status_code=status.HTTP_201_CREATED)
async def demo_create_order(
    payload: DemoOrderCreate,
    authorization: Optional[str] = Header(default=None),
    db: AsyncSession = Depends(get_db),
):
    if authorization != f"Bearer {_DEMO_TOKEN}":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing or invalid demo token")
    order_id = f"ORD-{uuid.uuid4().hex[:8].upper()}"
    order = {
        "order_id": order_id,
        "product": payload.product,
        "quantity": payload.quantity,
        "status": "CREATED",
    }
    _DEMO_ORDERS[order_id] = order
    try:
        await db.execute(
            text(
                "INSERT INTO t_cloud_orders (order_id, tenant_id, product, quantity, status, created_at) VALUES (:oid, 'gov_tenant', :prod, :qty, 'CREATED', datetime('now'))"
            ),
            {"oid": order_id, "prod": payload.product, "qty": payload.quantity},
        )
        await db.execute(
            text(
                "UPDATE t_tenant_quota SET order_count = order_count + 1, vcpu_used = vcpu_used + (:qty * 4) WHERE tenant_id = 'gov_tenant'"
            ),
            {"qty": payload.quantity},
        )
        await db.commit()
    except Exception:
        await db.rollback()
    return ok(order, message="order created")


@router.get("/orders/{order_id}")
async def demo_get_order(
    order_id: str,
    authorization: Optional[str] = Header(default=None),
):
    if authorization != f"Bearer {_DEMO_TOKEN}":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing or invalid demo token")
    order = _DEMO_ORDERS.get(order_id)
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    return ok(order)


@router.get("/ui-page", response_class=HTMLResponse)
async def demo_ui_page():
    return """<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <title>QA-xx-Platform UI 演示靶场</title>
  <style>
    body { font-family: system-ui, sans-serif; background: #f8fafc; display: flex; justify-content: center; padding-top: 64px; }
    .card { background: #fff; border: 1px solid #e2e8f0; border-radius: 12px; padding: 28px; width: 360px; box-shadow: 0 4px 16px rgba(15,23,42,0.06); }
    h2 { margin: 0 0 16px; font-size: 20px; color: #0f172a; }
    input { width: 100%; padding: 10px; margin-bottom: 12px; border: 1px solid #cbd5e1; border-radius: 6px; box-sizing: border-box; }
    button { width: 100%; padding: 10px; background: #4f46e5; color: #fff; border: none; border-radius: 6px; font-size: 14px; cursor: pointer; }
    #result-msg { margin-top: 14px; font-weight: 600; color: #16a34a; min-height: 22px; }
  </style>
</head>
<body>
  <div class="card">
    <h2>UI 自动化演示靶场</h2>
    <input id="username" placeholder="输入测试账号 (例如 qa_sdet)" />
    <input id="password" type="password" placeholder="输入密码" />
    <button id="login-btn" onclick="handleLogin()">模拟登录提交</button>
    <div id="result-msg"></div>
  </div>
  <script>
    function handleLogin() {
      var u = document.getElementById('username').value || 'guest';
      document.getElementById('result-msg').innerText = '登录成功：欢迎 ' + u;
    }
  </script>
</body>
</html>"""


@router.post("/seed")
async def seed_demo_workspace(
    request: Request,
    payload: Optional[DemoSeedRequest] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "sdet", "tester")),
):
    """One-click populate a full-stack demo project (API + Data-Driven + UI + Perf + Initial Report)."""
    base_url = (payload.target_base_url if payload and payload.target_base_url else str(request.base_url)).rstrip("/")
    proj_name = "云管平台全链路质量演示"

    project = (await db.execute(select(Project).where(Project.name == proj_name))).scalar_one_or_none()
    if not project:
        project = Project(
            name=proj_name,
            description="内置全链路演示项目：涵盖接口串联、{{$uuid}} 动态函数、数据驱动、Playwright UI 与性能压测",
            owner_id=current_user.id,
        )
        db.add(project)
        await db.flush()

    env = (
        await db.execute(select(Environment).where(Environment.project_id == project.id, Environment.name == "LOCAL"))
    ).scalar_one_or_none()
    if not env:
        env = Environment(
            project_id=project.id,
            name="LOCAL",
            base_url=base_url,
            headers={"X-Client": "QA-xx-Platform"},
            variables={"demo_user": "cloud_admin", "spec_prefix": "ecs-8c16g"},
        )
        db.add(env)
        await db.flush()

    existing_cases = (await db.execute(select(ApiCase).where(ApiCase.project_id == project.id))).scalars().all()
    if not existing_cases:
        c1 = ApiCase(
            project_id=project.id,
            name="1-租户鉴权获取Token",
            method="POST",
            path="/api/v1/demo/login",
            body={"username": "{{demo_user}}"},
            extractors=[{"name": "sut_token", "source": "json", "expr": "$.data.access_token"}],
            assertions=[
                {"type": "status_code", "operator": "eq", "expected": 200},
                {"type": "jsonpath", "expr": "$.code", "operator": "eq", "expected": 0},
            ],
        )
        c2 = ApiCase(
            project_id=project.id,
            name="2-动态唯一标识创建云主机订单",
            method="POST",
            path="/api/v1/demo/orders",
            headers={"Authorization": "Bearer {{sut_token}}"},
            body={"product": "{{spec_prefix}}-{{$uuid}}", "quantity": 1},
            extractors=[
                {"name": "order_id", "source": "json", "expr": "$.data.order_id"},
                {"name": "created_product", "source": "json", "expr": "$.data.product"},
            ],
            assertions=[
                {"type": "status_code", "operator": "eq", "expected": 201},
                {"type": "jsonpath", "expr": "$.data.status", "operator": "eq", "expected": "CREATED"},
            ],
        )
        c3 = ApiCase(
            project_id=project.id,
            name="3-回查订单状态闭环校验",
            method="GET",
            path="/api/v1/demo/orders/{{order_id}}",
            headers={"Authorization": "Bearer {{sut_token}}"},
            assertions=[
                {"type": "status_code", "operator": "eq", "expected": 200},
                {"type": "jsonpath", "expr": "$.data.product", "operator": "eq", "expected": "{{created_product}}"},
            ],
        )
        c4 = ApiCase(
            project_id=project.id,
            name="4-多角色数据驱动登录验证",
            method="POST",
            path="/api/v1/demo/login",
            body={"username": "{{login_user}}"},
            dataset=[
                {"_case_label": "运营管理员", "login_user": "ops_admin"},
                {"_case_label": "政企租户", "login_user": "gov_tenant"},
            ],
            assertions=[
                {"type": "status_code", "operator": "eq", "expected": 200},
                {"type": "jsonpath", "expr": "$.data.user", "operator": "eq", "expected": "{{login_user}}"},
            ],
        )
        db.add_all([c1, c2, c3, c4])
        await db.flush()
        case_ids = [c1.id, c2.id, c3.id, c4.id]
    else:
        case_ids = [c.id for c in existing_cases]

    suite = (await db.execute(select(TestSuite).where(TestSuite.project_id == project.id))).scalar_one_or_none()
    if not suite:
        suite = TestSuite(
            project_id=project.id,
            name="云管核心业务全链路冒烟套件",
            description="串联鉴权、动态参数下单、回查校验与数据驱动多角色验证",
            variables={},
        )
        for idx, cid in enumerate(case_ids):
            suite.suite_cases.append(SuiteCase(case_id=cid, sort_order=idx))
        db.add(suite)
        await db.flush()

    has_ui = (await db.execute(select(UiCase).where(UiCase.project_id == project.id))).scalar_one_or_none()
    if not has_ui:
        db.add(
            UiCase(
                project_id=project.id,
                name="云管门户登录与欢迎语 UI 巡检",
                start_url=base_url,
                headless=True,
                steps=[
                    {"action": "goto", "selector": "", "value": "/api/v1/demo/ui-page"},
                    {"action": "assert_title", "selector": "", "value": "UI 演示靶场"},
                    {"action": "fill", "selector": "#username", "value": "sdet_lead"},
                    {"action": "fill", "selector": "#password", "value": "Pass@2026"},
                    {"action": "click", "selector": "#login-btn", "value": ""},
                    {"action": "assert_text", "selector": "#result-msg", "value": "登录成功：欢迎 sdet_lead"},
                    {"action": "screenshot", "selector": "", "value": ""},
                ],
            )
        )

    has_perf = (await db.execute(select(PerfTask).where(PerfTask.project_id == project.id))).scalar_one_or_none()
    if not has_perf:
        db.add(
            PerfTask(
                project_id=project.id,
                name="核心健康检查接口 15并发压测基线",
                method="GET",
                target_url=f"{base_url}/health",
                users=15,
                duration_seconds=4,
                spawn_rate=15,
            )
        )

    await db.commit()

    # Run initial smoke suite once (direct in-process if targeting same process or via runner)
    report = await execute_suite_or_cases(
        db=db,
        project_id=project.id,
        env_id=env.id,
        suite_id=suite.id,
        trigger_type="manual",
    )
    return ok(
        {
            "project_id": project.id,
            "project_name": project.name,
            "env_id": env.id,
            "suite_id": suite.id,
            "report_id": report.id,
            "report_status": report.status,
        },
        message="demo workspace seeded",
    )
