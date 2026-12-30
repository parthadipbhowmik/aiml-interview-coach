"""HTTP API: the data access boundary and the adjuster's routes.

Every claim route goes through the entitlement gate BEFORE any data is read, any
body is parsed or any agent runs (D-001). A missing or invalid token is a refusal
and is audited. The only unauthenticated paths are /health and the static page
shell, neither of which carries claim data.

Logs are one JSON object per line on stdout (CloudWatch metric filters read them):
  {"type": "audit", ...}    who did what to which resource, allowed or denied
  {"type": "request", ...}  route, status, latency, decision source
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from uuid import uuid4

import jwt
from fastapi import FastAPI, Header, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from claimsense.agents.runner import AgentRunner
from claimsense.contracts import (
    Caller,
    ConfirmDecisionRequest,
    RefusalResponse,
)
from claimsense.orchestrator import decide
from claimsense.paths import app_root
from claimsense.retrieval import ClauseIndex
from claimsense.spine.audit import AuditSink, AuditUnavailable
from claimsense.spine.entitlement import EntitlementGate
from claimsense.store import ClaimStore, DecisionStore, IdempotencyError, StaleDraftError

HTTP_FOR = {"no_valid_token": 401, "role_not_permitted": 403,
            "not_assigned_to_claim": 403, "unknown_claim": 403}


def emit(kind: str, body: dict) -> None:
    print(json.dumps({"type": kind, **body}, default=str), flush=True)


def caller_from_header(authorization: str | None, secret: str, store: ClaimStore) -> Caller | None:
    """None unless the token is a valid HS256 bearer token for an active user.
    Roles come from the user registry, not from the token."""
    if not authorization or not authorization.lower().startswith("bearer "):
        return None
    try:
        claims = jwt.decode(authorization[7:].strip(), secret, algorithms=["HS256"],
                            options={"require": ["sub", "exp"]})
        user = store.user(claims["sub"])
        return Caller(user_id=claims["sub"], roles=tuple(user["roles"])) if user else None
    except Exception:
        return None


def create_app(*, runner: AgentRunner, index: ClauseIndex, audit: AuditSink, jwt_secret: str,
               data_dir: Path | None = None, decisions: DecisionStore | None = None,
               web_dir: Path | None = None) -> FastAPI:
    if not jwt_secret:
        raise ValueError("a JWT secret is required")
    store = ClaimStore(data_dir or app_root() / "data/synthetic")
    drafts = decisions or DecisionStore()
    gate = EntitlementGate(store.assigned_to, audit)
    app = FastAPI(title="ClaimSense", docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def request_log(request: Request, call_next):
        started, status = time.perf_counter(), 500
        request.state.request_id = f"req-{uuid4().hex[:16]}"
        request.state.source = None
        try:
            response = await call_next(request)
            status = response.status_code
            return response
        except Exception as exc:  # class only: messages can carry claim text
            emit("error", {"request_id": request.state.request_id, "error": type(exc).__name__})
            return JSONResponse({"status": "error", "request_id": request.state.request_id}, 500)
        finally:
            route = request.scope.get("route")
            emit("request", {
                "request_id": request.state.request_id,
                "route": getattr(route, "path", "unmatched"), "method": request.method,
                "status": status, "error": int(status >= 500),
                "latency_ms": round((time.perf_counter() - started) * 1000, 1),
                "decision_source": request.state.source,
                "fallback": int(request.state.source == "deterministic_fallback"),
            })

    def guard(request: Request, authorization: str | None, action: str, claim_id: str):
        """Returns (caller, None) or (None, refusal response). Fails closed."""
        caller = caller_from_header(authorization, jwt_secret, store)
        try:
            res = gate.check(caller, action, claim_id, request_id=request.state.request_id)
        except AuditUnavailable:
            return None, JSONResponse({"status": "unavailable"}, 503)
        if isinstance(res, RefusalResponse):
            return None, JSONResponse(res.model_dump(mode="json"), HTTP_FOR[res.reason_code])
        return caller, None

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/claims")
    def list_claims(request: Request, authorization: str | None = Header(default=None)):
        caller = caller_from_header(authorization, jwt_secret, store)
        allowed = caller is not None and any(r in ("adjuster", "senior_adjuster") for r in caller.roles)
        try:
            gate.record(caller, "list_claims", "claims", allowed, request.state.request_id)
        except AuditUnavailable:
            return JSONResponse({"status": "unavailable"}, 503)
        if not allowed:
            code = "no_valid_token" if caller is None else "role_not_permitted"
            return JSONResponse(RefusalResponse(reason_code=code).model_dump(mode="json"), HTTP_FOR[code])
        mine = sorted(c for c, users in store.assignments().items() if caller.user_id in users)
        return {"claims": [c for c in mine if store.record(c) is not None]}

    @app.get("/claims/{claim_id}")
    def get_claim(claim_id: str, request: Request, authorization: str | None = Header(default=None)):
        _, refused = guard(request, authorization, "get_claim", claim_id)
        if refused:
            return refused
        d = store.dossier(claim_id)
        if d is None:
            return JSONResponse({"status": "not_found"}, 404)
        return {"claim": d.claim.model_dump(mode="json"),
                "history": [h.model_dump(mode="json") for h in d.history],
                "period": d.period.model_dump(mode="json"),
                "money": d.money.model_dump(mode="json")}

    @app.get("/claims/{claim_id}/documents")
    def list_documents(claim_id: str, request: Request, authorization: str | None = Header(default=None)):
        _, refused = guard(request, authorization, "list_documents", claim_id)
        if refused:
            return refused
        d = store.dossier(claim_id)
        docs = d.documents if d else ()
        return {"documents": [{"document_id": x.document_id, "kind": x.kind} for x in docs]}

    @app.get("/claims/{claim_id}/documents/{document_id}")
    def get_document(claim_id: str, document_id: str, request: Request,
                     authorization: str | None = Header(default=None)):
        _, refused = guard(request, authorization, "get_document", claim_id)
        if refused:
            return refused
        d = store.dossier(claim_id)  # documents are looked up only within this claim
        for x in d.documents if d else ():
            if x.document_id == document_id:
                return x.model_dump(mode="json")
        return JSONResponse({"status": "not_found"}, 404)

    @app.get("/claims/{claim_id}/clauses")
    def search_policy(claim_id: str, request: Request, q: str = "",
                      authorization: str | None = Header(default=None)):
        _, refused = guard(request, authorization, "search_clauses", claim_id)
        if refused:
            return refused
        return {"hits": [h.model_dump(mode="json") for h in index.search(q[:500], 5)]}

    @app.post("/claims/{claim_id}/recommendation")
    async def recommendation(claim_id: str, request: Request,
                             authorization: str | None = Header(default=None),
                             idempotency_key: str | None = Header(default=None)):
        _, refused = guard(request, authorization, "decide_claim", claim_id)
        if refused:
            return refused
        key = idempotency_key or request.state.request_id
        if not 16 <= len(key) <= 64:
            return JSONResponse({"error": "Idempotency-Key must be 16 to 64 characters"}, 422)
        body = drafts.draft_for(claim_id, key)
        if body is None:
            dossier = store.dossier(claim_id)
            if dossier is None:
                return JSONResponse({"status": "not_found"}, 404)
            out = await decide(dossier, index, runner, request_id=key)
            body = drafts.save_draft(
                claim_id, key,
                lambda v: out.model_copy(update={"draft_version": v}).model_dump_json())
        result = json.loads(body)
        request.state.source = result["draft"]["decision_source"]
        emit("decision", {"request_id": key, "claim_id": claim_id,
                          "outcome": result["draft"]["outcome"],
                          "decision_source": request.state.source})
        return result

    @app.post("/claims/{claim_id}/confirmation")
    async def confirmation(claim_id: str, request: Request,
                           authorization: str | None = Header(default=None)):
        caller, refused = guard(request, authorization, "confirm_decision", claim_id)
        if refused:
            return refused
        try:
            raw = await request.json()
            req = ConfirmDecisionRequest.model_validate_json(json.dumps(
                {**raw, "caller": caller.model_dump(mode="json"), "claim_id": claim_id}))
        except Exception:
            return JSONResponse({"error": "invalid confirmation request"}, 422)
        content = req.model_dump_json(exclude={"caller"})
        try:
            replayed = drafts.confirm(claim_id, req.request_id, req.draft_version,
                                      caller.user_id, content)
        except StaleDraftError as exc:
            return JSONResponse({"error": "stale_draft", "claim_id": claim_id,
                                 "latest_version": exc.latest}, 409)
        except IdempotencyError:
            return JSONResponse({"error": "idempotency_conflict", "claim_id": claim_id,
                                 "request_id": req.request_id}, 409)
        if not replayed:
            emit("confirmation", {"claim_id": claim_id, "user_id": caller.user_id,
                                  "action": req.action, "final_outcome": req.final_outcome,
                                  "unchanged": int(req.action == "confirm")})
        return {"recorded": True, "replayed": replayed}

    web = web_dir or app_root() / "web/dist"
    if web.is_dir():  # static shell only; every claim call above needs a token
        app.mount("/", StaticFiles(directory=web, html=True), name="web")
    return app


class StdoutAudit:
    """One JSON line per call, to stdout and, if set, an append-only file."""

    def __init__(self, path: str | None = None) -> None:
        self._path = Path(path) if path else None

    def write(self, record) -> None:
        body = record.model_dump(mode="json")
        if self._path:  # a failed write raises, and the gate then refuses
            self._path.parent.mkdir(parents=True, exist_ok=True)
            with self._path.open("a") as f:
                f.write(json.dumps(body) + "\n")
        emit("audit", body)


def app_from_env() -> FastAPI:  # uvicorn --factory claimsense.api:app_from_env
    from claimsense.agents.runner import SdkRunner
    from claimsense.config import get_settings
    from claimsense.retrieval import load_clauses

    settings = get_settings()
    state = Path(os.environ.get("CLAIMSENSE_STATE_DIR", app_root() / "state"))
    secret = os.environ.get("CLAIMSENSE_JWT_SECRET", "")
    if len(secret) < 32:
        raise ValueError("CLAIMSENSE_JWT_SECRET must be at least 32 characters")
    return create_app(runner=SdkRunner(settings), index=ClauseIndex(load_clauses()),
                      audit=StdoutAudit(str(state / "audit.jsonl")), jwt_secret=secret,
                      decisions=DecisionStore(state / "decisions.db"))
