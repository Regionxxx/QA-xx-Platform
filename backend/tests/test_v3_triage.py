"""Regression tests for the run diagnostics returned to the UI."""
import pytest

import v3_support  # noqa: F401 (isolated app setup)
from app.services.v3_exec import _mask_log_value
from app.services.v3_triage import analyze_run_failures, classify_failure


@pytest.mark.parametrize("status,category", [
    (409, "data_error"), (401, "configuration_error"),
    (403, "configuration_error"), (404, "configuration_error"),
    (503, "environment_error"), (None, "unknown"),
])
def test_http_categories(status, category):
    result = classify_failure({"response": {"status_code": status}})
    assert result["category"] == category
    assert result["suggestions"] and result["reason"]


@pytest.mark.parametrize("message,category", [
    ("unresolved variable data.phone", "configuration_error"),
    ("connection timeout", "environment_error"),
])
def test_error_messages(message, category):
    assert classify_failure({"error": message})["category"] == category


def test_diagnostics_redact_values_and_respect_disabled_logs():
    node = {"status": "failed", "alias": "queryOrder", "error": "password=private123",
            "response": {"status_code": 200},
            "assertions": [{"type": "jsonpath", "passed": False, "message": "unexpected status"}]}
    result = analyze_run_failures([{"node_results": [node]}], [])
    assert result["overall"]["category"] == "functional_bug"
    assert result["failures"][0]["log_excerpts"] == []
    assert "private123" not in str(result)
    masked = _mask_log_value({"headers": {"Authorization": "Bearer private123", "Cookie": "private123"},
                              "data": [{"token": "private123", "password": "private123"}]})
    assert "private123" not in str(masked)
