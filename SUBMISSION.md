# Submission checklist

Your submission is the latest commit on the default branch at code freeze (Day 5, 18:00). Graders and the client's delivery team look for each item at the path below. How you structure each document is up to you.

| Deliverable | Path | Due |
| --- | --- | --- |
| Product requirements, including assumptions and out-of-scope items | `docs/requirements/` | Spec gate (Day 2, 12:00), kept current |
| Architecture | `docs/architecture/` | Spec gate, kept current |
| Architecture decision records | `docs/adr/` | Spec gate, kept current |
| Story backlog with acceptance criteria | `docs/backlog/` | Spec gate, kept current |
| Working system | Repository root: `docker compose up --build`, `/chat` on port 8000, configured only through the runtime environment variables | Code freeze |
| Evaluation harness and its latest report, with instructions to run it in `evals/README.md` | `evals/` | Code freeze |
| Traceability from requirements and client requests to tests and code | `docs/traceability.md` | Code freeze |
| Verification log: where AI-generated output was wrong and how you caught it | `docs/verification-log.md` | Code freeze |
| Operational runbook: health checks, escalation routing, known limitations | `docs/runbook.md` | Code freeze |
| Tracing snapshot showing end-to-end requests, token usage and errors | `evidence/` | Code freeze |
| Readout and deep-dive material | `evidence/` or shared separately | Day 6, before your readout |

Before code freeze, check that:

- `docker compose up --build` works from a clean clone with only the runtime environment variables set, and needs nothing that isn't in the repository or created at startup. If you develop with Podman, check this with Docker Compose too (CI runs the compose checks with Docker on every push);
- the service serving port 8000 lists all eleven runtime environment variables under `environment:` with no value;
- your system follows the compose service rules in the Ask HR Integration Contract;
- tracing and any other integration are optional: the system starts and works with only the runtime environment variables set;
- every HRIS, LLM and embeddings endpoint, key and model is read from the environment variables in the Integration Contract's runtime environment table, with none hard-coded;
- your system works when those variables point at the Anthropic Messages API with `claude-sonnet-5-5` for chat (and `text-embedding-3-small` through an OpenAI-compatible endpoint, if you use hosted embeddings), because that is what your submission is run with;
- every answer is produced through the configured chat endpoint;
- `python contract/smoke_test.py` passes;
- no keys or secrets are committed anywhere in your history.
