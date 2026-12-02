"""S-15..S-18: circuit breakers, idempotent writes, session recovery, readiness, structured output,
rule pre-routing, cost, LangSmith export, and PII-safe router history."""
import json
import os
import time

from app.main import state
from app.resilience import CircuitBreaker, CircuitOpen
from app.sessions import SessionStore


# ---------------- circuit breaker ----------------
def test_breaker_opens_and_recovers():
    b = CircuitBreaker("x", failure_threshold=2, reset_seconds=0.05)
    b.before_call(); b.failure()
    b.before_call(); b.failure()
    assert b.state == "open"
    try:
        b.before_call()
        assert False, "should fail fast"
    except CircuitOpen:
        pass
    time.sleep(0.06)
    assert b.state == "half_open"
    b.before_call()            # one trial allowed
    b.success()
    assert b.state == "closed"


def test_hris_circuit_opens_and_fails_fast(env):
    os.environ["MOCK_FAIL_MODE"] = "504"
    orch = state["orch"]
    orch.hris.breaker.threshold = 3
    env.chat("what is my leave balance?", sid="cb1")          # 3 failed attempts -> open
    assert orch.hris.breaker.state == "open"
    r = env.chat("what is my leave balance?", sid="cb2")      # cached profile? new session -> profile call fails fast
    assert "can't reach the HR system" in r["reply"]
    rec = json.loads((env.tmp / "traces.jsonl").read_text().splitlines()[-1])
    assert "hris_hris_circuit_open" in rec["errors"]
    assert not any(sp["name"].startswith("hris") for sp in rec["spans"]), "no HRIS call while open"


def test_llm_circuit_opens(env):
    env.llm.fail_with = 503
    orch = state["orch"]
    orch.llm.breakers["default"].threshold = 2
    env.chat("What is the parental leave policy?", sid="cl1")
    assert orch.llm.breakers["default"].state == "open"
    n = len(env.llm.calls)
    r = env.chat("What is the parental leave policy?", sid="cl2")
    assert len(env.llm.calls) == n and "isn't responding" in r["reply"]


# ---------------- idempotency ----------------
def test_duplicate_leave_request_not_sent_twice(env):
    env.chat("book annual leave 14 to 15 Dec", sid="i1")
    assert env.chat("yes", sid="i1")["actions"] == [{"type": "leave_request", "status": "completed"}]
    env.chat("book annual leave 14 to 15 Dec", sid="i2")
    r = env.chat("yes", sid="i2")
    assert r["actions"] == [{"type": "leave_request", "status": "completed"}]
    assert "already submitted" in r["reply"]
    assert len(env.hris._leave_requests["E-1007"]) == 1


def test_idempotency_ledger_has_no_pii(env):
    env.chat("Change my emergency contact to Jonas Becker, brother, +49 151 23456789", sid="i3")
    env.chat("yes", sid="i3")
    ledger = json.dumps(state["orch"].sessions.ledger)
    assert "Jonas" not in ledger and "23456789" not in ledger


# ---------------- state recovery ----------------
def test_pending_confirmation_survives_restart(env, tmp_path):
    env.chat("book annual leave 14 to 15 Dec", sid="r1")
    path = state["orch"].sessions.path
    restored = SessionStore(120, path)                       # simulates a process restart
    s = restored.get("r1", "E-1007")
    assert s.pending and s.pending["stage"] == "confirm" and s.pending["slots"]["start"] == "2026-12-14"
    assert restored.recovered >= 1
    state["orch"].sessions = restored
    r = env.chat("yes", sid="r1")
    assert r["actions"] == [{"type": "leave_request", "status": "completed"}]


def test_session_file_has_no_profile(env):
    env.chat("what is my leave balance?", sid="r2")
    data = state["orch"].sessions.path.read_text()
    assert "Leonie" not in data and "leonie.zimmermann" not in data


# ---------------- readiness ----------------
def test_ready_ok(env):
    r = env.client.get("/ready")
    assert r.status_code == 200 and r.json()["ready"] is True


def test_ready_503_when_hris_key_wrong(env):
    state["settings"].hris_api_key = "wrong"
    state["orch"].hris.key = "wrong"
    state["ready_cache"]["at"] = 0
    r = env.client.get("/ready")
    assert r.status_code == 503 and r.json()["checks"]["hris_reachable"] is False


# ---------------- structured output and cost ----------------
def test_router_uses_structured_tool_call(env):
    env.chat("What is the parental leave policy?", sid="s1")
    router = [c for c in env.llm.calls if c["body"].get("tools")]
    assert router and router[0]["body"]["tool_choice"] == {"type": "tool", "name": "route"}
    assert router[0]["body"]["model"] == "claude-sonnet-5-5"


def test_router_falls_back_to_rules_without_tool_output(env):
    env.llm.router_text_only = True
    r = env.chat("what is my leave balance for annual and sick leave this year please?", sid="s2")
    assert "days available" in r["reply"]


def test_obvious_messages_skip_router_llm(env):
    env.chat("What's my leave balance?", sid="s3")
    env.chat("hello", sid="s3")
    assert env.llm.calls == []


def test_cost_recorded_in_trace(env):
    env.chat("What is the parental leave policy?", sid="s4")
    rec = json.loads((env.tmp / "traces.jsonl").read_text().splitlines()[-1])
    assert rec["cost_usd"] > 0


# ---------------- PII-safe router history (verification log #10) ----------------
def test_contact_details_never_reach_router_context(env):
    env.chat("Change my emergency contact to Jonas Becker, brother, +49 151 23456789", sid="h1")
    env.chat("no", sid="h1")
    env.chat("I'm being harassed by my manager Klaus", sid="h1")
    env.chat("How many annual leave days do I get?", sid="h1")
    blob = json.dumps(env.llm.calls)
    assert "Jonas" not in blob and "Becker" not in blob and "Klaus" not in blob


# ---------------- LangSmith ----------------
def test_langsmith_off_by_default(env):
    assert state["langsmith"].enabled is False


def test_langsmith_runs_are_pii_free(env):
    from app.langsmith import LangSmithExporter
    env.chat("Change my emergency contact to Jonas Becker, brother, +49 151 23456789", sid="l1")
    rec = json.loads((env.tmp / "traces.jsonl").read_text().splitlines()[-1])
    os.environ["LANGSMITH_API_KEY"] = "test"
    try:
        runs = LangSmithExporter().build_runs(rec)
    finally:
        os.environ.pop("LANGSMITH_API_KEY")
    blob = json.dumps(runs)
    assert runs[0]["run_type"] == "chain" and all(r["trace_id"] == runs[0]["id"] for r in runs)
    for pii in ("Jonas", "23456789", "E-1007", "Leonie"):
        assert pii not in blob
