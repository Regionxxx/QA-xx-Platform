from typing import Any, Dict, Optional
import uuid

from fastapi import APIRouter, Header, HTTPException, status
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
