from typing import Any, Dict, Optional
import uuid

from fastapi import APIRouter, Header, HTTPException, status
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from app.core.response import ok

router = APIRouter(prefix="/demo", tags=["Demo SUT (Built-in Target)"])

_DEMO_ORDERS: Dict[str, Dict[str, Any]] = {}
_DEMO_TOKEN = "demo-sut-token-2026"


class DemoLoginRequest(BaseModel):
    username: str = "qa_tester"
    password: str = "123456"


class DemoOrderCreate(BaseModel):
    product: str = "cloud-server-4c8g"
    quantity: int = 1


@router.post("/login")
async def demo_login(payload: DemoLoginRequest):
    if not payload.username:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="username required")
    return ok({"access_token": _DEMO_TOKEN, "user": payload.username})


@router.post("/orders", status_code=status.HTTP_201_CREATED)
async def demo_create_order(
    payload: DemoOrderCreate,
    authorization: Optional[str] = Header(default=None),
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
