from __future__ import annotations

import httpx

from engine.api_runner import (
    apply_extractors,
    evaluate_assertions,
    extract_jsonpath,
    render_template,
    run_plan,
)


def test_render_template_preserves_types_and_inline():
    vars_ctx = {"token": "abc-123", "order_id": 42, "host": "https://api.example.com"}
    assert render_template("{{order_id}}", vars_ctx) == 42
    assert render_template("Bearer {{token}}", vars_ctx) == "Bearer abc-123"
    rendered = render_template(
        {"url": "{{host}}/orders/{{order_id}}", "tags": ["{{token}}", "{{missing}}"]},
        vars_ctx,
    )
    assert rendered == {
        "url": "https://api.example.com/orders/42",
        "tags": ["abc-123", "{{missing}}"],
    }


def test_extract_jsonpath_and_apply_extractors():
    payload = {"code": 0, "data": {"access_token": "tok_999", "items": [{"id": 101}, {"id": 202}]}}
    ok, val = extract_jsonpath(payload, "$.data.items[1].id")
    assert ok is True
    assert val == 202

    ctx = {}
    extracted = apply_extractors(
        extractors=[
            {"name": "token", "source": "json", "expr": "$.data.access_token"},
            {"name": "first_id", "source": "json", "expr": "$.data.items[0].id"},
            {"name": "req_id", "source": "header", "expr": "X-Request-Id"},
        ],
        response_json=payload,
        response_text="ok",
        response_headers={"x-request-id": "req-77"},
        context_vars=ctx,
    )
    assert extracted == {"token": "tok_999", "first_id": 101, "req_id": "req-77"}
    assert ctx["token"] == "tok_999"


def test_evaluate_assertions():
    passed, results = evaluate_assertions(
        assertions=[
            {"type": "status_code", "operator": "eq", "expected": 200},
            {"type": "jsonpath", "expr": "$.code", "operator": "eq", "expected": 0},
            {"type": "response_time", "operator": "lt", "expected": 500},
        ],
        status_code=200,
        response_json={"code": 0, "msg": "ok"},
        response_text='{"code": 0, "msg": "ok"}',
        duration_ms=120.5,
    )
    assert passed is True
    assert len(results) == 3
    assert all(r["passed"] for r in results)


def test_run_plan_chained_cases_with_mock_transport():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/login":
            return httpx.Response(200, json={"code": 0, "data": {"token": "demo-jwt"}})
        if request.url.path == "/orders":
            assert request.headers.get("Authorization") == "Bearer demo-jwt"
            return httpx.Response(201, json={"code": 0, "data": {"order_id": "ORD-001"}})
        return httpx.Response(404, json={"code": 404})

    transport = httpx.MockTransport(handler)
    client = httpx.Client(transport=transport)

    plan = {
        "base_url": "http://mock.local",
        "headers": {"X-Env": "test"},
        "variables": {"username": "qa_admin"},
        "cases": [
            {
                "id": 1,
                "name": "登录获取Token",
                "method": "POST",
                "path": "/login",
                "body": {"username": "{{username}}"},
                "extractors": [{"name": "auth_token", "source": "json", "expr": "$.data.token"}],
                "assertions": [
                    {"type": "status_code", "operator": "eq", "expected": 200},
                    {"type": "jsonpath", "expr": "$.code", "operator": "eq", "expected": 0},
                ],
            },
            {
                "id": 2,
                "name": "携带Token创建订单",
                "method": "POST",
                "path": "/orders",
                "headers": {"Authorization": "Bearer {{auth_token}}"},
                "body": {"item": "cloud-vm"},
                "extractors": [{"name": "order_id", "source": "json", "expr": "$.data.order_id"}],
                "assertions": [
                    {"type": "status_code", "operator": "eq", "expected": 201},
                    {"type": "jsonpath", "expr": "$.data.order_id", "operator": "eq", "expected": "ORD-001"},
                ],
            },
        ],
    }

    report = run_plan(plan, use_pytest=False, client=client)
    client.close()

    assert report["status"] == "passed"
    assert report["total"] == 2
    assert report["passed"] == 2
    assert report["final_variables"]["order_id"] == "ORD-001"


def test_dynamic_builtin_functions_and_data_driven_dataset():
    rendered = render_template(
        {"req_id": "req-{{$uuid}}", "ts": "{{$timestamp}}", "rand": "{{$random_int}}"},
        {},
    )
    assert rendered["req_id"].startswith("req-") and len(rendered["req_id"]) == 16
    assert isinstance(rendered["ts"], int) and rendered["ts"] > 1700000000
    assert isinstance(rendered["rand"], int) and 1000 <= rendered["rand"] <= 9999

    seen_users = []

    def handler(request: httpx.Request) -> httpx.Response:
        import json as _json

        payload = _json.loads(request.content.decode("utf-8"))
        seen_users.append(payload["username"])
        return httpx.Response(200, json={"code": 0, "user": payload["username"]})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    plan = {
        "base_url": "http://mock.local",
        "cases": [
            {
                "id": 10,
                "name": "参数化登录验证",
                "method": "POST",
                "path": "/login",
                "body": {"username": "{{u}}", "nonce": "{{$uuid}}"},
                "dataset": [
                    {"_case_label": "管理员账号", "u": "admin_user"},
                    {"_case_label": "测试员账号", "u": "qa_user"},
                    {"_case_label": "访客账号", "u": "guest_user"},
                ],
                "assertions": [
                    {"type": "status_code", "operator": "eq", "expected": 200},
                    {"type": "jsonpath", "expr": "$.user", "operator": "eq", "expected": "{{u}}"},
                ],
            }
        ],
    }
    report = run_plan(plan, use_pytest=False, client=client)
    client.close()

    assert report["status"] == "passed"
    assert report["total"] == 3
    assert report["passed"] == 3
    assert seen_users == ["admin_user", "qa_user", "guest_user"]
    assert report["details"][0]["case_name"] == "参数化登录验证 [管理员账号]"
