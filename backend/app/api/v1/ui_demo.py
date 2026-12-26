"""Isolated, synthetic practice site. No access to the platform database."""
import os
import uuid
from collections import OrderedDict
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

router = APIRouter(prefix="/practice")
orders = OrderedDict()


def enabled():
    if os.getenv("QA_UI_DEMO", "1") != "1":
        raise HTTPException(404)


@router.get("", response_class=HTMLResponse)
async def practice():
    enabled()
    return (Path(__file__).with_name("practice.html")).read_text(encoding="utf8")


class Plan(BaseModel):
    plan: str = "month"


@router.post("/orders")
async def create_order(body: Plan):
    enabled()
    if body.plan not in ("month", "year"):
        raise HTTPException(400, "仅月卡或年卡")
    key = uuid.uuid4().hex
    orders[key] = dict(orderId=key, amount=99 if body.plan == "month" else 899, status="已支付")
    if len(orders) > 500:
        orders.popitem(last=False)
    return orders[key]


@router.get("/orders/{key}")
async def read_order(key: str):
    enabled()
    if key not in orders:
        raise HTTPException(404, "演示订单已清理，请重新造数")
    return orders[key]


@router.get("/assets/{key}")
async def read_asset(key: str):
    enabled()
    if key not in ("A101", "A102", "A103"):
        raise HTTPException(404)
    return dict(code=key, department={"A101": "研发部", "A102": "运营部", "A103": "财务部"}[key])
