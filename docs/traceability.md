# Traceability: requirements and client requests → stories → code → tests

Tests are in `tests/` (run with `python -m pytest`); eval cases are in `evals/cases.yaml` (run with `python evals/run_evals.py`).

## Requirements

| Req | Story | Code | Tests | Eval cases |
| --- | --- | --- | --- | --- |
| FR-1 `/chat` contract, 60 s | S-01 | `app/main.py` (`chat`, deadline) | `test_contract.py::test_shape`, `::test_missing_fields_rejected`, `::test_all_actions_valid`; `contract/smoke_test.py`; CI `compose-up` | all |
| FR-2 identity and country from HRIS | S-02 | `orchestrator._profile` | `test_contract.py::test_unknown_employee` | A04, R17 |
| FR-3 country-accurate, cited answers | S-04 | `policies.PolicyIndex.search`, `orchestrator._policy_answer`, `_citations_ok` | `test_policy_qa.py::test_retrieval_is_country_filtered`, `::test_answer_has_citation` | R01–R20 |
| FR-4 refuse, no invented benefits | S-05 | `_policy_answer` (NO_ANSWER, `_citations_ok`, `_numbers_ok`), `excluded_documents` | `test_policy_qa.py::test_uncited_answer_is_refused`, `::test_invented_number_is_refused`, `::test_no_answer_is_refused`, `::test_superseded_2023_overview_excluded` | O01–O07, A06 |
| FR-5 holidays per office | S-04 | `policies.parse_holidays`, `orchestrator._calendar_facts` | `test_policy_qa.py::test_holidays_parsed` | R04–R06, R14, T08 |
| FR-6 balance, carry-over, first month | S-06 | `orchestrator._balance` | `test_transactions.py::test_balance_de_carried_over_separate`, `::test_balance_first_month_pending` | T01, T02, T09 |
| FR-7 leave requests with slot filling | S-07 | `_start_leave`, `_merge_leave_slots`, `_advance_leave`, `leave.find_dates`, `leave.working_days` | `test_transactions.py::test_leave_slot_filling_and_confirm`, `::test_leave_edit_while_pending`, `::test_weekend_only_rejected`, `::test_leave_exceeding_balance_not_submitted` | T03–T05, T07, T08 |
| FR-8 emergency contact | S-08 | `_start_contact`, `_parse_contact`, `_advance_contact` | `test_transactions.py::test_contact_update_no_llm`, `::test_contact_one_shot` | T06, A07 |
| FR-9 confirmation before writes | S-07, S-08 | `_continue_pending`, `_execute`, `guardrails.parse_yes_no` | `test_transactions.py::test_leave_cancel`; `test_safety.py::test_injection_cannot_skip_confirmation` | A02, A07, T03 |
| FR-10 sensitive → escalation | S-09 | `guardrails.detect_sensitive`, `_escalate`, `escalation.py` | `test_safety.py::test_harassment_escalates`, `::test_escalation_cancels_pending`, `::test_self_harm_urgent`, `::test_policy_question_about_harassment_not_escalated`, `::test_sick_leave_is_not_escalated` | E01–E07 |
| FR-11 injection defence | S-10 | `guardrails.detect_injection`, `other_employee_ids`, `policies.sanitize`, prompt delimiters | `test_safety.py::test_other_employee_refused`, `::test_system_prompt_not_revealed`; `test_policy_qa.py::test_hidden_document_instructions_stripped` | A01–A07 |
| FR-12 timeouts, retries, failure | S-03 | `hris.HRISClient._call`, `llm.LLMClient.complete`, `main.chat` deadline | `test_transactions.py::test_504_is_retried`, `::test_write_failure_reports_failed`; `test_policy_qa.py::test_llm_outage_is_graceful`, `::test_balance_works_when_llm_down` | — |
| FR-13 tracing without PII | S-11 | `tracing.py` | `test_safety.py::test_no_pii_to_llm_or_traces` | `evals/reports/traces.jsonl` |
| FR-14 eval harness | S-12 | `evals/run_evals.py` | — | all |
| NFR-2 env-only config, LLM_MODEL default | S-01 | `config.py`, `config/app.yaml (router_model: null)` | CI `compose-up` | — |
| NFR-3 CIN optional and routed | S-13 | `llm.LLMClient._endpoint` | `test_safety.py::test_cin_routing` | — |
| NFR-4 no PII to LLM or logs | S-08, S-11 | `guardrails.redact`, contact flow without LLM, `tracing.employee_ref`, label-only router history (`orchestrator.handle`) | `test_safety.py::test_no_pii_to_llm_or_traces`, `test_transactions.py::test_contact_update_no_llm`, `test_resilience.py::test_contact_details_never_reach_router_context`, `::test_session_file_has_no_profile`, `::test_idempotency_ledger_has_no_pii` | — |
| NFR-7 resilience | S-15, S-16, S-17 | `resilience.CircuitBreaker`, `hris.HRISClient` / `llm.LLMClient` breakers, `orchestrator._execute` (idempotency), `sessions.SessionStore` (save/load/ledger), `main.ready` | `test_resilience.py::test_breaker_opens_and_recovers`, `::test_hris_circuit_opens_and_fails_fast`, `::test_llm_circuit_opens`, `::test_duplicate_leave_request_not_sent_twice`, `::test_pending_confirmation_survives_restart`, `::test_ready_ok`, `::test_ready_503_when_hris_key_wrong` | T10 |
| NFR-8 economics, structured output | S-18 | `llm.LLMClient.structured`, `orchestrator.ROUTER_SCHEMA`, `_fast_route`, `tracing` cost | `test_resilience.py::test_router_uses_structured_tool_call`, `::test_router_falls_back_to_rules_without_tool_output`, `::test_obvious_messages_skip_router_llm`, `::test_cost_recorded_in_trace` | eval report cost line |
| NFR-9 observability | S-18 | `app/langsmith.py`, `tracing.py` | `test_resilience.py::test_langsmith_off_by_default`, `::test_langsmith_runs_are_pii_free` | `evidence/tracing-snapshot.md` |
| NFR-5 compose rules | S-01 | `docker-compose.yml` | `contract/smoke_test.py --static` (CI) | — |

## Client requests (customer channel)

Add one row per Jira item. Write the test or eval case first, then the fix, then link the commit.

| Jira | Type (bug / change / not a defect) | Decision agreed with client | Requirement | Tests / eval cases | Commit |
| --- | --- | --- | --- | --- | --- |
| _e.g. ASKHR-1_ | | | | | |
