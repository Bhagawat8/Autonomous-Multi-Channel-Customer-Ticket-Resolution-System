from __future__ import annotations

import os
from dataclasses import dataclass

# Product requirement: always this model for the agent (do not override via env).
APEX_LLM_MODEL = "gpt-5-nano"


@dataclass(frozen=True)
class Settings:
    openai_api_key: str | None
    openai_model: str
    chaos_seed: int | None
    max_in_flight: int
    tool_timeout_s: float
    tool_max_retries: int
    ticket_tool_budget: int
    chaos_enabled: bool

    @staticmethod
    def from_env() -> Settings:
        seed_raw = os.environ.get("APEX_CHAOS_SEED")
        chaos_seed = int(seed_raw) if seed_raw is not None else None
        max_in_flight = int(os.environ.get("APEX_MAX_IN_FLIGHT", "4"))
        return Settings(
            openai_api_key=os.environ.get("OPENAI_API_KEY"),
            openai_model=APEX_LLM_MODEL,
            chaos_seed=chaos_seed,
            max_in_flight=max(1, max_in_flight),
            tool_timeout_s=float(os.environ.get("APEX_TOOL_TIMEOUT_S", "8")),
            tool_max_retries=int(os.environ.get("APEX_TOOL_MAX_RETRIES", "4")),
            ticket_tool_budget=int(os.environ.get("APEX_TICKET_TOOL_BUDGET", "48")),
            chaos_enabled=os.environ.get("APEX_CHAOS", "1") not in ("0", "false", "False"),
        )
