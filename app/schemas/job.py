import uuid
from datetime import datetime
from typing import Optional
from pydantic import Field, BaseModel

class JobRoleCreate(BaseModel):
  title: str = Field(..., example="Junior Backend Developer")
  industry: str = Field(..., example="Banking")
  company_type: Optional[str] = Field(default=None, example="Commercial Bank (Phnom Penh)")
  required_skills: list[str] = Field(..., example=["Python", "FastAPI", "PostgreSQL", "Docker", "Git"])
  learning_links: list[dict] = Field(default_factory=list, example=[{"Skill": "Docker", "url": "http://youtube.com/..."}])
  full_description: str = Field(..., example="We are looking for an entry-level backend engineer...")

class JobRoleResponse(BaseModel):
  id: uuid.UUID
  title: str
  industry: str
  company_type: Optional[str]
  required_skills: list[str]
  learning_links: list[dict]
  full_description: str
  created_at: datetime

  class Config:
    from_attributes = True

class JobMatchRequest(BaseModel):
  document_id: uuid.UUID
  job_role_id: uuid.UUID

class JobMatchResponse(BaseModel):
  match_id: uuid.UUID
  document_id: uuid.UUID
  job_role_id: uuid.UUID
  match_percentage: float
  matched_skills: list[str]
  missing_skills: list[str]
  reasoning: str
  created_at: datetime
