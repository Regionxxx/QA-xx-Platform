"""Capture boundary and lifecycle regression checks."""
import asyncio
from datetime import datetime, timezone
from time import perf_counter

import pytest
from fastapi import HTTPException

from v3_support import v3_project as ctx  # noqa: F401
from app.services import v3_exec
from app.services.v3_components import project_flow, scoped_nodes
from app.services.v3_report import build_daily_report


def region(edges, starts, stops):
    ids = set("".join(edges))
    nodes = {k: dict(id=k, components=(["start"] if k in starts else []) +
                     (["stop"] if k in stops else [])) for k in ids}
    graph = dict(node_by_id=nodes, runnable=list(nodes.values()),
                 out_edges={i: [b for a, b in edges if a == i] for i in ids})
    return scoped_nodes(graph)


def test_split_merge_and_serial():
    assert region(["ab", "ac", "bd", "cd", "de", "ef", "fg"], "ae", "df") == set("abcdef")


@pytest.mark.parametrize("edges,starts,stops", [
    (["ab", "ac"], "a", "b"), (["ab", "cb"], "a", "b"),
    (["ab", "bc", "cd"], "ab", "cd"), (["ab"], "", "b"), (["ab"], "a", ""),
])
def test_invalid_paths(edges, starts, stops):
    with pytest.raises(HTTPException):
        region(edges, starts, stops)


def test_tools_are_not_http_calls():
    nodes = [dict(id="a"), dict(id="b"), dict(id="s", part="start"),
             dict(id="t", part="stop"), dict(id="l", part="logs")]
    edges = [dict(source=a, target=b) for a, b in ["sa", "ab", "bt", "lb"]]
    case = dict(orchestration=dict(nodes=nodes, edges=edges))
    flow = project_flow(case)["orchestration"]
    assert len(flow["nodes"]) == 2 and flow["edges"] == [edges[1]]
    assert "components" not in nodes[0]
    edges.pop(0)
    with pytest.raises(HTTPException):
        project_flow(case)


def test_capture_process_budget(monkeypatch):
    cls = v3_exec._RunLogCollector
    a, b = [cls(capture=True, trace_id=x, started=perf_counter()) for x in ("a", "b")]
    try:
        a.emit("info", "node", "first")
        monkeypatch.setattr(v3_exec, "_LOG_PROCESS_BYTES", a.used)
        b.emit("info", "node", "second")
        b.emit("info", "node", "third")
        assert len(b.events) == 1 and "容量" in b.events[0]["message"]
        monkeypatch.setattr(v3_exec, "_LOG_SECONDS", 0)
        a.emit("info", "node", "late")
        assert "时间" in a.events[-1]["message"]
    finally:
        a.close()
        b.close()
    assert cls.active == cls.reserved == 0


@pytest.mark.asyncio
async def test_abort_releases_collector(monkeypatch):
    entered = asyncio.Event()

    async def wait_rows(*args, **kwargs):
        entered.set()
        await asyncio.Event().wait()

    monkeypatch.setattr(v3_exec, "resolve_run_rows", wait_rows)
    case = {"orchestration": {"nodes": [dict(id="n", alias="one", interface_id="i")], "edges": []}}
    task = asyncio.create_task(v3_exec.run_orchestration(case, [{"id": "i", "path": "/cancel"}], {}))
    await asyncio.wait_for(entered.wait(), 2)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert v3_exec._RunLogCollector.active == v3_exec._RunLogCollector.reserved == 0


def test_unpaired_draft_cannot_run(ctx):
    client, headers, pid = ctx
    base = f"/api/v1/projects/{pid}"
    ws = base + "/v3-workspace"
    data = client.get(ws, headers=headers).json()["data"]["payload"]
    case = next(c for c in data["cases"] if c["id"] == "case-001")
    case["orchestration"]["nodes"].append(dict(id="start-only", part="start", interface_id=""))
    client.put(ws, headers=headers, json={"payload": data}).raise_for_status()
    client.post(base+"/environments", headers=headers, json=dict(name="LOCAL", base_url="http://127.0.0.1:8014")).raise_for_status()
    r = client.post(base+"/v3/cases/case-001/run", headers=headers, json={"mode":"batch"})
    assert r.status_code == 400 and "结束采集" in r.text
    assert v3_exec._RunLogCollector.active == 0


def test_historical_export_has_no_future_execution():
    report = build_daily_report(
        cases=[dict(id="1", created_at="2026-12-10T00:00:00Z")], modules=[],
        events=[dict(case_id="1", to_status="failed", source="auto", created_at="2026-12-15T12:00:00Z"),
                dict(case_id="1", to_status="manual_passed", source="manual", created_at="2026-12-16T12:00:00Z")],
        selected_date="2026-12-15", now=datetime(2026,12,17,tzinfo=timezone.utc))
    assert report["cases"][0]["last_action"] == "2026-12-15 20:00:00"
    assert report["cases"][0]["action_type"] == "auto"
