import os
import json
from dotenv import load_dotenv
from groq import Groq
from fastapi import HTTPException, status
from app.schemas.document import ExtractedCandidateData

load_dotenv()

api_key = os.getenv("GROQ_API_KEY")
if not api_key:
  raise ValueError("Groq API key not found!")

client = Groq(api_key=api_key)
SELECTED_MODEL = "openai/gpt-oss-20b"

def extract_competencies_from_text(raw_text: str) -> ExtractedCandidateData:
  """
  Passes raw resume text to Groq and parses it into structured Pydantic data.
  """
  system_propmt = f"""
You are an expert AI Resume and Transcript Parser for Cambodian university graduates.
Extract candidate details from the provided text and output STRICT JSON matching this schema:
{json.dumps(ExtractedCandidateData.model_json_schema(), indent=2)}

Rules:
- Extract candidate's full name, degree major (e.g., Bachelor, Master, PhD), and GPA.
- Under 'parsed_skills', extract all relevant skills: technical tools, software, programming languages, and core professional competencies (e.g., Project Management, Public Relations, SEO, Leadership, Financial Analysis).
- Under 'parsed_coursework', extract academic courses/subjects if listed. If none exist, return an empty list [].
- If GPA is not explicitly stated. return null.
- Output ONLY valid raw JSON. Do not include markdown codeblocks or conversational text.
"""

  try:
    response = client.chat.completions.create(
      model=SELECTED_MODEL,
      messages=[
        {"role": "system", "content": system_propmt},
        {"role": "user", "content": raw_text}
      ],
      temperature=0.1
    )

    raw_output = response.choices[0].message.content.strip()

    # Clean markdown wrapper if model enclosed output in json
    if raw_output.startswith("```"):
      raw_output = raw_output.split("```")[1]
      if raw_output.startswith("json"):
        raw_output = raw_output[4:]
    raw_output = raw_output.strip()

    # Validate with Pydantic 
    return ExtractedCandidateData.model_validate_json(raw_output)

  except Exception as e:
    raise HTTPException(
      status_code=status.HTTP_502_BAD_GATEWAY,
      detail=f"AI Extraction failed: {str(e)}"
    )

  
