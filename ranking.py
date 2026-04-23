"""
Candidate ranking engine.

Computes a weighted final score from fit-score and risk-score,
then returns the top candidates sorted by that score.

Formula
-------
    final_score = (FIT_WEIGHT * fit_score) + (RISK_WEIGHT * (1 - risk_score))

Public API
----------
    rank_candidates(candidates) -> tuple[list[RankedCandidate], list[RankedCandidate]]
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

log = logging.getLogger(__name__)

# ─── Tunable weights ────────────────────────────────────────────

FIT_WEIGHT: float = 0.7
RISK_WEIGHT: float = 0.3
TOP_N: int = 6          # return at most this many candidates


# ─── Data container ─────────────────────────────────────────────

@dataclass
class RankedCandidate:
    """A single ranked result."""

    id: str
    fit_score: float
    risk_score: float
    final_score: float
    rank: int


# ─── Core ranking logic ─────────────────────────────────────────

def compute_final_score(fit_score: float, risk_score: float) -> float:
    """Weighted combination: higher is better.

    ``fit_score``  — higher means better job fit   (0-10)
    ``risk_score`` — higher means *more* risk      (0-1)

    We normalise fit_score to 0-1 internally and invert risk
    so that low-risk candidates score higher.
    """
    fit_norm = fit_score / 10.0   # normalise 1-10 → 0-1
    return round(
        (FIT_WEIGHT * fit_norm) + (RISK_WEIGHT * (1.0 - risk_score)),
        4,
    )


def rank_candidates(
    candidates: list[dict],
    top_n: int = TOP_N,
) -> tuple[list[RankedCandidate], list[RankedCandidate]]:
    """Score, sort, and return the top *top_n* candidates and the rest.

    Parameters
    ----------
    candidates : list[dict]
        Each dict must have keys: ``id``, ``fit_score``, ``risk_score``.
    top_n : int
        Maximum number of candidates to return (default 6).

    Returns
    -------
    tuple[list[RankedCandidate], list[RankedCandidate]]
        (top_candidates, unselected_candidates) sorted descending by ``final_score``.
    """
    scored: list[RankedCandidate] = []

    for c in candidates:
        cid = c["id"]
        fit = float(c["fit_score"])
        risk = float(c["risk_score"])
        final = compute_final_score(fit, risk)

        scored.append(RankedCandidate(
            id=cid,
            fit_score=fit,
            risk_score=risk,
            final_score=final,
            rank=0,  # assigned after sorting
        ))

    # Sort descending by final_score
    scored.sort(key=lambda x: x.final_score, reverse=True)

    # Assign 1-based ranks to all
    for idx, candidate in enumerate(scored, start=1):
        candidate.rank = idx

    top = scored[:top_n]
    unselected = scored[top_n:]

    log.info(
        "Ranked %d candidates → returning top %d and %d unselected",
        len(scored),
        len(top),
        len(unselected),
    )
    return top, unselected
