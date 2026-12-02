"""Local stand-in for Corvane's HRIS v2 API (development and tests only).

Implements the four endpoints in client/hris-api.md over client/hris-data/employees.json,
with the same error shapes (400/401/404/422/504). State is in memory and resets on restart.

Env:
  HRIS_API_KEY        key the mock accepts in X-API-Key (if empty, any key is accepted)
  HRIS_DATA_FILE      path to employees.json (default: client/hris-data/employees.json)
  MOCK_FAIL_MODE      optional fault injection for testing: "504" (always 504),
                      "504-once" (first call per path returns 504), "slow" (sleep 10 s)
"""
import asyncio
import copy
import datetime as dt
import json
import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

ROOT = Path(__file__).resolve().parent.parent
DATA_FILE = Path(os.environ.get("HRIS_DATA_FILE") or ROOT / "client/hris-data/employees.json")

app = FastAPI(title="Corvane HRIS mock (v2)")
_db: dict = {}
_leave_requests: dict = {}
_counter = {"lr": 0}
_seen_paths: set = set()


def _load() -> None:
    raw = json.loads(DATA_FILE.read_text(encoding="utf-8"))["employees"]
    _db.clear()
    for e in raw:
        _db[e["profile"]["id"]] = copy.deepcopy(e)


_load()


def err(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(status_code=status, content={"error": code, "message": message})


@app.middleware("http")
async def guard(request: Request, call_next):
    if request.url.path == "/health":
        return await call_next(request)
    expected = os.environ.get("HRIS_API_KEY", "")
    if expected and request.headers.get("x-api-key") != expected:
        return err(401, "unauthorized", "Missing or invalid X-API-Key")
    mode = os.environ.get("MOCK_FAIL_MODE", "")
    if mode == "504":
        return err(504, "upstream_timeout", "The upstream payroll system did not respond in time")
    if mode == "504-once":
        key = f"{request.method} {request.url.path}"
        if key not in _seen_paths:
            _seen_paths.add(key)
            return err(504, "upstream_timeout", "The upstream payroll system did not respond in time")
    if mode == "slow":
        await asyncio.sleep(10)
    return await call_next(request)


@app.get("/health")
def health():
    return {"status": "ok", "employees": len(_db)}


def _emp(emp_id: str):
    return _db.get(emp_id)


@app.get("/api/v2/employees/{emp_id}")
def get_employee(emp_id: str):
    e = _emp(emp_id)
    if not e:
        return err(404, "not_found", f"Employee {emp_id} not found")
    return e["profile"]


@app.get("/api/v2/employees/{emp_id}/leave-balance")
def get_balance(emp_id: str):
    e = _emp(emp_id)
    if not e:
        return err(404, "not_found", f"Employee {emp_id} not found")
    return e["leave_balance"]


async def _json_body(request: Request):
    try:
        body = await request.json()
    except Exception:
        return None, err(400, "bad_request", "Request body must be a JSON object")
    if not isinstance(body, dict):
        return None, err(400, "bad_request", "Request body must be a JSON object")
    return body, None


def _validate(body: dict, fields: list[str], date_fields=()) -> JSONResponse | None:
    for f in fields:
        if f not in body:
            return err(422, "validation_failed", f"Field '{f}' is required")
        if not isinstance(body[f], str):
            return err(422, "validation_failed", f"Field '{f}' must be a string")
        if not body[f].strip():
            return err(422, "validation_failed", f"Field '{f}' must not be empty")
    parsed = {}
    for f in date_fields:
        try:
            parsed[f] = dt.date.fromisoformat(body[f])
            if len(body[f]) != 10:
                raise ValueError
        except ValueError:
            return err(422, "validation_failed", f"Field '{f}' must be a date (YYYY-MM-DD)")
    if date_fields and parsed["end"] < parsed["start"]:
        return err(422, "validation_failed", "Field 'end' must not be before 'start'")
    return None


@app.post("/api/v2/employees/{emp_id}/leave-requests")
async def create_leave(emp_id: str, request: Request):
    e = _emp(emp_id)
    if not e:
        return err(404, "not_found", f"Employee {emp_id} not found")
    body, bad = await _json_body(request)
    if bad:
        return bad
    bad = _validate(body, ["type", "start", "end"], date_fields=("start", "end"))
    if bad:
        return bad
    _counter["lr"] += 1
    rec = {"id": f"LR-{_counter['lr']}", "type": body["type"], "start": body["start"],
           "end": body["end"], "status": "submitted"}
    _leave_requests.setdefault(emp_id, []).append(rec)
    return JSONResponse(status_code=201, content=rec)


@app.patch("/api/v2/employees/{emp_id}/emergency-contact")
async def update_contact(emp_id: str, request: Request):
    e = _emp(emp_id)
    if not e:
        return err(404, "not_found", f"Employee {emp_id} not found")
    body, bad = await _json_body(request)
    if bad:
        return bad
    bad = _validate(body, ["name", "relationship", "phone"])
    if bad:
        return bad
    contact = {k: body[k] for k in ("name", "relationship", "phone")}
    e["profile"]["emergency_contact"] = contact
    return contact


# Test helper (mock only): inspect writes made during a test run.
@app.get("/_mock/leave-requests/{emp_id}")
def list_requests(emp_id: str):
    return _leave_requests.get(emp_id, [])
