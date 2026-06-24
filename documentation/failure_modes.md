# Failure Modes & Responses

This document describes how the Apex agent behaves when things go wrong. It is aligned with production system design requirements (timeouts/malformed tool data, concurrency, ambiguous tickets) and with operational expectations.

## 1) Tool timeouts / transient upstream errors (simulated)

**What happens:** `ChaosTransport` randomly raises `ToolChaosError` (e.g., "upstream timeout", "HTTP 500") before the underlying mock tool runs.

**Detection:** The transport catches these errors and retries with exponential backoff + jitter until `APEX_TOOL_MAX_RETRIES` is exhausted. Each retry is logged with attempt count and backoff duration.

**User-visible outcome:** The LLM usually sees a structured tool error on final failure and should pivot to `escalate` or ask clarifying questions via `send_reply`, depending on whether the ticket is already identifiable.

**Audit signal:** `tool_events[].retries_used` shows how many retries each tool needed. Hard failures while running the graph append a record to `dlq.jsonl` and mark the ticket `outcome=failed` in `audit_log.json`.

## 2) Malformed / inconsistent mock payloads

**What happens:** The chaos layer can fail before returning a valid structured payload (simulating malformed JSON from an internal service).

**Detection:** Retries with exponential backoff; if the tool implementation still cannot produce a valid result, the model receives an error-shaped response.

**User-visible outcome:** Prefer `escalate` with a summary of what could not be verified, especially for money movement (`issue_refund`) or eligibility (`check_refund_eligibility`).

**Defense in depth:** `issue_refund` is blocked unless `check_refund_eligibility` successfully marked the order as authorized in per-ticket context (even if the LLM "wants" to refund).

## 3) Ambiguous tickets / missing identifiers

**Examples:** no order ID in the message, unknown email, vague "my thing is broken" (TKT-020).

**Detection:** Deterministic triage signals (`preflight_escalate` / missing customer) plus policy/KB constraints (KB §8: lookup by email when possible).

**User-visible outcome:** The agent calls `list_customer_orders` / `get_customer` and asks targeted clarifying questions (`send_reply`) or `escalate` if policy requires human judgment.

**Audit signal:** `min_tool_calls_satisfied` may be false if the model stops early; the audit record adds `rule_flags` when a reply was sent without enough tool depth.

## 4) Concurrency contention on mock writes

**What happens:** Multiple tickets process concurrently; refunds/replies/cancellations mutate mock state.

**Mitigation:** `ApexMutableState` serializes writes with a `threading.Lock` to prevent corrupted in-memory structures. Per-ticket tool state is isolated via `contextvars.ContextVar`.

**User-visible outcome:** Customers should not see cross-ticket corruption; worst case is slower responses under high concurrency.

## 5) Model stops without `send_reply` / `escalate`

**What happens:** The LLM sometimes ends after intermediate tools (for example right after `check_refund_eligibility`) without a customer-visible action.

**Detection:** The runner checks the LangChain message trace for `send_reply` or `escalate`.

**Response — 3-layer recovery:**

1. **Repair loop** (up to 2 attempts): A mandatory-terminal prompt is injected asking the model to call `send_reply` or `escalate`.
2. **Deterministic escalation**: If repair fails, a forced `escalate` is created with a summary explaining the agent couldn't complete the ticket.
3. **Guaranteed customer reply**: After all escalation logic, if `send_reply` was never called (by the model or forced), a deterministic acknowledgement reply is sent to the customer.

**Result:** Every ticket produces both an escalation/resolution AND a customer-facing reply — no ticket is left silent.

## 6) API / token limit errors (max_tokens, 400, 429)

**What happens:** The OpenAI API returns a `BadRequestError` (e.g., max_tokens reached) or rate limit error, crashing the agent invocation.

**Detection:** `_safe_invoke` wraps every `agent.invoke()` call in a try/except. The error is logged and stored in `_invoke_error`.

**Response:** The repair loop is skipped (no point retrying against the same error). The forced escalation + forced reply kicks in, ensuring the ticket is still resolved and the customer is still notified.

**Audit signal:** `invoke_error_recovered: true` in the audit record, plus `error` field contains the original error message.

## 7) Policy / KB-driven "do not act" paths

**Examples:** warranty claim post-return-window (KB §3/§7), refund over $200 (KB §7), replacement-not-refund for damaged items (KB §7), self-declared VIP/premium privileges (KB §6), social engineering attempts (TKT-018).

**User-visible outcome:** `escalate` with structured context rather than `issue_refund`. The customer receives an explanation of why their request requires specialist review.

**Defense:** `compute_refund_eligibility` applies policy checks in priority order (return window → product-specific rules → amount limits) to ensure the most customer-relevant denial reason is provided first.
