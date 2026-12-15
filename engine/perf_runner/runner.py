from __future__ import annotations

import asyncio
import json
import math
import time
from typing import Any, Dict, List, Optional

import httpx


def _percentile(sorted_vals: List[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    idx = int(math.ceil((pct / 100.0) * len(sorted_vals))) - 1
    idx = max(0, min(idx, len(sorted_vals) - 1))
    return round(sorted_vals[idx], 2)


async def _run_load_test_async(
    target_url: str,
    method: str = "GET",
    headers: Optional[Dict[str, Any]] = None,
    body: Optional[Any] = None,
    users: int = 10,
    duration_seconds: int = 5,
    spawn_rate: float = 5.0,
    timeout: float = 10.0,
) -> Dict[str, Any]:
    users = max(1, min(users, 200))
    duration_seconds = max(1, min(duration_seconds, 60))
    spawn_rate = max(0.5, float(spawn_rate))

    method_upper = (method or "GET").upper()
    req_headers = headers or {}
    latencies: List[float] = []
    buckets: Dict[int, Dict[str, Any]] = {}
    success_count = 0
    error_count = 0

    start_wall = time.perf_counter()
    deadline = start_wall + duration_seconds

    limits = httpx.Limits(max_connections=users + 20, max_keepalive_connections=users)
    async with httpx.AsyncClient(timeout=timeout, limits=limits, follow_redirects=True) as client:
        async def virtual_user(user_idx: int) -> None:
            nonlocal success_count, error_count
            delay = user_idx / spawn_rate
            if delay > 0:
                await asyncio.sleep(min(delay, duration_seconds * 0.5))

            while time.perf_counter() < deadline:
                t0 = time.perf_counter()
                ok = False
                try:
                    kwargs: Dict[str, Any] = {"headers": req_headers}
                    if body is not None and method_upper not in ("GET", "HEAD"):
                        if isinstance(body, (dict, list)):
                            kwargs["json"] = body
                        else:
                            kwargs["content"] = str(body)
                    resp = await client.request(method_upper, target_url, **kwargs)
                    ok = 200 <= resp.status_code < 400
                except Exception:
                    ok = False

                rt_ms = (time.perf_counter() - t0) * 1000.0
                sec = max(1, int(time.perf_counter() - start_wall) + 1)
                latencies.append(rt_ms)

                b = buckets.setdefault(sec, {"count": 0, "errors": 0, "rt_sum": 0.0})
                b["count"] += 1
                b["rt_sum"] += rt_ms
                if ok:
                    success_count += 1
                else:
                    error_count += 1
                    b["errors"] += 1

        await asyncio.gather(*(virtual_user(i) for i in range(users)))

    elapsed = max(0.001, time.perf_counter() - start_wall)
    total = success_count + error_count
    sorted_rts = sorted(latencies)
    avg_rt = round(sum(sorted_rts) / len(sorted_rts), 2) if sorted_rts else 0.0
    error_rate = round((error_count / total) * 100.0, 2) if total else 0.0
    rps = round(total / elapsed, 2)

    timeline = [
        {
            "second": sec,
            "rps": buckets[sec]["count"],
            "avg_rt_ms": round(buckets[sec]["rt_sum"] / buckets[sec]["count"], 2) if buckets[sec]["count"] else 0.0,
            "errors": buckets[sec]["errors"],
        }
        for sec in sorted(buckets.keys())
    ]

    return {
        "status": "passed" if error_rate < 5.0 and total > 0 else "failed",
        "users": users,
        "duration_seconds": round(elapsed, 2),
        "total_requests": total,
        "success_count": success_count,
        "error_count": error_count,
        "error_rate": error_rate,
        "rps": rps,
        "avg_rt_ms": avg_rt,
        "min_rt_ms": round(sorted_rts[0], 2) if sorted_rts else 0.0,
        "max_rt_ms": round(sorted_rts[-1], 2) if sorted_rts else 0.0,
        "p50_rt_ms": _percentile(sorted_rts, 50),
        "p95_rt_ms": _percentile(sorted_rts, 95),
        "p99_rt_ms": _percentile(sorted_rts, 99),
        "timeline": timeline,
    }


def run_load_test(
    target_url: str,
    method: str = "GET",
    headers: Optional[Dict[str, Any]] = None,
    body: Optional[Any] = None,
    users: int = 10,
    duration_seconds: int = 5,
    spawn_rate: float = 5.0,
    timeout: float = 10.0,
) -> Dict[str, Any]:
    """Run an async high-concurrency HTTP load test in an isolated event loop."""
    return asyncio.run(
        _run_load_test_async(
            target_url=target_url,
            method=method,
            headers=headers,
            body=body,
            users=users,
            duration_seconds=duration_seconds,
            spawn_rate=spawn_rate,
            timeout=timeout,
        )
    )


def generate_locustfile(
    name: str,
    method: str,
    target_url: str,
    headers: Optional[Dict[str, Any]] = None,
    body: Optional[Any] = None,
) -> str:
    """Export a standard Locust script for distributed load testing clusters."""
    m = (method or "GET").lower()
    hdr_literal = json.dumps(headers or {}, ensure_ascii=False)
    body_arg = f", json={json.dumps(body, ensure_ascii=False)}" if body is not None and m not in ("get", "head") else ""
    return f'''"""Auto-generated Locust load test script by QA-xx-Platform: {name}"""
from locust import HttpUser, task, between


class QALoadUser(HttpUser):
    wait_time = between(0.1, 0.5)

    @task
    def target_request(self):
        self.client.{m}(
            {json.dumps(target_url, ensure_ascii=False)},
            headers={hdr_literal}{body_arg},
            name={json.dumps(name, ensure_ascii=False)},
        )
'''
