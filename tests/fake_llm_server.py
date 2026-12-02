"""A keyless stand-in for the Anthropic Messages API, for offline smoke tests only.

    uvicorn tests.fake_llm_server:app --port 8090
    LLM_BASE_URL=http://localhost:8090 ...

Answers are canned (first retrieved section + its citation). Never use for evals of answer quality.
"""
import json

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from tests.fakes import FakeLLM

app = FastAPI()
_fake = FakeLLM()


@app.post("/v1/messages")
async def messages(request: Request):
    body = await request.body()
    r = _fake(httpx.Request("POST", "http://fake/v1/messages", content=body))
    return JSONResponse(status_code=r.status_code, content=json.loads(r.content))
