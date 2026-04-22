import streamlit as st
import pandas as pd
import re
import joblib
import tempfile
import logging
from datetime import datetime
from dateutil.relativedelta import relativedelta
import pdfplumber

# ==============================
# LOGGING SETUP
# ==============================
logging.basicConfig(level=logging.DEBUG, format="%(levelname)s | %(message)s")
log = logging.getLogger("ResumeParser")

# Suppress noisy pdfminer/pdfplumber debug output
for noisy_logger in ["pdfminer", "pdfplumber", "pdfminer.pdfpage",
                     "pdfminer.pdfinterp", "pdfminer.pdfdocument",
                     "pdfminer.converter", "pdfminer.cmapdb"]:
    logging.getLogger(noisy_logger).setLevel(logging.WARNING)

# ==============================
# LOAD MODEL
# ==============================
model = joblib.load("hiring_risk_model.pkl")
MODEL_FEATURES = ['job_changes', 'avg_job_duration_years', 'career_gap_months',
                   'industry_switching', 'promotion_growth_rate']

# ==============================
# UI CONFIG
# ==============================
st.set_page_config(page_title="Hiring Risk Predictor", layout="wide")
st.title("🚀 Hiring Risk Prediction System")
st.write("Upload up to 10 resumes (PDF) to evaluate hiring risk")

uploaded_files = st.file_uploader("Upload Resumes", type=["pdf"], accept_multiple_files=True)

# ==============================
# 1. PDF TEXT EXTRACTION
# ==============================
def extract_text(file):
    """Extract and clean text from PDF using pdfplumber."""
    with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
        tmp.write(file.read())
        tmp_path = tmp.name

    text = ""
    with pdfplumber.open(tmp_path) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text()
            if page_text:
                text += page_text + "\n"

    # Normalize whitespace and dashes
    text = re.sub(r'[ \t]+', ' ', text)
    text = text.replace("–", "-").replace("—", "-").replace("−", "-")
    log.debug("Extracted text length: %d chars", len(text))
    return text


# ==============================
# 2. DATE PARSING UTILITIES
# ==============================
MONTH_MAP = {
    'jan': 1, 'january': 1, 'feb': 2, 'february': 2, 'mar': 3, 'march': 3,
    'apr': 4, 'april': 4, 'may': 5, 'jun': 6, 'june': 6,
    'jul': 7, 'july': 7, 'aug': 8, 'august': 8, 'sep': 9, 'sept': 9, 'september': 9,
    'oct': 10, 'october': 10, 'nov': 11, 'november': 11, 'dec': 12, 'december': 12,
}

def parse_single_date(raw: str) -> datetime | None:
    """Parse a single date string into a datetime object."""
    raw = raw.strip().lower()

    if raw in ('present', 'current', 'now', 'ongoing', 'till date', 'till now'):
        return datetime.now()

    # Format: Jan 2020 / January 2020
    m = re.match(r'([a-z]+)\s*(\d{4})', raw)
    if m:
        month = MONTH_MAP.get(m.group(1))
        year = int(m.group(2))
        if month and 1980 <= year <= datetime.now().year + 1:
            return datetime(year, month, 1)

    # Format: 01/2020 or 01-2020
    m = re.match(r'(\d{1,2})[/\-](\d{4})', raw)
    if m:
        month, year = int(m.group(1)), int(m.group(2))
        if 1 <= month <= 12 and 1980 <= year <= datetime.now().year + 1:
            return datetime(year, month, 1)

    # Format: 2020 (year only)
    m = re.match(r'^(\d{4})$', raw)
    if m:
        year = int(m.group(1))
        if 1980 <= year <= datetime.now().year + 1:
            return datetime(year, 1, 1)

    return None


def extract_date_range(text: str):
    """Extract (start_date, end_date) from a date range string."""
    # Split on common separators
    parts = re.split(r'\s*[-–—to]+\s*', text.strip(), maxsplit=1)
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


# ==============================
# 3. EXPERIENCE PARSING
# ==============================
# Regex patterns for date ranges in resumes
DATE_RANGE_PATTERN = re.compile(
    r'('
    r'(?:(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\s+\d{4}'
    r'|\d{1,2}[/\-]\d{4}'
    r'|\d{4})'
    r'\s*[-–—to]+\s*'
    r'(?:(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\s+\d{4}'
    r'|\d{1,2}[/\-]\d{4}'
    r'|\d{4}'
    r'|[Pp]resent|[Cc]urrent|[Nn]ow|[Oo]ngoing|[Tt]ill\s+[Dd]ate|[Tt]ill\s+[Nn]ow)'
    r')',
    re.IGNORECASE
)

ROLE_KEYWORDS = [
    'intern', 'trainee', 'junior', 'associate', 'analyst', 'developer', 'engineer',
    'designer', 'consultant', 'specialist', 'coordinator', 'executive', 'officer',
    'administrator', 'assistant', 'manager', 'director', 'lead', 'head', 'senior',
    'principal', 'architect', 'scientist', 'researcher', 'professor', 'lecturer',
    'supervisor', 'technician', 'operator', 'programmer', 'tester', 'qa', 'devops',
    'accountant', 'auditor', 'nurse', 'doctor', 'physician', 'pharmacist',
    'vp', 'cto', 'ceo', 'cfo', 'coo', 'president', 'founder', 'co-founder',
    'full stack', 'frontend', 'backend', 'data', 'machine learning', 'ai',
    'software', 'hardware', 'network', 'security', 'cloud', 'sales', 'marketing',
    'product', 'project', 'program', 'scrum', 'agile',
]

SECTION_HEADERS = {
    'education', 'skills', 'certifications', 'projects', 'awards', 'languages',
    'summary', 'objective', 'profile', 'contact', 'references', 'hobbies',
    'interests', 'achievements', 'publications', 'personal', 'declaration',
    'academic', 'qualification', 'training', 'courses', 'volunteer',
}


def is_role_line(line: str) -> bool:
    """Check if a line looks like a job role/title."""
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
    """
    Parse resume text to extract structured job experiences.
    Returns list of dicts with company, role, start, end.
    """
    lines = text.split('\n')
    jobs = []

    for i, line in enumerate(lines):
        line_stripped = line.strip()
        if not line_stripped:
            continue

        # Find date ranges in this line
        date_matches = DATE_RANGE_PATTERN.findall(line_stripped)
        if not date_matches:
            continue

        date_str = date_matches[0]
        start_dt, end_dt = extract_date_range(date_str)
        if not start_dt or not end_dt:
            continue

        # Remove the date range from the line to get remaining text
        remaining = DATE_RANGE_PATTERN.sub('', line_stripped).strip()
        remaining = re.sub(r'[|,\-]+$', '', remaining).strip()
        remaining = re.sub(r'^[|,\-]+', '', remaining).strip()

        role = ""
        company = ""

        # Strategy 1: Line has pipe separator (e.g. "Company | Role | Date")
        if '|' in line_stripped:
            parts = [p.strip() for p in line_stripped.split('|')]
            # Remove the part that contains the date
            non_date_parts = [p for p in parts if not DATE_RANGE_PATTERN.search(p)]
            if len(non_date_parts) >= 2:
                company = non_date_parts[0]
                role = non_date_parts[1]
            elif len(non_date_parts) == 1:
                company = non_date_parts[0]

        # Strategy 2: Check previous line for role
        if not role:
            for offset in range(1, min(4, i + 1)):
                prev = lines[i - offset].strip()
                if prev and is_role_line(prev):
                    role = prev
                    break

        # Strategy 3: Check next line for role
        if not role:
            for offset in range(1, min(3, len(lines) - i)):
                nxt = lines[i + offset].strip()
                if nxt and is_role_line(nxt):
                    role = nxt
                    break

        # Use remaining text as company if not set
        if not company and remaining:
            company = remaining

        # If we still don't have a role, use remaining text
        if not role and remaining:
            role = remaining

        # Skip if we have no useful info beyond dates
        if not role and not company:
            continue

        # Filter out career breaks / sabbaticals / non-job entries
        # Check current line, role, company, AND nearby lines (the break
        # label like "Career Break" is often on a separate line from the dates)
        context_lines = [role, company, line_stripped]
        for offset in range(1, min(4, i + 1)):
            context_lines.append(lines[i - offset].strip())
        for offset in range(1, min(3, len(lines) - i)):
            context_lines.append(lines[i + offset].strip())
        combined_text = " ".join(context_lines).lower()

        non_job_keywords = [
            "career break", "sabbatical", "gap year", "career gap",
            "unemployed", "job search", "upskilling", "personal break",
            "maternity", "paternity", "leave of absence", "travel break",
            "study break", "freelance break",
        ]
        is_non_job = any(kw in combined_text for kw in non_job_keywords)
        if is_non_job:
            log.debug("  Skipping non-job entry: '%s' (career break/gap)", role or company)
            continue

        job = {
            "company": company if company else "Unknown",
            "role": role if role else "Unknown",
            "start": start_dt,
            "end": end_dt,
        }
        jobs.append(job)

    # Deduplicate by date range (same start+end = same job)
    seen = set()
    unique_jobs = []
    for j in jobs:
        key = (j["start"].year, j["start"].month, j["end"].year, j["end"].month)
        if key not in seen:
            seen.add(key)
            unique_jobs.append(j)

    # Sort by start date
    unique_jobs.sort(key=lambda x: x["start"])

    log.debug("Parsed %d unique jobs:", len(unique_jobs))
    for j in unique_jobs:
        log.debug("  %s at %s | %s - %s",
                  j["role"], j["company"],
                  j["start"].strftime("%b %Y"), j["end"].strftime("%b %Y"))

    return unique_jobs


# ==============================
# 4. INDUSTRY DETECTION
# ==============================
INDUSTRY_KEYWORDS = {
    "IT": ["software", "developer", "devops", "backend", "frontend",
           "full stack", "fullstack", "qa", "automation", "python", "java",
           "javascript", "programmer", "data scientist", "data analyst",
           "data engineer", "machine learning", "cloud", "cyber",
           "it ", "sre", "web", "software engineer", "web developer",
           "computer", "information technology"],
    "Finance": ["bank", "finance", "financial", "accounting", "accountant",
                "auditor", "cfo", "trading", "investment", "insurance",
                "wealth", "asset", "portfolio", "fintech"],
    "Healthcare": ["health", "medical", "hospital", "nurse", "doctor", "pharma",
                   "clinical", "healthcare", "physician", "biotech", "bio"],
    "Marketing": ["marketing", "seo", "digital marketing", "content", "brand",
                  "advertising", "media", "creative", "communications"],
    "HR": ["hr", "recruitment", "recruiter", "talent", "human resources",
           "personnel", "staffing", "workforce"],
    "Sales": ["sales", "business development", "account executive", "revenue",
              "client relations", "customer success"],
    "Education": ["teacher", "professor", "lecturer", "tutor", "academic",
                  "university", "school", "education", "training"],
    "Manufacturing": ["manufacturing", "production", "plant", "factory",
                      "assembly", "supply chain", "logistics", "warehouse",
                      "mechanical", "automobile", "automotive", "civil",
                      "electrical engineer", "industrial", "construction"],
    "Consulting": ["consultant", "consulting", "advisory", "strategy"],
    "Telecom": ["telecom", "telecommunications", "network engineer"],
}


def detect_industry(role: str, company: str) -> str:
    """Detect industry using longest-keyword-match strategy.

    Prefers the most specific match, so 'mechanical engineer' matches
    'mechanical' (Manufacturing, 10 chars) over 'engineer' (IT, 8 chars).
    """
    combined = (role + " " + company).lower()
    best_industry = "Other"
    best_keyword_len = 0
    for industry, keywords in INDUSTRY_KEYWORDS.items():
        for kw in keywords:
            if kw in combined and len(kw) > best_keyword_len:
                best_keyword_len = len(kw)
                best_industry = industry
    return best_industry


# ==============================
# 5. COMPUTE FEATURES
# ==============================
def compute_features(jobs: list[dict], text: str) -> dict:
    """
    Compute all 5 features from parsed job experiences.
    Returns dict matching model's expected feature names.
    Returns all zeros if no jobs found (fresher).
    """
    # --- Fresher: no jobs → all zeros ---
    if not jobs:
        log.debug("No jobs found → returning zero features (fresher)")
        return {
            "job_changes": 0,
            "avg_job_duration_years": 0,
            "career_gap_months": 0,
            "industry_switching": 0,
            "promotion_growth_rate": 0,
        }

    # --- job_changes ---
    job_changes = len(jobs)
    log.debug("job_changes = %d", job_changes)

    # --- avg_job_duration_years ---
    durations_months = []
    for j in jobs:
        delta = relativedelta(j["end"], j["start"])
        months = delta.years * 12 + delta.months
        months = max(months, 1)  # at least 1 month
        durations_months.append(months)
        log.debug("  Job '%s' duration: %d months", j["role"], months)

    if durations_months:
        avg_duration_years = round(sum(durations_months) / len(durations_months) / 12, 2)
    else:
        avg_duration_years = 1.0
    avg_duration_years = max(avg_duration_years, 0.08)  # floor at ~1 month
    log.debug("avg_job_duration_years = %.2f", avg_duration_years)

    # --- career_gap_months ---
    # Gaps ≤ 1 month are treated as 0 because at monthly date granularity,
    # ending in Feb and starting in Mar is a seamless transition (no real gap).
    total_gap_months = 0
    if len(jobs) >= 2:
        sorted_jobs = sorted(jobs, key=lambda x: x["start"])
        for i in range(len(sorted_jobs) - 1):
            prev_end = sorted_jobs[i]["end"]
            next_start = sorted_jobs[i + 1]["start"]
            if next_start > prev_end:
                gap = relativedelta(next_start, prev_end)
                gap_months = gap.years * 12 + gap.months
                # Skip gaps of 1 month — at monthly granularity this is
                # back-to-back employment (e.g. end Feb, start Mar)
                if gap_months <= 1:
                    log.debug("  Gap between job %d and %d: %d month (back-to-back, ignored)", i, i + 1, gap_months)
                    continue
                log.debug("  Gap between job %d and %d: %d months", i, i + 1, gap_months)
                total_gap_months += gap_months
    total_gap_months = max(total_gap_months, 0)
    log.debug("career_gap_months = %d", total_gap_months)

    # --- industry_switching ---
    industries = set()
    for j in jobs:
        ind = detect_industry(j["role"], j["company"])
        industries.add(ind)
        log.debug("  Job '%s' -> industry: %s", j["role"], ind)
    # Remove "Other" for comparison (if there are known industries)
    known = industries - {"Other"}
    industry_switching = 1 if len(known) >= 2 else 0
    log.debug("industry_switching = %d (industries: %s)", industry_switching, known)

    # --- promotion_growth_rate ---
    promotion_growth_rate = compute_promotion_growth(jobs, text)
    log.debug("promotion_growth_rate = %.2f", promotion_growth_rate)

    return {
        "job_changes": job_changes,
        "avg_job_duration_years": avg_duration_years,
        "career_gap_months": total_gap_months,
        "industry_switching": industry_switching,
        "promotion_growth_rate": promotion_growth_rate,
    }


# ==============================
# PROMOTION GROWTH RATE
# ==============================
SENIORITY = {
    'intern': 1, 'trainee': 1,
    'junior': 2, 'associate': 2.5,
    'developer': 3, 'engineer': 3, 'analyst': 3, 'designer': 3,
    'consultant': 3, 'specialist': 3, 'programmer': 3, 'tester': 3,
    'senior': 4, 'lead': 4.5, 'principal': 4.5, 'staff': 4.5, 'architect': 4.5,
    'manager': 5, 'supervisor': 5,
    'senior manager': 5.5, 'director': 6, 'senior director': 6.5,
    'vp': 7, 'executive': 7, 'cto': 7.5, 'ceo': 8, 'cfo': 7.5, 'coo': 7.5,
    'president': 8, 'founder': 8, 'co-founder': 8,
}


def get_seniority_score(title: str) -> float | None:
    """Get seniority score using 3-tier priority:

    1. Compound titles (e.g. "senior manager") — checked first, longest match wins
    2. Seniority modifiers (e.g. "junior", "senior") — override base roles
       because "Junior Developer" should score lower than "Developer"
    3. Base roles (e.g. "developer", "analyst") — fallback when no modifier present
    """
    title_lower = title.lower().strip()

    # --- Tier 1: Compound titles (longest match first) ---
    compound = {k: v for k, v in SENIORITY.items() if ' ' in k}
    for key in sorted(compound, key=len, reverse=True):
        if key in title_lower:
            return compound[key]

    # --- Tier 2: Seniority modifiers (always override base roles) ---
    # "junior developer" → junior (2), NOT developer (3)
    # "senior analyst"   → senior (4), NOT analyst (3)
    modifiers = {
        'intern': 1, 'trainee': 1,
        'junior': 2,
        'senior': 4,
        'lead': 4.5, 'principal': 4.5, 'staff': 4.5,
    }
    for mod, score in modifiers.items():
        if mod in title_lower:
            return score

    # --- Tier 3: Base roles (no modifier present) ---
    base_roles = {k: v for k, v in SENIORITY.items()
                  if ' ' not in k and k not in modifiers}
    for role, score in base_roles.items():
        if role in title_lower:
            return score

    return None


def compute_promotion_growth(jobs: list[dict], text: str) -> float:
    """Compute promotion growth rate = promotions / total_years."""
    if not jobs:
        return 0.0

    text_lower = text.lower()

    # Explicit promotion mentions
    promo_keywords = ["promoted", "promotion", "advanced to", "elevated to"]
    promo_mentions = sum(1 for kw in promo_keywords if kw in text_lower)

    # Get seniority scores for each job
    scores = []
    for j in jobs:
        s = get_seniority_score(j["role"])
        if s is not None:
            scores.append(s)

    # Count promotions (increases in seniority)
    promotions = 0
    if len(scores) >= 2:
        for i in range(1, len(scores)):
            if scores[i] > scores[i - 1]:
                promotions += 1

    promotions += promo_mentions

    # Total career span in years
    if len(jobs) >= 2:
        earliest = min(j["start"] for j in jobs)
        latest = max(j["end"] for j in jobs)
        delta = relativedelta(latest, earliest)
        total_years = delta.years + delta.months / 12
        total_years = max(total_years, 1.0)
    else:
        total_years = max(1.0, (jobs[0]["end"] - jobs[0]["start"]).days / 365.25)
        total_years = max(total_years, 1.0)

    rate = round(promotions / total_years, 2)
    rate = max(rate, 0.0)
    rate = min(rate, 1.0)  # cap at 1.0
    return rate


# ==============================
# 6. VALIDATION
# ==============================
def validate_features(features: dict) -> dict:
    """Validate and fix feature values before sending to model."""
    f = features.copy()
    f["job_changes"] = max(int(f.get("job_changes", 0)), 0)
    f["avg_job_duration_years"] = max(float(f.get("avg_job_duration_years", 0)), 0)
    f["career_gap_months"] = max(float(f.get("career_gap_months", 0)), 0)
    f["industry_switching"] = int(f.get("industry_switching", 0)) if f.get("industry_switching") in (0, 1) else 0
    f["promotion_growth_rate"] = max(float(f.get("promotion_growth_rate", 0.0)), 0.0)
    return f


# ==============================
# 6b. FRESHER DETECTION
# ==============================
FRESHER_RISK_SCORE = 0.5


def is_fresher(jobs: list[dict], features: dict) -> bool:
    """Detect if candidate is a fresher (no work experience).

    A candidate is a fresher if:
    - No valid job entries were parsed, OR
    - All extracted features are effectively zero
    """
    if not jobs or len(jobs) == 0:
        return True

    all_zero = (
        features["job_changes"] == 0
        and features["avg_job_duration_years"] == 0
        and features["career_gap_months"] == 0
        and features["industry_switching"] == 0
        and features["promotion_growth_rate"] == 0
    )
    return all_zero


# ==============================
# 7. PREDICT RISK
# ==============================
def predict_risk(features: dict) -> float:
    """Run model prediction. Returns probability of high risk."""
    X = pd.DataFrame([[features[col] for col in MODEL_FEATURES]], columns=MODEL_FEATURES)
    score = model.predict_proba(X)[0][1]
    return round(float(score), 4)


def get_category(score: float) -> str:
    if score < 0.2:
        return "Low"
    elif score < 0.5:
        return "Medium"
    else:
        return "High"


# ==============================
# 8. MAIN STREAMLIT UI
# ==============================
if st.button("🔍 Analyze Resumes"):
    if not uploaded_files:
        st.warning("⚠️ Please upload at least one resume")
    else:
        results = []
        for file in uploaded_files[:10]:
            st.subheader(f"📄 {file.name}")

            # Step 1: Extract text
            text = extract_text(file)
            with st.expander("📝 Raw Text Preview"):
                st.text(text[:800])

            # Step 2: Parse experience
            jobs = parse_experience(text)
            with st.expander("🏢 Parsed Experience"):
                if jobs:
                    for j in jobs:
                        st.write(f"**{j['role']}** at {j['company']} "
                                 f"({j['start'].strftime('%b %Y')} - {j['end'].strftime('%b %Y')})")
                else:
                    st.write("No structured experience found")

            # Step 3: Compute features
            features = compute_features(jobs, text)
            features = validate_features(features)
            st.write("📋 **Extracted Features:**", features)

            # Step 4: Fresher check → predict
            fresher = is_fresher(jobs, features)
            if fresher:
                log.info("Fresher detected → assigning default risk score %.1f", FRESHER_RISK_SCORE)
                score = FRESHER_RISK_SCORE
                category = get_category(score)
                st.info("🎓 **Fresher detected** — no work experience found. "
                        f"Default risk score: {score}")
            else:
                log.info("Experienced candidate → using ML model")
                score = predict_risk(features)
                category = get_category(score)

            color = {"Low": "🟢", "Medium": "🟡", "High": "🔴"}.get(category, "⚪")
            st.write(f"{color} **Risk Score:** {score} ({category})")

            results.append({
                "Candidate": file.name,
                "Risk Score": score,
                "Risk Category": category,
                "Fresher": "Yes" if fresher else "No",
                **features,
            })

        # ==============================
        # RESULTS TABLE
        # ==============================
        if results:
            st.divider()
            df = pd.DataFrame(results).sort_values(by="Risk Score")

            st.subheader("📊 Results Summary")
            st.dataframe(df, use_container_width=True)

            st.subheader("📈 Risk Visualization")
            for _, row in df.iterrows():
                label = f"{row['Candidate']} ({row['Risk Category']})"
                if row.get("Fresher") == "Yes":
                    label += " 🎓"
                st.write(label)
                st.progress(min(float(row["Risk Score"]), 1.0))

            best = df.iloc[0]
            st.success(f"🏆 Best Candidate: {best['Candidate']} (Lowest Risk: {best['Risk Score']})")