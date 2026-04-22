"""
Explainability engine for candidate ranking decisions.

Generates human-readable, rule-based explanations for why a candidate
was selected, using the full context available from feature extraction,
risk prediction, and fit-score analysis.

Public API
----------
    generate_explanation(context: CandidateContext) -> str
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

log = logging.getLogger(__name__)


# ─── Context container ─────────────────────────────────────────


@dataclass
class CandidateContext:
    """All signals available for building an explanation."""

    candidate_id: str

    # Scores
    risk_score: float = 0.0
    risk_category: str = "Medium"
    fit_score: float = 0.0
    final_score: float = 0.0
    rank: int = 0

    # Extracted features
    years_of_experience: float = 0.0
    number_of_jobs: int = 0
    skills_count: int = 0
    job_switch_frequency: float = 0.0

    # Model features
    avg_job_duration_years: float = 0.0
    career_gap_months: float = 0.0
    industry_switching: int = 0
    promotion_growth_rate: float = 0.0

    # Fit details (from external API)
    skills_matched: list[str] = field(default_factory=list)
    missing_critical: list[str] = field(default_factory=list)
    fit_decision: str = "UNKNOWN"

    # Meta
    is_fresher: bool = False


# ─── Rule-based explanation generator ───────────────────────────

# Thresholds (tunable)
_HIGH_EXP_YEARS = 3.0
_LOW_SWITCH_FREQ = 0.5          # switches per year
_SHORT_TENURE_YEARS = 1.0
_LONG_GAP_MONTHS = 6
_GOOD_FIT_SCORE = 5.0
_LOW_RISK_SCORE = 2.0
_HIGH_RISK_SCORE = 5.0


def generate_explanation(ctx: CandidateContext) -> str:
    """Build a concise, natural-language explanation for this candidate.

    The explanation covers four dimensions:
        1. Skill alignment
        2. Experience relevance
        3. Stability / risk reasoning
        4. Overall verdict
    """
    parts: list[str] = []

    # ── 1. Fresher short-circuit ──
    if ctx.is_fresher:
        parts.append(
            "This candidate appears to be a fresher with no prior work experience. "
            "A default moderate risk score has been assigned."
        )
        if ctx.skills_count > 0:
            parts.append(
                f"However, {ctx.skills_count} relevant skill(s) were detected in the resume, "
                "which may indicate academic or self-taught proficiency."
            )
        return " ".join(parts)

    # ── 2. Skill alignment ──
    parts.append(_skill_reasoning(ctx))

    # ── 3. Experience relevance ──
    parts.append(_experience_reasoning(ctx))

    # ── 4. Stability / risk ──
    parts.append(_risk_reasoning(ctx))

    # ── 5. Overall verdict ──
    parts.append(_verdict(ctx))

    return " ".join(p for p in parts if p)


# ─── Component generators ──────────────────────────────────────


def _skill_reasoning(ctx: CandidateContext) -> str:
    """Explain skill alignment with the job description."""
    segments: list[str] = []

    if ctx.skills_matched:
        skill_list = ", ".join(ctx.skills_matched[:8])  # cap display
        segments.append(
            f"This candidate demonstrates strong alignment with required skills "
            f"such as {skill_list}."
        )
    elif ctx.fit_score >= _GOOD_FIT_SCORE:
        segments.append(
            "The candidate shows good overall fit with the job description "
            "based on semantic similarity analysis."
        )
    elif ctx.skills_count > 0:
        segments.append(
            f"The resume mentions {ctx.skills_count} recognisable skill(s), "
            "though specific overlap with the job requirements could not be confirmed."
        )
    else:
        segments.append(
            "Limited skill information was extracted from the resume."
        )

    if ctx.missing_critical:
        missing = ", ".join(ctx.missing_critical[:5])
        segments.append(
            f"Notable gaps include: {missing}."
        )

    return " ".join(segments)


def _experience_reasoning(ctx: CandidateContext) -> str:
    """Explain experience depth and relevance."""
    yoe = ctx.years_of_experience
    n_jobs = ctx.number_of_jobs

    if yoe >= _HIGH_EXP_YEARS:
        base = (
            f"With {yoe:.1f} years of experience across {n_jobs} role(s), "
            f"the candidate brings substantial professional depth."
        )
    elif yoe > 0:
        base = (
            f"The candidate has {yoe:.1f} year(s) of experience across "
            f"{n_jobs} role(s)."
        )
    else:
        return ""

    # Promotion growth
    if ctx.promotion_growth_rate > 0.3:
        base += " A strong upward career trajectory is evident."
    elif ctx.promotion_growth_rate > 0:
        base += " There are signs of career progression."

    # Industry switching
    if ctx.industry_switching:
        base += (
            " The candidate has switched industries, which may indicate "
            "adaptability but could also mean less domain depth."
        )

    return base


def _risk_reasoning(ctx: CandidateContext) -> str:
    """Explain the risk assessment."""
    segments: list[str] = []

    # Overall risk level
    if ctx.risk_score < _LOW_RISK_SCORE:
        segments.append(
            f"The hiring risk is assessed as {ctx.risk_category.lower()} "
            f"(score: {ctx.risk_score:.2f})."
        )
    elif ctx.risk_score < _HIGH_RISK_SCORE:
        segments.append(
            f"A moderate hiring risk (score: {ctx.risk_score:.2f}) has been identified."
        )
    else:
        segments.append(
            f"The candidate presents a relatively high hiring risk "
            f"(score: {ctx.risk_score:.2f})."
        )

    # Stability signal: job switch frequency
    if ctx.job_switch_frequency <= _LOW_SWITCH_FREQ and ctx.avg_job_duration_years >= _SHORT_TENURE_YEARS:
        segments.append(
            f"A low job-switch frequency ({ctx.job_switch_frequency:.2f}/yr) "
            f"and average tenure of {ctx.avg_job_duration_years:.1f} years "
            f"indicate employment stability."
        )
    elif ctx.job_switch_frequency > _LOW_SWITCH_FREQ:
        segments.append(
            f"A job-switch frequency of {ctx.job_switch_frequency:.2f}/yr "
            f"suggests the candidate changes roles relatively often."
        )

    # Career gaps
    if ctx.career_gap_months > _LONG_GAP_MONTHS:
        segments.append(
            f"A cumulative career gap of {ctx.career_gap_months:.0f} months "
            f"was detected, which may warrant further discussion."
        )
    elif ctx.career_gap_months > 0:
        segments.append(
            f"A minor career gap of {ctx.career_gap_months:.0f} month(s) was noted."
        )

    return " ".join(segments)


def _verdict(ctx: CandidateContext) -> str:
    """One-line overall verdict."""
    if ctx.final_score >= 7.0:
        return "Overall, this candidate is a strong match for the position."
    if ctx.final_score >= 4.0:
        return "Overall, this candidate is a reasonable match and merits further evaluation."
    if ctx.final_score >= 2.0:
        return "Overall, this candidate shows some potential but may have gaps relative to the requirements."
    return "Overall, this candidate may not be the strongest fit for this particular role."
