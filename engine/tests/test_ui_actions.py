import asyncio
import pytest

from engine.ui_runner.actions import execute, validate
from engine.tests.test_ui_runner import html_server_url


def action(*steps):
    return dict(name="UI", timeout=1200, inputs={}, steps=[dict(action="goto", value="/"), *steps])


@pytest.mark.parametrize("step", [
    dict(action="goto", value="//other"),
    dict(action="assert_text", selector="#msg", value="{{steps.missing}}"),
    dict(action="fill", selector="#username", value="{{inputs.missing}}"),
    dict(action="wait_ms", value="100000"),
    dict(action="click", selector=""),
    dict(action="unknown"),
])
def test_invalid_step(step):
    with pytest.raises(ValueError):
        validate(action(step))


def test_exact_number_and_immutable_attempts(html_server_url, tmp_path):
    def run(expected, name):
        folder=tmp_path/name
        folder.mkdir()
        spec=action(dict(action="fill",selector="#username",value="899"),
                    dict(action="click",selector="#btn-go"),
                    dict(action="assert_text",selector="#msg",value=expected),
                    dict(action="extract_text",selector="#msg",value="result"))
        return asyncio.run(execute(spec,{},html_server_url,folder))
    fail,outputs=run("99","first")
    assert fail["status"]=="failed" and not outputs
    assert fail["steps"][-1]["status"]=="skipped"
    shot=tmp_path/"first"/"4.png"
    before=shot.read_bytes()
    passed,outputs=run("Welcome 899","next")
    assert passed["status"]=="passed" and outputs["result"]=="Welcome 899"
    assert before and before==shot.read_bytes()


def test_disabled_output():
    with pytest.raises(ValueError):
        validate(action(dict(action="extract_text",selector="#msg",value="name",enabled=False),
                        dict(action="fill",selector="#username",value="{{steps.name}}")))
