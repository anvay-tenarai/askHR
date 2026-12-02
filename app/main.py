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
    orch = Orchestrator(settings, ROOT, HRISClient(settings, http), LLMClient(settings, http), policies,
                        SessionStore(int(cfg.get("session_ttl_minutes", 120))),
                        EscalationQueue(cfg.get("escalation", {}), ROOT))
    state.update(orch=orch, settings=settings, http=http,
                 trace_file=str(ROOT / cfg.get("tracing", {}).get("file", "logs/traces.jsonl")),
                 deadline=float(cfg.get("turn_deadline_seconds", 50)))
    log.info("Ask HR ready: %d policy sections, provider=%s, model=%s, cin=%s",
             len(policies.sections), settings.llm_provider, settings.llm_model or "(unset)", settings.cin_enabled)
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
    s = state["settings"]
    return {"status": "ok", "policy_sections": len(state["orch"].policies.sections),
            "llm_configured": bool(s.llm_model and s.llm_api_key), "hris_configured": bool(s.hris_base_url),
            "cin_enabled": s.cin_enabled, "sessions": len(state["orch"].sessions)}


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
    trace.finish(state["trace_file"])
    return result
