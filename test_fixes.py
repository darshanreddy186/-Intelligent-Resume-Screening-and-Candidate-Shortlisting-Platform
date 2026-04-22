"""Test career break filtering and industry switching."""
import sys, os
os.environ["STREAMLIT_SERVER_HEADLESS"] = "true"
sys.path.insert(0, '.')
from app import compute_features, detect_industry, parse_experience
from datetime import datetime

print("=== Test 1: Industry Detection ===")
tests = [
    ("Mechanical Engineer", "AutoMech Industries", "Manufacturing"),
    ("Software Engineer", "CodeShift Technologies", "IT"),
    ("Junior Software Developer", "TechStart Pvt Ltd", "IT"),
    ("Data Analyst", "Wipro", "IT"),
    ("Financial Analyst", "Goldman Sachs", "Finance"),
    ("Nurse", "City Hospital", "Healthcare"),
    ("Civil Engineer", "BuildCorp", "Manufacturing"),
]
all_pass = True
for role, company, expected in tests:
    actual = detect_industry(role, company)
    status = "PASS" if actual == expected else "FAIL"
    if status == "FAIL":
        all_pass = False
    print(f"  {status}: {role:30s} at {company:25s} -> {actual:15s} (expect {expected})")

print()

# --- Test 2: Vikas Singh (industry switching) ---
print("=== Test 2: Vikas Singh (Industry Switching) ===")
jobs_vikas = [
    {"company": "AutoMech Industries", "role": "Mechanical Engineer",
     "start": datetime(2019, 6, 1), "end": datetime(2022, 6, 1)},
    {"company": "TechStart Pvt Ltd", "role": "Junior Software Developer",
     "start": datetime(2022, 7, 1), "end": datetime(2023, 1, 1)},
    {"company": "CodeShift Technologies", "role": "Software Engineer",
     "start": datetime(2023, 2, 1), "end": datetime(2026, 4, 1)},
]
f = compute_features(jobs_vikas, "Mechanical Engineer. Software Engineer.")
print(f"  industry_switching = {f['industry_switching']}  (expect 1)")
assert f["industry_switching"] == 1, f"FAIL: should be 1, got {f['industry_switching']}"
print("  PASS\n")

# --- Test 3: Arjun Nair (career gap with break filtered) ---
print("=== Test 3: Arjun Nair (Career Gap) ===")
jobs_arjun = [
    {"company": "TechBridge Solutions", "role": "Software Developer",
     "start": datetime(2020, 1, 1), "end": datetime(2022, 3, 1)},
    {"company": "ByteWorks Pvt Ltd", "role": "Software Engineer",
     "start": datetime(2023, 6, 1), "end": datetime(2026, 4, 1)},
]
f2 = compute_features(jobs_arjun, "Software Developer. Software Engineer.")
print(f"  job_changes = {f2['job_changes']}  (expect 2)")
print(f"  career_gap_months = {f2['career_gap_months']}  (expect ~15)")
assert f2["career_gap_months"] >= 14, f"FAIL: should be ~15, got {f2['career_gap_months']}"
print("  PASS\n")

print("=== ALL TESTS PASSED ===" if all_pass else "=== SOME TESTS FAILED ===")
