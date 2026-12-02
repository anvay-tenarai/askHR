"""In-memory session store keyed by session_id (ADR-0001). Lost on restart; see runbook."""
import asyncio
import time
from dataclasses import dataclass, field


@dataclass
class Session:
    session_id: str
    employee_id: str
    pending: dict | None = None          # {"type", "stage": "collecting"|"confirm", "slots", "asking"}
    history: list = field(default_factory=list)   # [(role, redacted_text)] short, no PII
    profile: dict | None = None
    profile_at: float = 0.0
    touched: float = field(default_factory=time.time)
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)


class SessionStore:
    def __init__(self, ttl_minutes: int = 120):
        self.ttl = ttl_minutes * 60
        self._s: dict[str, Session] = {}

    def get(self, session_id: str, employee_id: str) -> Session:
        now = time.time()
        for k in [k for k, v in self._s.items() if now - v.touched > self.ttl]:
            del self._s[k]
        # Keyed by (employee, session): one employee can never see another's conversation state.
        key = f"{employee_id}|{session_id}"
        s = self._s.get(key)
        if s is None:
            s = Session(session_id, employee_id)
            self._s[key] = s
        s.touched = now
        return s

    def __len__(self):
        return len(self._s)
