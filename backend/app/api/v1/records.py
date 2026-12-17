"""Project-scoped manual sessions and read-only log adapters."""
import asyncio
import hashlib
import logging
import json
import os
import re
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from fastapi.responses import Response
from sqlalchemy import select, update, LargeBinary
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, get_db
from app.core.response import ok
from app.core.security import get_current_user, require_roles
from app.models.entities import JSON, Project, V3Workspace

router = APIRouter(prefix="/projects/{pid}/v34")
writer = require_roles("admin", "tester", "sdet")


class Record(Base):
    __tablename__ = "manual_sessions"
    id: Mapped[str] = mapped_column(primary_key=True)
    project: Mapped[int]
    author: Mapped[int]
    username: Mapped[str]
    case: Mapped[str]
    revision: Mapped[int]
    submitted: Mapped[bool]
    stamp: Mapped[str]
    content: Mapped[dict] = mapped_column(JSON)


class Attachment(Base):
    __tablename__ = "manual_files"
    id: Mapped[str] = mapped_column(primary_key=True)
    project: Mapped[int]
    author: Mapped[int]
    name: Mapped[str]
    digest: Mapped[str]
    data: Mapped[bytes] = mapped_column(LargeBinary)


async def access(pid, user, db):
    project = await db.get(Project, pid)
    if not project:
        raise HTTPException(404, "项目不存在")
    members = json.loads(os.getenv("QA_EVIDENCE_MEMBERS", "{}")).get(str(pid), [])
    if user.role != "admin" and project.owner_id != user.id and user.username not in members:
        raise HTTPException(403, "当前账号无此项目的测试证据权限")
    return project


def now():
    return datetime.now(timezone.utc).isoformat()


@router.get("/sessions/{cid}")
async def history(pid: int, cid: str, db: AsyncSession = Depends(get_db), user=Depends(get_current_user)):
    await access(pid, user, db)
    rows = (await db.execute(select(Record).where(
        Record.project == pid, Record.case == cid,
        (Record.submitted == True) | (Record.author == user.id)
    ).order_by(Record.stamp.desc()))).scalars()
    return ok([dict(id=r.id, revision=r.revision, submitted=r.submitted, content=r.content,
                    actor=r.username, stamp=r.stamp) for r in rows])


@router.put("/sessions/{cid}/{key}")
async def save(pid: int, cid: str, key: str, body: dict, db: AsyncSession = Depends(get_db), user=Depends(writer)):
    await access(pid, user, db)
    doc = body.get("content")
    if not isinstance(doc, dict) or len(json.dumps(doc)) > 1000000 or len(key)>80:
        raise HTTPException(400, "记录为空或超出容量")
    rev = int(body.get("revision", 0))
    final = body.get("submit") is True
    previous = await db.get(Record, key)
    if previous:
        if (previous.project, previous.author, previous.case) != (pid, user.id, cid):
            raise HTTPException(403, "不能修改此记录")
        if previous.content == doc and previous.submitted == final:
            return ok({"revision": previous.revision})
        if previous.submitted or rev != previous.revision:
            raise HTTPException(409, "记录已提交或存在其他修改，请另存副本")
    workspace = (await db.execute(select(V3Workspace).where(V3Workspace.project_id == pid))).scalar_one_or_none()
    if not workspace or not any(c["id"] == cid for c in workspace.payload["cases"]):
        raise HTTPException(404, "用例不存在")
    if not isinstance(doc.get("files", []), list) or len(doc.get("files", []))>50:
        raise HTTPException(400,"最多 50 个附件")
    for file in doc.get("files", []):
        row = await db.get(Attachment, file["id"])
        if not row or row.project != pid or row.author != user.id or row.digest != file.get("digest"):
            raise HTTPException(403, "附件无效")
    values = dict(revision=rev+1, submitted=final, content=doc, stamp=now())
    if previous:
        change = await db.execute(update(Record).where(Record.id == key, Record.revision == rev,
                                                       Record.submitted == False).values(**values))
        if not change.rowcount:
            raise HTTPException(409, "版本冲突")
    elif rev == 0:
        db.add(Record(id=key, case=cid, author=user.id, username=user.username, project=pid, **values))
    else:
        raise HTTPException(409, "草稿版本错误")
    try:
        await db.flush()
        result = {"revision": rev+1}
        if final:
            from app.api.v1.v3 import mark_v3_case, MarkRequest
            steps = doc.get("steps", [])
            if not steps or any(not s.get("actual","").strip() or s.get("state") not in ("passed","blocked","failed") for s in steps):
                raise HTTPException(400, "请记录各步骤的实际情况及结论，未执行步骤可标阻塞并写明原因")
            states = {s["state"] for s in steps}
            mark = "failed" if "failed" in states else "blocked" if "blocked" in states else "passed"
            note = "手工批次 "+key+" "+str(doc.get("note",""))[:300]
            await mark_v3_case(pid, cid, MarkRequest(mark=mark, note=note), db, user)
        else:
            await db.commit()
        return ok(result)
    except IntegrityError:
        await db.rollback()
        raise HTTPException(409, "记录已存在")


@router.post("/files")
async def upload(pid: int, file: UploadFile, db: AsyncSession = Depends(get_db), user=Depends(writer)):
    await access(pid,user,db)
    data = await file.read(5242881)
    name = (file.filename or "")[-150:]
    ext = name.lower().split(".")[-1]
    signatures = {"png":b"\x89PNG","jpg":b"\xff\xd8","jpeg":b"\xff\xd8","pdf":b"%PDF","txt":b"","log":b""}
    if not data or len(data)>5242880 or ext not in signatures or not data.startswith(signatures[ext]):
        raise HTTPException(400,"仅支持 5 MiB 内 PNG、JPEG、PDF、TXT、LOG")
    info = dict(id=uuid.uuid4().hex,name=name,digest=hashlib.sha256(data).hexdigest())
    db.add(Attachment(**info,project=pid,author=user.id,data=data))
    await db.commit()
    return ok(info)


@router.get("/files/{fid}")
async def download(pid:int,fid:str,db:AsyncSession=Depends(get_db),user=Depends(get_current_user)):
    await access(pid,user,db)
    row=await db.get(Attachment,fid)
    if not row or row.project!=pid:
        raise HTTPException(404,"附件不存在")
    if row.author!=user.id:
        docs=(await db.execute(select(Record.content).where(Record.project==pid,Record.submitted==True))).scalars()
        if not any(f.get("id")==fid for doc in docs for f in doc.get("files",[])):
            from app.models.entities import WorkspaceCatalog
            catalog=(await db.execute(select(WorkspaceCatalog).where(WorkspaceCatalog.project_id==pid))).scalar_one_or_none()
            bugs=(catalog.payload or {}).get("defects",[]) if catalog else []
            if not any(f.get("id")==fid and f.get("digest")==row.digest
                       for bug in bugs for f in (((bug.get("evidence") or {}).get("manual") or {}).get("attachments") or [])):
                raise HTTPException(403,"草稿附件不可访问")
    return Response(row.data,media_type="application/octet-stream",headers={"Content-Disposition":"attachment","Cache-Control":"no-store"})

def sources(pid, env, user):
    config=json.loads(os.environ.get("QA_LOG_SOURCES","{}"))
    items=config.get(str(pid),{}).get(env,{})
    if not items and env=="LOCAL":
        items={k+"-"+n:dict(kind=k,sample=True) for k in ("Docker","K8s","数据库日志") for n in ("A","B")}
    return {k:v for k,v in items.items() if v.get("sample") or user.username in v.get("users",[])}


@router.get("/sources")
async def choices(pid:int,env:str,db:AsyncSession=Depends(get_db),user=Depends(writer)):
    await access(pid,user,db)
    return ok([dict(name=n,kind=x["kind"],sample=x.get("sample",False)) for n,x in sources(pid,env,user).items()])


async def read_logs(source, seconds, limit):
    if source.get("sample"):
        return "INFO 示例订单 order-001 完成\nWARN 示例订单 order-002 等待确认"
    kind=source["kind"]
    if kind=="Docker":
        cmd=["docker","--context",source["context"],"logs","--since",str(seconds)+"s","--tail",str(limit),source["container"]]
    elif kind=="K8s":
        cmd=["kubectl","--context",source["context"],"-n",source["namespace"],"logs",source["pod"],"-c",source["container"],"--since="+str(seconds)+"s","--tail="+str(limit)]
        if source.get("previous"):
            cmd.append("--previous")
    elif kind=="数据库日志":
        with open(source["path"],"rb") as stream:
            stream.seek(max(0,os.fstat(stream.fileno()).st_size-65536))
            return stream.read(65536).decode("utf8","replace")
    else:
        raise ValueError()
    proc=await asyncio.create_subprocess_exec(*cmd,stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.STDOUT)
    try:
        data=bytearray()
        while len(data)<=65536:
            chunk=await proc.stdout.read(8192)
            if not chunk:
                break
            data.extend(chunk)
        if len(data)>65536 or await proc.wait():
            raise ValueError()
        return data.decode("utf8","replace")
    finally:
        if proc.returncode is None:
            proc.kill()
            await proc.communicate()


_gate=asyncio.Semaphore(4)


@router.post("/sources/query")
async def preview(pid:int,body:dict,db:AsyncSession=Depends(get_db),user=Depends(writer)):
    await access(pid,user,db)
    env=body.get("env","")
    options=sources(pid,env,user)
    names=body.get("names",[])
    if not names or len(names)>6 or not all(k in options for k in names):
        raise HTTPException(403,"未授权来源或环境不匹配")
    keyword=str(body.get("keyword",""))[:120]
    limit=max(1,min(500,int(body.get("limit",100))))
    seconds=max(1,min(3600,int(body.get("seconds",300))))
    results=[]
    for name in dict.fromkeys(names):
        source=options[name]
        item=dict(name=name,at=now(),sample=source.get("sample",False))
        try:
            async with _gate:
                raw=await asyncio.wait_for(read_logs(source,seconds,limit),8)
            lines=[line for line in raw.splitlines()[-limit:] if keyword.lower() in line.lower()]
            item["lines"]=[re.sub(r"(?i)(authorization|cookie|password|secret|token|api.key)[\"' ]*[:=].*",r"\1=***",line)[:600] for line in lines]
        except (ValueError,OSError,KeyError,asyncio.TimeoutError):
            item["error"]="来源不可用、超时或超过 64 KiB，请缩小范围"
        logging.getLogger("uvicorn.error").info("Log preview project=%s actor=%s env=%r source=%r status=%s",
                                                pid,user.id,env,name,"error" if "error" in item else "ok")
        results.append(item)
    return ok(results)
