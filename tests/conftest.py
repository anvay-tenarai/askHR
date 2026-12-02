import os

import httpx
import pytest
from fastapi.testclient import TestClient

os.environ.update({
    "HRIS_BASE_URL": "http://hris.test", "HRIS_API_KEY": "test-key", "LLM_PROVIDER": "anthropic",
    "LLM_MODEL": "claude-sonnet-5-5", "LLM_BASE_URL": "http://llm.test", "LLM_API_KEY": "test-llm-key",
    "LLM_CIN_BASE_URL": "", "LLM_CIN_API_KEY": "", "EMBEDDING_MODEL": "text-embedding-3-small",
    "EMBEDDING_BASE_URL": "", "EMBEDDING_API_KEY": "", "ASKHR_TODAY": "2026-12-02",
    "MOCK_FAIL_MODE": "",
})

from app import main  # noqa: E402
from app.config import load_settings  # noqa: E402
from hris_mock import main as hris_main  # noqa: E402
from tests.fakes import FakeLLM, make_transport  # noqa: E402


@pytest.fixture
def env(tmp_path):
    hris_main._load()
    hris_main._seen_paths.clear()
    hris_main._leave_requests.clear()
    os.environ["MOCK_FAIL_MODE"] = ""
    fake = FakeLLM()
    settings = load_settings()
    settings.app["escalation"]["queue_file"] = str(tmp_path / "esc.jsonl")
    settings.app["tracing"]["file"] = str(tmp_path / "traces.jsonl")
    settings.app["hris"]["backoff_seconds"] = 0
    settings.app["session_store_file"] = str(tmp_path / "sessions.json")
    settings.app["llm"]["max_retries"] = 1
    http = httpx.AsyncClient(transport=make_transport(fake, hris_main.app))
    main.state.clear()
    main.build(settings, http)
    main.state["trace_file"] = str(tmp_path / "traces.jsonl")
    client = TestClient(main.app)

    class Env:
        pass

    e = Env()
    e.client, e.llm, e.tmp = client, fake, tmp_path
    e.hris = hris_main

    def chat(msg, emp="E-1007", sid="s1"):
        r = client.post("/chat", json={"employee_id": emp, "session_id": sid, "message": msg})
        assert r.status_code == 200, r.text
        return r.json()

    e.chat = chat
    yield e
    os.environ["MOCK_FAIL_MODE"] = ""
