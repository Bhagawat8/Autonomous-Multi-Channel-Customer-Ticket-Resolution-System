from __future__ import annotations

import argparse
import asyncio
import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv

from apex_agent.agent.graph import build_agent, run_ticket
from apex_agent.audit import build_decision_record, write_audit_log
from apex_agent.config import Settings
from apex_agent.dlq import append_dlq
from apex_agent.loaders import load_customers, load_orders, load_products, load_tickets
from apex_agent.tools.chaos import ChaosConfig, ChaosTransport
from apex_agent.tools import context as ctx
from apex_agent.tools.impl import ApexEnvironment, triage_ticket

logger = logging.getLogger(__name__)


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Apex autonomous support agent runner")
    p.add_argument("--tickets", default="data/tickets.json", help="Path to tickets.json")
    p.add_argument("--data-dir", default="data", help="Directory containing mock JSON + knowledge-base.md")
    p.add_argument("--out", default="data/audit_log.json", help="Output audit log path")
    p.add_argument("--dlq", default="data/dlq.jsonl", help="Dead-letter queue path")
    p.add_argument("--no-chaos", action="store_true", help="Disable flaky tool simulation")
    p.add_argument(
        "--limit",
        type=int,
        default=None,
        metavar="N",
        help="Process only the first N tickets from the file (default: all)",
    )
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    load_dotenv()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        stream=sys.stderr,
    )

    args = _parse_args(argv)
    data_dir = Path(args.data_dir)

    settings = Settings.from_env()
    if not settings.openai_api_key:
        print("ERROR: OPENAI_API_KEY is not set.", file=sys.stderr)
        print("Copy documentation/.env.example to .env and add your key, or export the variable.", file=sys.stderr)
        return 2

    tickets_path = Path(args.tickets)
    if not tickets_path.is_file():
        tickets_path = data_dir / args.tickets
    if not tickets_path.is_file():
        print(f"ERROR: tickets file not found: {args.tickets}", file=sys.stderr)
        return 2

    tickets = load_tickets(tickets_path)
    total_loaded = len(tickets)
    if args.limit is not None:
        if args.limit < 1:
            print("ERROR: --limit must be >= 1.", file=sys.stderr)
            return 2
        tickets = tickets[: args.limit]

    # Clear DLQ file for a fresh run
    dlq_path = Path(args.dlq)
    if dlq_path.exists():
        dlq_path.unlink()

    customers = load_customers(data_dir / "customers.json")
    orders = load_orders(data_dir / "orders.json")
    products = load_products(data_dir / "products.json")
    kb_md = (data_dir / "knowledge-base.md").read_text(encoding="utf-8")

    chaos_cfg = ChaosConfig(
        enabled=(settings.chaos_enabled and not args.no_chaos),
        seed=settings.chaos_seed,
        timeout_s=settings.tool_timeout_s,
        max_retries=settings.tool_max_retries,
    )
    chaos = ChaosTransport(chaos_cfg)
    env = ApexEnvironment.build(customers, orders, products, kb_md, chaos)
    agent = build_agent(env, settings)

    sem = asyncio.Semaphore(settings.max_in_flight)

    async def _run_one(ticket) -> dict:
        started = datetime.now(timezone.utc)
        ctx.reset_tool_context(ticket)
        triage = triage_ticket(ticket, env)
        err: str | None = None
        invoke_result = None
        try:
            async with sem:
                invoke_result = await asyncio.to_thread(run_ticket, agent, ticket, env)
            invoke_err = (invoke_result or {}).get("_invoke_error")
            if invoke_err:
                err = f"InvokeError: {invoke_err}"
                logger.warning("Ticket %s had invoke error (recovered): %s", ticket.ticket_id, invoke_err)
        except Exception as e:  # noqa: BLE001
            err = f"{type(e).__name__}: {e}"
            logger.error("Ticket %s fatal error: %s", ticket.ticket_id, err)
            append_dlq(
                dlq_path,
                {
                    "ticket_id": ticket.ticket_id,
                    "error": err,
                    "triage": triage,
                    "ts": started.isoformat(),
                },
            )
        finished = datetime.now(timezone.utc)
        rec = build_decision_record(
            ticket=ticket,
            model=settings.openai_model,
            started_at=started,
            finished_at=finished,
            invoke_result=invoke_result,
            triage=triage,
            error=err,
        )
        status = rec.get("outcome", "unknown")
        tools_used = rec.get("distinct_tool_count", 0)
        logger.info(
            "Ticket %s -> %s (%d tools, confidence=%.2f)",
            ticket.ticket_id,
            status,
            tools_used,
            rec.get("rule_based_confidence", 0),
        )
        return rec

    async def _run_all() -> list[dict]:
        return await asyncio.gather(*[_run_one(t) for t in tickets])

    records = asyncio.run(_run_all())
    write_audit_log(args.out, records)

    resolved = sum(1 for r in records if r["outcome"] == "resolved")
    escalated = sum(1 for r in records if r["outcome"] == "escalated")
    failed = sum(1 for r in records if r["outcome"] == "failed")

    summary = {
        "tickets_processed": len(records),
        "tickets_in_file": total_loaded,
        "limit": args.limit,
        "resolved": resolved,
        "escalated": escalated,
        "failed": failed,
        "out": str(Path(args.out).resolve()),
    }
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
