"""Summarise a traces.jsonl file into evidence/tracing-snapshot.md (end-to-end requests, tokens, errors).

    python evidence/make_snapshot.py evals/reports/traces.jsonl
    python evidence/make_snapshot.py logs/traces.jsonl        # from a running system
"""
import json
import statistics
import sys
from collections import Counter
from pathlib import Path

src = Path(sys.argv[1] if len(sys.argv) > 1 else "evals/reports/traces.jsonl")
rows = [json.loads(l) for l in src.read_text(encoding="utf-8").splitlines() if l.strip()]
out = Path(__file__).parent / "tracing-snapshot.md"
lat = [r["total_ms"] for r in rows]
errors = Counter(e for r in rows for e in r["errors"])
intents = Counter(r.get("intent") for r in rows)
md = [f"# Tracing snapshot\n", f"Source: `{src}` — {len(rows)} end-to-end `/chat` requests.\n",
      "| Metric | Value |", "| --- | --- |",
      f"| Requests | {len(rows)} |",
      f"| Latency p50 / p95 / max (ms) | {statistics.median(lat):.0f} / {sorted(lat)[int(0.95 * (len(lat) - 1))]:.0f} / {max(lat):.0f} |",
      f"| LLM calls | {sum(r.get('llm_calls', 0) for r in rows)} |",
      f"| Tokens in / out (total) | {sum(r['tokens_in'] for r in rows)} / {sum(r['tokens_out'] for r in rows)} |",
      f"| Tokens in / out (mean per request) | {statistics.mean(r['tokens_in'] for r in rows):.0f} / {statistics.mean(r['tokens_out'] for r in rows):.0f} |",
      f"| Requests with errors | {sum(1 for r in rows if r['errors'])} |",
      "\n## Intents\n", "| Intent | Count |", "| --- | --- |"]
md += [f"| {k} | {v} |" for k, v in intents.most_common()]
md += ["\n## Errors\n", "| Error code | Count |", "| --- | --- |"]
md += [f"| {k} | {v} |" for k, v in errors.most_common()] or ["| none | 0 |"]
md += ["\n## Sample traces (no PII: employee is a salted hash, no message text)\n", "```json"]
picks = [r for r in rows if r.get("llm_calls", 0) >= 2][:1] + [r for r in rows if r["actions"]][:2] + \
        [r for r in rows if r["errors"]][:1]
md += [json.dumps(r, indent=1) for r in picks]
md.append("```")
out.write_text("\n".join(md) + "\n", encoding="utf-8")
print(f"wrote {out}")
