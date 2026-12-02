# Evidence

| File | What it is | How to regenerate |
| --- | --- | --- |
| `tracing-snapshot.md` | End-to-end requests, latency, token usage, errors and sample traces (no PII) | `python evals/run_evals.py` then `python evidence/make_snapshot.py evals/reports/traces.jsonl` |
| `../evals/reports/latest.md` | Latest evaluation report | `python evals/run_evals.py` |
| `notebooklm/` | Source document and 5-minute demo script for the NotebookLM demo (submission requirement) | Edit by hand; see `notebooklm/02-demo-script.md` |

Before the readout, regenerate both with the **real** model (`LLM_MODEL=claude-sonnet-5-5`). A snapshot made with `--fake-llm` only proves the plumbing.
Add screenshots and readout slides here.
