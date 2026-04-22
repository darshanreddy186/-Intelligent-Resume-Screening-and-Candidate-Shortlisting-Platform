"""
Risk prediction model wrapper.

Loads the trained hiring-risk model and exposes a prediction function.
"""

from __future__ import annotations

import logging
from pathlib import Path

import joblib
import pandas as pd

log = logging.getLogger(__name__)

MODEL_PATH = Path(__file__).parent / "hiring_risk_model.pkl"

MODEL_FEATURES: list[str] = [
    "job_changes",
    "avg_job_duration_years",
    "career_gap_months",
    "industry_switching",
    "promotion_growth_rate",
]

FRESHER_RISK_SCORE: float = 0.5

_model = None


def load_model() -> None:
    """Load the model from disk into module-level cache."""
    global _model
    if _model is not None:
        return
    if not MODEL_PATH.exists():
        raise FileNotFoundError(f"Model file not found: {MODEL_PATH}")
    _model = joblib.load(MODEL_PATH)
    log.info("Model loaded from %s", MODEL_PATH)


def is_model_loaded() -> bool:
    return _model is not None


def predict_risk(features: dict) -> float:
    """Return probability of high hiring risk (0-1)."""
    if _model is None:
        raise RuntimeError("Model not loaded. Call load_model() first.")
    missing = set(MODEL_FEATURES) - set(features.keys())
    if missing:
        raise ValueError(f"Missing model features: {missing}")
    row = [[features[col] for col in MODEL_FEATURES]]
    df = pd.DataFrame(row, columns=MODEL_FEATURES)
    score = _model.predict_proba(df)[0][1]
    return round(float(score), 4)


def categorise_risk(score: float) -> str:
    """Map numeric risk score to category."""
    if score < 0.2:
        return "Low"
    if score < 0.5:
        return "Medium"
    return "High"
