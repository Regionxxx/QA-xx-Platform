from v3_support import v3_project as ctx
from app.api.v1 import records


def test_manual(ctx):
    client,h,pid=ctx
    base=f"/api/v1/projects/{pid}"
    client.get(base+"/v3-workspace", headers=h).raise_for_status()
    url=base+"/v34/sessions/case-002"
    body={"revision":0,"content":{"steps":[{"state":"failed","actual":"review"}]}}
    key=url+"/manual-1"
    assert client.put(key,json=body,headers=h).status_code==200
    assert client.put(key,json=body,headers=h).json()["data"]["revision"]==1
    body["content"]["note"]="different"
    assert client.put(key,json=body,headers=h).status_code==409
    body.update(revision=1,submit=True)
    assert client.put(key,json=body,headers=h).status_code==200
    assert client.get(url,headers=h).json()["data"][0]["submitted"]
    body.update(revision=2,submit=False)
    assert client.put(key,json=body,headers=h).status_code==409


def test_attachments(ctx):
    client,h,pid=ctx
    url=f"/api/v1/projects/{pid}/v34/files"
    f=client.post(url,files={"file":("trace.log",b"test")},headers=h).json()["data"]
    assert client.get(url+"/"+f["id"],headers=h).content==b"test"
    assert client.post(url,files={"file":("doc.png",b"bad")},headers=h).status_code==400
    assert client.get(url+"/"+f["id"]).status_code==401


def test_sources(ctx,monkeypatch):
    client,h,pid=ctx
    url=f"/api/v1/projects/{pid}/v34/sources/query"
    calls=[]
    async def run(source,seconds,limit):
        calls.append(source["kind"])
        return "token=private"
    monkeypatch.setattr(records,"read_logs",run)
    r=client.post(url,headers=h,json={"env":"LOCAL","names":["Docker-A","K8s-A"]})
    assert calls==["Docker","K8s"] and "private" not in r.text
    assert client.post(url,headers=h,json={"env":"unknown","names":["Docker-A"]}).status_code==403
    assert len(calls)==2
