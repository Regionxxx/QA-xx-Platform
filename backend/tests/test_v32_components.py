from copy import deepcopy

import pytest
from fastapi import HTTPException

from v3_support import v3_project as ctx  # noqa: F401
from app.services import v3_exec
from app.services.v3_components import validate_assets, scoped_nodes


def test_folder_rules():
    payload = dict(interfaces=[], cases=[dict(folder_id="c")], folders=[
        dict(id="p", name="Release"), dict(id="c", name="Payments", parent_id="p")])
    validate_assets(payload)
    for key, value in (("parent_id", "c"), ("parent_id", "missing"), ("name", "a/b")):
        bad = deepcopy(payload)
        bad["folders"][0][key] = value
        with pytest.raises(HTTPException):
            validate_assets(bad)
    payload["folders"].pop()
    with pytest.raises(HTTPException):
        validate_assets(payload)


def test_component_scopes_do_not_leak_to_siblings():
    nodes = {k: dict(id=k) for k in "abcd"}
    nodes["b"]["components"] = ["start", "stop"]
    graph = dict(node_by_id=nodes, runnable=list(nodes.values()),
                 out_edges={"a": ["b", "c"], "b": ["d"], "c": ["d"], "d": []})
    assert scoped_nodes(graph) == {"b"}
    nodes["b"]["components"] = ["start"]
    with pytest.raises(HTTPException):
        scoped_nodes(graph)


def test_mock_never_sends_or_counts_as_real(ctx, monkeypatch):
    client, headers, pid = ctx
    base = f"/api/v1/projects/{pid}"
    ws = base + "/v3-workspace"
    payload = client.get(ws, headers=headers).json()["data"]["payload"]
    case = next(c for c in payload["cases"] if c["id"] == "case-010")
    payload["folders"] = [{"id": "orders", "name": "Orders"}]
    case["folder_id"] = "orders"
    node = case["orchestration"]["nodes"][0]
    case["orchestration"] = {"nodes": [node], "edges": []}
    node.update(mock_id="reg", components=["start", "logs", "stop"])
    iface = next(i for i in payload["interfaces"] if i["id"] == node["interface_id"])
    iface.update(assertions=[dict(type="status_code", operator="eq", expected=200)],
                 extractors=[dict(name="userId", source="json", expr="$.data.userId")])
    node["overrides"] = {}
    scene = dict(id="reg", name="Registered", interface_id=iface["id"], version=1, delay=1,
                 timeout=False, status=200, body={"data": {"userId": "synthetic"}}, headers={})
    def save():
        return client.put(ws, headers=headers, json={"payload": payload})
    assert save().status_code == 400
    payload["mocks"] = [scene]
    assert save().status_code == 200
    client.post(base+"/environments", headers=headers,
                json=dict(name="LOCAL", base_url="http://127.0.0.1:8012")).raise_for_status()
    calls = []

    async def record_request(*args):
        calls.append(args)
        raise AssertionError("unexpected network request")

    monkeypatch.setattr(v3_exec, "_do_http_request", record_request)
    def execute():
        response = client.post(base+"/v3/cases/case-010/run", headers=headers, json={"mode":"batch"})
        assert response.status_code == 200, response.text
        return response.json()["data"]

    data = execute()
    run = data["run"]
    assert run["status"] == "passed", run["results"]
    assert data["case"]["status"] != "auto_passed"
    assert not run["summary"].get("reverse_lit_interfaces")
    assert run["results"][0]["node_results"][0]["extracted_vars"]["userId"] == "synthetic"
    assert any(e["phase"] == "mock" and e["row_index"] == 1 for e in run["execution_logs"])
    assert run["run_meta"]["topology"]["nodes"][0]["id"] == node["id"]
    scene.update(timeout=True, version=2)
    assert save().status_code == 200
    assert execute()["run"]["status"] == "failed"
    old = client.get(base+f"/v3/runs/{run['id']}", headers=headers).json()["data"]["run"]
    assert old["run_meta"]["mock_scenes"][0]["version"] == 1
    report = client.get(base+"/v3/report", headers=headers).json()["data"]
    assert report["simulations"][0]["scenes"][0]["version"] == 2
    assert report["metrics"]["completed"] == 3
    assert calls == []
