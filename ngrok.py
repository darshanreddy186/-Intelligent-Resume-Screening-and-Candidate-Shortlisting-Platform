"""
Resume Screener — Streamlit App
Run: streamlit run app.py
"""
import requests
import streamlit as st

# ── CONFIG ────────────────────────────────────────────────────
NGROK_URL = "https://headwear-jingle-unpaid.ngrok-free.dev"
# ─────────────────────────────────────────────────────────────

st.set_page_config(page_title="Resume Screener", page_icon="📄")
st.title("📄 Resume Screener")

with st.sidebar:
    st.markdown("### ⚙️ Server")
    st.code(NGROK_URL, language=None)
    if st.button("Check server"):
        try:
            r = requests.get(
                f"{NGROK_URL}/health",
                timeout=10,
                headers={"ngrok-skip-browser-warning": "true"},
            )
            st.write(f"Status: {r.status_code}")
            st.json(r.json())
        except Exception as e:
            st.error(str(e))

pdf_files = st.file_uploader("Resume PDF(s)", type=["pdf"], accept_multiple_files=True)
prompt = st.text_area("Job Description / Prompt", height=150)

if st.button("Screen", type="primary", disabled=not (pdf_files and prompt.strip())):
    with st.spinner("Processing..."):
        try:
            resp = requests.post(
                f"{NGROK_URL}/screen",
                files=[("files", (f.name, f.getvalue(), "application/pdf")) for f in pdf_files],
                data={"jd": prompt},
                timeout=600,
                headers={"ngrok-skip-browser-warning": "true"},
            )

            st.write(f"**Status code:** {resp.status_code}")

            try:
                if not resp.text:
                    st.error("Server returned an empty response. Check your NGROK_URL.")
                else:
                    data = resp.json()

                    if data.get("parse_errors"):
                        st.warning(f"⚠️ Could not extract text from: {', '.join(data['parse_errors'])}")

                    if data.get("jd_skills"):
                        st.info(f"**JD skills detected:** {', '.join(data['jd_skills'])}")

                    results = data.get("results", [])
                    if results:
                        st.subheader(f"🏆 Ranked Candidates ({len(results)})")
                        for i, r in enumerate(results, 1):
                            decision = r.get("decision", "")
                            emoji = {"PASS": "✅", "MAYBE": "🟡", "REJECT": "❌"}.get(decision, "❓")
                            with st.expander(f"#{i}  {r.get('name') or r.get('filename', 'Unknown')}  —  {emoji} {decision}  |  Score: {r.get('composite_score', 0):.3f}"):
                                col1, col2 = st.columns(2)
                                with col1:
                                    st.write(f"📄 `{r.get('filename', '')}`")
                                    st.write(f"📧 {r.get('email') or '—'}")
                                    st.write(f"📞 {r.get('phone') or '—'}")
                                    st.write(f"🎓 {r.get('edu_detail') or '—'}")
                                    st.write(f"⏳ Experience: {r.get('exp_years', 0)} yrs")
                                with col2:
                                    st.write(f"**Composite:**  {r.get('composite_score', 0):.3f}")
                                    st.write(f"**Semantic:**   {r.get('semantic_score', 0):.3f}")
                                    st.write(f"**BERT skill:** {r.get('bert_skill_score', 0):.3f}")
                                    st.write(f"**BoW:**        {r.get('bow_score', 0):.3f}")
                                if r.get("skill_matches"):
                                    st.write(f"**✅ Matched skills:** {', '.join(m['jd_skill'] for m in r['skill_matches'])}")
                                if r.get("missing_critical"):
                                    st.write(f"**❌ Missing (critical):** {', '.join(r['missing_critical'])}")
                                if r.get("missing_nicetohave"):
                                    st.write(f"**➖ Missing (nice to have):** {', '.join(r['missing_nicetohave'])}")
                    else:
                        st.warning("No results returned.")
                        st.subheader("Raw response")
                        st.json(data)

            except ValueError as e:
                st.error(f"Could not parse response as JSON: {e}")
                st.subheader("Raw response")
                st.code(resp.text[:2000] if resp.text else "[Empty response]")

        except requests.exceptions.Timeout:
            st.error("Timed out — Kaggle is still processing. Try fewer PDFs or wait and retry.")
        except Exception as e:
            st.error(str(e))