from v3_support import v3_project as ctx  # noqa: F401


def test_v3_workspace_seed_report_and_manual_mark(ctx):
    client, headers, pid = ctx
    base = f"/api/v1/projects/{pid}"

    ws = client.get(f"{base}/v3-workspace", headers=headers)
    assert ws.status_code == 200, ws.text
    payload = ws.json()["data"]["payload"]
    assert len(payload["cases"]) == 10
    assert len(payload["interfaces"]) == 8
    assert len(payload["modules"]) == 10
    case_ids = {c["id"] for c in payload["cases"]}
    assert {"case-001", "case-004", "case-007", "case-009", "case-010"} <= case_ids

    rep = client.get(f"{base}/v3/report", headers=headers)
    assert rep.status_code == 200, rep.text
    metrics = rep.json()["data"]["metrics"]
    assert metrics["total"] == 10
    assert metrics["completed"] == 3
    assert metrics["incomplete"] == 7

    # Manual passed mark increments completed; empty blocked reason is rejected.
    mark = client.post(f"{base}/v3/cases/case-009/mark", headers=headers, json={"mark": "passed", "note": "api test"})
    assert mark.status_code == 200, mark.text
    assert mark.json()["data"]["case"]["status"] == "manual_passed"
    bad = client.post(f"{base}/v3/cases/case-005/mark", headers=headers, json={"mark": "blocked", "note": ""})
    assert bad.status_code == 400, bad.text
    rep2 = client.get(f"{base}/v3/report", headers=headers).json()["data"]
    assert rep2["metrics"]["completed"] == 4
    assert rep2["metrics"]["total"] == 10

    # Report filters.
    by_tester = client.get(f"{base}/v3/report", headers=headers, params={"tester": "no-such-tester"}).json()["data"]
    assert by_tester["metrics"]["total"] == 0
    by_module = client.get(f"{base}/v3/report", headers=headers, params={"module_id": "m-member-account"}).json()["data"]
    assert by_module["metrics"]["total"] == 2


def test_v3_public_adapter_registry(ctx):
    client, headers, pid = ctx
    res = client.get(f"/api/v1/projects/{pid}/v3/adapters", headers=headers)
    assert res.status_code == 200, res.text
    data = res.json()["data"]
    comps = {c["key"]: c for c in data["components"]}
    assert {"log_capture", "db_readonly", "evidence_defect", "ai_mcp"} <= set(comps)
    assert all(c["status"] in ("ready", "beta") for c in comps.values())
    adapters = {a["key"]: a for a in data["adapters"]}
    assert {"jmeter", "scheduler", "webhook", "jenkins", "screenshot"} <= set(adapters)
    assert all(a["status"] == "reserved" for a in adapters.values())
    jm = adapters["jmeter"]
    assert jm["phase"] == "P1"
    assert "input" in jm["contract"] and "output" in jm["contract"]
    assert jm["contract"]["input"]["jmx_path"]


def test_v3_readonly_sql_preview(ctx):
    client, headers, pid = ctx
    base = f"/api/v1/projects/{pid}"
    bad = client.post(f"{base}/v3/db/preview", headers=headers, json={"sql": "DELETE FROM v3_demo_seed_users"})
    assert bad.status_code == 400, bad.text
    multi = client.post(f"{base}/v3/db/preview", headers=headers, json={"sql": "SELECT 1; DROP TABLE users"})
    assert multi.status_code == 400, multi.text

    ok = client.post(
        f"{base}/v3/db/preview",
        headers=headers,
        json={"sql": "SELECT COUNT(*) AS cnt FROM v3_demo_seed_users"},
    )
    assert ok.status_code == 200, ok.text
    rows = ok.json()["data"]["rows"]
    assert rows and int(rows[0]["cnt"]) == 20


def test_v3_put_normalizes_debug_and_needs_retest(ctx):
    client, headers, pid = ctx
    base = f"/api/v1/projects/{pid}"
    payload = client.get(f"{base}/v3-workspace", headers=headers).json()["data"]["payload"]

    iface = next(i for i in payload["interfaces"] if i["id"] == "if-query-order")
    assert iface["debug_status"] == "needs_debug"

    # Simulate a debugged interface, then save a documentation-only change: debugged state survives.
    iface["debug_status"] = "debugged"
    iface["doc"] = iface["doc"] + " (doc-only change)"
    put1 = client.put(f"{base}/v3-workspace", headers=headers, json={"payload": payload})
    assert put1.status_code == 200, put1.text
    payload2 = put1.json()["data"]["payload"]
    iface2 = next(i for i in payload2["interfaces"] if i["id"] == "if-query-order")
    assert iface2["debug_status"] == "debugged"

    # Behavioral change invalidates the debug conclusion.
    iface2["path"] = "/api/v1/demo/v3/query-order/{{data.orderId}}"
    iface2["assertions"] = list(iface2["assertions"]) + [
        {"type": "response_time", "operator": "lte", "expected": 5000}
    ]
    put2 = client.put(f"{base}/v3-workspace", headers=headers, json={"payload": payload2})
    assert put2.status_code == 200, put2.text
    payload3 = put2.json()["data"]["payload"]
    iface3 = next(i for i in payload3["interfaces"] if i["id"] == "if-query-order")
    assert iface3["debug_status"] == "needs_debug"

    # Data change on an auto-passed case adds the needs-retest overlay while keeping its run status.
    passed = next(c for c in payload3["cases"] if c["status"] == "auto_passed")
    rows = passed["dataset"]["rows"]
    assert rows, "expected at least one data row on a data-driven passed case"
    first_values = rows[0]["values"]
    key = next(iter(first_values))
    first_values[key] = str(first_values[key]) + "__retest_probe__"
    put3 = client.put(f"{base}/v3-workspace", headers=headers, json={"payload": payload3})
    assert put3.status_code == 200, put3.text
    refreshed = next(c for c in put3.json()["data"]["payload"]["cases"] if c["id"] == passed["id"])
    assert refreshed["needs_retest"] is True
    assert refreshed["status"] == passed["status"]
