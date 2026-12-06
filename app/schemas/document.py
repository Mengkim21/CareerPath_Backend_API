import uuid
from datetime import datetime
from pydantic import Field, BaseModel
from typing import List, Optional

# The schema used for Groq extraction and API response
class ExtractedCandidateData(BaseModel):
  full_name: Optional[str] = Field(default=None, description="Candidate's full name")
  major: Optional[str] = Field(default=None, description="Degree major or field of study")
  gpa: Optional[float] = Field(default=None, description="Numeric GPA if found, else null")
  parsed_skills: List[str] = Field(default_factory=List, description="Extracted technical skills")
  parsed_coursework: List[str] = Field(default_factory=List, description="Academy subject taken")

# The schema return to the client after database insertion
class DocumentUploadResponse(BaseModel):
  document_id: uuid.UUID
  user_id: uuid.UUID
  file_name: str
  doc_type: str
  extracted_data: ExtractedCandidateData
  created_at: datetime

  class Config:
    from_attributes: True

# Schema return to the client after database update
class DocumentUpdateRequest(BaseModel):
  major: Optional[str] = None
  gpa: Optional[float] = None
  parsed_skills: Optional[list[str]] = None
  parsed_coursework: Optional[list[str]] = None