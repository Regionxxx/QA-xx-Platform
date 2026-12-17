"""Proposal lifecycle against a private SQLite project."""
from copy import deepcopy
from uuid import uuid4

from v3_support import v3_project as ctx  # noqa: F401


def account(client, role):
    name = role + uuid4().hex[:8]
    creds = dict(username=name, password="Pass123456")
    client.post("/api/v1/auth/register", json=dict(creds, email=name+"@qa.local", role=role)).raise_for_status()
    login = client.post("/api/v1/auth/login", json=creds).json()["data"]
    assert login["user"]["role"] == role
    return {"Authorization": "Bearer " + login["access_token"]}


def test_proposal_policy(ctx):
    c, owner, pid = ctx
    base = f"/api/v1/projects/{pid}"
    ai = base + "/v3/ai-mcp"
    tester, viewer = account(c, "tester"), account(c, "viewer")

    def workspace():
        return c.get(base + "/v3-workspace", headers=owner).json()["data"]["payload"]

    def propose(case, who=tester):
        return c.post(ai + "/proposals", headers=who, json={
            "title": "Order review", "requirement": "Check payment status", "proposed_case": case})

    tools = c.get(ai + "/manifest", headers=owner).json()["data"]["tools"]
    assert {t["name"] for t in tools} == {
        "v3_get_workspace_summary", "v3_list_interfaces", "v3_list_cases", "v3_get_case",
        "v3_create_case_proposal", "v3_list_proposals", "v3_get_proposal"}
    before = workspace()
    case = deepcopy(next(x for x in before["cases"] if x["id"] == "case-010"))
    assert propose(case, viewer).status_code == 403
    for kind in ("missing", "duplicate", "alias", "cycle", "empty", "rows", "nodes"):
        draft = deepcopy(case)
        graph = draft["orchestration"]
        nodes = graph["nodes"]
        if kind == "missing":
            nodes[0]["interface_id"] = "missing"
        elif kind == "duplicate":
            nodes[1]["alias"] = nodes[0]["alias"]
        elif kind == "alias":
            nodes[0]["alias"] = "invalid alias"
        elif kind == "cycle":
            graph["edges"].append(dict(id="reverse", source=nodes[-1]["id"], target=nodes[0]["id"]))
        elif kind == "empty":
            graph["nodes"] = []
        elif kind == "rows":
            draft["dataset"]["rows"] *= 21
        else:
            graph["nodes"] *= 6
        assert propose(draft).status_code == 400, kind

    case["dataset"].update(mode="dynamic", extraction={"sql": "SELECT 1"})
    case["unknown_field"] = "discard"
    proposal = propose(case).json()["data"]
    saved = proposal["proposed_case"]
    assert saved["dataset"]["mode"] == "static"
    assert not saved["dataset"]["extraction"]["sql"] and "unknown_field" not in saved
    assert workspace() == before
    url = ai + "/proposals/" + str(proposal["id"])
    assert c.post(url + "/approve", headers=tester, json={}).status_code == 403
    result = c.post(url + "/approve", headers=owner, json={}).json()["data"]
    assert result["proposal"]["before_snapshot"]
    assert c.post(url + "/approve", headers=owner, json={}).status_code == 409
    after = workspace()
    assert after["interfaces"] == before["interfaces"]
    assert after["cases"] == before["cases"] + [result["case"]]
    pid2 = propose(case).json()["data"]["id"]
    reject = f"{ai}/proposals/{pid2}/reject"
    other = account(c, "tester")
    assert c.post(reject, headers=other, json={"reason": "duplicate"}).status_code == 403
    assert c.post(reject, headers=tester, json={"reason": "duplicate"}).status_code == 200
    assert workspace() == after
