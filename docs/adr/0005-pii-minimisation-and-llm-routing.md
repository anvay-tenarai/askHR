# ADR-0005: PII minimisation, model choice and LLM routing

- Status: Accepted (2026-12-02)

## Context
The CISO must approve anything that touches employee data, and leaking personal data to logs or the LLM provider would disqualify the submission. Acceptance tests run with `claude-sonnet-5-5`, and a call to any other model fails the turn. `LLM_CIN_*` may be empty.

## Decision
- **Only the country and office** of the employee are put in prompts. Name, email, employee ID, phone and emergency contact are never sent. User text is redacted (phone numbers, emails and `E-nnnn` IDs) before any LLM call. The contact flow never calls the LLM.
- Traces and logs hold a salted hash of the employee ID, the intent, latencies, tokens and error codes. They never hold message text.
- **Every call uses `LLM_MODEL` by default.** `config/app.yaml` has an optional `router_model` (e.g. a Haiku model, to cut cost), but it is `null` in the committed config, because acceptance tests reject other models.
- If `LLM_CIN_BASE_URL` and `LLM_CIN_API_KEY` are both set, turns from employees in `config.cin_countries` (default `[IN]`) use the Central India endpoint. If they are empty, the default endpoint is used (assumption A-3).
- Two LLM calls at most per turn; `max_tokens` 300 for the router and 700 for answers; temperature 0.

## Consequences
+ Passes CISO review in its default configuration, and cost is predictable.
− Answers can't be personalised by name. The LLM can't help parse free-form contact details; rules plus field-by-field questions are used instead.
