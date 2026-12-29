import uuid
from datetime import datetime
from pydantic import Field, BaseModel

class BulletRewrite(BaseModel):
  original_resume: str = Field(..., description="The original weak bullet point from the resume")
  issue_detected: str = Field(..., description="Why this statement fails ATS or recruiter screening")
  suggested_rewrite: str = Field(..., description="High-impact rewrite using Google XYZ formula")
  action_verb_used: str = Field(..., description="The power verb initiating the statement")

class AuditRequest(BaseModel):
  job_role_id: uuid.UUID = Field(..., description="The target benchmark job role to audit against")

class AuditResponse(BaseModel):
  document_id: uuid.UUID
  job_role_id: uuid.UUID
  overall_critique: str
  missing_keywords: list[str]
  rewritten_bullets: list[BulletRewrite]
  created_at: datetime