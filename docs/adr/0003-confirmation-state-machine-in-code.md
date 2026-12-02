# ADR-0003: Confirmation before writes is a code-enforced state machine

- Status: Accepted (2026-12-02)

## Context
Every write to an employee record needs explicit confirmation. An LLM can be talked out of a rule. Policy documents and HRIS data are untrusted input.

## Decision
- Each session holds at most one `pending` action (`leave_request` or `emergency_contact_update`) with fully validated slots.
- The HRIS write runs only when (a) a pending action exists, and (b) the **current** message passes a deterministic affirmative check (`yes`, `confirm`, `go ahead`, …) and contains no negation.
- Negative → `cancelled`. New details → the slots are updated and the employee is asked to confirm again. Anything else → re-ask, still `pending_confirmation`.
- The LLM never decides whether to write. It only extracts dates and the leave type from redacted text.
- The emergency-contact flow doesn't use the LLM at all: fields are parsed with rules and asked for one at a time, so personal data never reaches the provider.

## Consequences
+ No prompt, document or data injection can cause an unconfirmed write. Unit tests cover this.
− Rigid confirmation wording. Mitigated by a broad affirmative list and a clear prompt ("Reply **yes** to submit or **no** to cancel").
