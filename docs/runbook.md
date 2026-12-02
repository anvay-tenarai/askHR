# Ask HR — Operational runbook

For Corvane's delivery team. Everything you need is in this repository.

## 1. Run it

**With Docker (how acceptance tests and production run it)**

```bash
cp .env.example .env          # fill in keys; for local dev set HRIS_BASE_URL=http://hris-mock:8080
docker compose up --build     # Ask HR on http://localhost:8000, HRIS mock inside the compose network
python contract/smoke_test.py
```

**Without Docker (fast local development)**

```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
HRIS_API_KEY=local-dev-key uvicorn hris_mock.main:app --port 8080          # terminal 1
# .env: HRIS_BASE_URL=http://localhost:8080, HRIS_API_KEY=local-dev-key, plus your LLM_* values
set -a; source .env; set +a; uvicorn app.main:app --port 8000               # terminal 2
python contract/smoke_test.py                                               # terminal 3
```

**Tests and evals**: `python -m pytest` (offline, about 2 s), then `python evals/run_evals.py` (real LLM; see `evals/README.md`).

## 2. Configuration

| What | Where |
| --- | --- |
| Endpoints, keys, chat model | The 11 contract env vars only (`client/integration-contract.md`). Never commit them. |
| Timeouts, retries, top-k, excluded documents, holiday sources, HRBP routing | `config/app.yaml` |
| Optional cheaper router model | `config/app.yaml → llm.router_model`. **Keep `null` for acceptance tests**: they reject models other than `LLM_MODEL`. |
| Central India endpoint | Set `LLM_CIN_BASE_URL` and `LLM_CIN_API_KEY`. Countries routed there: `llm.cin_countries` |
| Optional escalation webhook | `ESCALATION_WEBHOOK_URL` (not required) |
| Optional LangSmith tracing | `LANGSMITH_API_KEY`, `LANGSMITH_PROJECT` (default `ask-hr`), `LANGSMITH_ENDPOINT` (EU region etc.) |
| Circuit breakers | `config/app.yaml → circuit_breaker` (5 failures → open for 30 s) |
| Session persistence / idempotency window | `session_store_file`, `session_ttl_minutes`, `idempotency_hours` |
| Cost estimate prices | `pricing_usd_per_mtok` (check against Corvane's contract) |

## 3. Health checks

| Check | Expected |
| --- | --- |
| `GET /health` (liveness) | 200 with `policy_sections` (156), `circuits` (state of the HRIS and LLM breakers), `sessions`, `langsmith`. `policy_sections` drops if a policy file failed to parse. |
| `GET /ready` (readiness) | 200 `{"ready": true}` when policies are loaded, the LLM is configured, the HRIS answers and accepts the key, and no circuit is open; otherwise **503** naming the failing check. Point a load balancer or uptime monitor here. |
| Docker healthcheck | Built into the image (calls `/health` every 30 s) |
| `python contract/smoke_test.py` | 6/6 PASS |
| Traces | `logs/traces.jsonl` inside the container (`docker compose exec app tail logs/traces.jsonl`). Watch `errors` for `llm_timeout`, `llm_http_*`, `llm_circuit_open`, `hris_*` (incl. `hris_hris_circuit_open`), `router_fallback`, `citation_check_failed`, `unsupported_number`, `turn_deadline`. `cost_usd` and `route` (`rules` / `llm` / `rules_fallback`) per turn. |

**Trace record fields**: `trace_id`, `employee_ref` (salted hash, not the ID), `country`, `intent`, `route`, `spans` (name, ms, ok, error, tokens, model, route), `tokens_in`, `tokens_out`, `llm_calls`, `cost_usd`, `errors`, `actions`, `total_ms`, `idempotent_replay`. Message text and personal data are never recorded. With `LANGSMITH_API_KEY` set, the same record appears in LangSmith (ADR-0008).

**Data on the `askhr-data` volume**: `escalations.jsonl` (confidential cases) and `sessions.json` (sessions in progress, including pending emergency-contact details for up to 2 h, plus the idempotency ledger with hashed keys). Restrict access to both.

## 4. Escalation routing

- Sensitive matters (harassment, bullying, discrimination, retaliation, danger, self-harm, mental health, medical disclosure, whistleblowing) are detected by `app/guardrails.py` (rules) and the router LLM.
- Each case is appended to the **confidential queue** `data/escalations.jsonl` (named Docker volume `askhr-data`): case ID, employee ID, category, `route_to`, the employee's own words, status `new`. This file is **not** a log. Restrict access to HRBPs, as Grievance policy §4.1 requires.
- `route_to` comes from `config/app.yaml → escalation.hrbp_routing` (per country). **Placeholders until HR confirms the real HRBP names or mailboxes.**
- HRBPs read the queue with `docker compose exec app cat data/escalations.jsonl`, or connect `ESCALATION_WEBHOOK_URL` to the case tool.
- The employee is told that an HRBP will contact them, given the anonymous ethics hotline as an alternative, and, for danger or self-harm, given emergency numbers (US 911/988, IN 112/Tele-MANAS 14416, DE 112/TelefonSeelsorge 0800 111 0 111).

## 5. Common changes

| Change | How | Then |
| --- | --- | --- |
| New or updated policy document | Put the `.md` or `.pdf` in `client/policies/<us|in|de|global>/`. Headings must be numbered (`## 3.` / `### 3.1`) so citations work. | `pytest`, then evals; check `/health` `policy_sections` |
| Retire a policy | Add its path to `policies.excluded_documents` | Evals |
| New holiday calendar (e.g. 2027) | Add the file and point `policies.holiday_sources.<country>` at it | `tests/test_policy_qa.py::test_holidays_parsed` (update the dates) |
| Sensitive keyword missed or false positive | Edit `SENSITIVE_STRONG` / `INFO_ONLY` in `app/guardrails.py` | Add an eval case in `evals/cases.yaml` (category `escalation`) |
| Add a leave type | `LEAVE_TYPES` / `OTHER_LEAVE_TYPES` in `app/leave.py` / `app/orchestrator.py` | `tests/test_transactions.py` |
| Change wording of a reply | Constants at the top of `app/orchestrator.py`, `app/escalation.py` | Tests check key phrases; update them deliberately |

Every change: add or update a test or eval case first, run `pytest` and evals, and update `docs/traceability.md`.

## 6. Failure behaviour

| Symptom | What the employee sees | What to check |
| --- | --- | --- |
| HRIS down / 504 | "I can't reach the HR system… Nothing has been changed" (GETs and 504s are retried twice; after 5 consecutive failures the circuit opens and replies are immediate for 30 s) | `/ready`, `/health → circuits.hris`, HRIS status, `HRIS_BASE_URL`, `HRIS_API_KEY` |
| Employee says "I already submitted that" | Ask HR replied "already submitted" and did not call the HRIS (idempotency, 24 h) | Trace has `idempotent_replay: true`; the original request ID is in the reply |
| HRIS timeout during a write | "…can't tell whether it was saved. Please check before trying again" (`failed`) | Check the HRIS for a duplicate request |
| LLM down | Balance, leave requests, contacts and escalations still work (rule router). Policy questions get an apology. | `LLM_*` vars, provider status, `llm_http_*` errors |
| Answer refused unexpectedly | Refusal text | `citation_check_failed` / `unsupported_number` in traces → retrieval or prompt issue; add an eval case |
| Turn > 50 s | Apology | `turn_deadline` in traces; LLM latency spans |

## 7. Known limitations

- Sessions and the idempotency ledger are kept in a single file on the data volume: they survive restarts, but only one replica can run. Use Redis behind `SessionStore` to scale out.
- Retrieval is keyword-based (BM25 with synonyms). Unusual phrasing can miss; watch for refusals in evals.
- Answers are for the employee's own office only. Policies from other countries are not answered.
- Emergency-contact names are parsed with rules (by design, so they never reach the LLM). Unusual formats are asked field by field.
- Holiday calendars cover 2026 only. Leave in 2027 counts weekends but not 2027 public holidays until the 2027 lists are added.
- HRBP routing values are placeholders pending confirmation from HR.
- Escalations are stored in a file queue. There is no case-management integration until the webhook is configured.
