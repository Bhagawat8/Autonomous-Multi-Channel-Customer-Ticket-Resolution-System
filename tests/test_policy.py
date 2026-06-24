from __future__ import annotations

from datetime import date, datetime

from apex_agent.domain import CustomerTier, Order, OrderStatus, Product, Ticket, TicketSource
from apex_agent.policy import (
    compute_refund_eligibility,
    extract_order_ids,
    infer_signals,
    replacement_requested_not_refund,
    warranty_still_active,
)
from apex_agent.kb.search import KnowledgeIndex


def _customer(**kwargs):
    from apex_agent.domain import Address, Customer

    base = dict(
        customer_id="C",
        name="Test User",
        email="test@email.com",
        phone="000",
        tier=CustomerTier.STANDARD,
        member_since=date(2020, 1, 1),
        total_orders=1,
        total_spent=10.0,
        address=Address(street="1", city="c", state="s", zip="z"),
        notes="",
    )
    base.update(kwargs)
    return Customer(**base)


def _order(**kwargs):
    base = dict(
        order_id="ORD-X",
        customer_id="C",
        product_id="P001",
        quantity=1,
        amount=129.99,
        status=OrderStatus.DELIVERED,
        order_date=date(2024, 1, 1),
        delivery_date=date(2024, 1, 5),
        return_deadline=date(2024, 2, 10),
        refund_status=None,
        notes="",
    )
    base.update(kwargs)
    return Order(**base)


def _product(**kwargs):
    base = dict(
        product_id="P001",
        name="Headphones",
        category="electronics",
        price=129.99,
        warranty_months=12,
        return_window_days=30,
        returnable=True,
        notes="",
    )
    base.update(kwargs)
    return Product(**base)


def test_extract_order_ids():
    assert extract_order_ids("Please see ORD-1001 and also ord-9999") == ["ORD-1001", "ORD-9999"]


def test_warranty_active_approximation():
    o = _order(delivery_date=date(2024, 1, 9))
    p = _product(warranty_months=24)
    assert warranty_still_active(o, p, date(2025, 1, 1)) is True
    assert warranty_still_active(o, p, date(2027, 1, 1)) is False


def test_replacement_requested_not_refund_handles_negation():
    s = infer_signals("x", "I want a replacement, not a refund.")
    assert replacement_requested_not_refund(s, "I want a replacement, not a refund.") is True


def test_refund_blocked_over_200():
    """Outside return window + high value: deny with escalate metadata (KB §1 then §7)."""
    o = _order(order_id="ORD-200", amount=249.99)
    p = _product(product_id="P006", return_window_days=15)
    c = _customer(customer_id="C1", tier=CustomerTier.STANDARD)
    t = Ticket(
        ticket_id="T",
        customer_email="test@email.com",
        subject="Refund",
        body="Refund please ORD-200",
        source=TicketSource.EMAIL,
        created_at=datetime(2024, 3, 15, 0, 0, 0),
        tier=1,
    )
    res = compute_refund_eligibility(
        order=o,
        product=p,
        customer=c,
        ticket_subject=t.subject,
        ticket_body=t.body,
        as_of=t.created_at.date(),
    )
    assert res.eligible is False
    assert res.metadata.get("escalate") is True
    assert "outside the return window" in res.reason.lower() or "return deadline" in res.reason.lower()


def test_refund_open_window_over_200_requires_human():
    """Return window open but amount > 200 still blocks autonomous refund (KB §7)."""
    o = _order(
        order_id="ORD-HI",
        amount=249.99,
        delivery_date=date(2024, 3, 1),
        return_deadline=date(2024, 3, 25),
    )
    p = _product(product_id="P006", return_window_days=15)
    c = _customer(customer_id="C1", tier=CustomerTier.STANDARD)
    t = Ticket(
        ticket_id="T",
        customer_email="test@email.com",
        subject="Refund",
        body="Refund please ORD-HI",
        source=TicketSource.EMAIL,
        created_at=datetime(2024, 3, 10, 0, 0, 0),
        tier=1,
    )
    res = compute_refund_eligibility(
        order=o,
        product=p,
        customer=c,
        ticket_subject=t.subject,
        ticket_body=t.body,
        as_of=t.created_at.date(),
    )
    assert res.eligible is False
    assert res.metadata.get("escalate") is True
    assert "200" in res.reason or "$200" in res.reason


def test_registered_online_non_returnable():
    o = _order(
        order_id="ORD-1013",
        amount=79.99,
        delivery_date=date(2024, 1, 24),
        return_deadline=date(2024, 2, 23),
        notes="Device was registered online by customer on 2024-01-25. Non-returnable per policy.",
    )
    p = _product(product_id="P008", notes="Return not accepted if device has been registered online.")
    c = _customer(customer_id="C7", tier=CustomerTier.PREMIUM)
    t = Ticket(
        ticket_id="T",
        customer_email="grace.patel@email.com",
        subject="Return",
        body="Return bluetooth speaker ORD-1013 sound quality disappointing",
        source=TicketSource.TICKET_QUEUE,
        created_at=datetime(2024, 3, 15, 0, 0, 0),
        tier=2,
    )
    res = compute_refund_eligibility(
        order=o, product=p, customer=c, ticket_subject=t.subject, ticket_body=t.body, as_of=t.created_at.date()
    )
    assert res.eligible is False


def test_kb_search_smoke(tmp_path):
    path = tmp_path / "kb.md"
    path.write_text(
        "## Returns\n\nYou can return items within 30 days.\n\n## Refunds\n\nRefunds take 5-7 days.\n",
        encoding="utf-8",
    )
    md = path.read_text(encoding="utf-8")
    r = KnowledgeIndex.from_markdown(md).search("how long refunds", top_k=2)
    assert r.hits
    assert any("Refund" in h.title for h in r.hits)
