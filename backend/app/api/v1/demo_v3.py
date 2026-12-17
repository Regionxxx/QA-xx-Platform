from __future__ import annotations

"""Built-in V3 demo target: membership registration, subscription, expiration, coupons, payment and order query."""

import re
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.response import ok
from app.models.entities import (
    V3DemoCoupon,
    V3DemoMember,
    V3DemoOrder,
    V3DemoSubscription,
)

router = APIRouter(prefix="/demo/v3", tags=["Demo SUT v3 (Membership Chain)"])

PHONE_RE = re.compile(r"^1[3-9]\d{9}$")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def _iso(dt: Optional[datetime]) -> Optional[str]:
    if dt is None:
        return None
    return _utc(dt).isoformat()


class RegisterRequest(BaseModel):
    phone: str
    idNo: str = ""
    name: str = ""


class VerifyRequest(BaseModel):
    idNo: str = ""
    name: str = ""


class SubscribeRequest(BaseModel):
    plan: str = "VIP_MONTH"
    quantity: int = 1


class PushCouponRequest(BaseModel):
    subsId: str = ""


class PayOrderRequest(BaseModel):
    orderId: str = ""


async def get_demo_member(
    authorization: Optional[str] = Header(default=None),
    db: AsyncSession = Depends(get_db),
) -> V3DemoMember:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="未登录或缺少 Authorization: Bearer <token>")
    token = authorization.split(" ", 1)[1].strip()
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token 不能为空")
    member = (await db.execute(select(V3DemoMember).where(V3DemoMember.token == token))).scalar_one_or_none()
    if not member:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token 无效或已失效")
    return member


@router.post("/register")
async def demo_v3_register(payload: RegisterRequest, db: AsyncSession = Depends(get_db)):
    phone = (payload.phone or "").strip()
    if not PHONE_RE.match(phone):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="手机号格式不正确，需为 11 位大陆手机号")
    existing = (await db.execute(select(V3DemoMember).where(V3DemoMember.phone == phone))).scalar_one_or_none()
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="手机号已注册，请使用新的手机号")
    member = V3DemoMember(
        phone=phone,
        id_no=(payload.idNo or "").strip(),
        name=(payload.name or "").strip(),
        real_name=False,
        token="v3tok-" + secrets.token_urlsafe(24),
        created_at=_now(),
    )
    db.add(member)
    try:
        await db.commit()
    except Exception:
        await db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="手机号已注册，请使用新的手机号")
    await db.refresh(member)
    return ok({"userId": member.id, "token": member.token, "phone": member.phone}, message="registered")


@router.post("/verify-identity")
async def demo_v3_verify_identity(
    payload: VerifyRequest,
    member: V3DemoMember = Depends(get_demo_member),
    db: AsyncSession = Depends(get_db),
):
    if payload.idNo:
        member.id_no = payload.idNo.strip()
    if payload.name:
        member.name = payload.name.strip()
    if not member.id_no:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="证件号不能为空，无法完成实名认证")
    member.real_name = True
    await db.commit()
    await db.refresh(member)
    return ok({"userId": member.id, "realName": True, "name": member.name}, message="verified")


@router.post("/subscribe")
async def demo_v3_subscribe(
    payload: SubscribeRequest,
    member: V3DemoMember = Depends(get_demo_member),
    db: AsyncSession = Depends(get_db),
):
    if not member.real_name:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="用户未实名，无法创建订阅")
    now = _now()
    existing_subs = (
        await db.execute(select(V3DemoSubscription).where(V3DemoSubscription.member_id == member.id))
    ).scalars().all()
    active = [s for s in existing_subs if s.status == "ACTIVE" and (_utc(s.expires_at) or now) > now]
    if active:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="当前用户已存在有效订阅，不能重复订阅")
    plan = (payload.plan or "VIP_MONTH").upper()
    if plan not in ("VIP_MONTH", "VIP_YEAR"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="不支持的套餐，仅支持 VIP_MONTH / VIP_YEAR")
    subs_id = "SUB-" + uuid.uuid4().hex[:12].upper()
    order_id = "ORD-" + uuid.uuid4().hex[:12].upper()
    now_naive = now.replace(tzinfo=None)
    days = 30 if plan == "VIP_MONTH" else 365
    subscription = V3DemoSubscription(
        subs_id=subs_id,
        member_id=member.id,
        plan=plan,
        status="ACTIVE",
        order_id=order_id,
        created_at=now_naive,
        started_at=now_naive,
        expires_at=(now + timedelta(days=days)).replace(tzinfo=None),
    )
    order = V3DemoOrder(
        order_id=order_id,
        member_id=member.id,
        subs_id=subs_id,
        plan=plan,
        amount=99.0 if plan == "VIP_MONTH" else 899.0,
        status="CREATED",
        created_at=now_naive,
    )
    db.add(subscription)
    db.add(order)
    await db.commit()
    return ok(
        {
            "subsId": subs_id,
            "orderId": order_id,
            "plan": plan,
            "status": "CREATED",
            "expiresAt": _iso(subscription.expires_at),
        },
        message="subscription created",
    )


@router.post("/use-privilege")
async def demo_v3_use_privilege(
    member: V3DemoMember = Depends(get_demo_member),
    db: AsyncSession = Depends(get_db),
):
    now = _now()
    subs_list = (
        await db.execute(
            select(V3DemoSubscription).where(V3DemoSubscription.member_id == member.id).order_by(V3DemoSubscription.id.desc())
        )
    ).scalars().all()
    if not subs_list:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="无有效订阅，无法使用会员权益")
    latest = subs_list[0]
    if latest.status != "ACTIVE" or (_utc(latest.expires_at) or now) <= now:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="会员已过期，无法使用会员权益")
    return ok({"userId": member.id, "benefit": "VIP_ACCESS", "allowed": True, "subsId": latest.subs_id}, message="privilege granted")


@router.post("/expire")
async def demo_v3_expire(
    member: V3DemoMember = Depends(get_demo_member),
    db: AsyncSession = Depends(get_db),
):
    now = _now()
    subs_list = (
        await db.execute(select(V3DemoSubscription).where(V3DemoSubscription.member_id == member.id))
    ).scalars().all()
    changed = 0
    for s in subs_list:
        if s.status == "ACTIVE":
            s.status = "EXPIRED"
            s.expires_at = now.replace(tzinfo=None)
            changed += 1
    await db.commit()
    return ok({"userId": member.id, "expired": changed}, message="subscription expired")


def _assert_subs_owned(subs: Optional[V3DemoSubscription], member: V3DemoMember) -> V3DemoSubscription:
    if not subs:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="订阅不存在")
    if subs.member_id != member.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="无权操作该订阅")
    return subs


@router.post("/push-coupon")
async def demo_v3_push_coupon(
    payload: PushCouponRequest,
    member: V3DemoMember = Depends(get_demo_member),
    db: AsyncSession = Depends(get_db),
):
    subs = (await db.execute(select(V3DemoSubscription).where(V3DemoSubscription.subs_id == (payload.subsId or "").strip()))).scalar_one_or_none()
    subs = _assert_subs_owned(subs, member)
    existing = (
        await db.execute(select(V3DemoCoupon).where(V3DemoCoupon.subs_id == subs.subs_id, V3DemoCoupon.member_id == member.id))
    ).scalars().first()
    if existing:
        return ok({"couponId": existing.coupon_id, "subsId": subs.subs_id, "status": existing.status, "idempotent": True}, message="coupon exists")
    coupon = V3DemoCoupon(
        coupon_id="CPN-" + uuid.uuid4().hex[:12].upper(),
        member_id=member.id,
        subs_id=subs.subs_id,
        status="UNUSED",
        created_at=_now(),
    )
    db.add(coupon)
    await db.commit()
    await db.refresh(coupon)
    return ok({"couponId": coupon.coupon_id, "subsId": subs.subs_id, "status": coupon.status, "idempotent": False}, message="coupon pushed")


@router.post("/pay-order")
async def demo_v3_pay_order(
    payload: PayOrderRequest,
    member: V3DemoMember = Depends(get_demo_member),
    db: AsyncSession = Depends(get_db),
):
    order = (await db.execute(select(V3DemoOrder).where(V3DemoOrder.order_id == (payload.orderId or "").strip()))).scalar_one_or_none()
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="订单不存在")
    if order.member_id != member.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="无权支付该订单")
    if order.status != "PAID":
        order.status = "PAID"
        order.paid_at = _now().replace(tzinfo=None)
        await db.commit()
        await db.refresh(order)
    return ok({"orderId": order.order_id, "status": order.status, "paidAt": _iso(order.paid_at)}, message="order paid")


@router.get("/query-order/{order_id}")
async def demo_v3_query_order(
    order_id: str,
    member: V3DemoMember = Depends(get_demo_member),
    db: AsyncSession = Depends(get_db),
):
    order = (await db.execute(select(V3DemoOrder).where(V3DemoOrder.order_id == order_id))).scalar_one_or_none()
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="订单不存在")
    if order.member_id != member.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="无权查询该订单")
    return ok(
        {
            "orderId": order.order_id,
            "memberId": order.member_id,
            "subsId": order.subs_id,
            "plan": order.plan,
            "amount": order.amount,
            "status": order.status,
            "createdAt": _iso(order.created_at),
            "paidAt": _iso(order.paid_at),
        }
    )
