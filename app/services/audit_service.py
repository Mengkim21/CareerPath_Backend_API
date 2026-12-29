import os
import json
from dotenv import load_dotenv
from groq import Groq
from fastapi import HTTPException, status
from pydantic import BaseModel, Field
from app.schemas.audit import BulletRewrite

load_dotenv()

api_key = os.getenv("GROQ_API_KEY")
if not api_key:
  raise ValueError("Groq API Key is missing from environment.")

client = Groq(api_key=api_key)
SELECTED_MODEL = "openai/gpt-oss-20b"

class LLMAuditPayload(BaseModel):
  overall_critique: str = Field(description="2-sentence executive summary of the resume's ATS readiness")
  missing_keywords: list[str] = Field(default_factory=list, description="Missing technical and domain keywords")
  rewritten_bullets: list[BulletRewrite] = Field(default_factory=list, description="List of rewritten bullet points")

def generate_ats_audit(resume_text: str, target_job_title: str, target_job_skills: list[str]) -> LLMAuditPayload:
  """
  Analyzes resume text against target job criteria and returns structured action-verb rewrites.
  """
  system_prompt = f"""
You are an expert ATS (Applicant Tracking System) Auditor and Senior Career Coach for the Cambodian job market.
Analyze the candidate's resume against the target role: '{target_job_title}'.

Your objectives:
1. Identify 3 to 5 critical keywords from the job required skills that are absent from the resume.
2. Locate 3 to 5 passive, weak, or unquantified bullet points in the resume's experience or projects.
3. Rewrite each bullet point using the Google XYZ Formula: 'Accomplished [X] as measured by [Y] by doing [Z]'.
4. Ensure every rewrite begins with an assertive action verb (e.g., Spearheaded, Architected, Accelerated, Formulated, Streamlined).

Output STRICT JSON matching this schema:
{json.dumps(LLMAuditPayload.model_json_schema(), indent=2)}

Rules:
- Output ONLY the raw JSON object. No markdown wrappers or conversational filler.
"""

  user_prompt = f"""
Target Job Title: {target_job_title}
Target Required Skills: {json.dumps(target_job_skills)}

Candidate Raw Resume Text:
{resume_text}
"""

  try:
    response = client.chat.completions.create(
        model=SELECTED_MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ],
        temperature=0.2
    )

    raw_output = response.choices[0].message.content.strip()

    # Clean markdown code blocks if the model enclosed output in ```json ... ```
    if raw_output.startswith("```"):
        raw_output = raw_output.split("```")[1]
        if raw_output.startswith("json"):
            raw_output = raw_output[4:]
    raw_output = raw_output.strip()

    return LLMAuditPayload.model_validate_json(raw_output)

  except Exception as e:
    raise HTTPException(
        status_code=status.HTTP_502_BAD_GATEWAY,
        detail=f"ATS Audit generation failed: {str(e)}"
    )