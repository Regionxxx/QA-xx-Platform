import hashlib
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from types import SimpleNamespace

import pytest
from v3_support import v3_project as ctx  # noqa: F401
from app.services.v3_exec import debug_interface, _execute_node_once


@pytest.fixture
def site():
    requests = []

    class Handler(BaseHTTPRequestHandler):
        def handle_request(self):
            body = self.rfile.read(int(self.headers.get("content-length", 0)))
            requests.append((self.path, body))
            status, mime, data = 200, "application/json", b'{"token":"synthetic-secret"}'
            if self.path == "/start":
                data = b'{"job":"42"}'
            elif self.path == "/status/42":
                data = b'{"state":"WAIT"}' if len(requests) < 4 else b'{"state":"READY"}'
            elif self.path == "/job":
                data = b'{"state":"WAIT"}' if len(requests) < 3 else b'{"state":"READY"}'
            elif self.path == "/go":
                status = 302
            elif self.path == "/long":
                mime, data = "text/plain", b"x"*9000 + b"END"
            elif self.path == "/pdf":
                mime, data = "application/pdf", b"%PDF-test"
            elif self.path == "/login":
                mime, data = "application/pdf", b"<html>login"
            elif self.path == "/empty":
                data = b""
            elif self.path == "/bad":
                status = 403
            elif self.path == "/drop":
                return
            elif self.path == "/large":
                data = b"x" * 2097153
            self.send_response(status)
            if status == 302:
                self.send_header("Location", "/pdf")
            self.send_header("Content-Type", mime)
            self.send_header("X-Result", "ok")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(data)

        do_POST = do_GET = do_HEAD = do_OPTIONS = handle_request

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield SimpleNamespace(base_url="http://127.0.0.1:%s" % server.server_port), requests
    finally:
        server.shutdown()
        thread.join()
        server.server_close()


def test_wire_and_evidence(ctx, site):
    client, headers, pid = ctx
    env, requests = site

    def run(path, **kwargs):
        return client.portal.call(debug_interface, dict(path=path, **kwargs), {}, env, {"part": "中 /", "id": "001"})

    r = run("/{{data.part}}", method="POST", body_type="form", query={"x": ["a", "", None]},
            transfer={"encode_path": True}, body={"f": ["{{data.id}}", "b", ""], "skip": None})
    assert r["status"] == "passed", r["error"]
    assert requests[-1] == ("/%E4%B8%AD%20%2F?x=a&x=", b"f=001&f=b&f=")
    assert "synthetic-secret" not in json.dumps(r)
    assert run("/long", assertions=[dict(type="body_contains", expected="END"),
                                     dict(type="header", expr="X-Result", expected="ok")])["status"] == "passed"
    assert run("/bad", assertions=[dict(type="response_time", operator="lte", expected=30000)])["status"] == "failed"
    assert run("/bad", assertions=[dict(type="status_code", expected=403)])["status"] == "passed"
    assert run("/", method="HEAD")["status"] == run("/", method="OPTIONS")["status"] == "passed"
    assert run("/large")["status"] == "failed"
    opts = dict(mode="file", mime="application/pdf", follow=True)
    r = run("/go", transfer=opts, assertions=[dict(type="sha256", expected=hashlib.sha256(b"%PDF-test").hexdigest())])
    assert r["status"] == "passed", r["error"]
    assert r["response"]["transfer"]["redirects"] == [302]
    for path in ["/login", "/", "/empty"]:
        assert run(path, transfer=opts)["status"] == "failed"


def test_upload_versions(ctx, site):
    client, headers, pid = ctx
    env, requests = site
    url = f"/api/v1/projects/{pid}/v34/http-assets"
    files = [client.post(url, headers=headers, files={"file": ("示例.txt", b)}).json()["data"]
             for b in (b"unique-one", b"")]
    assert len(client.get(url, headers=headers).json()["data"]) == 2
    rows = [dict(kind="file", name="f", value=f["id"]) for f in files]
    rows.insert(1, dict(kind="text", name="f", value="middle"))
    iface = dict(path="/submit", method="POST", body_type="multipart", body=rows)
    for project in (pid, pid+999):
        env.http_project = project
        result = client.portal.call(debug_interface, iface, {}, env, {})
        assert result["status"] == ("passed" if project == pid else "failed"), result["error"]
    assert len(requests) == 1
    body = requests[0][1]
    assert body.count(b'name="f"') == 3 and body.index(b"unique-one") < body.index(b"middle")
    assert "示例.txt".encode() in body


def test_bounded_query_and_submit(ctx, site):
    client, _, _ = ctx
    env, requests = site
    node = dict(id="submit", alias="submit", retry_count=3)
    opts = dict(poll_path="$.state", pending="WAIT", success="READY", failure="BAD", interval_ms=100)
    iface = dict(path="/job", transfer=opts)
    result = client.portal.call(debug_interface, iface, {}, env, {})
    assert result["status"] == "passed" and len(requests) == 3, result["error"]
    for path in ("/drop", "/submit"):
        submit = dict(method="POST", path=path, extractors=[dict(source="json", expr="$.missing", name="id")])
        r = client.portal.call(_execute_node_once, node, submit, env, {}, {}, {})
        assert r["attempt_count"] == 1 and r["status"] == "failed"
        assert ("未知" if path == "/drop" else "提取") in r["error"]
    assert len(requests) == 5
    for overrides, reason in [({"attempts": 1}, "耗尽"), ({"failure": "WAIT", "pending": "OTHER"}, "明确失败"),
                              ({"pending": "OTHER"}, "未知"), ({"deadline_ms": 100}, "时限")]:
        requests.clear()
        iface["transfer"] = {**opts, **overrides}
        result = client.portal.call(debug_interface, iface, {}, env, {})
        assert result["status"] == "failed" and reason in result["error"], result["error"]


def test_saved_workflow(ctx, site):
    client, headers, pid = ctx
    env, requests = site
    base = f"/api/v1/projects/{pid}"
    asset = client.post(base+"/v34/http-assets", headers=headers, files={"file": ("report.txt", b"demo")}).json()["data"]
    client.post(base+"/environments", headers=headers, json=dict(name="LOCAL", base_url=env.base_url)).raise_for_status()
    ws = base + "/v3-workspace"
    payload = client.get(ws, headers=headers).json()["data"]["payload"]
    case = next(c for c in payload["cases"] if c["id"] == "case-010")
    nodes = case["orchestration"]["nodes"][:3]
    case["orchestration"] = dict(nodes=nodes, edges=[
        dict(id=str(i), source=nodes[i]["id"], target=nodes[i+1]["id"]) for i in range(2)])
    configs = [
        dict(path="/start", method="POST", body_type="multipart",
             body=[dict(name="file", kind="file", value=asset["id"])],
             extractors=[dict(name="job", expr="$.job", source="json")]),
        dict(path="/status/{{nodes.submit.job}}", transfer=dict(poll_path="$.state", success="READY",
                                                               pending="WAIT", interval_ms=100)),
        dict(path="/pdf", transfer=dict(mode="file", mime="application/pdf")),
    ]
    for n, alias, cfg in zip(nodes, ("submit", "poll", "download"), configs):
        n.update(alias=alias, overrides={}, retry_count=0, delay_ms=0)
        iface = next(i for i in payload["interfaces"] if i["id"] == n["interface_id"])
        iface.update(method="GET", body_type="none", body=None, headers={}, query={}, assertions=[], extractors=[])
        iface.update(cfg)
    client.put(ws, headers=headers, json={"payload": payload}).raise_for_status()
    resp = client.post(base+"/v3/cases/case-010/run", headers=headers, json={"mode":"batch"})
    assert resp.status_code == 200, resp.text[:300]
    run = resp.json()["data"]["run"]
    assert run["status"] == "passed", [n.get("error") for n in run["results"][0]["node_results"]]
    assert [path for path, _ in requests] == ["/start"] + ["/status/42"]*3 + ["/pdf"]
    assert run["results"][0]["node_results"][-1]["response"]["transfer"]["size"] == 9
