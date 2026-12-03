from fastapi import APIRouter, status, Depends, UploadFile, File, Form
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models.models import Document, User
from app.schemas.document import ExtractedCandidateData, DocumentUploadResponse
from app.services.pdf_service import extract_text_from_upload
from app.services.ai_service import extract_competencies_from_text

router = APIRouter(prefix="/documents", tags=["Documents"])

def get_or_create_demo_user(db: Session) -> User:
  """Helper to ensure a demo user exists so we don't need authentication."""
  demo_email = "lebron.james@gmail.com"
  user = db.query(User).filter(User.email == demo_email).first()
  if not user:
    user = User(
      full_name = "Lebron James (Demo Candidate)",
      email = demo_email
    )
    db.add(user)
    db.commit()
    db.refresh(user)
  return user

@router.post(
  "/upload",
  response_model=DocumentUploadResponse,
  status_code=status.HTTP_201_CREATED,
  summary="Upload and parse a resume and transcript PDF"
)
async def upload_document(
  file: UploadFile = File(..., description="PDF File (Resume or Transcript)"),
  doc_type: str = Form("resume", description="Either 'resume' or 'transcript'"),
  db: Session = Depends(get_db)
):
  # Extract text from PDF in memory
  raw_text = await extract_text_from_upload(file)

  # Extract structured competencies using Groq AI
  extracted_data: ExtractedCandidateData = extract_competencies_from_text(raw_text)

  # Retrieve or create demo user
  user = get_or_create_demo_user(db)

  # Save to Neon database
  new_doc = Document(
    user_id=user.id,
    doc_type=doc_type,
    file_name=file.filename,
    raw_text=raw_text,
    parsed_skills=extracted_data.parsed_skills,
    parsed_coursework=extracted_data.parsed_coursework,
    gpa=extracted_data.gpa,
    major=extracted_data.major
  )

  db.add(new_doc)
  db.commit()
  db.refresh(new_doc)

  # Return standardized response
  return DocumentUploadResponse(
    document_id=new_doc.id,
    user_id=user.id,
    file_name=new_doc.file_name,
    doc_type=new_doc.doc_type,
    extracted_data=extracted_data,
    created_at=new_doc.created_at
  )
