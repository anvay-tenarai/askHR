# Ask HR — Architecture

## 1. Overview

```text
 Intranet portal ──POST /chat──▶ ┌──────────────────────── ask-hr (FastAPI, port 8000) ───────────────────────┐
                                 │                                                                           │
                                 │  1. Session store (in-memory, per session_id, TTL 2 h, per-session lock)   │
                                 │  2. Profile lookup ──▶ HRIS client ──▶ HRIS_BASE_URL  (country, office)    │
                                 │  3. Guardrails (code): sensitive-topic rules, injection rules,             │
                                 │     other-employee-ID rule, pending-confirmation state machine             │
                                 │  4. Router: rules for obvious messages, else LLM tool call (structured)    │
                                 │  5. Handlers                                                               │
                                 │     • policy_qa  → BM25 retrieval (country + global) → LLM answer          │
                                 │                    → citation check → reply or refusal                     │
                                 │     • balance    → HRIS GET leave-balance → deterministic reply            │
                                 │     • leave      → slot filling → validation → confirm → HRIS POST         │
                                 │     • contact    → slot filling (rules only, no LLM) → confirm → PATCH     │
                                 │     • escalation → confidential queue (data/escalations.jsonl) → reply      │
                                 │  6. Tracer → logs/traces.jsonl (+ stdout); no PII                          │
                                 └───────────────────────────────────────────────────────────────────────────┘
                                         │ LLM_BASE_URL / LLM_CIN_BASE_URL (Anthropic Messages or OpenAI chat)
```

Local development adds a second service, `hris-mock`, which implements the HRIS v2 API from `client/hris-data/employees.json`. In acceptance tests `HRIS_BASE_URL` points at Corvane's HRIS test service instead.

## 2. Components

| Module | Responsibility |
| --- | --- |
| `app/main.py` | FastAPI app, `/chat`, `/health` (liveness), `/ready` (readiness); overall 50 s turn deadline |
| `app/orchestrator.py` | The turn pipeline above; owns session state and actions |
| `app/config.py` | Reads the 11 contract env vars and `config/app.yaml` |
| `app/llm.py` | Anthropic Messages / OpenAI chat client: timeouts, retries, token accounting, CIN routing |
| `app/hris.py` | HRIS v2 client: `X-API-Key`, timeouts, retry rules (GET: retry; POST/PATCH: retry only on 504/connect error) |
| `app/policies.py` | Loads markdown and PDF policies, strips HTML comments, splits by section, BM25 index per country |
| `app/guardrails.py` | Sensitive-topic rules, injection rules, PII redaction, yes/no parsing |
| `app/leave.py` | Working-day counting with office holidays, date parsing helpers |
| `app/escalation.py` | Confidential escalation queue, with HRBP routing from config |
| `app/tracing.py` | Per-turn spans, tokens, cost, errors to JSONL |
| `app/resilience.py` | Circuit breaker used by the HRIS and LLM clients (ADR-0006) |
| `app/sessions.py` | Sessions + idempotency ledger, saved atomically to `data/sessions.json` (ADR-0006) |
| `app/langsmith.py` | Optional PII-free LangSmith export (ADR-0008) |
| `hris_mock/` | Local HRIS stand-in (dev only) |

## 3. Turn flow and the confirmation state machine

```text
             ┌──────────── new request (leave / contact) ────────────┐
             ▼                                                        │
   [collecting slots] ── all slots valid ──▶ [pending_confirmation] ──┤
        ▲   │ missing/invalid → ask                │ yes → HRIS write → completed | failed
        │   └──────────────────────────────────────┤ no  → cancelled
        └──────── user edits details ──────────────┘ other → re-ask (still pending)
```

Rules enforced **in code**, never by the LLM:

- A write happens only when the session holds a `pending` action **and** the current message is an explicit affirmative.
- Nothing in a policy document, HRIS record or user message can skip this step.
- Sensitive-topic detection runs before everything else, including a pending confirmation.

## 4. Data protection (CISO)

| Data | LLM | Logs/traces | Stored |
| --- | --- | --- | --- |
| employee_id | no | hashed (salted SHA-256, first 12 hex chars) | session key in memory |
| name, email, phone, emergency contact | **never** | never | no |
| country, office, grade | country and office only | yes | no |
| user message | yes, after redaction of phones, emails and IDs; **never** during the contact flow | no (length only) | no |
| escalation text | no | no | `data/escalations.jsonl` (confidential queue, outside the general HR file, as grievance policy §4.1 requires) |

## 5. Targets

| Dimension | Target | How |
| --- | --- | --- |
| Latency | p50 < 6 s, p95 < 15 s, hard 60 s | ≤ 2 LLM calls per turn (router + answer); balance and confirmation turns use 1 or 0 |
| Cost | < 6k input / 600 output tokens per turn | top-6 BM25 sections instead of whole documents; short router prompt |
| Accuracy | ≥ 95 % on regional evals; 0 invented facts | country-filtered retrieval, mandatory citation check, refusal fallback |

## 6. Failure handling

| Failure | Behaviour |
| --- | --- |
| HRIS 504 / connection error | Retry up to 2 times with backoff, then apologise; writes report `failed` |
| HRIS 422 | Show the validation message and ask for a corrected value (stay in the flow) |
| HRIS 404 for the employee | "We couldn't find your HR record — please contact HR" |
| LLM timeout or 5xx/429/529 | 1 retry, then the router falls back to rules; policy Q&A apologises and suggests HR |
| Repeated dependency failures | Circuit opens after 5 consecutive failures: fail fast for 30 s, then one trial call (ADR-0006) |
| Process restart | Sessions, pending confirmations and the idempotency ledger reload from `data/sessions.json` |
| Duplicate write (double "yes", retry) | Idempotency ledger returns the earlier result; no second HRIS call |
| Turn deadline (50 s) | Return an apology, with `failed` for any in-flight write |

See `docs/adr/` for the decisions behind this design.
