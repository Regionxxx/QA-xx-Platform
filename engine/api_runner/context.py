from __future__ import annotations

from datetime import datetime, timezone
import random
import re
import time
from typing import Any, Callable, Dict, List, Optional, Tuple
import uuid

_VAR_FULL_PATTERN = re.compile(r"^\{\{\s*(\$?[a-zA-Z0-9_.-]+)\s*\}\}$")
_VAR_INLINE_PATTERN = re.compile(r"\{\{\s*(\$?[a-zA-Z0-9_.-]+)\s*\}\}")
_TOKEN_PATTERN = re.compile(r"([^[.\]]+)|\[(\d+)\]")

_BUILTIN_FUNCTIONS: Dict[str, Callable[[], Any]] = {
    "$uuid": lambda: uuid.uuid4().hex[:12],
    "$uuid4": lambda: str(uuid.uuid4()),
    "$timestamp": lambda: int(time.time()),
    "$timestamp_ms": lambda: int(time.time() * 1000),
    "$random_int": lambda: random.randint(1000, 9999),
    "$iso_date": lambda: datetime.now(timezone.utc).strftime("%Y-%m-%d"),
}


def _resolve_key(key: str, variables: Dict[str, Any]) -> Tuple[bool, Any]:
    if variables and key in variables:
        return True, variables[key]
    fn = _BUILTIN_FUNCTIONS.get(key)
    if fn is not None:
        return True, fn()
    return False, None


def render_template(value: Any, variables: Optional[Dict[str, Any]] = None) -> Any:
    """Recursively render {{var}} and built-in {{$fn}} placeholders inside str/dict/list."""
    vars_dict = variables or {}

    if isinstance(value, str):
        full_match = _VAR_FULL_PATTERN.match(value)
        if full_match:
            found, resolved = _resolve_key(full_match.group(1), vars_dict)
            return resolved if found else value

        def _replace(match: re.Match) -> str:
            found, resolved = _resolve_key(match.group(1), vars_dict)
            return str(resolved) if found else match.group(0)

        return _VAR_INLINE_PATTERN.sub(_replace, value)

    if isinstance(value, list):
        return [render_template(item, vars_dict) for item in value]

    if isinstance(value, dict):
        return {
            render_template(k, vars_dict) if isinstance(k, str) else k: render_template(v, vars_dict)
            for k, v in value.items()
        }

    return value


def extract_jsonpath(data: Any, expr: str) -> Tuple[bool, Any]:
    """Lightweight JSONPath evaluator supporting $.a.b[0].c syntax."""
    if data is None or not expr:
        return False, None

    cleaned = expr.strip()
    if cleaned == "$":
        return True, data
    if cleaned.startswith("$."):
        cleaned = cleaned[2:]
    elif cleaned.startswith("$"):
        cleaned = cleaned[1:]

    current = data
    for key_part, idx_part in _TOKEN_PATTERN.findall(cleaned):
        if key_part:
            if isinstance(current, dict) and key_part in current:
                current = current[key_part]
            else:
                return False, None
        elif idx_part:
            idx = int(idx_part)
            if isinstance(current, list) and 0 <= idx < len(current):
                current = current[idx]
            else:
                return False, None
    return True, current


def apply_extractors(
    extractors: Optional[List[Dict[str, Any]]],
    response_json: Any,
    response_text: str,
    response_headers: Dict[str, str],
    context_vars: Dict[str, Any],
) -> Dict[str, Any]:
    """Extract variables from HTTP response and update context_vars in place."""
    extracted: Dict[str, Any] = {}
    if not extractors:
        return extracted

    lower_headers = {k.lower(): v for k, v in (response_headers or {}).items()}

    for rule in extractors:
        name = (rule.get("name") or "").strip()
        source = (rule.get("source") or "json").lower()
        expr = (rule.get("expr") or "").strip()
        if not name or not expr:
            continue

        found = False
        val: Any = None
        if source in ("json", "jsonpath"):
            found, val = extract_jsonpath(response_json, expr)
        elif source == "header":
            if expr.lower() in lower_headers:
                found, val = True, lower_headers[expr.lower()]
        elif source == "regex":
            match = re.search(expr, response_text or "")
            if match:
                found = True
                val = match.group(1) if match.groups() else match.group(0)

        if found:
            context_vars[name] = val
            extracted[name] = val

    return extracted
