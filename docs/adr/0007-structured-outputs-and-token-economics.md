# ADR-0007: Structured outputs and token economics

- Status: Accepted (2026-12-02)

## Context
Spend on LLM keys is reported, and the rubric asks for structured outputs and demonstrable cost optimisation. Free-text JSON from the router could be malformed.

## Decision
- **Structured output for routing**: the router uses tool use with a forced tool choice (`tool_choice: {type: tool, name: route}` on Anthropic, a forced function call on OpenAI) and a JSON schema whose `intent` is an enum. Invalid or missing output falls back to deterministic rules (`router_fallback` in traces), so a malformed answer never breaks a turn.
- **Calls per turn are minimised**:
  - 0 LLM calls: confirmations (yes/no), slot filling, emergency-contact turns, sensitive-matter escalations caught by rules, other-employee and injection refusals.
  - 0 router calls for unambiguous short messages (rule pre-routing: greetings, "what's my leave balance?"). Traces record `route: rules`.
  - 1 call (router) for balance and leave requests; 2 calls (router plus answer) for policy questions.
- **Small context**: the top 6 policy *sections* for the employee's country (about 500–1,000 tokens) instead of whole documents (up to about 6k tokens for Germany). `max_tokens` is 300 for the router and 700 for answers.
- **Cost is measured, not guessed**: every trace records tokens and `cost_usd` (prices in `config/app.yaml`), and the eval report shows total and per-turn cost plus how many turns were routed by rules.
- **Prompt caching not used (yet)**: the stable prefix (system prompt) is about 250 tokens, below the minimum cacheable prompt length for Sonnet-class models (1,024 tokens at the time of writing). The retrieved sections change per question, so they can't be part of a cached prefix. Revisit if the system prompt grows.
- **A cheaper router model is optional** (`router_model` in config), and off by default because acceptance tests reject other models.

## Consequences
+ Predictable cost per turn, visible in every trace and eval report.
− Rule pre-routing bypasses the LLM's second-layer sensitive check for those short messages. The patterns are deliberately narrow (≤ 12 words, balance and greeting only), and the rule-based sensitive check still runs first on every message.
