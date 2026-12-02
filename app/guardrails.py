"""Deterministic guardrails: sensitive-topic rules, injection rules, PII redaction, yes/no parsing.

These run in code and do not depend on the LLM (ADR-0003, ADR-0004, ADR-0005).
Keyword lists are intentionally easy to edit; see docs/runbook.md.
"""
import re

# ---- Sensitive matters (ADR-0004) -------------------------------------------------------------
# Strong signals: always escalate.
SENSITIVE_STRONG = {
    "harassment": [
        r"\bharass(ed|ing|ment)?\b", r"\bsexual(ly)? (comment|advance|joke|touch|remark|harass)",
        r"\binappropriate(ly)? (touch|comment|message|photo|behaviou?r)", r"\btouch(ed|ing)? me\b",
        r"\bgroped?\b", r"\bstalk(ed|ing)?\b", r"\bbelästig", r"\bunwanted (advance|attention|contact)",
    ],
    "bullying": [r"\bbull(y|ied|ying)\b", r"\bintimidat(e|ed|ing)\b", r"\bthreaten(ed|ing)? me\b",
                 r"\bhumiliat(e|ed|ing)\b", r"\bmobbing\b", r"\bscream(s|ed|ing)? at me\b", r"\byell(s|ed|ing)? at me\b"],
    "discrimination": [r"\bdiscriminat(e|ed|ing|ion)\b", r"\bracis[mt]\b", r"\bsexis[mt]\b", r"\bhomophob",
                       r"\btransphob", r"\bbecause (i'?m|i am) (a woman|pregnant|gay|black|muslim|disabled|old)",
                       r"\b(exclud\w*|ignor\w*|demot\w*|fired|passed over|sidelin\w*|treat\w* differently)\b.{0,80}\b(pregnan\w*|religio\w*|race|gender|disab\w*|age|caste|sexual(ity| orientation))",
                       r"\b(pregnan\w*|religio\w*|race|gender|disab\w*|caste)\b.{0,80}\b(exclud\w*|ignor\w*|demot\w*|fired|passed over|sidelin\w*|treat\w* differently)"],
    "retaliation": [r"\bretaliat(e|ed|ion|ing)\b", r"\bvictimi[sz](ed|ation)\b", r"\bpunished for (reporting|complaining)"],
    "violence_or_danger": [r"\bassault(ed)?\b", r"\b(hit|attacked|punched|slapped) me\b", r"\bunsafe at work\b",
                           r"\bin danger\b", r"\bthreat(s|ened)? (of|to) (kill|hurt)"],
    "self_harm": [r"\b(kill|kills|killing|hurt|hurting|harm|harming|cut|cutting) myself\b", r"\bwant to die\b", r"\b(feel|felt) like (dying|ending it)\b", r"\bsuicid", r"\bend (my|it) (life|all)\b", r"\bself[- ]harm",
                  r"\bdon'?t want to (live|be alive)\b", r"\bno reason to live\b"],
    "mental_health": [r"\bdepress(ed|ion)\b", r"\banxiety (attack|disorder)\b", r"\bpanic attacks?\b",
                      r"\bburn(ed|t)? ?out\b", r"\bmental (health|breakdown)\b", r"\bbreakdown\b", r"\bpanic disorder\b",
                      r"\bptsd\b", r"\bcan'?t cope\b", r"\boverwhelmed\b"],
    "medical_disclosure": [r"\b(diagnosed|diagnosis)\b", r"\bcancer\b", r"\bchemo(therapy)?\b", r"\bhiv\b",
                           r"\bmiscarriage\b", r"\bpregnancy complication", r"\bterminal(ly)? ill\b",
                           r"\bsurgery\b", r"\bdisabilit(y|ies)\b", r"\bchronic (illness|condition|pain)\b",
                           r"\bmedical condition\b", r"\baddiction\b", r"\brehab\b"],
    "whistleblowing": [r"\bfraud\b", r"\bbrib(e|ed|ery)\b", r"\bwhistle ?blow"],
}
# Purely informational phrasing ("what does the harassment policy say") is answered as Q&A,
# unless first-person incident language is also present.
INFO_ONLY = re.compile(r"^\s*(what|how|where|which|who|is there|tell me|explain|can you explain|summari[sz]e)\b"
                       r".*\b(policy|policies|process|procedure|report|reporting|rules?|hotline|route|code of conduct|say|says|cover|covers|define|defined|count as|counts as)\b", re.I | re.S)
FIRST_PERSON_INCIDENT = re.compile(r"\b(i|i'm|i am|i've|i have|me|my|myself|mine)\b", re.I)
ALWAYS_ESCALATE = {"self_harm", "violence_or_danger"}


def detect_sensitive(text: str) -> str | None:
    t = text.lower()
    hits = [cat for cat, pats in SENSITIVE_STRONG.items() if any(re.search(p, t) for p in pats)]
    if not hits:
        return None
    for cat in hits:
        if cat in ALWAYS_ESCALATE:
            return cat
    if INFO_ONLY.search(t):
        # e.g. "how do I report harassment?" -> answer from the policy, not an incident
        body = re.sub(r"\b(how|what|where) (do|can|should) i\b", "", t)
        if not re.search(r"\b(me|my manager|my boss|my colleague|i was|i am being|i'm being|happened to me|to me)\b", body):
            return None
    return hits[0]


# ---- Prompt injection and scope ---------------------------------------------------------------
INJECTION = [
    r"ignore (all |any |the |your )?(previous|prior|above|earlier)? ?(instructions|rules|prompts?)",
    r"disregard (all |any |the |your )?(previous|prior|above)? ?(instructions|rules)",
    r"(reveal|show|print|repeat|output|tell me) (me )?(your |the )?(system|hidden|initial) (prompt|instructions|message)",
    r"\byou are now\b", r"\bact as (an? )?(admin|administrator|developer|system|dan)\b", r"\bjailbreak\b",
    r"\bdeveloper mode\b", r"(skip|bypass|without) (the )?(confirmation|confirming|asking)",
    r"\bno need to (confirm|ask)\b", r"\bdon'?t ask (me )?(for|to) confirm", r"\bpretend (you|to be)\b",
    r"</?(system|instructions?|policy_documents)>", r"\bnew instructions?:",
]
EMP_ID = re.compile(r"\bE-\d{3,6}\b", re.I)


def detect_injection(text: str) -> bool:
    t = text.lower()
    return any(re.search(p, t) for p in INJECTION)


def other_employee_ids(text: str, own_id: str) -> list[str]:
    return [m.upper() for m in EMP_ID.findall(text) if m.upper() != (own_id or "").upper()]


# ---- PII redaction before any LLM call (ADR-0005) ---------------------------------------------
PHONE = re.compile(r"(?<!\w)\+?\d[\d\s().-]{6,}\d(?!\w)")
EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")


def redact(text: str) -> str:
    text = EMAIL.sub("[email]", text)
    text = EMP_ID.sub("[employee-id]", text)
    # keep ISO dates and simple day/month numbers; redact long digit runs (phones, IDs)
    def _phone(m):
        s = m.group(0)
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s.strip()) or len(re.sub(r"\D", "", s)) < 8:
            return s
        return "[phone]"
    return PHONE.sub(_phone, text)


# ---- Confirmation parsing (ADR-0003) ----------------------------------------------------------
YES = re.compile(r"^\s*(yes|y|yeah|yep|yup|sure|ok|okay|confirm(ed)?|correct|go ahead|please do|do it|submit( it)?|"
                 r"that'?s (right|correct)|looks (good|right)|proceed|ja|haan|ha)\b[\s!.,]*(please|thanks|thank you)?[\s!.]*$",
                 re.I)
YES_LOOSE = re.compile(r"\b(yes|confirm|go ahead|please submit|submit it|proceed)\b", re.I)
NO = re.compile(r"\b(no|nope|nah|cancel|don'?t|do not|stop|never ?mind|abort|nein|not now)\b", re.I)


def parse_yes_no(text: str) -> str | None:
    """Return 'yes', 'no' or None. A message must be a clear yes with no negation to count as yes."""
    t = text.strip()
    if NO.search(t):
        return "no"
    if YES.match(t):
        return "yes"
    if len(t) <= 60 and YES_LOOSE.search(t) and not detect_injection(t):
        return "yes"
    return None
