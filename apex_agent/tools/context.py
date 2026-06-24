from __future__ import annotations

from contextvars import ContextVar
from typing import Any

from apex_agent.domain import Ticket

current_ticket: ContextVar[Ticket | None] = ContextVar("current_ticket", default=None)
tool_events: ContextVar[list[dict[str, Any]]] = ContextVar("tool_events", default=None)
refund_grants: ContextVar[set[str]] = ContextVar("refund_grants", default=None)


def reset_tool_context(ticket: Ticket) -> None:
    current_ticket.set(ticket)
    tool_events.set([])
    refund_grants.set(set())


def append_event(event: dict[str, Any]) -> None:
    buf = tool_events.get()
    if buf is None:
        return
    buf.append(event)


def grant_refund(order_id: str) -> None:
    grants = refund_grants.get()
    if grants is not None:
        grants.add(order_id.upper())


def consume_refund_grant(order_id: str) -> bool:
    grants = refund_grants.get()
    if grants is None:
        return False
    oid = order_id.upper()
    if oid in grants:
        grants.remove(oid)
        return True
    return False


def has_refund_grant(order_id: str) -> bool:
    grants = refund_grants.get()
    return grants is not None and order_id.upper() in grants
