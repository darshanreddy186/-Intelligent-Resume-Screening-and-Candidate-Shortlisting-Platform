"""
FastAPI entrypoint for the Hiring Risk Prediction API.

Endpoints
---------
    POST /predict-risk       — Analyse resume text and return risk prediction.
    POST /analyze-candidate  — Combined risk + fit-score analysis.
    POST /rank-candidates    — Batch analyse & rank multiple candidates.
    GET  /health             — Liveness/readiness check.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from feature_extraction import extract_all_features
from explanation import CandidateContext, generate_explanation
from fit_score_service import check_external_health, get_fit_score, is_api_available
from ranking import rank_candidates
from risk_model import (
    FRESHER_RISK_SCORE,
    categorise_risk,
    is_model_loaded,
    load_model,
    predict_risk,
)
from schemas import (
    CandidateAnalysisInput,
    CandidateAnalysisResponse,
    ExtractedFeatures,
    FitScoreResponse,
    HealthResponse,
    ModelFeatures,
    PredictionResponse,
    RankCandidatesInput,
    RankCandidatesResponse,
    RankedCandidateResponse,
    ResumeInput,
)

# ─── Logging ────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
)
log = logging.getLogger("hiring_risk_api")


# ─── Application lifespan ──────────────────────────────────────
@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Load the ML model once at startup."""
    log.info("Loading ML model …")
    try:
        load_model()
        log.info("Model ready.")
    except FileNotFoundError as exc:
        log.error("Model loading failed: %s", exc)
    yield


app = FastAPI(
    title="Hiring Risk Prediction API",
    version="3.0.0",
    description=(
        "Analyse resume text to predict hiring risk (local ML model), "
        "candidate-job fit (external DistilBERT API), "
        "and rank multiple candidates."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ─── Helpers ────────────────────────────────────────────────────


def _calibrate_risk(
    base_risk: float,
    model_features: dict,
    extracted: dict,
) -> float:
    """Calibrate the ML model's raw probability into a meaningful 0-1 risk score.

    The base RandomForest model is poorly calibrated (outputs cluster around 0.03-0.14).
    This function layers domain-knowledge penalties and bonuses on top to produce
    scores that actually differentiate candidates.

    Parameters
    ----------
    base_risk : float
        Raw predict_proba output from the ML model (0-1, but usually very low).
    model_features : dict
        The 5 features fed to the ML model.
    extracted : dict
        User-facing features (years_of_experience, number_of_jobs, etc.).
    """
    penalty = 0.0

    gap = model_features["career_gap_months"]
    job_changes = model_features["job_changes"]
    avg_dur = model_features["avg_job_duration_years"]
    ind_switch = model_features["industry_switching"]
    promo_rate = model_features["promotion_growth_rate"]
    years_exp = extracted["years_of_experience"]
    switch_freq = extracted["job_switch_frequency"]

    # ── 1. Career gap penalty (graduated) ────────────────────────
    if gap > 24:
        penalty += 0.40       # 2+ years gap — very high risk
    elif gap > 12:
        penalty += 0.30       # 1-2 year gap — high risk
    elif gap > 6:
        penalty += 0.20       # 6-12 month gap — moderate risk
    elif gap > 3:
        penalty += 0.10       # 3-6 month gap — slight risk

    # ── 2. Job-hopping penalty (real jobs only, internships excluded) ──
    #    switch_freq = real_jobs / years_of_experience
    if switch_freq > 1.5:
        penalty += 0.30       # More than 1.5 jobs per year
    elif switch_freq > 1.0:
        penalty += 0.20       # More than 1 job per year
    elif switch_freq > 0.7:
        penalty += 0.08       # Slightly above average

    # ── 3. Short average tenure penalty ──────────────────────────
    if avg_dur < 1.0:
        penalty += 0.20       # Average job < 1 year
    elif avg_dur < 1.5:
        penalty += 0.10       # Average job < 1.5 years

    # ── 4. Industry switching penalty ────────────────────────────
    if ind_switch == 1:
        penalty += 0.15       # Switched between distinct industries

    # ── 5. Low experience penalty ────────────────────────────────
    if years_exp < 1.0:
        penalty += 0.15       # Less than 1 year total
    elif years_exp < 2.0:
        penalty += 0.08       # 1-2 years — entry level

    # ── 6. Promotion bonus (mitigating factor) ───────────────────
    #    Promotions indicate stability and growth — reduce risk
    if promo_rate > 0.3:
        penalty -= 0.10       # Strong promotion trajectory
    elif promo_rate > 0.15:
        penalty -= 0.05       # Some upward mobility

    # ── 7. Long stable tenure bonus ──────────────────────────────
    if avg_dur >= 3.0 and job_changes <= 3:
        penalty -= 0.05       # Long-tenured, stable career

    # Combine: use the higher of ML signal or heuristic signal.
    # This avoids double-counting when the model already captures the risk.
    heuristic_score = 0.05 + penalty   # small base + accumulated penalties
    calibrated = max(base_risk, heuristic_score)

    # Clamp to valid range
    return round(min(max(calibrated, 0.01), 0.99), 4)


def _run_risk_prediction(resume_text: str) -> dict:
    """Shared logic: feature extraction + risk scoring.

    Returns a dict with keys used by both /predict-risk and /analyze-candidate.
    """
    if not is_model_loaded():
        raise HTTPException(status_code=503, detail="Model not loaded.")

    try:
        result = extract_all_features(resume_text)
    except Exception as exc:
        log.exception("Feature extraction failed")
        raise HTTPException(status_code=422, detail=f"Feature extraction error: {exc}")

    model_features = result["model_features"]
    is_fresher = result["is_fresher"]

    if is_fresher:
        log.info("Fresher detected → default score %.1f", FRESHER_RISK_SCORE)
        risk_score = FRESHER_RISK_SCORE
    else:
        try:
            base_risk = predict_risk(model_features)
            risk_score = _calibrate_risk(base_risk, model_features, result["extracted"])
        except Exception as exc:
            log.exception("Model prediction failed")
            raise HTTPException(status_code=500, detail=f"Prediction error: {exc}")

    risk_category = categorise_risk(risk_score)
    log.info("Risk: %.4f (%s) | fresher=%s", risk_score, risk_category, is_fresher)

    return {
        "risk_score": risk_score,
        "risk_category": risk_category,
        "is_fresher": is_fresher,
        "extracted_features": ExtractedFeatures(**result["extracted"]),
        "model_features": ModelFeatures(**model_features),
    }


# ─── Endpoints ──────────────────────────────────────────────────


@app.post("/predict-risk", response_model=PredictionResponse)
async def predict_risk_endpoint(payload: ResumeInput) -> PredictionResponse:
    """Analyse resume text and return a hiring-risk prediction."""
    log.info("POST /predict-risk (%d chars)", len(payload.resume_text))
    data = _run_risk_prediction(payload.resume_text)
    return PredictionResponse(**data)


@app.post("/analyze-candidate", response_model=CandidateAnalysisResponse)
async def analyze_candidate_endpoint(
    payload: CandidateAnalysisInput,
) -> CandidateAnalysisResponse:
    """Combined analysis: local risk prediction + external fit score."""
    log.info(
        "POST /analyze-candidate (resume=%d chars, jd=%d chars)",
        len(payload.resume_text),
        len(payload.job_description),
    )

    # 1 — Local risk prediction
    risk_data = _run_risk_prediction(payload.resume_text)

    # 2 — External fit-score API
    try:
        fit_result = get_fit_score(payload.resume_text, payload.job_description)
    except Exception as exc:
        log.exception("Fit-score service call failed unexpectedly")
        fit_result = type("FallbackResult", (), {
            "fit_score": 0.0, "skills_matched": [], "similarity_score": 0.0,
            "decision": "UNKNOWN", "missing_critical": [],
            "error": f"Service error: {exc}",
        })()

    fit_response = FitScoreResponse(
        fit_score=fit_result.fit_score,
        skills_matched=fit_result.skills_matched,
        similarity_score=fit_result.similarity_score,
        decision=fit_result.decision,
        missing_critical=fit_result.missing_critical,
        error=fit_result.error,
    )

    return CandidateAnalysisResponse(
        **risk_data,
        fit_score=fit_response,
    )


@app.post("/rank-candidates", response_model=RankCandidatesResponse)
async def rank_candidates_endpoint(
    payload: RankCandidatesInput,
) -> RankCandidatesResponse:
    """Batch analyse and rank multiple candidates.

    For each candidate: compute risk (local model) + fit (external API),
    rank by weighted final score, and generate an explanation.
    """
    log.info("POST /rank-candidates (%d candidates)", len(payload.candidates))

    # Pre-flight: if the external API circuit breaker is already open, log once
    ext_available = is_api_available()
    if not ext_available:
        log.info("External fit-score API is unavailable (circuit breaker open) — skipping fit calls")

    scored: list[dict] = []
    # Side-dict keyed by candidate id — stores extra context for explanations
    context_map: dict[str, dict] = {}

    for entry in payload.candidates:
        # ── Risk prediction ──
        try:
            risk_data = _run_risk_prediction(entry.resume_text)
            risk_score = risk_data["risk_score"]
        except HTTPException:
            log.warning("Risk prediction failed for %s, skipping", entry.id)
            continue

        # ── Fit score ──
        try:
            fit_result = get_fit_score(entry.resume_text, entry.job_description)
            fit_score_val = fit_result.fit_score
            skills_matched = fit_result.skills_matched
            missing_critical = fit_result.missing_critical
            fit_decision = fit_result.decision
        except Exception as exc:
            log.warning("Fit-score failed for %s: %s — using 0.0", entry.id, exc)
            fit_score_val = 0.0
            skills_matched = []
            missing_critical = []
            fit_decision = "UNKNOWN"

        scored.append({
            "id": entry.id,
            "fit_score": fit_score_val,
            "risk_score": risk_score,
        })

        # Stash the full context for explanation generation
        ef = risk_data["extracted_features"]
        mf = risk_data["model_features"]
        context_map[entry.id] = {
            "risk_category": risk_data["risk_category"],
            "is_fresher": risk_data["is_fresher"],
            "years_of_experience": ef.years_of_experience,
            "number_of_jobs": ef.number_of_jobs,
            "skills_count": ef.skills_count,
            "job_switch_frequency": ef.job_switch_frequency,
            "avg_job_duration_years": mf.avg_job_duration_years,
            "career_gap_months": mf.career_gap_months,
            "industry_switching": mf.industry_switching,
            "promotion_growth_rate": mf.promotion_growth_rate,
            "skills_matched": skills_matched,
            "missing_critical": missing_critical,
            "fit_decision": fit_decision,
        }

    # ── Rank ──
    ranked_top, ranked_unselected = rank_candidates(scored)

    # ── Build response with explanations ──
    def to_1_to_10(val: float) -> float:
        """Convert a 0-1 score to the 1-10 display scale."""
        return max(1.0, round(val * 10, 1))

    def _build_response_list(cand_list):
        res = []
        for c in cand_list:
            ctx_data = context_map.get(c.id, {})
            # fit_score is already on 1-10 scale from the external API
            fit_10 = round(c.fit_score, 1)
            risk_10 = to_1_to_10(c.risk_score)
            final_10 = to_1_to_10(c.final_score)

            explanation = generate_explanation(CandidateContext(
                candidate_id=c.id,
                risk_score=risk_10,
                risk_category=ctx_data.get("risk_category", "Medium"),
                fit_score=fit_10,
                final_score=final_10,
                rank=c.rank,
                years_of_experience=ctx_data.get("years_of_experience", 0.0),
                number_of_jobs=ctx_data.get("number_of_jobs", 0),
                skills_count=ctx_data.get("skills_count", 0),
                job_switch_frequency=ctx_data.get("job_switch_frequency", 0.0),
                avg_job_duration_years=ctx_data.get("avg_job_duration_years", 0.0),
                career_gap_months=ctx_data.get("career_gap_months", 0.0),
                industry_switching=ctx_data.get("industry_switching", 0),
                promotion_growth_rate=ctx_data.get("promotion_growth_rate", 0.0),
                skills_matched=ctx_data.get("skills_matched", []),
                missing_critical=ctx_data.get("missing_critical", []),
                fit_decision=ctx_data.get("fit_decision", "UNKNOWN"),
                is_fresher=ctx_data.get("is_fresher", False),
            ))

            res.append(RankedCandidateResponse(
                rank=c.rank,
                id=c.id,
                fit_score=fit_10,
                risk_score=risk_10,
                final_score=final_10,
                explanation=explanation,
            ))
        return res

    top = _build_response_list(ranked_top)
    unselected = _build_response_list(ranked_unselected)

    return RankCandidatesResponse(
        total_evaluated=len(scored),
        top_candidates=top,
        unselected_candidates=unselected,
    )


@app.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    """Liveness / readiness probe."""
    return HealthResponse(status="ok", model_loaded=is_model_loaded())

