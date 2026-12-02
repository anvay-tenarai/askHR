"""Session store with state recovery and an idempotency ledger (ADR-0001, ADR-0006).

- Sessions are kept in memory and saved to `data/sessions.json` (Docker named volume) after
  every turn, so a restart does not lose a pending confirmation. Expired sessions are purged.
- The employee profile is never saved (it is re-read from the HRIS).
- The idempotency ledger remembers completed HRIS writes for 24 h, so the same leave request or
  contact change is never sent twice (double "yes", portal retries, restarts).
"""
import asyncio
import json
import logging
import os
import tempfile
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

log = logging.getLogger("askhr.sessions")
_io_lock = threading.Lock()


@dataclass
class Session:
    session_id: str
    employee_id: str
    pending: dict | None = None          # {"type", "stage": "collecting"|"confirm", "slots", "asking"}
    history: list = field(default_factory=list)   # [(role, text)] redacted, PII-free
    profile: dict | None = None
    profile_at: float = 0.0
    touched: float = field(default_factory=time.time)
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)

    def pending_is_contact(self) -> bool:
        return bool(self.pending and self.pending.get("type") == "emergency_contact_update")

    def to_dict(self) -> dict:
        return {"session_id": self.session_id, "employee_id": self.employee_id, "pending": self.pending,
                "history": self.history, "touched": self.touched}


class SessionStore:
    def __init__(self, ttl_minutes: int = 120, path: str | Path | None = None, ledger_hours: int = 24):
        self.ttl = ttl_minutes * 60
        self.ledger_ttl = ledger_hours * 3600
        self.path = Path(path) if path else None
        self._s: dict[str, Session] = {}
        self.ledger: dict[str, dict] = {}   # idempotency key -> {"result": {...}, "at": ts}
        self.recovered = 0
        self._load()

    # ---------------------------------------------------------------- persistence
    def _load(self):
        if not self.path or not self.path.exists():
            return
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            log.warning("session file unreadable; starting empty")
            return
        now = time.time()
        for d in data.get("sessions", []):
            if now - d.get("touched", 0) > self.ttl:
                continue
            s = Session(d["session_id"], d["employee_id"], d.get("pending"),
                        [tuple(h) for h in d.get("history", [])], touched=d["touched"])
            self._s[f"{s.employee_id}|{s.session_id}"] = s
        self.ledger = {k: v for k, v in data.get("ledger", {}).items() if now - v.get("at", 0) <= self.ledger_ttl}
        self.recovered = len(self._s)
        if self.recovered:
            log.info("recovered %d sessions", self.recovered)

    def save(self):
        if not self.path:
            return
        data = {"sessions": [s.to_dict() for s in self._s.values()], "ledger": self.ledger}
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with _io_lock:
                fd, tmp = tempfile.mkstemp(dir=self.path.parent, prefix=".sessions-")
                with os.fdopen(fd, "w", encoding="utf-8") as f:
                    json.dump(data, f)
                os.replace(tmp, self.path)   # atomic: never a half-written file
        except OSError:
            log.warning("could not save sessions")

    # ---------------------------------------------------------------- sessions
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

    # ---------------------------------------------------------------- idempotency ledger
    def ledger_get(self, key: str) -> dict | None:
        v = self.ledger.get(key)
        if v and time.time() - v["at"] <= self.ledger_ttl:
            return v["result"]
        return None

    def ledger_put(self, key: str, result: dict):
        self.ledger[key] = {"result": result, "at": time.time()}
