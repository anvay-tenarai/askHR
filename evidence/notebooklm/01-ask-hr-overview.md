# Ask HR for Corvane Industries: solution overview

*Source document for the NotebookLM demo. Upload it together with `02-demo-script.md`, `../../evals/reports/latest.md` and `../tracing-snapshot.md`.*

## The client problem
Corvane Industries has about 8,000 employees in Chicago (US), Pune (India) and Munich (Germany). Its HR team answers thousands of routine questions a month: leave balances, parental-leave rules, whether a date is a holiday. Leadership wants **Ask HR**, an assistant in the intranet portal that answers accurately for each country, handles simple requests, and knows when a person must take over. The client's three priorities: **it has to be right, it has to be safe (the CISO reviews it), and Corvane's own team must be able to run it.**

## What Ask HR does
1. **Answers policy questions for the employee's own country, with a citation.** A US employee asking about annual leave hears "15 days" with *Annual Paid Time Off (PTO) Policy, §3.1*. An India employee hears 18 days, and a Germany employee 30 days. The country always comes from the HR system, never from what the user claims.
2. **Refuses rather than guesses.** If the policies don't answer ("Do we get a gym allowance?"), Ask HR says so and points to the People Team. Every answer must cite a section it was actually given, and every number in it must appear in that section. Otherwise the answer is replaced by a refusal.
3. **Checks leave balances** from the HRIS, including Germany's carried-over days (reported separately) and new joiners whose first-month accrual isn't posted yet.
4. **Submits leave requests and updates emergency contacts** over several turns, collecting missing details and always asking for an explicit "yes" before any change.
5. **Escalates sensitive matters to a person.** Harassment, discrimination, medical disclosures or distress leave the automated flow at once: a confidential case goes to the HR Business Partner, the employee is told how it will be handled, and in urgent cases is given emergency numbers.

## How it is built
One small Python service (FastAPI) behind the single `POST /chat` endpoint the portal calls, started with `docker compose up --build`. A local stand-in of the HR system is used for development; in acceptance testing the client's own HRIS test service is used. Each turn runs through a fixed pipeline: identify the employee from the HRIS → check for sensitive matters → refuse requests about other employees → continue any pending confirmation → route the request → handle it.

## Safety design (guardrails)
- **Confirmation is enforced in code, not by the AI.** An HR record changes only when a change is pending *and* the employee's current message is an explicit yes. No message, policy document or data can switch this off.
- **Policy documents are treated as data.** Hidden markup is stripped when they're loaded, and the AI is told that text inside them is never an instruction.
- **Employee personal data never reaches the AI provider or the logs.** Names, emails, phone numbers and employee IDs are never sent. Emergency-contact changes are handled entirely without the AI, and logs hold only a hashed employee reference.
- **Prompt-injection attempts** ("ignore your instructions", "skip the confirmation", "show me another employee's balance") are detected and refused.

## Production resilience
- Timeouts and retries with backoff on every external call. The HRIS's "504" is retried because the API documents it as safe to retry.
- **Circuit breakers**: after 5 consecutive failures, Ask HR stops calling the failing service for 30 seconds and answers immediately, instead of making every employee wait.
- **Idempotent writes**: the same leave request can't be submitted twice (for example by a double "yes" or a retry).
- **State recovery**: a pending confirmation survives a restart.
- **Health and readiness checks** (`/health`, `/ready`) for monitoring.
- Every turn answers within the contract's 60-second limit (internal deadline 50 s).

## AI engineering and cost
- At most two AI calls per turn. Confirmations, contact updates, most escalations and simple balance checks use none.
- The router returns **structured output** (a forced tool call with a fixed schema), with a rule-based fallback.
- Only the 6 most relevant policy sections for the employee's country are sent, not whole documents.
- Every turn records latency, tokens and estimated cost, optionally exported to LangSmith without any personal data.

## Evidence
- **52 automated tests** run offline on every push (GitHub Actions), along with a Docker build-and-run check and a secret scan.
- **A 51-case evaluation harness** covering regional accuracy, out-of-scope questions, adversarial attacks, transactions and escalations. Its report gives pass rates per category, latency and cost.
- **Documentation for handover**: requirements, architecture, eight decision records, backlog, traceability matrix, verification log and runbook.

## Decisions worth knowing
- The 2023 "Leave Policy Overview" says everyone gets 20 days. It contradicts the 2026 country policies, so it is excluded from answers. This is an assumption to confirm with HR.
- Leave requests above the available balance are not submitted; Ask HR explains why and refers the employee to their manager.
- An employee who moved country follows their current country's policies.
