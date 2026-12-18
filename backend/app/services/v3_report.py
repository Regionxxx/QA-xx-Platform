from __future__ import annotations

"""V3.0 daily report computation from append-only case events (Asia/Shanghai day boundaries)."""

from datetime import date, datetime, time, timedelta, timezone
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

CST = timezone(timedelta(hours=8))
PASSED = {"auto_passed", "manual_passed"}
STATUS_KEYS = ["not_started", "orchestrating", "auto_passed", "manual_passed", "blocked", "failed", "needs_retest"]
STATUS_LABELS = {
    "not_started": "未开始",
    "orchestrating": "编排中",
    "auto_passed": "自动化通过",
    "manual_passed": "人工通过",
    "blocked": "人工阻塞",
    "failed": "失败",
    "needs_retest": "需复测",
    "passed": "通过",
}
INCOMPLETE_KEYS = ["not_started", "orchestrating", "failed", "blocked", "needs_retest"]
INCOMPLETE_LABELS = {
    "not_started": "未开始",
    "orchestrating": "编排中",
    "failed": "失败",
    "blocked": "人工阻塞",
    "needs_retest": "需复测",
}


def _parse_dt(value: Any) -> Optional[datetime]:
    if value is None:
        return None
    if isinstance(value, datetime):
        dt = value
    elif isinstance(value, str):
        raw = value.strip()
        if not raw:
            return None
        try:
            dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        except ValueError:
            return None
    else:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def _to_local(value: Any) -> Optional[datetime]:
    dt = _parse_dt(value)
    return dt.astimezone(CST) if dt else None


def _iso_utc(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat()


def _today_local(now: Optional[datetime] = None) -> date:
    return (now or datetime.now(timezone.utc)).astimezone(CST).date()


def _module_subtree(module_id: Optional[str], modules: List[Dict[str, Any]]) -> Optional[Set[str]]:
    if not module_id:
        return None
    ids: Set[str] = {module_id}
    changed = True
    while changed:
        changed = False
        for m in modules:
            if m.get("parent_id") in ids and m.get("id") not in ids:
                ids.add(m.get("id"))
                changed = True
    return ids


def _pct(n: float, d: float) -> float:
    return round((n / d) * 100, 2) if d else 0.0


def _build_state_maps(
    cases: List[Dict[str, Any]],
    events: List[Dict[str, Any]],
    modules: List[Dict[str, Any]],
    module_id: Optional[str],
    tester: Optional[str],
    now: datetime,
) -> Dict[date, Dict[str, Any]]:
    """Precompute state of each case at end of each local day over the relevant 7-day window."""
    today = _today_local(now)
    allowed_modules = _module_subtree(module_id, modules)
    events_by_case: Dict[str, List[Dict[str, Any]]] = {}
    for ev in events:
        events_by_case.setdefault(str(ev.get("case_id")), []).append(ev)
    for lst in events_by_case.values():
        lst.sort(key=lambda e: _parse_dt(e.get("created_at")) or datetime.min.replace(tzinfo=timezone.utc))

    case_meta: Dict[str, Dict[str, Any]] = {}
    for c in cases:
        cid = str(c.get("id"))
        created = _parse_dt(c.get("created_at")) or now
        case_meta[cid] = {
            "case": c,
            "created_utc": created,
            "created_local_date": created.astimezone(CST).date(),
            "module_id": c.get("module_id"),
        }

    def states_for_day(day: date) -> Dict[str, Any]:
        if day == today:
            end_utc = now
        else:
            end_local = datetime.combine(day + timedelta(days=1), time.min, tzinfo=CST)
            end_utc = end_local.astimezone(timezone.utc)
        states: Dict[str, Any] = {}
        for cid, meta in case_meta.items():
            if allowed_modules is not None and meta["module_id"] not in allowed_modules:
                continue
            if meta["created_local_date"] > day:
                continue
            evs = [e for e in events_by_case.get(cid, []) if (_parse_dt(e.get("created_at")) or end_utc) <= end_utc]
            latest = evs[-1] if evs else None
            status = str(latest.get("to_status")) if latest else "not_started"
            needs_retest = bool(latest.get("needs_retest")) if latest else False
            if needs_retest:
                bucket = "needs_retest"
            else:
                bucket = status if status in STATUS_KEYS else "not_started"
            if tester and (latest.get("actor_name") if latest else "") != tester:
                continue
            states[cid] = {
                "case": meta["case"],
                "status": status,
                "needs_retest": needs_retest,
                "bucket": bucket,
                "completed": bucket in PASSED,
                "latest_event": latest,
                "actor": (latest.get("actor_name") if latest else "") or "",
                "latest_pass_event": next(
                    (e for e in reversed(evs) if str(e.get("to_status")) in PASSED and not bool(e.get("needs_retest"))),
                    None,
                ),
            }
        return states

    result: Dict[date, Dict[str, Any]] = {}
    for offset in range(0, 7):
        d = today - timedelta(days=offset)
        result[d] = states_for_day(d)
    # Also permit historical selected dates older than 6 days: compute on demand
    return result


def _states_for_selected_day(
    cases: List[Dict[str, Any]],
    events: List[Dict[str, Any]],
    modules: List[Dict[str, Any]],
    day: date,
    module_id: Optional[str],
    tester: Optional[str],
    now: datetime,
) -> Dict[str, Any]:
    today = _today_local(now)
    allowed_modules = _module_subtree(module_id, modules)
    events_by_case: Dict[str, List[Dict[str, Any]]] = {}
    for ev in events:
        events_by_case.setdefault(str(ev.get("case_id")), []).append(ev)
    for lst in events_by_case.values():
        lst.sort(key=lambda e: _parse_dt(e.get("created_at")) or datetime.min.replace(tzinfo=timezone.utc))
    if day == today:
        end_utc = now
    else:
        end_local = datetime.combine(day + timedelta(days=1), time.min, tzinfo=CST)
        end_utc = end_local.astimezone(timezone.utc)
    states: Dict[str, Any] = {}
    for c in cases:
        cid = str(c.get("id"))
        if allowed_modules is not None and c.get("module_id") not in allowed_modules:
            continue
        created = (_parse_dt(c.get("created_at")) or now).astimezone(CST).date()
        if created > day:
            continue
        evs = [e for e in events_by_case.get(cid, []) if (_parse_dt(e.get("created_at")) or end_utc) <= end_utc]
        latest = evs[-1] if evs else None
        status = str(latest.get("to_status")) if latest else "not_started"
        needs_retest = bool(latest.get("needs_retest")) if latest else False
        if needs_retest:
            bucket = "needs_retest"
        else:
            bucket = status if status in STATUS_KEYS else "not_started"
        if tester and ((latest.get("actor_name") if latest else "") != tester):
            continue
        states[cid] = {
            "case": c,
            "status": status,
            "needs_retest": needs_retest,
            "bucket": bucket,
            "completed": bucket in PASSED,
            "latest_event": latest,
            "actor": (latest.get("actor_name") if latest else "") or "",
            "pass_actor": "",
        }
    return states


def _day_metrics(states: Dict[str, Any], day: date) -> Dict[str, Any]:
    total = len(states)
    status_counts = {k: 0 for k in STATUS_KEYS}
    completed = 0
    newly_completed = 0
    for st in states.values():
        bucket = st["bucket"]
        status_counts[bucket] = status_counts.get(bucket, 0) + 1
        if st["completed"]:
            completed += 1
            latest = st.get("latest_event") or {}
            ev_day = _to_local(latest.get("created_at"))
            if ev_day and ev_day.date() == day and str(latest.get("to_status")) in PASSED:
                newly_completed += 1
    incomplete = total - completed
    return {
        "total": total,
        "completed": completed,
        "incomplete": incomplete,
        "completion_rate": _pct(completed, total),
        "incomplete_rate": _pct(incomplete, total),
        "newly_completed": newly_completed,
        "status_counts": status_counts,
    }


def build_daily_report(
    *,
    cases: List[Dict[str, Any]],
    modules: List[Dict[str, Any]],
    events: List[Dict[str, Any]],
    selected_date: Optional[str] = None,
    module_id: Optional[str] = None,
    tester: Optional[str] = None,
    now: Optional[datetime] = None,
) -> Dict[str, Any]:
    now = now or datetime.now(timezone.utc)
    today = _today_local(now)
    if selected_date:
        try:
            day = date.fromisoformat(selected_date)
        except ValueError as exc:
            raise ValueError("日期格式应为 YYYY-MM-DD") from exc
    else:
        day = today
    if day > today:
        raise ValueError("不能查看未来日期的日报")
    if day < today - timedelta(days=3650):
        raise ValueError("日期超出可查询范围")

    module_by_id = {str(m.get("id")): m for m in modules}
    state_map = _states_for_selected_day(cases, events, modules, day, module_id, tester, now)
    metrics_core = _day_metrics(state_map, day)
    status_counts = metrics_core["status_counts"]
    incomplete_breakdown = {k: status_counts.get(k, 0) for k in INCOMPLETE_KEYS}
    total = metrics_core["total"]

    status_distribution = [
        {
            "key": k,
            "label": STATUS_LABELS[k],
            "count": status_counts.get(k, 0),
            "percent": _pct(status_counts.get(k, 0), total),
        }
        for k in STATUS_KEYS
        if status_counts.get(k, 0) > 0
    ]
    incomplete_composition = [
        {
            "key": k,
            "label": INCOMPLETE_LABELS[k],
            "count": incomplete_breakdown.get(k, 0),
            "percent": _pct(incomplete_breakdown.get(k, 0), metrics_core["incomplete"]),
        }
        for k in INCOMPLETE_KEYS
    ]

    # Module breakdown (only modules that have cases in scope) — keep workspace order
    module_groups: Dict[str, Dict[str, Any]] = {}
    for st in state_map.values():
        mid = str(st["case"].get("module_id") or "")
        if mid not in module_groups:
            module_groups[mid] = {"module_id": mid, "name": module_by_id.get(mid, {}).get("name") or "未分组", "total": 0, "completed": 0, "incomplete": 0, "blocked": 0}
        g = module_groups[mid]
        g["total"] += 1
        if st["completed"]:
            g["completed"] += 1
        else:
            g["incomplete"] += 1
        if st["bucket"] == "blocked":
            g["blocked"] += 1
    module_rows = []
    for m in modules:
        mid = str(m.get("id"))
        if mid in module_groups:
            g = module_groups.pop(mid)
            g["completion_rate"] = _pct(g["completed"], g["total"])
            g["parent_id"] = m.get("parent_id")
            module_rows.append(g)
    for g in module_groups.values():
        g["completion_rate"] = _pct(g["completed"], g["total"])
        g["parent_id"] = None
        module_rows.append(g)

    # Tester daily execution/completion (events that occurred on selected day)
    allowed_modules = _module_subtree(module_id, modules)
    case_ids_in_scope = {str(st["case"].get("id")) for st in state_map.values()}
    day_start_local = datetime.combine(day, time.min, tzinfo=CST)
    day_end_local = datetime.combine(day + timedelta(days=1), time.min, tzinfo=CST)
    day_start_utc = day_start_local.astimezone(timezone.utc)
    day_end_utc = day_end_local.astimezone(timezone.utc)
    events_today: List[Dict[str, Any]] = []
    for ev in events:
        if str(ev.get("case_id")) not in case_ids_in_scope:
            continue
        if allowed_modules is not None:
            case = next((c for c in cases if str(c.get("id")) == str(ev.get("case_id"))), None)
            if not case or case.get("module_id") not in allowed_modules:
                continue
        et = _parse_dt(ev.get("created_at"))
        if not et:
            continue
        if day_start_utc <= et < (now if day == today else day_end_utc):
            events_today.append(ev)
    tester_map: Dict[str, Dict[str, Any]] = {}

    def ensure_tester(name: str) -> Dict[str, Any]:
        if name not in tester_map:
            tester_map[name] = {"name": name, "completed": 0, "executed": 0, "passed": 0, "failed": 0, "blocked": 0, "pass_rate": 0.0, "share": 0.0}
        return tester_map[name]

    # Executed / passed per case: use latest pass/fail event on the selected day
    exec_events_by_case: Dict[str, List[Dict[str, Any]]] = {}
    for ev in events_today:
        if str(ev.get("source")) not in ("auto", "manual"):
            continue
        if str(ev.get("to_status")) in ("auto_passed", "manual_passed", "failed"):
            if tester and ev.get("actor_name") != tester:
                continue
            exec_events_by_case.setdefault(str(ev.get("case_id")), []).append(ev)
    for cid, lst in exec_events_by_case.items():
        lst.sort(key=lambda e: _parse_dt(e.get("created_at")) or datetime.min.replace(tzinfo=timezone.utc))
        latest = lst[-1]
        actor = str(latest.get("actor_name") or "未知")
        row = ensure_tester(actor)
        row["executed"] += 1
        st = state_map.get(cid)
        is_passed = (
            str(latest.get("to_status")) in PASSED
            and st is not None
            and st["completed"]
        )
        if is_passed:
            row["passed"] += 1
            row["completed"] += 1
        elif str(latest.get("to_status")) == "failed":
            row["failed"] += 1
    for ev in events_today:
        if str(ev.get("source")) == "manual" and str(ev.get("to_status")) == "blocked":
            actor = str(ev.get("actor_name") or "未知")
            if tester and actor != tester:
                continue
            ensure_tester(actor)["blocked"] += 1
    total_completed_today = sum(r["completed"] for r in tester_map.values())
    tester_rows = []
    for row in tester_map.values():
        row["pass_rate"] = _pct(row["passed"], row["executed"]) if row["executed"] else 0.0
        row["share"] = _pct(row["completed"], total_completed_today) if total_completed_today else 0.0
        tester_rows.append(row)
    tester_rows.sort(key=lambda r: (-r["completed"], -r["passed"], r["name"]))

    # 7-day trend ending on selected date
    trend = []
    for offset in range(6, -1, -1):
        d = day - timedelta(days=offset)
        if d > today:
            continue
        st_d = _states_for_selected_day(cases, events, modules, d, module_id, tester, now)
        m_d = _day_metrics(st_d, d)
        trend.append({
            "date": d.isoformat(),
            "total": m_d["total"],
            "completed": m_d["completed"],
            "incomplete": m_d["incomplete"],
            "completion_rate": m_d["completion_rate"],
            "newly_completed": m_d["newly_completed"],
            "status_counts": m_d["status_counts"],
        })

    last_actions = {}
    for ev in events:
        moment = _parse_dt(ev.get("created_at"))
        if not moment or moment >= min(day_end_utc, now) or ev.get("source") not in ("manual", "auto"):
            continue
        cid = str(ev.get("case_id"))
        if cid not in last_actions or last_actions[cid][0] < moment:
            last_actions[cid] = (moment, ev.get("source"))
    case_rows = []
    for cid, st in state_map.items():
        c = st["case"]
        case_rows.append({
            "id": cid,
            "title": c.get("title") or "",
            "module_id": c.get("module_id"),
            "module_name": module_by_id.get(str(c.get("module_id")), {}).get("name") or "",
            "priority": c.get("priority") or "",
            "tags": c.get("tags") or [],
            "status": st["status"],
            "bucket": st["bucket"],
            "display_status": STATUS_LABELS.get(st["bucket"], st["bucket"]),
            "needs_retest": st["needs_retest"],
            "completed": st["completed"],
            "actor": st["actor"],
            "cause": next((label for label in ("产品失败","环境故障","数据问题")
                           if str((st.get("latest_event") or {}).get("note") or "").startswith("手工批次 ["+label+"]")), "待研判")
                     if st["bucket"] in ("failed","blocked") else "",
            "last_action": last_actions[cid][0].astimezone(CST).strftime("%Y-%m-%d %H:%M:%S") if cid in last_actions else "",
            "action_type": last_actions[cid][1] if cid in last_actions else "",
            "owner": c.get("owner") or "",
        })
    case_rows.sort(key=lambda r: (0 if r["completed"] else 1, r["priority"], r["title"]))

    return {
        "date": day.isoformat(),
        "today": today.isoformat(),
        "timezone": "Asia/Shanghai",
        "generated_at": now.astimezone(timezone.utc).isoformat(),
        "filters": {"module_id": module_id or "", "tester": tester or ""},
        "metrics": {
            **metrics_core,
            "incomplete_breakdown": incomplete_breakdown,
            "testers_count": len(tester_rows),
        },
        "status_distribution": status_distribution,
        "incomplete_composition": incomplete_composition,
        "modules": module_rows,
        "testers": tester_rows,
        "trend": trend,
        "cases": case_rows,
        "module_options": [{"id": m.get("id"), "name": m.get("name"), "parent_id": m.get("parent_id")} for m in modules],
        "tester_options": sorted({str(ev.get("actor_name")) for ev in events if ev.get("actor_name")} | {r["name"] for r in tester_rows}),
    }
