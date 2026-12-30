"""Entitlement gate. Runs in code, before any agent or data load (D-001).

Properties enforced here and tested:
- Fails closed: any problem means refusal, never data.
- Writes an audit record for EVERY call, allowed or denied, before returning.
- If the audit write fails, the call is not allowed (AuditUnavailable propagates).
- Only assignment to the claim grants claim access. Roles limit actions but
  never widen access (an admin is not an adjuster on every claim).
- A claim that does not exist and a claim the caller is not assigned to are
  indistinguishable to the caller, so existence is not leaked. The audit record
  keeps the true reason.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import uuid4

from claimsense.contracts import (
    AuditRecord,
    Caller,
    ClaimId,
    RefusalResponse,
    UserId,
)
from claimsense.spine.audit import AuditSink, AuditUnavailable

Action = str  # one of AuditRecord.action

CLAIM_ACTIONS: frozenset[Action] = frozenset(
    {
        "get_claim",
        "decide_claim",
        "list_documents",
        "get_document",
        "search_clauses",
        "save_draft",
        "confirm_decision",
    }
)

# Roles limit WHAT may be done. They never grant access to a claim.
ROLE_ACTIONS: dict[str, frozenset[Action]] = {
    "adjuster": CLAIM_ACTIONS,
    "senior_adjuster": CLAIM_ACTIONS,
    "admin": frozenset(),  # user administration is outside the claim routes
}

# Returns the adjusters assigned to a claim, or None if the claim does not exist.
AssignmentLookup = Callable[[ClaimId], tuple[UserId, ...] | None]


@dataclass(frozen=True)
class Allowed:
    caller: Caller
    claim_id: ClaimId
    audit_id: str


class EntitlementGate:
    def __init__(
        self,
        assignments: AssignmentLookup,
        audit: AuditSink,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._assignments = assignments
        self._audit = audit
        self._now = now

    def record(self, caller: Caller | None, action: str, resource: str, allowed: bool,
               request_id: str | None = None) -> None:
        """Audit a call that is not about one claim (for example listing your claims)."""
        try:
            self._audit.write(AuditRecord(
                audit_id=str(uuid4()), occurred_at=self._now(),
                user_id=caller.user_id if caller else "anonymous",
                action=action,  # type: ignore[arg-type]
                resource=resource, decision="allow" if allowed else "deny",
                reason="allowed" if allowed else "not permitted", request_id=request_id))
        except Exception as exc:
            raise AuditUnavailable("audit record could not be written") from exc

    def check(
        self,
        caller: Caller | None,
        action: Action,
        claim_id: ClaimId,
        request_id: str | None = None,
    ) -> Allowed | RefusalResponse:
        code: str | None = None
        detail = "allowed"

        if caller is None:
            code, detail = "no_valid_token", "no valid token"
        elif action not in CLAIM_ACTIONS:
            # Caller-supplied text: repr() and a length cap keep it from polluting logs.
            code, detail = "role_not_permitted", f"unknown action {action[:80]!r}"
        elif not any(action in ROLE_ACTIONS.get(role, frozenset()) for role in caller.roles):
            code, detail = "role_not_permitted", f"roles {caller.roles} may not {action}"
        else:
            assigned = self._assignments(claim_id)
            if assigned is None:
                code, detail = "not_assigned_to_claim", "claim does not exist"
            elif caller.user_id not in assigned:
                code, detail = "not_assigned_to_claim", "caller not assigned to claim"

        audit_id = str(uuid4())
        record = AuditRecord(
            audit_id=audit_id,
            occurred_at=self._now(),
            user_id=caller.user_id if caller else "anonymous",
            action=action if action in CLAIM_ACTIONS else "unknown_action",  # type: ignore[arg-type]
            resource=f"claim:{claim_id}",
            decision="deny" if code else "allow",
            reason=detail,
            request_id=request_id,
        )
        try:
            self._audit.write(record)
        except Exception as exc:  # fail closed: no audit, no access
            raise AuditUnavailable("audit record could not be written") from exc

        if code:
            return RefusalResponse(reason_code=code)  # type: ignore[arg-type]
        assert caller is not None
        return Allowed(caller=caller, claim_id=claim_id, audit_id=audit_id)
