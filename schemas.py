"""
Pydantic schemas for the Hiring Risk Prediction API.

Defines request/response models with field validation and documentation.
"""

from pydantic import BaseModel, Field


class ResumeInput(BaseModel):
    """Request body for the /predict-risk endpoint."""

    resume_text: str = Field(
        ...,
        min_length=10,
        description="Raw text content extracted from a resume PDF or document.",
        examples=["John Doe\nSoftware Engineer at Google | Jan 2020 - Present\n..."],
    )


class ExtractedFeatures(BaseModel):
    """Structured features extracted from resume text."""

    years_of_experience: float = Field(
        ..., ge=0, description="Total years of professional experience."
    )
    number_of_jobs: int = Field(
        ..., ge=0, description="Total number of distinct job positions held."
    )
    skills_count: int = Field(
        ..., ge=0, description="Number of recognisable technical/professional skills."
    )
    job_switch_frequency: float = Field(
        ..., ge=0, description="Average number of job switches per year of experience."
    )


class ModelFeatures(BaseModel):
    """Features aligned to the trained ML model's input schema."""

    job_changes: int = Field(..., ge=0)
    avg_job_duration_years: float = Field(..., ge=0)
    career_gap_months: float = Field(..., ge=0)
    industry_switching: int = Field(..., ge=0, le=1)
    promotion_growth_rate: float = Field(..., ge=0, le=1)


class PredictionResponse(BaseModel):
    """Response body for the /predict-risk endpoint."""

    risk_score: float = Field(
        ..., ge=0, le=1, description="Probability of high hiring risk (0-1)."
    )
    risk_category: str = Field(
        ..., description="Risk bucket: Low, Medium, or High."
    )
    is_fresher: bool = Field(
        ..., description="Whether the candidate appears to have no work experience."
    )
    extracted_features: ExtractedFeatures
    model_features: ModelFeatures


class HealthResponse(BaseModel):
    """Response body for the /health endpoint."""

    status: str = "ok"
    model_loaded: bool = True


# ─── /analyze-candidate schemas ─────────────────────────────────


class CandidateAnalysisInput(BaseModel):
    """Request body for the /analyze-candidate endpoint."""

    resume_text: str = Field(
        ...,
        min_length=10,
        description="Raw text content extracted from a resume.",
        examples=["John Doe\nSoftware Engineer at Google | Jan 2020 - Present\n..."],
    )
    job_description: str = Field(
        ...,
        min_length=10,
        description="Job description / prompt to evaluate the candidate against.",
        examples=["Looking for a Senior Python Developer with 5+ years experience..."],
    )


class FitScoreResponse(BaseModel):
    """Structured fit-score result from the external DistilBERT API."""

    fit_score: float = Field(
        ..., ge=0, le=10,
        description="Composite candidate-job fit score (0-10).",
    )
    skills_matched: list[str] = Field(
        default_factory=list,
        description="Skills from the JD that matched the resume.",
    )
    similarity_score: float = Field(
        ..., ge=0, le=10,
        description="Semantic similarity between resume and JD (0-10).",
    )
    decision: str = Field(
        default="UNKNOWN",
        description="Screening decision: PASS, MAYBE, or REJECT.",
    )
    missing_critical: list[str] = Field(
        default_factory=list,
        description="Critical JD skills not found in the resume.",
    )
    error: str | None = Field(
        default=None,
        description="Error message if the external API call failed.",
    )


class CandidateAnalysisResponse(BaseModel):
    """Combined response for the /analyze-candidate endpoint."""

    # ── Risk prediction (local model) ──
    risk_score: float = Field(..., ge=0, le=1)
    risk_category: str
    is_fresher: bool

    extracted_features: ExtractedFeatures
    model_features: ModelFeatures

    # ── Fit score (external API) ──
    fit_score: FitScoreResponse


# ─── /rank-candidates schemas ───────────────────────────────────


class CandidateInput(BaseModel):
    """A single candidate entry for batch ranking."""

    id: str = Field(
        ...,
        description="Unique identifier for this candidate (e.g. filename or UUID).",
        examples=["candidate_001"],
    )
    resume_text: str = Field(
        ...,
        min_length=10,
        description="Raw text content extracted from the candidate's resume.",
    )
    job_description: str = Field(
        ...,
        min_length=10,
        description="Job description to evaluate the candidate against.",
    )


class RankCandidatesInput(BaseModel):
    """Request body for the /rank-candidates endpoint."""

    candidates: list[CandidateInput] = Field(
        ...,
        min_length=1,
        description="List of candidates to analyse and rank.",
    )


class RankedCandidateResponse(BaseModel):
    """A single candidate in the ranked output."""

    rank: int = Field(..., ge=1, description="1-based rank (1 = best).")
    id: str
    fit_score: float = Field(..., ge=0, le=10)
    risk_score: float = Field(..., ge=1, le=10)
    final_score: float = Field(
        ..., ge=1, le=10,
        description="Weighted score scaled to 1-10.",
    )
    explanation: str = Field(
        ...,
        description="Human-readable explanation of why this candidate was selected.",
    )


class RankCandidatesResponse(BaseModel):
    """Response body for the /rank-candidates endpoint."""

    total_evaluated: int = Field(
        ..., ge=0, description="Number of candidates that were scored.",
    )
    top_candidates: list[RankedCandidateResponse]
    unselected_candidates: list[RankedCandidateResponse]

