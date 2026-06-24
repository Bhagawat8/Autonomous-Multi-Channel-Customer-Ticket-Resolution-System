from __future__ import annotations

import json
from pathlib import Path
from typing import TypeVar

from pydantic import TypeAdapter

from apex_agent.domain import Customer, Order, Product, Ticket

T = TypeVar("T")


def _read_json(path: Path) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError(f"{path} must contain a JSON array")
    return data


def load_tickets(path: Path) -> list[Ticket]:
    rows = _read_json(path)
    return TypeAdapter(list[Ticket]).validate_python(rows)


def load_orders(path: Path) -> list[Order]:
    rows = _read_json(path)
    return TypeAdapter(list[Order]).validate_python(rows)


def load_customers(path: Path) -> list[Customer]:
    rows = _read_json(path)
    return TypeAdapter(list[Customer]).validate_python(rows)


def load_products(path: Path) -> list[Product]:
    rows = _read_json(path)
    return TypeAdapter(list[Product]).validate_python(rows)


def index_by_id(rows: list, id_field: str) -> dict[str, object]:
    out: dict[str, object] = {}
    for row in rows:
        key = getattr(row, id_field)
        out[str(key)] = row
    return out
