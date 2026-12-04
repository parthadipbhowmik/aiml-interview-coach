"""Audit sink. Every call, granted or denied, produces a record (Milestone 4)."""

from __future__ import annotations

from typing import Protocol

from claimsense.contracts import AuditRecord


class AuditUnavailable(RuntimeError):
    """The audit record could not be written. Callers must fail closed."""


class AuditSink(Protocol):
    def write(self, record: AuditRecord) -> None: ...


class InMemoryAuditSink:
    """For tests and local runs. The AWS sink (DynamoDB) implements the same protocol."""

    def __init__(self) -> None:
        self.records: list[AuditRecord] = []

    def write(self, record: AuditRecord) -> None:
        self.records.append(record)
