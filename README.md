# 🚀 Hiring Risk Prediction System

An AI-powered resume screening tool that extracts structured features from PDF resumes using NLP and rule-based parsing, then predicts hiring risk using a trained Random Forest model.

---

## 📌 Overview

| Component | Details |
|---|---|
| **Model** | Random Forest Classifier (`hiring_risk_model.pkl`) |
| **Input** | PDF resumes (up to 10) |
| **Output** | Risk score (0–1) + Risk category (Low / Medium / High) |
| **UI** | Streamlit web app |

---

## 🔧 Pipeline Architecture

```
PDF Resume
    │
    ▼
┌──────────────────┐
│  extract_text()  │  ← pdfplumber extracts & cleans text
└────────┬─────────┘
         │
         ▼
┌────────────────────┐
│ parse_experience() │  ← Regex + heuristics → structured job list
└────────┬───────────┘
         │
         ▼
┌─────────────────────┐
│ compute_features()  │  ← 5 numerical features computed
└────────┬────────────┘
         │
         ▼
┌─────────────────────┐
│ validate_features() │  ← Bounds checking & fallback
└────────┬────────────┘
         │
         ▼
┌──────────────────┐
│  predict_risk()  │  ← Model predicts hiring risk score
└──────────────────┘
```

---

## 📋 Feature Definitions & Computation

The model expects exactly **5 features** in this order:

```
['job_changes', 'avg_job_duration_years', 'career_gap_months',
 'industry_switching', 'promotion_growth_rate']
```

---

### 1. `job_changes`

> **Definition:** Count of distinct job experiences found in the resume.

**How it's computed:**
- Parse all lines with date ranges (e.g., `Jan 2020 - Mar 2022`)
- Each unique date range = one job
- Deduplicate by (start_year, start_month, end_year, end_month)

**Example:**
```
Job 1: Junior Developer    | March 2020 - December 2021
Job 2: Software Developer  | January 2022 - April 2023
Job 3: Software Developer  | June 2023 - Present

→ job_changes = 3
```

**Validation:** Minimum value = 1

---

### 2. `avg_job_duration_years`

> **Definition:** Average duration of all jobs, in years.

**How it's computed:**
```
For each job:
    duration_months = relativedelta(end_date, start_date)
    duration = years × 12 + months   (minimum 1 month)

avg_job_duration_years = sum(all durations) / number_of_jobs / 12
```

**Example:**
```
Job 1: March 2020 - December 2021  → 21 months
Job 2: January 2022 - April 2023   → 15 months
Job 3: June 2023 - April 2026      → 34 months

Average = (21 + 15 + 34) / 3 / 12 = 1.94 years
```

**Validation:** Minimum value = 0.08 (~1 month)

---

### 3. `career_gap_months`

> **Definition:** Total months of unemployment gaps between consecutive jobs.

**How it's computed:**
```
1. Sort all jobs by start date
2. For each consecutive pair (job_i, job_i+1):
       gap = job_i+1.start - job_i.end
3. If gap ≤ 1 month → ignored (back-to-back employment)
   If gap > 1 month  → added to total
4. Sum all qualifying gaps
```

**Example:**
```
Job 1 ends: December 2021
Job 2 starts: January 2022   → 1 month gap → IGNORED (back-to-back)

Job 2 ends: April 2023
Job 3 starts: June 2023      → 2 month gap → COUNTED

→ career_gap_months = 2
```

**Why ≤1 month is ignored:** Dates are stored as the 1st of the month, so ending in December and starting in January is a seamless transition, not a real gap.

**Validation:** Minimum value = 0

---

### 4. `industry_switching`

> **Definition:** Binary flag (0 or 1) indicating whether the candidate worked in 2+ different industries.

**How it's computed:**
```
1. For each job, combine (role + company) text
2. Match against industry keyword lists
3. If 2+ distinct known industries found → 1
   Otherwise → 0
```

**Industry keyword mapping:**

| Industry | Keywords |
|---|---|
| **IT** | software, developer, engineer, data analyst, data scientist, python, cloud, devops, web, ... |
| **Finance** | bank, finance, accounting, trading, investment, ... |
| **Healthcare** | hospital, medical, nurse, doctor, pharma, clinical, ... |
| **Marketing** | marketing, seo, brand, advertising, content, ... |
| **HR** | recruitment, talent, human resources, ... |
| **Sales** | sales, business development, revenue, ... |
| **Education** | teacher, professor, university, school, ... |
| **Manufacturing** | manufacturing, production, supply chain, logistics, ... |
| **Consulting** | consultant, consulting, advisory, strategy |

**Example:**
```
Job 1: Data Analyst at Capgemini     → IT
Job 2: Senior Data Analyst at Wipro  → IT

Same industry → industry_switching = 0
```

**Validation:** Must be 0 or 1

---

### 5. `promotion_growth_rate`

> **Definition:** Rate of career promotions per year of total experience.

**Formula:**
```
promotion_growth_rate = number_of_promotions / total_career_years
```

**How promotions are detected:**

**Step 1 — Assign seniority scores** using a 3-tier priority system:

| Priority | Type | Examples | Score |
|---|---|---|---|
| 1st | Compound titles | Senior Manager → 5.5, Senior Director → 6.5 |
| 2nd | Seniority modifiers | Intern → 1, Junior → 2, Senior → 4, Lead → 4.5 |
| 3rd | Base roles | Developer → 3, Analyst → 3, Manager → 5, Director → 6 |

> **Key rule:** Modifiers always override base roles. "Junior Developer" scores **2** (junior), not 3 (developer).

**Full seniority scale:**

```
Intern / Trainee           → 1
Junior [Role]              → 2
Associate                  → 2.5
Developer / Analyst / ...  → 3    (base roles without modifier)
Senior [Role]              → 4
Lead / Principal / Staff   → 4.5
Manager / Supervisor       → 5
Senior Manager             → 5.5
Director                   → 6
Senior Director            → 6.5
VP / Executive             → 7
CTO / CFO / COO            → 7.5
CEO / President / Founder  → 8
```

**Step 2 — Count promotions** (increases in seniority across chronological jobs):
```
Scores: [2, 3, 3]  (Junior Dev → Software Dev → Software Dev)
         ↑ promotion    ↑ no change

Promotions = 1
```

**Step 3 — Add explicit promotion mentions** from text:
- Keywords: "promoted", "promotion", "advanced to", "elevated to"

**Step 4 — Calculate rate:**
```
Total career span = latest end date - earliest start date
Rate = promotions / total_career_years
```

**Example:**
```
Junior Developer (score 2)   March 2020
Software Developer (score 3) January 2022
Software Developer (score 3) June 2023 - April 2026

Promotions = 1 (score went from 2 → 3)
Career span = March 2020 → April 2026 = 6.08 years

→ promotion_growth_rate = 1 / 6.08 = 0.16
```

**Validation:** Minimum = 0, Maximum = 1.0

---

## 📅 Supported Date Formats

The parser recognizes the following date formats:

| Format | Example |
|---|---|
| Month name + Year | `Jan 2020`, `January 2020` |
| MM/YYYY | `01/2020` |
| MM-YYYY | `01-2020` |
| Year only | `2020` |
| Present/Current | `Present`, `Current`, `Now`, `Ongoing`, `Till Date` |

Date ranges are split on: `-`, `–`, `—`, `to`

---

## 🛡️ Validation Layer

Before sending features to the model, all values are validated:

| Feature | Constraint | Fallback |
|---|---|---|
| `job_changes` | ≥ 1 | Set to 1 |
| `avg_job_duration_years` | > 0 | Set to 0.08 (~1 month) |
| `career_gap_months` | ≥ 0 | Set to 0 |
| `industry_switching` | 0 or 1 | Set to 0 |
| `promotion_growth_rate` | ≥ 0 | Set to 0.0 |

---

## 🎯 Risk Score Interpretation

| Score Range | Category | Meaning |
|---|---|---|
| 0.0 – 0.19 | 🟢 **Low** | Stable career, low flight risk |
| 0.2 – 0.49 | 🟡 **Medium** | Some risk factors present |
| 0.5 – 1.0 | 🔴 **High** | Multiple risk indicators |

---

## ▶️ How to Run

```bash
# Install dependencies
pip install streamlit pandas joblib pdfplumber python-dateutil scikit-learn

# Run the app
streamlit run app.py
```

Then open `http://localhost:8501`, upload PDF resumes, and click **Analyze Resumes**.
