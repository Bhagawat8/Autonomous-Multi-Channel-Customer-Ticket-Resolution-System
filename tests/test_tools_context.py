from __future__ import annotations

from datetime import datetime

from apex_agent.domain import Ticket, TicketSource
from apex_agent.tools import context as ctx


def test_refund_grant_roundtrip():
    t = Ticket(
        ticket_id="TKT-X",
        customer_email="a@b.com",
        subject="s",
        body="b",
        source=TicketSource.EMAIL,
        created_at=datetime(2024, 1, 1, 0, 0, 0),
        tier=1,
    )
    ctx.reset_tool_context(t)
    assert ctx.has_refund_grant("ORD-1") is False
    ctx.grant_refund("ord-1")
    assert ctx.has_refund_grant("ORD-1") is True
    assert ctx.consume_refund_grant("ORD-1") is True
    assert ctx.has_refund_grant("ORD-1") is False
