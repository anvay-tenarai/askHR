"""Chat-model client for the Anthropic Messages API and OpenAI-compatible chat completions.

- Endpoint, key and model come from the contract env vars (ADR-0005).
- Central India endpoint is used for configured countries when LLM_CIN_* are both set.
- Timeouts, one bounded retry on 429/5xx/529/network errors, token accounting into the trace.
- Callers must only pass text that has already been redacted (see guardrails.redact).
"""
import asyncio
import logging

import httpx

from .config import Settings

log = logging.getLogger("askhr.llm")
RETRYABLE = {408, 409, 429, 500, 502, 503, 504, 529}


class LLMError(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


class LLMClient:
    def __init__(self, settings: Settings, http: httpx.AsyncClient | None = None):
        self.s = settings
        cfg = settings.app.get("llm", {})
        self.timeout = float(cfg.get("timeout_seconds", 20))
        self.max_retries = int(cfg.get("max_retries", 1))
        self.version = cfg.get("anthropic_version", "2023-06-01")
        self.cin_countries = set(cfg.get("cin_countries") or [])
        self.router_model = cfg.get("router_model") or None
        self.http = http or httpx.AsyncClient()

    def _endpoint(self, country: str | None) -> tuple[str, str, str]:
        if self.s.cin_enabled and country in self.cin_countries:
            return self.s.llm_cin_base_url, self.s.llm_cin_api_key, "cin"
        return self.s.llm_base_url, self.s.llm_api_key, "default"

    async def complete(self, system: str, user: str, *, max_tokens: int, trace=None,
                       country: str | None = None, purpose: str = "answer",
                       model: str | None = None) -> str:
        """Return the model's text. Raises LLMError on failure."""
        model = model or self.s.llm_model
        if not model or not self.s.llm_base_url and not self.s.cin_enabled:
            raise LLMError("llm_not_configured")
        base, key, route = self._endpoint(country)
        provider = self.s.llm_provider
        if provider == "openai":
            url = base.rstrip("/") + "/chat/completions"
            headers = {"Authorization": f"Bearer {key}", "content-type": "application/json"}
            body = {"model": model, "max_completion_tokens": max_tokens,
                    "messages": [{"role": "system", "content": system},
                                 {"role": "user", "content": user}]}
        else:
            b = base.rstrip("/")
            url = (b if b.endswith("/v1") else b + "/v1") + "/messages"
            headers = {"x-api-key": key, "anthropic-version": self.version,
                       "content-type": "application/json"}
            body = {"model": model, "max_tokens": max_tokens, "system": system,
                    "messages": [{"role": "user", "content": user}]}

        last = "llm_error"
        for attempt in range(self.max_retries + 1):
            ctx = trace.span(f"llm.{purpose}", model=model, route=route, attempt=attempt) if trace else _null()
            try:
                with ctx as span:
                    try:
                        r = await self.http.post(url, headers=headers, json=body, timeout=self.timeout)
                    except httpx.TimeoutException:
                        last = "llm_timeout"
                        span["ok"] = False
                        span["error"] = last
                        continue
                    except httpx.HTTPError:
                        last = "llm_network"
                        span["ok"] = False
                        span["error"] = last
                        continue
                    if r.status_code != 200:
                        last = f"llm_http_{r.status_code}"
                        span["ok"] = False
                        span["error"] = last
                        if r.status_code in RETRYABLE:
                            continue
                        raise LLMError(last)
                    data = r.json()
                    if provider == "openai":
                        text = data["choices"][0]["message"].get("content") or ""
                        usage = data.get("usage", {})
                        tin, tout = usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0)
                    else:
                        text = "".join(c.get("text", "") for c in data.get("content", [])
                                       if c.get("type") == "text")
                        usage = data.get("usage", {})
                        tin, tout = usage.get("input_tokens", 0), usage.get("output_tokens", 0)
                    span["tokens_in"], span["tokens_out"] = tin, tout
                    if trace:
                        trace.add_tokens(tin, tout, model)
                    return text.strip()
            finally:
                pass
            if attempt < self.max_retries:
                await asyncio.sleep(0.5 * (attempt + 1))
        if trace:
            trace.error(last)
        raise LLMError(last)


class _null:
    def __enter__(self):
        return {}

    def __exit__(self, *a):
        return False
