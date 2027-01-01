import uuid
from datetime import datetime, timezone
from fastapi import HTTPException, status, APIRouter, Depends, UploadFile, File, Form
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.security import get_current_user
from app.services.voice_service import process_spoken_audio
from app.services.interview_service import generate_first_question, generate_next_question
from app.models.models import User, Document, JobRole, InterviewSession, InterviewTurn
from app.schemas.interview import (
  InterviewStartRequest,
  InterviewStartResponse,
  InterviewHistoryResponse,
  TurnDetail,
  TurnSubmitResponse
)

router = APIRouter(prefix="/interviews", tags=["Voice Interview Loop"])

# Start interview session
@router.post(
  "/start",
  response_model=InterviewStartResponse,
  status_code=status.HTTP_201_CREATED,
  summary="Initialize an interview session and get first question"
)
def start_interview(
  payload: InterviewStartRequest,
  db: Session = Depends(get_db),
  current_user: User = Depends(get_current_user)
):
  # Verify Document
  doc = db.query(Document).filter(Document.id == payload.document_id).first()
  if not doc:
    raise HTTPException(status_code=404, detail="Resume document not found.")

  if doc.user_id != current_user.id and current_user.role != "admin":
    raise HTTPException(status_code=403, detail="Unauthorized access to this document.")

  # Verify Job
  job = db.query(JobRole).filter(JobRole.id == payload.job_role_id).first()
  if not job:
    raise HTTPException(status_code=404, detail="Target job role not found.")

  # Generate First Question
  first_q = generate_first_question(
    candidate_name=current_user.full_name,
    candidate_major=doc.major,
    candidate_skills=doc.parsed_skills or [],
    job_title=job.title,
    job_required_skills=job.required_skills or []
  )

  # Initialize Session in Neon Postgres
  session = InterviewSession(
    user_id=current_user.id,
    document_id=doc.id,
    job_role_id=job.id,
    status="IN_PROGRESS"
  )
  db.add(session)
  db.commit()
  db.refresh(session)

  return InterviewStartResponse(
    session_id=session.id,
    status=session.status,
    target_job_title=job.title,
    first_question=first_q,
    created_at=session.started_at
  )

# Submit Spoken turn & get next question
@router.post(
  "/{session_id}/turns",
  response_model=TurnSubmitResponse,
  status_code=status.HTTP_201_CREATED,
  summary="Submit spoken audio response and recieve next question"
)
async def submit_interview_turn(
  session_id: uuid.UUID,
  question_asked: str = Form(..., description="The question text the candidate responded to"),
  audio: UploadFile = File(..., description="Spoken voice audio file (.webm, .m4a, wav)"),
  db: Session = Depends(get_db),
  current_user: User = Depends(get_current_user)
):
  # Verify active session ownership
  session = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
  if not session:
    raise HTTPException(status_code=404, detail="Interview session not found.")

  if session.user_id != current_user.id and current_user.role != "admin":
    raise HTTPException(status_code=403, detail="Unauthorized session access.")

  if session.status != "IN_PROGRESS":
    raise HTTPException(status_code=400, detail="This interview session is already completed.")

  # Process audio via Voice Service (Whisper + WPM + Fillers)
  audio_analysis = await process_spoken_audio(audio)

  # Calculate sequential turn number
  turn_number = len(session.turns) + 1

  # Save spoken turn into 'interview_turns' table in Neon
  new_turn = InterviewTurn(
    session_id=session.id,
    turn_number=turn_number,
    question_text=question_asked,
    user_transcript=audio_analysis.transcript,
    wpm=audio_analysis.wpm,
    filler_count=audio_analysis.filler_count
  )
  db.add(new_turn)
  db.commit()
  db.refresh(new_turn)

  # Build conversation history for the AI controller
  history = [
    {"question": t.question_text, "answer": t.user_transcript}
    for t in session.turns
  ]

  # Generate next question or conclude
  next_question, is_last = generate_next_question(
    job_title=session.job_role.title,
    job_required_skills=session.job_role.required_skills or [],
    conversation_history=history,
    current_turn=turn_number
  )

  return TurnSubmitResponse(
    session_id=session.id,
    turn_number=turn_number,
    question_asked=question_asked,
    user_transcript=audio_analysis.transcript,
    wpm=audio_analysis.wpm,
    filler_count=audio_analysis.filler_count,
    next_question=next_question,
    is_last_turn=is_last
  )

# Get session history
@router.get(
  "/{session_id}",
  response_model=InterviewHistoryResponse,
  summary="Get full conversation history"
)
def get_interview_history(
  session_id: uuid.UUID,
  db: Session = Depends(get_db),
  current_user: User = Depends(get_current_user)
):
  session = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
  if not session:
    raise HTTPException(status_code=404, detail="Interview session not found")

  if session.user_id != current_user.id and current_user.role != "admin":
    raise HTTPException(status_code=403, detail="Unauthorized access")

  turns_sorted = sorted(session.turns, key=lambda t: t.turn_number)
  turn_details = [
    TurnDetail(
      turn_number=t.turn_number,
      question_text=t.question_text,
      user_transcript=t.user_transcript,
      wpm=float(t.wpm) if t.wpm else None,
      filler_count=t.filler_count,
      created_at=t.created_at
    )
    for t in turns_sorted
  ]

  return InterviewHistoryResponse(
    session_id=session.id,
    status=session.status,
    target_job_title=session.job_role.title,
    document_file_name=session.document.file_name,
    total_turns=len(turn_details),
    turns=turn_details,
    created_at=session.started_at,
    ended_at=session.ended_at
  )

# Finist Session
@router.post(
  "/{session_id}/finish",
  summary="Conclude the interview session and lock it for evaluation"
)
def finish_interview(
  session_id: uuid.UUID,
  db: Session = Depends(get_db),
  current_user: User = Depends(get_current_user)
):
  session = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
  if not session:
    raise HTTPException(status_code=404, detail="Interview session not found")

  if session.user_id != current_user.id and current_user.role != "admin":
    raise HTTPException(status_code=403, detail="Unauthorized access")

  session.status = "COMPLETED"
  session.ended_at = datetime.now(timezone.utc)
  db.commit()

  return {
    "message": "Interview session successfully completed.",
    "session_id": str(session.id),
    "status": session.status,
    "turns_completed": len(session.turns)
  }