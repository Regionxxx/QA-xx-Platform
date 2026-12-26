"""Environment-owned HTTP credentials and per-row session state."""
import asyncio
import json
import os
import re
import ssl
import time
from contextlib import asynccontextmanager
from urllib.parse import quote_plus

import httpx
from fastapi import HTTPException

from app.core.url_guard import validate_outbound_url


def profiles(pid, eid):
    try:
        config = json.loads(os.environ.get("QA_HTTP_PROFILES", "{}"))[f"{pid}:{eid}"]
    except KeyError:
        return {}
    except (TypeError, ValueError):
        raise HTTPException(503, "HTTP 服务端配置不可用") from None
    if not isinstance(config, dict):
        raise HTTPException(503, "HTTP 服务端配置无效")
    return config


def origin(url):
    target = httpx.URL(url)
    if target.userinfo or not target.host:
        raise ValueError("受管请求需要有效的目标来源")
    return target.scheme, target.host, target.port


def validate_session(opts, env):
    name = opts.get("profile")
    group = opts.get("cookie_group")
    if (name and not isinstance(name, str)) or (group and not isinstance(group, str)):
        raise ValueError("会话组和认证别名须为文本")
    if group and not re.fullmatch(r"[\w.-]{1,48}", str(group)):
        raise ValueError("会话组名称仅允许字母、数字、点、横线或下划线，最多 48 字符")
    if name and name not in getattr(env, "http_profiles", {}):
        raise ValueError("当前环境未授权此 HTTP 认证配置")
    profile = getattr(env, "http_profiles", {}).get(name) if name else None
    if name and (not isinstance(profile, dict) or not (profile.get("token_url") or profile.get("cert_file"))):
        raise ValueError("服务端认证配置无效")
    return profile


def tls_context(profile):
    try:
        context = ssl.create_default_context(cafile=profile.get("ca_file") or None)
        if profile.get("cert_file") or profile.get("key_file"):
            password = os.environ.get(profile.get("key_password_env") or "", "")
            context.load_cert_chain(profile["cert_file"], profile["key_file"], password=lambda: password)
        return context
    except (OSError, ValueError, TypeError, KeyError):
        raise ValueError("无法加载 TLS 证书，请核对服务端配置") from None


async def issue_token(profile, context):
    """OAuth client credentials. No token endpoint redirect or request logging."""
    try:
        url = profile["token_url"]
        validate_outbound_url(url)
        if origin(url)[0] != "https" or httpx.URL(url).fragment:
            raise ValueError()
        secret = os.environ[profile["client_secret_env"]]
        if not secret or not profile["client_id"]:
            raise ValueError()
        auth = httpx.BasicAuth(quote_plus(profile["client_id"]), quote_plus(secret))
        data = {"grant_type":"client_credentials"}
        if profile.get("scope"):
            data["scope"] = profile["scope"]
        started = time.monotonic()
        async with httpx.AsyncClient(verify=context, trust_env=False, timeout=10) as client:
            async with client.stream("POST", url, auth=auth, data=data) as resp:
                if resp.status_code != 200:
                    raise ValueError()
                buf = bytearray()
                async for piece in resp.aiter_bytes():
                    if len(buf) + len(piece) > 65536:
                        raise ValueError()
                    buf.extend(piece)
        payload = json.loads(buf)
        token = payload["access_token"]
        if str(payload["token_type"]).lower() != "bearer" or not re.fullmatch(r"[A-Za-z0-9._~+/-]+=*", token):
            raise ValueError()
        ttl = max(0, min(int(payload.get("expires_in", 0)), 86400))
        return token, started + ttl - min(30, ttl * .1)
    except (HTTPException, httpx.HTTPError, KeyError, ValueError, TypeError, OverflowError, RecursionError, UnicodeError):
        raise ValueError("OAuth2 客户端授权失败，请检查凭据、授权范围和令牌端点") from None


class RowSessions:
    def __init__(self):
        self.cookies = {}
        self.tokens = {}
        self.locks = {}

    @asynccontextmanager
    async def client(self, opts, profile, url, headers):
        name = opts.get("profile")
        group = opts.get("cookie_group")
        if not group and not name:
            async with httpx.AsyncClient(timeout=None, follow_redirects=False) as client:
                yield client
            return
        target = origin(url)
        key = (target, name, group)
        if "host" in headers or (group and "cookie" in headers):
            raise ValueError("受管来源不允许覆盖 Host，自动会话不允许手填 Cookie")
        if name:
            if not profile or target[0] != "https" or target != origin(profile.get("origin", "")):
                raise ValueError("认证配置仅限指定 HTTPS 来源")
            if profile.get("token_url") and "authorization" in headers:
                raise ValueError("使用 OAuth2 时请移除手填 Authorization")
        async with self.locks.setdefault(key, asyncio.Lock()):
            tls = tls_context(profile) if profile else True
            if profile and profile.get("token_url"):
                token, expiry = self.tokens.get(key, ("", 0))
                if time.monotonic() >= expiry:
                    token, expiry = await issue_token(profile, tls)
                    self.tokens[key] = token, expiry
                headers["authorization"] = "Bearer " + token
            async with httpx.AsyncClient(verify=tls, cookies=self.cookies.get(key), trust_env=False,
                                         timeout=None, follow_redirects=False) as client:
                try:
                    yield client
                finally:
                    if group:
                        self.cookies[key] = httpx.Cookies(client.cookies)

    def redact(self, response, url, opts, client):
        """Scrub managed headers and values reflected by a test endpoint."""
        key = origin(url), opts.get("profile"), opts.get("cookie_group")
        secrets = {c.value for jar in (self.cookies.get(key, httpx.Cookies()), client.cookies)
                   for c in jar.jar if c.value}
        if key in self.tokens:
            secrets.add(self.tokens[key][0])
        secrets = sorted(secrets, key=len, reverse=True)
        for name in list(response["headers"]):
            if name.lower() in ("set-cookie", "cookie", "authorization"):
                response["headers"][name] = "******"

        def clean(value):
            if isinstance(value, str):
                for secret in secrets:
                    if value == secret or len(secret) >= 6:
                        value = value.replace(secret, "******")
            elif isinstance(value, dict):
                return {k: clean(v) for k, v in value.items()}
            elif isinstance(value, list):
                return [clean(v) for v in value]
            return value

        for field in ("text", "json", "headers", "transfer"):
            response[field] = clean(response.get(field))
        if "_xml_bytes" in response:
            for secret in secrets:
                if len(secret) >= 6:
                    response["_xml_bytes"] = response["_xml_bytes"].replace(secret.encode(), b"******")
        if response["status_code"] == 401:
            self.tokens.pop(key, None)
