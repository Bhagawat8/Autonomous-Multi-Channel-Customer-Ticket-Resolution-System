from __future__ import annotations

import hashlib
import json
from datetime import datetime
from typing import Any

from langchain_core.messages import AIMessage, BaseMessage

from apex_agent.domain import Outcome, Ticket
from apex_agent.tools import context as ctx


def _stable_hash(obj: Any) -> str:
    raw = json.dumps(obj, sort_keys=True, default=str, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:16]


def _tool_names_from_lc_messages(messages: list[BaseMessage]) -> list[str]:
    """Extract unique tool call names from LangChain messages (deduplicated by name+args)."""
    names: list[str] = []
    seen: set[tuple[str, str]] = set()
    for m in messages:
        if isinstance(m, AIMessage) and m.tool_calls:
            for tc in m.tool_calls:
                name = str(tc.get("name", ""))
                args_key = json.dumps(tc.get("args", {}), sort_keys=True, default=str)
                key = (name, args_key)
                if key not in seen:
                    names.append(name)
                    seen.add(key)
    return names


def _rule_based_confidence(
    *,
    outcome: Outcome,
    min_ok: bool,
    triage: dict[str, Any],
    forced_escalation: bool,
    has_send_reply: bool,
    has_invoke_error: bool,
) -> float:
    """Rough 0-1 score for audit / judging (not model self-report)."""
    base = 0.55
    if triage.get("preflight_escalate"):
        base = 0.45
    if outcome in (Outcome.RESOLVED, Outcome.ESCALATED):
        base += 0.25
    if min_ok:
        base += 0.12
    if has_send_reply:
        base += 0.06
    if forced_escalation:
        base -= 0.08
    if has_invoke_error:
        base -= 0.10
    return max(0.0, min(1.0, round(base, 3)))


def build_decision_record(
    *,
    ticket: Ticket,
    model: str,
    started_at: datetime,
    finished_at: datetime,
    invoke_result: dict[str, Any] | None,
    triage: dict[str, Any],
    error: str | None,
) -> dict[str, Any]:
    messages = (invoke_result or {}).get("messages", []) if invoke_result else []
    lc_names = _tool_names_from_lc_messages(messages)

    raw_events = (invoke_result or {}).get("_audit_tool_events") if invoke_result else None
    if isinstance(raw_events, list) and raw_events:
        tool_events = list(raw_events)
    else:
        tool_events = list(ctx.tool_events.get() or [])

    tool_names = [e.get("tool") for e in tool_events if isinstance(e, dict)]
    name_set = {str(n) for n in tool_names if n}
    if not name_set:
        name_set = {str(n) for n in lc_names if n}

    distinct_tool_count = len(sorted(name_set))
    tool_event_count = len(tool_events)
    min_ok = tool_event_count >= 3 or len(name_set) >= 3

    has_reply = "send_reply" in name_set
    has_esc = "escalate" in name_set
    has_invoke_error = bool((invoke_result or {}).get("_invoke_error"))

    if has_reply and has_esc:
        outcome = Outcome.ESCALATED
    elif has_reply:
        outcome = Outcome.RESOLVED
    elif has_esc:
        outcome = Outcome.ESCALATED
    else:
        outcome = Outcome.FAILED

    terminal_ok = outcome in (Outcome.RESOLVED, Outcome.ESCALATED)
    forced = bool((invoke_result or {}).get("_forced_terminal_escalation"))

    final_text: str | None = None
    for m in reversed(messages):
        if isinstance(m, AIMessage) and (m.text or "").strip():
            final_text = (m.text or "").strip()
            break

    enriched: list[dict[str, Any]] = []
    for ev in tool_events:
        res = ev.get("result") if isinstance(ev, dict) else None
        if isinstance(ev, dict):
            enriched.append({**ev, "result_sha256_16": _stable_hash(res)})

    rec: dict[str, Any] = {
        "ticket_id": ticket.ticket_id,
        "started_at": started_at.isoformat(),
        "finished_at": finished_at.isoformat(),
        "model": model,
        "outcome": outcome.value,
        "triage": triage,
        "tool_events": enriched,
        "tool_event_count": tool_event_count,
        "distinct_tool_count": distinct_tool_count,
        "min_tool_calls_satisfied": min_ok,
        "langchain_tool_trace": lc_names,
        "customer_reply_sent": has_reply,
        "final_assistant_text": final_text,
        "error": error,
        "terminal_action_satisfied": terminal_ok,
        "forced_terminal_escalation": forced,
        "terminal_repairs_used": (invoke_result or {}).get("_terminal_repairs_used"),
        "invoke_error_recovered": has_invoke_error,
        "rule_based_confidence": _rule_based_confidence(
            outcome=outcome,
            min_ok=min_ok,
            triage=triage,
            forced_escalation=forced,
            has_send_reply=has_reply,
            has_invoke_error=has_invoke_error,
        ),
    }

    rule_flags: list[str] = []
    if not min_ok and outcome in (Outcome.RESOLVED, Outcome.ESCALATED):
        rule_flags.append("low_tool_depth_by_trace_or_events")
    if forced:
        rule_flags.append("forced_escalation_missing_terminal_tools")
    if has_invoke_error and terminal_ok:
        rule_flags.append("recovered_from_invoke_error")
    if has_esc and not has_reply:
        rule_flags.append("escalated_without_customer_reply")
    if rule_flags:
        rec["rule_flags"] = rule_flags
    return rec


def write_audit_log(path: str, records: list[dict[str, Any]]) -> None:
    records_sorted = sorted(records, key=lambda r: r["ticket_id"])
    with open(path, "w", encoding="utf-8") as f:
        json.dump(records_sorted, f, indent=2, ensure_ascii=False)
