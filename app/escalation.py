"""Confidential escalation queue (ADR-0004, Grievance policy §4.1).

Records go to a separate queue file for HR Business Partners, never to logs or traces.
Optionally posted to ESCALATION_WEBHOOK_URL (an optional integration; not required to run).
"""
import json
import os
import threading
import time
import uuid
from pathlib import Path

import httpx

from .tracing import employee_ref

_lock = threading.Lock()

CATEGORY_LABEL = {
    "harassment": "harassment", "bullying": "bullying", "discrimination": "discrimination",
    "retaliation": "retaliation", "violence_or_danger": "safety concern", "self_harm": "wellbeing (urgent)",
    "mental_health": "wellbeing", "medical_disclosure": "medical / health", "whistleblowing": "compliance concern",
    "other": "sensitive matter",
}

EMERGENCY = {"US": "911", "IN": "112", "DE": "112"}
CRISIS_LINE = {
    "US": "the 988 Suicide & Crisis Lifeline (call or text 988)",
    "IN": "Tele-MANAS on 14416",
    "DE": "TelefonSeelsorge on 0800 111 0 111",
}


class EscalationQueue:
    def __init__(self, cfg: dict, root: Path):
        self.file = root / cfg.get("queue_file", "data/escalations.jsonl")
        self.routing = cfg.get("hrbp_routing", {})
        self.default = cfg.get("default", "Head of People")
        self.webhook = os.environ.get("ESCALATION_WEBHOOK_URL", "").strip()

    async def open(self, employee_id: str, country: str | None, category: str, message: str) -> str:
        case_id = "ESC-" + uuid.uuid4().hex[:8].upper()
        rec = {
            "case_id": case_id,
            "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "employee_id": employee_id,
            "employee_ref": employee_ref(employee_id),
            "country": country,
            "category": category,
            "route_to": self.routing.get(country or "", self.default),
            "employee_message": message,
            "status": "new",
        }
        self.file.parent.mkdir(parents=True, exist_ok=True)
        with _lock, self.file.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        if self.webhook:
            try:
                async with httpx.AsyncClient() as c:
                    await c.post(self.webhook, json=rec, timeout=5)
            except httpx.HTTPError:
                pass  # queue file remains the system of record
        return case_id


def escalation_reply(category: str, country: str | None, case_id: str) -> str:
    label = CATEGORY_LABEL.get(category, "sensitive matter")
    lines = []
    if category in ("self_harm", "violence_or_danger"):
        em = EMERGENCY.get(country or "", "your local emergency number")
        lines.append(f"I'm really sorry you're going through this. If you are in immediate danger, please call "
                     f"{em} now.")
        if category == "self_harm":
            crisis = CRISIS_LINE.get(country or "")
            if crisis:
                lines.append(f"You can also talk to someone right away through {crisis}, any time of day.")
    else:
        lines.append("Thank you for telling me. This is something a person should handle with you, "
                     "so I won't try to deal with it here.")
    lines.append(f"I've passed this confidentially to your HR Business Partner as a {label} case "
                 f"(reference {case_id}). It is kept outside your general HR file and shared only with those who "
                 "need to know. Your HRBP will contact you directly.")
    if category in ("harassment", "bullying", "discrimination", "retaliation", "whistleblowing"):
        lines.append("If you would rather not be identified, you can use Corvane's independent ethics hotline "
                     "instead (Grievance and Harassment Reporting Policy, §4.2). Corvane does not tolerate "
                     "retaliation for raising a concern (§6).")
    return " ".join(lines)
