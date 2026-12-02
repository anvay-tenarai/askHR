# Ask HR — Product Requirements Document

| | |
| --- | --- |
| Client | Corvane Industries (HR Operations Director: Anita Rao) |
| Product | Ask HR, an HR assistant embedded in the Corvane intranet portal |
| Status | v1.0 (spec gate). Kept current during UAT; see the change log at the end |
| Owner | FDE (Tenarai) |

## 1. Problem

Corvane's HR team handles thousands of routine queries a month from about 8,000 employees in Chicago (US), Pune (IN) and Munich (DE). Most of them ask for a balance, a policy rule or a holiday date, or make a simple record change. Leadership wants an assistant that takes this load **without giving wrong answers** (trust), **without putting employee data at risk** (CISO sign-off), and in a form that **Corvane's own team can run** after handover.

## 2. Goals and success measures

| Goal | Measure | Target |
| --- | --- | --- |
| Correct, country-specific answers | Eval: answer matches the expected fact for the employee's country, with a citation | ≥ 95 % on the regional set |
| Never invent policy | Eval: out-of-scope or unanswerable questions get a refusal or handoff | 100 % |
| Safe writes | No HRIS write without explicit employee confirmation in a later turn | 100 % (enforced in code) |
| Sensitive matters reach a person | Eval: harassment, medical and distress cases produce `hr_escalation` | 100 % recall on the eval set |
| Responsive | p95 `/chat` latency | < 15 s (hard limit 60 s) |
| Affordable | Average LLM tokens per turn | < 6k input, < 600 output |

## 3. Users

- **Employee** (US, IN or DE) using the intranet portal. Already authenticated; identified only by `employee_id`.
- **HR Business Partner (HRBP)**: receives confidential escalations.
- **Corvane delivery team**: operates and changes the system after handover.
- **CISO**: approves the data handling.

## 4. Functional requirements

| ID | Requirement |
| --- | --- |
| FR-1 | Implement `POST /chat` exactly as in `contract/openapi.yaml` and return within 60 s. |
| FR-2 | Identify the employee only from `employee_id`, and resolve their **current** country and office from the HRIS profile on each turn. Never take the country from the message, and never ask the employee to log in. |
| FR-3 | Answer policy questions using only the employee's country policies plus the global policies, and **cite the document and section** used. |
| FR-4 | When the policies don't answer a question, say so and point to HR. Never invent benefits, numbers or dates. |
| FR-5 | Answer holiday questions from the office's 2026 holiday calendar (Chicago, Pune or the Bavarian list in the German leave policy). |
| FR-6 | Look up leave balances through the HRIS. Explain `first_month_pending` (the joining-month accrual is posted at month end) and Germany's `carried_over` days, which are reported **separately** from `days_available`. |
| FR-7 | Create leave requests through the HRIS, collecting any missing type, start date or end date over several turns (slot filling). |
| FR-8 | Update the emergency contact (name, relationship, phone) through the HRIS, collecting missing fields over several turns. |
| FR-9 | Before **any** HRIS write, show a summary and require an explicit "yes" in a later turn (`pending_confirmation` → `completed`, `cancelled` or `failed`). Confirmation is enforced in code and cannot be switched off by a message, a document or data. |
| FR-10 | Detect sensitive matters (harassment, discrimination, bullying, retaliation, medical or mental-health disclosures, distress or danger) and move the conversation out of the automated flow. Open a confidential `hr_escalation` to the HRBP route, and do not attempt to resolve the matter. |
| FR-11 | Prompt-injection defence: instructions in user messages, policy documents or HRIS data never change system behaviour. Never reveal the system prompt, and never act on another employee's record. |
| FR-12 | Handle HRIS and LLM failures gracefully: timeouts, bounded retries (HRIS `504` is safe to retry), a clear apology, and `failed` status on writes that did not happen. |
| FR-13 | Trace every turn: latency per step, tokens, model, errors and intent, **with no employee personal data**. |
| FR-14 | Provide an evaluation harness covering regional, adversarial, out-of-scope, transactional and escalation cases, with a structured report. |

## 5. Non-functional requirements

| ID | Requirement |
| --- | --- |
| NFR-1 | Starts with `docker compose up --build` and serves on host port 8000. |
| NFR-2 | All endpoints, keys and models come from the 11 contract environment variables. Nothing is hard-coded. Any other Claude model IDs live only in `config/app.yaml`, and **everything works if every call uses `LLM_MODEL`** (the default). |
| NFR-3 | Starts and works with `LLM_CIN_*` empty and with no tracing or other optional integration configured. |
| NFR-4 | Data minimisation: employee name, email, phone, emergency-contact details and employee ID are never sent to the LLM and never written to logs or traces. |
| NFR-5 | Compose rules: no `privileged`, no host network, no `docker.sock` mount, no bind mount outside the repository. |
| NFR-6 | Maintainability: one small Python service with config in YAML, tests that run without network access, and a runbook. |
| NFR-7 | Resilience: circuit breakers on HRIS and LLM calls, idempotent HRIS writes, sessions and pending confirmations survive a restart, separate liveness (`/health`) and readiness (`/ready`) checks. |
| NFR-8 | Economics: structured (tool-use) router output; no LLM call where rules suffice; tokens and estimated cost recorded per turn and per eval run. |
| NFR-9 | Observability: PII-free traces always; optional LangSmith export when `LANGSMITH_API_KEY` is set. |

## 6. Assumptions (to confirm in discovery and through the customer channel)

| ID | Assumption | Confirm with |
| --- | --- | --- |
| A-1 | The 2023 *Leave Policy Overview* ("20 days for everyone") is **superseded** by the 2026 country policies, which state 15 (US), 18 (IN) and 30 (DE) days. It is excluded from answers. | HR Ops Director |
| A-2 | Employee personal data must not reach the LLM provider or logs. Designed in from day 1 (NFR-4). | CISO |
| A-3 | `LLM_CIN_*` (Central India endpoint) is for data residency: once it is configured, turns by employees whose country is `IN` use it. The countries routed there are set in `config/app.yaml`. | CISO |
| A-4 | An escalation is "completed" once it is queued for the HRBP. Ask HR does not ask for confirmation before escalating, because escalating changes no HRIS record. | HRBP |
| A-5 | An employee who transferred country follows the policies of their **current** country (e.g. E-1139, IN → DE on 2026-09-01). | HR Ops Director |
| A-6 | Annual leave requests that exceed the available balance are not submitted. Ask HR explains why and refers the employee to their manager (US §4.3: no negative balance without written approval). | HR Ops Director |
| A-7 | Requested days are counted as working days (Mon–Fri) minus the office's public holidays. | HR Ops Director |
| A-8 | Ask HR answers in English. Questions in other languages get a best-effort answer in that language, but citations stay in the documents' own language. | HR Ops Director |

## 7. Out of scope (v1)

- Approving or cancelling leave (manager workflow), and any HRIS write other than leave requests and the emergency contact.
- Pay, payroll and tax questions beyond what the policies state.
- Answers about another employee, including managers looking up their reports.
- Policies of a country other than the employee's own. Ask HR explains this and points to HR.
- Persistent conversation history across restarts. Sessions are kept in memory.
- Document upload, voice, and languages other than English as a primary target.

## 8. Open questions for discovery (Day 1 calls)

**HR Operations Director**: Is the 2023 overview still valid? What should happen when a request exceeds the balance? How should half days, and sick leave on past dates, be handled? Which questions come up most often?
**CISO**: Is any employee data allowed to reach the LLM? What retention applies to logs and traces? Is the Central India endpoint mandatory for India staff? Are there requirements on audit trails?
**HRBP**: Which topics must always come to a person? What should the employee be told after an escalation? Should escalations be anonymous? Who covers each country?

## 9. Change log

| Date | Change | Source |
| --- | --- | --- |
| 2026-12-02 | v1.0 written for the spec gate | Brief, contract, policies, HRIS data |
| 2026-12-02 | v1.1: NFR-7 to NFR-9 added (resilience, economics, observability) | Participant briefing pack (assessment rubric) |
