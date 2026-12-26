import asyncio
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Event, Thread

import pytest
from v3_support import v3_project as ctx  # noqa: F401

from app.services import v3_exec, v3_journal
from app.services.http_protocols import Events, graphql_error


@pytest.fixture(scope="module")
def server():
    release = Event()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            mime = "application/x-ndjson" if self.path.startswith("/lines") else "text/event-stream"
            self.send_header("Content-Type", mime)
            self.end_headers()
            if self.path == "/events":
                self.wfile.write(b":ping\r\n\r\nevent: update\r\ndata: one\r\ndata: two\r\n\r\ndata: [DONE]\r\n\r\n")
                self.wfile.flush()
                release.wait(3)
            elif self.path == "/heartbeat":
                for _ in range(60):
                    try:
                        self.wfile.write(b": heartbeat\n\n")
                        self.wfile.flush()
                    except OSError:
                        break
                    if release.wait(0.04):
                        break
            elif self.path == "/idle":
                self.wfile.write(b":ping\n\n")
                release.wait(3)
            elif self.path == "/lines":
                self.wfile.write(b'{"progress":1}\n{"status":"DONE","id":"003"}')
            elif self.path == "/lines/broken":
                self.wfile.write(b'{"status":"INIT"}\ninvalid\n')
            elif self.path == "/limit":
                self.wfile.write(b"data: a\n\ndata: b\n\n")
            else:
                self.wfile.write(b"data: [DONE]\n")

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            self.send_response(200)
            self.send_header("Content-Type", "application/graphql-response+json")
            self.end_headers()
            error = dict(message="unavailable", path=["item"], extensions=dict(code="MISSING"))
            response = dict(data={"id":body["variables"]["id"], "item":None}, errors=[error])
            self.wfile.write(json.dumps(response).encode())

    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    worker = Thread(target=srv.serve_forever, daemon=True)
    worker.start()
    try:
        yield {"base_url": "http://127.0.0.1:%s" % srv.server_port}
    finally:
        release.set()
        srv.shutdown()
        worker.join()
        srv.server_close()


def test_sse_byte_boundaries():
    meta = {}
    parser = Events(dict(mode="sse", end_value="[DONE]"), meta, 0)
    raw = "\ufeff: idle\r\n\r\nevent: msg\r\ndata: 你好\r\ndata: 会员\r\n\r\ndata: [DONE]\r\n\r\n"
    for byte in raw.encode():
        if parser.feed(bytes([byte])):
            break
    assert parser.events == [dict(event="msg", data="你好\n会员"), dict(event="message", data="[DONE]")]
    assert meta["event_count"] == 2


def test_stream_real_wire(ctx, server):
    client = ctx[0]

    def run(path, **opts):
        config = dict(mode="sse", timeout_ms=1800, end_value="[DONE]")
        config.update(opts)
        iface = dict(method="GET", path=path, transfer=config,
                     extractors=[dict(name="first", source="json", expr="$.events[0].data")],
                     assertions=[dict(type="jsonpath", expr="$.count", expected=2)])
        return client.portal.call(v3_exec.debug_interface, iface, {}, server, {})

    result = run("/events")
    assert result["status"] == "passed", result["error"]
    assert result["extracted_vars"]["first"] == "one\ntwo"
    meta = result["response"]["transfer"]
    assert meta["complete"] and meta["first_event_ms"] >= meta["first_byte_ms"]
    result = run("/lines", mode="ndjson", end_path="$.status", end_value="DONE")
    assert result["status"] == "passed", result["error"]
    assert result["response"]["json"]["last"]["data"]["id"] == "003"
    result = run("/heartbeat", idle_ms=800, timeout_ms=1200)
    assert result["status"] == "failed" and "总时限" in result["error"]
    for path, opts, expected in [
        ("/idle", dict(idle_ms=100), "空闲超时"),
        ("/limit", dict(max_events=2), "事件上限"),
        ("/incomplete", {}, "流已断开"),
        ("/lines/broken", dict(mode="ndjson", end_path="$.status"), "无效 JSON"),
        ("/lines", {}, "Content-Type"),
    ]:
        result = run(path, **opts)
        assert result["status"] == "failed" and expected in result["error"], result
        assert not result["response"]["transfer"]["complete"]


def test_graphql_policies(ctx, server):
    client = ctx[0]
    iface = dict(method="POST", path="/graphql", body_type="json",
                 body=dict(query="query Item($id:ID!){ item(id:$id){id} }", variables=dict(id="{{data.id}}")),
                 assertions=[dict(type="jsonpath", expr="$.data.id", expected="007")])
    for policy, codes, status in [
        ("strict", "", "failed"), ("partial", "MISSING", "passed"),
        ("partial", "DENIED", "failed"), ("expected", "MISSING", "passed"),
    ]:
        iface["transfer"] = dict(mode="graphql", error_policy=policy, error_codes=codes)
        result = client.portal.call(v3_exec.debug_interface, iface, {}, server, {"id":"007"})
        assert result["status"] == status
        assert result["response"]["json"]["errors"][0]["path"] == ["item"]
        assert result["response"]["transfer"]["error_count"] == 1


@pytest.mark.parametrize("payload", [
    {"data":{"ok":True}}, {"errors":[{"message":"no code"}]},
    {"errors":[{"message":"a","extensions":{"code":"A"}},{"message":"b","extensions":{"code":"B"}}]},
    {"errors":"broken"}, None,
])
def test_expected_errors_are_required(payload):
    assert graphql_error({"json":payload}, dict(error_policy="expected", error_codes="A"))


def test_saved_stream_to_graphql(ctx, server):
    client, headers, pid = ctx
    base = f"/api/v1/projects/{pid}"
    client.post(base + "/environments", headers=headers, json=dict(name="protocols", **server)).raise_for_status()
    ws = base + "/v3-workspace"
    payload = client.get(ws, headers=headers).json()["data"]["payload"]
    case = next(c for c in payload["cases"] if c["id"] == "case-010")
    nodes = case["orchestration"]["nodes"][:2]
    case["orchestration"] = dict(nodes=nodes, edges=[
        dict(id="result", source=nodes[0]["id"], target=nodes[1]["id"])])
    configs = [
        dict(method="GET", path="/lines", body_type="none", body=None,
             transfer=dict(mode="ndjson", end_path="$.status", end_value="DONE"),
             extractors=[dict(name="id", source="json", expr="$.last.data.id")],
             assertions=[dict(type="jsonpath", expr="$.count", expected=2)]),
        dict(method="POST", path="/graphql", body_type="json",
             body=dict(query="query Item($id:ID!){item(id:$id){id}}", variables=dict(id="{{nodes.watch.id}}")),
             transfer=dict(mode="graphql", error_policy="partial", error_codes="MISSING"),
             extractors=[], assertions=[dict(type="jsonpath", expr="$.data.id", expected="003")]),
    ]
    for n, alias, config in zip(nodes, ("watch", "verify"), configs):
        n.update(alias=alias, overrides={}, retry_count=0, delay_ms=0)
        iface = next(i for i in payload["interfaces"] if i["id"] == n["interface_id"])
        iface.update(headers={}, query={}, **config)
    client.put(ws, headers=headers, json={"payload":payload}).raise_for_status()
    url = base + "/v3/cases/case-010/run"
    run = client.post(url, headers=headers, json={"mode":"batch"}).json()["data"]["run"]
    assert run["status"] == "passed", run["results"]
    iface["transfer"]["error_policy"] = "strict"
    client.put(ws, headers=headers, json={"payload":payload}).raise_for_status()
    failed = client.post(url, headers=headers, json={"mode":"batch"}).json()["data"]["run"]
    assert failed["status"] == "failed"
    prior = client.get(base + "/v3/runs/" + str(run["id"]), headers=headers).json()["data"]
    evidence = prior["run"]["results"][0]["node_results"]
    assert evidence[0]["response"]["transfer"]["event_count"] == 2
    assert evidence[1]["response"]["transfer"]["policy"] == "partial"
    assert evidence[1]["response"]["json"]["data"]["id"] == "003"


def test_preflight_protects_submit(monkeypatch):
    calls = []

    async def record(*args):
        calls.append(args)

    monkeypatch.setattr(v3_exec, "_do_http_request", record)
    case = dict(orchestration=dict(nodes=[dict(id=k, alias=k, interface_id=k) for k in ("post", "stream")],
                                   edges=[dict(id="edge",source="post",target="stream")]))
    interfaces = [dict(id="post", method="POST", path="/submit"),
                  dict(id="stream", path="/watch", transfer=dict(mode="sse", end_value=""))]
    with pytest.raises(v3_exec.V3PreflightError, match="结束值"):
        asyncio.run(v3_exec.run_orchestration(case, interfaces, {}))
    assert not calls


@pytest.mark.parametrize("config", [
    dict(transfer=dict(timeout_ms=0)),
    dict(assertions=[dict(type="invalid")]),
    dict(assertions=[dict(type="jsonpath", expr="$.ok", operator="invalid", expected=True)]),
    dict(assertions=[dict(type="xpath", expr=".//id")]),
    dict(transfer=dict(mode="xml"), extractors=[dict(source="xpath", name="x", expr=".//bad:id")]),
    dict(extractors=[dict(name="result", expr="")]),
    dict(assertions=[dict(type="jsonpath", expr="")]),
])
def test_invalid_downstream_blocks_all_requests(monkeypatch, config):
    calls = []
    async def record(*args, **kwargs):
        calls.append(args)
    monkeypatch.setattr(v3_exec, "_do_http_request", record)
    case = dict(orchestration=dict(nodes=[dict(id=k, alias=k, interface_id=k) for k in ("post", "check")],
                                   edges=[dict(id="edge", source="post", target="check")]))
    interfaces = [dict(id="post", method="POST", path="/submit"), dict(id="check", path="/check", **config)]
    with pytest.raises(v3_exec.V3PreflightError, match="check"):
        asyncio.run(v3_exec.run_orchestration(case, interfaces, {}))
    assert calls == []


def test_assertions_preserve_types_and_sql_columns(monkeypatch):
    async def query(*args, **kwargs):
        return dict(rows=[{"n": 1, "s": "003"}])
    monkeypatch.setattr(v3_exec, "execute_readonly_sql", query)
    rules = [dict(type="sql", sql="SELECT 1", column="s", expected="003"),
             dict(type="sql", sql="SELECT 1", column="missing", expected=1),
             dict(type="jsonpath", expr="$.ok", expected=0)]
    passed, results, sql = asyncio.run(v3_exec._evaluate_assertions(
        rules, {"status_code":200, "json":{"ok":False}}, {}))
    assert not passed and [r["passed"] for r in results] == [True, False, False]
    assert len(sql) == 2


def test_history_display_copy():
    old = [{"token":"abc", "text":"v3tok-abc 13812345678"}] * 65
    display = v3_exec.evidence_view(old)
    assert len(display) == 65 and display[-1] == {"token":"******", "text":"****** 138****5678"}
    assert old[0]["token"] == "abc" and "13812345678" in old[0]["text"]


def test_explicit_parameter_removal():
    base = dict(headers={"X-Test": "old", "X-Env": "old"}, query=dict(q=["a","b"], empty="", drop=None))
    assert v3_exec.effective_node_config(dict(overrides=dict(query={})), base)["query"] == base["query"]
    overrides = dict(headers={"x-test": "new"}, remove_headers=["x-env"], remove_query=["drop"], query={"q":"b"})
    cfg = v3_exec.effective_node_config(dict(overrides=overrides), base)
    assert cfg["query"] == {"q":"b", "empty":""}
    assert v3_exec._build_headers({"X-ENV":"fallback"}, cfg["headers"], ["x-env"]) == {"x-test":"new"}
    assert base["query"]["q"] == ["a","b"]


def test_cancel_closes_journal(monkeypatch):
    closed = []

    async def collect(ctx, source, terms, start, reason, *args):
        closed.append(reason)
        return dict(collection="成功", count=0)

    async def check():
        started = asyncio.Event()

        async def block(*args):
            started.set()
            await asyncio.sleep(60)

        monkeypatch.setattr(v3_exec, "_do_http_request", block)
        monkeypatch.setattr(v3_journal, "collect", collect)
        nodes = [dict(id="a", alias="a", part="logOpen", config=dict(names=["demo"],env="test")),
                 dict(id="b", alias="b", interface_id="api"),
                 dict(id="c", alias="c", part="logClose")]
        edges = [dict(id="ab",source="a",target="b"),dict(id="bc",source="b",target="c")]
        case = dict(id="run", _journal={"sources":{"demo":{}}},
                    orchestration=dict(nodes=nodes,edges=edges),
                    dataset=dict(mode="static",rows=[dict(id="row",enabled=True,values={})]))
        task = asyncio.create_task(v3_exec.run_orchestration(
            case, [dict(id="api", path="/report")], {"name":"test", "base_url":"http://127.0.0.1"}))
        await asyncio.wait_for(started.wait(), 2)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert closed == ["异常收尾"]

    asyncio.run(check())
