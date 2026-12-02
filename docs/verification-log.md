# Verification log: where AI-generated output was wrong, and how it was caught

AI coding assistants were used to draft code, tests and documents. Every output was reviewed, tested and run before it was accepted. This log records where it was wrong.

| # | Date | What the AI produced | What was wrong | How it was caught | Fix |
| --- | --- | --- | --- | --- | --- |
| 1 | 2026-12-02 | Self-harm detection regex `\b(kill\|hurt\|harm) myself\b` | Missed "I feel like **hurting** myself", a critical false negative for an urgent escalation | Probing the rules with a list of realistic phrasings before writing tests | Added verb forms and phrases ("want to die"); covered by `test_self_harm_urgent`, eval E03 |
| 2 | 2026-12-02 | Session store keyed by `session_id` only, replacing the session when the employee differed | Two employees reusing the same `session_id` would wipe or confuse each other's pending actions | Code review of the session store against FR-2 and the CISO's data-separation concern | Keyed by `(employee_id, session_id)` |
| 3 | 2026-12-02 | "Informational question" exception for sensitive topics | "What does the code of conduct say about harassment?" was escalated as an incident (false positive) | Eval case E06 | Broadened the informational pattern; the incident check still escalates first-person reports |
| 4 | 2026-12-02 | Discrimination keyword list | "excluding me from meetings since I told him I'm pregnant" was not detected by rules | Eval case E04 | Added exclusion/demotion + protected-characteristic patterns; the router LLM is the second layer |
| 5 | 2026-12-02 | Test fixture for the HRIS mock | State leaked between tests (leave requests from one test seen by the next), so a test failed for the wrong reason | Failing `test_leave_cancel` on the first run | Fixture resets the mock's request store |
| 6 | 2026-12-02 | Balance reply | Showed "Carried over from 2025: 0 days" for German employees with nothing carried over (e.g. E-1023): noisy and confusing | Reviewing replies against the synthetic data | Only shown when days > 0 |
| 7 | 2026-12-02 | Suggestion to use a cheaper Haiku model for routing by default | The integration contract says acceptance tests reject any model other than `LLM_MODEL`, so every turn would fail | Checking the suggestion against `client/integration-contract.md` | `router_model: null` by default; documented in ADR-0005 |
| 8 | 2026-12-02 | Assumed `docker compose build` had been verified | Image build couldn't be run in the development sandbox (registry blocked) | Ran the build and read the error, rather than assuming success | Added the CI `compose-up` job that builds, starts and smoke-tests the stack on every push |
| 9 | 2026-12-02 | Eval report writer (write_text without an encoding) | Crashed on Windows: the cp1252 encoding cannot write the arrow character, so it only worked on Linux/Mac | First eval run on the developer's Windows laptop | Explicit encoding="utf-8" on every file read and write in evals/ and evidence/ |

_Add a row every time AI output is wrong — including wrong answers found in eval runs with the real model._
