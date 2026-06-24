"""
Generate architecture.png (1-page) for submission.

Requires: pip install matplotlib (see requirements-dev.txt)
Run from repo root:

  python scripts/generate_architecture.py
"""

from __future__ import annotations

from pathlib import Path


def main() -> None:
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(12, 7.5))
    ax.axis("off")

    lines = [
        "Apex Autonomous Support Agent — Architecture (high level)",
        "",
        "Ingest: tickets.json → Pydantic validation",
        "Concurrency: asyncio.Semaphore + asyncio.to_thread (per-ticket isolation)",
        "Orchestration: LangGraph create_react_agent (tool-calling loop)",
        "LLM: ChatOpenAI gpt-5-nano (policy prompts grounded in knowledge-base.md)",
        "Tools (mock Apex API): get_customer, list_customer_orders, get_order, get_product,",
        "  search_knowledge_base (BM25 chunks + citations), check_refund_eligibility, issue_refund (guarded),",
        "  cancel_order, send_reply, escalate",
        "Resilience: ChaosTransport (timeouts/500/malformed) + retries + jitter",
        "Deterministic policy: policy.py mirrors KB rules (warranty escalation, >$200 refunds, VIP exceptions, etc.)",
        "Audit: structured tool_events + LangChain message trace → audit_log.json",
        "DLQ: hard failures appended to dlq.jsonl",
    ]
    ax.text(0.02, 0.98, "\n".join(lines), va="top", ha="left", fontsize=11, family="sans-serif")

    out = Path(__file__).resolve().parents[1] / "architecture.png"
    fig.savefig(out, dpi=160, bbox_inches="tight")
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
