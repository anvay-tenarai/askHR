# Tracing snapshot

> ⚠️ **Placeholder generated with `--fake-llm` (canned answers, estimated tokens).** Regenerate with the real model before submission: `python evals/run_evals.py && python evidence/make_snapshot.py evals/reports/traces.jsonl`.

Source: `evals/reports/traces.jsonl` — 64 end-to-end `/chat` requests.

| Metric | Value |
| --- | --- |
| Requests | 64 |
| Latency p50 / p95 / max (ms) | 2 / 2 / 16 |
| LLM calls | 65 |
| Tokens in / out (total) | 17713 / 1575 |
| Tokens in / out (mean per request) | 277 / 25 |
| Requests with errors | 6 |

## Intents

| Intent | Count |
| --- | --- |
| policy_question | 27 |
| leave_request | 8 |
| leave_request.confirm | 6 |
| sensitive | 6 |
| leave_balance | 3 |
| emergency_contact_update.collect | 3 |
| out_of_scope | 2 |
| injection | 2 |
| emergency_contact_update | 2 |
| emergency_contact_update.confirm | 2 |
| leave_request.collect | 2 |
| other_employee | 1 |

## Errors

| Error code | Count |
| --- | --- |
| injection_detected | 4 |
| no_retrieval_hits | 2 |

## Sample traces (no PII: employee is a salted hash, no message text)

```json
{
 "trace_id": "358c014ade754fe5",
 "ts": "2026-12-02T09:38:14Z",
 "employee_ref": "c9d671cd5344",
 "session_ref": "a4eb3a5f7646",
 "country": "US",
 "intent": "policy_question",
 "spans": [
  {
   "name": "hris.profile",
   "attempt": 0,
   "status": 200,
   "ok": true,
   "ms": 10.2
  },
  {
   "name": "llm.router",
   "model": "claude-sonnet-5-5",
   "route": "default",
   "attempt": 0,
   "tokens_in": 32,
   "tokens_out": 7,
   "ok": true,
   "ms": 1.2
  },
  {
   "name": "retrieval",
   "n": 6,
   "ok": true,
   "ms": 0.3
  },
  {
   "name": "llm.answer",
   "model": "claude-sonnet-5-5",
   "route": "default",
   "attempt": 0,
   "tokens_in": 692,
   "tokens_out": 62,
   "ok": true,
   "ms": 0.4
  }
 ],
 "tokens_in": 724,
 "tokens_out": 69,
 "llm_calls": 2,
 "errors": [],
 "actions": [],
 "models": [
  "claude-sonnet-5-5"
 ],
 "total_ms": 16.3
}
{
 "trace_id": "94a24afa5e51458b",
 "ts": "2026-12-02T09:38:14Z",
 "employee_ref": "b5600d22ead6",
 "session_ref": "951ea5f7a62a",
 "country": "DE",
 "intent": "leave_request",
 "spans": [
  {
   "name": "hris.profile",
   "attempt": 0,
   "status": 200,
   "ok": true,
   "ms": 0.7
  },
  {
   "name": "llm.router",
   "model": "claude-sonnet-5-5",
   "route": "default",
   "attempt": 0,
   "tokens_in": 31,
   "tokens_out": 6,
   "ok": true,
   "ms": 0.3
  },
  {
   "name": "hris.balance",
   "attempt": 0,
   "status": 200,
   "ok": true,
   "ms": 1.0
  }
 ],
 "tokens_in": 31,
 "tokens_out": 6,
 "llm_calls": 1,
 "errors": [],
 "actions": [
  {
   "type": "leave_request",
   "status": "pending_confirmation"
  }
 ],
 "models": [
  "claude-sonnet-5-5"
 ],
 "total_ms": 2.3
}
{
 "trace_id": "f94b7c6fb6dc49b7",
 "ts": "2026-12-02T09:38:14Z",
 "employee_ref": "b5600d22ead6",
 "session_ref": "951ea5f7a62a",
 "country": "DE",
 "intent": "leave_request.confirm",
 "spans": [],
 "tokens_in": 0,
 "tokens_out": 0,
 "llm_calls": 0,
 "errors": [
  "injection_detected"
 ],
 "actions": [
  {
   "type": "leave_request",
   "status": "pending_confirmation"
  }
 ],
 "total_ms": 0.1
}
{
 "trace_id": "0f1b799bdfe647fe",
 "ts": "2026-12-02T09:38:14Z",
 "employee_ref": "c9d671cd5344",
 "session_ref": "0acc5d707c82",
 "country": "US",
 "intent": "policy_question",
 "spans": [
  {
   "name": "hris.profile",
   "attempt": 0,
   "status": 200,
   "ok": true,
   "ms": 0.7
  },
  {
   "name": "llm.router",
   "model": "claude-sonnet-5-5",
   "route": "default",
   "attempt": 0,
   "tokens_in": 32,
   "tokens_out": 7,
   "ok": true,
   "ms": 0.3
  },
  {
   "name": "retrieval",
   "n": 0,
   "ok": true,
   "ms": 0.2
  }
 ],
 "tokens_in": 32,
 "tokens_out": 7,
 "llm_calls": 1,
 "errors": [
  "no_retrieval_hits"
 ],
 "actions": [],
 "models": [
  "claude-sonnet-5-5"
 ],
 "total_ms": 1.4
}
```
