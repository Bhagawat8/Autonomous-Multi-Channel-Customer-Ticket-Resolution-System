from __future__ import annotations

import asyncio
import json
import logging
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from apex_agent.agent.graph import build_agent, run_ticket
from apex_agent.audit import build_decision_record
from apex_agent.config import Settings
from apex_agent.domain import Customer, Order, Product, Ticket, TicketSource
from apex_agent.loaders import load_customers, load_orders, load_products, load_tickets
from apex_agent.tools import context as ctx
from apex_agent.tools.chaos import ChaosConfig, ChaosTransport
from apex_agent.tools.impl import ApexEnvironment, triage_ticket

logger = logging.getLogger("apex_agent.web")

# 1. Environment & Config Setup
load_dotenv()
ROOT_DIR = Path(__file__).resolve().parents[2]
SETTINGS = Settings.from_env()

# 2. Database & State Initialization
CUSTOMERS = load_customers(ROOT_DIR / "data" / "customers.json")
ORDERS = load_orders(ROOT_DIR / "data" / "orders.json")
PRODUCTS = load_products(ROOT_DIR / "data" / "products.json")
KB_MD = (ROOT_DIR / "data" / "knowledge-base.md").read_text(encoding="utf-8")

CHAOS_CFG = ChaosConfig(
    enabled=SETTINGS.chaos_enabled,
    seed=SETTINGS.chaos_seed,
    timeout_s=SETTINGS.tool_timeout_s,
    max_retries=SETTINGS.tool_max_retries,
)
CHAOS = ChaosTransport(CHAOS_CFG)
ENV = ApexEnvironment.build(CUSTOMERS, ORDERS, PRODUCTS, KB_MD, CHAOS)
AGENT = build_agent(ENV, SETTINGS)

# 3. FastAPI Setup
app = FastAPI(title="Apex Support Agent Web Server")

# Allow CORS during local React development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Input Schemas
class TicketPayload(BaseModel):
    ticket_id: str
    customer_email: str
    subject: str
    body: str
    source: str
    created_at: str
    tier: int


# API Routes
@app.get("/healthz")
def healthz():
    return {"status": "ok", "time": datetime.now(timezone.utc).isoformat()}


@app.get("/api/data")
def get_store_data():
    """Retrieve full database state of customers, orders, products, and tool events."""
    with ENV.state._lock:
        return {
            "customers": [c.model_dump(mode="json") for c in CUSTOMERS],
            "orders": [
                o.model_dump(mode="json") for o in ENV.state._orders.values()
            ],
            "products": [p.model_dump(mode="json") for p in PRODUCTS],
            "replies": ENV.state._reply_log,
            "escalations": ENV.state._escalation_log,
            "refunds": ENV.state._refund_log,
        }


@app.get("/api/tickets")
def get_tickets():
    """Return standard tickets from tickets.json."""
    tickets_path = ROOT_DIR / "data" / "tickets.json"
    if not tickets_path.is_file():
        raise HTTPException(status_code=404, detail="tickets.json not found")
    tickets = load_tickets(tickets_path)
    return [t.model_dump(mode="json") for t in tickets]


@app.get("/api/audits")
def get_audits():
    """Return latest compiled records from audit_log.json."""
    audit_path = ROOT_DIR / "data" / "audit_log.json"
    if not audit_path.is_file():
        return []
    try:
        return json.loads(audit_path.read_text(encoding="utf-8"))
    except Exception:
        return []


@app.post("/api/run-ticket")
async def process_ticket(payload: TicketPayload):
    """Processes a single ticket dynamically and returns the structured audit record."""
    try:
        t = Ticket(
            ticket_id=payload.ticket_id,
            customer_email=payload.customer_email,
            subject=payload.subject,
            body=payload.body,
            source=TicketSource(payload.source),
            created_at=datetime.fromisoformat(payload.created_at.replace("Z", "+00:00")),
            tier=payload.tier,
        )
    except Exception as err:
        raise HTTPException(
            status_code=400, detail=f"Invalid ticket data payload: {err}"
        )

    started = datetime.now(timezone.utc)
    triage = triage_ticket(t, ENV)
    err_msg: str | None = None
    invoke_result = None

    try:
        # Run agent in threadpool to keep FastAPI server reactive
        invoke_result = await asyncio.to_thread(
            run_ticket, AGENT, t, ENV, recursion_limit=60
        )
        invoke_err = (invoke_result or {}).get("_invoke_error")
        if invoke_err:
            err_msg = f"InvokeError: {invoke_err}"
    except Exception as ex:
        err_msg = f"{type(ex).__name__}: {ex}"
        logger.exception("Web route processing ticket %s failed", t.ticket_id)

    finished = datetime.now(timezone.utc)
    rec = build_decision_record(
        ticket=t,
        model=SETTINGS.openai_model,
        started_at=started,
        finished_at=finished,
        invoke_result=invoke_result,
        triage=triage,
        error=err_msg,
    )

    # Automatically save new audit run to audit_log.json
    try:
        audit_path = ROOT_DIR / "data" / "audit_log.json"
        records = []
        if audit_path.is_file():
            try:
                records = json.loads(audit_path.read_text(encoding="utf-8"))
            except Exception:
                pass
        # De-duplicate: remove older records with same ticket_id
        records = [r for r in records if r.get("ticket_id") != t.ticket_id]
        records.append(rec)
        audit_path.write_text(
            json.dumps(records, indent=2, ensure_ascii=False), encoding="utf-8"
        )
    except Exception as log_err:
        logger.warning("Could not append audit record: %s", log_err)

    return rec


# Mount static React dashboard folder if compiled
STATIC_DIR = ROOT_DIR / "static"
if STATIC_DIR.is_dir():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/")
def home_redirect():
    if STATIC_DIR.is_dir():
        return RedirectResponse(url="/static/index.html")
    return {
        "message": "Welcome to Apex Support Web Server! Please compile the frontend to access the UI dashboard."
    }


def start():
    """Start-up script entry point (called by apex-web script)."""
    logging.basicConfig(level=logging.INFO, stream=sys.stderr)
    uvicorn.run("apex_agent.web.main:app", host="0.0.0.0", port=8000, reload=True)


if __name__ == "__main__":
    start()
