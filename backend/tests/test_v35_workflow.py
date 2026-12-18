import io
import json
import zipfile

from app.api.v1.records import correlate
from v3_support import v3_project as ctx


def test_trace_window():
    line = ["2026-12-18T09:00:00.012345678+08:00 trace=demo-001"]
    query = dict(trace="demo-001", point="2026-12-18T01:00:00Z")
    assert "匹配" in correlate(line, query, 60)
    assert "不一致" in correlate(line, dict(query, trace="demo"), 60)
    assert "候选" in correlate(line, dict(query, point="2026-12-18T01:00:00"), 60)
    query["point"] = "2026-12-18T01:00:50Z"
    assert "时钟偏差" in correlate(line, query, 60)
    assert "超出时间窗" in correlate(line, query, 10)


def test_workflow(ctx):
    client, h, pid = ctx
    root = f"/api/v1/projects/{pid}"
    client.get(root+"/v3-workspace", headers=h).raise_for_status()
    url = root+"/v34"
    draft = url+"/sessions/case-002/batch-35"
    bundle = url+"/bundle/batch-35"
    file = client.post(url+"/files", files={"file": ("sample.txt", b"original")}, headers=h).json()["data"]
    content = dict(files=[file], cause="环境故障", steps=[dict(actual="token=private", state="failed")])
    client.put(draft, json=dict(content=content, revision=0), headers=h).raise_for_status()
    assert client.get(bundle, headers=h).status_code == 404
    usage = dict(env="LOCAL", label="demo", session="batch-35")
    client.post(url+"/uses", json=usage, headers=h).raise_for_status()
    assert client.post(url+"/uses", json=dict(usage, label="Demo"), headers=h).status_code == 409
    desk = client.get(url+"/desk", headers=h).json()["data"]
    assert desk["drafts"][0]["id"] == "batch-35"
    client.post(url+"/uses/"+desk["uses"][0]["id"]+"/release", headers=h).raise_for_status()
    client.post(url+"/uses", json=usage, headers=h).raise_for_status()
    client.put(draft, json=dict(content=content, revision=1, submit=True), headers=h).raise_for_status()
    assert not client.get(url+"/desk", headers=h).json()["data"]["drafts"]
    with zipfile.ZipFile(io.BytesIO(client.get(bundle, headers=h).content)) as z:
        assert "files/1.txt" not in z.namelist()
        assert b"private" not in z.read("record.json")+z.read("steps.txt")
        assert json.loads(z.read("manifest.json"))[0]["sha256"] == file["digest"]
    with zipfile.ZipFile(io.BytesIO(client.get(bundle+"?originals=true", headers=h).content)) as z:
        assert z.read("files/1.txt") == b"original"
    report = client.get(root+"/v3/report", headers=h).json()["data"]
    assert '"cause": "环境故障"' in json.dumps(report, ensure_ascii=False)
