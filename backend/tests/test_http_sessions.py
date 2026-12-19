"""HTTP session, XML and loopback mutual TLS integration tests."""
import asyncio
import base64
import json
import ssl
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from ipaddress import ip_address
from threading import Thread
from types import SimpleNamespace

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from v3_support import v3_project as ctx  # noqa: F401

from app.services import v3_exec
from app.services.http_session import RowSessions
from app.services.http_xml import parse_xml, SOAP


def certificates(folder):
    now = datetime.now(timezone.utc)
    paths = {}
    for name in ("ca", "server", "client"):
        key = ec.generate_private_key(ec.SECP256R1())
        subject = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, name)])
        if name == "ca":
            issuer, signer = subject, key
        cert = (x509.CertificateBuilder().subject_name(subject).issuer_name(issuer)
                .serial_number(x509.random_serial_number()).public_key(key.public_key())
                .not_valid_before(now - timedelta(days=1)).not_valid_after(now + timedelta(days=1))
                .add_extension(x509.BasicConstraints(ca=name=="ca", path_length=None), critical=True)
                .add_extension(x509.SubjectKeyIdentifier.from_public_key(key.public_key()), False)
                .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(signer.public_key()), False))
        if name == "server":
            cert = cert.add_extension(x509.SubjectAlternativeName([x509.IPAddress(ip_address("127.0.0.1"))]), False)
        crt, pem = folder/(name+".crt"), folder/(name+".key")
        crt.write_bytes(cert.sign(signer, hashes.SHA256()).public_bytes(serialization.Encoding.PEM))
        pem.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                          serialization.NoEncryption()))
        paths[name] = str(crt), str(pem)
    return paths


@pytest.fixture
def service(request, tmp_path):
    hits = []
    secure = getattr(request, "param", False)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            body = self.rfile.read(int(self.headers.get("content-length", 0)))
            auth = self.headers.get("authorization", "")
            cookie = self.headers.get("cookie", "")
            hits.append((self.path, auth, cookie, body))
            self.send_response(401 if self.path == "/deny" else 200)
            if self.path.startswith("/login"):
                self.send_header("Set-Cookie", "sid=session-alpha; HttpOnly; Path=/")
            if self.path == "/token":
                assert self.connection.getpeercert()
                data = json.dumps(dict(access_token="issued-example", token_type="Bearer", expires_in=60))
            elif self.path == "/xml":
                data = '<root xmlns:m="urn:test"><m:Value id="003">中文</m:Value><token>hidden-value</token></root>'
            elif self.path in ("/fault", "/soap"):
                child = "<s:Fault/>" if self.path == "/fault" else "<Result>ok</Result>"
                data = f'<s:Envelope xmlns:s="{SOAP["soap12"]}"><s:Body>{child}</s:Body></s:Envelope>'
            else:
                data = json.dumps(dict(ok=True, echo=auth))
            self.send_header("Content-Type", "application/xml" if data.startswith("<") else "application/json")
            self.end_headers()
            self.wfile.write(data.encode())

        do_POST = do_GET

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    url = ("https" if secure else "http") + f"://127.0.0.1:{server.server_port}"
    profiles = {}
    if secure:
        files = certificates(tmp_path)
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(*files["server"])
        context.verify_mode = ssl.CERT_REQUIRED
        context.load_verify_locations(files["ca"][0])
        server.socket = context.wrap_socket(server.socket, server_side=True)
        profiles["machine"] = dict(origin=url, ca_file=files["ca"][0], cert_file=files["client"][0],
                                   key_file=files["client"][1], token_url=url+"/token", client_id="qa",
                                   client_secret_env="QA_TEMP_SECRET", scope="report.read")
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield SimpleNamespace(base_url=url, http_profiles=profiles), hits
    finally:
        server.shutdown()
        thread.join()
        server.server_close()


def test_two_row_session_flow(service):
    env, hits = service
    case = dict(id="cookie-flow", dataset=dict(mode="static", rows=[
        dict(id=k, enabled=True, values={"user":k}) for k in ("one", "two")]),
        orchestration=dict(nodes=[dict(id=k, alias=k, interface_id=k) for k in ("login", "read")],
                           edges=[dict(id="edge",source="login",target="read")]))
    interfaces = [
        dict(id="login", method="POST", path="/login/{{data.user}}", transfer=dict(cookie_group="buyer")),
        dict(id="read", method="GET", path="/account", transfer=dict(cookie_group="buyer")),
    ]
    result = asyncio.run(v3_exec.run_orchestration(case, interfaces, env))
    assert result["status"] == "passed"
    assert [(h[0], h[2]) for h in hits] == [
        ("/login/one", ""), ("/account", "sid=session-alpha"),
        ("/login/two", ""), ("/account", "sid=session-alpha")]
    assert "session-alpha" not in json.dumps(result)


def test_cookie_scope_and_order(service):
    env, hits = service

    async def run():
        sessions = RowSessions()

        async def send(path, group, state):
            iface = dict(path=path, transfer={"cookie_group":group})
            return await v3_exec._execute_node_once(dict(id="a",alias="a"), iface, env, {}, {}, {}, sessions=state)

        r = await send("/login/start", "buyer", sessions)
        assert "session-alpha" not in json.dumps(r)
        await send("/account", "buyer", sessions)
        await send("/account", "other", sessions)
        await send("/account", "buyer", RowSessions())
        await send("/account", "", sessions)
        assert [h[2] for h in hits] == ["", "sid=session-alpha", "", "", ""]

    asyncio.run(run())


@pytest.mark.parametrize("service", [True], indirect=True)
def test_tls_and_oauth(service, monkeypatch):
    env, hits = service
    monkeypatch.setenv("QA_TEMP_SECRET", "local-fixture")

    async def run():
        state = RowSessions()

        async def send(path):
            iface = dict(method="POST", path=path, transfer={"profile":"machine"})
            return await v3_exec._execute_node_once(dict(id="a",alias="a",retry_count=3), iface, env,
                                                    {}, {}, {}, sessions=state)

        result = await send("/account")
        assert result["status"] == "passed", result["error"]
        for secret in ("issued-example", "local-fixture", "client.key"):
            assert secret not in json.dumps(result)
        await send("/deny")
        await send("/account")
        assert [h[0] for h in hits] == ["/token", "/account", "/deny", "/token", "/account"]
        assert hits[0][1] == "Basic " + base64.b64encode(b"qa:local-fixture").decode()
        assert b"grant_type=client_credentials" in hits[0][3]
        assert hits[1][1] == "Bearer issued-example"
        for key, (token, _) in state.tokens.items():
            state.tokens[key] = token, 0
        await send("/account")
        assert [h[0] for h in hits[-2:]] == ["/token", "/account"]
        assert (await send("https://127.0.0.1:1/other"))["status"] == "failed"
        assert len(hits) == 7
        del env.http_profiles["machine"]["key_file"]
        assert "TLS" in (await send("/account"))["error"]

    asyncio.run(run())


@pytest.mark.parametrize("service", [True], indirect=True)
def test_profile_alias_only(ctx, service, monkeypatch):
    env, hits = service
    client, headers, pid = ctx
    base = f"/api/v1/projects/{pid}"
    eid = client.post(base+"/environments", headers=headers, json=dict(name="tls",base_url=env.base_url)).json()["data"]["id"]
    monkeypatch.setenv("QA_TEMP_SECRET", "local-fixture")
    monkeypatch.setenv("QA_HTTP_PROFILES", json.dumps({f"{pid}:{eid}":env.http_profiles}))
    res = client.get(base+f"/v3/http-profiles?env_id={eid}", headers=headers)
    assert res.json()["data"] == [dict(name="machine", oauth=True, mtls=True)]
    ws = base+"/v3-workspace"
    payload = client.get(ws, headers=headers).json()["data"]["payload"]
    iface = payload["interfaces"][0]
    iface.update(transfer=dict(profile="machine"), path="/account", method="GET", body_type="none", body=None,
                 assertions=[], extractors=[], headers={}, query={})
    client.put(ws, headers=headers, json={"payload":payload}).raise_for_status()
    res = client.post(base+"/v3/interfaces/"+iface["id"]+"/debug", headers=headers, json=dict(env_id=eid))
    assert res.status_code == 200 and len(hits) == 2, res.text[:150]
    assert "issued-example" not in res.text and "client.key" not in res.text


def test_xml_and_fault(service):
    env, _ = service

    async def run():
        iface = dict(method="POST", path="/xml", body_type="raw", body="<doc/>",
                     transfer=dict(mode="xml",namespaces="m=urn:test"),
                     assertions=[dict(type="xpath",expr="./m:Value",expected="中文")],
                     extractors=[dict(source="xpath",expr=".//m:Value/@id",name="id")])
        result = await v3_exec.debug_interface(iface, {}, env, {})
        assert result["status"] == "passed" and result["extracted_vars"]["id"] == "003"
        assert "hidden-value" not in json.dumps(result)
        for path, expected, passed in [("/soap",False,True),("/fault",False,False),
                                       ("/fault",True,True),("/soap",True,False),("/xml",False,False)]:
            result = await v3_exec.debug_interface(dict(path=path,transfer=dict(mode="soap",expect_fault=expected)), {}, env, {})
            assert (result["status"] == "passed") == passed, result["error"]

    asyncio.run(run())


@pytest.mark.parametrize("content", ["<bad>", "<!DOCTYPE demo><demo/>", "<x>"*65 + "</x>"*65])
def test_xml_limits(content):
    with pytest.raises(ValueError):
        parse_xml(content)
