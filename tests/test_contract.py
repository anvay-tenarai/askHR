"""S-01, S-02: contract shape and employee context."""
TYPES = {"leave_request", "emergency_contact_update", "hr_escalation"}
STATUSES = {"pending_confirmation", "completed", "failed", "cancelled"}


def test_shape(env):
    r = env.chat("hello")
    assert set(r) == {"reply", "actions"} and isinstance(r["reply"], str) and r["actions"] == []


def test_missing_fields_rejected(env):
    assert env.client.post("/chat", json={"employee_id": "E-1007"}).status_code == 422


def test_unknown_employee(env):
    r = env.chat("how much leave do I have?", emp="E-0000")
    assert "couldn't find your HR record" in r["reply"] and r["actions"] == []


def test_health(env):
    assert env.client.get("/health").json()["status"] == "ok"


def test_all_actions_valid(env):
    for m in ["I want annual leave from 14 to 15 Dec", "yes", "my manager harassed me"]:
        for a in env.chat(m, sid="x")["actions"]:
            assert a["type"] in TYPES and a["status"] in STATUSES
