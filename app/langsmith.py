"""Optional LangSmith export of turn traces (off unless LANGSMITH_API_KEY is set).

Sends the same PII-free record as logs/traces.jsonl: one `chain` run per /chat turn with one child run
per span (`llm` runs carry token usage). No message text, names, contact details or employee IDs are
sent, only the salted employee_ref. Export is fire-and-forget with a short timeout and never affects
the reply.
"""
import asyncio
import datetime as dt
import logging
import os
import uuid

import httpx

log = logging.getLogger("askhr.langsmith")


class LangSmithExporter:
    def __init__(self, project_default: str = "ask-hr", http: httpx.AsyncClient | None = None):
        self.key = os.environ.get("LANGSMITH_API_KEY", "").strip()
        self.project = os.environ.get("LANGSMITH_PROJECT", "").strip() or project_default
        self.endpoint = (os.environ.get("LANGSMITH_ENDPOINT", "").strip() or "https://api.smith.langchain.com").rstrip("/")
        self.http = http
        self._tasks: set = set()

    @property
    def enabled(self) -> bool:
        return bool(self.key)

    def build_runs(self, rec: dict) -> list[dict]:
        end = dt.datetime.now(dt.timezone.utc)
        start = end - dt.timedelta(milliseconds=rec.get("total_ms", 0))
        root_id = str(uuid.uuid4())
        meta = {k: rec.get(k) for k in ("trace_id", "employee_ref", "session_ref", "country", "intent", "route",
                                         "llm_calls", "tokens_in", "tokens_out", "cost_usd", "errors")}
        runs = [{
            "id": root_id, "trace_id": root_id, "dotted_order": f"{start:%Y%m%dT%H%M%S%fZ}{root_id}",
            "name": "ask-hr.chat", "run_type": "chain", "session_name": self.project,
            "start_time": start.isoformat(), "end_time": end.isoformat(),
            "inputs": {"intent": rec.get("intent"), "country": rec.get("country")},
            "outputs": {"actions": rec.get("actions", [])},
            "error": ", ".join(rec.get("errors") or []) or None,
            "extra": {"metadata": meta}, "tags": ["ask-hr"],
        }]
        t = start
        for sp in rec.get("spans", []):
            sid = str(uuid.uuid4())
            s_end = t + dt.timedelta(milliseconds=sp.get("ms", 0))
            is_llm = sp["name"].startswith("llm.")
            run = {
                "id": sid, "trace_id": root_id, "parent_run_id": root_id,
                "dotted_order": f"{runs[0]['dotted_order']}.{t:%Y%m%dT%H%M%S%fZ}{sid}",
                "name": sp["name"], "run_type": "llm" if is_llm else "tool", "session_name": self.project,
                "start_time": t.isoformat(), "end_time": s_end.isoformat(),
                "inputs": {k: sp[k] for k in ("model", "route", "attempt", "n") if k in sp},
                "outputs": {}, "error": sp.get("error") if not sp.get("ok", True) else None,
                "extra": {"metadata": {"status": sp.get("status")}},
            }
            if is_llm:
                run["outputs"]["usage_metadata"] = {
                    "input_tokens": sp.get("tokens_in", 0), "output_tokens": sp.get("tokens_out", 0),
                    "total_tokens": sp.get("tokens_in", 0) + sp.get("tokens_out", 0)}
                run["extra"]["metadata"]["ls_model_name"] = sp.get("model")
            runs.append(run)
            t = s_end
        return runs

    async def _post(self, runs: list[dict]):
        try:
            client = self.http or httpx.AsyncClient()
            await client.post(f"{self.endpoint}/runs/batch", json={"post": runs},
                              headers={"x-api-key": self.key}, timeout=5)
        except Exception:   # never let tracing break a turn
            log.warning("langsmith export failed")

    def export(self, rec: dict):
        if not self.enabled:
            return
        task = asyncio.ensure_future(self._post(self.build_runs(rec)))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
