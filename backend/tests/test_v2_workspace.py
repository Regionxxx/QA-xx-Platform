from __future__ import annotations

import io
import json
import os
import sys
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

_REPO_ROOT = Path(__file__).resolve().parents[2]
_BACKEND_DIR = _REPO_ROOT / "backend"
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

_TEST_DB = Path(tempfile.mkdtemp(prefix="qa_regression_")) / "test.db"
os.environ.setdefault("QA_DATABASE_URL", f"sqlite+aiosqlite:///{_TEST_DB.as_posix()}")

from app.main import app  # noqa: E402


@pytest.fixture(scope="module")
def v2_client():
    with TestClient(app) as tc:
        yield tc
    for suffix in ("", "-wal", "-shm"):
        p = Path(f"{_TEST_DB}{suffix}")
        if p.exists():
            try:
                p.unlink()
            except OSError:
                pass


def _register_and_login(client: TestClient, username: str, password: str = "Pass123456") -> str:
    client.post(
        "/api/v1/auth/register",
        json={"username": username, "email": f"{username}@qa.local", "password": password},
    )
    res = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert res.status_code == 200, res.text
    return res.json()["data"]["access_token"]


def test_v2_workspace_persistence_and_rbac(v2_client: TestClient):
    user_tok = _register_and_login(v2_client, "v2_catalog_user")
    headers = {"Authorization": f"Bearer {user_tok}"}

    existing_projects = v2_client.get("/api/v1/projects", headers=headers).json()["data"]
    if existing_projects:
        pid = existing_projects[0]["id"]
    else:
        proj_res = v2_client.post(
            "/api/v1/projects",
            headers=headers,
            json={"name": "v2 Library Catalog Project", "description": "Module-centric v2 test"},
        )
        assert proj_res.status_code in (200, 201), proj_res.text
        pid = proj_res.json()["data"]["id"]

    # Initial GET returns has_saved = False
    r0 = v2_client.get(f"/api/v1/projects/{pid}/v2-workspace", headers=headers)
    assert r0.status_code == 200
    assert r0.json()["data"]["has_saved"] is False

    sample_catalog = {
        "modules": [{"id": "mod-bill", "code": "BILL", "name": "BILL · 订单计费"}],
        "cases": [{"id": "tc-1", "caseCode": "TC-BILL-0001", "title": "订单落库校验"}],
    }
    r_put = v2_client.put(
        f"/api/v1/projects/{pid}/v2-workspace",
        headers=headers,
        json={"payload": sample_catalog},
    )
    assert r_put.status_code == 200

    r1 = v2_client.get(f"/api/v1/projects/{pid}/v2-workspace", headers=headers)
    assert r1.status_code == 200
    assert r1.json()["data"]["has_saved"] is True
    assert r1.json()["data"]["payload"]["cases"][0]["caseCode"] == "TC-BILL-0001"


def test_v2_sql_probe_live_delta_and_readonly_guard(v2_client: TestClient):
    tok = _register_and_login(v2_client, "v2_sql_tester")
    headers = {"Authorization": f"Bearer {tok}"}

    # 1. Pre-order SQL snapshot on t_tenant_quota
    pre_res = v2_client.post(
        "/api/v1/v2/sql-probe",
        headers=headers,
        json={
            "sql": "SELECT tenant_id, order_count, vcpu_used FROM t_tenant_quota WHERE tenant_id = 'gov_tenant'",
            "variables": {},
            "read_only_guard": True,
        },
    )
    assert pre_res.status_code == 200, pre_res.text
    pre_row = pre_res.json()["data"]["rows"][0]

    # 2. Trigger real demo order creation (writes to t_cloud_orders & updates t_tenant_quota)
    order_res = v2_client.post(
        "/api/v1/demo/orders",
        headers={"Authorization": "Bearer demo-sut-token-2026"},
        json={"product": "ecs-v2-test", "quantity": 2},
    )
    assert order_res.status_code == 201
    new_oid = order_res.json()["data"]["order_id"]

    # 3. Post-order SQL probe verifies persisted order & exact quota delta (+1 order, +8 vcpu)
    ord_probe = v2_client.post(
        "/api/v1/v2/sql-probe",
        headers=headers,
        json={
            "sql": "SELECT order_id, product, quantity, status FROM t_cloud_orders WHERE order_id = '{{oid}}'",
            "variables": {"oid": new_oid},
            "read_only_guard": True,
        },
    )
    assert ord_probe.status_code == 200
    rows = ord_probe.json()["data"]["rows"]
    assert len(rows) == 1
    assert rows[0]["product"] == "ecs-v2-test"
    assert rows[0]["quantity"] == 2

    post_res = v2_client.post(
        "/api/v1/v2/sql-probe",
        headers=headers,
        json={
            "sql": "SELECT tenant_id, order_count, vcpu_used FROM t_tenant_quota WHERE tenant_id = 'gov_tenant'",
            "variables": {},
            "read_only_guard": True,
        },
    )
    post_row = post_res.json()["data"]["rows"][0]
    assert post_row["order_count"] - pre_row["order_count"] == 1
    assert post_row["vcpu_used"] - pre_row["vcpu_used"] == 8

    # 4. Read-Only Guard blocks DELETE and multi-statement SQL injection
    del_res = v2_client.post(
        "/api/v1/v2/sql-probe",
        headers=headers,
        json={"sql": "DELETE FROM t_cloud_orders WHERE quantity < 0", "read_only_guard": True},
    )
    assert del_res.status_code == 400
    assert "安全拦截" in del_res.json()["detail"]

    multi_res = v2_client.post(
        "/api/v1/v2/sql-probe",
        headers=headers,
        json={"sql": "SELECT 1; DROP TABLE t_cloud_orders", "read_only_guard": True},
    )
    assert multi_res.status_code == 400


def test_v2_sql_probe_readonly_guard_cannot_be_disabled_or_bypassed(v2_client: TestClient):
    tok = _register_and_login(v2_client, "v2_sql_guard_coverage")
    headers = {"Authorization": f"Bearer {tok}"}

    blocked = [
        # The legacy client toggle must not be able to switch off read-only mode.
        ("DELETE FROM t_cloud_orders WHERE quantity < 0", False),
        ("UPDATE t_tenant_quota SET vcpu_used = 0 WHERE tenant_id = 'gov_tenant'", False),
        # Data-modifying CTE: starts with WITH but contains DELETE.
        ("WITH doomed AS (SELECT 1) DELETE FROM t_cloud_orders WHERE quantity < 0", True),
        # INSERT/REPLACE-style writes hidden after WITH must also be blocked.
        (
            "WITH doomed AS (SELECT 1) INSERT INTO t_cloud_orders "
            "(order_id, tenant_id, product, quantity, status) "
            "VALUES ('ORD-HACK', 'gov_tenant', 'x', 1, 'CREATED')",
            False,
        ),
        ("WITH doomed AS (SELECT 1) REPLACE INTO t_cloud_orders "
         "(order_id, tenant_id, product, quantity, status) "
         "VALUES ('ORD-HACK', 'gov_tenant', 'x', 1, 'CREATED')", True),
        ("SELECT 1; DELETE FROM t_cloud_orders", False),
        ("SELECT load_extension('x')", True),
        ("/* comment */ DELETE FROM t_cloud_orders", True),
    ]
    for sql, guard_flag in blocked:
        res = v2_client.post(
            "/api/v1/v2/sql-probe",
            headers=headers,
            json={"sql": sql, "read_only_guard": guard_flag},
        )
        assert res.status_code == 400, res.text
        assert "安全拦截" in res.json()["detail"], res.text

    allowed = [
        "SELECT replace('abc', 'a', 'x') AS replaced",
        "SELECT 'a; DELETE FROM t_cloud_orders' AS sample",
        "-- comment mentioning DELETE\nSELECT 1 AS one",
        "WITH ok AS (SELECT 5 AS value) SELECT value FROM ok",
    ]
    for sql in allowed:
        res = v2_client.post(
            "/api/v1/v2/sql-probe",
            headers=headers,
            json={"sql": sql, "read_only_guard": False},
        )
        assert res.status_code == 200, res.text
    # REPLACE() as a string function is allowed, while REPLACE INTO is blocked.
    replace_res = v2_client.post(
        "/api/v1/v2/sql-probe",
        headers=headers,
        json={"sql": "SELECT replace('abc', 'a', 'x') AS replaced", "read_only_guard": False},
    )
    assert replace_res.json()["data"]["rows"][0]["replaced"] == "xbc"


def test_v2_strict_case_file_import_validator(v2_client: TestClient):
    tok = _register_and_login(v2_client, "v2_import_tester")
    headers = {"Authorization": f"Bearer {tok}"}

    # 1. Reject unsupported binary extensions (.xlsx / .pdf)
    bad_ext = v2_client.post(
        "/api/v1/v2/import-file",
        headers=headers,
        files={"file": ("legacy_cases.xlsx", io.BytesIO(b"PK\x03\x04dummy"), "application/octet-stream")},
    )
    assert bad_ext.status_code == 400
    assert "不支持的文件格式" in bad_ext.json()["detail"]

    # 2. Accept GBK-encoded CSV (common Windows Excel export!) and detect line-level errors
    gbk_csv = (
        "模块路径,用例标题,优先级,前置条件,预期结果,HTTP方法,接口路径\n"
        "计费中心/订单,正常购买云主机落库校验,P0,已登录,HTTP 201,POST,/api/v1/demo/orders\n"
        "计费中心/订单,错误优先级和非法路径行,P9,已登录,应被拦截,POST,orders_no_slash\n"
    ).encode("gbk")
    csv_res = v2_client.post(
        "/api/v1/v2/import-file",
        headers=headers,
        files={"file": ("excel_gbk_cases.csv", io.BytesIO(gbk_csv), "text/csv")},
    )
    assert csv_res.status_code == 200, csv_res.text
    csv_data = csv_res.json()["data"]
    assert csv_data["valid_count"] == 1
    assert csv_data["error_count"] == 1
    assert csv_data["errors"][0]["line"] == 3

    # 3. Validate JSON & Markdown table text endpoints
    json_payload = json.dumps(
        [
            {
                "module_path": "IAM/登录",
                "title": "租户正常登录签发Token",
                "priority": "P0",
                "method": "POST",
                "api_path": "/api/v1/demo/login",
            }
        ],
        ensure_ascii=False,
    )
    j_res = v2_client.post(
        "/api/v1/v2/import-text",
        headers=headers,
        json={"format": ".json", "content": json_payload},
    )
    assert j_res.status_code == 200
    assert j_res.json()["data"]["valid_count"] == 1

    md_table = (
        "| 模块路径 | 用例标题 | 优先级 | 前置条件 | 预期结果 | HTTP方法 | 接口路径 |\n"
        "| --- | --- | --- | --- | --- | --- | --- |\n"
        "| MKT/代金券 | 实名租户满减券核销成功 | P1 | 券有效 | 201落库 | POST | /api/v1/demo/orders |\n"
    )
    m_res = v2_client.post(
        "/api/v1/v2/import-text",
        headers=headers,
        json={"format": ".md", "content": md_table},
    )
    assert m_res.status_code == 200
    assert m_res.json()["data"]["valid_count"] == 1
