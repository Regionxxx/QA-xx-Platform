"""Project-owned, append-only action revisions and run evidence."""
import os
import json
import re
import uuid
from urllib.parse import urlsplit
from typing import List, Dict
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy import select, JSON
from sqlalchemy.orm import Mapped, mapped_column
from pydantic import BaseModel, Field

from app.core.database import Base, get_db
from app.core.response import ok
from app.core.config import BASE_DIR
from app.core.security import get_current_user
from app.api.v1.records import access, writer
from engine.ui_runner.actions import execute, validate, SECRET

router = APIRouter(prefix="/projects/{pid}/actions")
progress = {}


class Revision(Base):
    __tablename__ = "ui_action_versions"
    id: Mapped[int] = mapped_column(primary_key=True)
    project: Mapped[int] = mapped_column(index=True)
    asset: Mapped[str]
    published: Mapped[bool]
    definition: Mapped[dict] = mapped_column(JSON)
    trial: Mapped[dict] = mapped_column(JSON)


class Step(BaseModel):
    action: str
    enabled: bool = True
    by: str = "css"
    selector: str = Field("", max_length=256)
    value: str = Field("", max_length=512)
    response: str = Field("", max_length=256)
    contains: bool = False
    full: bool = False


class Draft(BaseModel):
    asset: str = Field("",max_length=64)
    name: str = Field(min_length=1,max_length=96)
    module: str = Field("",max_length=80)
    site: str = "demo"
    timeout: int = Field(5000,ge=500,le=20000)
    inputs: Dict[str,str] = Field(default_factory=dict)
    steps: List[Step] = Field(max_length=40)


def sites(pid):
    result = json.loads(os.getenv("QA_UI_SITES","{}")).get(str(pid),{})
    if os.getenv("QA_UI_DEMO","1")=="1":
        result["demo"]=os.getenv("QA_UI_DEMO_ORIGIN","http://127.0.0.1:8000")
    return result


def site_for(pid,spec):
    origin=sites(pid).get(spec["site"],"").rstrip("/")
    url=urlsplit(origin)
    if url.scheme not in ("http","https") or not url.hostname or url.username or url.path or url.query or url.fragment:
        raise HTTPException(400,"请选择该项目已配置的 Web 站点")
    return origin


def serialize(row):
    return dict(**row.definition, id=row.id,published=row.published,trial=row.trial)


def directory(pid):
    path=BASE_DIR / "ui_screenshots" / "actions" / str(pid) / uuid.uuid4().hex
    path.mkdir(parents=True)
    return path


@router.get("")
async def catalog(pid:int, db=Depends(get_db), user=Depends(get_current_user)):
    await access(pid,user,db)
    versions=(await db.execute(select(Revision).where(Revision.project==pid).order_by(Revision.id.desc()))).scalars()
    return ok(dict(items=[serialize(v) for v in versions],sites=sites(pid)))


@router.get("/shots/{key}/{idx}")
async def image(pid:int,key:str,idx:int,db=Depends(get_db),user=Depends(get_current_user)):
    await access(pid,user,db)
    if not re.fullmatch("[0-9a-f]{32}",key):
        raise HTTPException(404)
    path=BASE_DIR / "ui_screenshots" / "actions" / str(pid) / key / f"{idx}.png"
    if not path.is_file():
        raise HTTPException(404,"截图不可用")
    return FileResponse(path,headers={"Cache-Control":"no-store"})


@router.get("/traces/{key}")
async def trace_file(pid:int,key:str,db=Depends(get_db),user=Depends(get_current_user)):
    await access(pid,user,db)
    if not re.fullmatch("[0-9a-f]{32}",key):
        raise HTTPException(404)
    path=BASE_DIR/"ui_screenshots"/"actions"/str(pid)/key/"trace.zip"
    if not path.is_file():
        raise HTTPException(404)
    return FileResponse(path,filename="trace.zip",headers={"Cache-Control":"no-store"})


@router.get("/progress/{key}")
async def peek(pid:int,key:str,user=Depends(writer)):
    return ok(progress.get((pid,user.id,key)))


@router.post("")
async def save(pid:int,body:Draft, trial:bool=False,key:str="",all_shots:bool=False,debug:bool=False,trace:bool=False,
               db=Depends(get_db),user=Depends(writer)):
    await access(pid,user,db)
    spec=body.model_dump()
    spec["asset"]=body.asset or uuid.uuid4().hex
    result={}
    try:
        if any(len(v)>512 for v in body.inputs.values()) or len(body.inputs)>24 or SECRET.search(json.dumps(spec,ensure_ascii=False)):
            raise ValueError("请使用少量非敏感测试数据")
        if trial:
            validate(spec)
            channel=(pid,user.id,key)
            if channel in progress:
                raise HTTPException(409,"试跑已开始")
            progress[channel]={}
            try:
                result,_=await execute(dict(spec,allShots=all_shots,trace=trace),body.inputs,site_for(pid,spec),
                                       directory(pid),lambda data:progress.update({channel:data}),debug)
            finally:
                progress.pop(channel,None)
    except ValueError as exc:
        raise HTTPException(400,str(exc))
    row=Revision(project=pid,asset=spec["asset"],definition=spec,published=False,trial=result)
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return ok(serialize(row))


@router.post("/{rid}/publish")
async def publish(pid:int,rid:int,db=Depends(get_db),user=Depends(writer)):
    await access(pid,user,db)
    row=await db.get(Revision,rid)
    if not row or row.project!=pid:
        raise HTTPException(404)
    if not any(step["enabled"] and (step["action"].startswith("assert_") or step["action"]=="extract_text")
               for step in row.definition["steps"]):
        raise HTTPException(409,"发布前请保留有效断言或提取步骤")
    if row.trial.get("status")!="passed":
        raise HTTPException(409,"请先通过试跑")
    row.published=True
    await db.commit()
    await db.refresh(row)
    return ok(serialize(row))


async def resolve_actions(case,pid,user,db,env):
    nodes=[n for n in case["orchestration"]["nodes"] if n.get("nodeType")=="UI_ACTION" and not n.get("disabled")]
    if not nodes:
        return
    await access(pid,user,db)
    case["_actions"]={}
    if any(n.get("mock_id") and not n.get("disabled") for n in case["orchestration"]["nodes"]):
        raise HTTPException(400,"当前 UI 动作未绑定匹配的模拟站点，请先移除 Mock 或单独运行")
    for node in nodes:
        cfg=node.get("config") or {}
        rid=cfg.get("revision")
        row=await db.get(Revision,rid) if type(rid)==int else None
        if not row or row.project!=pid or not row.published:
            raise HTTPException(400,"UI 动作版本不存在或不可用")
        spec=dict(row.definition)
        if set(cfg.get("bindings") or {})!=set(spec["inputs"]):
            raise HTTPException(400,"UI 参数与引用版本不一致")
        site=cfg.get("site") or spec["site"]
        if site=="@env":
            site=(env.variables or {}).get("web_site","")
        spec["site"]=site
        case["_actions"][node["id"]]=(spec,site_for(pid,spec),pid)
