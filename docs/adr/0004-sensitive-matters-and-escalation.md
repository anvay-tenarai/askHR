# ADR-0004: Sensitive-matter detection and confidential escalation

- Status: Accepted (2026-12-02)

## Context
The Grievance policy (§4.1) says harassment, discrimination and retaliation must **never** be handled through ordinary self-service channels. They go to the HRBP in confidence. Medical disclosures and distress also need a person.

## Decision
- Detection runs in two layers, **before** any other handling (including a pending confirmation):
  1. Rules in code: an English and German keyword and phrase list covering harassment, bullying, discrimination, retaliation, assault, self-harm, medical diagnoses, pregnancy complications and mental health. This layer has high recall and works when the LLM is down.
  2. The router LLM also classifies `sensitive` with a category, which catches paraphrases.
- On detection: no further automated processing. Any pending action is cancelled. An `hr_escalation` action with status `completed` is returned, along with a short, supportive reply naming the confidential HRBP route, the anonymous ethics hotline and, when there is danger, local emergency services (§4.2, §4.3).
- The escalation is written to a confidential queue (`data/escalations.jsonl`): the hashed employee reference plus the raw employee_id, category, timestamp and the employee's own words, for the HRBP. **Nothing from it goes to logs or traces.** Routing to the HRBP per country comes from `config/app.yaml`. An optional `ESCALATION_WEBHOOK_URL` can push to Corvane's case tool later.
- Ordinary sick-leave requests ("I'm sick tomorrow, book sick leave") are **not** escalated. Only disclosures about a diagnosis, condition or distress are.

## Consequences
+ High recall, and it works during LLM outages.
− Some false positives (e.g. "what does the harassment policy say?"). The rules check for first-person or incident phrasing and leave purely informational questions to the policy Q&A. Thresholds are tuned with evals.
