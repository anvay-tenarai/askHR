# Ask HR — FDE Capstone (Batch 1)

## Ask HR: quick start

Ask HR is a Python/FastAPI service (`app/`) with a local HRIS stand-in (`hris_mock/`). Start here:

| I want to… | Read / run |
| --- | --- |
| Understand the product | `docs/requirements/prd.md`, `docs/architecture/architecture.md`, `docs/adr/` |
| Run it with Docker | `cp .env.example .env` (set `HRIS_BASE_URL=http://hris-mock:8080`, any `HRIS_API_KEY`, your `LLM_API_KEY`), then `docker compose up --build` |
| Run it without Docker | `docs/runbook.md` §1 |
| Run tests (offline, no keys) | `pip install -r requirements-dev.txt && python -m pytest` |
| Run evals (real LLM) | `python evals/run_evals.py` (see `evals/README.md`) |
| Operate or change it | `docs/runbook.md` |
| See what's built and tested | `docs/backlog/backlog.md`, `docs/traceability.md` |
| Check health / readiness | `GET /health` (liveness), `GET /ready` (readiness, 503 when a dependency is down) |
| Make the demo | `evidence/notebooklm/` |

---

You are the Forward Deployed Engineer for Corvane Industries. Your job is to discover what the client needs, specify it, build **Ask HR**, support the client through UAT, and hand it over. Read the participant problem statement, [`FDE Capstone Batch 1 - Participant Problem Statement.md`](<FDE Capstone Batch 1 - Participant Problem Statement.md>), before you start.

## Getting started

1. Read everything in [`client/`](client/): the brief, the integration contract, the HRIS API reference, the synthetic HRIS data and the HR policy documents.
2. Copy the environment file and add your own keys:
   ```bash
   cp .env.example .env
   ```
3. Corvane's HRIS isn't available to you during the week. Build your integration from [`client/hris-api.md`](client/hris-api.md) and [`client/hris-openapi.yaml`](client/hris-openapi.yaml), using the data in [`client/hris-data/`](client/hris-data/) to stand in for it locally. When your submission is run, your system is connected to Corvane's HRIS test service through `HRIS_BASE_URL` and `HRIS_API_KEY`.
4. Build your system. Whatever language, framework and architecture you choose, it must:
   - start with `docker compose up --build` from the repository root (add a `Dockerfile` at the root, or change the `app` service in `docker-compose.yml`). You can use Docker or Podman (`podman compose up --build`) on your machine, but your submission is built and run with Docker Compose, so keep the compose file and build free of anything Podman-only, and name your build file `Dockerfile`, not `Containerfile`;
   - serve the `/chat` endpoint defined in [`contract/openapi.yaml`](contract/openapi.yaml) on port 8000;
   - follow the runtime rules in [`client/integration-contract.md`](client/integration-contract.md).
5. Check the contract at any time with the public smoke tests. With your system running:
   ```bash
   python contract/smoke_test.py
   ```
   The compose checks (`python contract/smoke_test.py --static`) also run in CI on every push.
6. See [`SUBMISSION.md`](SUBMISSION.md) for what you must deliver and where each item lives.

## Repository layout

| Path | Contents |
| --- | --- |
| `client/` | Material from Corvane: brief, integration contract, HRIS API reference and synthetic data, policies. Treat it as read-only reference. |
| `contract/` | The `/chat` integration contract and public smoke tests. |
| `docs/` | Your requirements, architecture, decision records, backlog and other delivery documents. |
| `evals/` | Your evaluation harness and its latest report. |
| `evidence/` | Tracing snapshots, screenshots and other evidence for your readout. |

Everything else (application code, tests, configuration, agent setup) is yours to organize.

## Rules

- **Submission:** your submission is the latest commit on the default branch at code freeze, Day 5 at 18:00.
- **Commit throughout,** not only at the end. Your git history is part of the evaluation.
- **Never force-push or rewrite history** on the default branch.
- **Never commit secrets.** `.env` is ignored by git; keep keys there. A secret scan runs on every push.
- **Keep the integration contract.** Corvane's intranet portal depends on it, and so do the client's acceptance tests.
- **Client communication** goes through your customer channel, not through this repository.
- **AI tools** of any kind are allowed. The work and the decisions must be your own.
