"""
Fit-score service — calls the external DistilBERT screening API.

The external API (deployed via ngrok) accepts PDF files + a job description
and returns semantic similarity scores + skill matching.

Since our backend works with raw resume text, this service generates a
minimal PDF in-memory before sending it to the external endpoint.

Includes a circuit-breaker that trips after repeated failures so batch
operations don't waste minutes retrying a dead endpoint.

Public API
----------
    get_fit_score(resume_text, job_description) -> FitScoreResult
    check_external_health() -> dict
    is_api_available() -> bool          # fast circuit-breaker check
    reset_circuit_breaker() -> None     # manual reset
"""

from __future__ import annotations

import io
import logging
import os
import time
from dataclasses import dataclass, field
from typing import Any

import requests
import urllib3
from fpdf import FPDF
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

# Suppress InsecureRequestWarning for ngrok dev endpoints
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

log = logging.getLogger(__name__)

# ─── Configuration ──────────────────────────────────────────────

EXTERNAL_API_BASE = os.getenv(
    "FIT_SCORE_API_URL",
    "https://headwear-jingle-unpaid.ngrok-free.dev",
)
SCREEN_ENDPOINT = f"{EXTERNAL_API_BASE}/screen"
HEALTH_ENDPOINT = f"{EXTERNAL_API_BASE}/health"

REQUEST_TIMEOUT = 30           # seconds per attempt (reduced from 120)
MAX_RETRIES = 2                # retries per call (reduced from 3)
BACKOFF_FACTOR = 1.0           # exponential backoff multiplier

NGROK_HEADERS = {"ngrok-skip-browser-warning": "true"}

# ─── Circuit breaker state ──────────────────────────────────────
# After CIRCUIT_BREAKER_THRESHOLD consecutive failures the breaker
# "opens" and all subsequent calls return instantly with an error
# for CIRCUIT_BREAKER_COOLDOWN seconds before allowing a re-probe.

CIRCUIT_BREAKER_THRESHOLD = 2        # failures before tripping
CIRCUIT_BREAKER_COOLDOWN = 300       # seconds to stay open (5 min)

_cb_failure_count: int = 0
_cb_open_since: float | None = None  # timestamp when breaker tripped


def is_api_available() -> bool:
    """Fast check — returns False when the circuit breaker is open."""
    global _cb_open_since, _cb_failure_count

    if _cb_open_since is None:
        return True

    elapsed = time.time() - _cb_open_since
    if elapsed >= CIRCUIT_BREAKER_COOLDOWN:
        log.info("Circuit breaker cooldown elapsed (%.0fs) → half-open, allowing probe", elapsed)
        _cb_open_since = None
        _cb_failure_count = 0
        return True

    return False


def reset_circuit_breaker() -> None:
    """Manually reset the circuit breaker (e.g. after updating the URL)."""
    global _cb_failure_count, _cb_open_since
    _cb_failure_count = 0
    _cb_open_since = None
    log.info("Circuit breaker manually reset")


def _record_failure() -> None:
    """Record a failure and potentially open the circuit breaker."""
    global _cb_failure_count, _cb_open_since
    _cb_failure_count += 1
    if _cb_failure_count >= CIRCUIT_BREAKER_THRESHOLD and _cb_open_since is None:
        _cb_open_since = time.time()
        log.warning(
            "Circuit breaker OPEN after %d consecutive failures — "
            "skipping external API calls for %ds",
            _cb_failure_count, CIRCUIT_BREAKER_COOLDOWN,
        )


def _record_success() -> None:
    """Record a success and close the circuit breaker."""
    global _cb_failure_count, _cb_open_since
    _cb_failure_count = 0
    _cb_open_since = None


# ─── Data container ─────────────────────────────────────────────

@dataclass
class FitScoreResult:
    """Structured result returned by get_fit_score()."""

    fit_score: float = 0.0
    skills_matched: list[str] = field(default_factory=list)
    similarity_score: float = 0.0
    decision: str = "UNKNOWN"
    missing_critical: list[str] = field(default_factory=list)
    raw_response: dict[str, Any] | None = None
    error: str | None = None


# ─── HTTP session with automatic retries ────────────────────────

def _build_session() -> requests.Session:
    """Create a requests Session with retry + backoff on transient errors."""
    session = requests.Session()
    retry_strategy = Retry(
        total=MAX_RETRIES,
        backoff_factor=BACKOFF_FACTOR,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET", "POST"],
        raise_on_status=False,
    )
    adapter = HTTPAdapter(max_retries=retry_strategy)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    return session


_session = _build_session()


# ─── PDF generation (in-memory) ─────────────────────────────────

def _text_to_pdf_bytes(text: str) -> bytes:
    """Convert plain text into a minimal PDF in memory."""
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    pdf.set_font("Helvetica", size=9)

    # Effective width = page width minus left+right margins
    effective_w = pdf.w - pdf.l_margin - pdf.r_margin

    for line in text.split("\n"):
        clean = line.strip()
        if not clean:
            pdf.ln(4)
            continue
        try:
            pdf.multi_cell(w=effective_w, h=4, text=clean)
        except Exception:
            # Fallback: truncate overly long tokens
            pdf.multi_cell(w=effective_w, h=4, text=clean[:200])

    return bytes(pdf.output())


# ─── Core function ──────────────────────────────────────────────

def get_fit_score(resume_text: str, job_description: str) -> FitScoreResult:
    """Call the external DistilBERT API and return a structured fit score.

    Parameters
    ----------
    resume_text : str
        Raw resume content (plain text).
    job_description : str
        The job description / prompt to match against.

    Returns
    -------
    FitScoreResult
        Always returns a result; on failure the ``error`` field is set.
    """
    # ── Circuit breaker fast-exit ──
    if not is_api_available():
        msg = (
            f"External API circuit breaker is OPEN "
            f"(tripped {CIRCUIT_BREAKER_COOLDOWN}s ago). Skipping call."
        )
        log.debug(msg)
        return FitScoreResult(error=msg)

    log.info(
        "Calling external fit-score API (resume=%d chars, jd=%d chars)",
        len(resume_text),
        len(job_description),
    )

    # --- Build multipart payload ---
    pdf_bytes = _text_to_pdf_bytes(resume_text)
    files = [("files", ("resume.pdf", io.BytesIO(pdf_bytes), "application/pdf"))]
    data = {"jd": job_description}

    # --- Send with manual retry loop (on top of urllib3 retries) ---
    last_error: str | None = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            log.debug("Attempt %d/%d", attempt, MAX_RETRIES)
            resp = _session.post(
                SCREEN_ENDPOINT,
                files=files,
                data=data,
                headers=NGROK_HEADERS,
                timeout=REQUEST_TIMEOUT,
                verify=False,
            )

            if resp.status_code != 200:
                last_error = f"HTTP {resp.status_code}: {resp.text[:300]}"
                log.warning("Attempt %d failed: %s", attempt, last_error)
                # Reset BytesIO cursor for next attempt
                files = [("files", ("resume.pdf", io.BytesIO(pdf_bytes), "application/pdf"))]
                time.sleep(BACKOFF_FACTOR ** attempt)
                continue

            _record_success()
            return _parse_response(resp.json())

        except requests.exceptions.Timeout:
            last_error = f"Timeout after {REQUEST_TIMEOUT}s (attempt {attempt})"
            log.warning(last_error)
        except requests.exceptions.ConnectionError as exc:
            last_error = f"Connection error: {exc} (attempt {attempt})"
            log.warning(last_error)
        except Exception as exc:
            last_error = f"Unexpected error: {exc} (attempt {attempt})"
            log.exception(last_error)

        # Reset file cursor for retry
        files = [("files", ("resume.pdf", io.BytesIO(pdf_bytes), "application/pdf"))]
        time.sleep(BACKOFF_FACTOR ** attempt)

    # All retries exhausted
    log.error("All %d attempts to external API failed", MAX_RETRIES)
    _record_failure()
    return FitScoreResult(error=last_error)


# ─── Response parsing ───────────────────────────────────────────

def _parse_response(data: dict[str, Any]) -> FitScoreResult:
    """Extract structured fields from the external API's JSON response."""
    results = data.get("results", [])

    if not results:
        log.warning("External API returned no results")
        return FitScoreResult(
            raw_response=data,
            error="External API returned no candidate results.",
        )

    # Take the first (and only) candidate result
    candidate = results[0]

    # Handle both new ("score") and old ("composite_score") field names
    raw_score = candidate.get("score") or candidate.get("composite_score", 0.0)
    log.info("Parsed fit score: %s (raw keys: %s)", raw_score, list(candidate.keys()))

    # Handle both new ("matched_skills") and old ("skill_matches") field names
    matched = candidate.get("matched_skills", [])
    if not matched and candidate.get("skill_matches"):
        matched = [
            m.get("jd_skill", m.get("resume_skill", ""))
            if isinstance(m, dict) else m
            for m in candidate["skill_matches"]
        ]

    # Scale from 0-1 → 1-10:  0 maps to 1, 1 maps to 10
    scaled_score = float(raw_score) * 9.0 + 1.0
    scaled_score = min(max(scaled_score, 1.0), 10.0)  # clamp to [1, 10]

    return FitScoreResult(
        fit_score=round(scaled_score, 1),
        skills_matched=matched,
        similarity_score=round(float(candidate.get("semantic_score", 0.0)), 4),
        decision=candidate.get("decision", "UNKNOWN"),
        missing_critical=candidate.get("missing_critical", []),
        raw_response=data,
    )


# ─── Health check helper ────────────────────────────────────────

def check_external_health() -> dict[str, Any]:
    """Probe the external API's /health endpoint."""
    try:
        resp = _session.get(
            HEALTH_ENDPOINT, headers=NGROK_HEADERS, timeout=10,
            verify=False,
        )
        if resp.status_code == 200:
            _record_success()
            return {"reachable": True, "status_code": resp.status_code, "body": resp.json()}
        else:
            _record_failure()
            return {"reachable": False, "status_code": resp.status_code}
    except Exception as exc:
        _record_failure()
        return {"reachable": False, "error": str(exc)}
