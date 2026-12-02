"""Ask HR HTTP service: POST /chat (contract/openapi.yaml) and GET /health."""
import asyncio
import logging
import os
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from .config import ROOT, load_settings
from .escalation import EscalationQueue
from .hris import HRISClient
from .langsmith import LangSmithExporter
from .llm import LLMClient
from .orchestrator import Orchestrator
from .policies import PolicyIndex
from .sessions import SessionStore
from .tracing import Trace

logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"), format="%(asctime)s %(name)s %(levelname)s %(message)s")
log = logging.getLogger("askhr")


class ChatRequest(BaseModel):
    employee_id: str
    session_id: str
    message: str


class Action(BaseModel):
    type: str
    status: str


class ChatResponse(BaseModel):
    reply: str
    actions: list[Action]


state: dict = {}


def build(settings=None, http: httpx.AsyncClient | None = None) -> Orchestrator:
    settings = settings or load_settings()
    cfg = settings.app
    http = http or httpx.AsyncClient()
    pol = cfg.get("policies", {})
    policies = PolicyIndex(ROOT / pol.get("directory", "client/policies"), pol.get("excluded_documents", []),
                           pol.get("holiday_sources", {}), int(pol.get("top_k", 6)))
    store_file = cfg.get("session_store_file")
    sessions = SessionStore(int(cfg.get("session_ttl_minutes", 120)),
                            (ROOT / store_file) if store_file else None, int(cfg.get("idempotency_hours", 24)))
    orch = Orchestrator(settings, ROOT, HRISClient(settings, http), LLMClient(settings, http), policies,
                        sessions, EscalationQueue(cfg.get("escalation", {}), ROOT))
    tcfg = cfg.get("tracing", {})
    state.update(orch=orch, settings=settings, http=http,
                 trace_file=str(ROOT / tcfg.get("file", "logs/traces.jsonl")),
                 deadline=float(cfg.get("turn_deadline_seconds", 50)),
                 pricing=cfg.get("pricing_usd_per_mtok"),
                 langsmith=LangSmithExporter(tcfg.get("langsmith_default_project", "ask-hr"), http),
                 ready_cache={"at": 0.0, "result": None})
    log.info("Ask HR started: %d policy sections, provider=%s, model=%s, cin=%s, recovered_sessions=%d, langsmith=%s",
             len(policies.sections), settings.llm_provider, settings.llm_model or "(unset)", settings.cin_enabled,
             sessions.recovered, state["langsmith"].enabled)
    return orch


@asynccontextmanager
async def lifespan(app: FastAPI):
    if "orch" not in state:
        build()
    yield
    await state["http"].aclose()


app = FastAPI(title="Ask HR", version="1.0.0", lifespan=lifespan)


@app.exception_handler(RequestValidationError)
async def bad_request(request: Request, exc: RequestValidationError):
    return JSONResponse(status_code=422, content={"detail": "employee_id, session_id and message are required strings"})


@app.get("/health")
async def health():
    """Liveness: the process is up and serving. Cheap; used by the Docker healthcheck."""
    s = state["settings"]
    orch = state["orch"]
    return {"status": "ok", "policy_sections": len(orch.policies.sections),
            "llm_configured": bool(s.llm_model and s.llm_api_key), "hris_configured": bool(s.hris_base_url),
            "cin_enabled": s.cin_enabled, "sessions": len(orch.sessions),
            "circuits": {"hris": orch.hris.breaker.snapshot(),
                         **{f"llm_{k}": b.snapshot() for k, b in orch.llm.breakers.items()}},
            "langsmith": state["langsmith"].enabled}


@app.get("/ready")
async def ready():
    """Readiness: can Ask HR serve employees right now? 200 when ready, 503 otherwise.
    Checks policies are loaded, the LLM is configured, the HRIS answers and accepts our key, and no circuit
    is open. The HRIS probe is cached for 10 s so the probe itself doesn't load the HRIS."""
    import time as _t
    s = state["settings"]
    orch = state["orch"]
    cache = state["ready_cache"]
    if _t.monotonic() - cache["at"] > 10 or cache["result"] is None:
        cache["result"] = await orch.hris.ping()
        cache["at"] = _t.monotonic()
    hris_ok, hris_detail = cache["result"]
    checks = {
        "policies_loaded": len(orch.policies.sections) > 0,
        "llm_configured": bool(s.llm_model and s.llm_api_key and s.llm_base_url),
        "hris_reachable": hris_ok,
        "hris_circuit_closed": orch.hris.breaker.state != "open",
        "llm_circuit_closed": orch.llm.breakers["default"].state != "open",
    }
    ok = all(checks.values())
    return JSONResponse(status_code=200 if ok else 503,
                        content={"ready": ok, "checks": checks, "hris_detail": hris_detail})


@app.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequest):
    orch: Orchestrator = state["orch"]
    trace = Trace(req.employee_id, req.session_id)
    try:
        result = await asyncio.wait_for(orch.handle(req.employee_id, req.session_id, req.message, trace),
                                        timeout=state["deadline"])
    except asyncio.TimeoutError:
        trace.error("turn_deadline")
        result = {"reply": "Sorry, this is taking longer than it should. Please try again in a moment. "
                           "If you were confirming a change, please check whether it went through before retrying.",
                  "actions": []}
    except Exception as e:  # never return a 500 to the portal
        log.exception("unhandled error")
        trace.error(f"unhandled_{type(e).__name__}")
        result = {"reply": "Sorry, something went wrong on my side. Please try again, or contact the People Team.",
                  "actions": []}
    rec = trace.finish(state["trace_file"], state.get("pricing"))
    state["langsmith"].export(rec)
    return result
