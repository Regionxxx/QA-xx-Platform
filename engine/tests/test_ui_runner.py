from __future__ import annotations

import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from engine.ui_runner import run_ui_case

_DEMO_HTML = """<!doctype html>
<html>
<head><meta charset="utf-8"><title>QA UI Demo</title></head>
<body>
  <input id="username" placeholder="user" />
  <button id="btn-go" onclick="document.getElementById('msg').innerText='Welcome ' + document.getElementById('username').value">Submit</button>
  <div id="msg"></div>
</body>
</html>
"""


class _HtmlHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):  # noqa: A002
        return

    def do_GET(self):
        body = _DEMO_HTML.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


@pytest.fixture(scope="module")
def html_server_url():
    server = HTTPServer(("127.0.0.1", 0), _HtmlHandler)
    port = server.server_address[1]
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    yield f"http://127.0.0.1:{port}"
    server.shutdown()
    server.server_close()


def test_ui_runner_pass_and_failure_screenshot(html_server_url: str, tmp_path):
    res = run_ui_case(
        base_url=html_server_url,
        steps=[
            {"action": "goto", "value": "/"},
            {"action": "assert_title", "value": "QA UI Demo"},
            {"action": "fill", "selector": "#username", "value": "SDET"},
            {"action": "click", "selector": "#btn-go"},
            {"action": "assert_text", "selector": "#msg", "value": "Welcome SDET"},
        ],
        headless=True,
        screenshot_dir=str(tmp_path),
    )
    assert res["status"] == "passed"
    assert res["passed_steps"] == 5

    # Verify failure triggers automatic screenshot
    fail_res = run_ui_case(
        base_url=html_server_url,
        steps=[
            {"action": "goto", "value": "/"},
            {"action": "assert_title", "value": "NON_EXISTENT_TITLE"},
        ],
        headless=True,
        screenshot_dir=str(tmp_path),
    )
    assert fail_res["status"] == "failed"
    assert fail_res["failure_screenshot"] is not None
    assert (tmp_path / fail_res["failure_screenshot"]).exists()
