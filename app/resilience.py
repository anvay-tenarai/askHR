"""Circuit breaker for external dependencies (HRIS, LLM). See ADR-0006.

closed     -> calls flow; consecutive failures are counted
open       -> calls fail fast for `reset_seconds` (no load on a dependency that is down)
half_open  -> after the cool-down, one trial call is allowed; success closes, failure re-opens
Only dependency failures count (timeouts, connection errors, 5xx/429/529). Client errors (4xx) do not.
"""
import time


class CircuitOpen(Exception):
    pass


class CircuitBreaker:
    def __init__(self, name: str, failure_threshold: int = 5, reset_seconds: float = 30.0):
        self.name = name
        self.threshold = max(1, int(failure_threshold))
        self.reset_seconds = float(reset_seconds)
        self.failures = 0
        self.opened_at: float | None = None
        self.trial_in_flight = False

    @property
    def state(self) -> str:
        if self.opened_at is None:
            return "closed"
        if time.monotonic() - self.opened_at >= self.reset_seconds:
            return "half_open"
        return "open"

    def before_call(self) -> None:
        st = self.state
        if st == "open":
            raise CircuitOpen(self.name)
        if st == "half_open":
            if self.trial_in_flight:
                raise CircuitOpen(self.name)
            self.trial_in_flight = True

    def success(self) -> None:
        self.failures = 0
        self.opened_at = None
        self.trial_in_flight = False

    def failure(self) -> None:
        self.trial_in_flight = False
        self.failures += 1
        if self.opened_at is not None or self.failures >= self.threshold:
            self.opened_at = time.monotonic()

    def snapshot(self) -> dict:
        return {"state": self.state, "consecutive_failures": self.failures}
