from copy import deepcopy

from v3_support import v3_project as ctx


def test_disable_component_and_bind_mock(ctx):
    client, headers, pid = ctx
    url = f"/api/v1/projects/{pid}/v3-workspace"

    def load():
        return client.get(url, headers=headers).json()["data"]["payload"]

    def save(payload, code=200):
        reply = client.put(url, headers=headers, json={"payload":payload})
        assert reply.status_code == code, reply.text[:300]

    data = load()
    nodes = data["cases"][0]["orchestration"]["nodes"]
    nodes.append(dict(id="tool37", part="query", alias="lookup", disabled=True))
    save(data)
    data = load()
    nodes = data["cases"][0]["orchestration"]["nodes"]
    assert nodes[-1]["disabled"] is True
    data["mocks"] = [dict(id="scene37", interface_id=nodes[0]["interface_id"], name="模拟",
                          status=403, headers={}, body={}, version=1, delay=0, timeout=False)]
    nodes[0]["mock_id"] = "scene37"
    save(data)
    assert load()["cases"][0]["orchestration"]["nodes"][0]["mock_id"] == "scene37"
    for patch in [dict(disabled="true"), dict(mock_id="scene37"), dict(interface_id="invalid")]:
        invalid = deepcopy(data)
        invalid["cases"][0]["orchestration"]["nodes"][-1].update(patch)
        save(invalid, 400)
    nodes[-1]["disabled"] = False
    save(data)
    assert not load()["cases"][0]["orchestration"]["nodes"][-1]["disabled"]
