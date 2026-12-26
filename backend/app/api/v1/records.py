"""Project-scoped manual sessions and read-only log adapters."""
import asyncio
import io
import zipfile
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


class HttpAsset(Base):
    __tablename__ = "http_assets"
    id: Mapped[str] = mapped_column(primary_key=True)
    project: Mapped[int]
    name: Mapped[str]
    mime: Mapped[str]
    size: Mapped[int]
    digest: Mapped[str]
    data: Mapped[bytes] = mapped_column(LargeBinary)


@router.get("/http-assets")
async def list_assets(pid: int, user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    await access(pid, user, db)
    a = HttpAsset
    rows = await db.execute(select(a.id, a.name, a.size, a.digest, a.mime).where(a.project == pid))
    return ok([dict(row._mapping) for row in rows])


@router.post("/http-assets")
async def store_asset(pid: int, file: UploadFile, user=Depends(writer), db: AsyncSession = Depends(get_db)):
    await access(pid, user, db)
    data = await file.read(5242881)
    if len(data) > 5242880:
        raise HTTPException(413, "单文件上限 5 MiB")
    name = re.sub(r'[\x00-\x1f"]', '_', (file.filename or "").replace("\\", "/").split("/")[-1])[:160]
    mime = file.content_type or ""
    if not re.fullmatch(r"[\w.+-]+/[\w.+-]+", mime):
        mime = "application/octet-stream"
    meta = dict(id=uuid.uuid4().hex, name=name or "file", size=len(data),
                digest=hashlib.sha256(data).hexdigest(), mime=mime)
    db.add(HttpAsset(project=pid, data=data, **meta))
    await db.commit()
    return ok(meta)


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
            cause = doc.get("cause","待研判")
            if cause not in ("产品失败","环境故障","数据问题","待研判"):
                raise HTTPException(400,"异常归因无效")
            note = "手工批次 ["+cause+"] "+key+" "+str(doc.get("note",""))[:300]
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
    # Keep the local crAPI sandbox usable without putting Docker credentials in
    # the workspace or requiring a machine-specific QA_LOG_SOURCES setting.
    # The source is read-only and limited to the current project user.
    if not items and env=="CRAPI_LOCAL":
        context=os.environ.get("QA_DOCKER_CONTEXT", "default")
        items={
            "crapi-web": dict(kind="Docker", sample=False, trace_required=True, context=context, container="crapi-web", users=[user.username]),
            "crapi-identity": dict(kind="Docker", sample=False, trace_required=True, context=context, container="crapi-identity", users=[user.username]),
        }
    return {k:v for k,v in items.items() if v.get("sample") or user.username in v.get("users",[])}


@router.get("/sources")
async def choices(pid:int,env:str,db:AsyncSession=Depends(get_db),user=Depends(writer)):
    await access(pid,user,db)
    return ok([dict(name=n,kind=x["kind"],sample=x.get("sample",False)) for n,x in sources(pid,env,user).items()])


async def read_logs(source, seconds, limit):
    if source.get("sample"):
        return now()+" INFO 示例订单 order-001 trace=demo-001 完成\n"+now()+" WARN 示例订单 order-002 等待确认\n"+now()+" INFO U101 O501 trace=test-501 13800001234 已支付\n"+now()+" INFO U102 O502 trace=test-502 待确认"
    kind=source["kind"]
    if kind=="Docker":
        cmd=["docker"]
        if source.get("context"):
            cmd.extend(["--context",source["context"]])
        cmd.extend(["logs","--timestamps","--since",str(seconds)+"s","--tail",str(limit),source["container"]])
    elif kind=="K8s":
        cmd=["kubectl","--context",source["context"],"-n",source["namespace"],"logs","--timestamps",source["pod"],"-c",source["container"],"--since="+str(seconds)+"s","--tail="+str(limit)]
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
    from app.services.v3_journal import phone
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
            item["lines"]=[phone.sub(lambda m:m[0][:3]+"****"+m[0][-4:],s) for s in item["lines"]]
            item["correlation"] = correlate(lines, body, seconds)
        except (ValueError,OSError,KeyError,asyncio.TimeoutError):
            item["error"]="来源不可用、超时或超过 64 KiB，请缩小范围"
        logging.getLogger("uvicorn.error").info("Log preview project=%s actor=%s env=%r source=%r status=%s",
                                                pid,user.id,env,name,"error" if "error" in item else "ok")
        results.append(item)
    return ok(results)

def parse_log_time(value):
    # Docker and Kubernetes can emit nanoseconds. Python 3.8 accepts 3 or 6 digits.
    normalized = re.sub(r"(?<=:\d\d)\.(\d+)", lambda m: "." + m[1][:6].ljust(6, "0"), value)
    return datetime.fromisoformat(normalized.replace("Z", "+00:00"))


def correlate(lines, body, seconds):
    trace = str(body.get("trace") or "").strip()
    point = str(body.get("point") or "")
    if not lines:
        return "无匹配日志"
    if not trace:
        return "候选 · 缺少 Trace ID"
    matches = [line for line in lines if re.search(r"(?<![\w-])"+re.escape(trace)+r"(?![\w-])",line)]
    if not matches:
        return "Trace ID 不一致"
    try:
        start = parse_log_time(point)
        if not start.tzinfo:
            raise ValueError()
    except ValueError:
        return "候选 · 缺少带时区的请求时间"
    offsets = []
    for line in matches:
        stamp = re.search(r"\d{4}-\d\d-\d\d[T ]\d\d:\d\d:\d\d(?:\.\d+)?(?:Z|[+-]\d\d:\d\d)",line)
        if stamp:
            try:
                moment = parse_log_time(stamp[0])
                offsets.append((moment-start).total_seconds())
            except ValueError:
                continue
    if not offsets:
        return "候选 · 日志缺少可识别的时区或时间"
    delta = min(offsets,key=abs)
    state = "超出时间窗" if abs(delta)>seconds else "检查时钟偏差" if abs(delta)>30 else "ID 与时间窗匹配"
    return f"{state} · 最近偏差 {delta:+.1f} 秒 · ID 命中 {len(matches)}/{len(lines)}"


class LogSnapshot(Base):
    __tablename__ = "qa_log_snapshots"
    id: Mapped[str] = mapped_column(primary_key=True)
    project: Mapped[int]
    run_id: Mapped[int]
    info: Mapped[dict] = mapped_column(JSON)


class LogReview(Base):
    __tablename__ = "qa_log_reviews"
    id: Mapped[str] = mapped_column(primary_key=True)
    snapshot: Mapped[str] = mapped_column(index=True)
    info: Mapped[dict] = mapped_column(JSON)


@router.post("/journal-stop/{key}")
async def cutoff(pid:int,key:str,db:AsyncSession=Depends(get_db),user=Depends(writer)):
    from app.services.v3_journal import active
    await access(pid,user,db)
    ctx=active.get((pid,user.id,key))
    if ctx is None:
        raise HTTPException(409,"运行尚未开始或已收尾")
    return ok(ctx.setdefault("cutoff",datetime.now(timezone.utc)).isoformat())


@router.post("/journal/{uid}")
async def journal(pid:int,uid:str,body:dict,db:AsyncSession=Depends(get_db),user=Depends(writer)):
    from app.services.v3_journal import phone, digest, secret
    await access(pid,user,db)
    snap = await db.get(LogSnapshot,uid)
    if not snap or snap.project != pid:
        raise HTTPException(404,"证据不存在")
    info = snap.info
    allowed = sources(pid,info["env"],user)
    if any(s["name"] not in allowed for s in info["sources"]):
        raise HTTPException(403,"来源权限已变更")
    if "decision" in body:
        ids = body.get("selected",[])
        note = str(body.get("note",""))[:300]
        if (body["decision"] not in ("确认相符","不相符","证据不足") or not isinstance(ids,list)
            or len(ids)>300 or any(type(i)!=int or not 0<=i<len(info["events"]) for i in ids)
            or (not ids and body["decision"]!="证据不足") or secret.search(note)):
            raise HTTPException(400,"请勾选依据，备注不得包含凭据")
        db.add(LogReview(id=uuid.uuid4().hex,snapshot=uid,info=dict(at=now(),actor=user.username,
            decision=body["decision"],selected=ids,note=phone.sub("***",note))))
        await db.commit()
    terms = str(body.get("q",""))[:180].split()
    events = []
    for i,e in enumerate(info["events"]):
        def matches(t):
            if phone.fullmatch(t):
                return digest(pid,t) in e["phones"]
            if body.get("exact"):
                return bool(re.search(r"(?<![a-zA-Z0-9_-])"+re.escape(t)+r"(?![a-zA-Z0-9_-])",e["text"],re.I))
            return t.lower() in e["text"].lower()
        events.append(dict(index=i,source=e["source"],text=e["text"],hit=e["hit"],match=all(map(matches,terms))))
    reviews = (await db.execute(select(LogReview).where(LogReview.snapshot==uid))).scalars()
    return ok(dict(info,events=events,run=snap.run_id,reviews=sorted([r.info for r in reviews],key=lambda r:r["at"],reverse=True)))


class DataUse(Base):
    __tablename__="qa_data_uses"
    id: Mapped[str]=mapped_column(primary_key=True)
    project: Mapped[int]
    active_key: Mapped[str]=mapped_column(unique=True, nullable=True)
    actor: Mapped[int]
    info: Mapped[dict]=mapped_column(JSON)


@router.get("/catalogs")
async def catalog_list(pid:int, env:str, db:AsyncSession=Depends(get_db), user=Depends(writer)):
    from app.services.v3_lookup import catalogs
    await access(pid,user,db)
    return ok({k:v["columns"] for k,v in catalogs(pid,env,user.username).items()})


@router.post("/lookup")
async def preview_lookup(pid:int, body:dict, db:AsyncSession=Depends(get_db), user=Depends(writer)):
    from app.services.v3_lookup import resolve, catalogs
    await access(pid, user, db)
    try:
        env = body.get("env","")
        result = await resolve(body["config"], body.get("row", {}), body.get("outputs", {}),
                        body.get("responses", {}), body.get("inputs", {}), catalogs(pid,env,user.username), env, preview=True)
        return ok(redact(result))
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        raise HTTPException(400, str(exc) if type(exc)==ValueError and not str(exc).isascii() else "检查字段和条件格式")


@router.get("/desk")
async def desk(pid:int, db:AsyncSession=Depends(get_db),user=Depends(get_current_user)):
    if user.role!="admin":
        project=await db.get(Project,pid)
        if not project or (project.owner_id!=user.id and user.username not in json.loads(os.getenv("QA_EVIDENCE_MEMBERS","{}")).get(str(pid),[])):
            return ok(dict(drafts=[],uses=[]))
    drafts=(await db.execute(select(Record).where(Record.project==pid,Record.author==user.id,Record.submitted==False).order_by(Record.stamp.desc()))).scalars()
    uses=(await db.execute(select(DataUse).where(DataUse.project==pid))).scalars()
    return ok(dict(drafts=[dict(id=r.id,case=r.case,title=r.content.get("title"),stamp=r.stamp,env=r.content.get("env")) for r in drafts],
                   uses=[dict(**u.info,id=u.id,canRelease=user.role=="admin" or u.actor==user.id) for u in uses]))


@router.post("/uses")
async def reserve(pid:int,body:dict,db:AsyncSession=Depends(get_db),user=Depends(writer)):
    await access(pid,user,db)
    env=str(body.get("env") or "").strip()
    label=str(body.get("label") or "").strip()
    key=body.get("session")
    record=await db.get(Record,key) if isinstance(key,str) else None
    if not record or record.project!=pid or record.author!=user.id or record.submitted or not env or not label or max(len(env),len(label))>120:
        raise HTTPException(400,"请选择自己的草稿并填写环境和脱敏数据标识")
    unique=hashlib.sha256(json.dumps([pid,env.casefold(),label.casefold()]).encode()).hexdigest()
    row=DataUse(id=uuid.uuid4().hex,project=pid,actor=user.id,active_key=unique,
                info=dict(env=env,label=label,session=key,case=record.case,actor=user.username,at=now()))
    db.add(row)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(409,"此环境的数据已占用，请先核对清理清单")
    return ok(True)


@router.post("/uses/{uid}/release")
async def release(pid:int,uid:str,db:AsyncSession=Depends(get_db),user=Depends(writer)):
    await access(pid,user,db)
    row=await db.get(DataUse,uid)
    if not row or row.project!=pid or (user.role!="admin" and row.actor!=user.id):
        raise HTTPException(403,"仅占用者或管理员可以确认清理")
    await db.execute(update(DataUse).where(DataUse.id==uid,DataUse.active_key!=None).values(
        active_key=None,info=dict(row.info,released=now(),releasedBy=user.username)))
    await db.commit()
    return ok(True)


def redact(value):
    if isinstance(value,list):
        return [redact(i) for i in value]
    if isinstance(value,dict):
        return {k:("***" if re.search("token|password|secret|cookie|authorization",k,re.I) else redact(v)) for k,v in value.items()}
    if isinstance(value,str):
        value=re.sub(r"(?i)(authorization|cookie|password|secret|token|api.key|密码)[\"' ]*[:=：].*",r"\1=***",value)
        return re.sub(r"(?<!\d)1\d{10}(?!\d)","[手机号]",value)
    return value


@router.get("/bundle/{key}")
async def bundle(pid:int,key:str,originals:bool=False,db:AsyncSession=Depends(get_db),user=Depends(get_current_user)):
    await access(pid,user,db)
    record=await db.get(Record,key)
    if not record or record.project!=pid or not record.submitted:
        raise HTTPException(404,"仅可导出已提交批次")
    if originals and user.role!="admin" and user.id!=record.author:
        raise HTTPException(403,"仅管理员和本批次执行人可导出原件")
    output=io.BytesIO()
    with zipfile.ZipFile(output,"w",zipfile.ZIP_DEFLATED) as z:
        doc=redact(record.content)
        data=dict(case=record.case,batch=key,actor=record.username,submitted=record.stamp,content=doc)
        z.writestr("record.json",json.dumps(data,ensure_ascii=False,indent=2))
        z.writestr("steps.txt","\n\n".join(f"{i}. "+json.dumps(s,ensure_ascii=False,indent=2) for i,s in enumerate(doc["steps"],1)))
        manifest=[]
        size=0
        for i,f in enumerate(record.content.get("files",[]),1):
            row=await db.get(Attachment,f["id"])
            if not row or row.project!=pid or row.author!=record.author or hashlib.sha256(row.data).hexdigest()!=row.digest or row.digest!=f["digest"]:
                raise HTTPException(409,"附件完整性检查失败")
            path=f"files/{i}."+row.name.split(".")[-1].lower()
            manifest.append(dict(name=redact(row.name),sha256=row.digest,path=path if originals else None))
            if originals:
                size+=len(row.data)
                if size>32*1024*1024:
                    raise HTTPException(413,"原件超过 32 MiB，请单独下载")
                z.writestr(path,row.data)
        z.writestr("manifest.json",json.dumps(manifest,ensure_ascii=False,indent=2))
    return Response(output.getvalue(),media_type="application/zip",headers={"Cache-Control":"no-store"})
