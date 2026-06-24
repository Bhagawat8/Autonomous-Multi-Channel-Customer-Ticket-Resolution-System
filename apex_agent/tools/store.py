from __future__ import annotations

import threading
import uuid
from dataclasses import dataclass, field
from typing import Any

from apex_agent.domain import Order, OrderStatus


@dataclass
class ApexMutableState:
    """Serialized writes for refunds/cancellations/replies (thread-safe mocks)."""

    _lock: threading.Lock = field(default_factory=threading.Lock)
    _orders: dict[str, Order] = field(default_factory=dict)
    _reply_log: list[dict[str, Any]] = field(default_factory=list)
    _escalation_log: list[dict[str, Any]] = field(default_factory=list)
    _refund_log: list[dict[str, Any]] = field(default_factory=list)

    @classmethod
    def from_orders(cls, orders: list[Order]) -> ApexMutableState:
        st = cls()
        for o in orders:
            st._orders[o.order_id] = o.model_copy(deep=True)
        return st

    def snapshot_order(self, order_id: str) -> Order | None:
        with self._lock:
            o = self._orders.get(order_id)
            return o.model_copy(deep=True) if o else None

    def cancel_order(self, order_id: str) -> dict[str, Any]:
        with self._lock:
            o = self._orders.get(order_id)
            if not o:
                return {"ok": False, "error": "ORDER_NOT_FOUND", "detail": order_id}
            if o.status == OrderStatus.PROCESSING:
                o.status = OrderStatus.CANCELLED
                return {"ok": True, "order_id": order_id, "status": "cancelled"}
            if o.status == OrderStatus.SHIPPED:
                return {
                    "ok": False,
                    "error": "NOT_CANCELLABLE_SHIPPED",
                    "detail": "Orders in shipped status cannot be cancelled (KB §4).",
                }
            return {
                "ok": False,
                "error": "NOT_CANCELLABLE_DELIVERED",
                "detail": "Delivered orders cannot be cancelled (KB §4).",
            }

    def issue_refund(self, order_id: str, amount: float) -> dict[str, Any]:
        with self._lock:
            o = self._orders.get(order_id)
            if not o:
                return {"ok": False, "error": "ORDER_NOT_FOUND", "detail": order_id}
            rid = f"RFND-{uuid.uuid4().hex[:10].upper()}"
            o.refund_status = "refunded"
            rec = {"refund_id": rid, "order_id": order_id, "amount": amount}
            self._refund_log.append(rec)
            return {"ok": True, **rec}

    def send_reply(self, ticket_id: str, message: str) -> dict[str, Any]:
        with self._lock:
            mid = f"MSG-{uuid.uuid4().hex[:10].upper()}"
            self._reply_log.append({"ticket_id": ticket_id, "message_id": mid, "message": message})
            return {"ok": True, "ticket_id": ticket_id, "message_id": mid}

    def escalate(self, ticket_id: str, summary: str, priority: str) -> dict[str, Any]:
        with self._lock:
            eid = f"ESC-{uuid.uuid4().hex[:10].upper()}"
            self._escalation_log.append(
                {
                    "escalation_id": eid,
                    "ticket_id": ticket_id,
                    "summary": summary,
                    "priority": priority,
                }
            )
            return {"ok": True, "ticket_id": ticket_id, "escalation_id": eid, "priority": priority}
