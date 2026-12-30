"""API tests with a stub runner. No model calls."""
import json
import shutil
import time

import jwt
import pytest
from fastapi.testclient import TestClient

from claimsense.api import create_app
from claimsense.paths import app_root
from claimsense.retrieval import ClauseIndex, load_clauses
from claimsense.spine.audit import InMemoryAuditSink
from tests.test_evaluation import GenericRunner

SECRET = "test-secret-0123456789-0123456789"
CLAIM = "CLM-2024-2822"
BASE = f"/claims/{CLAIM}"
URL = f"{BASE}/recommendation"
ROUTES = [("get", "/claims"), ("get", BASE), ("get", f"{BASE}/documents"),
          ("get", f"{BASE}/documents/DOC-000001"), ("get", f"{BASE}/clauses?q=period"),
          ("post", URL), ("post", f"{BASE}/confirmation")]


def token(user, secret=SECRET, exp=3600):
    return {"Authorization": "Bearer " + jwt.encode(
        {"sub": user, "exp": int(time.time()) + exp}, secret, algorithm="HS256")}


@pytest.fixture
def data_dir(tmp_path):
    for name in ("claims.json", "assignments.json", "users.json"):
        shutil.copy(app_root() / "data/synthetic" / name, tmp_path / name)
    return tmp_path


@pytest.fixture
def env(data_dir):
    sink, runner = InMemoryAuditSink(), GenericRunner("deny")
    app = create_app(runner=runner, index=ClauseIndex(load_clauses()), audit=sink,
                     jwt_secret=SECRET, data_dir=data_dir)
    return TestClient(app), sink, runner


@pytest.mark.parametrize("method,url", ROUTES)
def test_every_route_refuses_without_a_token_and_audits(env, method, url):
    c, sink, runner = env
    r = c.request(method, url, content=b"not json")
    assert r.status_code == 401 and r.json()["claim_data"] is None
    assert sink.records[-1].decision == "deny" and sink.records[-1].user_id == "anonymous"
    assert runner.calls == []


@pytest.mark.parametrize("method,url", ROUTES[1:])
def test_every_claim_route_refuses_an_unassigned_user(env, method, url):
    c, sink, runner = env
    r = c.request(method, url, headers=token("adjuster_c"), content=b"{}")
    assert r.status_code == 403 and r.json()["claim_data"] is None
    assert sink.records[-1].user_id == "adjuster_c" and sink.records[-1].decision == "deny"
    assert runner.calls == []


def test_bad_signature_expired_and_unregistered_tokens_are_refused(env):
    c, _, _ = env
    assert c.post(URL, headers=token("adjuster_a", secret="x" * 40)).status_code == 401
    assert c.post(URL, headers=token("adjuster_a", exp=-10)).status_code == 401
    assert c.post(URL, headers=token("stranger")).status_code == 401


def test_disabled_user_is_refused(env, data_dir):
    c, _, _ = env
    users = json.loads((data_dir / "users.json").read_text())
    users["adjuster_a"]["active"] = False
    (data_dir / "users.json").write_text(json.dumps(users))
    assert c.get(BASE, headers=token("adjuster_a")).status_code == 401


def test_admin_role_grants_no_claim_access(env):
    c, _, _ = env
    assert c.get(BASE, headers=token("admin_a")).status_code == 403
    assert c.get("/claims", headers=token("admin_a")).status_code == 403


def test_two_users_same_claim(env):
    c, sink, _ = env
    ok = c.post(URL, headers=token("adjuster_a"))
    no = c.post(URL, headers=token("adjuster_b"))
    assert ok.status_code == 200 and ok.json()["status"] == "recommendation_pending_confirmation"
    assert no.status_code == 403 and "draft" not in no.json()
    assert [(a.user_id, a.decision) for a in sink.records] == [("adjuster_a", "allow"), ("adjuster_b", "deny")]


def test_unknown_claim_looks_like_unassigned(env):
    c, _, _ = env
    r = c.post("/claims/CLM-2000-0000/recommendation", headers=token("adjuster_a"))
    assert r.status_code == 403 and r.json()["reason_code"] == "not_assigned_to_claim"


def test_draft_is_idempotent_and_confirmation_rules_hold(env):
    c, _, runner = env
    h = token("adjuster_a") | {"Idempotency-Key": "key-0000000000000001"}
    first = c.post(URL, headers=h).json()
    calls = len(runner.calls)
    assert c.post(URL, headers=h).json() == first and len(runner.calls) == calls
    second = c.post(URL, headers=token("adjuster_a")).json()
    assert second["draft_version"] == first["draft_version"] + 1

    def confirm(version, rid="confirm-000000000001", **kw):
        body = {"request_id": rid, "draft_version": version, "action": "confirm",
                "final_outcome": "deny"} | kw
        return c.post(f"{BASE}/confirmation", headers=token("adjuster_a"), json=body)

    assert confirm(1).status_code == 409  # stale
    assert confirm(2, action="change").status_code == 422  # reason required
    assert confirm(2).json() == {"recorded": True, "replayed": False}
    assert confirm(2).json() == {"recorded": True, "replayed": True}
    assert confirm(2, final_outcome="approve").status_code == 409  # same key, new content
    assert confirm(2, rid="confirm-000000000002").status_code == 409  # already confirmed


def test_health_and_docs(env):
    c, _, _ = env
    assert c.get("/health").json() == {"status": "ok"}
    assert c.get("/openapi.json").status_code == 404
