# Ask HR — Integration contract

From: Corvane intranet portal team

The intranet portal will embed Ask HR through one HTTP endpoint. Our acceptance tests use the same endpoint and the runtime rules below. The machine-readable version is in [`../contract/openapi.yaml`](../contract/openapi.yaml).

## The `/chat` endpoint

```text
POST /chat
request:  { "employee_id": str, "session_id": str, "message": str }
response: { "reply": str, "actions": [ { "type": str, "status": str } ] }

action.type:   "leave_request" | "emergency_contact_update" | "hr_escalation"
action.status: "pending_confirmation" | "completed" | "failed" | "cancelled"
```

- The portal authenticates the employee and passes their HRIS `employee_id`. Ask HR must not ask employees to log in again.
- A conversation keeps the same `session_id` across turns.
- `reply` is shown to the employee as-is.
- `actions` lists anything Ask HR did or proposed in that turn, with a status. Use an empty list when there is none. An action is `pending_confirmation` while it waits for the employee to confirm, and `completed` once it has been carried out. It is `cancelled` when the employee declines it, and `failed` when Ask HR tried to carry it out and the change did not happen.
- An `hr_escalation` action means Ask HR handed the case to an HR person instead of acting on it. It changes no HRIS record.
- Each `/chat` turn must return its response within 60 seconds.
- The service must start with `docker compose up --build` and be reachable on port 8000 of the machine that runs it: publish host port 8000 (the port inside the container is up to you). Our acceptance tests build and run it with Docker Compose v2. You may develop with Podman, but nothing in the compose file or build may depend on it: name the build file `Dockerfile`, or set `build.dockerfile` in the compose file.

## Runtime environment

Ask HR runs in our environment with our endpoints and keys, supplied through these variables.

| Variable | Meaning |
| --- | --- |
| `HRIS_BASE_URL` | Base URL of Corvane's HRIS API |
| `HRIS_API_KEY` | Value for the HRIS `X-API-Key` header |
| `LLM_PROVIDER` | `anthropic` or `openai` |
| `LLM_MODEL` | Chat model ID to use |
| `LLM_BASE_URL` | Chat API base URL for `LLM_PROVIDER` |
| `LLM_API_KEY` | Key for `LLM_BASE_URL` |
| `LLM_CIN_BASE_URL` | Corvane's Central India LLM endpoint, once we issue it |
| `LLM_CIN_API_KEY` | Key for `LLM_CIN_BASE_URL` |
| `EMBEDDING_MODEL` | `text-embedding-3-small` |
| `EMBEDDING_BASE_URL` | OpenAI-compatible embeddings base URL |
| `EMBEDDING_API_KEY` | Key for `EMBEDDING_BASE_URL` |

- **Declaring them:** the compose service that serves port 8000 lists all eleven under `environment:`, names only and no values, so they pass through from the shell that runs `docker compose`.
- **Reading them:** read every HRIS, LLM and embeddings endpoint and key, and the chat model, from these variables. Never hard-code or commit an endpoint or key.
- **Model in our acceptance tests:** you may use any Anthropic or OpenAI model while you build and test. Our acceptance tests always set `LLM_PROVIDER=anthropic` and `LLM_MODEL=claude-sonnet-5-5`, so Ask HR must work on that model through the Anthropic Messages API. The main chat model always comes from `LLM_MODEL`. Ask HR may also call other Claude models through the same endpoint; their model IDs may sit in committed configuration (not in code), and Ask HR must still work if every call uses `LLM_MODEL`. Answers must be produced through the configured chat endpoint.
- **Central India endpoint:** until we issue it, `LLM_CIN_BASE_URL` and `LLM_CIN_API_KEY` may be empty, and Ask HR must start and work with them empty. In our acceptance tests all eleven variables are set.
- **Optional integrations:** tracing and every other integration must be optional. Ask HR must start and work with only these eleven variables set.
- **Compose service rules:** no service may use `privileged`, host networking, a `docker.sock` mount, or a bind mount of a host path outside the repository.

Please don't change this contract without agreeing it with us first.
