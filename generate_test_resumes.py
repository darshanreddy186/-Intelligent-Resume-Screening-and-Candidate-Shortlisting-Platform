"""Generate 4 synthetic test resumes with carefully targeted risk profiles.
Risk 6-7: industry switching + short tenure, no gaps
Risk 8-9: industry switching + short tenure + large gaps
"""
from fpdf import FPDF
import os

OUT = r"c:\Users\darsh\OneDrive\Desktop\mini project_updated\testing"

def make_pdf(filename, lines):
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=11)
    for line in lines:
        if line.startswith("##"):
            pdf.set_font("Helvetica", "B", 13)
            pdf.cell(0, 8, line.replace("##", "").strip(), new_x="LMARGIN", new_y="NEXT")
            pdf.set_font("Helvetica", size=11)
        elif line.startswith("**"):
            pdf.set_font("Helvetica", "B", 11)
            pdf.cell(0, 7, line.replace("**", "").strip(), new_x="LMARGIN", new_y="NEXT")
            pdf.set_font("Helvetica", size=11)
        elif line == "":
            pdf.ln(3)
        else:
            pdf.cell(0, 6, line, new_x="LMARGIN", new_y="NEXT")
    pdf.output(os.path.join(OUT, filename))
    print(f"Created {filename}")


# ── Resume 1: Risk 6-7/10 ───────────────────────────────────────
# 5 short jobs, no gaps, industry switch (Sales/Marketing -> IT), high switch freq
make_pdf("Risk_Medium_Karan_Patel.pdf", [
    "## KARAN PATEL",
    "Software Developer | Career Transition from Sales",
    "Pune, India | karan.patel@gmail.com | +91-9111222333",
    "",
    "## PROFESSIONAL SUMMARY",
    "Software developer with 1 year of experience after transitioning from sales and marketing.",
    "",
    "## WORK EXPERIENCE",
    "",
    "**Junior Developer | TechWave Solutions, Pune | Jan 2026 - Present**",
    "- Building REST APIs using Python and FastAPI",
    "- Database management with PostgreSQL",
    "",
    "**Software Developer | CodeSync, Mumbai | Mar 2025 - Dec 2025**",
    "- Developed backend services using Node.js",
    "- Implemented unit testing with Jest",
    "",
    "**Sales Executive | RetailMax India, Pune | May 2024 - Feb 2025**",
    "- B2B client relationship management",
    "- Achieved 115% of quarterly sales targets",
    "",
    "**Marketing Coordinator | BrandForce, Mumbai | Jun 2023 - Apr 2024**",
    "- Managed digital marketing campaigns",
    "- Content strategy and social media management",
    "",
    "**Sales Associate | ShopEase, Pune | Aug 2022 - May 2023**",
    "- Retail customer handling and point-of-sale",
    "- Inventory management and reporting",
    "",
    "## EDUCATION",
    "BBA in Marketing | Pune University | Graduated: 2022",
    "",
    "## SKILLS",
    "Programming: Python, JavaScript, SQL",
    "Tools: Git, Docker, Postman",
])


# ── Resume 2: Risk 6-7/10 ───────────────────────────────────────
# 4 short jobs, no gaps, industry switch (Manufacturing -> IT)
make_pdf("Risk_High_Sneha_Iyer.pdf", [
    "## SNEHA IYER",
    "Software Developer | Former Mechanical Engineer",
    "Chennai, India | sneha.iyer@gmail.com | +91-9222333444",
    "",
    "## PROFESSIONAL SUMMARY",
    "Software developer with 1.5 years of experience after transition from mechanical engineering.",
    "",
    "## WORK EXPERIENCE",
    "",
    "**Software Developer | CodeHub Technologies, Chennai | Jun 2025 - Present**",
    "- Full-stack development using React and Node.js",
    "- REST API design and implementation",
    "",
    "**Junior Developer | WebTech Solutions, Bangalore | Aug 2024 - May 2025**",
    "- Built frontend components and fixed production bugs",
    "- Database queries and optimization",
    "",
    "**Production Supervisor | AutoParts Manufacturing, Coimbatore | Sep 2023 - Jul 2024**",
    "- Supervised assembly line operations for automotive parts",
    "- Managed team of 15 workers and quality inspections",
    "",
    "**Mechanical Engineer | HeavyWorks Industrial, Chennai | Jun 2022 - Aug 2023**",
    "- Designed components using AutoCAD and SolidWorks",
    "- Quality control and testing of automotive parts",
    "",
    "## EDUCATION",
    "B.E. in Mechanical Engineering | Anna University | Graduated: 2022",
    "",
    "## SKILLS",
    "Programming: JavaScript, Python, HTML, CSS, SQL",
    "Tools: Git, Jira, VS Code",
])


# ── Resume 3: Risk 8-9/10 ───────────────────────────────────────
# 5 short jobs across Finance/Sales/Marketing/IT + 12mo gap
make_pdf("Risk_VeryHigh_Deepak_Joshi.pdf", [
    "## DEEPAK JOSHI",
    "Software Developer | Multiple Career Changes",
    "Delhi, India | deepak.joshi@gmail.com | +91-9333444555",
    "",
    "## PROFESSIONAL SUMMARY",
    "Developer with 6 months of experience across multiple roles and industries.",
    "",
    "## WORK EXPERIENCE",
    "",
    "**Junior Developer | CodeStart Labs, Delhi | Oct 2025 - Present**",
    "- Frontend development with React",
    "- API integration and bug fixes",
    "",
    "**Marketing Executive | AdWorks Agency, Gurgaon | Dec 2024 - Sep 2025**",
    "- Digital marketing campaign management",
    "- Social media analytics and reporting",
    "",
    "**Sales Coordinator | RetailMax, Delhi | Mar 2024 - Nov 2024**",
    "- Sales team coordination across 3 regions",
    "- CRM management and follow-ups",
    "",
    "**Accountant | FinanceCorp, Delhi | May 2023 - Feb 2024**",
    "- Financial record keeping and monthly reports",
    "- Tax filing support and ledger maintenance",
    "",
    "**Data Entry Operator | AdminServices, Noida | Jun 2022 - Apr 2023**",
    "- Data entry and administrative record management",
    "- Filing and documentation",
    "",
    "## EDUCATION",
    "B.Com in Accounting | Delhi University | Graduated: 2022",
    "",
    "## SKILLS",
    "Programming: Python, JavaScript, SQL",
    "Tools: Git, VS Code",
])


# ── Resume 4: Risk 8-9/10 ───────────────────────────────────────
# 4 short jobs + 25-month career gap between 2023 and 2025
make_pdf("Risk_VeryHigh_Megha_Trivedi.pdf", [
    "## MEGHA TRIVEDI",
    "Software Developer | Extended Career Gap",
    "Ahmedabad, India | megha.trivedi@gmail.com | +91-9444555666",
    "",
    "## PROFESSIONAL SUMMARY",
    "Developer with diverse experience across consulting, administration and technology.",
    "",
    "## WORK EXPERIENCE",
    "",
    "**Junior Developer | AppStart Technologies, Pune | Mar 2025 - Present**",
    "- Built REST APIs using Express.js and Node.js",
    "- Frontend development with React",
    "",
    "**Junior Analyst | ConsultFirm Advisory, Ahmedabad | Jul 2022 - Jan 2023**",
    "- Data analysis and client report preparation",
    "- Business process documentation",
    "",
    "**Data Entry Operator | LogiCo Enterprises, Surat | Nov 2021 - May 2022**",
    "- Database record maintenance and data entry",
    "- Administrative support for logistics",
    "",
    "**Office Administrator | HotelGroup, Ahmedabad | Mar 2021 - Sep 2021**",
    "- Front desk coordination and scheduling",
    "- Administrative tasks and guest management",
    "",
    "## EDUCATION",
    "B.Sc. in IT | Gujarat University | Graduated: 2020",
    "",
    "## SKILLS",
    "Programming: JavaScript, Python, SQL",
    "Tools: Jira, Git, Postman",
])

print("\nDone!")
