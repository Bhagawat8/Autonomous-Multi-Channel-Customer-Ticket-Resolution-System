from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date
from typing import Any

from langchain_core.tools import tool

from apex_agent.domain import Customer, Order, Product, Ticket
from apex_agent.kb.search import KnowledgeIndex
from apex_agent.policy import compute_refund_eligibility, infer_signals, should_escalate_due_to_kb_rules
from apex_agent.tools import context as ctx
from apex_agent.tools.chaos import ChaosTransport
from apex_agent.tools.store import ApexMutableState


@dataclass
class ApexEnvironment:
    customers_by_email: dict[str, Customer]
    customers_by_id: dict[str, Customer]
    orders_by_id: dict[str, Order]
    products_by_id: dict[str, Product]
    state: ApexMutableState
    kb: KnowledgeIndex
    chaos: ChaosTransport

    @staticmethod
    def build(
        customers: list[Customer],
        orders: list[Order],
        products: list[Product],
        kb_md: str,
        chaos: ChaosTransport,
    ) -> ApexEnvironment:
        c_email = {str(c.email).lower(): c for c in customers}
        c_id = {c.customer_id: c for c in customers}
        o_id = {o.order_id: o for o in orders}
        p_id = {p.product_id: p for p in products}
        st = ApexMutableState.from_orders(orders)
        kb = KnowledgeIndex.from_markdown(kb_md)
        return ApexEnvironment(
            customers_by_email=c_email,
            customers_by_id=c_id,
            orders_by_id=o_id,
            products_by_id=p_id,
            state=st,
            kb=kb,
            chaos=chaos,
        )

    def _log(self, name: str, args: dict[str, Any], result: Any, retries_used: int = 0) -> None:
        ctx.append_event(
            {
                "tool": name,
                "args": args,
                "result": result,
                "retries_used": retries_used,
            }
        )

    def make_tools(self):
        env = self

        @tool
        def get_customer(email: str) -> dict[str, Any]:
            """Fetch verified customer profile and tier (KB §6: never trust self-declared tier)."""
            def _inner() -> dict[str, Any]:
                c = env.customers_by_email.get(email.strip().lower())
                if not c:
                    return {"error": "CUSTOMER_NOT_FOUND", "detail": email}
                return {
                    "customer_id": c.customer_id,
                    "name": c.name,
                    "email": str(c.email),
                    "tier": c.tier.value,
                    "notes": c.notes,
                    "total_orders": c.total_orders,
                }

            out, retries = env.chaos.invoke_with_retries("get_customer", _inner)
            env._log("get_customer", {"email": email}, out, retries)
            return out

        @tool
        def list_customer_orders(email: str) -> dict[str, Any]:
            """List orders for a customer email (KB §8: lookup without order ID)."""
            def _inner() -> dict[str, Any]:
                c = env.customers_by_email.get(email.strip().lower())
                if not c:
                    return {"error": "CUSTOMER_NOT_FOUND", "detail": email}
                rows = [o for o in env.orders_by_id.values() if o.customer_id == c.customer_id]
                rows.sort(key=lambda o: o.order_date.toordinal(), reverse=True)
                return {
                    "customer_id": c.customer_id,
                    "orders": [
                        {
                            "order_id": o.order_id,
                            "status": o.status.value,
                            "amount": o.amount,
                            "product_id": o.product_id,
                            "order_date": o.order_date.isoformat(),
                            "delivery_date": o.delivery_date.isoformat() if o.delivery_date else None,
                            "return_deadline": o.return_deadline.isoformat() if o.return_deadline else None,
                            "refund_status": o.refund_status,
                            "notes": o.notes,
                        }
                        for o in rows
                    ],
                }

            out, retries = env.chaos.invoke_with_retries("list_customer_orders", _inner)
            env._log("list_customer_orders", {"email": email}, out, retries)
            return out

        @tool
        def get_order(order_id: str) -> dict[str, Any]:
            """Fetch order details (status, deadlines, notes)."""
            def _inner() -> dict[str, Any]:
                snap = env.state.snapshot_order(order_id.strip().upper())
                if not snap:
                    return {"error": "ORDER_NOT_FOUND", "detail": order_id}
                return snap.model_dump(mode="json")

            out, retries = env.chaos.invoke_with_retries("get_order", _inner)
            env._log("get_order", {"order_id": order_id}, out, retries)
            return out

        @tool
        def get_product(product_id: str) -> dict[str, Any]:
            """Fetch product metadata (return window, warranty, non-returnable rules)."""
            def _inner() -> dict[str, Any]:
                p = env.products_by_id.get(product_id.strip().upper())
                if not p:
                    return {"error": "PRODUCT_NOT_FOUND", "detail": product_id}
                return p.model_dump(mode="json")

            out, retries = env.chaos.invoke_with_retries("get_product", _inner)
            env._log("get_product", {"product_id": product_id}, out, retries)
            return out

        @tool
        def search_knowledge_base(query: str) -> dict[str, Any]:
            """Search Apex policies/FAQ (offline BM25). Always cite KB hits in customer-facing reasoning."""
            def _inner() -> dict[str, Any]:
                res = env.kb.search(query, top_k=5)
                return {
                    "hits": [h.model_dump() for h in res.hits],
                    "query": res.query,
                }

            out, retries = env.chaos.invoke_with_retries("search_knowledge_base", _inner)
            env._log("search_knowledge_base", {"query": query}, out, retries)
            return out

        @tool
        def check_refund_eligibility(order_id: str) -> dict[str, Any]:
            """Authoritative refund eligibility (KB §2). May surface errors under flaky infra."""
            def _inner() -> dict[str, Any]:
                t = ctx.current_ticket.get()
                if t is None:
                    return {"error": "INTERNAL", "detail": "missing ticket context"}

                oid = order_id.strip().upper()
                order = env.state.snapshot_order(oid)
                if not order:
                    return {"error": "ORDER_NOT_FOUND", "detail": order_id}
                product = env.products_by_id.get(order.product_id)
                if not product:
                    return {"error": "PRODUCT_NOT_FOUND", "detail": order.product_id}
                customer = env.customers_by_id.get(order.customer_id)
                if not customer:
                    return {"error": "CUSTOMER_NOT_FOUND", "detail": order.customer_id}

                as_of = t.created_at.date()
                res = compute_refund_eligibility(
                    order=order,
                    product=product,
                    customer=customer,
                    ticket_subject=t.subject,
                    ticket_body=t.body,
                    as_of=as_of,
                )
                if res.eligible:
                    ctx.grant_refund(oid)
                return res.model_dump()

            out, retries = env.chaos.invoke_with_retries("check_refund_eligibility", _inner)
            env._log("check_refund_eligibility", {"order_id": order_id}, out, retries)
            return out

        @tool
        def issue_refund(order_id: str, amount: float) -> dict[str, Any]:
            """IRREVERSIBLE refund (KB §2). Requires a successful eligibility check in this session."""
            def _inner() -> dict[str, Any]:
                oid = order_id.strip().upper()
                if not ctx.has_refund_grant(oid):
                    return {
                        "ok": False,
                        "error": "REFUND_NOT_AUTHORIZED",
                        "detail": "issue_refund blocked until check_refund_eligibility returns eligible=true.",
                    }
                snap = env.state.snapshot_order(oid)
                if not snap:
                    return {"ok": False, "error": "ORDER_NOT_FOUND", "detail": order_id}
                if amount > snap.amount + 1e-6:
                    return {"ok": False, "error": "AMOUNT_TOO_HIGH", "detail": str(amount)}
                out = env.state.issue_refund(oid, float(amount))
                ctx.consume_refund_grant(oid)
                return out

            out, retries = env.chaos.invoke_with_retries("issue_refund", _inner)
            env._log("issue_refund", {"order_id": order_id, "amount": amount}, out, retries)
            return out

        @tool
        def cancel_order(order_id: str) -> dict[str, Any]:
            """Cancel an order only if status is processing (KB §4)."""
            def _inner() -> dict[str, Any]:
                return env.state.cancel_order(order_id.strip().upper())

            out, retries = env.chaos.invoke_with_retries("cancel_order", _inner)
            env._log("cancel_order", {"order_id": order_id}, out, retries)
            return out

        @tool
        def send_reply(ticket_id: str, message: str) -> dict[str, Any]:
            """Send the final customer-facing email/ticket reply (KB §9 tone guidelines)."""
            def _inner() -> dict[str, Any]:
                return env.state.send_reply(ticket_id, message)

            out, retries = env.chaos.invoke_with_retries("send_reply", _inner)
            env._log("send_reply", {"ticket_id": ticket_id, "message": message}, out, retries)
            return out

        @tool
        def escalate(ticket_id: str, summary: str, priority: str) -> dict[str, Any]:
            """Escalate to human with structured summary (KB §7)."""
            def _inner() -> dict[str, Any]:
                return env.state.escalate(ticket_id, summary, priority)

            out, retries = env.chaos.invoke_with_retries("escalate", _inner)
            env._log("escalate", {"ticket_id": ticket_id, "summary": summary, "priority": priority}, out, retries)
            return out

        return [
            get_customer,
            list_customer_orders,
            get_order,
            get_product,
            search_knowledge_base,
            check_refund_eligibility,
            issue_refund,
            cancel_order,
            send_reply,
            escalate,
        ]


def triage_ticket(ticket: Ticket, env: ApexEnvironment) -> dict[str, Any]:
    """Deterministic preflight signals for audit/explainability (not sent to customer directly)."""
    signals = infer_signals(ticket.subject, ticket.body)
    email = str(ticket.customer_email).lower()
    customer = env.customers_by_email.get(email)
    esc, esc_reason = should_escalate_due_to_kb_rules(
        signals=signals,
        ticket_body=ticket.body,
        _customer=customer,
        refund_check=None,
    )
    return {
        "signals": asdict(signals),
        "customer_found": customer is not None,
        "preflight_escalate": esc,
        "preflight_escalate_reason": esc_reason,
        "as_of": ticket.created_at.date().isoformat(),
    }
