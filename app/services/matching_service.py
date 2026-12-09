import os
import json
from dotenv import load_dotenv
from groq import Groq
from pydantic import Field, BaseModel

load_dotenv()

api_key = os.getenv("GROQ_API_KEY")
client = Groq(api_key=api_key)
SELECTED_MODEL = "openai/gpt-oss-20b"

class SkillGapOutput(BaseModel):
  matched_skills: list[str] = Field(default_factory=list)
  missing_skills: list[str] = Field(default_factory=list)
  course_alignment: list[str] = Field(default_factory=list)
  reasoning: str = Field(default="")

def evaluate_job_match(candidate_skills: list, candidate_courses: list, job_skills: list, preferred_courses: list):
    system_prompt = f"""
You are an expert technical recruiter in Phnom Penh, Cambodia.
Analyze the candidate's skills and coursework against the target job requirements.
Perform semantic matching (e.g., FastAPI satisfies RESTful APIs).

Output STRICT JSON matching this schema:
{json.dumps(SkillGapOutput.model_json_schema(), indent=2)}

Rules:
- Be strict about missing technical tools.
- Output ONLY valid raw JSON.
"""

    user_prompt = f"""
Candidate Profile:
- Skills: {candidate_skills}
- Coursework: {candidate_courses}

Job Requirements:
- Required Skills: {job_skills}
- Preferred Courses: {preferred_courses}
"""

    response = client.chat.completions.create(
        model=SELECTED_MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ],
        temperature=0.1
    )

    raw_output = response.choices[0].message.content.strip()
    if raw_output.startswith("```"):
        raw_output = raw_output.split("```")[1]
        if raw_output.startswith("json"):
            raw_output = raw_output[4:]
    raw_output = raw_output.strip()

    analysis = SkillGapOutput.model_validate_json(raw_output)

    # Deterministic Mathematical Calculation
    total_required = len(job_skills)
    num_matched = len(analysis.matched_skills)
    skill_ratio = (num_matched / total_required) if total_required > 0 else 0
    skill_score = skill_ratio * 85.0
    course_bonus = min(len(analysis.course_alignment) * 5.0, 15.0)

    final_score = round(skill_score + course_bonus, 1)

    return analysis, final_score