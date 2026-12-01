import os
import json
from dotenv import load_dotenv
from groq import Groq
from pydantic import BaseModel, Field
from typing import List

load_dotenv()
api_key = os.getenv("GROQ_API_KEY")

if not api_key:
  print("Groq API Key missing from .env")
  exit(1)

client = Groq(api_key=api_key)
SELECTED_MODEL = "openai/gpt-oss-20b"

# Define Pydantic schema
class BulletRewrite(BaseModel):
    original_bullet: str = Field(description="The original weak bullet point from the candidate")
    issue_detected: str = Field(description="Why this bullet is weak (e.g., passive language, missing metrics)")
    suggested_rewrite: str = Field(description="Rewritten high-impact bullet using action verbs and measurable outcome")
    action_verb_used: str = Field(description="The strong power verb used (e.g., Spearheaded, Engineered)")

class ATSAuditReport(BaseModel):
    overall_critique: str = Field(description="2-sentence executive summary of the resume's ATS readiness")
    missing_keywords: List[str] = Field(description="Important technical or domain keywords missing from the resume")
    rewritten_bullets: List[BulletRewrite] = Field(description="List of weak bullet points transformed into high-impact statements")

# Sample Weak Bullets
sample_experience_bullets = [
    "Responsible for managing social media accounts and marketing campaigns.",
    "Worked with the development team to fix bugs and build web pages using Python.",
    "Helped organize marketing events and monitored brand materials."
]

target_job_title = "Junior Software & Marketing Specialist"
target_job_keywords = ["FastAPI", "PostgreSQL", "Google Analytics", "ROI Optimization", "Docker", "Brand Consistency"]

# Audit & rewrite function
def audit_resume_content(bullets: List[str], keywords: List[str]):
    print("Analyzing bullet points and generating ATS audit suggestions...\n")

    system_prompt = f"""
You are an expert ATS (Applicant Tracking System) Auditor and Executive Career Coach.
Your task is to analyze candidate resume bullet points and provide high-impact rewrites.

Rules:
1. Identify missing industry keywords.
2. For each bullet point, identify the weakness (e.g., passive voice like 'Responsible for', 'Worked with', 'Helped', or lack of metrics).
3. Rewrite each bullet using the Google XYZ Formula: 'Accomplished [X] as measured by [Y] by doing [Z]'.
4. Start each rewritten bullet with a strong power verb (e.g., Spearheaded, Architected, Accelerated, Formulated, Engineered).
5. Output STRICT JSON matching this schema:
{json.dumps(ATSAuditReport.model_json_schema(), indent=2)}
"""

    user_prompt = f"""
Candidate's Current Bullets:
{json.dumps(bullets, indent=2)}

Target Job Keywords:
{json.dumps(keywords, indent=2)}
"""

    response = client.chat.completions.create(
        model=SELECTED_MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ],
        temperature=0.2
    )

    raw_output = response.choices[0].message.content.strip()
    if raw_output.startswith("```"):
        raw_output = raw_output.split("```")[1]
        if raw_output.startswith("json"):
            raw_output = raw_output[4:]
    raw_output = raw_output.strip()

    return ATSAuditReport.model_validate_json(raw_output)

# Run the test
if __name__ == "__main__":
    audit_result = audit_resume_content(sample_experience_bullets, target_job_keywords)

    print("=" * 70)
    print("📋 ATS AUDIT & RESUME OPTIMIZER RESULTS")
    print("=" * 70)
    print(f"💡 Executive Summary:\n{audit_result.overall_critique}\n")
    print(f"🔑 Critical Missing Keywords: {audit_result.missing_keywords}\n")

    print("✍️ ONE-CLICK COPYABLE BULLET REWRITES:")
    print("-" * 70)
    for i, item in enumerate(audit_result.rewritten_bullets, 1):
        print(f"[{i}] Original Bullet:")
        print(f"    ❌ \"{item.original_bullet}\"")
        print(f"    ⚠️ Issue: {item.issue_detected}")
        print(f"    ✅ Rewritten (Action Verb: {item.action_verb_used}):")
        print(f"    👉 \"{item.suggested_rewrite}\"\n")
    print("=" * 70)