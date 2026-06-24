from __future__ import annotations

import logging
import random
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import TypeVar

T = TypeVar("T")

logger = logging.getLogger(__name__)


class ToolChaosError(Exception):
    """Simulated infra failure (timeouts, malformed upstream, etc.)."""


@dataclass
class ChaosConfig:
    enabled: bool
    seed: int | None
    timeout_s: float
    max_retries: int
    failure_probability: float = 0.14


class ChaosTransport:
    """Inject flaky behavior into mock tools (KB-aligned behavior lives in policy/tools)."""

    def __init__(self, cfg: ChaosConfig):
        self.cfg = cfg
        self.rng = random.Random(cfg.seed)

    def invoke(self, tool_name: str, fn: Callable[[], T]) -> T:
        if not self.cfg.enabled:
            return fn()

        attempt = 0
        last_err: Exception | None = None
        while attempt < self.cfg.max_retries:
            attempt += 1
            try:
                if self.rng.random() < self.cfg.failure_probability:
                    kind = self.rng.choice(["timeout", "malformed", "http500"])
                    if kind == "timeout":
                        raise ToolChaosError("upstream timeout")
                    if kind == "http500":
                        raise ToolChaosError("HTTP 500 from Apex mock")
                    raise ToolChaosError("malformed JSON payload from Apex mock")

                time.sleep(self.rng.uniform(0.0, 0.03))
                return fn()
            except ToolChaosError as e:
                last_err = e
                backoff = min(0.8, 0.05 * (2 ** (attempt - 1))) + self.rng.uniform(0, 0.05)
                logger.info(
                    "Chaos retry %d/%d for %s (%s), backoff=%.3fs",
                    attempt,
                    self.cfg.max_retries,
                    tool_name,
                    e,
                    backoff,
                )
                time.sleep(backoff)
                continue
            except Exception:
                raise

        raise ToolChaosError(f"{tool_name}: exhausted retries ({last_err})")

    def invoke_with_retries(self, tool_name: str, fn: Callable[[], T]) -> tuple[T, int]:
        """Like invoke but also returns the number of retries used."""
        if not self.cfg.enabled:
            return fn(), 0

        attempt = 0
        last_err: Exception | None = None
        while attempt < self.cfg.max_retries:
            attempt += 1
            try:
                if self.rng.random() < self.cfg.failure_probability:
                    kind = self.rng.choice(["timeout", "malformed", "http500"])
                    if kind == "timeout":
                        raise ToolChaosError("upstream timeout")
                    if kind == "http500":
                        raise ToolChaosError("HTTP 500 from Apex mock")
                    raise ToolChaosError("malformed JSON payload from Apex mock")

                time.sleep(self.rng.uniform(0.0, 0.03))
                return fn(), attempt - 1
            except ToolChaosError as e:
                last_err = e
                backoff = min(0.8, 0.05 * (2 ** (attempt - 1))) + self.rng.uniform(0, 0.05)
                logger.info(
                    "Chaos retry %d/%d for %s (%s), backoff=%.3fs",
                    attempt,
                    self.cfg.max_retries,
                    tool_name,
                    e,
                    backoff,
                )
                time.sleep(backoff)
                continue
            except Exception:
                raise

        raise ToolChaosError(f"{tool_name}: exhausted retries ({last_err})")
