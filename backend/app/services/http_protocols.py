"""Application-level response checks shared by the HTTP workbench."""
import asyncio
import codecs
import json
import time

import httpx

from engine.api_runner.context import extract_jsonpath
from app.services.http_xml import namespaces


STREAM_TYPES = {
    "sse": ("text/event-stream",),
    "ndjson": ("application/x-ndjson", "application/ndjson"),
}


def validate_options(opts, method, mock):
    mode = opts.get("mode", "auto")
    if mode not in ("auto", "file", "graphql", "xml", "soap", *STREAM_TYPES):
        raise ValueError("响应处理方式无效")
    if opts.get("poll_path") and mode != "auto":
        raise ValueError("状态轮询仅支持普通 JSON 响应")
    if mode in ("xml", "soap"):
        namespaces(opts)
    if mode == "graphql":
        policy = opts.get("error_policy", "strict")
        if policy not in ("strict", "partial", "expected"):
            raise ValueError("GraphQL 错误策略无效")
        if policy != "strict" and not allowed_codes(opts):
            raise ValueError("请指定允许的 GraphQL 错误码")
    if mode in STREAM_TYPES:
        if mock or method == "HEAD":
            raise ValueError("流式验证需要真实响应体，不能用于 Mock 或 HEAD")
        if not 100 <= int(opts.get("idle_ms", 5000)) <= 120000:
            raise ValueError("流空闲时限须在 100–120000 ms 内")
        if not 1 <= int(opts.get("max_events", 50)) <= 500:
            raise ValueError("事件上限须在 1–500 范围内")
        if not str(opts.get("end_value") or "").strip():
            raise ValueError("流式响应必须配置结束值")
        if mode == "ndjson" and not opts.get("end_path"):
            raise ValueError("NDJSON 必须配置结束字段路径")


def allowed_codes(opts):
    return {s.strip() for s in str(opts.get("error_codes") or "").split(",") if s.strip()}


def graphql_error(response, opts):
    payload = response.get("json")
    if not isinstance(payload, dict):
        return "GraphQL 响应必须是 JSON 对象"
    errors = payload.get("errors", [])
    if not isinstance(errors, list) or any(not isinstance(e, dict) or not isinstance(e.get("message"), str)
                                          for e in errors):
        return "GraphQL errors 结构无效"
    codes = []
    for item in errors:
        ext = item.get("extensions")
        code = ext.get("code") if isinstance(ext, dict) else None
        codes.append(code if isinstance(code, str) else "")
    policy = opts.get("error_policy", "strict")
    meta = response.setdefault("transfer", {})
    meta.update(protocol="graphql", error_count=len(errors), policy=policy)
    data = payload.get("data")
    if data is not None and not isinstance(data, dict):
        return "GraphQL data 结构无效"
    if policy == "expected" and not errors:
        return "GraphQL 未返回预期错误"
    if errors and (policy == "strict" or not set(codes) <= allowed_codes(opts)):
        return "GraphQL 存在未预期的业务错误，请检查 errors 和 path"
    if policy != "expected" and not data:
        return "GraphQL 缺少有效 data"
    if policy == "partial" and errors and not any(value is not None for value in data.values()):
        return "GraphQL 部分成功策略要求至少一个非空数据字段"
    return None


class Events:
    """Split UTF-8 records independently of socket and HTTP chunk boundaries."""

    def __init__(self, opts, meta, started):
        self.mode = opts["mode"]
        self.path = opts.get("end_path")
        self.target = str(opts["end_value"])
        self.limit = int(opts.get("max_events", 50))
        self.events = []
        self.fields = []
        self.name = ""
        self.meta = meta
        self.started = started
        self.decoder = codecs.getincrementaldecoder("utf-8-sig")()
        self.tail = ""
        self.skip_lf = False

    def feed(self, chunk, final=False):
        text = self.decoder.decode(chunk, final=final)
        if self.skip_lf and text:
            if text.startswith("\n"):
                text = text[1:]
            self.skip_lf = False
        if text.endswith("\r"):
            self.skip_lf = True
        lines = (self.tail + text.replace("\r\n", "\n").replace("\r", "\n")).split("\n")
        self.tail = lines.pop()
        if final and self.mode == "ndjson" and self.tail:
            lines.append(self.tail)
        for line in lines:
            if self.mode == "ndjson":
                if line.strip() and self.emit(line):
                    return True
            elif not line:
                if self.fields and self.emit("\n".join(self.fields)):
                    return True
                self.fields.clear()
                self.name = ""
            else:
                key, _, value = line.partition(":")
                value = value[1:] if value.startswith(" ") else value
                if key == "data":
                    self.fields.append(value)
                elif key == "event":
                    self.name = value
        return False

    def emit(self, raw):
        try:
            data = json.loads(raw)
        except ValueError:
            if self.mode == "ndjson":
                raise ValueError("NDJSON 含无效 JSON 行") from None
            data = raw
        event = dict(event=self.name or "message", data=data)
        self.events.append(event)
        self.meta["event_count"] = len(self.events)
        if len(self.events) == 1:
            self.meta["first_event_ms"] = round((time.monotonic()-self.started)*1000, 2)
        if self.path:
            found, value = extract_jsonpath(data, self.path)
            if found and json.dumps(value, ensure_ascii=False) == self.target:
                return True
            if found and isinstance(value, str) and value == self.target:
                return True
        elif raw == self.target:
            return True
        if len(self.events) >= self.limit:
            raise ValueError("达到事件上限，未命中结束条件")
        return False


async def read_stream(resp, opts, mime, started, redirects, uploads):
    mode = opts["mode"]
    meta = dict(protocol=mode, mime=mime, size=0, event_count=0, complete=False,
                redirects=redirects, uploads=uploads)
    parser = Events(opts, meta, started)
    error = None
    try:
        if mime not in STREAM_TYPES[mode]:
            raise ValueError("流式响应 Content-Type 不符")
        chunks = resp.aiter_bytes().__aiter__()
        idle = int(opts.get("idle_ms", 5000)) / 1000
        while True:
            try:
                chunk = await asyncio.wait_for(chunks.__anext__(), idle)
            except StopAsyncIteration:
                if not parser.feed(b"", final=True):
                    raise ValueError("流已断开，未命中结束条件")
                break
            if chunk:
                if not meta["size"]:
                    meta["first_byte_ms"] = round((time.monotonic()-started)*1000, 2)
                meta["size"] += len(chunk)
                if meta["size"] > 2097152:
                    raise ValueError("流超过 2 MiB，未完整读取")
                if parser.feed(chunk):
                    break
        meta["complete"] = True
    except asyncio.TimeoutError:
        error = "流空闲超时，未命中结束条件"
    except (UnicodeError, RecursionError):
        error = "流数据编码或结构无效"
    except httpx.HTTPError:
        error = "流传输中断，未完整读取"
    except ValueError as exc:
        error = str(exc)
    events = parser.events
    payload = dict(count=len(events), events=events, last=events[-1] if events else None)
    return dict(status_code=resp.status_code, headers=dict(resp.headers), transfer=meta,
                transfer_error=error, json=payload, text=json.dumps(payload, ensure_ascii=False),
                duration_ms=round((time.monotonic()-started)*1000, 2))
