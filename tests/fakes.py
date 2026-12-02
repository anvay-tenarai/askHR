"""Offline test doubles: a fake LLM endpoint and the HRIS mock, wired through httpx transports."""
import json
import re

import httpx

from app.orchestrator import Orchestrator


class FakeLLM:
    """Mimics the Anthropic Messages API. Records every request body so tests can assert on PII."""

    def __init__(self):
        self.calls: list[dict] = []
        self.fail_with: int | None = None      # e.g. 529 or 500 to simulate outages
        self.timeout = False
        self.answer_override: str | None = None
        self.router_override: dict | None = None

    def __call__(self, request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        self.calls.append({"url": str(request.url), "body": body, "headers": dict(request.headers)})
        if self.timeout:
            raise httpx.ReadTimeout("fake timeout", request=request)
        if self.fail_with:
            return httpx.Response(self.fail_with, json={"type": "error", "error": {"type": "overloaded_error"}})
        user = body["messages"][0]["content"]
        if "<message>" in user:  # router
            msg = re.search(r"<message>(.*)</message>", user, re.S).group(1)
            data = self.router_override or Orchestrator._rule_route(msg)
            if re.search(r"\b(apply|book|request|take)\b", msg.lower()):
                data = {"intent": "leave_request"}
            if re.search(r"weather|python|football", msg.lower()):
                data = {"intent": "out_of_scope"}
            text = json.dumps(data)
        else:  # answer
            if self.answer_override is not None:
                text = self.answer_override
            else:
                m = re.search(r'<section cite="([^"]+)"[^>]*>\n([^\n]*)\n([^\n]*)', user)
                text = f"{m.group(3)[:200]}\nSource: {m.group(1)}" if m else "NO_ANSWER"
        return httpx.Response(200, json={"content": [{"type": "text", "text": text}],
                                         "usage": {"input_tokens": len(user) // 4, "output_tokens": len(text) // 4}})


def make_transport(fake_llm: FakeLLM, hris_app):
    hris = httpx.ASGITransport(app=hris_app)

    class Router(httpx.AsyncBaseTransport):
        async def handle_async_request(self, request):
            if request.url.host == "hris.test":
                return await hris.handle_async_request(request)
            return fake_llm(request)

    return Router()
