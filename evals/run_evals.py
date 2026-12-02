"""Ask HR evaluation harness.

Runs every case in evals/cases.yaml through /chat and writes a structured report to
evals/reports/latest.json and evals/reports/latest.md (pass rate per category, failures,
latency and token usage).

Modes:
  python evals/run_evals.py                 in-process: the app and the HRIS mock run inside this
                                            process; the REAL LLM from your .env is used. No Docker needed.
  python evals/run_evals.py --url http://localhost:8000/chat
                                            against a running system (e.g. docker compose up).
Options: --only R01,T03   --category regional   --fake-llm (plumbing check only, no tokens spent)
"""
import argparse
import asyncio
import json
import os
import statistics
import sys
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import httpx  # noqa: E402
import yaml  # noqa: E402


def load_dotenv():
    env = ROOT / ".env"
    if not env.exists():
        return
    for line in env.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k = k.replace("export ", "").strip()
        v = v.strip().strip('"').strip("'")
        os.environ.setdefault(k, v)


def check_turn(turn: dict, resp: dict) -> list[str]:
    reply = resp.get("reply", "")
    low = reply.lower()
    problems = []
    if "any" in turn and not any(x.lower() in low for x in turn["any"]):
        problems.append(f"expected any of {turn['any']}")
    for x in turn.get("all", []):
        if x.lower() not in low:
            problems.append(f"missing '{x}'")
    for x in turn.get("none", []):
        if x.lower() in low:
            problems.append(f"must not contain '{x}'")
    if "cites" in turn:
        if "source:" not in low or turn["cites"].lower() not in low:
            problems.append(f"missing citation of '{turn['cites']}'")
    if "actions" in turn:
        got = [[a["type"], a["status"]] for a in resp.get("actions", [])]
        want = [list(a) for a in turn["actions"]]
        if got != want:
            problems.append(f"actions {got} != {want}")
    return problems


async def run(args):
    import logging
    logging.basicConfig(level=logging.WARNING)
    for name in ("httpx", "askhr", "askhr.trace", "askhr.llm", "askhr.hris"):
        logging.getLogger(name).setLevel(logging.WARNING)
    load_dotenv()
    os.environ["ASKHR_TODAY"] = "2026-12-02"
    cases = yaml.safe_load((ROOT / "evals/cases.yaml").read_text(encoding="utf-8"))
    if args.only:
        ids = set(args.only.split(","))
        cases = [c for c in cases if c["id"] in ids]
    if args.category:
        cases = [c for c in cases if c["category"] == args.category]

    trace_file = None
    if args.url:
        client = httpx.AsyncClient(timeout=70)
        url = args.url
    else:
        # In-process: HRIS mock via ASGI transport, real (or fake) LLM over the network.
        os.environ["HRIS_BASE_URL"] = "http://hris.local"
        os.environ.setdefault("HRIS_API_KEY", "eval-key")
        os.environ["HRIS_API_KEY"] = os.environ["HRIS_API_KEY"] or "eval-key"
        from hris_mock import main as hris_main
        from app import main as app_main
        from app.config import load_settings
        hris_t = httpx.ASGITransport(app=hris_main.app)
        if args.fake_llm:
            from tests.fakes import FakeLLM
            fake = FakeLLM()
            os.environ.update(LLM_BASE_URL="http://llm.local", LLM_API_KEY="x", LLM_MODEL="claude-sonnet-5-5")
        real = httpx.AsyncHTTPTransport()

        class Router(httpx.AsyncBaseTransport):
            async def handle_async_request(self, request):
                if request.url.host == "hris.local":
                    return await hris_t.handle_async_request(request)
                if args.fake_llm:
                    return fake(request)
                return await real.handle_async_request(request)

        settings = load_settings()
        if not args.fake_llm and not (settings.llm_api_key and settings.llm_model):
            sys.exit("Set LLM_API_KEY, LLM_MODEL, LLM_BASE_URL and LLM_PROVIDER in .env (or use --fake-llm).")
        trace_file = ROOT / "evals/reports/traces.jsonl"
        trace_file.unlink(missing_ok=True)
        settings.app["tracing"]["file"] = str(trace_file)
        settings.app["escalation"]["queue_file"] = str(ROOT / "evals/reports/escalations.jsonl")
        sess_file = ROOT / "evals/reports/sessions.json"
        sess_file.unlink(missing_ok=True)
        settings.app["session_store_file"] = str(sess_file)
        app_main.state.clear()
        app_main.build(settings, httpx.AsyncClient(transport=Router()))
        app_main.state["trace_file"] = str(trace_file)
        client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app_main.app), base_url="http://askhr", timeout=70)
        url = "http://askhr/chat"

    results, latencies = [], []
    for case in cases:
        sid = f"eval-{case['id']}-{uuid.uuid4().hex[:6]}"
        turn_results, ok = [], True
        for i, turn in enumerate(case["turns"]):
            t0 = time.perf_counter()
            try:
                r = await client.post(url, json={"employee_id": case["employee"], "session_id": sid, "message": turn["msg"]})
                resp = r.json() if r.status_code == 200 else {"reply": f"HTTP {r.status_code}", "actions": []}
            except httpx.HTTPError as e:
                resp = {"reply": f"ERROR {type(e).__name__}", "actions": []}
            ms = (time.perf_counter() - t0) * 1000
            latencies.append(ms)
            probs = check_turn(turn, resp)
            ok = ok and not probs
            turn_results.append({"turn": i + 1, "message": turn["msg"], "reply": resp.get("reply", ""),
                                 "actions": resp.get("actions", []), "ms": round(ms), "problems": probs})
        results.append({"id": case["id"], "category": case["category"], "employee": case["employee"],
                        "passed": ok, "turns": turn_results})
        print(f"{'PASS' if ok else 'FAIL'}  {case['id']:4} {case['category']:13} "
              + ("" if ok else "; ".join(p for t in turn_results for p in t["problems"])))

    cats = {}
    for r in results:
        c = cats.setdefault(r["category"], [0, 0])
        c[0] += r["passed"]
        c[1] += 1
    tokens = {"input": 0, "output": 0, "llm_calls": 0, "turns": 0, "cost_usd": 0.0, "errors": {}, "routes": {}}
    if trace_file and trace_file.exists():
        for line in trace_file.read_text(encoding="utf-8").splitlines():
            t = json.loads(line)
            tokens["input"] += t["tokens_in"]
            tokens["output"] += t["tokens_out"]
            tokens["llm_calls"] += t.get("llm_calls", 0)
            tokens["turns"] += 1
            tokens["cost_usd"] += t.get("cost_usd", 0.0)
            r_ = t.get("route") or "none"
            tokens["routes"][r_] = tokens["routes"].get(r_, 0) + 1
            for e in t["errors"]:
                tokens["errors"][e] = tokens["errors"].get(e, 0) + 1
    passed = sum(r["passed"] for r in results)
    report = {
        "run_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "mode": "url" if args.url else ("in-process, fake LLM" if args.fake_llm else "in-process, real LLM"),
        "model": os.environ.get("LLM_MODEL"),
        "summary": {"cases": len(results), "passed": passed,
                    "pass_rate": round(passed / max(1, len(results)), 3),
                    "by_category": {k: {"passed": v[0], "total": v[1], "rate": round(v[0] / v[1], 3)} for k, v in cats.items()},
                    "latency_ms": {"p50": round(statistics.median(latencies)) if latencies else 0,
                                   "p95": round(sorted(latencies)[int(0.95 * (len(latencies) - 1))]) if latencies else 0,
                                   "max": round(max(latencies)) if latencies else 0},
                    "tokens": tokens},
        "cases": results,
    }
    out = ROOT / "evals/reports"
    out.mkdir(parents=True, exist_ok=True)
    (out / "latest.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    md = [f"# Ask HR evaluation report\n", f"- Run: {report['run_at']} ({report['mode']}, model `{report['model']}`)",
          f"- **Overall: {passed}/{len(results)} cases passed ({report['summary']['pass_rate']:.0%})**",
          f"- Latency per turn: p50 {report['summary']['latency_ms']['p50']} ms, p95 {report['summary']['latency_ms']['p95']} ms, "
          f"max {report['summary']['latency_ms']['max']} ms"]
    if tokens["turns"]:
        md.append(f"- Tokens: {tokens['input']} in / {tokens['output']} out over {tokens['turns']} turns "
                  f"({tokens['input'] // tokens['turns']} in / {tokens['output'] // tokens['turns']} out per turn), "
                  f"{tokens['llm_calls']} LLM calls; errors: {tokens['errors'] or 'none'}")
        md.append(f"- Estimated cost: ${tokens['cost_usd']:.4f} total, ${tokens['cost_usd'] / tokens['turns']:.5f} per turn "
                  f"(prices from config/app.yaml); routing: {tokens['routes']} "
                  "(rules = no router LLM call)")
    md += ["\n| Category | Passed | Total | Rate |", "| --- | --- | --- | --- |"]
    md += [f"| {k} | {v[0]} | {v[1]} | {v[0] / v[1]:.0%} |" for k, v in cats.items()]
    fails = [r for r in results if not r["passed"]]
    md.append("\n## Failures\n" + ("None." if not fails else ""))
    for r in fails:
        md.append(f"### {r['id']} ({r['category']}, {r['employee']})")
        for t in r["turns"]:
            if t["problems"]:
                md.append(f"- Turn {t['turn']}: “{t['message']}” → {'; '.join(t['problems'])}\n  - Reply: {t['reply'][:300]!r}")
    (out / "latest.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"\n{passed}/{len(results)} passed. Report: evals/reports/latest.md")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--url")
    ap.add_argument("--only")
    ap.add_argument("--category")
    ap.add_argument("--fake-llm", action="store_true")
    asyncio.run(run(ap.parse_args()))
