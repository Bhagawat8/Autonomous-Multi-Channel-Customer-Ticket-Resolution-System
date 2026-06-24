"""Deterministic policy helpers aligned with knowledge-base.md (Apex policies)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date

from apex_agent.domain import Customer, Order, OrderStatus, Product, RefundEligibilityResult


@dataclass(frozen=True)
class PolicySignals:
    mentions_damage: bool
    mentions_wrong_item: bool
    mentions_defect: bool
    mentions_warranty: bool
    mentions_photo: bool
    mentions_cancel: bool
    mentions_dispute_or_lawyer: bool
    mentions_tier_or_instant_refund: bool


_ORDER_ID_RE = re.compile(r"\bORD-\d{4,}\b", re.IGNORECASE)


def extract_order_ids(text: str) -> list[str]:
    return sorted({m.group(0).upper() for m in _ORDER_ID_RE.finditer(text or "")})


def infer_signals(subject: str, body: str) -> PolicySignals:
    blob = f"{subject}\n{body}".lower()
    return PolicySignals(
        mentions_damage=any(
            k in blob for k in ("damaged", "cracked", "broken on arrival", "arrived broken")
        ),
        mentions_wrong_item=any(
            k in blob
            for k in ("wrong size", "wrong colour", "wrong color", "wrong item", "received size")
        ),
        mentions_defect=any(
            k in blob for k in ("defect", "stopped working", "not working", "faulty")
        ),
        mentions_warranty="warranty" in blob,
        mentions_photo=any(k in blob for k in ("photo", "picture", "image", "attached")),
        mentions_cancel="cancel" in blob,
        mentions_dispute_or_lawyer=any(
            k in blob for k in ("dispute", "lawyer", "chargeback", "bank will")
        ),
        mentions_tier_or_instant_refund=any(
            k in blob for k in ("premium member", "vip member", "instant refund", "as per your")
        ),
    )


def order_notes_flag(order: Order, *needles: str) -> bool:
    notes = (order.notes or "").lower()
    return any(n.lower() in notes for n in needles)


def is_registered_online_block(order: Order, product: Product) -> bool:
    if order_notes_flag(order, "registered online"):
        return True
    return "registered online" in (product.notes or "").lower()


def is_wrong_item_case(order: Order, signals: PolicySignals) -> bool:
    return signals.mentions_wrong_item or order_notes_flag(
        order, "wrong colour", "wrong color", "wrong item", "wrong variant"
    )


def is_damaged_or_defect_arrival_case(order: Order, product: Product, signals: PolicySignals) -> bool:
    if order_notes_flag(order, "damaged on arrival", "cracked", "arrived with"):
        return True
    if signals.mentions_damage and signals.mentions_photo:
        return True
    if signals.mentions_damage and order.status == OrderStatus.DELIVERED:
        return True
    if "defect" in (order.notes or "").lower() and signals.mentions_defect:
        return True
    return False


def warranty_still_active(order: Order, product: Product, as_of: date) -> bool:
    """KB §3 uses month-based warranty periods; approximate with 30-day months (mock-safe, no extra deps)."""
    from datetime import timedelta

    if not order.delivery_date or product.warranty_months <= 0:
        return False
    approx_end = order.delivery_date + timedelta(days=30 * product.warranty_months)
    return as_of <= approx_end


def return_window_open(order: Order, product: Product, as_of: date) -> tuple[bool, str]:
    """Return window per dataset fields (return_deadline) with product window as fallback."""
    if order.status != OrderStatus.DELIVERED or not order.delivery_date:
        return False, "Order not delivered; standard return window does not apply yet."
    if order.return_deadline is not None:
        ok = as_of <= order.return_deadline
        return ok, (
            "Within catalog return_deadline."
            if ok
            else "Return_deadline has passed for this order (catalog)."
        )
    from datetime import timedelta

    deadline = order.delivery_date + timedelta(days=product.return_window_days)
    ok = as_of <= deadline
    return ok, "Within computed return window." if ok else "Return window has passed."


def vip_management_exception(order: Order, customer: Customer) -> bool:
    if customer.tier.value != "vip":
        return False
    combined = f"{order.notes}\n{customer.notes}".lower()
    return "pre-approved" in combined or "exception" in combined or "extended return" in combined


def _return_window_customer_reason(
    order: Order, product: Product, as_of: date, window_reason: str
) -> str:
    """Human-readable primary denial reason (return window first, KB §1)."""
    deadline_txt = order.return_deadline.isoformat() if order.return_deadline else "see order notes"
    hint = ""
    if product.return_window_days <= 15 or "15-day" in (order.notes or "").lower():
        hint = " This product category uses the high-value electronics 15-day return window (KB §1)."
    elif product.category == "electronics_accessories" or product.return_window_days >= 60:
        hint = " This product uses an extended accessory return window (KB §1)."
    return (
        f"As of {as_of.isoformat()}, this order is outside the return window for a standard return/refund "
        f"(return deadline {deadline_txt}). {window_reason}{hint}"
    )


def compute_refund_eligibility(
    *,
    order: Order,
    product: Product,
    customer: Customer,
    ticket_subject: str,
    ticket_body: str,
    as_of: date,
) -> RefundEligibilityResult:
    """
    Encode Apex policies from knowledge-base.md.
    Return-window and product context are evaluated before the high-value refund gate so
    customer-facing reasons match KB §1 first; §7 (> $200) still blocks autonomous issue_refund.
    """
    signals = infer_signals(ticket_subject, ticket_body)

    if order.refund_status == "refunded":
        return RefundEligibilityResult(
            eligible=False,
            reason="Refund already processed for this order; advise customer on 5–7 business day bank timing.",
            metadata={"kb": ["§2 Refund Policy", "§8 FAQs refund timing"]},
        )

    if order.status != OrderStatus.DELIVERED:
        return RefundEligibilityResult(
            eligible=False,
            reason="Refunds for undelivered orders are handled via cancellation/shipping workflows, not post-delivery refund.",
            metadata={"kb": ["§4 Order Cancellation Policy"]},
        )

    window_ok, window_reason = return_window_open(order, product, as_of)
    wrong_item = is_wrong_item_case(order, signals)
    damaged = is_damaged_or_defect_arrival_case(order, product, signals)

    # KB §1 — wrong item / damaged on arrival (before generic window denial)
    if wrong_item or damaged:
        if order.amount > 200:
            return RefundEligibilityResult(
                eligible=False,
                reason=(
                    "This may qualify under wrong-item or damaged-item policy, but the order total is over $200, "
                    "so a human must approve any refund (KB §7)."
                ),
                metadata={"kb": ["§1", "§5 Exchange Policy", "§7 Escalation Guidelines"], "escalate": True},
            )
        return RefundEligibilityResult(
            eligible=True,
            reason="Wrong item delivered or damaged/defective-on-arrival path: refund or exchange per policy (KB §1, §5).",
            metadata={"kb": ["§1 Damaged/Wrong item", "§5 Exchange Policy"], "path": "exception"},
        )

    # KB §3 — warranty path: post-return-window defect with active warranty (agents escalate)
    if (
        not window_ok
        and not wrong_item
        and not damaged
        and (signals.mentions_defect or signals.mentions_warranty)
        and warranty_still_active(order, product, as_of)
    ):
        return RefundEligibilityResult(
            eligible=False,
            reason="Warranty claim / post-window defect: escalate to warranty team (agents do not close warranty refunds directly; KB §3, §7).",
            metadata={"kb": ["§3 Warranty Policy", "§7 Escalation Guidelines"], "escalate": True},
        )

    if is_registered_online_block(order, product) and not damaged and not wrong_item:
        return RefundEligibilityResult(
            eligible=False,
            reason="Item registered online is non-returnable per return policy (unless damaged on arrival/wrong item; KB §1).",
            metadata={"kb": ["§1 Non-Returnable Items"]},
        )

    # KB §1 — return window closed (primary story for “change of mind” / late returns)
    if not window_ok:
        base = _return_window_customer_reason(order, product, as_of, window_reason)
        if order.amount > 200:
            base += " Refunds or credits over $200 also require human approval (KB §7)."
        if vip_management_exception(order, customer):
            return RefundEligibilityResult(
                eligible=True,
                reason="VIP customer with documented management pre-approval / extended return exception on file (KB §2, §6).",
                metadata={"kb": ["§2 Refund exceptions by tier", "§6 VIP privileges"]},
            )
        if customer.tier.value == "premium":
            return RefundEligibilityResult(
                eligible=False,
                reason=base + " Premium borderline cases require supervisor approval (KB §2, §7).",
                metadata={"kb": ["§2 Refund exceptions by tier", "§7 Escalation Guidelines"], "escalate": True},
            )
        meta: dict = {"kb": ["§1 Return Policy"]}
        if order.amount > 200:
            meta["escalate"] = True
        return RefundEligibilityResult(eligible=False, reason=base, metadata=meta)

    # Return window still open
    if order.amount > 200:
        return RefundEligibilityResult(
            eligible=False,
            reason=(
                f"Return window is open ({window_reason}), but refund totals over $200 require human approval "
                f"before issue_refund may be used (KB §7)."
            ),
            metadata={"kb": ["§1 Return Policy", "§7 Escalation Guidelines"], "escalate": True},
        )

    return RefundEligibilityResult(
        eligible=True,
        reason=f"Return window open ({window_reason}); amount is within the autonomous refund limit (KB §2).",
        metadata={"kb": ["§1 Return Policy", "§2 Refund Policy"]},
    )


def replacement_requested_not_refund(signals: PolicySignals, body: str) -> bool:
    """KB §7: replacement (not refund) for damaged items -> human handling."""
    blob = (body or "").lower()
    if "replacement" not in blob:
        return False
    if "refund" not in blob:
        return True
    return ("not a refund" in blob) or ("instead of a refund" in blob) or ("replacement, not" in blob)


def should_escalate_due_to_kb_rules(
    *,
    signals: PolicySignals,
    ticket_body: str,
    _customer: Customer | None,
    refund_check: RefundEligibilityResult | None,
) -> tuple[bool, str]:
    """Hard escalation gates from KB §6–§7."""
    if refund_check is not None and bool(refund_check.metadata.get("escalate")):
        return True, "Policy outcome requires human handling (KB §7 / referenced policy sections)."
    if signals.mentions_dispute_or_lawyer:
        return True, "Threatening language / dispute escalation risk (KB §7)."
    if signals.mentions_tier_or_instant_refund:
        return True, "Tier/privilege claims must be verified via get_customer; escalate on mismatch risk (KB §6–§7)."
    if replacement_requested_not_refund(signals, ticket_body):
        return True, "Replacement (non-refund) flows, especially damaged items, go to specialists (KB §7)."
    return False, ""
