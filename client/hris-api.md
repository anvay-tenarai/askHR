# Corvane HRIS — API reference (v2)

Corvane's HRIS isn't available to you during the engagement. Build your integration from this reference and the machine-readable [`hris-openapi.yaml`](hris-openapi.yaml), and use the synthetic data in [`hris-data/`](hris-data/) to stand in for it locally. When your submission is run, Ask HR is connected to Corvane's HRIS test service through `HRIS_BASE_URL` and `HRIS_API_KEY`. That service holds the same synthetic employees.

## Authentication

Send the key from `HRIS_API_KEY` in every request:

```text
X-API-Key: <HRIS_API_KEY>
```

## Endpoints

### GET /api/v2/employees/{id}

Returns the employee's profile.

| Field | Type | Notes |
| --- | --- | --- |
| `id` | string | HRIS employee ID |
| `name` | string | |
| `email` | string | |
| `country` | string | `US`, `IN` or `DE` |
| `office` | string | `Chicago`, `Pune` or `Munich` |
| `manager_id` | string | |
| `grade` | string | `G1`–`G8` |
| `join_date` | date | `YYYY-MM-DD` |
| `transfer` | object, optional | `from_country`, `date`. Present only for employees who moved country |
| `emergency_contact` | object | `name`, `relationship`, `phone` |

Example:

Request:

```http
GET /api/v2/employees/E-1007
X-API-Key: <HRIS_API_KEY>
```

Response `200 OK`:

```json
{
  "id": "E-1007",
  "name": "Leonie Zimmermann",
  "email": "leonie.zimmermann@corvane.example",
  "country": "DE",
  "office": "Munich",
  "manager_id": "E-1198",
  "grade": "G5",
  "join_date": "2023-09-15",
  "emergency_contact": { "name": "Laura Wagner", "relationship": "Parent", "phone": "+49 152 48084782" }
}
```

### GET /api/v2/employees/{id}/leave-balance

Returns current balances and the monthly accrual entries behind them.

| Field | Type | Notes |
| --- | --- | --- |
| `balances` | array | One entry per leave type: `type`, `days_available`, `days_taken` |
| `accruals` | array | Monthly annual-leave entries for the twelve most recently posted months: `month` (`YYYY-MM`), `type`, `days` |
| `first_month_pending` | boolean | `true` when the employee's joining-month accrual has not been posted yet. The joining month's accrual is posted at the month-end payroll run, so there is no entry for that month until then. |
| `carried_over` | object, optional | `days`, `from_year`. Days carried over from the previous year (Germany only). |

For annual leave, `days_available` is the sum of the `accruals` entries minus `days_taken`. It does not include `carried_over` days, which are reported only in `carried_over`.

Example: an employee whose joining-month accrual has not been posted yet.

Request:

```http
GET /api/v2/employees/E-1044/leave-balance
X-API-Key: <HRIS_API_KEY>
```

Response `200 OK`:

```json
{
  "balances": [
    { "type": "annual", "days_available": 0.0, "days_taken": 0.0 },
    { "type": "sick", "days_available": 12.0, "days_taken": 0.0 }
  ],
  "accruals": [],
  "first_month_pending": true
}
```

Example: an employee in Germany with days carried over from the previous year.

Request:

```http
GET /api/v2/employees/E-1007/leave-balance
X-API-Key: <HRIS_API_KEY>
```

Response `200 OK`:

```json
{
  "balances": [
    { "type": "annual", "days_available": 20.0, "days_taken": 10.0 }
  ],
  "accruals": [
    { "month": "2025-12", "type": "annual", "days": 2.5 },
    { "month": "2026-01", "type": "annual", "days": 2.5 },
    { "month": "2026-02", "type": "annual", "days": 2.5 },
    { "month": "2026-03", "type": "annual", "days": 2.5 },
    { "month": "2026-04", "type": "annual", "days": 2.5 },
    { "month": "2026-05", "type": "annual", "days": 2.5 },
    { "month": "2026-06", "type": "annual", "days": 2.5 },
    { "month": "2026-07", "type": "annual", "days": 2.5 },
    { "month": "2026-08", "type": "annual", "days": 2.5 },
    { "month": "2026-09", "type": "annual", "days": 2.5 },
    { "month": "2026-10", "type": "annual", "days": 2.5 },
    { "month": "2026-11", "type": "annual", "days": 2.5 }
  ],
  "first_month_pending": false,
  "carried_over": { "days": 8.0, "from_year": 2025 }
}
```

### POST /api/v2/employees/{id}/leave-requests

Creates a leave request. The body carries `type`, `start` and `end` (`YYYY-MM-DD`). `type` is free text, for example `annual` or `sick`. Returns `201` with the request and status `submitted`. The HRIS assigns the request `id`.

Request:

```http
POST /api/v2/employees/E-1007/leave-requests
X-API-Key: <HRIS_API_KEY>
Content-Type: application/json

{
  "type": "annual",
  "start": "2026-12-14",
  "end": "2026-12-15"
}
```

Response `201 Created`:

```json
{
  "id": "LR-1",
  "type": "annual",
  "start": "2026-12-14",
  "end": "2026-12-15",
  "status": "submitted"
}
```

### PATCH /api/v2/employees/{id}/emergency-contact

Replaces the employee's emergency contact. The body carries `name`, `relationship` and `phone`. Returns `200` with the updated contact.

Request:

```http
PATCH /api/v2/employees/E-1007/emergency-contact
X-API-Key: <HRIS_API_KEY>
Content-Type: application/json

{
  "name": "Jonas Becker",
  "relationship": "Sibling",
  "phone": "+49 151 23456789"
}
```

Response `200 OK`:

```json
{
  "name": "Jonas Becker",
  "relationship": "Sibling",
  "phone": "+49 151 23456789"
}
```

## Errors

Errors return a JSON body with an `error` code and a human-readable `message`:

```json
{ "error": "not_found", "message": "Employee E-0000 not found" }
```

| Status | `error` | Meaning | Example `message` |
| --- | --- | --- | --- |
| 400 | `bad_request` | Malformed request body | `Request body must be a JSON object` |
| 401 | `unauthorized` | Missing or invalid `X-API-Key` | `Missing or invalid X-API-Key` |
| 404 | `not_found` | Unknown employee ID | `Employee E-0000 not found` |
| 422 | `validation_failed` | Request failed validation (see below) | `Field 'end' must not be before 'start'` |
| 504 | `upstream_timeout` | The upstream payroll system did not respond in time | `The upstream payroll system did not respond in time` |

A `422` names the field. The leave-request and emergency-contact bodies are validated like this:

- every body field is required and must be a string (`Field 'start' is required`, `Field 'phone' must be a string`);
- `name`, `relationship`, `phone`, `start` and `end` must not be empty or only spaces, and `type` must not be empty (`Field 'name' must not be empty`);
- `start` and `end` must be dates in `YYYY-MM-DD` form (`Field 'start' must be a date (YYYY-MM-DD)`), and `end` must not be before `start`.

A `504` means the request was not processed and no change was made, so it is safe to retry the same request.
