from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any, Dict, List

import httpx
import pytest

from engine.api_runner.runner import execute_single_request, expand_data_driven_cases


def _load_plan() -> Dict[str, Any]:
    plan_path = os.environ.get("QA_PLAN_FILE")
    if not plan_path or not Path(plan_path).exists():
        return {"base_url": "", "headers": {}, "variables": {}, "cases": []}
    return json.loads(Path(plan_path).read_text(encoding="utf-8"))


_PLAN: Dict[str, Any] = _load_plan()
_CONTEXT_VARS: Dict[str, Any] = dict(_PLAN.get("variables") or {})
_DETAILS: List[Dict[str, Any]] = []
_START_TIME: float = time.perf_counter()


@pytest.fixture(scope="module")
def shared_http_client():
    client = httpx.Client(timeout=float(_PLAN.get("timeout", 15.0)), follow_redirects=True)
    yield client
    client.close()

    result_path = os.environ.get("QA_RESULT_FILE")
    if result_path:
        total_duration_ms = round((time.perf_counter() - _START_TIME) * 1000, 2)
        passed = sum(1 for d in _DETAILS if d["status"] == "passed")
        failed = len(_DETAILS) - passed
        report = {
            "status": "passed" if failed == 0 else "failed",
            "total": len(_DETAILS),
            "passed": passed,
            "failed": failed,
            "duration_ms": total_duration_ms,
            "final_variables": _CONTEXT_VARS,
            "details": _DETAILS,
        }
        Path(result_path).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")


@pytest.mark.parametrize(
    "case_spec",
    expand_data_driven_cases(_PLAN.get("cases") or []),
    ids=lambda c: f"{c.get('id', 'x')}_{c.get('name', 'case')}",
)
def test_api_case(case_spec: Dict[str, Any], shared_http_client: httpx.Client):
    detail = execute_single_request(
        case_spec=case_spec,
        base_url=_PLAN.get("base_url") or "",
        env_headers=_PLAN.get("headers") or {},
        context_vars=_CONTEXT_VARS,
        client=shared_http_client,
    )
    _DETAILS.append(detail)
    assert detail["status"] == "passed", detail.get("error_message") or "API case assertion failed"
