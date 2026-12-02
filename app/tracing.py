"""Per-turn tracing to JSONL (and stdout). Never records message text or personal data.

Each record: trace_id, ts, employee_ref (salted hash), country, intent, total_ms,
spans [{name, ms, ok, error?, tokens_in?, tokens_out?, model?}], tokens_in, tokens_out,
actions [{type,status}], errors [codes].
"""
import hashlib
import json
import logging
import os
import threading
import time
import uuid
from contextlib import contextmanager
from pathlib import Path

log = logging.getLogger("askhr.trace")
_lock = threading.Lock()
_SALT = os.environ.get("TRACE_SALT", "askhr-v1")  # optional; not a secret, only prevents trivial lookup


def employee_ref(employee_id: str) -> str:
    return hashlib.sha256((_SALT + ":" + (employee_id or "")).encode()).hexdigest()[:12]


class Trace:
    def __init__(self, employee_id: str, session_id: str):
        self.trace_id = uuid.uuid4().hex[:16]
        self.start = time.perf_counter()
        self.rec = {
            "trace_id": self.trace_id,
            "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "employee_ref": employee_ref(employee_id),
            "session_ref": hashlib.sha256(session_id.encode()).hexdigest()[:12],
            "country": None,
            "intent": None,
            "spans": [],
            "tokens_in": 0,
            "tokens_out": 0,
            "llm_calls": 0,
            "errors": [],
            "actions": [],
        }

    def set(self, **kw):
        self.rec.update(kw)

    def error(self, code: str):
        self.rec["errors"].append(code)

    def add_tokens(self, tin: int, tout: int, model: str):
        self.rec["tokens_in"] += tin
        self.rec["tokens_out"] += tout
        self.rec["llm_calls"] += 1
        self.rec.setdefault("models", [])
        if model not in self.rec["models"]:
            self.rec["models"].append(model)

    @contextmanager
    def span(self, name: str, **attrs):
        t0 = time.perf_counter()
        span = {"name": name, **attrs}
        try:
            yield span
            span.setdefault("ok", True)
        except Exception as e:
            span["ok"] = False
            span["error"] = type(e).__name__
            raise
        finally:
            span["ms"] = round((time.perf_counter() - t0) * 1000, 1)
            self.rec["spans"].append(span)

    def finish(self, path: str | None, pricing: dict | None = None):
        self.rec["total_ms"] = round((time.perf_counter() - self.start) * 1000, 1)
        if pricing:
            self.rec["cost_usd"] = round(self.rec["tokens_in"] / 1e6 * float(pricing.get("input", 0))
                                         + self.rec["tokens_out"] / 1e6 * float(pricing.get("output", 0)), 6)
        line = json.dumps(self.rec, ensure_ascii=False)
        log.info(line)
        if path:
            try:
                p = Path(path)
                p.parent.mkdir(parents=True, exist_ok=True)
                with _lock, p.open("a", encoding="utf-8") as f:
                    f.write(line + "\n")
            except OSError:
                log.warning("trace file not writable")
        return self.rec
