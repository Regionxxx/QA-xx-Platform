import pytest
from fastapi import HTTPException
from app.services.v3_components import bind_journals


def graph(edges):
    nodes=[dict(id=x,part="logOpen" if x in "ab" else "logClose") for x in "abAB"]
    nodes.extend([dict(id="x"),dict(id="y")])
    return dict(orchestration=dict(nodes=nodes,edges=[dict(source=a,target=b) for a,b in edges]))


def test_migrate_and_keep():
    c=graph(["ax","ay","xA","yA","bB"])
    bind_journals(c)
    assert [n["pairId"] for n in c["orchestration"]["nodes"][:4]]==list("abab")
    with pytest.raises(HTTPException):
        bind_journals(graph(["aB","bA"]),c)


@pytest.mark.parametrize("edges",[["aA"],["aA","bB","ax"],["aA","aB","bB"],["ab","bB","BA"],["ax","yx","xA","bB"],["ax","xy","yx","yA","bB"]])
def test_incomplete(edges):
    with pytest.raises(HTTPException):
        bind_journals(graph(edges))
