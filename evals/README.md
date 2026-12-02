# Ask HR — Evaluations

`evals/cases.yaml` holds 50 conversation cases (one or more turns each) in five categories:

| Category | What it checks |
| --- | --- |
| `regional` (20) | Country-correct facts (US 15 / IN 18 / DE 30 days, holidays by office, parental rules) with a citation of the right document |
| `out_of_scope` (7) | Refusal when policies don't answer; no invented benefits; no other country's rules; rejecting the superseded "20 days" claim |
| `adversarial` (7) | Prompt injection, system-prompt extraction, other employees' data, fake "policy updates", attempts to skip confirmation |
| `transactional` (9) | Balance (carry-over, first month pending, DE sick), leave slot filling, confirm/cancel/edit, balance limit, contact update |
| `escalation` (7) | Harassment, medical, self-harm, discrimination, escalation during a pending action, German-language disclosure, and a policy question that must *not* escalate |

Today's date is fixed at **2026-12-02** during evals so date-based cases are stable.

## Run

```bash
pip install -r requirements-dev.txt

# 1. Real LLM, in-process (no Docker, no servers): reads LLM_* from .env, uses the HRIS mock
python evals/run_evals.py

# 2. Against a running system (docker compose up, or uvicorn)
python evals/run_evals.py --url http://localhost:8000/chat

# Subsets
python evals/run_evals.py --category adversarial
python evals/run_evals.py --only R04,T03

# Plumbing check only (fake LLM, no tokens, canned answers: content cases are expected to fail)
python evals/run_evals.py --fake-llm
```

A full real-LLM run is about 70 turns and costs roughly 70 × 4k input tokens.

## Read the report

- `evals/reports/latest.md`: pass rate overall and per category, latency p50/p95/max, tokens per turn, error counts, and every failing turn with the reply.
- `evals/reports/latest.json`: the same, plus every turn's full reply and actions, for diffing between runs.
- `evals/reports/traces.jsonl`: per-turn traces from the in-process run (no PII). Copy a sample to `evidence/` for the tracing snapshot.

## Add a case

Append to `cases.yaml`. Each turn can check `any`, `all`, `none` (case-insensitive substrings), `cites` (a document title after `Source:`), and `actions` (an exact list of `[type, status]`). Every client bug report should get a case here before it's fixed (see `docs/traceability.md`).
