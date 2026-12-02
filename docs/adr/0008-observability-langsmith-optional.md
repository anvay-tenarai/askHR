# ADR-0008: Observability: JSONL traces always, LangSmith optional

- Status: Accepted (2026-12-02)

## Context
The briefing names LangSmith for observability. The integration contract says every integration other than the 11 variables must be optional. The CISO concern means no personal data in traces.

## Decision
- Every turn writes one PII-free record to `logs/traces.jsonl` (and stdout): trace ID, salted employee hash, country, intent, route, spans with latency, model, tokens and errors, `cost_usd`, and the resulting actions.
- If `LANGSMITH_API_KEY` is set, the same record is exported to LangSmith (`/runs/batch`): one `chain` run per turn and one child run per span. LLM spans are `llm` runs with `usage_metadata` token counts, so LangSmith shows token use and cost. Project: `LANGSMITH_PROJECT` (default `ask-hr`).
- The export is fire-and-forget with a 5 s timeout and never affects the reply. **No message text is exported**, only the metadata above (tested in `test_langsmith_runs_are_pii_free`).

## Consequences
+ Works with no extra setup, and gives LangSmith dashboards when a key is provided.
− LangSmith views show structure and numbers, not conversation content. That is by design, for the CISO.
