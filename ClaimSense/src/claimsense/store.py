"""The three client systems, simulated over synthetic files, plus our own writes.

Reads: claims, policies, documents (data/synthetic/claims.json), assignments and
users. These are re-read on each call so the runbook procedures (add user,
reassign claim) take effect without a restart.

Writes (drafts and confirmations) go to SQLite and follow the idempotency rules
in contracts.py. Nothing here checks entitlement: the gate has already run.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from claimsense.contracts import (
    ClaimHistoryEntry,
    ClaimRecord,
    DocumentContent,
    PolicyRecord,
    UserId,
)
from claimsense.spine.dossier import build_dossier


class IdempotencyError(Exception):
    pass


class StaleDraftError(Exception):
    def __init__(self, latest: int) -> None:
        super().__init__(f"latest draft version is {latest}")
        self.latest = latest


class ClaimStore:
    def __init__(self, data_dir: Path) -> None:
        self._dir = Path(data_dir)

    def _read(self, name: str) -> dict[str, Any]:
        return json.loads((self._dir / name).read_text())

    def assignments(self) -> dict[str, tuple[UserId, ...]]:
        return {k: tuple(v) for k, v in self._read("assignments.json").items()}

    def assigned_to(self, claim_id: str) -> tuple[UserId, ...] | None:
        return self.assignments().get(claim_id)

    def user(self, user_id: str) -> dict[str, Any] | None:
        u = self._read("users.json").get(user_id)
        return u if u and u.get("active") else None

    def record(self, claim_id: str) -> dict[str, Any] | None:
        return self._read("claims.json").get(claim_id)

    def dossier(self, claim_id: str):
        rec = self.record(claim_id)
        if rec is None:
            return None
        return build_dossier(
            ClaimRecord(**rec["claim"]),
            tuple(ClaimHistoryEntry(**h) for h in rec["history"]),
            PolicyRecord(**rec["policy"]),
            tuple(DocumentContent(**d) for d in rec["documents"]),
        )


class DecisionStore:
    """Drafts and adjuster confirmations. Append-only."""

    def __init__(self, path: str | Path = ":memory:") -> None:
        if str(path) != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(str(path), check_same_thread=False)
        self._lock = threading.Lock()
        with self._lock, self._db:
            self._db.execute(
                "CREATE TABLE IF NOT EXISTS drafts(claim_id TEXT, request_id TEXT, version INT,"
                " sha TEXT, body TEXT, created_at TEXT,"
                " PRIMARY KEY(claim_id, request_id), UNIQUE(claim_id, version))")
            self._db.execute(
                "CREATE TABLE IF NOT EXISTS confirmations(claim_id TEXT, request_id TEXT,"
                " version INT, user_id TEXT, sha TEXT, body TEXT, created_at TEXT,"
                " PRIMARY KEY(claim_id, request_id), UNIQUE(claim_id, version))")

    @staticmethod
    def _sha(body: str) -> str:
        return hashlib.sha256(body.encode()).hexdigest()

    def latest_version(self, claim_id: str) -> int:
        row = self._db.execute("SELECT MAX(version) FROM drafts WHERE claim_id=?", (claim_id,)).fetchone()
        return row[0] or 0

    def draft_for(self, claim_id: str, request_id: str) -> str | None:
        row = self._db.execute("SELECT body FROM drafts WHERE claim_id=? AND request_id=?",
                               (claim_id, request_id)).fetchone()
        return row[0] if row else None

    def save_draft(self, claim_id: str, request_id: str, build) -> str:
        """`build(version) -> str` renders the draft. A repeated key returns the stored one."""
        with self._lock, self._db:
            stored = self.draft_for(claim_id, request_id)
            if stored is not None:
                return stored
            version = self.latest_version(claim_id) + 1
            body = build(version)
            self._db.execute("INSERT INTO drafts VALUES(?,?,?,?,?,?)",
                             (claim_id, request_id, version, self._sha(body), body,
                              datetime.now(UTC).isoformat()))
            return body

    def confirm(self, claim_id: str, request_id: str, version: int, user_id: str, body: str) -> bool:
        """Returns True when this is a replay of an identical earlier confirmation."""
        sha = self._sha(user_id + body)
        with self._lock, self._db:
            prior = self._db.execute("SELECT sha FROM confirmations WHERE claim_id=? AND request_id=?",
                                     (claim_id, request_id)).fetchone()
            if prior:
                if prior[0] != sha:
                    raise IdempotencyError("same request id, different content")
                return True
            latest = self.latest_version(claim_id)
            if version != latest:
                raise StaleDraftError(latest)
            if self._db.execute("SELECT 1 FROM confirmations WHERE claim_id=? AND version=?",
                                (claim_id, version)).fetchone():
                raise IdempotencyError("this draft version is already confirmed")
            self._db.execute("INSERT INTO confirmations VALUES(?,?,?,?,?,?,?)",
                             (claim_id, request_id, version, user_id, sha, body,
                              datetime.now(UTC).isoformat()))
            return False
