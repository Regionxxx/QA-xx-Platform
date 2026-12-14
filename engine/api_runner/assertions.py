from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

from .context import extract_jsonpath, render_template


def _compare(operator: str, actual: Any, expected: Any, exists: bool = True) -> Tuple[bool, str]:
    op = (operator or "eq").lower()

    if op == "exists":
        return exists, "field exists" if exists else "field does not exist"
    if op == "not_null":
        ok = exists and actual is not None
        return ok, f"actual={actual!r}"
    if not exists:
        return False, "target field not found"

    if op == "eq":
        ok = actual == expected
        return ok, f"expected {expected!r}, got {actual!r}"
    if op == "ne":
        ok = actual != expected
        return ok, f"expected != {expected!r}, got {actual!r}"
    if op == "contains":
        ok = str(expected) in str(actual)
        return ok, f"expected {actual!r} to contain {expected!r}"
    if op == "not_contains":
        ok = str(expected) not in str(actual)
        return ok, f"expected {actual!r} not to contain {expected!r}"
    if op == "in":
        ok = actual in expected if isinstance(expected, (list, tuple, set, str)) else False
        return ok, f"expected {actual!r} in {expected!r}"
    if op in ("gt", "gte", "lt", "lte"):
        try:
            a_num = float(actual)
            e_num = float(expected)
        except (TypeError, ValueError):
            return False, f"cannot compare non-numeric values: actual={actual!r}, expected={expected!r}"
        if op == "gt":
            ok = a_num > e_num
        elif op == "gte":
            ok = a_num >= e_num
        elif op == "lt":
            ok = a_num < e_num
        else:
            ok = a_num <= e_num
        return ok, f"actual={a_num}, operator={op}, expected={e_num}"

    return False, f"unsupported operator: {operator}"


def evaluate_assertions(
    assertions: Optional[List[Dict[str, Any]]],
    status_code: int,
    response_json: Any,
    response_text: str,
    duration_ms: float,
    context_vars: Optional[Dict[str, Any]] = None,
) -> Tuple[bool, List[Dict[str, Any]]]:
    """Evaluate all assertion rules against an HTTP response."""
    if not assertions:
        return True, []

    results: List[Dict[str, Any]] = []
    all_passed = True
    variables = context_vars or {}

    for rule in assertions:
        a_type = (rule.get("type") or "status_code").lower()
        operator = (rule.get("operator") or "eq").lower()
        expr = rule.get("expr") or ""
        expected = render_template(rule.get("expected"), variables)

        exists = True
        actual: Any = None

        if a_type == "status_code":
            actual = status_code
        elif a_type == "response_time":
            actual = round(duration_ms, 2)
        elif a_type == "body_contains":
            actual = response_text
            if operator == "eq":
                operator = "contains"
        elif a_type == "jsonpath":
            exists, actual = extract_jsonpath(response_json, expr)
        else:
            results.append(
                {
                    "type": a_type,
                    "expr": expr,
                    "operator": operator,
                    "expected": expected,
                    "actual": None,
                    "passed": False,
                    "message": f"unsupported assertion type: {a_type}",
                }
            )
            all_passed = False
            continue

        passed, message = _compare(operator, actual, expected, exists=exists)
        if not passed:
            all_passed = False

        results.append(
            {
                "type": a_type,
                "expr": expr,
                "operator": operator,
                "expected": expected,
                "actual": actual,
                "passed": passed,
                "message": message,
            }
        )

    return all_passed, results
