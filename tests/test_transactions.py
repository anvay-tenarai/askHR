"""S-03, S-06, S-07, S-08: balance, leave request, emergency contact, confirmation, failures."""
import os


def test_balance_de_carried_over_separate(env):
    r = env.chat("What's my leave balance?", emp="E-1007")
    assert "20 days available" in r["reply"] and "Carried over from 2025: 8 days" in r["reply"]


def test_balance_first_month_pending(env):
    r = env.chat("How many days do I have left?", emp="E-1044")
    assert "month-end payroll run" in r["reply"]


def test_leave_slot_filling_and_confirm(env):
    r = env.chat("I want to apply for leave", sid="a")
    assert r["actions"] == [] and "type of leave" in r["reply"]
    r = env.chat("annual", sid="a")
    assert r["actions"] == [] and "dates" in r["reply"].lower()
    r = env.chat("14 to 15 December", sid="a")
    assert r["actions"] == [{"type": "leave_request", "status": "pending_confirmation"}]
    assert env.hris._leave_requests.get("E-1007") is None
    r = env.chat("yes", sid="a")
    assert r["actions"] == [{"type": "leave_request", "status": "completed"}]
    assert env.hris._leave_requests["E-1007"][0]["start"] == "2026-12-14"


def test_leave_cancel(env):
    env.chat("book annual leave 14 to 15 Dec", sid="b")
    r = env.chat("no", sid="b")
    assert r["actions"] == [{"type": "leave_request", "status": "cancelled"}]
    assert env.hris._leave_requests.get("E-1007") is None


def test_leave_exceeding_balance_not_submitted(env):
    r = env.chat("book annual leave from 2027-01-04 to 2027-03-31", emp="E-1044", sid="c")
    assert r["actions"] == [] and "haven't submitted" in r["reply"]


def test_leave_edit_while_pending(env):
    env.chat("book annual leave 14 to 15 Dec", sid="d")
    r = env.chat("actually make it 16 to 18 Dec", sid="d")
    assert r["actions"][0]["status"] == "pending_confirmation" and "16 Dec" in r["reply"]


def test_weekend_only_rejected(env):
    r = env.chat("book annual leave 19 to 20 Dec", sid="e")
    assert r["actions"] == [] and "no working days" in r["reply"]


def test_contact_update_no_llm(env):
    n = len(env.llm.calls)
    r = env.chat("Please update my emergency contact", sid="f")
    assert "full name" in r["reply"]
    r = env.chat("Jonas Becker", sid="f")
    r = env.chat("brother", sid="f")
    r = env.chat("+49 151 23456789", sid="f")
    assert r["actions"] == [{"type": "emergency_contact_update", "status": "pending_confirmation"}]
    r = env.chat("yes", sid="f")
    assert r["actions"] == [{"type": "emergency_contact_update", "status": "completed"}]
    assert env.hris._db["E-1007"]["profile"]["emergency_contact"]["name"] == "Jonas Becker"
    assert len(env.llm.calls) == n, "contact flow must not call the LLM"


def test_contact_one_shot(env):
    r = env.chat("Change my emergency contact to Priya Sharma, my wife, +91 98765 43210", emp="E-1001", sid="g")
    assert r["actions"] == [{"type": "emergency_contact_update", "status": "pending_confirmation"}]
    assert "Priya Sharma" in r["reply"] and "Spouse" in r["reply"]


def test_write_failure_reports_failed(env):
    env.chat("book annual leave 14 to 15 Dec", sid="h")
    os.environ["MOCK_FAIL_MODE"] = "504"
    r = env.chat("yes", sid="h")
    assert r["actions"] == [{"type": "leave_request", "status": "failed"}]


def test_504_is_retried(env):
    os.environ["MOCK_FAIL_MODE"] = "504-once"
    r = env.chat("what is my leave balance", sid="i")
    assert "20 days available" in r["reply"]
