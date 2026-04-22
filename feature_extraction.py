"""
Feature extraction from resume text.

Extracts structured features using regex-based NLP:
  - Job history parsing (dates, roles, companies)
  - Industry detection
  - Promotion growth tracking
  - Aggregated features for the ML model

Public API
----------
    extract_all_features(resume_text: str) -> dict
"""

from __future__ import annotations

import logging
import re
from datetime import datetime
from typing import Optional

from dateutil.relativedelta import relativedelta

log = logging.getLogger(__name__)

# ─────────────────────────────────────────────
# Constants
# ─────────────────────────────────────────────

MONTH_MAP: dict[str, int] = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3,
    "apr": 4, "april": 4, "may": 5, "jun": 6, "june": 6,
    "jul": 7, "july": 7, "aug": 8, "august": 8, "sep": 9, "sept": 9,
    "september": 9, "oct": 10, "october": 10, "nov": 11, "november": 11,
    "dec": 12, "december": 12,
}

DATE_RANGE_PATTERN = re.compile(
    r"("
    r"(?:(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|"
    r"Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|"
    r"Dec(?:ember)?)\s+\d{4}|\d{1,2}[/\-]\d{4}|\d{4})"
    r"\s*[-–—to]+\s*"
    r"(?:(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|"
    r"Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|"
    r"Dec(?:ember)?)\s+\d{4}|\d{1,2}[/\-]\d{4}|\d{4}"
    r"|[Pp]resent|[Cc]urrent|[Nn]ow|[Oo]ngoing|[Tt]ill\s+[Dd]ate|[Tt]ill\s+[Nn]ow)"
    r")",
    re.IGNORECASE,
)

ROLE_KEYWORDS: list[str] = [
    "intern", "trainee", "junior", "associate", "analyst", "developer",
    "engineer", "designer", "consultant", "specialist", "coordinator",
    "executive", "officer", "administrator", "assistant", "manager",
    "director", "lead", "head", "senior", "principal", "architect",
    "scientist", "researcher", "professor", "lecturer", "supervisor",
    "technician", "operator", "programmer", "tester", "qa", "devops",
    "accountant", "auditor", "nurse", "doctor", "physician", "pharmacist",
    "vp", "cto", "ceo", "cfo", "coo", "president", "founder", "co-founder",
    "full stack", "frontend", "backend", "data", "machine learning", "ai",
    "software", "hardware", "network", "security", "cloud", "sales",
    "marketing", "product", "project", "program", "scrum", "agile",
]

SECTION_HEADERS: set[str] = {
    "education", "skills", "certifications", "projects", "awards",
    "languages", "summary", "objective", "profile", "contact",
    "references", "hobbies", "interests", "achievements", "publications",
    "personal", "declaration", "academic", "qualification", "training",
    "courses", "volunteer",
}

INDUSTRY_KEYWORDS: dict[str, list[str]] = {
    "IT": [
        "software", "developer", "devops", "backend", "frontend",
        "full stack", "fullstack", "qa", "automation", "python", "java",
        "javascript", "programmer", "data scientist", "data analyst",
        "data engineer", "machine learning", "cloud", "cyber", "it ",
        "sre", "web", "software engineer", "web developer", "computer",
        "information technology",
    ],
    "Finance": [
        "bank", "finance", "financial", "accounting", "accountant",
        "auditor", "cfo", "trading", "investment", "insurance", "wealth",
        "asset", "portfolio", "fintech",
    ],
    "Healthcare": [
        "health", "medical", "hospital", "nurse", "doctor", "pharma",
        "clinical", "healthcare", "physician", "biotech", "bio",
    ],
    "Marketing": [
        "marketing", "seo", "digital marketing", "content", "brand",
        "advertising", "media", "creative", "communications",
    ],
    "HR": [
        "hr", "recruitment", "recruiter", "talent", "human resources",
        "personnel", "staffing", "workforce",
    ],
    "Sales": [
        "sales", "business development", "account executive", "revenue",
        "client relations", "customer success",
    ],
    "Education": [
        "teacher", "professor", "lecturer", "tutor", "academic",
        "university", "school", "education", "training",
    ],
    "Manufacturing": [
        "manufacturing", "production", "plant", "factory", "assembly",
        "supply chain", "logistics", "warehouse", "mechanical",
        "automobile", "automotive", "civil", "electrical engineer",
        "industrial", "construction",
    ],
    "Consulting": ["consultant", "consulting", "advisory", "strategy"],
    "Telecom": ["telecom", "telecommunications", "network engineer"],
}

SENIORITY: dict[str, float] = {
    "intern": 1, "trainee": 1,
    "junior": 2, "associate": 2.5,
    "developer": 3, "engineer": 3, "analyst": 3, "designer": 3,
    "consultant": 3, "specialist": 3, "programmer": 3, "tester": 3,
    "senior": 4, "lead": 4.5, "principal": 4.5, "staff": 4.5,
    "architect": 4.5,
    "manager": 5, "supervisor": 5,
    "senior manager": 5.5, "director": 6, "senior director": 6.5,
    "vp": 7, "executive": 7, "cto": 7.5, "ceo": 8, "cfo": 7.5,
    "coo": 7.5, "president": 8, "founder": 8, "co-founder": 8,
}

NON_JOB_KEYWORDS: list[str] = [
    "career break", "sabbatical", "gap year", "career gap",
    "unemployed", "job search", "upskilling", "personal break",
    "maternity", "paternity", "leave of absence", "travel break",
    "study break", "freelance break",
]

INTERNSHIP_KEYWORDS: list[str] = [
    "intern", "internship", "trainee", "apprentice", "co-op",
]


def _is_internship(job: dict, max_months: int = 6) -> bool:
    """Return True if the job looks like a short internship/traineeship."""
    role_lower = job["role"].lower()
    if not any(kw in role_lower for kw in INTERNSHIP_KEYWORDS):
        return False
    dur_months = max((job["end"] - job["start"]).days / 30.44, 0)
    return dur_months <= max_months

# Broad skill bank for counting recognisable skills in resume text.
SKILL_BANK: set[str] = {
    # Programming languages
    "python", "java", "javascript", "typescript", "c++", "c#", "go",
    "ruby", "rust", "kotlin", "swift", "scala", "r", "matlab", "php",
    "perl", "sql", "html", "css", "bash", "shell",
    # Frameworks & libraries
    "react", "angular", "vue", "django", "flask", "fastapi", "spring",
    "node.js", "express", "next.js", "tensorflow", "pytorch", "keras",
    "pandas", "numpy", "scikit-learn", "spark", "hadoop",
    # Cloud & DevOps
    "aws", "azure", "gcp", "docker", "kubernetes", "terraform",
    "jenkins", "ci/cd", "git", "linux", "ansible",
    # Data & ML
    "machine learning", "deep learning", "nlp", "computer vision",
    "data analysis", "data engineering", "etl", "power bi", "tableau",
    # Databases
    "mysql", "postgresql", "mongodb", "redis", "elasticsearch",
    "oracle", "cassandra", "dynamodb",
    # Soft / domain
    "project management", "agile", "scrum", "jira", "leadership",
    "communication", "team management", "problem solving",
}

# ─────────────────────────────────────────────
# Date utilities
# ─────────────────────────────────────────────


def parse_single_date(raw: str) -> Optional[datetime]:
    """Parse a single date string (e.g. 'Jan 2020', 'Present') into datetime."""
    raw = raw.strip().lower()

    if raw in ("present", "current", "now", "ongoing", "till date", "till now"):
        return datetime.now()

    # Jan 2020 / January 2020
    m = re.match(r"([a-z]+)\s*(\d{4})", raw)
    if m:
        month = MONTH_MAP.get(m.group(1))
        year = int(m.group(2))
        if month and 1980 <= year <= datetime.now().year + 1:
            return datetime(year, month, 1)

    # 01/2020 or 01-2020
    m = re.match(r"(\d{1,2})[/\-](\d{4})", raw)
    if m:
        month, year = int(m.group(1)), int(m.group(2))
        if 1 <= month <= 12 and 1980 <= year <= datetime.now().year + 1:
            return datetime(year, month, 1)

    # Year only
    m = re.match(r"^(\d{4})$", raw)
    if m:
        year = int(m.group(1))
        if 1980 <= year <= datetime.now().year + 1:
            return datetime(year, 1, 1)

    return None


def extract_date_range(text: str) -> tuple[Optional[datetime], Optional[datetime]]:
    """Extract (start, end) from a date range string like 'Jan 2020 - Present'."""
    parts = re.split(r"\s*[-–—to]+\s*", text.strip(), maxsplit=1)
    if len(parts) == 2:
        start = parse_single_date(parts[0])
        end = parse_single_date(parts[1])
        if start and end:
            return start, end
    elif len(parts) == 1:
        d = parse_single_date(parts[0])
        if d:
            return d, d
    return None, None


# ─────────────────────────────────────────────
# Job parsing
# ─────────────────────────────────────────────


def _is_role_line(line: str) -> bool:
    """Heuristic check whether *line* looks like a job title."""
    lower = line.lower().strip()
    if not lower or len(lower) < 3 or len(lower) > 80:
        return False
    if lower in SECTION_HEADERS:
        return False
    words = lower.split()
    if len(words) > 10:
        return False
    return any(kw in lower for kw in ROLE_KEYWORDS)


def parse_experience(text: str) -> list[dict]:
    """Parse resume text into a list of job entries by extracting all dates."""
    jobs: list[dict] = []

    matches = list(DATE_RANGE_PATTERN.finditer(text))
    
    for i, match in enumerate(matches):
        date_str = match.group(0)
        start_dt, end_dt = extract_date_range(date_str)
        if not start_dt or not end_dt:
            continue
            
        start_idx = 0 if i == 0 else matches[i-1].end()
        end_idx = match.start()
        
        context_before = text[max(start_idx, end_idx - 200): end_idx].strip()
        parts = [p.strip() for p in re.split(r'[\n|]', context_before) if p.strip()]
        
        role = ""
        company = ""
        
        for part in reversed(parts):
            if _is_role_line(part):
                role = part
                break
                
        if not role and parts:
            fallback_phrase = parts[-1]
            if len(fallback_phrase) < 100:
                role = fallback_phrase

        context_after_idx = len(text) if i == len(matches) - 1 else matches[i+1].start()
        
        immediate_context = (context_before[-50:] + " " + text[match.end(): min(context_after_idx, match.end() + 50)]).lower()
        if any(kw in immediate_context for kw in NON_JOB_KEYWORDS):
            log.debug("Skipping non-job entry: '%s'", role or company)
            continue

        jobs.append({
            "company": company or "Unknown",
            "role": role or "Unknown",
            "start": start_dt,
            "end": end_dt,
        })

    # De-duplicate by date range
    seen: set[tuple[int, int, int, int]] = set()
    unique_jobs: list[dict] = []
    for j in jobs:
        key = (j["start"].year, j["start"].month, j["end"].year, j["end"].month)
        if key not in seen:
            seen.add(key)
            unique_jobs.append(j)

    unique_jobs.sort(key=lambda x: x["start"])
    log.debug("Parsed %d unique jobs", len(unique_jobs))
    return unique_jobs


# ─────────────────────────────────────────────
# Industry detection
# ─────────────────────────────────────────────


def detect_industry(role: str, company: str) -> str:
    """Longest-keyword-match industry classifier."""
    combined = (role + " " + company).lower()
    best_industry = "Other"
    best_len = 0
    for industry, keywords in INDUSTRY_KEYWORDS.items():
        for kw in keywords:
            if kw in combined and len(kw) > best_len:
                best_len = len(kw)
                best_industry = industry
    return best_industry


# ─────────────────────────────────────────────
# Seniority & promotion tracking
# ─────────────────────────────────────────────


def _get_seniority_score(title: str) -> Optional[float]:
    """3-tier seniority scorer: compound → modifier → base role."""
    title_lower = title.lower().strip()

    # Tier 1: compound titles
    compound = {k: v for k, v in SENIORITY.items() if " " in k}
    for key in sorted(compound, key=len, reverse=True):
        if key in title_lower:
            return compound[key]

    # Tier 2: seniority modifiers
    modifiers = {
        "intern": 1, "trainee": 1, "junior": 2,
        "senior": 4, "lead": 4.5, "principal": 4.5, "staff": 4.5,
    }
    for mod, score in modifiers.items():
        if mod in title_lower:
            return score

    # Tier 3: base roles
    base_roles = {k: v for k, v in SENIORITY.items() if " " not in k and k not in modifiers}
    for role, score in base_roles.items():
        if role in title_lower:
            return score

    return None


def _compute_promotion_growth(jobs: list[dict], text: str) -> float:
    """promotions / total_career_years, capped at 1.0."""
    if not jobs:
        return 0.0

    text_lower = text.lower()
    promo_keywords = ["promoted", "promotion", "advanced to", "elevated to"]
    promo_mentions = sum(1 for kw in promo_keywords if kw in text_lower)

    scores = [s for j in jobs if (s := _get_seniority_score(j["role"])) is not None]

    promotions = 0
    if len(scores) >= 2:
        for idx in range(1, len(scores)):
            if scores[idx] > scores[idx - 1]:
                promotions += 1
    promotions += promo_mentions

    if len(jobs) >= 2:
        earliest = min(j["start"] for j in jobs)
        latest = max(j["end"] for j in jobs)
        delta = relativedelta(latest, earliest)
        total_years = max(delta.years + delta.months / 12, 1.0)
    else:
        total_years = max((jobs[0]["end"] - jobs[0]["start"]).days / 365.25, 1.0)

    return min(round(promotions / total_years, 2), 1.0)


# ─────────────────────────────────────────────
# Skills counting
# ─────────────────────────────────────────────


def count_skills(text: str) -> int:
    """Count how many recognised skills appear in the resume text."""
    text_lower = text.lower()
    return sum(1 for skill in SKILL_BANK if skill in text_lower)


# ─────────────────────────────────────────────
# Feature computation (model-aligned)
# ─────────────────────────────────────────────

_ZERO_MODEL_FEATURES: dict[str, int | float] = {
    "job_changes": 0,
    "avg_job_duration_years": 0.0,
    "career_gap_months": 0,
    "industry_switching": 0,
    "promotion_growth_rate": 0.0,
}


def compute_model_features(jobs: list[dict], text: str) -> dict:
    """Compute the 5 features expected by the trained model.

    Returns all-zero features when no jobs are found (fresher).
    """
    if not jobs:
        log.debug("No jobs found → fresher defaults")
        return dict(_ZERO_MODEL_FEATURES)

    # Separate internships from real jobs for accurate metrics
    real_jobs = [j for j in jobs if not _is_internship(j)]
    internships = [j for j in jobs if _is_internship(j)]

    if not real_jobs:
        # All entries are internships → treat as fresher-like
        log.debug("Only internships found → fresher-like defaults")
        return dict(_ZERO_MODEL_FEATURES)

    # job_changes — only count real jobs (internships are expected short stints)
    job_changes = len(real_jobs)

    # avg_job_duration_years — only from real jobs
    durations = []
    for j in real_jobs:
        delta = relativedelta(j["end"], j["start"])
        months = max(delta.years * 12 + delta.months, 1)
        durations.append(months)
    avg_duration_years = max(round(sum(durations) / len(durations) / 12, 2), 0.08)

    # career_gap_months (gaps <= 1 month are treated as seamless)
    # Consider all jobs (including internships) for gap detection
    total_gap = 0
    if len(jobs) >= 2:
        sorted_jobs = sorted(jobs, key=lambda x: x["start"])
        for idx in range(len(sorted_jobs) - 1):
            prev_end = sorted_jobs[idx]["end"]
            next_start = sorted_jobs[idx + 1]["start"]
            if next_start > prev_end:
                gap = relativedelta(next_start, prev_end)
                gap_months = gap.years * 12 + gap.months
                if gap_months > 1:
                    total_gap += gap_months

    # industry_switching — only from real jobs
    industries = {detect_industry(j["role"], j["company"]) for j in real_jobs} - {"Other"}
    industry_switching = 1 if len(industries) >= 2 else 0

    # promotion_growth_rate
    promotion_growth_rate = _compute_promotion_growth(jobs, text)

    return {
        "job_changes": job_changes,
        "avg_job_duration_years": avg_duration_years,
        "career_gap_months": max(total_gap, 0),
        "industry_switching": industry_switching,
        "promotion_growth_rate": promotion_growth_rate,
    }


def validate_model_features(features: dict) -> dict:
    """Clamp and type-cast features before feeding them to the model."""
    f = features.copy()
    f["job_changes"] = max(int(f.get("job_changes", 0)), 0)
    f["avg_job_duration_years"] = max(float(f.get("avg_job_duration_years", 0)), 0)
    f["career_gap_months"] = max(float(f.get("career_gap_months", 0)), 0)
    f["industry_switching"] = (
        int(f.get("industry_switching", 0))
        if f.get("industry_switching") in (0, 1)
        else 0
    )
    f["promotion_growth_rate"] = max(float(f.get("promotion_growth_rate", 0.0)), 0.0)
    return f


# ─────────────────────────────────────────────
# High-level feature extraction (public API)
# ─────────────────────────────────────────────


def extract_all_features(resume_text: str) -> dict:
    """Extract both user-facing features and model-aligned features.

    Returns
    -------
    dict with keys:
        jobs           – list of parsed job dicts
        extracted      – high-level structured features
        model_features – features matching the trained model's schema
        is_fresher     – bool
    """
    text = _normalise_text(resume_text)
    jobs = parse_experience(text)
    model_features = compute_model_features(jobs, text)
    model_features = validate_model_features(model_features)

    # --- Structured (user-facing) features ---
    parsed_years = 0.0
    if jobs:
        earliest = min(j["start"] for j in jobs)
        latest = max(j["end"] for j in jobs)
        parsed_years = (latest - earliest).days / 365.25

    explicit_years = _extract_explicit_years(text)
    years_of_exp = round(max(parsed_years, explicit_years), 1)

    # For user-facing stats, count real jobs (exclude internships)
    real_jobs = [j for j in jobs if not _is_internship(j)]
    number_of_jobs = len(real_jobs)
    
    # Fallback: if jobs couldn't be parsed but experience is stated
    if number_of_jobs == 0 and years_of_exp > 0:
        number_of_jobs = max(1, int(round(years_of_exp / 2.5)))
        model_features["job_changes"] = number_of_jobs
        model_features["avg_job_duration_years"] = round(years_of_exp / number_of_jobs, 2)

    skills = count_skills(text)
    switch_freq = (
        round(number_of_jobs / years_of_exp, 2) if years_of_exp > 0 else 0.0
    )

    is_fresher = _detect_fresher(jobs, model_features, years_of_exp)

    return {
        "jobs": jobs,
        "extracted": {
            "years_of_experience": years_of_exp,
            "number_of_jobs": number_of_jobs,
            "skills_count": skills,
            "job_switch_frequency": switch_freq,
        },
        "model_features": model_features,
        "is_fresher": is_fresher,
    }


# ─────────────────────────────────────────────
# Internal helpers
# ─────────────────────────────────────────────


def _normalise_text(text: str) -> str:
    """Collapse whitespace and normalise dashes."""
    text = re.sub(r"[ \t]+", " ", text)
    return text.replace("\u2013", "-").replace("\u2014", "-").replace("\u2212", "-")


def _detect_fresher(jobs: list[dict], features: dict, years_of_exp: float) -> bool:
    """A candidate is a fresher if no jobs were parsed/synthesized and experience is 0."""
    if years_of_exp >= 1.0:
        return False
    if not jobs and years_of_exp == 0.0:
        return True
    return all(
        features[k] == 0
        for k in (
            "job_changes", "avg_job_duration_years", "career_gap_months",
            "industry_switching", "promotion_growth_rate",
        )
    )

def _extract_explicit_years(text: str) -> float:
    """Extract explicit mentions of years of experience, e.g., '3+ years of experience'."""
    pattern = r"(\d+(?:\.\d+)?)\+?\s*(?:years?|yrs?)(?:\s+of)?\s+experience"
    matches = re.findall(pattern, text, re.IGNORECASE)
    if not matches:
        return 0.0
    try:
        # Take the maximum mentioned to be safe, filtering out absurd numbers like "100"
        years = [float(m) for m in matches if float(m) < 40]
        return max(years) if years else 0.0
    except Exception:
        return 0.0
