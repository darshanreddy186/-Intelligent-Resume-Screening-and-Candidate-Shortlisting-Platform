# 🚀 HireIQ — Intelligent Resume Screening & Candidate Shortlisting Platform

An end-to-end hiring analytics platform that combines **local ML-based risk prediction**, **external AI-powered job-fit scoring**, and **intelligent ranking** to evaluate and shortlist candidates from resume PDFs.

---

## 📑 Table of Contents

- [Overview](#overview)
- [Architecture](#architecture)
- [Scoring System](#scoring-system)
  - [1. Risk Score](#1-risk-score-0-1-internally--1-10-displayed)
  - [2. Fit Score](#2-fit-score-1-10)
  - [3. Final Score](#3-final-score-1-10)
- [Feature Extraction Pipeline](#feature-extraction-pipeline)
- [Risk Calibration Engine](#risk-calibration-engine)
- [Ranking Algorithm](#ranking-algorithm)
- [AI Explanation Engine](#ai-explanation-engine)
- [Project Structure](#project-structure)
- [Tech Stack](#tech-stack)
- [Setup & Installation](#setup--installation)
- [API Endpoints](#api-endpoints)
- [Frontend](#frontend)

---

## Overview

HireIQ automates the candidate evaluation process by:

1. **Extracting structured data** from uploaded resume PDFs (job history, skills, experience)
2. **Predicting hiring risk** using a trained Random Forest model + domain-knowledge calibration
3. **Computing job-fit scores** via an external DistilBERT semantic screening API
4. **Ranking candidates** using a weighted combination of fit and risk
5. **Generating AI explanations** for each candidate's ranking decision

The platform supports both a **React frontend** (modern dashboard UI) and a **Streamlit app** (standalone analysis tool).

---

## Architecture

```
┌──────────────────┐      PDF Upload       ┌──────────────────────┐
│   React Frontend │ ───────────────────▶  │   FastAPI Backend    │
│   (Vite + React) │ ◀─────────────────── │   (main.py)          │
│   localhost:5173  │    JSON Response      │   localhost:8000     │
└──────────────────┘                       └──────────┬───────────┘
                                                      │
                                    ┌─────────────────┼─────────────────┐
                                    │                 │                 │
                            ┌───────▼──────┐  ┌──────▼───────┐ ┌──────▼───────┐
                            │   Feature    │  │  Risk Model  │ │  Fit Score   │
                            │  Extraction  │  │  (ML + Cal.) │ │  Service     │
                            │              │  │              │ │  (External)  │
                            └──────────────┘  └──────────────┘ └──────┬───────┘
                                                                      │
                                                              ┌───────▼───────┐
                                                              │  DistilBERT   │
                                                              │  API (Kaggle) │
                                                              │  via ngrok    │
                                                              └───────────────┘
```

---

## Scoring System

The platform computes **three scores** per candidate, all displayed on a **1–10 scale**:

### 1. Risk Score (0–1 internally → 1–10 displayed)

**What it measures:** The probability that a candidate poses a hiring risk (job-hopping, instability, career gaps).

**How it's computed:**

#### Step A: ML Model Prediction (Base Risk)

A **Random Forest Classifier** (`hiring_risk_model.pkl`) takes 5 extracted features and outputs a probability (0–1):

| Feature | Description | How It's Extracted |
|---|---|---|
| `job_changes` | Number of distinct job positions held (excluding short internships) | Count of parsed job entries with internships filtered out |
| `avg_job_duration_years` | Average tenure per job in years | Mean of all job durations; minimum floor of 0.08 (~1 month) |
| `career_gap_months` | Total months of unemployment gaps | Sum of gaps between consecutive jobs (gaps ≤ 1 month are ignored as seamless transitions) |
| `industry_switching` | Binary flag: switched between distinct industries | 1 if the candidate worked in ≥ 2 different industries (IT, Finance, Healthcare, etc.) |
| `promotion_growth_rate` | Promotions per year of career span, capped at 1.0 | (Seniority increases + explicit promotion mentions) ÷ total career years |

```
base_risk = model.predict_proba(features)[0][1]   # probability of "high risk" class
```

#### Step B: Domain-Knowledge Calibration

The raw model output is poorly calibrated (clusters around 0.03–0.14), so a **heuristic calibration layer** applies graduated penalties and bonuses:

| Factor | Condition | Penalty/Bonus |
|---|---|---|
| **Career Gap** | > 24 months | +0.40 |
| | 12–24 months | +0.30 |
| | 6–12 months | +0.20 |
| | 3–6 months | +0.10 |
| **Job Hopping** | Switch freq > 1.5/yr | +0.30 |
| | Switch freq > 1.0/yr | +0.20 |
| | Switch freq > 0.7/yr | +0.08 |
| **Short Tenure** | Avg duration < 1 year | +0.20 |
| | Avg duration < 1.5 years | +0.10 |
| **Industry Switch** | Switched industries | +0.15 |
| **Low Experience** | < 1 year total | +0.15 |
| | 1–2 years total | +0.08 |
| **Promotion Bonus** | Growth rate > 0.3 | **−0.10** |
| | Growth rate > 0.15 | **−0.05** |
| **Stability Bonus** | Avg tenure ≥ 3 yrs & ≤ 3 jobs | **−0.05** |

```
heuristic_score = 0.05 + accumulated_penalties
calibrated_risk = max(base_risk, heuristic_score)    # use higher signal
final_risk = clamp(calibrated_risk, 0.01, 0.99)
```

#### Step C: Risk Categories

| Risk Score | Category |
|---|---|
| < 0.2 | 🟢 **Low** |
| 0.2 – 0.5 | 🟡 **Medium** |
| ≥ 0.5 | 🔴 **High** |

#### Special Case: Freshers

Candidates with no work experience are assigned a default risk score of **0.5 (Medium)**.

---

### 2. Fit Score (1–10)

**What it measures:** How well the candidate's resume matches the job description (semantic similarity + skill overlap).

**How it's computed:**

The fit score comes from an **external DistilBERT-based screening API** hosted on Kaggle and tunneled via ngrok.

#### Pipeline:

1. **PDF Generation** — Resume text is converted to an in-memory PDF using `fpdf`
2. **API Call** — The PDF + job description are sent to the `/screen` endpoint
3. **Scoring** — The DistilBERT model computes:
   - **Semantic similarity** between the resume and job description
   - **Skill matching** — identifies matched, missing critical, and nice-to-have skills
   - **Composite score** — weighted combination of semantic + skill scores (1–10 scale)
4. **Decision** — The API classifies candidates as: `PASS`, `MAYBE`, or `REJECT`

#### Resilience Features:

| Feature | Details |
|---|---|
| **Retry Logic** | 2 retries with exponential backoff per call |
| **Circuit Breaker** | Opens after 2 consecutive failures; skips calls for 5 minutes, then half-opens for a probe |
| **Fallback** | When API is unavailable, fit score = 0 (displayed as "N/A") |
| **SSL Bypass** | SSL verification disabled for ngrok free-tier compatibility |

---

### 3. Final Score (1–10)

**What it measures:** A single composite score for ranking candidates — higher is better.

**Formula:**

```
fit_normalized  = fit_score / 10.0         # normalize 1-10 → 0-1
risk_inverted   = 1.0 - risk_score         # invert: low risk = high score

final_score = (0.7 × fit_normalized) + (0.3 × risk_inverted)
```

| Weight | Component | Rationale |
|---|---|---|
| **70%** | Fit Score | Job relevance is the primary selection criterion |
| **30%** | Risk (inverted) | Stability is important but secondary to skills |

The 0–1 final score is then scaled to **1–10** for display:
```
displayed_final = max(1.0, round(final_score × 10, 1))
```

---

## Feature Extraction Pipeline

The `feature_extraction.py` module processes raw resume text through multiple stages:

### 1. Text Normalization
- Collapses whitespace
- Normalizes Unicode dashes (en-dash, em-dash, minus sign → ASCII hyphen)

### 2. Job History Parsing
- **Date range detection** using regex: supports formats like `Jan 2020 - Present`, `01/2020 - 12/2022`, `2019 - 2021`
- **Role identification** using a keyword bank of 60+ job titles (intern, developer, manager, etc.)
- **Context analysis** — looks at surrounding lines to identify company and role
- **Non-job filtering** — skips career breaks, sabbaticals, maternity leave, etc.
- **Deduplication** — removes entries with identical date ranges

### 3. Internship Detection
Jobs matching internship keywords (`intern`, `trainee`, `apprentice`, `co-op`) with duration ≤ 6 months are classified as internships and **excluded from job-hopping metrics**.

### 4. Industry Classification
Uses a longest-keyword-match strategy across 10 industry categories:
- IT, Finance, Healthcare, Marketing, HR, Sales, Education, Manufacturing, Consulting, Telecom

### 5. Seniority & Promotion Tracking
A 3-tier scoring system maps job titles to seniority levels (1–8):

| Level | Titles |
|---|---|
| 1 | Intern, Trainee |
| 2 | Junior |
| 2.5 | Associate |
| 3 | Developer, Engineer, Analyst, Programmer |
| 4 | Senior |
| 4.5 | Lead, Principal, Staff, Architect |
| 5 | Manager, Supervisor |
| 5.5–6.5 | Senior Manager, Director, Senior Director |
| 7–8 | VP, CTO, CEO, Founder |

Promotions are counted as increases in seniority between consecutive roles, plus explicit mentions of "promoted", "promotion", "advanced to", or "elevated to" in the resume text.

### 6. Skills Counting
Scans resume text against a bank of 70+ recognized skills spanning programming languages, frameworks, cloud/DevOps tools, data/ML technologies, databases, and soft skills.

---

## Risk Calibration Engine

The calibration engine in `main.py` (`_calibrate_risk()`) addresses the Random Forest model's poor calibration by:

1. **Accumulating domain-specific penalties** based on career gaps, job-hopping frequency, short tenures, industry switches, and low experience
2. **Applying bonuses** for promotion growth and long stable tenures
3. **Taking the maximum** of the ML model's output and the heuristic score to avoid double-counting
4. **Clamping** the result to [0.01, 0.99]

This ensures that candidates with genuinely risky profiles (frequent job changes, large career gaps) receive appropriately high risk scores, even when the underlying model outputs are compressed.

---

## Ranking Algorithm

The ranking engine (`ranking.py`) processes all candidates through:

1. **Score Computation** — Each candidate gets a final score via the weighted formula
2. **Descending Sort** — Candidates are sorted by final score (highest first)
3. **Rank Assignment** — 1-based ranks assigned sequentially
4. **Split** — Top 6 candidates → "Top Candidates", remainder → "Other Candidates"

---

## AI Explanation Engine

The `explanation.py` module generates human-readable explanations covering four dimensions:

1. **Skill Alignment** — Matched skills, missing critical skills, semantic similarity
2. **Experience Relevance** — Years of experience, number of roles, promotion trajectory
3. **Stability / Risk** — Job-switch frequency, average tenure, career gaps, industry switching
4. **Overall Verdict** — One-line summary based on final score thresholds:
   - ≥ 7.0: "Strong match"
   - ≥ 4.0: "Reasonable match, merits evaluation"
   - ≥ 2.0: "Shows potential but may have gaps"
   - < 2.0: "May not be the strongest fit"

---

## Project Structure

```
├── main.py                    # FastAPI backend — API endpoints, risk calibration
├── app.py                     # Streamlit standalone app (legacy/alternative UI)
├── ngrok.py                   # Streamlit client for the external screening API
├── risk_model.py              # ML model loader & prediction wrapper
├── feature_extraction.py      # Resume parsing, feature extraction, skill counting
├── fit_score_service.py       # External DistilBERT API client with circuit breaker
├── ranking.py                 # Candidate ranking engine (weighted scoring)
├── explanation.py             # Rule-based AI explanation generator
├── schemas.py                 # Pydantic request/response models
├── hiring_risk_model.pkl      # Trained Random Forest model
│
├── frontend/                  # React frontend (Vite)
│   ├── src/
│   │   ├── App.jsx            # Main app with state management
│   │   ├── main.jsx           # React entry point
│   │   ├── index.css          # Global styles (dark theme)
│   │   ├── components/
│   │   │   ├── Header.jsx           # App header with branding
│   │   │   ├── UploadSection.jsx    # PDF upload + JD input + analysis trigger
│   │   │   ├── ResultsDashboard.jsx # Stats bar + candidate grid layout
│   │   │   ├── CandidateCard.jsx    # Individual candidate card with score bars
│   │   │   └── CandidateModal.jsx   # Detailed view with radar chart + explanation
│   │   └── utils/
│   │       ├── api.js               # Backend API client
│   │       └── pdfExtractor.js      # Client-side PDF text extraction
│   └── index.html
│
├── testing/                   # Test data and scripts
├── generate_test_resumes.py   # Script to generate synthetic test resumes
├── diagnose_risk.py           # Debugging utility for risk scores
└── test_fixes.py              # Unit tests for feature extraction fixes
```

---

## Tech Stack

| Layer | Technology |
|---|---|
| **Backend** | Python 3.10, FastAPI, Uvicorn |
| **ML Model** | scikit-learn (Random Forest Classifier) |
| **Feature Extraction** | Regex-based NLP, dateutil, pdfplumber |
| **External AI** | DistilBERT semantic screening API (Kaggle + ngrok) |
| **Frontend** | React 18, Vite, Recharts, Lucide Icons, TailwindCSS |
| **Standalone UI** | Streamlit (`app.py`) |
| **PDF Processing** | pdfplumber (backend), pdf.js (frontend) |

---

## Setup & Installation

### Prerequisites

- Python 3.10+
- Node.js 18+
- pip

### Backend Setup

```bash
# Install Python dependencies
pip install fastapi uvicorn scikit-learn pandas joblib pdfplumber python-dateutil fpdf2 requests

# Start the API server
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

### Frontend Setup

```bash
cd frontend

# Install Node dependencies
npm install

# Start the dev server
npm run dev
```

The frontend runs at `http://localhost:5173` and proxies API requests to `http://localhost:8000`.

### External Fit Score API

The DistilBERT screening API must be running and accessible via ngrok. Update the URL in `fit_score_service.py`:

```python
EXTERNAL_API_BASE = os.getenv(
    "FIT_SCORE_API_URL",
    "https://<your-ngrok-url>.ngrok-free.dev",
)
```

Or set the environment variable:
```bash
set FIT_SCORE_API_URL=https://<your-ngrok-url>.ngrok-free.dev
```

### Streamlit App (Alternative)

```bash
streamlit run app.py
```

---

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/predict-risk` | Analyse resume text → risk prediction only |
| `POST` | `/analyze-candidate` | Combined risk + fit-score analysis for one candidate |
| `POST` | `/rank-candidates` | Batch analyse & rank multiple candidates |
| `GET` | `/health` | Liveness / readiness check |

### POST `/rank-candidates` (Primary Endpoint)

**Request:**
```json
{
  "candidates": [
    {
      "id": "John_Doe_Resume",
      "resume_text": "John Doe\nSoftware Engineer at Google | Jan 2020 - Present...",
      "job_description": "Looking for a Senior Python Developer with 5+ years..."
    }
  ]
}
```

**Response:**
```json
{
  "total_evaluated": 6,
  "top_candidates": [
    {
      "rank": 1,
      "id": "John_Doe_Resume",
      "fit_score": 7.5,
      "risk_score": 1.8,
      "final_score": 7.7,
      "explanation": "This candidate demonstrates strong alignment with required skills..."
    }
  ],
  "unselected_candidates": []
}
```

---

## Frontend

The React dashboard features:

- **Dark theme** with glassmorphism design
- **Drag-and-drop PDF upload** for multiple resumes
- **Job description input** for fit-score evaluation
- **Candidate cards** with animated score bars (Fit, Risk, Final)
- **Detailed modal** with radar chart and AI-generated explanation
- **Responsive layout** (1-3 columns based on screen size)
- **Risk badges** (Low 🟢 / Medium 🟡 / High 🔴)

---

## Score Summary at a Glance

```
┌─────────────┐     ┌─────────────┐     ┌──────────────────┐
│  FIT SCORE  │     │ RISK SCORE  │     │   FINAL SCORE    │
│   (1-10)    │     │   (1-10)    │     │     (1-10)       │
│             │     │             │     │                  │
│  DistilBERT │     │ ML Model +  │     │ 70% Fit (norm.)  │
│  Semantic   │     │ Calibration │     │ + 30% (1 - Risk) │
│  Similarity │     │ Heuristics  │     │ × 10             │
│  + Skills   │     │             │     │                  │
└─────────────┘     └─────────────┘     └──────────────────┘
     ↑                    ↑
     │                    │
 External API       Local ML Model
 (DistilBERT)     (Random Forest)
```

---

> **Note:** When the external fit-score API is unavailable (network issues, ngrok down), fit scores display as **N/A** and candidates are ranked purely on their risk scores.
