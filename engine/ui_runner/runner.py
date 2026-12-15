from __future__ import annotations

import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

from playwright.sync_api import Browser, Playwright, sync_playwright


def _launch_browser(p: Playwright, headless: bool = True) -> Browser:
    """Launch system Chrome/Edge first (zero download), fallback to bundled Chromium."""
    last_err: Optional[Exception] = None
    for channel in ("chrome", "msedge", None):
        try:
            kwargs: Dict[str, Any] = {"headless": headless}
            if channel:
                kwargs["channel"] = channel
            return p.chromium.launch(**kwargs)
        except Exception as exc:
            last_err = exc
            continue
    raise RuntimeError(f"Failed to launch any Chromium browser: {last_err}")


def _resolve_url(base_url: str, target: str) -> str:
    t = (target or "").strip()
    if t.startswith("http://") or t.startswith("https://"):
        return t
    base = (base_url or "").rstrip("/")
    if not base:
        return t
    if not t.startswith("/"):
        t = "/" + t
    return f"{base}{t}"


def run_ui_case(
    steps: List[Dict[str, Any]],
    base_url: str = "",
    headless: bool = True,
    timeout_ms: int = 10000,
    screenshot_dir: Optional[str] = None,
) -> Dict[str, Any]:
    """Execute keyword-driven Playwright UI test steps with automatic failure screenshots."""
    shot_path = Path(screenshot_dir) if screenshot_dir else None
    if shot_path:
        shot_path.mkdir(parents=True, exist_ok=True)

    step_results: List[Dict[str, Any]] = []
    start_total = time.perf_counter()
    overall_status = "passed"
    overall_error: Optional[str] = None
    failure_screenshot: Optional[str] = None

    with sync_playwright() as p:
        browser = _launch_browser(p, headless=headless)
        context = browser.new_context(viewport={"width": 1280, "height": 800})
        page = context.new_page()
        page.set_default_timeout(timeout_ms)

        try:
            for idx, step in enumerate(steps, start=1):
                action = (step.get("action") or "").strip().lower()
                selector = (step.get("selector") or "").strip()
                value = step.get("value")
                value_str = "" if value is None else str(value)
                desc = step.get("description") or f"Step {idx}: {action}"

                step_start = time.perf_counter()
                shot_file: Optional[str] = None
                try:
                    if action == "goto":
                        target_url = _resolve_url(base_url, value_str or selector)
                        page.goto(target_url, wait_until="domcontentloaded")
                    elif action == "fill":
                        page.locator(selector).first.fill(value_str)
                    elif action == "click":
                        page.locator(selector).first.click()
                    elif action == "wait_for":
                        page.locator(selector).first.wait_for(state="visible", timeout=timeout_ms)
                    elif action == "wait_ms":
                        page.wait_for_timeout(int(float(value_str or "500")))
                    elif action == "assert_text":
                        actual_text = page.locator(selector).first.inner_text()
                        if value_str not in actual_text:
                            raise AssertionError(
                                f"Expected text {value_str!r} in selector {selector!r}, got {actual_text!r}"
                            )
                    elif action == "assert_title":
                        actual_title = page.title()
                        if value_str not in actual_title:
                            raise AssertionError(f"Expected title to contain {value_str!r}, got {actual_title!r}")
                    elif action == "assert_url":
                        actual_url = page.url
                        if value_str not in actual_url:
                            raise AssertionError(f"Expected URL to contain {value_str!r}, got {actual_url!r}")
                    elif action == "screenshot":
                        if shot_path:
                            shot_file = f"step_{idx}_{uuid.uuid4().hex[:8]}.png"
                            page.screenshot(path=str(shot_path / shot_file), full_page=True)
                    else:
                        raise ValueError(f"Unsupported UI action: {action}")

                    step_results.append(
                        {
                            "step_index": idx,
                            "action": action,
                            "selector": selector,
                            "value": value_str,
                            "description": desc,
                            "status": "passed",
                            "duration_ms": round((time.perf_counter() - step_start) * 1000, 2),
                            "screenshot": shot_file,
                            "error_message": None,
                        }
                    )
                except Exception as exc:
                    overall_status = "failed"
                    overall_error = str(exc)
                    if shot_path:
                        try:
                            shot_file = f"fail_step_{idx}_{uuid.uuid4().hex[:8]}.png"
                            page.screenshot(path=str(shot_path / shot_file), full_page=True)
                            failure_screenshot = shot_file
                        except Exception:
                            shot_file = None

                    step_results.append(
                        {
                            "step_index": idx,
                            "action": action,
                            "selector": selector,
                            "value": value_str,
                            "description": desc,
                            "status": "failed",
                            "duration_ms": round((time.perf_counter() - step_start) * 1000, 2),
                            "screenshot": shot_file,
                            "error_message": str(exc),
                        }
                    )
                    break
        finally:
            context.close()
            browser.close()

    total_duration_ms = round((time.perf_counter() - start_total) * 1000, 2)
    passed_steps = sum(1 for s in step_results if s["status"] == "passed")
    failed_steps = sum(1 for s in step_results if s["status"] == "failed")
    return {
        "status": overall_status,
        "total_steps": len(steps),
        "passed_steps": passed_steps,
        "failed_steps": failed_steps,
        "duration_ms": total_duration_ms,
        "error_message": overall_error,
        "failure_screenshot": failure_screenshot,
        "steps": step_results,
    }
