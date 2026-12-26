"""Bounded HTTP exchange for debug and orchestration."""
import hashlib
import json
import time
from email.message import Message
from urllib.parse import urlencode, urljoin

import httpx

from app.services.http_session import RowSessions
from app.services.http_protocols import STREAM_TYPES, read_stream
from app.core.database import AsyncSessionLocal
from app.core.url_guard import validate_outbound_url


def pairs(obj):
    return [(k, str(x)) for k, v in obj.items()
            for x in (v if isinstance(v, list) else [v]) if x is not None]


async def parts(rows, project):
    from app.api.v1.records import HttpAsset
    from sqlalchemy import select

    if not project or not isinstance(rows, list) or not 1 <= len(rows) <= 64:
        raise ValueError("请配置项目内的 multipart 字段（1–64 项）")
    files, summary = [], []
    total = 0
    async with AsyncSessionLocal() as db:
        for row in rows:
            name, value = row["name"], row["value"]
            if not name or "\n" in name or "\r" in name:
                raise ValueError("无效表单字段名")
            if row["kind"] == "file":
                a = (await db.execute(select(HttpAsset).where(
                    HttpAsset.project == project, HttpAsset.id == str(value)))).scalar_one_or_none()
                if not a:
                    raise ValueError("项目文件版本不存在或无权访问")
                total += a.size
                files.append((name, (a.name, a.data, a.mime)))
                summary.append(dict(field=name, version=a.id, size=a.size, sha256=a.digest))
            elif row["kind"] == "text":
                if value is not None:
                    total += len(str(value).encode())
                    files.append((name, (None, str(value))))
            else:
                raise ValueError("未知表单字段类型")
            if total > 16 * 1024 ** 2:
                raise ValueError("表单内容超过 16 MiB")
    if not files:
        raise ValueError("表单为空")
    return files, summary


async def exchange(method, url, headers, query, body, body_type, options=None, project=None, sessions=None, profile=None):
    opts = options or {}
    validate_outbound_url(url)
    headers = httpx.Headers({str(k): str(v) for k, v in headers.items()})
    if opts.get("mode") in ("xml", "soap") and body_type == "raw":
        headers.setdefault("content-type", "text/xml; charset=utf-8" if opts["mode"] == "soap"
                           else "application/xml; charset=utf-8")
    if opts.get("mode") in STREAM_TYPES:
        headers.setdefault("accept", STREAM_TYPES[opts["mode"]][0])
    request, uploads = {}, []
    if query:
        url = str(httpx.URL(url).copy_merge_params(httpx.QueryParams(pairs(query))))
    if body_type == "multipart":
        headers.pop("content-type", None)
        request["files"], uploads = await parts(body, project)
    elif body_type == "form":
        request["content"] = urlencode(pairs(body or {})).encode()
        headers.setdefault("content-type", "application/x-www-form-urlencoded")
    elif body_type == "raw":
        request["content"] = body if isinstance(body, str) else json.dumps(body, ensure_ascii=False)
    elif body_type != "none" and body is not None:
        request["json"] = body

    started = time.monotonic()
    redirects = []
    sessions = sessions or RowSessions()
    async with sessions.client(opts, profile, url, headers) as client:
        response = await _send(client, method, url, headers, request, opts, uploads, started, redirects)
        if opts.get("cookie_group") or opts.get("profile"):
            sessions.redact(response, url, opts, client)
        return response


async def _send(client, method, url, headers, request, opts, uploads, started, redirects):
    while True:
        async with client.stream(method, url, headers=headers, **request) as resp:
            if opts.get("follow") and resp.has_redirect_location:
                dest = urljoin(str(resp.url), resp.headers["location"])
                validate_outbound_url(dest)
                target = httpx.URL(dest)
                if (method not in ("GET", "HEAD") or len(redirects) >= 3 or target.userinfo
                        or (target.scheme, target.netloc) != (resp.url.scheme, resp.url.netloc)):
                    raise ValueError("仅允许 GET/HEAD 同源跳转，最多三次")
                redirects.append(resp.status_code)
                url = dest
                continue
            mime = resp.headers.get("content-type", "").split(";")[0].strip().lower()
            if opts.get("mode") in STREAM_TYPES:
                return await read_stream(resp, opts, mime, started, redirects, uploads)
            msg = Message()
            msg["Content-Disposition"] = resp.headers.get("content-disposition", "")
            filename = (msg.get_filename() or "").replace("\\", "/").split("/")[-1][:200]
            download = opts.get("mode") == "file" and method != "HEAD"
            limit = (32 if download else 2) * 1024 ** 2
            buf, digest, size = bytearray(), hashlib.sha256(), 0
            async for chunk in resp.aiter_bytes(65536):
                size += len(chunk)
                if size > limit:
                    raise ValueError(f"响应超过 {limit // 1048576} MiB，未完整读取")
                digest.update(chunk)
                buf.extend(chunk[:max(0, 4096-len(buf))] if download else chunk)
            meta = dict(size=size, sha256=digest.hexdigest(), mime=mime, filename=filename,
                        redirects=redirects, uploads=uploads, complete=True)
            error = None
            if download:
                prefix = bytes(buf).lstrip(b"\xef\xbb\xbf \r\n\t").lower()
                expected = str(opts.get("mime") or "").strip().lower()
                if not size:
                    error = "下载文件为空"
                elif "html" in mime or "json" in mime or prefix.startswith((b"<html", b"<!doctype html", b"{", b"[")):
                    error = "下载返回 HTML 或 JSON，请核对登录状态和业务响应"
                elif expected and mime != expected:
                    error = "下载 MIME 不符"
                elif mime == "application/pdf" and not prefix.startswith(b"%pdf-"):
                    error = "PDF 文件头不符"
            try:
                text = "" if download else buf.decode(resp.encoding or "utf-8", errors="replace")
            except LookupError:
                text = buf.decode("utf-8", errors="replace")
            try:
                parsed = json.loads(text)
            except (ValueError, RecursionError):
                parsed = None
            if opts.get("mode") in ("xml", "soap"):
                return dict(status_code=resp.status_code, headers=dict(resp.headers), text=text,
                            _xml_bytes=bytes(buf), json=None, transfer=meta, transfer_error=error,
                            duration_ms=round((time.monotonic()-started)*1000, 2))
            return dict(status_code=resp.status_code, headers=dict(resp.headers), text=text,
                        json=parsed, transfer=meta, transfer_error=error,
                        duration_ms=round((time.monotonic()-started)*1000, 2))
