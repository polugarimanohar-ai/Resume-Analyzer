import json
import os
import re
from io import BytesIO
from xml.sax.saxutils import escape

import requests
import streamlit as st
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

# ---------------- PAGE CONFIG ----------------

st.set_page_config(page_title="AI Resume Analyzer", page_icon="📄", layout="wide")

# ---------------- CONFIGURATION ----------------

# Production URL (workflow must be Active in n8n). Override with N8N_WEBHOOK_URL.
WEBHOOK_URL = os.getenv(
    "N8N_WEBHOOK_URL", "http://localhost:5678/webhook/resume-analyzer"
)
REQUEST_TIMEOUT = 240  # seconds; the workflow makes two Groq calls

LIST_KEYS = [
    "matching_skills", "missing_skills", "technical_skills",
    "experience_analysis", "education_analysis", "project_analysis",
    "strengths", "weaknesses", "ats_keywords", "suggestions",
]

# ---------------- CUSTOM CSS ----------------

st.markdown(
    """
<style>
.block-container { padding-top: 2rem; }
.hero {
    padding: 28px; border-radius: 16px; margin-bottom: 24px;
    background: linear-gradient(120deg, #14213d, #264b7f); color: white;
}
.hero h1, .hero p { color: white; }
.skill, .missing {
    display: inline-block; padding: 6px 12px; margin: 4px; border-radius: 20px;
}
.skill { background: #e8f5e9; color: #176b35; }
.missing { background: #fff3e0; color: #a65300; }
div[data-testid="stFormSubmitButton"] > button,
div[data-testid="stDownloadButton"] > button { width: 100%; }
</style>
""",
    unsafe_allow_html=True,
)

# ---------------- HELPERS ----------------


def as_list(value):
    """Return value as a list of strings."""
    if isinstance(value, list):
        return [str(v) for v in value]
    if value:
        return [str(value)]
    return []


def normalize_result(raw):
    """Accept the n8n response in any of the shapes it may arrive in."""
    result = raw
    if isinstance(result, list):
        if not result:
            raise ValueError("n8n returned an empty response.")
        result = result[0]

    if isinstance(result, dict) and "output" in result and "success" not in result:
        output = result["output"]
        if isinstance(output, str):
            output = re.sub(
                r"^```(?:json)?\s*|\s*```$", "", output.strip(), flags=re.IGNORECASE
            )
            output = json.loads(output)
        result = output

    if not isinstance(result, dict):
        raise ValueError("Unexpected response format from n8n.")

    if result.get("success") is not True:
        raise ValueError(
            result.get("recommendation")
            or result.get("summary")
            or "Resume analysis failed."
        )

    score = result.get("match_score")
    if isinstance(score, bool) or not isinstance(score, (int, float)) or not 0 <= score <= 100:
        raise ValueError("The AI returned an invalid match score.")
    result["match_score"] = int(round(score))

    for key in LIST_KEYS:
        result[key] = as_list(result.get(key))
    return result


# ---------------- PDF GENERATOR ----------------


def create_pdf(data):
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4,
        rightMargin=18 * mm, leftMargin=18 * mm,
        topMargin=18 * mm, bottomMargin=18 * mm,
    )
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(
        name="SectionHeading", parent=styles["Heading2"],
        textColor=colors.HexColor("#174578"), spaceBefore=12, spaceAfter=6,
    ))
    story = []

    def add_paragraph(text, style="BodyText"):
        safe = escape(str(text)).replace("\n", "<br/>")
        story.append(Paragraph(safe, styles[style]))

    def add_section(title, items):
        story.append(Paragraph(escape(title), styles["SectionHeading"]))
        if isinstance(items, list):
            for item in items:
                add_paragraph("• " + str(item))
        elif items:
            add_paragraph(items)

    story.append(Paragraph("AI RESUME ANALYSIS REPORT", styles["Title"]))
    story.append(Spacer(1, 12))
    add_paragraph("Candidate: " + str(data.get("candidate_name", "Not specified")))
    add_paragraph("Target Role: " + str(data.get("target_role", "Not specified")))
    add_paragraph("Estimated Match Score (AI estimate): " + str(data.get("match_score", "N/A")) + "/100")

    add_section("Summary", data.get("summary", ""))
    add_section("Matching Skills", data.get("matching_skills", []))
    add_section("Missing Skills", data.get("missing_skills", []))
    add_section("Technical Skills", data.get("technical_skills", []))
    add_section("Experience Analysis", data.get("experience_analysis", []))
    add_section("Education Analysis", data.get("education_analysis", []))
    add_section("Project Analysis", data.get("project_analysis", []))
    add_section("Strengths", data.get("strengths", []))
    add_section("Weaknesses", data.get("weaknesses", []))
    add_section("ATS Keywords", data.get("ats_keywords", []))
    add_section("Suggestions", data.get("suggestions", []))
    add_section("Rewritten Resume", data.get("rewritten_resume") or "Not available")
    add_section("Recommendation", data.get("recommendation", ""))

    doc.build(story)
    buffer.seek(0)
    return buffer.getvalue()


# ---------------- HEADER ----------------

st.markdown(
    """
<div class="hero">
    <h1>📄 AI Resume Analyzer</h1>
    <p>Analyze your resume, identify skill gaps, and improve your
    job application with AI-powered insights.</p>
</div>
""",
    unsafe_allow_html=True,
)

# ---------------- INPUT FORM ----------------

st.subheader("Upload Your Resume")

with st.form("resume_form"):
    resume_file = st.file_uploader("Upload your resume (PDF)", type=["pdf"])
    email = st.text_input("Email address", placeholder="your@email.com")
    job_description = st.text_area(
        "Paste Job Description",
        placeholder="Paste the complete job description here...",
        height=200,
    )
    submitted = st.form_submit_button("🚀 Analyze My Resume")

# ---------------- ANALYSIS ----------------

if submitted:
    if not resume_file:
        st.error("Please upload your resume PDF.")
    elif not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email.strip()):
        st.error("Please enter a valid email address.")
    elif len(job_description.strip()) < 30:
        st.error("Please paste the complete job description.")
    else:
        with st.spinner("AI is analyzing your resume. This can take up to a minute..."):
            try:
                files = {
                    "resume": (resume_file.name, resume_file.getvalue(), "application/pdf")
                }
                form_data = {
                    "email": email.strip(),
                    "job_description": job_description.strip(),
                }
                response = requests.post(
                    WEBHOOK_URL, files=files, data=form_data, timeout=REQUEST_TIMEOUT
                )
                if not response.ok:
                    raise ValueError(
                        f"n8n returned {response.status_code}: {response.text[:500]}"
                    )

                result = normalize_result(response.json())
                st.session_state["analysis_result"] = result
                st.session_state.pop("rewritten_resume_editor", None)

            except requests.exceptions.ConnectionError:
                st.error(
                    f"Could not connect to n8n at {WEBHOOK_URL}. "
                    "Check that n8n is running and the workflow is Active."
                )
            except requests.exceptions.Timeout:
                st.error("The request timed out. Please try again.")
            except requests.exceptions.RequestException as e:
                st.error(f"Network error: {e}")
            except (ValueError, TypeError, KeyError, json.JSONDecodeError) as e:
                st.error(f"Could not process the response: {e}")
            except Exception as e:  # noqa: BLE001
                st.error(f"Unexpected error: {e}")

# ---------------- DISPLAY RESULTS ----------------

result = st.session_state.get("analysis_result")

if result:
    st.divider()
    st.header("📊 Resume Analysis Dashboard")
    st.caption("The match score is an AI-generated estimate, not an official ATS score.")

    score = int(result.get("match_score", 0))

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Match Score", f"{score}/100")
    c2.metric("Matching Skills", len(result.get("matching_skills", [])))
    c3.metric("Missing Skills", len(result.get("missing_skills", [])))
    c4.metric("Projects", len(result.get("project_analysis", [])))
    st.progress(max(0, min(100, score)))

    parts = [
        ("Technical skills", "skill_score", 40), ("Experience", "experience_score", 25),
        ("Projects", "project_score", 15), ("Education", "education_score", 10),
        ("ATS keywords", "keyword_score", 10),
    ]
    if any(k in result for _, k, _ in parts):
        with st.expander("How the score is calculated"):
            for label, k, mx in parts:
                st.write(f"**{label}:** {result.get(k, 0)}/{mx}")

    st.subheader("👤 Candidate Information")
    st.write("**Name:**", result.get("candidate_name", "Not specified"))
    st.write("**Target Role:**", result.get("target_role", "Not specified"))

    st.subheader("📝 Professional Summary")
    st.write(result.get("summary") or "Not available")

    col1, col2 = st.columns(2)
    with col1:
        st.subheader("✅ Matching Skills")
        st.markdown(
            "".join(f'<span class="skill">{escape(s)}</span>' for s in result["matching_skills"])
            or "None found",
            unsafe_allow_html=True,
        )
    with col2:
        st.subheader("⚠️ Missing Skills")
        st.markdown(
            "".join(f'<span class="missing">{escape(s)}</span>' for s in result["missing_skills"])
            or "None found",
            unsafe_allow_html=True,
        )

    sections = [
        ("💻 Technical Skills", "technical_skills"),
        ("💼 Experience Analysis", "experience_analysis"),
        ("🎓 Education Analysis", "education_analysis"),
        ("🚀 Project Analysis", "project_analysis"),
        ("⭐ Strengths", "strengths"),
        ("⚠️ Weaknesses", "weaknesses"),
        ("🔎 ATS Keywords", "ats_keywords"),
        ("💡 Improvement Suggestions", "suggestions"),
    ]
    for title, key in sections:
        with st.expander(title, expanded=False):
            items = result.get(key, [])
            if items:
                for item in items:
                    st.markdown(f"- {item}")
            else:
                st.write("Nothing to show.")

    st.divider()
    st.header("📄 Rewritten ATS Resume")

    rewritten = result.get("rewritten_resume", "")
    if rewritten:
        edited = st.text_area(
            "Review and edit your rewritten resume",
            value=rewritten,
            height=450,
            key="rewritten_resume_editor",
        )
        st.download_button(
            "⬇️ Download Rewritten Resume as TXT",
            data=edited,
            file_name="Rewritten_Resume.txt",
            mime="text/plain",
        )
        st.caption("Check every detail before you use it. Only facts from your original resume should appear.")
    else:
        st.info("No rewritten resume was generated.")

    st.subheader("🎯 Final Recommendation")
    st.info(result.get("recommendation") or "No recommendation available.")

    st.download_button(
        "📥 Download Complete Analysis Report (PDF)",
        data=create_pdf(result),
        file_name="AI_Resume_Analysis_Report.pdf",
        mime="application/pdf",
    )

    if st.button("🔄 Analyze Another Resume"):
        st.session_state.pop("analysis_result", None)
        st.session_state.pop("rewritten_resume_editor", None)
        st.rerun()