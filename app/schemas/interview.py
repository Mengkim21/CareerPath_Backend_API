import uuid
from datetime import datetime
from pydantic import BaseModel, Field

class InterviewStartRequest(BaseModel):
  document_id: uuid.UUID = Field(..., description="The candidate's parsed resume to target")
  job_role_id: uuid.UUID = Field(..., description="The benchmark Cambodian job role to interview for")

class InterviewStartResponse(BaseModel):
  session_id: uuid.UUID
  status: str
  target_job_title: str
  first_question: str
  created_at: datetime

class TurnDetail(BaseModel):
  turn_number: int
  question_text: str
  user_transcript: str
  wpm: float | None = None
  filler_count: int = 0
  created_at: datetime

class TurnSubmitResponse(BaseModel):
  session_id: uuid.UUID
  turn_number: int
  question_asked: str
  user_transcript: str
  wpm: float
  filler_count: int
  next_question: str | None = None
  is_last_turn: bool = False

class InterviewHistoryResponse(BaseModel):
  session_id: uuid.UUID
  status: str
  target_job_title: str
  document_file_name: str
  total_turns: int
  turns: list[TurnDetail]
  created_at: datetime
  ended_at: datetime | None = None