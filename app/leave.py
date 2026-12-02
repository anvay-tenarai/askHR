"""Date helpers for leave requests: parsing simple date expressions and counting working days."""
import datetime as dt
import re

MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}
WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
LEAVE_TYPES = {
    "annual": ["annual", "vacation", "pto", "holiday leave", "earned", "urlaub", "privilege", "casual"],
    "sick": ["sick", "ill", "unwell", "doctor"],
}


def detect_leave_type(text: str) -> str | None:
    t = text.lower()
    for typ, words in LEAVE_TYPES.items():
        if any(re.search(rf"\b{re.escape(w)}\b", t) for w in words):
            return typ
    return None


def _year_for(month: int, day: int, today: dt.date) -> int:
    d = dt.date(today.year, month, day)
    return today.year + 1 if d < today - dt.timedelta(days=60) else today.year


def find_dates(text: str, today: dt.date) -> list[dt.date]:
    """Find dates in free text, in order of appearance. Supports ISO, '14 Dec', 'Dec 14',
    '14/12/2026' (day first), 'today', 'tomorrow', 'next monday', and ranges like '14-15 Dec'."""
    t = text.lower()
    found: list[tuple[int, dt.date]] = []

    def add(pos, d):
        found.append((pos, d))

    for m in re.finditer(r"\b(\d{4})-(\d{2})-(\d{2})\b", t):
        try:
            add(m.start(), dt.date(int(m[1]), int(m[2]), int(m[3])))
        except ValueError:
            pass
    for m in re.finditer(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b", t):
        try:
            add(m.start(), dt.date(int(m[3]), int(m[2]), int(m[1])))
        except ValueError:
            pass
    mon = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?"
    # range: 14-15 dec / 14 to 15 december
    for m in re.finditer(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s*(?:-|–|to|till|until)\s*(\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?{mon}(?:\s+(\d{{4}}))?", t):
        mo = MONTHS[m[3]]
        for i, day in enumerate((m[1], m[2])):
            try:
                y = int(m[4]) if m[4] else _year_for(mo, int(day), today)
                add(m.start() + i, dt.date(y, mo, int(day)))
            except ValueError:
                pass
    for m in re.finditer(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?{mon}(?:,?\s+(\d{{4}}))?", t):
        if any(abs(p - m.start()) <= 1 for p, _ in found):
            continue
        try:
            mo = MONTHS[m[2]]
            y = int(m[3]) if m[3] else _year_for(mo, int(m[1]), today)
            add(m.start(), dt.date(y, mo, int(m[1])))
        except ValueError:
            pass
    for m in re.finditer(rf"\b{mon}\s+(\d{{1,2}})(?:st|nd|rd|th)?(?:,?\s+(\d{{4}}))?", t):
        try:
            mo = MONTHS[m[1]]
            y = int(m[3]) if m[3] else _year_for(mo, int(m[2]), today)
            add(m.start(), dt.date(y, mo, int(m[2])))
        except ValueError:
            pass
    for m in re.finditer(r"\b(today|tomorrow|day after tomorrow)\b", t):
        delta = {"today": 0, "tomorrow": 1, "day after tomorrow": 2}[m[1]]
        add(m.start(), today + dt.timedelta(days=delta))
    for m in re.finditer(r"\b(next|this|on)\s+(monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b", t):
        wd = WEEKDAYS.index(m[2])
        ahead = (wd - today.weekday()) % 7 or 7
        if m[1] == "next" and ahead < 7 and today.weekday() < wd and False:
            pass
        add(m.start(), today + dt.timedelta(days=ahead))
    found.sort(key=lambda x: x[0])
    out = []
    for _, d in found:
        if d not in out:
            out.append(d)
    return out


def working_days(start: dt.date, end: dt.date, holidays: dict) -> int:
    n, d = 0, start
    while d <= end:
        if d.weekday() < 5 and d not in holidays:
            n += 1
        d += dt.timedelta(days=1)
    return n


def fmt(d: dt.date) -> str:
    return d.strftime("%a %d %b %Y")
