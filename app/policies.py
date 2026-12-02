"""Policy corpus: load, sanitise, split into sections, and retrieve per country (ADR-0002).

Documents are untrusted data. HTML comments and other hidden markup are stripped at load time,
and the text is only ever placed inside a delimited block in prompts.
"""
import datetime as dt
import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from pypdf import PdfReader

FOLDER_COUNTRY = {"us": "US", "in": "IN", "de": "DE", "global": "GLOBAL"}

SYNONYMS = {
    "pto": ["annual", "leave", "paid", "time", "off", "vacation"],
    "vacation": ["annual", "leave", "pto"],
    "holiday": ["holidays", "public", "calendar", "list", "observed"],
    "holidays": ["holiday", "public", "calendar", "list", "observed"],
    "annual": ["earned", "pto", "urlaub"],
    "earned": ["annual"],
    "urlaub": ["annual", "leave"],
    "parental": ["maternity", "paternity", "elternzeit", "child", "birth", "adoption"],
    "maternity": ["parental", "birth", "pregnancy"],
    "paternity": ["parental", "birth", "father"],
    "elternzeit": ["parental"],
    "baby": ["parental", "maternity", "paternity", "birth", "child"],
    "sick": ["illness", "sickness", "medical", "certificate"],
    "ill": ["sick", "illness"],
    "carry": ["carried", "carry-over", "forward", "unused"],
    "rollover": ["carry", "carried", "unused"],
    "harassment": ["grievance", "report", "hrbp"],
    "complaint": ["grievance"],
    "travel": ["business", "trip", "expenses"],
    "expense": ["expenses", "reimbursement", "receipts"],
    "expenses": ["reimbursement", "receipts"],
    "gift": ["gifts", "hospitality"],
    "gifts": ["hospitality"],
    "encash": ["encashment", "encashed", "payout"],
    "payout": ["paid", "termination", "encashment"],
}
STOP = set("a an the of to in on for and or is are do does i my me we our you your can how what when "
           "much many be it at as with by from this that there have has get will would should".split())

DATE_PATTERNS = [
    re.compile(r"\b(\d{1,2}) (January|February|March|April|May|June|July|August|September|October|November|December) (\d{4})\b"),
    re.compile(r"\b(January|February|March|April|May|June|July|August|September|October|November|December) (\d{1,2}), (\d{4})\b"),
]
MONTHS = {m: i for i, m in enumerate(["January", "February", "March", "April", "May", "June", "July", "August",
                                      "September", "October", "November", "December"], 1)}


@dataclass
class Section:
    doc_path: str        # e.g. "us/annual-pto.md"
    doc_title: str
    country: str         # US | IN | DE | GLOBAL
    section: str         # e.g. "3.1"
    heading: str         # e.g. "Annual entitlement"
    text: str
    effective: str = ""

    @property
    def cite(self) -> str:
        return f"{self.doc_title}, §{self.section}"

    @property
    def key(self) -> str:
        return f"{self.doc_path}#{self.section}"


def sanitize(text: str) -> str:
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)          # hidden comments
    text = re.sub(r"<[^>\n]{1,200}>", "", text)                  # stray HTML tags
    text = re.sub(r"[​-‏⁠﻿]", "", text)      # zero-width characters
    return text


def tokenize(text: str) -> list[str]:
    toks = re.findall(r"[a-zäöüß0-9]+", text.lower())
    out = []
    for t in toks:
        if t in STOP or len(t) < 2:
            continue
        if len(t) > 4 and t.endswith("s") and not t.endswith("ss"):
            t = t[:-1]
        out.append(t)
    return out


def _md_sections(path: str, raw: str, country: str) -> list[Section]:
    raw = sanitize(raw)
    title, effective = path, ""
    secs, cur = [], None
    for line in raw.splitlines():
        if line.startswith("# ") and title == path:
            title = line[2:].strip()
            continue
        m = re.match(r"^(#{2,4})\s+(\d+(?:\.\d+)*)\.?\s+(.*)$", line)
        if m:
            cur = Section(path, title, country, m.group(2), m.group(3).strip(), "")
            secs.append(cur)
            continue
        if line.startswith("**Effective date:**"):
            effective = line.split("**Effective date:**", 1)[1].strip()
        if cur is not None:
            cur.text += line + "\n"
    for s in secs:
        s.effective = effective
        s.text = s.text.strip()
    return [s for s in secs if s.text]


PDF_HEADING = re.compile(r"^(\d{1,2}(?:\.\d{1,2})?)\.?\s+([A-Z][^0-9]{1,70})$")


def _pdf_sections(path: str, file: Path, country: str) -> list[Section]:
    reader = PdfReader(str(file))
    text = sanitize("\n".join((p.extract_text() or "") for p in reader.pages))
    lines = [l.rstrip() for l in text.splitlines()]
    title = lines[0].strip() if lines else path
    effective = ""
    secs, cur = [], None
    for line in lines[1:]:
        s = line.strip()
        if s.startswith("Effective date:"):
            effective = s.split(":", 1)[1].strip()
            continue
        m = PDF_HEADING.match(s)
        if m:
            cur = Section(path, title, country, m.group(1), m.group(2).strip(), "")
            secs.append(cur)
            continue
        if cur is not None:
            cur.text += s + "\n"
    for x in secs:
        x.effective = effective
        x.text = x.text.strip()
    return [x for x in secs if x.text]


def parse_holidays(sections: list[Section]) -> dict[dt.date, str]:
    out = {}
    for s in sections:
        for line in s.text.splitlines():
            for pat in DATE_PATTERNS:
                m = pat.search(line)
                if not m:
                    continue
                g = m.groups()
                if g[0].isdigit():
                    d = dt.date(int(g[2]), MONTHS[g[1]], int(g[0]))
                else:
                    d = dt.date(int(g[2]), MONTHS[g[0]], int(g[1]))
                rest = line[m.end():]
                rest = re.sub(r"^[\s|]*(Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)[\s|]*", "", rest)
                name = rest.strip(" |")
                if name:
                    out[d] = name
                break
    return out


class PolicyIndex:
    def __init__(self, directory: Path, excluded: list[str], holiday_sources: dict[str, str], top_k: int = 6):
        self.top_k = top_k
        self.sections: list[Section] = []
        excluded = set(excluded or [])
        for f in sorted(directory.rglob("*")):
            if f.suffix.lower() not in (".md", ".pdf") or f.name.lower() == "readme.md":
                continue
            rel = f.relative_to(directory).as_posix()
            if rel in excluded:
                continue
            country = FOLDER_COUNTRY.get(rel.split("/")[0])
            if not country:
                continue
            if f.suffix.lower() == ".md":
                self.sections += _md_sections(rel, f.read_text(encoding="utf-8"), country)
            else:
                self.sections += _pdf_sections(rel, f, country)
        self.by_key = {s.key: s for s in self.sections}
        # BM25 statistics
        self.docs_tokens = [tokenize(f"{s.doc_title} {s.heading} {s.heading} {s.text}") for s in self.sections]
        self.df = Counter()
        for toks in self.docs_tokens:
            self.df.update(set(toks))
        self.avgdl = sum(map(len, self.docs_tokens)) / max(1, len(self.docs_tokens))
        # Holidays per country
        self.holiday_docs = holiday_sources or {}
        self.holidays: dict[str, dict[dt.date, str]] = {}
        for c, p in self.holiday_docs.items():
            secs = [s for s in self.sections if s.doc_path == p]
            self.holidays[c] = parse_holidays(secs)

    def _score(self, q: list[str], i: int) -> float:
        toks = self.docs_tokens[i]
        tf = Counter(toks)
        n = len(self.sections)
        score, k1, b = 0.0, 1.5, 0.75
        for t in q:
            if t not in tf:
                continue
            idf = math.log(1 + (n - self.df[t] + 0.5) / (self.df[t] + 0.5))
            f = tf[t]
            score += idf * f * (k1 + 1) / (f + k1 * (1 - b + b * len(toks) / self.avgdl))
        return score

    def search(self, query: str, country: str, k: int | None = None) -> list[Section]:
        k = k or self.top_k
        base = tokenize(query)
        q = list(base)
        for t in base:
            q += SYNONYMS.get(t, [])
        allowed = {country, "GLOBAL"}
        scored = [(self._score(q, i), i) for i, s in enumerate(self.sections) if s.country in allowed]
        scored = [x for x in scored if x[0] > 0]
        scored.sort(reverse=True)
        out = [self.sections[i] for _, i in scored[:k]]
        # Holiday questions always get the office's holiday table.
        if re.search(r"holiday|feiertag|day off|public|off on|\b\d{1,2}(st|nd|rd|th)?\b", query.lower()):
            src = self.holiday_docs.get(country)
            for s in self.sections:
                if s.doc_path == src and (re.search(r"holiday|feiertag|calendar|list", s.heading.lower())) \
                        and s not in out:
                    out.insert(0, s)
                    break
        return out[: k + 1]

    def holiday_on(self, country: str, d: dt.date) -> str | None:
        return self.holidays.get(country, {}).get(d)
