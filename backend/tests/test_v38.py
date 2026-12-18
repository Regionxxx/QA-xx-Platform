from v3_support import v3_project as ctx


def test_journal(ctx):
    client,headers,pid=ctx
    base=f"/api/v1/projects/{pid}"
    ws=base+"/v3-workspace"
    payload=client.get(ws,headers=headers).json()["data"]["payload"]
    client.post(base+"/environments",headers=headers,json=dict(name="LOCAL",base_url="http://127.0.0.1:8012")).raise_for_status()
    c=payload["cases"][0]
    nodes=[dict(id=k,alias=k,part=k,config=dict(names=["Docker-A"],env="LOCAL")) for k in ("logOpen","logClose")]
    nodes[1]["config"].update(logRef="data.order",requireHit=True)
    c["dataset"]=dict(mode="static",rows=[dict(id=i,enabled=True,values=dict(order=i)) for i in ["O501","O502"]])
    c["orchestration"]=dict(nodes=nodes,edges=[dict(id="e",source="logOpen",target="logClose")])
    def run(code):
        saved=client.put(ws,headers=headers,json={"payload":payload})
        if code==400 and nodes[1].get("disabled"):
            assert saved.status_code==400
            return
        saved.raise_for_status()
        r=client.post(base+"/v3/cases/"+c["id"]+"/run",headers=headers,json=dict(mode="batch",first_row_trial=False))
        assert r.status_code==code,r.text[:350]
        return r.json()
    data=run(200)["data"]["run"]
    assert data["run_meta"]["mock_scenes"]
    assert len(data["results"])==2
    for i,row in enumerate(data["results"]):
        out=row["node_results"][-1]["extracted_vars"]
        assert out["count"]==1 and out["closed"]
        url=base+"/v34/journal/"+out["receipt"]
        reply=client.post(url,headers=headers,json={"q":"13800001234"})
        assert reply.status_code==200 and "13800001234" not in reply.text,reply.text[:240]
        events=reply.json()["data"]["events"]
        assert sum(e["match"] for e in events)==1
        hit=next(e for e in events if e["hit"])
        assert ("O501","O502")[i] in hit["text"]
        review=client.post(url,headers=headers,json=dict(selected=[hit["index"]],decision="确认相符"))
        assert review.json()["data"]["reviews"][0]["decision"]=="确认相符"
    nodes.insert(1,dict(id="bad",part="logRead",alias="bad",config=dict(env="LOCAL",names=["Docker-A"],logRef="data.missing")))
    c["orchestration"]["edges"]=[dict(id="e",source="logOpen",target="bad"),dict(id="e2",source="bad",target="logClose")]
    fail=run(200)["data"]["run"]["results"][0]
    assert fail["status"]=="failed"
    assert fail["node_results"][-1]["extracted_vars"]["closed"]
    nodes.pop(1)
    c["orchestration"]["edges"]=[dict(id="e",source="logOpen",target="logClose")]
    nodes[1]["disabled"]=True
    run(400)
    nodes[1]["disabled"]=False
    nodes[0]["config"]["names"]=["unknown"]
    run(400)


def test_cutoff_and_partial(monkeypatch):
    import asyncio
    from datetime import datetime, timezone, timedelta
    from app.services.v3_journal import collect, condition
    from app.api.v1 import records
    assert condition(dict(logRef="$input"),{},{},{"keyword":"O501"})=="O501"
    async def unavailable(source,seconds,limit):
        if source.get("fail"):
            raise asyncio.TimeoutError
        return "INFO O5010\nINFO O501\ntoken=hidden"
    monkeypatch.setattr(records,"read_logs",unavailable)
    ctx=dict(pid=1,sources={"A":dict(sample=True),"B":dict(fail=True)},env="LOCAL",remaining=9000,snapshots={})
    now=datetime.now(timezone.utc)
    def run():
        return asyncio.run(collect(ctx,dict(names=["A","B"]),["O501"],now,"正常结束",1,"end","trace"))
    result=run()
    assert result["collection"]=="部分采集" and result["count"]==1
    assert "hidden" not in str(ctx["snapshots"])
    ctx["cutoff"]=now-timedelta(seconds=1)
    assert run()["collection"]=="未采集"
