"""Clause retrieval: BM25 over clauses indexed one per clause ID (D-008).

Standard library only. Deterministic: same corpus and query always give the same
hits in the same order (ties broken by clause_id). Scores are used for ranking
only and are rounded so they are stable across platforms.

The coverage agent may cite only clause IDs returned by `search`. Code verifies
that with `ungrounded_clause_ids` (R5).
"""

from __future__ import annotations

import json
import math
import re
from collections import Counter
from collections.abc import Iterable
from pathlib import Path

from claimsense.paths import app_root
from claimsense.contracts import (
    Citation,
    ClauseHit,
    ClauseSearchRequest,
    ClauseSearchResponse,
    PolicyClause,
)

DEFAULT_CORPUS = app_root() / "data/synthetic/clauses.json"

_STOPWORDS = frozenset(
    "a an and are as at be by for from in is it of on or that the this to was we with "
    "which who any not no than".split()
)
_TOKEN = re.compile(r"[a-z0-9]+")


def _stem(word: str) -> str:
    """Very light stemmer so injured/injury/injuries match. Not linguistics."""
    if len(word) > 4 and word.endswith("ies"):
        word = word[:-3] + "y"
    for suffix in ("ing", "ed", "es", "s"):
        if len(word) > len(suffix) + 3 and word.endswith(suffix):
            word = word[: -len(suffix)]
            break
    if len(word) > 3 and word.endswith("y"):
        word = word[:-1]
    return word


def tokenize(text: str) -> list[str]:
    return [_stem(t) for t in _TOKEN.findall(text.lower()) if t not in _STOPWORDS]


def load_clauses(path: Path = DEFAULT_CORPUS) -> tuple[PolicyClause, ...]:
    raw = json.loads(path.read_text())["clauses"]
    clauses = tuple(PolicyClause(**c) for c in raw)
    ids = [c.clause_id for c in clauses]
    dupes = {i for i in ids if ids.count(i) > 1}
    if dupes:
        raise ValueError(f"duplicate clause ids: {sorted(dupes)}")
    return clauses


class ClauseIndex:
    def __init__(self, clauses: Iterable[PolicyClause], k1: float = 1.5, b: float = 0.75):
        self._clauses = {c.clause_id: c for c in clauses}
        self._k1, self._b = k1, b
        # The title is part of what a clause is about, so it is indexed with the text.
        self._tf = {
            cid: Counter(tokenize(f"{c.title} {c.text}")) for cid, c in self._clauses.items()
        }
        self._len = {cid: sum(tf.values()) for cid, tf in self._tf.items()}
        n = max(len(self._clauses), 1)
        self._avg_len = sum(self._len.values()) / n
        df: Counter[str] = Counter()
        for tf in self._tf.values():
            df.update(tf.keys())
        self._idf = {
            t: math.log(1 + (n - d + 0.5) / (d + 0.5)) for t, d in df.items()
        }

    def clause(self, clause_id: str) -> PolicyClause | None:
        return self._clauses.get(clause_id)

    def search(self, query: str, top_k: int = 5) -> tuple[ClauseHit, ...]:
        q_terms = set(tokenize(query))
        scored: list[tuple[float, str]] = []
        for cid, tf in self._tf.items():
            score = 0.0
            for t in q_terms:
                f = tf.get(t, 0)
                if not f:
                    continue
                norm = 1 - self._b + self._b * self._len[cid] / self._avg_len
                score += self._idf[t] * f * (self._k1 + 1) / (f + self._k1 * norm)
            if score > 0:
                scored.append((round(score, 6), cid))
        scored.sort(key=lambda s: (-s[0], s[1]))  # score desc, then clause_id: deterministic
        return tuple(
            ClauseHit(clause_id=cid, score=score, text=self._clauses[cid].text)
            for score, cid in scored[:top_k]
        )


def search_clauses(index: ClauseIndex, request: ClauseSearchRequest) -> ClauseSearchResponse:
    """Typed entry point. The standard wording applies to every policy in the
    pilot, so the policy id does not change the corpus. The entitlement gate has
    already run before this is called."""
    return ClauseSearchResponse(hits=index.search(request.query, request.top_k))


def ungrounded_clause_ids(
    citations: Iterable[Citation], retrieved_clause_ids: Iterable[str]
) -> list[str]:
    """Clause IDs cited but never retrieved. Non-empty means the output is rejected."""
    allowed = set(retrieved_clause_ids)
    return sorted(
        {c.ref_id for c in citations if c.kind == "clause" and c.ref_id not in allowed}
    )
