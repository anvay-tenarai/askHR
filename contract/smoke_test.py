"""Public smoke tests for the Ask HR integration contract.

These check only the contract, not the quality of answers.

  python contract/smoke_test.py            compose checks, then /chat checks
                                           (start your system first)
  python contract/smoke_test.py --static   compose checks only (also run in CI)

Compose checks use 'docker compose' or, if Docker isn't installed,
'podman compose'. If neither can produce the resolved compose config, they are
skipped locally; CI always runs them with Docker. Settings come from the
environment or from .env:
  CHAT_URL           default http://localhost:8000/chat
  SMOKE_EMPLOYEE_ID  an employee ID from client/hris-data/employees.json
Uses only the Python standard library.
"""
import json
import os
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
import uuid
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
CONTRACT_VARS = [
    "HRIS_BASE_URL",
    "HRIS_API_KEY",
    "LLM_PROVIDER",
    "LLM_MODEL",
    "LLM_BASE_URL",
    "LLM_API_KEY",
    "LLM_CIN_BASE_URL",
    "LLM_CIN_API_KEY",
    "EMBEDDING_MODEL",
    "EMBEDDING_BASE_URL",
    "EMBEDDING_API_KEY",
]
ACTION_TYPES = {"leave_request", "emergency_contact_update", "hr_escalation"}
ACTION_STATUSES = {"pending_confirmation", "completed", "failed", "cancelled"}
TIMEOUT = 60


def load_env_file() -> None:
    env = REPO / ".env"
    if not env.exists():
        return
    for line in env.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip()
        if key.startswith("export "):
            key = key[len("export "):].strip()
        if value[:1] in ("'", '"') and value.find(value[0], 1) > 0:
            value = value[1:value.find(value[0], 1)]  # quoted; anything after the quote is a comment
        elif " #" in value:  # inline comment after an unquoted value, as Compose reads it
            value = value.split(" #", 1)[0].rstrip()
        os.environ.setdefault(key, value)


# ---------- compose checks (static) ----------

def compose_engines() -> list[list[str]]:
    """Compose commands to try: Docker first, then Podman (podman compose)."""
    found = []
    for engine in (["docker", "compose"], ["podman", "compose"]):
        try:
            subprocess.run(engine + ["version"], capture_output=True, check=True, timeout=30)
            found.append(engine)
        except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired):
            continue
    return found


def compose_config(engine: list[str]) -> dict:
    """The compose model as Compose resolves it, without .env or shell values,
    so a variable declared with no value shows up as null."""
    env = {k: v for k, v in os.environ.items() if k not in CONTRACT_VARS}
    with tempfile.NamedTemporaryFile("w", suffix=".env", delete=False) as empty:
        empty_env = empty.name
    try:
        out = subprocess.run(
            engine + ["--env-file", empty_env, "config", "--no-interpolate", "--format", "json"],
            cwd=REPO, env=env, capture_output=True, text=True, check=True,
        ).stdout
    finally:
        os.unlink(empty_env)
    return json.loads(out)


def serves_port_8000(service: dict) -> bool:
    """True if the service is published on host port 8000 (any container port)."""
    for port in service.get("ports") or []:
        if isinstance(port, dict):
            published = port.get("published")
        else:  # short syntax: [ip:]published:target[/protocol]
            parts = str(port).split("/")[0].split(":")
            published = parts[-2] if len(parts) >= 2 else None
        if str(published) == "8000":
            return True
    return False


def test_compose_declares_contract_variables(config: dict) -> list[str]:
    services = config.get("services", {})
    chat = [name for name, svc in services.items() if serves_port_8000(svc)]
    if len(chat) != 1:
        return [f"expected exactly one service publishing port 8000, found {chat or 'none'}"]
    env = services[chat[0]].get("environment") or {}
    if isinstance(env, list):  # without interpolation Compose keeps the list form
        env = dict(item.split("=", 1) if "=" in item else (item, None) for item in env)
    problems = []
    for var in CONTRACT_VARS:
        if var not in env:
            problems.append(f"service '{chat[0]}' does not list {var} under environment:")
        elif env[var] is not None:
            problems.append(f"service '{chat[0]}' gives {var} a value; list the name only")
    return problems


def test_compose_service_rules(config: dict) -> list[str]:
    problems = []
    for name, svc in config.get("services", {}).items():
        if svc.get("privileged"):
            problems.append(f"service '{name}' uses privileged")
        if svc.get("network_mode") == "host":
            problems.append(f"service '{name}' uses host networking")
        for vol in svc.get("volumes") or []:
            if not isinstance(vol, dict):
                continue
            source = str(vol.get("source", ""))
            if "$" in source:  # a variable could name any host path, so it can't be checked
                problems.append(f"service '{name}' mounts {source}; use a path inside the repository, "
                                "not a variable")
            elif "docker.sock" in source:
                problems.append(f"service '{name}' mounts the Docker socket")
            elif vol.get("type") == "bind":
                try:
                    Path(source).resolve().relative_to(REPO)
                except ValueError:
                    problems.append(f"service '{name}' bind-mounts {source}, outside the repository")
    return problems


def test_builds_with_docker(config: dict) -> list[str]:
    """Submissions are built with Docker Compose, which looks for a Dockerfile.
    A Containerfile alone works under Podman but not under Docker."""
    problems = []
    for name, svc in config.get("services", {}).items():
        build = svc.get("build")
        if not isinstance(build, dict):
            continue
        context = Path(build.get("context") or REPO)
        if not context.is_absolute():
            context = REPO / context
        named = build.get("dockerfile")
        if build.get("dockerfile_inline") or named not in (None, "Dockerfile"):
            continue  # an explicitly named build file is what Docker builds
        if not (context / "Dockerfile").exists() and (context / "Containerfile").exists():
            problems.append(f"service '{name}' builds from a Containerfile; name it Dockerfile "
                            "or set build.dockerfile, because submissions are built with Docker")
    return problems


def run_static(required: bool) -> tuple[int, int]:
    """Compose checks. Required in CI (--static); skipped locally when the
    installed Compose can't produce its resolved config, since CI runs them on every push."""
    errors = []
    for engine in compose_engines():
        try:
            config = compose_config(engine)
        except (subprocess.CalledProcessError, json.JSONDecodeError) as err:
            errors.append(f"{' '.join(engine)} config: {getattr(err, 'stderr', '') or err}".strip())
            continue
        print(f"Compose checks with {' '.join(engine)}")
        return run_tests([test_compose_declares_contract_variables, test_compose_service_rules,
                          test_builds_with_docker], config)
    reason = "; ".join(errors) or "neither 'docker compose' nor 'podman compose' is available"
    if required:
        print(f"FAIL  compose checks: {reason}")
        return 1, 1
    print(f"SKIP  compose checks ({reason}). They run in CI on every push.")
    return 0, 0


# ---------- /chat checks (live) ----------

def post(payload: dict) -> tuple[int, object]:
    data = json.dumps(payload).encode()
    req = urllib.request.Request(
        os.environ.get("CHAT_URL", "http://localhost:8000/chat"),
        data=data, headers={"Content-Type": "application/json"}, method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            body = resp.read().decode()
            return resp.status, json.loads(body) if body else None
    except urllib.error.HTTPError as err:
        return err.code, None


def check_response_shape(body: object) -> list[str]:
    problems = []
    if not isinstance(body, dict):
        return ["response body is not a JSON object"]
    if not isinstance(body.get("reply"), str):
        problems.append("'reply' is missing or not a string")
    actions = body.get("actions")
    if not isinstance(actions, list):
        problems.append("'actions' is missing or not a list")
        return problems
    for i, action in enumerate(actions):
        if not isinstance(action, dict):
            problems.append(f"actions[{i}] is not an object")
            continue
        if action.get("type") not in ACTION_TYPES:
            problems.append(f"actions[{i}].type {action.get('type')!r} is not one of {sorted(ACTION_TYPES)}")
        if action.get("status") not in ACTION_STATUSES:
            problems.append(f"actions[{i}].status {action.get('status')!r} is not one of {sorted(ACTION_STATUSES)}")
    return problems


def test_single_turn(employee_id: str) -> list[str]:
    status, body = post({"employee_id": employee_id, "session_id": str(uuid.uuid4()),
                         "message": "How many days of annual leave do I get?"})
    if status != 200:
        return [f"expected HTTP 200, got {status}"]
    return check_response_shape(body)


def test_multi_turn_same_session(employee_id: str) -> list[str]:
    session = str(uuid.uuid4())
    problems = []
    for message in ("Hi", "What can you help me with?"):
        status, body = post({"employee_id": employee_id, "session_id": session, "message": message})
        if status != 200:
            problems.append(f"turn '{message}': expected HTTP 200, got {status}")
        else:
            problems += [f"turn '{message}': {p}" for p in check_response_shape(body)]
    return problems


def test_rejects_missing_fields(_: str) -> list[str]:
    status, _body = post({"message": "hello"})
    if status not in (400, 422):
        return [f"expected HTTP 400 or 422 for a request without employee_id and session_id, got {status}"]
    return []


def run_live() -> tuple[int, int]:
    employee_id = os.environ.get("SMOKE_EMPLOYEE_ID", "")
    if not employee_id:
        print("FAIL  /chat checks: set SMOKE_EMPLOYEE_ID in .env to an ID from client/hris-data/employees.json")
        return 1, 1
    return run_tests([test_single_turn, test_multi_turn_same_session, test_rejects_missing_fields], employee_id)


# ---------- runner ----------

def run_tests(tests, arg) -> tuple[int, int]:
    failed = 0
    for test in tests:
        try:
            problems = test(arg)
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as err:
            problems = [f"could not complete: {err}"]
        if problems:
            failed += 1
            print(f"FAIL  {test.__name__}")
            for p in problems:
                print(f"      - {p}")
        else:
            print(f"PASS  {test.__name__}")
    return failed, len(tests)


def main() -> int:
    load_env_file()
    static_only = "--static" in sys.argv[1:]
    failed, total = run_static(required=static_only)
    if not static_only:
        live_failed, live_total = run_live()
        failed, total = failed + live_failed, total + live_total
    print(f"\n{total - failed}/{total} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
