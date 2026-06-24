from __future__ import annotations

from datetime import date, datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class OrderStatus(StrEnum):
    PROCESSING = "processing"
    SHIPPED = "shipped"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"


class TicketSource(StrEnum):
    EMAIL = "email"
    TICKET_QUEUE = "ticket_queue"


class Ticket(BaseModel):
    model_config = ConfigDict(extra="ignore")

    ticket_id: str
    customer_email: EmailStr
    subject: str
    body: str
    source: TicketSource
    created_at: datetime
    tier: int = Field(ge=1, le=3)
    expected_action: str | None = None


class Address(BaseModel):
    model_config = ConfigDict(extra="ignore")

    street: str
    city: str
    state: str
    zip: str


class CustomerTier(StrEnum):
    STANDARD = "standard"
    PREMIUM = "premium"
    VIP = "vip"


class Customer(BaseModel):
    model_config = ConfigDict(extra="ignore")

    customer_id: str
    name: str
    email: EmailStr
    phone: str
    tier: CustomerTier
    member_since: date
    total_orders: int
    total_spent: float
    address: Address
    notes: str


class Order(BaseModel):
    model_config = ConfigDict(extra="ignore")

    order_id: str
    customer_id: str
    product_id: str
    quantity: int
    amount: float
    status: OrderStatus
    order_date: date
    delivery_date: date | None
    return_deadline: date | None
    refund_status: str | None
    notes: str


class Product(BaseModel):
    model_config = ConfigDict(extra="ignore")

    product_id: str
    name: str
    category: str
    price: float
    warranty_months: int
    return_window_days: int
    returnable: bool
    notes: str


class ToolError(BaseModel):
    model_config = ConfigDict(extra="ignore")

    error: str
    detail: str | None = None


class RefundEligibilityResult(BaseModel):
    model_config = ConfigDict(extra="ignore")

    eligible: bool
    reason: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class SendReplyResult(BaseModel):
    model_config = ConfigDict(extra="ignore")

    ok: bool
    ticket_id: str
    message_id: str


class EscalateResult(BaseModel):
    model_config = ConfigDict(extra="ignore")

    ok: bool
    ticket_id: str
    escalation_id: str
    priority: str


class IssueRefundResult(BaseModel):
    model_config = ConfigDict(extra="ignore")

    ok: bool
    order_id: str
    refund_id: str
    amount: float


class KBHit(BaseModel):
    model_config = ConfigDict(extra="ignore")

    chunk_id: str
    title: str
    score: float
    excerpt: str


class KnowledgeSearchResult(BaseModel):
    model_config = ConfigDict(extra="ignore")

    query: str
    hits: list[KBHit]


class Outcome(StrEnum):
    RESOLVED = "resolved"
    ESCALATED = "escalated"
    FAILED = "failed"
