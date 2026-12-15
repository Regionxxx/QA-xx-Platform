from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx

from .assertions import evaluate_assertions
from .context import apply_extractors, render_template


def _build_url(base_url: str, path: str) -> str:
    path_str = (path or "").strip()
    if path_str.startswith("http://") or path_str.startswith("https://"):
        return path_str
    base = (base_url or "").rstrip("/")
    if not base:
        return path_str
    if not path_str.startswith("/"):
        path_str = "/" + path_str
    return f"{base}{path_str}"


def expand_data_driven_cases(cases: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Expand any case with a non-empty `dataset` list into multiple parameterized steps."""
    expanded: List[Dict[str, Any]] = []
    for spec in cases or []:
        dataset = spec.get("dataset")
        if isinstance(dataset, list) and len(dataset) > 0:
            for idx, row in enumerate(dataset, start=1):
                if isinstance(row, dict):
                    cloned = dict(spec)
                    label = row.get("_case_label") or f"Row {idx}"
                    cloned["name"] = f"{spec.get('name') or 'Case'} [{label}]"
                    cloned["_row_vars"] = row
                    cloned.pop("dataset", None)
                    expanded.append(cloned)
                else:
                    expanded.append(spec)
        else:
            expanded.append(spec)
    return expanded


def execute_single_request(
    case_spec: Dict[str, Any],
    base_url: str,
    env_headers: Optional[Dict[str, Any]],
    context_vars: Dict[str, Any],
    client: Optional[httpx.Client] = None,
    timeout: float = 15.0,
) -> Dict[str, Any]:
    """Execute one API test case, update context_vars, and return structured detail."""
    case_id = case_spec.get("id")
    case_name = case_spec.get("name") or f"Case-{case_id}"
    method = (case_spec.get("method") or "GET").upper()

    render_vars: Dict[str, Any] = dict(context_vars)
    row_vars = case_spec.get("_row_vars")
    if isinstance(row_vars, dict):
        render_vars.update(row_vars)

    rendered_path = render_template(case_spec.get("path") or "", render_vars)
    url = _build_url(render_template(base_url, render_vars), str(rendered_path))

    merged_headers: Dict[str, Any] = {}
    if env_headers:
        merged_headers.update(render_template(env_headers, render_vars))
    if case_spec.get("headers"):
        merged_headers.update(render_template(case_spec["headers"], render_vars))

    params = render_template(case_spec.get("params") or {}, render_vars)
    body = render_template(case_spec.get("body"), render_vars)

    request_snapshot = {
        "method": method,
        "url": url,
        "headers": merged_headers,
        "params": params,
        "body": body,
    }

    start = time.perf_counter()
    own_client = client is None
    http_client = client or httpx.Client(timeout=timeout, follow_redirects=True)

    try:
        request_kwargs: Dict[str, Any] = {
            "headers": merged_headers,
            "params": params or None,
        }
        if body is not None and method not in ("GET", "HEAD"):
            if isinstance(body, (dict, list)):
                request_kwargs["json"] = body
            else:
                request_kwargs["content"] = str(body)

        resp = http_client.request(method, url, **request_kwargs)
        duration_ms = round((time.perf_counter() - start) * 1000, 2)

        try:
            resp_json: Any = resp.json()
        except Exception:
            resp_json = None

        resp_text = resp.text
        resp_headers = dict(resp.headers)

        extracted_vars = apply_extractors(
            extractors=case_spec.get("extractors"),
            response_json=resp_json,
            response_text=resp_text,
            response_headers=resp_headers,
            context_vars=context_vars,
        )

        render_vars.update(extracted_vars)
        all_passed, assertion_results = evaluate_assertions(
            assertions=case_spec.get("assertions"),
            status_code=resp.status_code,
            response_json=resp_json,
            response_text=resp_text,
            duration_ms=duration_ms,
            context_vars=render_vars,
        )

        failed_messages = [r["message"] for r in assertion_results if not r["passed"]]
        return {
            "case_id": case_id,
            "case_name": case_name,
            "status": "passed" if all_passed else "failed",
            "request_url": url,
            "request_method": method,
            "request_snapshot": request_snapshot,
            "response_status": resp.status_code,
            "response_snapshot": {
                "headers": resp_headers,
                "body": resp_json if resp_json is not None else resp_text[:4000],
            },
            "assertion_results": assertion_results,
            "extracted_vars": extracted_vars,
            "duration_ms": duration_ms,
            "error_message": "; ".join(failed_messages) if failed_messages else None,
        }
    except Exception as exc:
        duration_ms = round((time.perf_counter() - start) * 1000, 2)
        return {
            "case_id": case_id,
            "case_name": case_name,
            "status": "failed",
            "request_url": url,
            "request_method": method,
            "request_snapshot": request_snapshot,
            "response_status": 0,
            "response_snapshot": {},
            "assertion_results": [],
            "extracted_vars": {},
            "duration_ms": duration_ms,
            "error_message": f"Request error: {exc}",
        }
    finally:
        if own_client:
            http_client.close()


def execute_plan_direct(plan: Dict[str, Any], client: Optional[httpx.Client] = None) -> Dict[str, Any]:
    """Execute a full plan directly in-process and return aggregated report."""
    base_url = plan.get("base_url") or ""
    env_headers = plan.get("headers") or {}
    context_vars: Dict[str, Any] = dict(plan.get("variables") or {})
    cases: List[Dict[str, Any]] = expand_data_driven_cases(plan.get("cases") or [])

    details: List[Dict[str, Any]] = []
    start_total = time.perf_counter()

    own_client = client is None
    http_client = client or httpx.Client(timeout=float(plan.get("timeout", 15.0)), follow_redirects=True)
    try:
        for case_spec in cases:
            detail = execute_single_request(
                case_spec=case_spec,
                base_url=base_url,
                env_headers=env_headers,
                context_vars=context_vars,
                client=http_client,
            )
            details.append(detail)
    finally:
        if own_client:
            http_client.close()

    total_duration_ms = round((time.perf_counter() - start_total) * 1000, 2)
    passed = sum(1 for d in details if d["status"] == "passed")
    failed = len(details) - passed
    return {
        "status": "passed" if failed == 0 else "failed",
        "total": len(details),
        "passed": passed,
        "failed": failed,
        "duration_ms": total_duration_ms,
        "final_variables": context_vars,
        "details": details,
    }


def run_plan(
    plan: Dict[str, Any],
    use_pytest: bool = True,
    client: Optional[httpx.Client] = None,
) -> Dict[str, Any]:
    """Run an API test plan via Pytest subprocess (default) or direct in-process mode."""
    if not use_pytest or client is not None:
        return execute_plan_direct(plan, client=client)

    executor_path = Path(__file__).resolve().parent / "test_executor.py"
    with tempfile.TemporaryDirectory(prefix="qa_xx_run_") as tmp_dir:
        plan_file = Path(tmp_dir) / "plan.json"
        result_file = Path(tmp_dir) / "result.json"
        plan_file.write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")

        env = os.environ.copy()
        env["QA_PLAN_FILE"] = str(plan_file)
        env["QA_RESULT_FILE"] = str(result_file)

        # Ensure repository root is importable inside subprocess
        repo_root = str(Path(__file__).resolve().parents[2])
        existing_pp = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = f"{repo_root}{os.pathsep}{existing_pp}" if existing_pp else repo_root

        proc = subprocess.run(
            [sys.executable, "-m", "pytest", str(executor_path), "-q", "--tb=short"],
            env=env,
            capture_output=True,
            text=True,
            timeout=int(plan.get("suite_timeout", 120)),
        )

        if result_file.exists():
            report = json.loads(result_file.read_text(encoding="utf-8"))
            report["pytest_exit_code"] = proc.returncode
            report["pytest_stdout"] = proc.stdout[-4000:]
            return report

        return {
            "status": "failed",
            "total": len(plan.get("cases") or []),
            "passed": 0,
            "failed": len(plan.get("cases") or []),
            "duration_ms": 0.0,
            "final_variables": plan.get("variables") or {},
            "details": [],
            "pytest_exit_code": proc.returncode,
            "pytest_stdout": (proc.stdout + "\n" + proc.stderr)[-4000:],
        }
