from __future__ import annotations

import json
import os
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# Point backend to an isolated test SQLite database before importing app
_REPO_ROOT = Path(__file__).resolve().parents[2]
_BACKEND_DIR = _REPO_ROOT / "backend"
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

_TEST_DB = Path(tempfile.mkdtemp(prefix="qa_regression_")) / "test.db"
if _TEST_DB.exists():
    _TEST_DB.unlink()

os.environ["QA_DATABASE_URL"] = f"sqlite+aiosqlite:///{_TEST_DB.as_posix()}"

from app.main import app  # noqa: E402


class _MockSUTHandler(BaseHTTPRequestHandler):
    orders = {}
    webhooks = []

    def log_message(self, format, *args):  # noqa: A002
        return

    def _send_json(self, status_code: int, payload: dict):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(length).decode("utf-8") if length else "{}"
        data = json.loads(raw)

        if self.path == "/api/v1/demo/login":
            self._send_json(200, {"code": 0, "data": {"access_token": "sut-tok-123", "user": data.get("username")}})
            return

        if self.path == "/api/v1/demo/orders":
            if self.headers.get("Authorization") != "Bearer sut-tok-123":
                self._send_json(401, {"detail": "unauthorized"})
                return
            oid = "ORD-E2E-001"
            order = {"order_id": oid, "product": data.get("product"), "status": "CREATED"}
            self.orders[oid] = order
            self._send_json(201, {"code": 0, "data": order})
            return

        if self.path == "/webhook":
            self.webhooks.append(data)
            self._send_json(200, {"received": True})
            return

        self._send_json(404, {"detail": "not found"})

    def do_GET(self):
        if self.path.startswith("/api/v1/demo/orders/"):
            if self.headers.get("Authorization") != "Bearer sut-tok-123":
                self._send_json(401, {"detail": "unauthorized"})
                return
            oid = self.path.rsplit("/", 1)[-1]
            order = self.orders.get(oid)
            if not order:
                self._send_json(404, {"detail": "order not found"})
                return
            self._send_json(200, {"code": 0, "data": order})
            return

        if self.path == "/webhook":
            self.webhooks.append(data)
            self._send_json(200, {"received": True})
            return

        self._send_json(404, {"detail": "not found"})


@pytest.fixture(scope="module")
def sut_base_url():
    server = HTTPServer(("127.0.0.1", 0), _MockSUTHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{port}"
    server.shutdown()
    server.server_close()


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as tc:
        yield tc
    if _TEST_DB.exists():
        try:
            _TEST_DB.unlink()
        except OSError:
            pass


def test_full_platform_e2e_flow(client: TestClient, sut_base_url: str):
    # 1. Health
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["data"]["status"] == "healthy"

    # 2. Register & Login
    r = client.post("/api/v1/auth/register", json={"username": "qa_lead", "password": "password123"})
    assert r.status_code == 200

    r = client.post("/api/v1/auth/login", json={"username": "qa_lead", "password": "password123"})
    assert r.status_code == 200
    token = r.json()["data"]["access_token"]
    auth_headers = {"Authorization": f"Bearer {token}"}

    # 3. Create Project & Environment
    r = client.post(
        "/api/v1/projects",
        json={"name": "云管核心业务线", "description": "E2E 演示项目"},
        headers=auth_headers,
    )
    assert r.status_code == 200
    project_id = r.json()["data"]["id"]

    r = client.post(
        f"/api/v1/projects/{project_id}/environments",
        json={
            "name": "TEST",
            "base_url": sut_base_url,
            "headers": {"X-Platform": "QA-xx-Platform"},
            "variables": {"demo_user": "qa_lead", "product_name": "ecs-4c8g"},
        },
        headers=auth_headers,
    )
    assert r.status_code == 200
    env_id = r.json()["data"]["id"]

    # 4. Create 3 chained API cases
    c1 = client.post(
        f"/api/v1/projects/{project_id}/api-cases",
        json={
            "name": "1-业务登录获取Token",
            "method": "POST",
            "path": "/api/v1/demo/login",
            "body": {"username": "{{demo_user}}"},
            "extractors": [{"name": "sut_token", "source": "json", "expr": "$.data.access_token"}],
            "assertions": [
                {"type": "status_code", "operator": "eq", "expected": 200},
                {"type": "jsonpath", "expr": "$.code", "operator": "eq", "expected": 0},
            ],
        },
        headers=auth_headers,
    ).json()["data"]["id"]

    c2 = client.post(
        f"/api/v1/projects/{project_id}/api-cases",
        json={
            "name": "2-携带Token创建订单",
            "method": "POST",
            "path": "/api/v1/demo/orders",
            "headers": {"Authorization": "Bearer {{sut_token}}"},
            "body": {"product": "{{product_name}}"},
            "extractors": [{"name": "order_id", "source": "json", "expr": "$.data.order_id"}],
            "assertions": [
                {"type": "status_code", "operator": "eq", "expected": 201},
                {"type": "jsonpath", "expr": "$.data.status", "operator": "eq", "expected": "CREATED"},
            ],
        },
        headers=auth_headers,
    ).json()["data"]["id"]

    c3 = client.post(
        f"/api/v1/projects/{project_id}/api-cases",
        json={
            "name": "3-查询订单详情校验",
            "method": "GET",
            "path": "/api/v1/demo/orders/{{order_id}}",
            "headers": {"Authorization": "Bearer {{sut_token}}"},
            "assertions": [
                {"type": "status_code", "operator": "eq", "expected": 200},
                {"type": "jsonpath", "expr": "$.data.product", "operator": "eq", "expected": "{{product_name}}"},
            ],
        },
        headers=auth_headers,
    ).json()["data"]["id"]

    # 5. Create Suite
    suite_id = client.post(
        f"/api/v1/projects/{project_id}/suites",
        json={"name": "订单核心冒烟回归", "case_ids": [c1, c2, c3]},
        headers=auth_headers,
    ).json()["data"]["id"]

    # 6. Execute Suite via real Pytest subprocess engine!
    exec_resp = client.post(
        "/api/v1/executions/run",
        json={"project_id": project_id, "env_id": env_id, "suite_id": suite_id, "use_pytest": True},
        headers=auth_headers,
    )
    assert exec_resp.status_code == 200
    report = exec_resp.json()["data"]
    assert report["status"] == "passed"
    assert report["total"] == 3
    assert report["passed"] == 3
    assert report["failed"] == 0
    assert len(report["details"]) == 3
    assert report["details"][1]["extracted_vars"]["order_id"] == "ORD-E2E-001"

    # 7. Check Dashboard Summary
    dash = client.get("/api/v1/dashboard/summary", headers=auth_headers).json()["data"]
    assert dash["project_count"] == 1
    assert dash["case_count"] == 3
    assert dash["suite_count"] == 1
    assert dash["report_count"] == 1
    assert dash["recent_pass_rate"] == 100.0

    # 8. Test OpenAPI Import into a fresh project
    p2_id = client.post(
        "/api/v1/projects",
        json={"name": "OpenAPI导入验证项目", "description": ""},
        headers=auth_headers,
    ).json()["data"]["id"]
    openapi_spec = client.get("/openapi.json").json()

    imp = client.post(
        f"/api/v1/projects/{p2_id}/api-cases/import-openapi",
        json={"spec": openapi_spec, "path_prefix": "/api/v1/demo"},
        headers=auth_headers,
    )
    assert imp.status_code == 200
    expected_count = 5 + 8  # original demo operations plus V3 membership flow
    assert imp.json()["data"]["created"] == expected_count

    # Re-importing without overwrite should skip every operation
    imp2 = client.post(
        f"/api/v1/projects/{p2_id}/api-cases/import-openapi",
        json={"spec": openapi_spec, "path_prefix": "/api/v1/demo", "overwrite": False},
        headers=auth_headers,
    )
    assert imp2.json()["data"]["skipped"] == expected_count

    imported_cases = client.get(f"/api/v1/projects/{p2_id}/api-cases", headers=auth_headers).json()["data"]
    paths = {c["path"] for c in imported_cases}
    assert "/api/v1/demo/orders/{{order_id}}" in paths
    assert len([path for path in paths if path.startswith("/api/v1/demo/v3/")]) == 8

    # 9. Test Phase 2 Scheduled Task + Webhook Alert + Dashboard Trend
    wh_url = f"{sut_base_url}/webhook"
    test_wh = client.post(
        "/api/v1/schedules/test-webhook",
        json={"webhook_type": "custom", "webhook_url": wh_url},
        headers=auth_headers,
    )
    assert test_wh.status_code == 200
    assert len(_MockSUTHandler.webhooks) == 1

    sched = client.post(
        f"/api/v1/projects/{project_id}/schedules",
        json={
            "name": "每5分钟核心冒烟巡检",
            "suite_id": suite_id,
            "env_id": env_id,
            "cron_expr": "*/5 * * * *",
            "is_enabled": True,
            "retry_count": 1,
            "webhook_type": "custom",
            "webhook_url": wh_url,
            "notify_on": "always",
        },
        headers=auth_headers,
    )
    assert sched.status_code == 200
    sched_id = sched.json()["data"]["id"]

    trig = client.post(f"/api/v1/schedules/{sched_id}/trigger", headers=auth_headers)
    assert trig.status_code == 200
    assert trig.json()["data"]["report_id"] is not None
    assert len(_MockSUTHandler.webhooks) == 2
    assert _MockSUTHandler.webhooks[-1]["event"] == "qa_execution_finished"

    dash2 = client.get("/api/v1/dashboard/summary", headers=auth_headers).json()["data"]
    assert dash2["active_schedule_count"] == 1
    assert len(dash2["trend"]) >= 2

    dash_p2 = client.get(f"/api/v1/dashboard/summary?project_id={p2_id}", headers=auth_headers).json()["data"]
    assert dash_p2["case_count"] == expected_count
    assert dash_p2["report_count"] == 0

    # 10. Test Phase 4 Performance Load Test + Locustfile Export
    perf_task = client.post(
        f"/api/v1/projects/{project_id}/perf-tasks",
        json={
            "name": "登录压测验证",
            "method": "POST",
            "target_url": f"{sut_base_url}/api/v1/demo/login",
            "body": {"username": "perf_bot"},
            "users": 4,
            "duration_seconds": 2,
            "spawn_rate": 4,
        },
        headers=auth_headers,
    )
    assert perf_task.status_code == 200
    perf_id = perf_task.json()["data"]["id"]

    perf_run = client.post(f"/api/v1/perf-tasks/{perf_id}/run", headers=auth_headers)
    assert perf_run.status_code == 200
    perf_data = perf_run.json()["data"]
    assert perf_data["total_requests"] > 0
    assert perf_data["error_rate"] == 0.0
    assert perf_data["rps"] > 0

    locust_resp = client.get(f"/api/v1/perf-tasks/{perf_id}/locustfile", headers=auth_headers)
    assert locust_resp.status_code == 200
    assert "class QALoadUser(HttpUser):" in locust_resp.json()["data"]["content"]

    # 11. Test Phase 5 CI/CD Quality Gate
    gate_resp = client.post(
        "/api/v1/ci/gate",
        json={"project_id": project_id, "env_id": env_id, "suite_id": suite_id, "min_pass_rate": 100.0},
        headers=auth_headers,
    )
    assert gate_resp.status_code == 200
    assert gate_resp.json()["data"]["gate_passed"] is True

    # 12. Test RBAC 4-Role Access Control (viewer gets 403 on write/admin endpoints)
    me_admin = client.get("/api/v1/auth/me", headers=auth_headers).json()["data"]
    assert me_admin["role"] == "admin"

    viewer_reg = client.post(
        "/api/v1/auth/register",
        json={"username": "pm_viewer", "password": "password123", "role": "viewer"},
    )
    assert viewer_reg.status_code == 200
    viewer_id = viewer_reg.json()["data"]["id"]
    viewer_tok = client.post(
        "/api/v1/auth/login",
        json={"username": "pm_viewer", "password": "password123"},
    ).json()["data"]["access_token"]
    viewer_headers = {"Authorization": f"Bearer {viewer_tok}"}

    # Viewer can read projects & dashboard
    assert client.get("/api/v1/projects", headers=viewer_headers).status_code == 200
    assert client.get("/api/v1/dashboard/summary", headers=viewer_headers).status_code == 200
    # Viewer is blocked (403) from creating/deleting projects or listing users
    assert client.post("/api/v1/projects", json={"name": "非法项目"}, headers=viewer_headers).status_code == 403
    assert client.delete(f"/api/v1/projects/{project_id}", headers=viewer_headers).status_code == 403
    assert client.get("/api/v1/auth/users", headers=viewer_headers).status_code == 403
    # SEC-02: Viewer is also blocked (403) on suites, UI, perf, executions, debug, webhook test
    assert client.post(f"/api/v1/projects/{project_id}/suites", json={"name": "s", "case_ids": []}, headers=viewer_headers).status_code == 403
    assert client.post(f"/api/v1/projects/{project_id}/ui-cases", json={"name": "u"}, headers=viewer_headers).status_code == 403
    assert client.post(f"/api/v1/projects/{project_id}/perf-tasks", json={"name": "p", "target_url": "http://x"}, headers=viewer_headers).status_code == 403
    assert client.post("/api/v1/executions/run", json={"project_id": project_id, "env_id": env_id, "suite_id": suite_id}, headers=viewer_headers).status_code == 403
    assert client.post("/api/v1/api-cases/debug", json={"path": "/health"}, headers=viewer_headers).status_code == 403
    assert client.post("/api/v1/schedules/test-webhook", json={"webhook_type": "custom", "webhook_url": wh_url}, headers=viewer_headers).status_code == 403

    # SEC-01: Self-registration cannot claim admin role
    fake_admin = client.post(
        "/api/v1/auth/register",
        json={"username": "wannabe_admin", "password": "password123", "role": "admin"},
    )
    assert fake_admin.status_code == 200
    assert fake_admin.json()["data"]["role"] == "tester"

    # SEC-05: Screenshot requires auth & report redacts Authorization header
    assert client.get("/api/v1/ui-screenshots/nonexistent.png").status_code == 401
    assert report["details"][1]["request_snapshot"]["headers"]["Authorization"] == "******"

    # DATA-01: Cross-project env_id rejected on execution
    cross_exec = client.post(
        "/api/v1/executions/run",
        json={"project_id": p2_id, "env_id": env_id, "suite_id": suite_id},
        headers=auth_headers,
    )
    assert cross_exec.status_code == 400

    # Admin promotes viewer to sdet
    promo = client.patch(f"/api/v1/auth/users/{viewer_id}", json={"role": "sdet"}, headers=auth_headers)
    assert promo.status_code == 200
    assert promo.json()["data"]["role"] == "sdet"

    # 13. Test One-Click Demo Seeding (with {{$uuid}} & Data-Driven Dataset)
    seeded = client.post(
        "/api/v1/demo/seed",
        json={"target_base_url": sut_base_url},
        headers=auth_headers,
    )
    assert seeded.status_code == 200
    assert seeded.json()["data"]["report_status"] == "passed"
