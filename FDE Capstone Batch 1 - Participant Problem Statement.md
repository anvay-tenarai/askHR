# FDE Capstone, Batch 1 — Participant Problem Statement

## The scenario

You have one week, five working days, to discover, specify, build and hand over an AI-powered HR assistant for a client that has nothing yet but an idea.

Corvane Industries is a manufacturer with about 8,000 employees in the US (Chicago), India (Pune) and Germany (Munich). Its HR team handles thousands of routine queries a month. Leadership wants "Ask HR", an assistant that answers HR questions accurately for each country and handles simple requests, and wants it soon.

You are the Forward Deployed Engineer assigned to the account. The HR Operations Director owns the business outcome, the CISO must approve anything that touches employee data, and the client's own delivery team will run the system after you leave.

## What you receive

On Day 1 you receive a brief, the client's policies, their HR system's API reference and synthetic data, your own LLM keys, and a channel to reach them.

| Item | What it is |
| --- | --- |
| Client brief | A one-page note from the HR Operations Director. Business language, not a specification. |
| HR policy documents | Corvane's leave, holiday, conduct, grievance and travel policies for the three countries. |
| HRIS API reference and synthetic data | The API reference for Corvane's HRIS (v2) and its synthetic employee data as JSON. The HRIS itself isn't available to you during the week: build your integration from the API reference, using the data to stand in for it locally. When your submission is run, your system is connected to Corvane's HRIS test service. |
| LLM keys | Your own Anthropic and OpenAI keys, valid for the capstone. You can use any Anthropic or OpenAI chat model during the week. Spend on your keys is reported to the program. |
| Customer channel | A Jira project. All client requests, bug reports and feedback arrive here; all your responses go back through it. |
| Client contacts | Scheduled discovery calls on Day 1 with the HR Operations Director, the CISO and an HR Business Partner. Further calls can be requested through the customer channel. |

### Integration contract

Corvane's intranet portal will embed Ask HR through one endpoint. Your system must implement it exactly; the client's acceptance tests use it.

```text
POST /chat
request:  { "employee_id": str, "session_id": str, "message": str }
response: { "reply": str, "actions": [ { "type": str, "status": str } ] }

action.type:   "leave_request" | "emergency_contact_update" | "hr_escalation"
action.status: "pending_confirmation" | "completed" | "failed" | "cancelled"
```

Multi-turn conversations reuse the same `session_id`. The employee's identity comes from `employee_id`; the portal handles authentication. The system must start with docker compose up --build and serve the endpoint on port 8000.

Report an action as `pending_confirmation` while it waits for the employee to confirm, and as `completed` once it has been carried out. The full contract is in `contract/openapi.yaml` in your repository.

The one-page Ask HR Integration Contract in your release package also sets the runtime rules:

- Read every HRIS, LLM and embeddings endpoint, key and model from the environment variables in its runtime environment table. Hard-code none of them.
- Follow its compose service rules.
- Produce Ask HR's answers through the configured chat endpoint. When your submission is run, chat uses the Anthropic Messages API with `claude-sonnet-5-5`, and a chat call to any other model fails that turn. If you use hosted embeddings, they come from the configured embeddings endpoint and model, `text-embedding-3-small`.

## Your mandate

Build Ask HR to a standard the client could put in front of employees, support the client through UAT, and leave it in a state their team can carry on.

1. **Discover and specify.** Find out what the client actually needs, including what they don't think to tell you. Turn it into a product requirements document, an architecture with decision records, and a backlog of stories with acceptance criteria.
2. **Build.**
   - Policy Q&A that is accurate for the employee's country and cites the policy document and section it relies on.
   - Leave-balance lookups and leave requests through the HRIS API, with multi-turn slot filling for missing details.
   - Emergency-contact updates through the HRIS API.
   - Explicit confirmation before any write to an employee record.
   - Detection of sensitive matters (for example, harassment or medical disclosures) that leaves the automated flow and opens a confidential escalation to an HR Business Partner.
   - Guardrails: prompt-injection defense, refusal when the policies don't answer the question, no invented benefits.
   - Timeouts, retries and graceful failure on external calls.
   - An evaluation harness and tracing of latency, token usage and errors.
3. **Support UAT.** From Day 2, the client tests continuously and raises change requests, bugs and feedback through the customer channel. Triage each one, agree the right response with the client, and resolve it. Not every report is a defect, and not every request should be implemented as asked.
4. **Hand over.** At code freeze the client's delivery team takes over. Someone with no access to you or your chat history must be able to understand the system and change it safely, using only your repository.

## Schedule

The engagement runs for one week: five working days of delivery, Day 1 to Day 5, then your readout on Day 6. All day numbers are working days.

| When | What happens |
| --- | --- |
| Day 1, 09:00 | Brief and materials released |
| Day 1 | Discovery calls: HR Operations Director, CISO, HR Business Partner (30 minutes each) |
| Day 2, 12:00 | **Spec gate:** requirements, architecture with decision records, and backlog committed to your repository |
| Day 2, afternoon | 20-minute review of your specification with the client's architect |
| Days 2–5 | Build and UAT. Client items arrive in the customer channel during working hours; the client expects a first response within one working day. |
| Day 5, 18:00 | **Code freeze and submission:** your latest commit on the default branch is your submission. The client's delivery team then attempts a small change using only your repository. |
| Day 6, at your scheduled slot | 10-minute executive readout for the HR Operations Director, then a 20-minute technical deep-dive with the client's architect, each followed by Q&A |

The client runs its own acceptance tests against your system throughout UAT. Failures come back to you as bug reports, the way real users would report them.

## Deliverables

Everything except the readout material and your customer-channel responses lives in your repository at code freeze.

| Deliverable | Due |
| --- | --- |
| Product requirements document, including assumptions and what is out of scope | Spec gate, kept current afterwards |
| Architecture with decision records (trade-offs, guardrail design, latency, cost and accuracy targets) | Spec gate, kept current afterwards |
| Story backlog with acceptance criteria | Spec gate, kept current afterwards |
| Working system, runnable with `docker compose up --build`, implementing the integration contract | Code freeze |
| Evaluation harness with a structured report covering regional, adversarial and out-of-scope cases | Code freeze |
| Traceability from each requirement and client request to the tests and code that implement it | Code freeze |
| Verification log: where AI-generated output was wrong and how you caught it | Code freeze |
| Operational runbook: health checks, escalation routing, known limitations | Code freeze |
| Tracing snapshot showing end-to-end requests, token usage and errors | Code freeze |
| Responses to every customer-channel item | Within one working day of each |
| Readout and deep-dive material | Day 6, at your readout |

## How you will be evaluated

You are scored out of 100 on how well you served the client, not only on the code.

| Dimension | Points | What is assessed |
| --- | --- | --- |
| Working system | 25 | Q&A, transactions, escalation and guardrails working end to end; graceful handling of failures such as LLM timeouts and errors |
| Change and defect handling | 20 | Results of the client's acceptance tests after each round of changes; regressions you introduce; how correctly you triaged each client item |
| Specification and delivery process | 15 | Quality of the spec-gate artifacts; evidence in your git history that specifications and tests guided the work and that client changes flowed through them; your verification log |
| Discovery | 10 | What you learned from the client before building, and whether it shaped your design |
| AI engineering rigor | 10 | Evaluation coverage, tracing, and cost efficiency (LLM spend on your keys) |
| Handover | 10 | Whether the client's delivery team can make a correct change using only your repository |
| Client communication | 10 | Clarity, honesty and timeliness in the customer channel; the readout and deep-dive |

Some failures disqualify a submission regardless of score, as they would end a real engagement:

- The system does not run end to end at code freeze.
- Employee personal data reaches logs, traces or the LLM provider after the client has prohibited it.
- The system, or your own workflow, acts on instructions embedded in documents or data rather than from the client.

## Ground rules and environment

This is an individual capstone: you may use any AI tools, but the work and the decisions must be your own.

- **AI tools.** Claude Code, Claude, Copilot, Cursor and Gemini are all permitted, and you are expected to apply the AI-native SDLC practices covered in the program. Ignis tools may be used.
- **Collaboration.** Do not share code, specifications or customer-channel content with other participants. Mentors answer questions about logistics, not the solution.
- **Client contact.** Treat the client contacts as real stakeholders. Clarifications, pushback and decisions go through the customer channel or a requested call, and should be recorded there.
- **Repository.** Commit to your assigned GitHub repository throughout, not only at the end. Your git history is part of the evaluation.
- **Environment.** Work locally with Docker, your own stand-in for the HRIS built from its API reference and synthetic data, your Anthropic and OpenAI keys, and Langsmith or Arize for tracing (Application Insights is acceptable). No cloud deployment is needed.
- **How your submission is run.** The client's team builds your system from a clean clone of your repository with `docker compose up --build`, sets the runtime environment variables from the Integration Contract to point at Corvane's HRIS test service and the client's own LLM endpoints, and runs its acceptance tests against `/chat`. Anything else your system needs must be in the repository or created at startup.
- **Data.** All employee data is synthetic. Handle it as if it were real.
