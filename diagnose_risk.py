"""Verify risk scores for the 4 new test resumes."""
import os
from pypdf import PdfReader
from feature_extraction import extract_all_features, _is_internship
from risk_model import load_model, predict_risk
from main import _calibrate_risk

load_model()
d = r"c:\Users\darsh\OneDrive\Desktop\mini project_updated\testing"

for f in sorted(os.listdir(d)):
    if not f.startswith("Risk"):
        continue
    r = PdfReader(os.path.join(d, f))
    t = "\n".join(p.extract_text() for p in r.pages)
    feat = extract_all_features(t)
    mf = feat["model_features"]
    ex = feat["extracted"]
    raw = predict_risk(mf)
    cal = _calibrate_risk(raw, mf, ex)
    sc = max(1.0, round(cal * 10, 1))

    real = [j for j in feat["jobs"] if not _is_internship(j)]
    print(f)
    print("  real_jobs=%d | yrs=%.1f | switch=%.2f | avg_dur=%.2f | gap=%.0f | ind_sw=%d" % (
        len(real), ex["years_of_experience"], ex["job_switch_frequency"],
        mf["avg_job_duration_years"], mf["career_gap_months"], mf["industry_switching"]
    ))
    print("  raw=%.4f -> calibrated=%.4f -> SCORE=%.1f/10" % (raw, cal, sc))
    print()
