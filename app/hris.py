"""Client for Corvane HRIS API v2 (client/hris-api.md).

Retry rules (FR-12):
- GET: retry on 504, 5xx, timeouts and connection errors.
- POST/PATCH (writes): retry only on 504 (documented as "not processed, safe to retry") and on
  connection errors before the request was sent. A read timeout on a write is NOT retried, because
  the write may have happened; it is reported as failed with a note to check with HR.
"""
import asyncio
import logging

import httpx

from .config import Settings

log = logging.getLogger("askhr.hris")


class HRISError(Exception):
    def __init__(self, code: str, status: int | None = None, message: str = ""):
        super().__init__(code)
        self.code, self.status, self.message = code, status, message


class HRISClient:
    def __init__(self, settings: Settings, http: httpx.AsyncClient | None = None):
        cfg = settings.app.get("hris", {})
        self.base = settings.hris_base_url
        self.key = settings.hris_api_key
        self.timeout = float(cfg.get("timeout_seconds", 8))
        self.retries = int(cfg.get("max_retries", 2))
        self.backoff = float(cfg.get("backoff_seconds", 0.5))
        self.http = http or httpx.AsyncClient()

    async def _call(self, method: str, path: str, trace=None, json_body=None, span_name="hris"):
        if not self.base:
            raise HRISError("hris_not_configured")
        url = f"{self.base}/api/v2{path}"
        headers = {"X-API-Key": self.key}
        write = method in ("POST", "PATCH")
        last = HRISError("hris_unavailable")
        for attempt in range(self.retries + 1):
            if attempt:
                await asyncio.sleep(self.backoff * attempt)
            ctx = trace.span(span_name, attempt=attempt) if trace else _null()
            with ctx as span:
                try:
                    r = await self.http.request(method, url, headers=headers, json=json_body,
                                                timeout=self.timeout)
                except httpx.ConnectError:
                    span["ok"], span["error"] = False, "hris_connect"
                    last = HRISError("hris_unavailable")
                    continue
                except httpx.TimeoutException:
                    span["ok"], span["error"] = False, "hris_timeout"
                    last = HRISError("hris_timeout")
                    if write:
                        last = HRISError("hris_write_unknown")
                        break
                    continue
                except httpx.HTTPError:
                    span["ok"], span["error"] = False, "hris_network"
                    last = HRISError("hris_unavailable")
                    if write:
                        break
                    continue
                span["status"] = r.status_code
                if r.status_code in (200, 201):
                    return r.json()
                try:
                    payload = r.json()
                except ValueError:
                    payload = {}
                code, msg = payload.get("error", f"http_{r.status_code}"), payload.get("message", "")
                span["ok"], span["error"] = False, code
                last = HRISError(code, r.status_code, msg)
                if r.status_code == 504 or (r.status_code >= 500 and not write):
                    continue
                break
        if trace:
            trace.error(f"hris_{last.code}")
        raise last

    async def get_profile(self, emp_id: str, trace=None) -> dict:
        return await self._call("GET", f"/employees/{emp_id}", trace, span_name="hris.profile")

    async def get_balance(self, emp_id: str, trace=None) -> dict:
        return await self._call("GET", f"/employees/{emp_id}/leave-balance", trace, span_name="hris.balance")

    async def create_leave(self, emp_id: str, type_: str, start: str, end: str, trace=None) -> dict:
        return await self._call("POST", f"/employees/{emp_id}/leave-requests", trace,
                                {"type": type_, "start": start, "end": end}, span_name="hris.leave_request")

    async def update_contact(self, emp_id: str, name: str, relationship: str, phone: str, trace=None) -> dict:
        return await self._call("PATCH", f"/employees/{emp_id}/emergency-contact", trace,
                                {"name": name, "relationship": relationship, "phone": phone},
                                span_name="hris.emergency_contact")


class _null:
    def __enter__(self):
        return {}

    def __exit__(self, *a):
        return False
