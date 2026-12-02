# What's changed

## 2 December 2026

### New files

- **Problem statement:** `FDE Capstone Batch 1 - Participant Problem Statement.md`, now in the repository as well as shared by your mentors.
- **Synthetic HRIS data:** `client/hris-data/employees.json`. The synthetic employees in Corvane's HRIS test service, with profiles, leave balances and monthly accruals, in the shapes described in `client/hris-api.md`. Use it to stand in for the HRIS while you build.
- **Policy documents:** 12 Corvane HR policies in `client/policies/`. `client/policies/README.md` lists them.

  | Folder | Documents |
  | --- | --- |
  | `us/` | `annual-pto.md`, `parental.md`, `holidays-2026.pdf` |
  | `in/` | `annual-leave.md`, `maternity-paternity.md`, `holidays-2026-pune.pdf` |
  | `de/` | `urlaub.md`, `elternzeit.md`, `business-travel.md` |
  | `global/` | `grievance.md`, `code-of-conduct.pdf`, `leave-overview-2023.pdf` |

### Updated files

- **`client/hris-api.md`**
  - Every endpoint now has a full example request and response, using real employees from `employees.json`: E-1007 for the profile, the German leave balance with days carried over, the leave request and the emergency-contact update, and E-1044 for a balance whose joining-month accrual has not been posted yet.
  - The leave-request and emergency-contact sections now list the body fields. The HRIS assigns the leave request `id`, and leave `type` is free text (for example `annual` or `sick`).
  - The leave balance section now says how the fields relate: for annual leave, `days_available` is the sum of the `accruals` entries minus `days_taken`, and it does not include `carried_over` days. `accruals` covers the twelve most recently posted months.
  - The error table now shows an example `message` for each status code, matching what the HRIS returns. The `not_found` message reads `Employee E-0000 not found`.
  - New: the validation rules behind a `422`, and what a `504` means: the request was not processed, no change was made, and it is safe to retry.
- **`client/hris-openapi.yaml`:** the same clarifications as the guide: `first_month_pending`, `days_available` and `carried_over`, the `422` rules (contact fields must not be empty) and the `504` retry note. No change to endpoints or response fields.
- **`client/integration-contract.md`**
  - Defines every action status and type: `cancelled` (the employee declined), `failed` (Ask HR tried and the change did not happen), and `hr_escalation` (handed to an HR person, no HRIS record changed).
  - Each `/chat` turn must return within 60 seconds.
  - The service must be reachable on host port 8000 after `docker compose up --build`. The port inside the container is up to you.
  - `LLM_CIN_BASE_URL` and `LLM_CIN_API_KEY` may be empty until we issue the Central India endpoint, and your system must start and work with them empty. In acceptance tests all eleven variables are set.
  - The main chat model always comes from `LLM_MODEL`. IDs of any other Claude models you call may sit in committed configuration (not in code), and your system must still work if every call uses `LLM_MODEL`.
  - States that acceptance tests build and run your system with Docker Compose v2, and that the build file must be named `Dockerfile` or set with `build.dockerfile`.
- **`contract/smoke_test.py`**
  - The port check now looks for the service published on host port 8000, so `"8000:3000"` passes and `"9000:8000"` no longer does.
  - Reads your `.env` the way Docker Compose does: it accepts `export` prefixes and quoted values, and ignores inline comments.
  - Now reports a bind mount whose host path is still a variable. Use a path inside the repository instead.
  - If a service names its build file explicitly (`build.dockerfile`, or an inline Dockerfile), the check now accepts it.
- **`client/hris-data/README.md`:** removed a leftover placeholder line.
- **`README.md`:** now links to the problem statement file in the repository.
- **`.gitignore`:** now also ignores `.env.*` files such as `.env.local` (`.env.example` is still tracked), so local key files can't be committed by accident.

### Removed

- The empty placeholder files (`.gitkeep`) in `client/policies/us/`, `in/`, `de/` and `global/`, now that those folders hold the policy documents.

Pull these changes into your repository before you continue. Then check two things in your own setup: your compose file publishes host port 8000, and each `/chat` turn answers within 60 seconds. Run `python contract/smoke_test.py --static` to check the compose rules.
