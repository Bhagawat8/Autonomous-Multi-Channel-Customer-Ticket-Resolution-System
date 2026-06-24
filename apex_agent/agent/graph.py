from __future__ import annotations

import json
import logging
from typing import Any

try:
    from langgraph.prebuilt import create_react_agent
except ImportError:  # pragma: no cover
    from langgraph.prebuilt.chat_agent_executor import create_react_agent  # type: ignore

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_openai import ChatOpenAI

from apex_agent.agent.prompts import SYSTEM_PROMPT, terminal_repair_user_message
from apex_agent.config import Settings
from apex_agent.domain import Ticket
from apex_agent.tools import context as ctx
from apex_agent.tools.impl import ApexEnvironment

logger = logging.getLogger(__name__)


def build_agent(env: ApexEnvironment, settings: Settings):
    if not settings.openai_api_key:
        raise RuntimeError("Missing OPENAI_API_KEY (set in environment or .env).")
    llm = ChatOpenAI(
        api_key=settings.openai_api_key,
        model=settings.openai_model,
        temperature=0.2,
        max_completion_tokens=16384,
    )
    tools = env.make_tools()
    return create_react_agent(llm, tools)


def _ticket_user_message(ticket: Ticket) -> str:
    payload = {
        "ticket_id": ticket.ticket_id,
        "customer_email": str(ticket.customer_email),
        "subject": ticket.subject,
        "body": ticket.body,
        "source": ticket.source.value,
        "created_at": ticket.created_at.isoformat(),
        "priority_hint_tier": ticket.tier,
    }
    return json.dumps(payload, ensure_ascii=False)


def _has_send_reply(messages: list[BaseMessage]) -> bool:
    for m in messages:
        if isinstance(m, AIMessage) and m.tool_calls:
            for tc in m.tool_calls:
                if tc.get("name") == "send_reply":
                    return True
        if isinstance(m, ToolMessage) and m.name == "send_reply":
            return True
    return False


def _has_escalate(messages: list[BaseMessage]) -> bool:
    for m in messages:
        if isinstance(m, AIMessage) and m.tool_calls:
            for tc in m.tool_calls:
                if tc.get("name") == "escalate":
                    return True
        if isinstance(m, ToolMessage) and m.name == "escalate":
            return True
    return False


def _terminal_tool_used(messages: list[BaseMessage]) -> bool:
    return _has_send_reply(messages) or _has_escalate(messages)


def _get_customer_first_name(shop: ApexEnvironment, ticket: Ticket) -> str:
    email = str(ticket.customer_email).lower()
    cust = shop.customers_by_email.get(email)
    if cust:
        return cust.name.split()[0]
    return "there"


def _force_escalate(shop: ApexEnvironment, ticket: Ticket, reason: str = "") -> dict[str, Any]:
    summary = (
        "Automated agent did not complete a terminal action (send_reply or escalate). "
        "Queued for human review. " + reason
    ).strip()
    result = shop.state.escalate(ticket.ticket_id, summary, "high")
    ctx.append_event(
        {
            "tool": "escalate",
            "args": {
                "ticket_id": ticket.ticket_id,
                "summary": summary,
                "priority": "high",
            },
            "result": result,
            "retries_used": 0,
        }
    )
    return result


def _force_send_reply(shop: ApexEnvironment, ticket: Ticket, message: str) -> dict[str, Any]:
    result = shop.state.send_reply(ticket.ticket_id, message)
    ctx.append_event(
        {
            "tool": "send_reply",
            "args": {"ticket_id": ticket.ticket_id, "message": message},
            "result": result,
            "retries_used": 0,
        }
    )
    return result


def _safe_invoke(agent, messages, recursion_limit: int) -> dict[str, Any]:
    """Invoke the agent with error handling for API / token / recursion errors."""
    try:
        return dict(
            agent.invoke(
                {"messages": messages},
                config={"recursion_limit": recursion_limit},
            )
        )
    except Exception as exc:
        logger.warning("Agent invoke failed (%s: %s); will attempt recovery.", type(exc).__name__, exc)
        return {"messages": list(messages), "_invoke_error": str(exc)}


def run_ticket(
    agent,
    ticket: Ticket,
    shop_env: ApexEnvironment | None = None,
    *,
    recursion_limit: int = 60,
    max_repairs: int = 2,
) -> dict[str, Any]:
    """Run the LangGraph react agent for a single ticket (sync).

    Guarantees:
    - At least one of send_reply / escalate is called (repair loop + deterministic fallback).
    - API errors (max_tokens, 400, etc.) are caught and handled, not bubbled.
    - Customer always receives a reply (send_reply) even if escalation was needed.
    """
    ctx.reset_tool_context(ticket)
    messages: list[BaseMessage] = [
        SystemMessage(content=SYSTEM_PROMPT),
        HumanMessage(content=_ticket_user_message(ticket)),
    ]

    out = _safe_invoke(agent, messages, recursion_limit)
    invoke_error = out.pop("_invoke_error", None)
    msgs: list[BaseMessage] = list(out.get("messages", []))

    # Repair loop: try to get the model to call a terminal tool
    repairs = 0
    while not _terminal_tool_used(msgs) and repairs < max_repairs and invoke_error is None:
        msgs = msgs + [HumanMessage(content=terminal_repair_user_message(ticket.ticket_id))]
        out = _safe_invoke(agent, msgs, max(32, recursion_limit))
        invoke_error = out.pop("_invoke_error", None)
        msgs = list(out.get("messages", []))
        repairs += 1

    # Phase 1: Ensure at least one terminal action exists
    forced = False
    if not _terminal_tool_used(msgs) and shop_env is not None:
        reason = f"invoke_error={invoke_error}" if invoke_error else ""
        _force_escalate(shop_env, ticket, reason)
        forced = True

    # Phase 2: Ensure the customer always gets a reply
    reply_sent = _has_send_reply(msgs)
    if not reply_sent and shop_env is not None:
        greeting = _get_customer_first_name(shop_env, ticket)
        ack_msg = (
            f"Hi {greeting},\n\n"
            "Thank you for reaching out. Your case has been escalated to a specialist "
            "who will review it and follow up with you shortly. "
            "We appreciate your patience.\n\n"
            "Warm regards,\nApex Support"
        )
        _force_send_reply(shop_env, ticket, ack_msg)

    out["messages"] = msgs
    out["_audit_tool_events"] = list(ctx.tool_events.get() or [])
    out["_terminal_repairs_used"] = repairs
    out["_forced_terminal_escalation"] = forced
    out["_invoke_error"] = invoke_error
    return out
