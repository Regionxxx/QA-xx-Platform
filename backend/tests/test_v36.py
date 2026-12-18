import pytest
from app.services.v3_lookup import lookup
from app.services.v3_exec import run_orchestration
from v3_support import v3_project as ctx


def component(alias, source, field, via, key):
    cfg = dict(source=source, rules=[dict(field=field, via=via, key=key, op="eq")],
               maps=[dict(field="id", name="code")])
    return dict(part="query", alias=alias, id=alias, config=dict(name=alias, lookup=cfg))


def test_conditions():
    cfg = component("find", "users", "tail", "input", "suffix")["config"]["lookup"]
    with pytest.raises(ValueError):
        lookup(cfg, {}, {}, {}, {})
    assert lookup(cfg, {}, {}, {}, {"suffix":"1234"}, True)["count"] == 2
    with pytest.raises(ValueError):
        lookup(cfg, {}, {}, {}, {"suffix":"1234"})
    assert lookup(cfg, {}, {}, {}, {"suffix":"1234", "__pick":"U102"})["values"]["code"] == "U102"
    with pytest.raises(ValueError):
        lookup(cfg, {}, {}, {}, {"suffix":"1234", "__pick":"U103"})
    cfg["many"] = True
    assert lookup(cfg, {}, {}, {}, {"suffix":"1234"})["values"]["code"] == ["U101","U102"]


@pytest.mark.asyncio
async def test_pipeline():
    nodes = [component("user", "users", "nickname", "row", "name"),
             component("order", "orders", "userId", "node", "user.code")]
    case = dict(id="test", orchestration=dict(nodes=nodes, edges=[dict(source="user", target="order")]),
                dataset=dict(mode="static", rows=[dict(id=name, enabled=True, values={"name":name})
                                                 for name in ["青禾","小青"]]))
    result = await run_orchestration(case, [], {}, mode="batch")
    assert [r["node_results"][1]["extracted_vars"] for r in result["row_results"]] == [{"code":"O501"},{"code":"O502"}]


def test_partial(ctx):
    client,h,pid=ctx
    base=f"/api/v1/projects/{pid}"
    client.post(base+"/environments", headers=h, json=dict(name="LOCAL", base_url="http://127.0.0.1:8017")).raise_for_status()
    w=client.get(base+"/v3-workspace",headers=h).json()["data"]["payload"]
    case=w["cases"][0]
    url=base+"/v3/cases/"+case["id"]+"/run"
    assert client.post(url,json={"mode":"single","selection":[]},headers=h).status_code==400
    node=component("search","resources","region","input","region")
    case["orchestration"]=dict(nodes=[node],edges=[])
    workspace=base+"/v3-workspace"
    saved=client.put(workspace,headers=h,json={"payload":w}).json()["data"]["payload"]
    reply=client.post(url,headers=h,json={"mode":"single","selection":["search"],"inputs":{"search":{"region":"west"}}})
    assert reply.status_code==200,reply.text
    assert reply.json()["data"]["rows"][0][0]["extracted_vars"]["code"]=="R03"
    assert client.get(workspace,headers=h).json()["data"]["payload"]==saved


@pytest.mark.asyncio
async def test_db_catalog(monkeypatch):
    from app.services.v3_lookup import catalogs,resolve
    import json
    spec=dict(users=["tester"],columns=["code"],sql="SELECT 'QA' AS code")
    monkeypatch.setenv("QA_LOOKUP_SOURCES",json.dumps({"1":{"LOCAL":{"catalog":spec}}}))
    assert not catalogs(1,"LOCAL","other")
    assert not catalogs(2,"LOCAL","tester")
    cfg=dict(env="LOCAL",source="db:catalog",rules=[dict(field="code",op="eq",via="fixed",key="QA")],
             maps=[dict(name="result",field="code")])
    result=await resolve(cfg,{},{},{},{},catalogs(1,"LOCAL","tester"),"LOCAL")
    assert result["values"]=={"result":"QA"}
    with pytest.raises(ValueError):
        await resolve(cfg,{},{},{},{},catalogs(1,"LOCAL","tester"),"OTHER")


def test_extract_response():
    cfg=dict(source="response",path="list.items",maps=[dict(field="enabled",name="flags")],many=True)
    result=lookup(cfg,{}, {}, {"list":{"items":[{"enabled":False},{"enabled":True}]}}, {})
    assert result["values"]["flags"]==[False,True]
