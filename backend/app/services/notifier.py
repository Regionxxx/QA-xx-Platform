from __future__ import annotations

from typing import Any, Dict, Tuple

import httpx


def build_webhook_payload(
    webhook_type: str,
    title: str,
    summary_text: str,
    extra: Dict[str, Any],
) -> Dict[str, Any]:
    w_type = (webhook_type or "custom").lower()
    if w_type == "dingtalk":
        return {
            "msgtype": "markdown",
            "markdown": {"title": title, "text": f"### {title}\n{summary_text}"},
        }
    if w_type == "wecom":
        return {
            "msgtype": "markdown",
            "markdown": {"content": f"### {title}\n{summary_text}"},
        }
    if w_type == "feishu":
        return {
            "msg_type": "text",
            "content": {"text": f"{title}\n{summary_text}"},
        }
    return {
        "event": "qa_execution_finished",
        "title": title,
        "summary": summary_text,
        "data": extra,
    }


def send_webhook_sync(
    webhook_type: str,
    webhook_url: str,
    title: str,
    summary_text: str,
    extra: Dict[str, Any],
    timeout: float = 10.0,
) -> Tuple[bool, str]:
    if not webhook_url or webhook_type == "none":
        return False, "webhook not configured"

    payload = build_webhook_payload(webhook_type, title, summary_text, extra)
    try:
        with httpx.Client(timeout=timeout, follow_redirects=True) as client:
            resp = client.post(webhook_url, json=payload)
            if 200 <= resp.status_code < 300:
                return True, f"HTTP {resp.status_code}"
            return False, f"HTTP {resp.status_code}: {resp.text[:200]}"
    except Exception as exc:
        return False, str(exc)
