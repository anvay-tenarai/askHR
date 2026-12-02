# ADR-0006: Circuit breakers, idempotent writes, state recovery and readiness

- Status: Accepted (2026-12-02), added after the participant briefing rubric ("production architecture & resilience")

## Context
Ask HR depends on two external services (HRIS, LLM). Retries alone make an outage worse: every turn waits out its timeouts and adds load to a struggling dependency. HRIS writes must never happen twice. Sessions were in memory only, so a restart lost pending confirmations.

## Decision
- **Circuit breakers** (`app/resilience.py`), one for the HRIS and one per LLM endpoint (default and CIN). After 5 consecutive dependency failures (timeouts, connection errors, 5xx/429/529) the circuit **opens** and calls fail fast for 30 s. Then a single trial call is allowed (**half-open**): success closes the circuit, failure re-opens it. 4xx responses do not count, because the dependency is up. Thresholds are in `config/app.yaml → circuit_breaker`.
- **Retries with backoff stay inside the breaker**: HRIS GET up to 2 retries (0.5 s, 1.0 s); writes are retried only on `504` (documented as "not processed") and on connection errors; LLM 1 retry.
- **Idempotent writes**: each confirmed write gets a key, the SHA-256 of employee + action type + details (so the key holds no PII). The ledger keeps completed writes for 24 h. A repeat of the same change (double "yes", portal retry, user re-asking, restart) returns the earlier result without calling the HRIS again.
- **State recovery**: sessions (pending action, redacted history) and the ledger are saved atomically (write to a temp file, then rename) to `data/sessions.json` on the named volume after every turn, and reloaded at startup; expired sessions are dropped. The HRIS profile is never saved.
- **Health vs readiness**: `/health` (liveness, cheap, used by the Docker healthcheck) and `/ready` (readiness: 200 or 503) checking that policies are loaded, the LLM is configured, the HRIS answers and accepts the key (probe cached 10 s), and that no circuit is open.

## Consequences
+ An outage turns into fast, clear replies instead of 50 s waits, and the dependency gets time to recover.
+ Duplicate leave requests are impossible within 24 h, and a restart doesn't lose a pending confirmation.
− `data/sessions.json` holds pending emergency-contact details for up to the 2 h session TTL. It sits on the same restricted volume as the escalation queue (runbook §4).
− A single file store means one replica. For several replicas, move sessions and the ledger to Redis behind the same `SessionStore` interface.
