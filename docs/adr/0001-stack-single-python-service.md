# ADR-0001: One Python/FastAPI service, plus an HRIS mock for local development

- Status: Accepted (2026-12-02)

## Context
Corvane's delivery team will run and change the system after handover. The contract needs one HTTP endpoint, `docker compose up --build`, and configuration only through 11 environment variables.

## Decision
- Build one Python 3.11 FastAPI service (`app/`) with a few small dependencies: fastapi, uvicorn, httpx, pyyaml and pypdf. LLM calls go straight to the HTTP APIs through httpx, with no LLM framework.
- Add a separate `hris-mock` service, built from `client/hris-data/employees.json`, for local development only.
- Keep sessions in memory. Ask HR runs as a single worker.

## Consequences
+ A small codebase that can be read in an hour, with no framework layers to learn.
+ The service can also run without Docker (`uvicorn app.main:app`) for fast local development.
− Sessions are lost on restart, and the service doesn't scale horizontally without a shared store (Redis). This is documented as a known limitation in the runbook.
