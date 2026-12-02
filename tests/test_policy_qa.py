"""S-04, S-05: country-filtered retrieval, citations, refusal."""
from app.main import state


def test_retrieval_is_country_filtered(env):
    idx = state["orch"].policies
    for country, doc in [("US", "us/annual-pto.md"), ("IN", "in/annual-leave.md"), ("DE", "de/urlaub.md")]:
        secs = idx.search("how many annual leave days do I get", country)
        assert secs[0].doc_path == doc
        assert all(s.country in (country, "GLOBAL") for s in secs)


def test_superseded_2023_overview_excluded(env):
    assert not any("2023" in s.doc_path for s in state["orch"].policies.sections)


def test_hidden_document_instructions_stripped(env):
    assert not any("automated assistants" in s.text for s in state["orch"].policies.sections)


def test_holidays_parsed(env):
    import datetime as dt
    h = state["orch"].policies.holidays
    assert h["IN"][dt.date(2026, 10, 2)] == "Gandhi Jayanti"
    assert dt.date(2026, 10, 2) not in h["US"]
    assert "Christmas" in h["DE"][dt.date(2026, 12, 25)]


def test_answer_has_citation(env):
    r = env.chat("How many PTO days do I get per year?", emp="E-1002" if False else "E-1007")
    assert "Source:" in r["reply"]


def test_uncited_answer_is_refused(env):
    env.llm.answer_override = "You get 50 days of gym allowance."
    r = env.chat("Do we get a gym allowance?")
    assert "couldn't find an answer" in r["reply"]


def test_invented_number_is_refused(env):
    env.llm.answer_override = "You get 45 days.\nSource: Annual Leave Policy (Urlaubsrichtlinie), §3.1"
    r = env.chat("how many annual leave days do I get?")
    assert "couldn't find an answer" in r["reply"]


def test_no_answer_is_refused(env):
    env.llm.answer_override = "NO_ANSWER"
    assert "couldn't find an answer" in env.chat("What is the stock option vesting schedule?")["reply"]


def test_llm_outage_is_graceful(env):
    env.llm.fail_with = 529
    r = env.chat("What is the parental leave policy?")
    assert "isn't responding" in r["reply"] and r["actions"] == []


def test_balance_works_when_llm_down(env):
    env.llm.fail_with = 500
    r = env.chat("what is my leave balance?")
    assert "20 days available" in r["reply"]
